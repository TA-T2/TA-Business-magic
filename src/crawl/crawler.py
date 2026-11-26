"""Tick data crawler for TSETMC options market.

Fetches raw trade history for each (insCode, date) pair.
Handles rate limiting, retries, and resume from where it left off.
"""
from __future__ import annotations

import asyncio
import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import httpx

from src.storage import raw_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.tsetmc.com/",
}

# TSETMC market is open Sun–Thu
TRADING_WEEKDAYS = {6, 0, 1, 2, 3}  # Sat(6) is excluded; Sun=6 in isoweekday? no.
# Python weekday(): Mon=0 ... Sun=6. Iran trades Sun-Thu = 6,0,1,2,3
IRAN_TRADING_DAYS = {6, 0, 1, 2, 3}


def is_trading_day(d: date) -> bool:
    return d.weekday() in IRAN_TRADING_DAYS


def trading_days_since(start_date: date) -> list[int]:
    """All potential trading days from start_date to today as yyyymmdd ints."""
    result = []
    cur = start_date
    end = date.today()
    while cur <= end:
        if is_trading_day(cur):
            result.append(int(cur.strftime("%Y%m%d")))
        cur += timedelta(days=1)
    return result


def raw_path(ins_code: str, date_int: int) -> Path:
    p = settings.raw_dir / ins_code / f"{date_int}.json.gz"
    return p


class Crawler:
    """Crawls tick data from TSETMC for given instruments and dates."""

    def __init__(self, rate_limit: float | None = None) -> None:
        self.rate_limit = rate_limit or settings.crawl_rate_limit
        self._interval = 1.0 / self.rate_limit
        self._retry_attempts = settings.crawl_retry_attempts
        self._retry_backoff = settings.crawl_retry_backoff

    async def crawl_instrument(
        self,
        ins_code: str,
        dates: list[int],
        skip_existing: bool = True,
    ) -> dict[str, int]:
        """Crawl tick data for one instrument across given dates.

        Returns a dict with counts: fetched, skipped, failed.
        """
        counts = {"fetched": 0, "skipped": 0, "failed": 0, "empty": 0}
        empty_dates = raw_store.load_empty_dates(ins_code)
        manifest_dirty = 0

        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=settings.crawl_timeout,
            follow_redirects=True,
            trust_env=not settings.bypass_proxy,
        ) as client:
            for date_int in dates:
                path = raw_path(ins_code, date_int)

                if skip_existing and (path.exists() or date_int in empty_dates):
                    counts["skipped"] += 1
                    continue

                status = await self._fetch_and_save(client, ins_code, date_int, path)
                if status == "saved":
                    counts["fetched"] += 1
                elif status == "empty":
                    empty_dates.add(date_int)
                    counts["empty"] += 1
                    manifest_dirty += 1
                    if manifest_dirty >= 50:
                        raw_store.save_empty_dates(ins_code, empty_dates)
                        manifest_dirty = 0
                else:
                    counts["failed"] += 1

                await asyncio.sleep(self._interval)

        if manifest_dirty:
            raw_store.save_empty_dates(ins_code, empty_dates)
        return counts

    async def crawl_many(
        self,
        jobs: list[tuple[str, int]],
        skip_existing: bool = True,
    ) -> dict[str, int]:
        """Crawl a flat list of (ins_code, date_int) pairs.

        More flexible than crawl_instrument for mixed batches.
        """
        counts = {"fetched": 0, "skipped": 0, "failed": 0, "empty": 0}
        empty_by_instrument: dict[str, set[int]] = {}

        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=settings.crawl_timeout,
            follow_redirects=True,
            trust_env=not settings.bypass_proxy,
        ) as client:
            for ins_code, date_int in jobs:
                path = raw_path(ins_code, date_int)

                empty_dates = empty_by_instrument.setdefault(
                    ins_code, raw_store.load_empty_dates(ins_code)
                )
                if skip_existing and (path.exists() or date_int in empty_dates):
                    counts["skipped"] += 1
                    continue

                status = await self._fetch_and_save(client, ins_code, date_int, path)
                if status == "saved":
                    counts["fetched"] += 1
                elif status == "empty":
                    empty_dates.add(date_int)
                    counts["empty"] += 1
                else:
                    counts["failed"] += 1

                await asyncio.sleep(self._interval)

        for code, empty_dates in empty_by_instrument.items():
            raw_store.save_empty_dates(code, empty_dates)
        return counts

    async def _fetch_and_save(
        self,
        client: httpx.AsyncClient,
        ins_code: str,
        date_int: int,
        path: Path,
    ) -> str:
        """Fetch one date and return ``saved``, ``empty`` or ``failed``."""
        url = (
            f"{settings.tsetmc_base}/api/Trade/GetTradeHistory"
            f"/{ins_code}/{date_int}/false"
        )

        for attempt in range(1, self._retry_attempts + 1):
            try:
                resp = await client.get(url)

                if resp.status_code == 404:
                    return "empty"

                resp.raise_for_status()
                data = resp.json()
                if not (data.get("tradeHistory") or []):
                    return "empty"
                self._save_raw(path, data)
                logger.debug(
                    "crawl.saved",
                    ins_code=ins_code,
                    date=date_int,
                    trades=len(data.get("tradeHistory") or []),
                )
                return "saved"

            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (429, 500, 502, 503, 504):
                    wait = self._retry_backoff * (2 ** (attempt - 1))
                    logger.warning(
                        "crawl.rate_limited",
                        ins_code=ins_code,
                        date=date_int,
                        attempt=attempt,
                        wait=wait,
                    )
                    await asyncio.sleep(wait)
                else:
                    logger.warning(
                        "crawl.http_error",
                        ins_code=ins_code,
                        date=date_int,
                        status=exc.response.status_code,
                    )
                    break

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                wait = self._retry_backoff * (2 ** (attempt - 1))
                logger.warning(
                    "crawl.network_error",
                    ins_code=ins_code,
                    date=date_int,
                    attempt=attempt,
                    error=str(exc),
                    wait=wait,
                )
                if attempt < self._retry_attempts:
                    await asyncio.sleep(wait)

            except Exception as exc:
                logger.error(
                    "crawl.unexpected_error",
                    ins_code=ins_code,
                    date=date_int,
                    error=str(exc),
                )
                break

        logger.warning("crawl.failed", ins_code=ins_code, date=date_int)
        return "failed"

    @staticmethod
    def _save_raw(path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
