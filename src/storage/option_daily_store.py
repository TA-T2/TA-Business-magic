"""Compact daily OHLCV baseline for every option contract."""
from __future__ import annotations

import gzip
import json

import pandas as pd

from src.utils.settings import settings


def save(ins_code: str, rows: list[dict]) -> None:
    settings.option_daily_dir.mkdir(parents=True, exist_ok=True)
    path = settings.option_daily_dir / f"{ins_code}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False, separators=(",", ":"))


def load(ins_code: str) -> list[dict]:
    path = settings.option_daily_dir / f"{ins_code}.json.gz"
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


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
