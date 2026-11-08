"""End-to-end pipeline runner for a single instrument.

Coordinates: crawl → clean → store clean data.
Can be run per instrument or in batch.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.clean import cleaner, quality
from src.crawl.crawler import Crawler, trading_days_since
from src.discovery.registry import InstrumentRegistry
from src.storage import clean_store, raw_store
from src.utils.logger import get_logger
from src.utils.settings import settings

from datetime import date
import jdatetime

logger = get_logger(__name__)

# Start from 1402/01/01 (Jalali) = 2023/03/21
_START_DATE = jdatetime.date(1402, 1, 1).togregorian()


@dataclass
class PipelineResult:
    ins_code: str
    crawled: int
    skipped: int
    failed: int
    cleaned: int
    quality_issues: int


async def run_instrument(ins_code: str, skip_existing: bool = True) -> PipelineResult:
    """Run the full pipeline for one instrument."""
    crawler = Crawler()
    dates = trading_days_since(_START_DATE)

    logger.info("pipeline.start", ins_code=ins_code, total_dates=len(dates))

    counts = await crawler.crawl_instrument(ins_code, dates, skip_existing=skip_existing)

    # Clean all raw days that don't have clean data yet
    cleaned = 0
    quality_issues = 0

    for date_int in raw_store.list_dates(ins_code):
        if skip_existing and clean_store.exists(ins_code, date_int):
            continue

        raw = raw_store.load(ins_code, date_int)
        if raw is None:
            continue

        result = cleaner.clean(raw, ins_code, date_int)
        report = quality.check(result.df, ins_code, date_int, result.dropped)

        if report.has_data:
            clean_store.save(ins_code, date_int, result.df)
            cleaned += 1

        if report.issues:
            quality_issues += 1
            logger.debug(
                "pipeline.quality_issues",
                ins_code=ins_code,
                date=date_int,
                issues=report.issues,
            )

    logger.info(
        "pipeline.done",
        ins_code=ins_code,
        crawled=counts["fetched"],
        skipped=counts["skipped"],
        failed=counts["failed"],
        cleaned=cleaned,
    )

    return PipelineResult(
        ins_code=ins_code,
        crawled=counts["fetched"],
        skipped=counts["skipped"],
        failed=counts["failed"],
        cleaned=cleaned,
        quality_issues=quality_issues,
    )


async def run_all(limit: int | None = None) -> list[PipelineResult]:
    """Run pipeline for all instruments in the registry."""
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all()

    if limit:
        instruments = instruments[:limit]

    logger.info("pipeline.batch_start", total=len(instruments))

    results = []
    for inst in instruments:
        r = await run_instrument(inst.ins_code)
        results.append(r)

    return results
