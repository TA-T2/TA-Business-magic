"""Clean raw tick data from TSETMC.

Takes raw JSON (as loaded from raw_store) and produces a clean DataFrame:
- Parses hEven → proper timestamps (Tehran TZ + UTC)
- Sorts oldest-first
- Drops bad rows
- Renames fields to snake_case
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytz

from src.utils.datetime_utils import heven_to_datetime

TEHRAN_TZ = pytz.timezone("Asia/Tehran")


class CleanResult:
    def __init__(self, df: pd.DataFrame, dropped: int, reason: str = "") -> None:
        self.df = df
        self.dropped = dropped
        self.reason = reason


def clean(raw: dict, ins_code: str, date_int: int) -> CleanResult:
    """Clean a raw TSETMC trade history response.

    Returns a CleanResult with the DataFrame and drop count.
    """
    trades = raw.get("tradeHistory") or []

    if not trades:
        return CleanResult(pd.DataFrame(), 0, "empty")

    df = pd.DataFrame(trades)
    original_len = len(df)

    # Rename known TSETMC fields
    rename_map = {
        "hEven": "h_even",
        "pTran": "price",
        "qTitTran": "volume",
        "nTran": "trade_id",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    # We need at least these columns
    required = {"h_even", "price", "volume"}
    missing = required - set(df.columns)
    if missing:
        return CleanResult(pd.DataFrame(), original_len, f"missing columns: {missing}")

    # Drop rows where core fields are null or zero
    before = len(df)
    df = df.dropna(subset=["h_even", "price", "volume"])
    df = df[df["price"] > 0]
    df = df[df["volume"] > 0]
    dropped = original_len - len(df)

    # Parse hEven → datetime
    df["h_even"] = df["h_even"].astype(int)
    df["ts_tehran"] = df["h_even"].apply(
        lambda h: heven_to_datetime(date_int, h)
    )
    df["ts_utc"] = df["ts_tehran"].apply(lambda dt: dt.astimezone(pytz.utc))

    # Sort oldest first (PDF says trades come newest-first from API)
    df = df.sort_values("ts_tehran").reset_index(drop=True)

    # Keep clean columns
    keep = ["ts_tehran", "ts_utc", "h_even", "price", "volume"]
    if "trade_id" in df.columns:
        keep = ["trade_id"] + keep
    df = df[keep]

    return CleanResult(df, dropped)
