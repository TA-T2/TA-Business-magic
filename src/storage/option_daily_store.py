"""Compact daily OHLCV baseline for every option contract."""
from __future__ import annotations

import gzip
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.utils.settings import settings


def save(ins_code: str, rows: list[dict]) -> None:
    settings.option_daily_dir.mkdir(parents=True, exist_ok=True)
    path = settings.option_daily_dir / f"{ins_code}.json.gz"
    fd, temporary = tempfile.mkstemp(prefix=f".{ins_code}.", suffix=".tmp", dir=settings.option_daily_dir)
    os.close(fd)
    try:
        with gzip.open(temporary, "wt", encoding="utf-8") as handle:
            json.dump(rows, handle, ensure_ascii=False, separators=(",", ":"))
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def load(ins_code: str) -> list[dict]:
    path = settings.option_daily_dir / f"{ins_code}.json.gz"
    if not path.exists():
        return []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            rows = json.load(handle)
        return rows if isinstance(rows, list) else []
    except (OSError, EOFError, json.JSONDecodeError):
        return []


@dataclass(frozen=True)
class Coverage:
    files: int
    with_trades: int
    empty: int
    corrupt: int


@dataclass(frozen=True)
class InstrumentCoverage:
    audited: bool
    traded_days: int
    indexed_days: int
    corrupt: bool


def inspect(ins_code: str) -> InstrumentCoverage:
    path = settings.option_daily_dir / f"{ins_code}.json.gz"
    if not path.exists():
        return InstrumentCoverage(False, 0, 0, False)
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            rows = json.load(handle)
        if not isinstance(rows, list):
            return InstrumentCoverage(True, 0, 0, True)
        traded = sum(1 for row in rows if float(row.get("zTotTran") or 0) > 0)
        return InstrumentCoverage(True, traded, len(rows), False)
    except (OSError, EOFError, json.JSONDecodeError, TypeError, ValueError):
        return InstrumentCoverage(True, 0, 0, True)


def coverage() -> Coverage:
    files = with_trades = empty = corrupt = 0
    if not settings.option_daily_dir.exists():
        return Coverage(0, 0, 0, 0)
    for path in settings.option_daily_dir.glob("*.json.gz"):
        files += 1
        status = inspect(path.name.removesuffix(".json.gz"))
        if status.corrupt:
            corrupt += 1
        elif status.traded_days:
            with_trades += 1
        else:
            empty += 1
    return Coverage(files, with_trades, empty, corrupt)


def candles(ins_code: str, resolution: str = "1D") -> list[dict]:
    rows = load(ins_code)
    records = []
    for row in rows:
        date_int = int(row.get("dEven") or 0)
        if date_int <= 0 or float(row.get("zTotTran") or 0) <= 0:
            continue
        stamp = pd.to_datetime(str(date_int), format="%Y%m%d", errors="coerce")
        close = float(row.get("pClosing") or row.get("pDrCotVal") or 0)
        first = float(row.get("priceFirst") or close)
        records.append({
            "ts": stamp,
            "open": first or close,
            "high": float(row.get("priceMax") or close),
            "low": float(row.get("priceMin") or close),
            "close": close,
            "volume": float(row.get("qTotTran5J") or 0),
            "trades": float(row.get("zTotTran") or 0),
        })
    if not records:
        return []
    frame = pd.DataFrame(records).dropna(subset=["ts"]).sort_values("ts").set_index("ts")
    rules = {"1D": None, "1W": "W", "1M": "ME"}
    if resolution not in rules:
        raise ValueError("daily baseline supports 1D, 1W and 1M")
    rule = rules[resolution]
    if rule:
        frame = frame.resample(rule).agg({
            "open": "first", "high": "max", "low": "min", "close": "last",
            "volume": "sum", "trades": "sum",
        }).dropna(subset=["close"])
    frame = frame.reset_index()
    frame["ts"] = frame["ts"].dt.strftime("%Y-%m-%dT12:30:00+03:30")
    return frame.to_dict(orient="records")
