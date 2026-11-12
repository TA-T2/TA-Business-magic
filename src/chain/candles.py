"""Candle builder from tick data.

Builds OHLCV candles at any timeframe from a tick DataFrame.
Supported resolutions: 1T, 5T, 15T, 30T, 1H (pandas offset aliases).
"""
from __future__ import annotations

import pandas as pd

# Public-facing resolution names (what the API/frontend use) mapped to
# pandas resample offset aliases. 'T'/'H' were deprecated in pandas 2.2 and
# removed in pandas 3.0 in favor of 'min'/'h' — mapping explicitly here
# keeps us working across pandas versions and lets the API accept 1W/1M,
# which the frontend's timeframe buttons send but plain pandas aliases
# alone wouldn't validate against.
_RESOLUTION_MAP = {
    "1T": "1min", "5T": "5min", "15T": "15min", "30T": "30min",
    "1H": "1h", "1D": "1D", "1W": "1W", "1M": "1ME",
}
VALID_RESOLUTIONS = set(_RESOLUTION_MAP)


def build_candles(ticks: pd.DataFrame, resolution: str = "5T") -> pd.DataFrame:
    """Resample tick data into OHLCV candles.

    Args:
        ticks: Clean tick DataFrame with ts_tehran, price, volume columns.
        resolution: One of VALID_RESOLUTIONS, e.g. '5T' = 5 minutes, '1D' = daily.

    Returns:
        DataFrame with columns: ts, open, high, low, close, volume, trades.
    """
    if ticks.empty:
        return pd.DataFrame(columns=["ts", "open", "high", "low", "close", "volume", "trades"])

    if resolution not in VALID_RESOLUTIONS:
        raise ValueError(f"resolution must be one of {VALID_RESOLUTIONS}")

    df = ticks.copy()
    df = df.set_index("ts_tehran").sort_index()

    offset = _RESOLUTION_MAP[resolution]
    ohlcv = df["price"].resample(offset).ohlc()
    ohlcv["volume"] = df["volume"].resample(offset).sum()
    ohlcv["trades"] = df["volume"].resample(offset).count()

    ohlcv = ohlcv.dropna(subset=["open"])
    ohlcv = ohlcv.reset_index().rename(columns={"ts_tehran": "ts"})

    return ohlcv
