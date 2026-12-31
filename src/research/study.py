"""Batch evaluation that keeps the full candidate universe visible."""
from __future__ import annotations

import json
from dataclasses import asdict, replace
from datetime import datetime, timezone
from statistics import median

import pandas as pd

from src.research.backtest import BacktestConfig
from src.research.experiment import run_experiment
from src.research.report import build
from src.research.screener import PairCandidate, screen
from src.research.portfolio import aggregate
from src.research.adaptive_portfolio import run_adaptive
from src.utils.settings import settings


def run_study(
    split_date: str,
    *,
    symbols: list[str] | None = None,
    limit: int = 20,
    min_observations: int = 504,
    config: BacktestConfig | None = None,
    min_volume_percentile: float = 0.25,
    fdr_alpha: float | None = 0.10,
    peer_correlation: float | None = None,
    adaptive_top_k: int = 8,
    adaptive_rebalance_days: int = 63,
    adaptive_validation_days: int = 126,
    adaptive_min_historical_score: float = -999.0,
) -> dict:
    candidates = screen(
        symbols, train_end=split_date, min_observations=min_observations,
        min_volume_percentile=min_volume_percentile, fdr_alpha=fdr_alpha,
        peer_correlation=peer_correlation,
    )
    selected = candidates[:limit]
    evaluated: list[dict] = []
    failures: list[dict] = []
    for candidate in selected:
        try:
            path = run_experiment(
                candidate.symbol_y, candidate.symbol_x, split_date, config,
                label=f"{candidate.symbol_y}-{candidate.symbol_x}-study",
            )
            build(path)
            result = json.loads((path / "result.json").read_text(encoding="utf-8"))
            evaluated.append({"candidate": candidate.to_dict(), "result_dir": str(path), "metrics": result["metrics"], "scenarios": result.get("scenarios", {}), "verdict": result["verdict"]})
        except Exception as exc:
            failures.append({"pair": [candidate.symbol_y, candidate.symbol_x], "error": str(exc)})
    total = sum(item["metrics"]["total_return"] for item in evaluated)
    average = total / len(evaluated) if evaluated else 0.0
    positive = sum(item["metrics"]["total_return"] > 0 for item in evaluated)
    returns = [item["metrics"]["total_return"] for item in evaluated]
    sharpes = [item["metrics"].get("sharpe", 0.0) for item in evaluated]
    drawdowns = [item["metrics"].get("max_drawdown", 0.0) for item in evaluated]
    trades = [item["metrics"].get("trade_count", 0) for item in evaluated]
    portfolio_frame, portfolio_metrics = aggregate([item["result_dir"] for item in evaluated])
    portfolio_scenarios = {name: value.to_dict() for name, value in portfolio_metrics.items()}
    adaptive_config = config or BacktestConfig()
    adaptive_frame, adaptive_selections, adaptive_metrics = run_adaptive(
        candidates, split_date, adaptive_config, top_k=adaptive_top_k,
        rebalance_days=adaptive_rebalance_days, validation_days=adaptive_validation_days,
        min_historical_score=adaptive_min_historical_score,
    )
    adaptive_scenarios = {name: value.to_dict() for name, value in adaptive_metrics.items()}
    moderate_borrow_rate = 0.10
    if adaptive_config.annual_borrow_rate != moderate_borrow_rate:
        _, _, moderate_metrics = run_adaptive(
            candidates, split_date, replace(adaptive_config, annual_borrow_rate=moderate_borrow_rate),
            top_k=adaptive_top_k, rebalance_days=adaptive_rebalance_days,
            validation_days=adaptive_validation_days, min_historical_score=adaptive_min_historical_score,
        )
        if "net" in moderate_metrics:
            adaptive_scenarios["moderate_borrow_net"] = moderate_metrics["net"].to_dict()
    portfolio_periods = {}
    portfolio_regimes = {}
    if not portfolio_frame.empty:
        for year, frame in portfolio_frame.groupby(portfolio_frame.index.year):
            portfolio_periods[str(year)] = {
                "net_return": float((1 + frame["net_return"]).prod() - 1),
                "gross_return": float((1 + frame["gross_return"]).prod() - 1),
                "observations": int(len(frame)),
            }
        volatility = portfolio_frame["gross_return"].rolling(63, min_periods=20).std()
        trend = (1 + portfolio_frame["gross_return"]).rolling(63, min_periods=20).apply(lambda values: values.prod() - 1, raw=True)
        vol_cut = float(volatility.quantile(.75)) if volatility.notna().any() else 0.0
        regimes = []
        for date in portfolio_frame.index:
            vol = volatility.loc[date]
            move = trend.loc[date]
            if pd.isna(vol) or pd.isna(move):
                regimes.append("insufficient_history")
            elif vol >= vol_cut:
                regimes.append("high_volatility")
            elif move >= .10:
                regimes.append("trend_up")
            elif move <= -.10:
                regimes.append("trend_down")
            else:
                regimes.append("range")
        regime_frame = portfolio_frame.assign(regime=regimes)
        for regime, frame in regime_frame.groupby("regime"):
            portfolio_regimes[regime] = {
                "net_return": float((1 + frame["net_return"]).prod() - 1),
                "gross_return": float((1 + frame["gross_return"]).prod() - 1),
                "observations": int(len(frame)),
            }
    summary = {
        "study_id": f"pairs-study-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "split_date": split_date,
        "universe_size": len(symbols) if symbols else None,
        "candidates_found": len(candidates),
        "evaluated": len(evaluated),
        "positive_oos_count": positive,
        "positive_oos_rate": positive / len(evaluated) if evaluated else 0.0,
        "average_oos_return": average,
        "median_oos_return": median(returns) if returns else 0.0,
        "best_oos_return": max(returns) if returns else 0.0,
        "worst_oos_return": min(returns) if returns else 0.0,
        "average_sharpe": sum(sharpes) / len(sharpes) if sharpes else 0.0,
        "median_max_drawdown": median(drawdowns) if drawdowns else 0.0,
        "median_trade_count": median(trades) if trades else 0.0,
        "portfolio_scenarios": portfolio_scenarios,
        "adaptive_scenarios": adaptive_scenarios,
        "adaptive_config": {
            "top_k": adaptive_top_k,
            "rebalance_days": adaptive_rebalance_days,
            "validation_days": adaptive_validation_days,
            "weighting": "inverse_volatility",
            "max_pair_weight": min(0.25, 1 / max(adaptive_top_k, 1)),
            "selection_uses_oos": False,
            "min_historical_score": adaptive_min_historical_score,
            "annual_borrow_rate": adaptive_config.annual_borrow_rate,
            "moderate_borrow_rate": moderate_borrow_rate,
        },
        "portfolio_periods": portfolio_periods,
        "portfolio_regimes": portfolio_regimes,
        "portfolio_pairs": len(evaluated) if not portfolio_frame.empty else 0,
        "filters": {
            "min_volume_percentile": min_volume_percentile,
            "fdr_alpha": fdr_alpha,
            "peer_correlation": peer_correlation,
            "peer_definition": "همتای رفتاری؛ طبقه‌بندی رسمی صنعت در داده‌ی فعلی وجود ندارد.",
        },
        "candidate_screen": [candidate.to_dict() for candidate in candidates],
        "evaluated_pairs": evaluated,
        "failures": failures,
        "note": "All candidates passing the training gate are included; no pair was selected using out-of-sample results. Portfolio metrics are equal-weight and use the same daily signals.",
    }
    output = settings.research_dir / summary["study_id"]
    output.mkdir(parents=True, exist_ok=False)
    if not adaptive_frame.empty:
        adaptive_frame.reset_index(names="date").to_csv(output / "adaptive_equity.csv", index=False)
    (output / "adaptive_selections.json").write_text(json.dumps(adaptive_selections, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "study.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
