"""Tests for the OHLCV candle builder."""
import pandas as pd
import pytest

from src.chain.candles import build_candles


def _ticks(rows):
    """rows: list of (ts_str, price, volume)"""
    df = pd.DataFrame(rows, columns=["ts_tehran", "price", "volume"])
    df["ts_tehran"] = pd.to_datetime(df["ts_tehran"])
    return df


def test_build_candles_empty_input():
    out = build_candles(pd.DataFrame(), "5T")
    assert out.empty
    assert list(out.columns) == ["ts", "open", "high", "low", "close", "volume", "trades"]


def test_build_candles_invalid_resolution_raises():
    df = _ticks([("2024-01-01 09:00:00", 100, 1)])
    with pytest.raises(ValueError):
        build_candles(df, "7X")


def test_build_candles_ohlc_correctness():
    # All in the same 5-minute bucket: 09:00-09:05
    df = _ticks([
        ("2024-01-01 09:00:00", 100, 1),
        ("2024-01-01 09:01:00", 110, 2),
        ("2024-01-01 09:02:00", 90,  3),
        ("2024-01-01 09:04:00", 105, 4),
    ])
    out = build_candles(df, "5T")
    assert len(out) == 1
    row = out.iloc[0]
    assert row["open"] == 100
    assert row["high"] == 110
    assert row["low"] == 90
    assert row["close"] == 105
    assert row["volume"] == 10
    assert row["trades"] == 4


def test_build_candles_separates_buckets():
    df = _ticks([
        ("2024-01-01 09:00:00", 100, 1),
        ("2024-01-01 09:06:00", 200, 1),
    ])
    out = build_candles(df, "5T")
    assert len(out) == 2
    assert out.iloc[0]["close"] == 100
    assert out.iloc[1]["close"] == 200


def test_build_candles_accepts_weekly_and_monthly():
    # The frontend's timeframe buttons send these — must not raise.
    df = _ticks([
        ("2024-01-01 09:00:00", 100, 1),
        ("2024-02-01 09:00:00", 110, 1),
    ])
    assert not build_candles(df, "1W").empty
    assert not build_candles(df, "1M").empty
