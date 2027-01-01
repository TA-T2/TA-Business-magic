import pandas as pd

from src.research import options_pairs


def test_option_series_normalizes_timezone_and_respects_expiry(monkeypatch):
    monkeypatch.setattr(
        options_pairs.option_daily_store,
        "candles",
        lambda _code, _resolution: [
            {"ts": "2024-01-01T00:00:00+00:00", "close": 10},
            {"ts": "2024-01-02T00:00:00+00:00", "close": 0},
            {"ts": "2024-01-03T00:00:00+00:00", "close": 12},
        ],
    )

    series = options_pairs.option_series("call", 20240102)

    assert list(series.index) == [pd.Timestamp("2024-01-01")]
    assert series.iloc[0] == 10


def test_selection_evaluates_every_call_put_combination(monkeypatch):
    def fake_pair(call, put, expiry, estimation, signal):
        return {
            "call_code": call,
            "put_code": put,
            "valid_for_signal": True,
            "strategies": {"single": {}, "staged": {}},
        }

    monkeypatch.setattr(options_pairs, "analyze_pair", fake_pair)
    result = options_pairs.analyze_selection(["c1", "c2"], ["p1", "p2", "p3"], 20250101, 60, 20, "staged")

    assert result["pair_count"] == 6
    assert result["valid_count"] == 6
    assert result["pairs"][-1]["call_code"] == "c2"
    assert result["pairs"][-1]["put_code"] == "p3"


def test_staged_strategy_scales_and_returns_to_flat():
    index = pd.date_range("2025-01-01", periods=6, freq="D")
    frame = pd.DataFrame(
        {
            "zscore": [0.0, 1.1, 2.1, 3.1, 0.0, 0.0],
            "spread": [0.0, 1.1, 2.1, 3.1, 0.0, 0.0],
            "mean": [0.0] * 6,
            "std": [1.0] * 6,
            "call_price": [10.0, 10.2, 10.4, 10.6, 10.1, 10.0],
            "put_price": [10.0] * 6,
            "call_return": [0.0, 0.02, 0.0196, 0.0192, -0.0472, -0.0099],
            "put_return": [0.0] * 6,
        },
        index=index,
    )

    result = options_pairs._run_strategy(frame, beta=1.0, strategy="staged")

    assert result["trades"][0]["stages"] == 3
    assert result["trades"][0]["exit_date"] == "2025-01-05"
    assert result["points"][3]["budget_used"] > result["points"][1]["budget_used"]
