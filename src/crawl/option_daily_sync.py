"""Fast, resumable daily OHLCV baseline sync for every option contract."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic

import httpx

from src.crawl.crawler import HEADERS
from src.discovery.registry import InstrumentRegistry
from src.storage import option_daily_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)


@dataclass(frozen=True)
class SyncResult:
    total: int
    fetched: int
    with_trades: int
    empty: int
    skipped: int
    failed: int


class _RateGate:
    def __init__(self, rate: float) -> None:
        self.interval = 1 / max(rate, 0.1)
        self.next_at = 0.0
        self.lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self.lock:
            now = monotonic()
            delay = max(0.0, self.next_at - now)
            self.next_at = max(now, self.next_at) + self.interval
        if delay:
            await asyncio.sleep(delay)


async def sync_all(
    *, limit: int | None = None, concurrency: int = 20,
    rate_limit: float = 20.0, force: bool = False, active_only: bool = False,
) -> SyncResult:
    """Fetch one official daily-history payload per contract.

    Existing valid files are skipped, so interruption and reruns are safe.
    Empty files are intentional evidence that TSETMC reports no trades.
    """
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all(active_only=active_only)
    if limit:
        instruments = instruments[:limit]

    counts = {"fetched": 0, "with_trades": 0, "empty": 0, "skipped": 0, "failed": 0}
    gate = _RateGate(rate_limit)
    semaphore = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()

    async with httpx.AsyncClient(
        headers=HEADERS, timeout=max(settings.crawl_timeout, 30),
        follow_redirects=True, trust_env=not settings.bypass_proxy,
        limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency),
    ) as client:
        async def one(ins_code: str) -> None:
            path = settings.option_daily_dir / f"{ins_code}.json.gz"
            if not force and path.exists():
                async with lock:
                    counts["skipped"] += 1
                return
            url = f"{settings.tsetmc_base}/api/ClosingPrice/GetClosingPriceDailyList/{ins_code}/0"
            async with semaphore:
                for attempt in range(3):
                    try:
                        await gate.wait()
                        response = await client.get(url)
                        response.raise_for_status()
                        rows = response.json().get("closingPriceDaily") or []
                        option_daily_store.save(ins_code, rows)
                        traded = any(float(row.get("zTotTran") or 0) > 0 for row in rows)
                        async with lock:
                            counts["fetched"] += 1
                            counts["with_trades" if traded else "empty"] += 1
                            done = counts["fetched"] + counts["skipped"] + counts["failed"]
                        if done % 250 == 0:
                            logger.info("daily_sync.progress", done=done, total=len(instruments), **counts)
                        return
                    except (httpx.HTTPError, ValueError, TypeError) as exc:
                        if attempt < 2:
                            await asyncio.sleep(2 ** attempt)
                        else:
                            logger.warning("daily_sync.failed", ins_code=ins_code, error=str(exc))
            async with lock:
                counts["failed"] += 1

        await asyncio.gather(*(one(inst.ins_code) for inst in instruments))

    result = SyncResult(total=len(instruments), **counts)
    logger.info("daily_sync.done", **result.__dict__)
    return result
