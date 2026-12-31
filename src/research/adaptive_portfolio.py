"""Leakage-safe walk-forward selection and inverse-volatility allocation."""
from __future__ import annotations

from dataclasses import asdict

import numpy as np
import pandas as pd

from src.research.backtest import BacktestConfig, run
from src.research.data import PairData, align_pair
from src.research.metrics import PerformanceMetrics, calculate, calculate_frame
from src.research.screener import PairCandidate
from src.research.statistics import engle_granger


def inverse_volatility_weights(volatility: dict[str, float], max_weight: float = 0.25) -> dict[str, float]:
    """Allocate risk budget without allowing one pair to dominate."""
    clean = {key: max(float(value), 1e-6) for key, value in volatility.items() if np.isfinite(value) and value > 0}
    if not clean:
        return {}
    raw = {key: 1 / value for key, value in clean.items()}
    weights = {key: value / sum(raw.values()) for key, value in raw.items()}
    for _ in range(len(weights) + 2):
        oversized = [key for key, value in weights.items() if value > max_weight]
        if not oversized:
            break
        fixed = set(oversized)
        remainder = max(1 - max_weight * len(fixed), 0)
        floating = [key for key in weights if key not in fixed]
        floating_total = sum(raw[key] for key in floating) or 1
        for key in fixed:
            weights[key] = max_weight
        for key in floating:
            weights[key] = remainder * raw[key] / floating_total
    total = sum(weights.values()) or 1
    return {key: value / total for key, value in weights.items()}


def _fit_and_score(history: pd.DataFrame, cfg: BacktestConfig, validation_days: int) -> tuple[float, float] | None:
    if len(history) < max(cfg.lookback * 3, validation_days + 126):
        return None
    validation = history.tail(validation_days)
    train = history.iloc[:-validation_days]
    coint, _ = engle_granger(train.log_y.to_numpy(), train.log_x.to_numpy())
    if not coint.stationary_5pct:
        return None
    result = run(validation, coint.alpha, coint.beta, cfg)
    metrics = calculate(result)
    if metrics.trade_count < 2 or not np.isfinite(metrics.annual_volatility):
        return None
    # The score is calculated only on the historical validation window.
    score = metrics.sharpe - max(0.0, -metrics.max_drawdown) * 0.5
    return float(score), max(metrics.annual_volatility, 0.03)


def _select(candidates: list[PairCandidate], frames: dict[str, PairData], before: pd.Timestamp, cfg: BacktestConfig, validation_days: int, train_days: int, top_k: int, min_score: float) -> tuple[list[PairCandidate], dict[str, float], list[dict]]:
    scored: list[tuple[float, float, PairCandidate]] = []
    for candidate in candidates:
        pair = frames.get(f"{candidate.symbol_y}/{candidate.symbol_x}")
        if pair is None:
            continue
        history = pair.frame.loc[pair.frame.index < before].tail(train_days)
        result = _fit_and_score(history, cfg, validation_days)
        if result is not None:
            score, volatility = result
            if score > min_score:
                scored.append((score, volatility, candidate))
    selected: list[PairCandidate] = []
    used_symbols: set[str] = set()
    for score, volatility, candidate in sorted(scored, key=lambda row: row[0], reverse=True):
        if candidate.symbol_y in used_symbols or candidate.symbol_x in used_symbols:
            continue
        selected.append(candidate)
        used_symbols.update((candidate.symbol_y, candidate.symbol_x))
        if len(selected) >= top_k:
            break
    volatility = {f"{item.symbol_y}/{item.symbol_x}": next(row[1] for row in scored if row[2] == item) for item in selected}
    weights = inverse_volatility_weights(volatility, max_weight=min(0.25, 1 / max(len(selected), 1)))
    log = [{"pair": key, "score": next(row[0] for row in scored if f"{row[2].symbol_y}/{row[2].symbol_x}" == key), "volatility": volatility[key], "weight": weights.get(key, 0.0)} for key in weights]
    return selected, weights, log


def run_adaptive(
    candidates: list[PairCandidate],
    split_date: str,
    cfg: BacktestConfig,
    *,
    top_k: int = 8,
    rebalance_days: int = 63,
    train_days: int = 756,
    validation_days: int = 126,
    min_historical_score: float = -999.0,
) -> tuple[pd.DataFrame, list[dict], dict[str, PerformanceMetrics]]:
    """Run a true walk-forward portfolio; each selection precedes its holding period."""
    frames: dict[str, PairData] = {}
    for candidate in candidates:
        try:
            pair = align_pair(candidate.symbol_y, candidate.symbol_x, min_observations=max(cfg.lookback * 3, 252))
            frames[f"{candidate.symbol_y}/{candidate.symbol_x}"] = pair
        except (ValueError, OSError):
            continue
    if not frames:
        return pd.DataFrame(), [], {}
    test_dates = sorted(set().union(*(set(pair.frame.index[pair.frame.index > pd.Timestamp(split_date)]) for pair in frames.values())))
    if not test_dates:
        return pd.DataFrame(), [], {}
    rows: list[pd.DataFrame] = []
    selections: list[dict] = []
    for start_index in range(0, len(test_dates), rebalance_days):
        period_dates = test_dates[start_index:start_index + rebalance_days]
        if not period_dates:
            continue
        start = pd.Timestamp(period_dates[0])
        end = pd.Timestamp(period_dates[-1])
        eligible = []
        for candidate in candidates:
            pair = frames.get(f"{candidate.symbol_y}/{candidate.symbol_x}")
            if pair is not None and len(pair.frame.loc[pair.frame.index < start].tail(train_days)) >= train_days:
                eligible.append(candidate)
        selected, weights, log = _select(eligible, frames, start, cfg, validation_days, train_days, top_k, min_historical_score)
        selections.append({"start": str(start.date()), "end": str(end.date()), "selected": log})
        pair_returns: list[pd.DataFrame] = []
        for candidate in selected:
            pair = frames[f"{candidate.symbol_y}/{candidate.symbol_x}"]
            history = pair.frame.loc[pair.frame.index < start].tail(train_days)
            train = history
            coint, _ = engle_granger(train.log_y.to_numpy(), train.log_x.to_numpy())
            if not coint.stationary_5pct:
                continue
            segment = pair.frame.loc[(pair.frame.index >= start) & (pair.frame.index <= end)]
            if segment.empty:
                continue
            work = pd.concat([history.tail(cfg.lookback + 2), segment])
            work = work.loc[~work.index.duplicated(keep="last")]
            result = run(work, coint.alpha, coint.beta, cfg)
            path = result.equity.loc[result.equity.index >= start, ["gross_return", "execution_return", "net_return"]].copy()
            path["pair"] = f"{candidate.symbol_y}/{candidate.symbol_x}"
            pair_returns.append(path)
        if pair_returns:
            joined = pd.concat(pair_returns)
            for column in ("gross_return", "execution_return", "net_return"):
                joined[f"weighted_{column}"] = joined[column] * joined["pair"].map(weights).fillna(0.0)
            aggregate = joined.groupby(level=0)[[f"weighted_{column}" for column in ("gross_return", "execution_return", "net_return")]].sum()
            aggregate.columns = ["gross_return", "execution_only_return", "net_return"]
            rows.append(aggregate)
        else:
            # No positive historical score means the portfolio stays in cash.
            rows.append(pd.DataFrame(0.0, index=pd.DatetimeIndex(period_dates), columns=["gross_return", "execution_only_return", "net_return"]))
    if not rows:
        return pd.DataFrame(), selections, {}
    frame = pd.concat(rows).sort_index()
    frame = frame[~frame.index.duplicated(keep="last")].fillna(0.0)
    frame["gross_equity"] = (1 + frame["gross_return"]).cumprod()
    frame["execution_only_equity"] = (1 + frame["execution_only_return"]).cumprod()
    frame["net_equity"] = (1 + frame["net_return"]).cumprod()
    metrics = {
        "gross": calculate_frame(frame, equity_column="gross_equity", return_column="gross_return"),
        "execution_only": calculate_frame(frame, equity_column="execution_only_equity", return_column="execution_only_return"),
        "net": calculate_frame(frame, equity_column="net_equity", return_column="net_return"),
    }
    return frame, selections, metrics
