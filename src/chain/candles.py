"""Candle builder from tick data.

Builds OHLCV candles at any timeframe from a tick DataFrame.
Supported resolutions: 1T, 5T, 15T, 30T, 1H (pandas offset aliases).
"""
from __future__ import annotations

import pandas as pd

VALID_RESOLUTIONS = {"1T", "5T", "15T", "30T", "1H", "1D"}


def build_candles(ticks: pd.DataFrame, resolution: str = "5T") -> pd.DataFrame:
    """Resample tick data into OHLCV candles.

    Args:
        ticks: Clean tick DataFrame with ts_tehran, price, volume columns.
        resolution: Pandas offset alias. e.g. '5T' = 5 minutes.

    Returns:
        DataFrame with columns: ts, open, high, low, close, volume, trades.
    """
    if ticks.empty:
        return pd.DataFrame(columns=["ts", "open", "high", "low", "close", "volume", "trades"])

    if resolution not in VALID_RESOLUTIONS:
        raise ValueError(f"resolution must be one of {VALID_RESOLUTIONS}")

    df = ticks.copy()
    df = df.set_index("ts_tehran").sort_index()

    ohlcv = df["price"].resample(resolution).ohlc()
    ohlcv["volume"] = df["volume"].resample(resolution).sum()
    ohlcv["trades"] = df["volume"].resample(resolution).count()

    ohlcv = ohlcv.dropna(subset=["open"])
    ohlcv = ohlcv.reset_index().rename(columns={"ts_tehran": "ts"})

    return ohlcv
