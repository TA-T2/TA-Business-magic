"""End-to-end pipeline runner for a single instrument.

Coordinates: crawl → clean → store clean data.
Can be run per instrument or in batch.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date as _date, timedelta

import jdatetime
import httpx

from src.clean import cleaner, quality
from src.crawl.crawler import Crawler, trading_days_since
from src.crawl.crawler import HEADERS
from src.discovery.registry import InstrumentRegistry
from src.storage import clean_store, raw_store
from src.storage import option_daily_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

# Start from 1402/01/01 (Jalali) = 2023/03/21
_START_DATE = jdatetime.date(1402, 1, 1).togregorian()
_ALL_DAYS: tuple[_date, list[int]] | None = None


def _all_trading_days() -> list[int]:
    global _ALL_DAYS
    today = _date.today()
    if _ALL_DAYS is None or _ALL_DAYS[0] != today:
        _ALL_DAYS = (today, trading_days_since(_START_DATE))
    return _ALL_DAYS[1]


def _date_range_for_instrument(expiry_date: int) -> list[int]:
    """Trading days to crawl for one instrument.

    With a known expiry: crawl from ~1.5 years before expiry to 2 weeks after.
    This covers the typical 3-6 month issuance window with margin.
    Unknown expiry (0): fall back to full range from 1402/01/01.
    """
    all_days = _all_trading_days()
    if not expiry_date:
        return all_days

    s = str(expiry_date)
    exp = _date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    low  = exp - timedelta(days=560)   # ~400 trading days ≈ 1.5 years before
    high = exp + timedelta(days=14)    # small buffer after expiry

    def to_date(d: int) -> _date:
        s = str(d)
        return _date(int(s[:4]), int(s[4:6]), int(s[6:8]))

    return [d for d in all_days if low <= to_date(d) <= high]


@dataclass
class PipelineResult:
    ins_code: str
    crawled: int
    skipped: int
    failed: int
    cleaned: int
    quality_issues: int


async def run_instrument(
    ins_code: str,
    skip_existing: bool = True,
    expiry_date: int = 0,
) -> PipelineResult:
    """Run the full pipeline for one instrument."""
    crawler = Crawler()
    dates = await _traded_dates(ins_code, expiry_date)

    logger.info("pipeline.start", ins_code=ins_code, total_dates=len(dates))

    counts = await crawler.crawl_instrument(ins_code, dates, skip_existing=skip_existing)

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


async def _traded_dates(ins_code: str, expiry_date: int = 0) -> list[int]:
    """Use TSETMC's daily index to request only days that contain trades.

    This replaces hundreds of speculative per-day requests with one index
    request. If the index itself is unavailable, the conservative calendar
    range remains the fallback so coverage never depends on this optimization.
    """
    url = f"{settings.tsetmc_base}/api/ClosingPrice/GetClosingPriceDailyList/{ins_code}/0"
    try:
        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=max(settings.crawl_timeout, 30),
            follow_redirects=True,
            trust_env=not settings.bypass_proxy,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            rows = response.json().get("closingPriceDaily") or []
        option_daily_store.save(ins_code, rows)
        dates = sorted({
            int(row.get("dEven") or 0)
            for row in rows
            if int(row.get("dEven") or 0) > 0 and float(row.get("zTotTran") or 0) > 0
        })
        logger.info("pipeline.daily_index", ins_code=ins_code, traded_dates=len(dates), indexed_dates=len(rows))
        return dates
    except Exception as exc:
        logger.warning("pipeline.daily_index_failed", ins_code=ins_code, error=str(exc))
        return _date_range_for_instrument(expiry_date)


async def run_all(
    limit: int | None = None,
    concurrency: int = 10,
) -> list[PipelineResult]:
    """Run pipeline for all instruments — parallel with semaphore."""
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all()

    # Finish never-started instruments first. Resume manifests make already
    # processed instruments cheap, but putting them last removes thousands of
    # directory scans before useful work begins after a restart.
    instruments.sort(key=lambda inst: (settings.raw_dir / inst.ins_code).exists())

    if limit:
        instruments = instruments[:limit]

    logger.info(
        "pipeline.batch_start",
        total=len(instruments),
        concurrency=concurrency,
    )

    sem = asyncio.Semaphore(concurrency)
    done = [0]

    async def run_one(inst) -> PipelineResult:
        async with sem:
            r = await run_instrument(
                inst.ins_code,
                expiry_date=inst.expiry_date,
            )
            done[0] += 1
            if done[0] % 50 == 0:
                logger.info(
                    "pipeline.batch_progress",
                    done=done[0],
                    total=len(instruments),
                )
            return r

    results = await asyncio.gather(*[run_one(i) for i in instruments])

    total_crawled = sum(r.crawled for r in results)
    total_cleaned = sum(r.cleaned for r in results)
    logger.info(
        "pipeline.batch_done",
        total=len(results),
        crawled=total_crawled,
        cleaned=total_cleaned,
    )
    return list(results)
