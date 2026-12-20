import numpy as np
import pandas as pd

from src.research.backtest import BacktestConfig, run


def _frame(spread: np.ndarray) -> pd.DataFrame:
    x = np.linspace(4, 4.2, len(spread))
    y = x + spread
    index = pd.date_range("2020-01-01", periods=len(spread), freq="D")
    return pd.DataFrame({"log_x": x, "log_y": y, "price_x": np.exp(x), "price_y": np.exp(y)}, index=index)


def test_signal_uses_only_prior_observations():
    baseline = np.tile([-0.01, 0.01], 10)
    spread = np.r_[baseline, 1.0, np.zeros(10)]
    result = run(_frame(spread), 0, 1, BacktestConfig(lookback=10, entry_z=2, exit_z=.5, stop_z=200))
    event = result.equity.iloc[20]
    assert event.zscore > 2
    assert event.position == -1


def test_round_trip_costs_reduce_equity():
    baseline = np.tile([-0.01, 0.01], 10)
    spread = np.r_[baseline, 1.0, np.zeros(10)]
    free = run(_frame(spread), 0, 1, BacktestConfig(lookback=10, entry_z=2, exit_z=.5, stop_z=200, commission_bps=0, slippage_bps=0, annual_borrow_rate=0))
    costly = run(_frame(spread), 0, 1, BacktestConfig(lookback=10, entry_z=2, exit_z=.5, stop_z=200, commission_bps=20, slippage_bps=20, annual_borrow_rate=.3))
    assert costly.equity.equity.iloc[-1] < free.equity.equity.iloc[-1]
    assert costly.trades[0].reason == "mean_reversion"
