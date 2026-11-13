"""Underlying asset daily price storage — one Parquet file per symbol.

Layout: data/underlying/{symbol}.parquet
Columns: date (yyyymmdd int), open, high, low, close, volume
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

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
