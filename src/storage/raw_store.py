"""Raw data storage — gzipped JSON files, one per (insCode, date).

Layout:  data/raw/{insCode}/{yyyymmdd}.json.gz
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from src.utils.settings import settings


def raw_path(ins_code: str, date_int: int) -> Path:
    return settings.raw_dir / ins_code / f"{date_int}.json.gz"


def save(ins_code: str, date_int: int, data: dict) -> Path:
    path = raw_path(ins_code, date_int)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return path


def load(ins_code: str, date_int: int) -> dict | None:
    path = raw_path(ins_code, date_int)
    if not path.exists():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def exists(ins_code: str, date_int: int) -> bool:
    return raw_path(ins_code, date_int).exists()


def list_dates(ins_code: str) -> list[int]:
    """Return all dates we have raw data for, sorted ascending."""
    folder = settings.raw_dir / ins_code
    if not folder.exists():
        return []
    dates = []
    for f in folder.glob("*.json.gz"):
        try:
            dates.append(int(f.name.split(".")[0]))
        except ValueError:
            pass
    return sorted(dates)
