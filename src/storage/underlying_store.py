"""Underlying asset daily price storage — one Parquet file per symbol.

Layout: data/underlying/{symbol}.parquet
Columns: date, OHLC, previous, volume and backward-adjusted OHLC.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import numpy as np

from src.utils.settings import settings


def underlying_dir() -> Path:
    return settings.data_dir / "underlying"


def path(symbol: str) -> Path:
    return underlying_dir() / f"{symbol}.parquet"


def save(symbol: str, df: pd.DataFrame) -> Path:
    p = path(symbol)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(p, index=False)
    return p


def load(symbol: str) -> pd.DataFrame | None:
    p = path(symbol)
    if not p.exists():
        return None
    return pd.read_parquet(p)


def exists(symbol: str) -> bool:
    return path(symbol).exists()


def add_adjusted_prices(df: pd.DataFrame, tolerance: float = 0.02) -> pd.DataFrame:
    """Backward-adjust OHLC from TSETMC's ex-event reference price.

    On a corporate-action day ``previous`` is the exchange-adjusted reference
    for yesterday.  Comparing it with the prior raw close gives the exact
    backward factor without guessing from a large price jump.
    """
    out = df.sort_values("date").reset_index(drop=True).copy()
    if out.empty:
        return out
    factor = np.ones(len(out), dtype=float)
    cumulative = 1.0
    closes = pd.to_numeric(out["close"], errors="coerce").to_numpy(float)
    previous = pd.to_numeric(out.get("previous", out["close"]), errors="coerce").to_numpy(float)
    for i in range(len(out) - 1, 0, -1):
        prior_close = closes[i - 1]
        reference = previous[i]
        if prior_close > 0 and reference > 0:
            ratio = reference / prior_close
            if abs(ratio - 1.0) > tolerance:
                cumulative *= ratio
        factor[i - 1] = cumulative
    for column in ("open", "high", "low", "close"):
        values = pd.to_numeric(out[column], errors="coerce").to_numpy(float)
        out[f"adj_{column}"] = np.where(values > 0, values * factor, np.nan)
    out["adjustment_factor"] = factor
    return out
