"""Flat-queue crawler: shares one httpx client + one global semaphore.

Architecture difference vs Crawler:
  Old: 20 instruments × sequential dates = 20 req/s effective
  New: semaphore(N) across ALL (ins_code, date) pairs = N req/s effective

This module provides run_all_fast() used by `python main.py run-all-fast`.
The original run_all() is untouched as a baseline.
"""
from __future__ import annotations

import asyncio
import gzip
import json
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from src.crawl.crawler import HEADERS, raw_path
from src.storage import option_daily_store, raw_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

_RETRY_ATTEMPTS = 3
_RETRY_BACKOFF = 2.0


class _RateGate:
    def __init__(self, requests_per_second: float) -> None:
        self.interval = 1 / max(requests_per_second, 0.1)
        self.lock = asyncio.Lock()
        self.next_slot = 0.0

    async def wait(self) -> None:
        async with self.lock:
            now = time.monotonic()
            delay = max(0.0, self.next_slot - now)
            if delay:
                await asyncio.sleep(delay)
            self.next_slot = max(now, self.next_slot) + self.interval


@dataclass
class FastResult:
    fetched: int
    skipped: int
    failed: int
    instruments: int


def _indexed_trading_dates(ins_code: str) -> list[int]:
    """Return exact traded dates from the complete daily baseline."""
    return sorted({
        int(row.get("dEven") or 0)
        for row in option_daily_store.load(ins_code)
        if int(row.get("dEven") or 0) > 0
        and float(row.get("zTotTran") or 0) > 0
    })


async def _fetch_one(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    rate_gate: _RateGate,
    ins_code: str,
    date_int: int,
    path: Path,
    counters: dict,
    empty_dates: set[int],
) -> None:
    async with sem:
        url = (
            f"{settings.tsetmc_base}/api/Trade/GetTradeHistory"
            f"/{ins_code}/{date_int}/false"
        )
        for attempt in range(1, _RETRY_ATTEMPTS + 1):
            try:
                await rate_gate.wait()
                resp = await client.get(url)

                if resp.status_code == 404:
                    empty_dates.add(date_int)
                    counters["fetched"] += 1
                    return

                if resp.status_code in (429, 500, 502, 503, 504):
                    wait = _RETRY_BACKOFF * (2 ** (attempt - 1))
                    logger.warning("fast.rate_limited", ins_code=ins_code, date=date_int, wait=wait)
                    await asyncio.sleep(wait)
                    continue

                resp.raise_for_status()
                data = resp.json()
                if not (data.get("tradeHistory") or []):
                    empty_dates.add(date_int)
                    counters["fetched"] += 1
                    return
                _save(path, data)
                counters["fetched"] += 1
                return

            except httpx.HTTPStatusError as exc:
                logger.warning("fast.http_error", ins_code=ins_code, date=date_int, status=exc.response.status_code)
                break

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                wait = _RETRY_BACKOFF * (2 ** (attempt - 1))
                logger.warning("fast.network_error", ins_code=ins_code, date=date_int, attempt=attempt, wait=wait)
                if attempt < _RETRY_ATTEMPTS:
                    await asyncio.sleep(wait)

            except Exception as exc:
                logger.error("fast.unexpected", ins_code=ins_code, date=date_int, error=str(exc))
                break

        counters["failed"] += 1


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


async def run_all_fast(
    limit: int | None = None,
    concurrency: int = 200,
    batch_size: int = 500,
    rate_limit: float = 5.0,
) -> FastResult:
    """Flat-queue pipeline for all instruments.

    Generates all pending (ins_code, date) pairs, groups them into batches
    of `batch_size` instruments, and fires them all with a single shared
    httpx client + semaphore(concurrency).

    Args:
        limit: cap on number of instruments (for testing).
        concurrency: max simultaneous in-flight HTTP requests.
        batch_size: instruments per asyncio.gather round (caps peak memory).
    """
    from src.pipeline import _date_range_for_instrument
    from src.discovery.registry import InstrumentRegistry

    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all()
    if limit:
        instruments = instruments[:limit]

    counters = {"fetched": 0, "skipped": 0, "failed": 0}
    sem = asyncio.Semaphore(concurrency)
    rate_gate = _RateGate(rate_limit)
    done_instruments = [0]

    logger.info("fast.start", instruments=len(instruments), concurrency=concurrency, rate_limit=rate_limit)

    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=settings.crawl_timeout,
        follow_redirects=True,
        trust_env=not settings.bypass_proxy,
        limits=httpx.Limits(max_connections=concurrency + 10, max_keepalive_connections=concurrency),
    ) as client:
        for batch_start in range(0, len(instruments), batch_size):
            batch = instruments[batch_start : batch_start + batch_size]
            tasks = []
            empty_by_instrument = {
                inst.ins_code: raw_store.load_empty_dates(inst.ins_code)
                for inst in batch
            }

            for inst in batch:
                # The compact daily baseline is authoritative and already
                # covers every contract.  Request tick history only for days
                # where TSETMC reports at least one trade.  Falling back keeps
                # this command usable before the baseline sync has run.
                indexed_status = option_daily_store.inspect(inst.ins_code)
                dates = _indexed_trading_dates(inst.ins_code)
                if not indexed_status.audited:
                    dates = _date_range_for_instrument(inst.expiry_date)
                for d in dates:
                    path = raw_path(inst.ins_code, d)
                    empty_dates = empty_by_instrument[inst.ins_code]
                    if path.exists() or d in empty_dates:
                        counters["skipped"] += 1
                        continue
                    tasks.append(
                        _fetch_one(
                            client,
                            sem,
                            rate_gate,
                            inst.ins_code,
                            d,
                            path,
                            counters,
                            empty_dates,
                        )
                    )

            if tasks:
                await asyncio.gather(*tasks)

            for code, empty_dates in empty_by_instrument.items():
                if empty_dates:
                    raw_store.save_empty_dates(code, empty_dates)

            done_instruments[0] += len(batch)
            logger.info(
                "fast.batch_done",
                instruments_done=done_instruments[0],
                total=len(instruments),
                fetched=counters["fetched"],
                failed=counters["failed"],
            )

    logger.info("fast.complete", **counters, instruments=len(instruments))
    return FastResult(
        fetched=counters["fetched"],
        skipped=counters["skipped"],
        failed=counters["failed"],
        instruments=len(instruments),
    )
