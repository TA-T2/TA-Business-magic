"""Backfill complete static option metadata from GetInstrumentInfo."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

import aiosqlite
import httpx

from src.discovery.inscode_finder import HEADERS, _parse_expiry_from_lval18, _parse_strike_from_lval30
from src.discovery.registry import InstrumentRegistry
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)


@dataclass
class BackfillResult:
    updated: int = 0
    failed: int = 0


class RateGate:
    def __init__(self, rate: float) -> None:
        self.interval = 1.0 / rate
        self.lock = asyncio.Lock()
        self.next_at = 0.0

    async def wait(self) -> None:
        async with self.lock:
            loop = asyncio.get_running_loop()
            now = loop.time()
            if self.next_at > now:
                await asyncio.sleep(self.next_at - now)
            self.next_at = max(self.next_at, loop.time()) + self.interval


async def run(concurrency: int = 5, rate_limit: float = 5.0) -> BackfillResult:
    registry = InstrumentRegistry()
    await registry.initialize()
    async with registry._connect() as db:
        async with db.execute(
            "SELECT ins_code FROM instruments WHERE strike <= 0 OR full_name IS NULL OR full_name = ''"
        ) as cursor:
            pending = [row[0] for row in await cursor.fetchall()]

    logger.info("metadata_backfill.start", pending=len(pending))
    result = BackfillResult()
    gate = RateGate(rate_limit)
    sem = asyncio.Semaphore(concurrency)
    updates: list[tuple] = []

    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=settings.crawl_timeout,
        follow_redirects=True,
        trust_env=not settings.bypass_proxy,
        limits=httpx.Limits(max_connections=concurrency + 2),
    ) as client:
        async def fetch(ins_code: str) -> None:
            async with sem:
                for attempt in range(3):
                    try:
                        await gate.wait()
                        response = await client.get(
                            f"{settings.tsetmc_base}/api/Instrument/GetInstrumentInfo/{ins_code}"
                        )
                        if response.status_code in (429, 500, 502, 503, 504):
                            await asyncio.sleep(2 ** attempt)
                            continue
                        response.raise_for_status()
                        detail = response.json().get("instrumentInfo") or {}
                        full_name = detail.get("lVal30") or ""
                        name_en = detail.get("lVal18") or ""
                        strike = _parse_strike_from_lval30(full_name)
                        expiry = _parse_expiry_from_lval18(name_en)
                        lot_size = int(detail.get("contractSize") or detail.get("zTitad") or 1000)
                        updates.append(
                            (full_name, strike, expiry, lot_size, datetime.now(timezone.utc).isoformat(), ins_code)
                        )
                        result.updated += 1
                        return
                    except Exception as exc:
                        if attempt == 2:
                            result.failed += 1
                            logger.warning("metadata_backfill.failed", ins_code=ins_code, error=str(exc))
                        else:
                            await asyncio.sleep(2 ** attempt)

        for start in range(0, len(pending), 250):
            await asyncio.gather(*(fetch(code) for code in pending[start : start + 250]))
            if updates:
                async with aiosqlite.connect(settings.db_path) as db:
                    await db.executemany(
                        """
                        UPDATE instruments
                        SET full_name=?, strike=?, expiry_date=CASE WHEN ?>0 THEN ? ELSE expiry_date END,
                            lot_size=?, updated_at=?
                        WHERE ins_code=?
                        """,
                        [
                            (full, strike, expiry, expiry, lot, updated, code)
                            for full, strike, expiry, lot, updated, code in updates
                        ],
                    )
                    await db.commit()
                updates.clear()
            logger.info(
                "metadata_backfill.progress",
                done=min(start + 250, len(pending)),
                total=len(pending),
                updated=result.updated,
                failed=result.failed,
            )

    logger.info("metadata_backfill.done", updated=result.updated, failed=result.failed)
    return result
