import pandas as pd

from src.storage.underlying_store import add_adjusted_prices


def test_backward_adjustment_uses_exchange_reference_price():
    raw = pd.DataFrame(
        {
            "date": [20240101, 20240102, 20240103],
            "open": [95, 48, 52],
            "high": [105, 52, 56],
            "low": [90, 47, 51],
            "close": [100, 50, 55],
            "previous": [95, 50, 50],
            "volume": [10, 20, 30],
        }
    )
    adjusted = add_adjusted_prices(raw)
    assert adjusted.loc[0, "adjustment_factor"] == 0.5
    assert adjusted.loc[0, "adj_close"] == 50
    assert adjusted.loc[1, "adj_close"] == 50
    assert adjusted.loc[2, "adj_close"] == 55


def test_small_reference_noise_does_not_trigger_adjustment():
    raw = pd.DataFrame(
        {
            "date": [1, 2], "open": [100, 101], "high": [100, 101],
            "low": [100, 101], "close": [100, 101],
            "previous": [100, 99], "volume": [1, 1],
        }
    )
    adjusted = add_adjusted_prices(raw)
    assert adjusted["adjustment_factor"].tolist() == [1.0, 1.0]
