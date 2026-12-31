"""Out-of-sample pairs backtester with explicit execution friction."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestConfig:
    lookback: int = 60
    entry_z: float = 2.0
    exit_z: float = 0.5
    stop_z: float = 4.0
    max_holding_days: int = 60
    commission_bps: float = 10.0
    slippage_bps: float = 15.0
    annual_borrow_rate: float = 0.30
    initial_capital: float = 1_000_000_000.0
    dynamic_beta: bool = False
    beta_lookback: int = 126
    strategy: str = "mean_reversion"


@dataclass
class Trade:
    entry_date: str
    exit_date: str = ""
    side: int = 0
    entry_z: float = 0.0
    exit_z: float = 0.0
    holding_days: int = 0
    net_return: float = 0.0
    gross_return: float = 0.0
    execution_return: float = 0.0
    borrow_cost: float = 0.0
    reason: str = ""


@dataclass
class BacktestResult:
    equity: pd.DataFrame
    trades: list[Trade] = field(default_factory=list)
    config: BacktestConfig = field(default_factory=BacktestConfig)

    def trades_frame(self) -> pd.DataFrame:
        return pd.DataFrame([asdict(t) for t in self.trades])


def run(frame: pd.DataFrame, alpha: float, beta: float, config: BacktestConfig | None = None) -> BacktestResult:
    cfg = config or BacktestConfig()
    if cfg.exit_z >= cfg.entry_z or cfg.entry_z >= cfg.stop_z:
        raise ValueError("thresholds must satisfy exit_z < entry_z < stop_z")
    work = frame.copy()
    effective_beta = pd.Series(float(beta), index=work.index)
    effective_alpha = pd.Series(float(alpha), index=work.index)
    if cfg.dynamic_beta:
        # The hedge ratio for date t only uses observations through t-1.
        y_hist = work["log_y"].shift(1)
        x_hist = work["log_x"].shift(1)
        covariance = y_hist.rolling(cfg.beta_lookback, min_periods=cfg.beta_lookback).cov(x_hist)
        variance = x_hist.rolling(cfg.beta_lookback, min_periods=cfg.beta_lookback).var()
        effective_beta = (covariance / variance.replace(0, np.nan)).clip(lower=0.05, upper=20)
        effective_alpha = y_hist.rolling(cfg.beta_lookback, min_periods=cfg.beta_lookback).mean() - effective_beta * x_hist.rolling(cfg.beta_lookback, min_periods=cfg.beta_lookback).mean()
        effective_beta = effective_beta.fillna(float(beta))
        effective_alpha = effective_alpha.fillna(float(alpha))
    work["beta"] = effective_beta
    work["spread"] = work["log_y"] - effective_alpha - effective_beta * work["log_x"]
    history = work["spread"].shift(1)
    work["mean"] = history.rolling(cfg.lookback, min_periods=cfg.lookback).mean()
    work["std"] = history.rolling(cfg.lookback, min_periods=cfg.lookback).std(ddof=1)
    work["zscore"] = (work["spread"] - work["mean"]) / work["std"].replace(0, np.nan)
    y_return = work["price_y"].pct_change().fillna(0)
    x_return = work["price_x"].pct_change().fillna(0)
    spread_return = (y_return - effective_beta * x_return) / (1 + effective_beta.abs())
    position = 0
    holding = 0
    equity = cfg.initial_capital
    gross_equity = cfg.initial_capital
    execution_equity = cfg.initial_capital
    active: Trade | None = None
    rows: list[dict] = []
    trades: list[Trade] = []
    friction = (cfg.commission_bps + cfg.slippage_bps) / 10_000

    for date, row in work.iterrows():
        z = float(row["zscore"]) if np.isfinite(row["zscore"]) else np.nan
        prior_position = position
        reason = ""
        if position:
            holding += 1
            if abs(z) <= cfg.exit_z:
                reason = "mean_reversion"
            elif abs(z) >= cfg.stop_z:
                reason = "stop"
            elif holding >= cfg.max_holding_days:
                reason = "time"
            if reason:
                position = 0
        elif np.isfinite(z) and abs(z) >= cfg.entry_z and abs(z) < cfg.stop_z:
            # Mean reversion and Bollinger use the same band logic.  Momentum
            # deliberately takes the opposite side so users can compare the
            # hypothesis instead of silently reusing one signal.
            if cfg.strategy == "momentum":
                position = 1 if z > 0 else -1
            else:
                position = -1 if z > 0 else 1
            holding = 0
            active = Trade(entry_date=str(date.date()), side=position, entry_z=z)
            active_equity = equity
            active_gross_equity = gross_equity
            active_execution_equity = execution_equity

        gross = prior_position * float(spread_return.loc[date])
        current_beta = float(effective_beta.loc[date]) if np.isfinite(effective_beta.loc[date]) else float(beta)
        short_weight = (1 / (1 + abs(current_beta))) if prior_position < 0 else (abs(current_beta) / (1 + abs(current_beta)) if prior_position > 0 else 0)
        borrow = short_weight * cfg.annual_borrow_rate / 252
        turnover = abs(position - prior_position)
        execution_cost = turnover * friction
        execution_net = gross - execution_cost
        net = execution_net - borrow
        gross_equity *= 1 + gross
        execution_equity *= 1 + execution_net
        equity *= 1 + net
        if reason and active:
            active.exit_date = str(date.date())
            active.exit_z = z
            active.holding_days = holding
            active.net_return = equity / active_equity - 1
            active.gross_return = gross_equity / active_gross_equity - 1
            active.execution_return = execution_equity / active_execution_equity - 1
            active.borrow_cost = active.execution_return - active.net_return
            active.reason = reason
            trades.append(active)
            active = None
        rows.append({"date": date, "spread": row["spread"], "zscore": z, "position": position,
                     "beta": current_beta, "gross_return": gross, "execution_cost": execution_cost,
                     "borrow_cost": borrow, "cost": borrow + execution_cost,
                     "execution_return": execution_net, "net_return": net,
                     "gross_equity": gross_equity, "execution_equity": execution_equity,
                     "equity": equity})
    return BacktestResult(pd.DataFrame(rows).set_index("date"), trades, cfg)
