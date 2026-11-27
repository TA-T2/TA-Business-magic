"""Clean data storage — Parquet files, one per (insCode, date).

Layout:  data/clean/{insCode}/{yyyymmdd}.parquet
"""
from __future__ import annotations

from pathlib import Path
import os

import pandas as pd

from src.utils.settings import settings


def clean_path(ins_code: str, date_int: int) -> Path:
    return settings.clean_dir / ins_code / f"{date_int}.parquet"


def save(ins_code: str, date_int: int, df: pd.DataFrame) -> Path:
    path = clean_path(ins_code, date_int)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        df.to_parquet(temporary, index=False)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def load(ins_code: str, date_int: int) -> pd.DataFrame | None:
    path = clean_path(ins_code, date_int)
    if not path.exists():
        return None
    return pd.read_parquet(path)


def exists(ins_code: str, date_int: int) -> bool:
    return clean_path(ins_code, date_int).exists()


def list_dates(ins_code: str) -> list[int]:
    folder = settings.clean_dir / ins_code
    if not folder.exists():
        return []
    dates = []
    for f in folder.glob("*.parquet"):
        try:
            dates.append(int(f.stem))
        except ValueError:
            pass
    return sorted(dates)


def load_range(ins_code: str, start: int, end: int) -> pd.DataFrame:
    """Load and concatenate clean data for a date range."""
    frames = []
    for d in list_dates(ins_code):
        if start <= d <= end:
            df = load(ins_code, d)
            if df is not None and not df.empty:
                frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)
