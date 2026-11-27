"""Repair clean parquet coverage from already-downloaded raw trade files."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.clean import cleaner
from src.storage import clean_store, raw_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)


@dataclass(frozen=True)
class CleanBackfillResult:
    total: int
    cleaned: int
    skipped: int
    empty: int
    failed: int


def _clean_one(ins_code: str, date_int: int, force: bool) -> str:
    if not force and clean_store.exists(ins_code, date_int):
        return "skipped"
    try:
        raw = raw_store.load(ins_code, date_int)
        if raw is None:
            return "empty"
        result = cleaner.clean(raw, ins_code, date_int)
        if result.df.empty:
            return "empty"
        clean_store.save(ins_code, date_int, result.df)
        return "cleaned"
    except Exception as exc:
        logger.warning("clean_backfill.failed", ins_code=ins_code, date=date_int, error=str(exc))
        return "failed"


async def run(*, concurrency: int = 8, force: bool = False) -> CleanBackfillResult:
    jobs: list[tuple[str, int]] = []
    for folder in settings.raw_dir.iterdir() if settings.raw_dir.exists() else []:
        if folder.is_dir():
            jobs.extend((folder.name, date_int) for date_int in raw_store.list_dates(folder.name))

    semaphore = asyncio.Semaphore(concurrency)
    counts = {"cleaned": 0, "skipped": 0, "empty": 0, "failed": 0}
    lock = asyncio.Lock()

    async def one(ins_code: str, date_int: int) -> None:
        async with semaphore:
            status = await asyncio.to_thread(_clean_one, ins_code, date_int, force)
        async with lock:
            counts[status] += 1
            done = sum(counts.values())
        if done % 1000 == 0:
            logger.info("clean_backfill.progress", done=done, total=len(jobs), **counts)

    await asyncio.gather(*(one(*job) for job in jobs))
    return CleanBackfillResult(total=len(jobs), **counts)
