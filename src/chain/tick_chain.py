"""Continuous tick chain builder.

Loads multiple days of clean tick data and assembles them into a
single sorted DataFrame — the "chain" used for analysis and candle building.
"""
from __future__ import annotations

import pandas as pd

from src.storage import clean_store


def build(ins_code: str, start_date: int, end_date: int) -> pd.DataFrame:
    """Load and merge clean tick data across a date range.

    Returns a single DataFrame sorted by ts_tehran ascending.
    Empty DataFrame if no data found.
    """
    df = clean_store.load_range(ins_code, start_date, end_date)
    if df.empty:
        return df

    df = df.sort_values("ts_tehran").reset_index(drop=True)
    return df


def build_all(ins_code: str) -> pd.DataFrame:
    """Load all available clean data for an instrument."""
    dates = clean_store.list_dates(ins_code)
    if not dates:
        return pd.DataFrame()
    return build(ins_code, dates[0], dates[-1])
