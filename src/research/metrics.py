"""Performance and risk metrics for pair backtests."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from src.research.backtest import BacktestResult


@dataclass(frozen=True)
class PerformanceMetrics:
    total_return: float
    annual_return: float
    annual_volatility: float
    sharpe: float
    max_drawdown: float
    trade_count: int
    win_rate: float
    profit_factor: float | None
    average_trade: float
    average_holding_days: float

    def to_dict(self) -> dict:
        return asdict(self)


def calculate(result: BacktestResult) -> PerformanceMetrics:
    equity = result.equity["equity"]
    returns = result.equity["net_return"]
    total = float(equity.iloc[-1] / equity.iloc[0] - 1) if len(equity) else 0.0
    years = max(len(equity) / 252, 1 / 252)
    annual = float((1 + total) ** (1 / years) - 1) if total > -1 else -1.0
    volatility = float(returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 else 0.0
    sharpe = float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if returns.std(ddof=1) > 0 else 0.0
    drawdown = equity / equity.cummax() - 1
    trade_returns = np.array([trade.net_return for trade in result.trades], dtype=float)
    wins = trade_returns[trade_returns > 0]
    losses = trade_returns[trade_returns < 0]
    factor = float(wins.sum() / abs(losses.sum())) if len(losses) else (None if not len(wins) else float("inf"))
    return PerformanceMetrics(
        total, annual, volatility, sharpe, float(drawdown.min()) if len(drawdown) else 0,
        len(trade_returns), float((trade_returns > 0).mean()) if len(trade_returns) else 0,
        factor, float(trade_returns.mean()) if len(trade_returns) else 0,
        float(np.mean([t.holding_days for t in result.trades])) if result.trades else 0,
    )
