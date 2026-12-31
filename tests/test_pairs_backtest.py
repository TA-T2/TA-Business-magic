import numpy as np
import pandas as pd

from src.research.backtest import BacktestConfig, run
from src.research.metrics import scenario_metrics
from src.research.adaptive_portfolio import inverse_volatility_weights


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


def test_cost_waterfall_and_scenario_columns_are_consistent():
    baseline = np.tile([-0.01, 0.01], 10)
    spread = np.r_[baseline, 1.0, np.zeros(10)]
    result = run(_frame(spread), 0, 1, BacktestConfig(lookback=10, entry_z=2, exit_z=.5, stop_z=200))
    scenarios = scenario_metrics(result)
    assert {"gross", "execution_only", "net"} == set(scenarios)
    assert "gross_equity" in result.equity and "execution_equity" in result.equity
    assert scenarios["gross"].total_return >= scenarios["execution_only"].total_return >= scenarios["net"].total_return


def test_dynamic_beta_uses_a_valid_trailing_series():
    spread = np.sin(np.linspace(0, 12, 80)) * 0.02
    result = run(_frame(spread), 0, 1, BacktestConfig(lookback=10, beta_lookback=15, dynamic_beta=True, entry_z=1.5, exit_z=.5, stop_z=4))
    assert result.equity["beta"].notna().all()


def test_inverse_volatility_weights_are_capped_and_normalized():
    weights = inverse_volatility_weights({"quiet": .10, "medium": .20, "loud": .40}, max_weight=.5)
    assert abs(sum(weights.values()) - 1) < 1e-9
    assert weights["quiet"] > weights["medium"] > weights["loud"]
    assert max(weights.values()) <= .5
