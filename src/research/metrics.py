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


def _calculate_series(result: BacktestResult, equity_column: str, return_column: str, trade_column: str) -> PerformanceMetrics:
    equity = result.equity[equity_column]
    returns = result.equity[return_column]
    total = float(equity.iloc[-1] / equity.iloc[0] - 1) if len(equity) else 0.0
    years = max(len(equity) / 252, 1 / 252)
    annual = float((1 + total) ** (1 / years) - 1) if total > -1 else -1.0
    volatility = float(returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 else 0.0
    sharpe = float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if returns.std(ddof=1) > 0 else 0.0
    drawdown = equity / equity.cummax() - 1
    trade_returns = np.array([getattr(trade, trade_column) for trade in result.trades], dtype=float)
    wins = trade_returns[trade_returns > 0]
    losses = trade_returns[trade_returns < 0]
    factor = float(wins.sum() / abs(losses.sum())) if len(losses) else (None if not len(wins) else float("inf"))
    return PerformanceMetrics(
        total, annual, volatility, sharpe, float(drawdown.min()) if len(drawdown) else 0,
        len(trade_returns), float((trade_returns > 0).mean()) if len(trade_returns) else 0,
        factor, float(trade_returns.mean()) if len(trade_returns) else 0,
        float(np.mean([t.holding_days for t in result.trades])) if result.trades else 0,
    )


def validation_verdict(metrics: PerformanceMetrics, fold_returns: list[float]) -> dict:
    """Conservative research gate; never treats a short sample as deployable."""
    reasons: list[str] = []
    if metrics.trade_count < 30:
        reasons.append("fewer_than_30_trades")
    if metrics.total_return <= 0:
        reasons.append("non_positive_oos_return")
    if metrics.max_drawdown <= -0.30:
        reasons.append("drawdown_above_30pct")
    if fold_returns and sum(value > 0 for value in fold_returns) <= len(fold_returns) / 2:
        reasons.append("minority_positive_walk_forward_folds")
    return {"decision": "RESEARCH_ONLY" if reasons else "PAPER_TRADE", "reasons": reasons}


def calculate(result: BacktestResult) -> PerformanceMetrics:
    return _calculate_series(result, "equity", "net_return", "net_return")


def scenario_metrics(result: BacktestResult) -> dict[str, PerformanceMetrics]:
    """Return a transparent cost waterfall for the same exact signals."""
    return {
        "gross": _calculate_series(result, "gross_equity", "gross_return", "gross_return"),
        "execution_only": _calculate_series(result, "execution_equity", "execution_return", "execution_return"),
        "net": calculate(result),
    }


def calculate_frame(frame, *, equity_column: str = "equity", return_column: str = "net_return") -> PerformanceMetrics:
    """Calculate portfolio-level path metrics when there is no single trade list."""
    equity = frame[equity_column]
    returns = frame[return_column]
    total = float(equity.iloc[-1] / equity.iloc[0] - 1) if len(equity) else 0.0
    years = max(len(equity) / 252, 1 / 252)
    annual = float((1 + total) ** (1 / years) - 1) if total > -1 else -1.0
    volatility = float(returns.std(ddof=1) * np.sqrt(252)) if len(returns) > 1 else 0.0
    sharpe = float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)) if returns.std(ddof=1) > 0 else 0.0
    drawdown = equity / equity.cummax() - 1
    return PerformanceMetrics(total, annual, volatility, sharpe, float(drawdown.min()) if len(drawdown) else 0.0, 0, 0.0, None, 0.0, 0.0)
