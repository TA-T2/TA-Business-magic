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


@dataclass
class Trade:
    entry_date: str
    exit_date: str = ""
    side: int = 0
    entry_z: float = 0.0
    exit_z: float = 0.0
    holding_days: int = 0
    net_return: float = 0.0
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
    work["spread"] = work["log_y"] - alpha - beta * work["log_x"]
    history = work["spread"].shift(1)
    work["mean"] = history.rolling(cfg.lookback, min_periods=cfg.lookback).mean()
    work["std"] = history.rolling(cfg.lookback, min_periods=cfg.lookback).std(ddof=1)
    work["zscore"] = (work["spread"] - work["mean"]) / work["std"].replace(0, np.nan)
    y_return = work["price_y"].pct_change().fillna(0)
    x_return = work["price_x"].pct_change().fillna(0)
    spread_return = (y_return - beta * x_return) / (1 + abs(beta))
    position = 0
    holding = 0
    equity = cfg.initial_capital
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
            position = -1 if z > 0 else 1
            holding = 0
            active = Trade(entry_date=str(date.date()), side=position, entry_z=z)

        gross = prior_position * float(spread_return.loc[date])
        short_weight = (1 / (1 + abs(beta))) if prior_position < 0 else (abs(beta) / (1 + abs(beta)) if prior_position > 0 else 0)
        borrow = short_weight * cfg.annual_borrow_rate / 252
        turnover = abs(position - prior_position)
        net = gross - borrow - turnover * friction
        equity *= 1 + net
        if reason and active:
            active.exit_date = str(date.date())
            active.exit_z = z
            active.holding_days = holding
            active.net_return = equity / active_equity - 1
            active.reason = reason
            trades.append(active)
            active = None
        if position and prior_position == 0:
            active_equity = equity
        rows.append({"date": date, "spread": row["spread"], "zscore": z, "position": position,
                     "gross_return": gross, "cost": borrow + turnover * friction,
                     "net_return": net, "equity": equity})
    return BacktestResult(pd.DataFrame(rows).set_index("date"), trades, cfg)
