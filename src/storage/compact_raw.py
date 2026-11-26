"""Migrate legacy one-file-per-empty-day markers into compact manifests."""
from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from pathlib import Path

from src.storage import raw_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)


@dataclass
class CompactResult:
    instruments: int = 0
    empty_files: int = 0
    kept_files: int = 0
    invalid_files: int = 0
    logical_bytes_removed: int = 0


def compact(dry_run: bool = False) -> CompactResult:
    """Remove only verified empty raw responses; preserve every real trade."""
    result = CompactResult()
    if not settings.raw_dir.exists():
        return result

    for folder in sorted(settings.raw_dir.iterdir()):
        if not folder.is_dir():
            continue
        result.instruments += 1
        empty_dates = raw_store.load_empty_dates(folder.name)
        changed = False

        for path in folder.glob("*.json.gz"):
            if path.name == "_empty_dates.json.gz":
                continue
            try:
                date_int = int(path.name.split(".")[0])
                with gzip.open(path, "rt", encoding="utf-8") as f:
                    payload = json.load(f)
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                result.invalid_files += 1
                continue

            if payload.get("tradeHistory"):
                result.kept_files += 1
                continue

            empty_dates.add(date_int)
            result.empty_files += 1
            result.logical_bytes_removed += path.stat().st_size
            changed = True
            if not dry_run:
                path.unlink()

        if changed and not dry_run:
            raw_store.save_empty_dates(folder.name, empty_dates)

        if result.instruments % 100 == 0:
            logger.info(
                "raw_compact.progress",
                instruments=result.instruments,
                empty_files=result.empty_files,
            )

    logger.info("raw_compact.done", dry_run=dry_run, **result.__dict__)
    return result
