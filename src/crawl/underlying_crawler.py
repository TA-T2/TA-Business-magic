"""Fetch daily closing-price history for underlying assets (stocks/ETFs).

Unlike option tick data, TSETMC returns an underlying's *entire* daily
price history in a single request, so this is cheap: one request per
symbol gets years of data.

Endpoint: GET /api/ClosingPrice/GetClosingPriceDailyList/{insCode}/0
"""
from __future__ import annotations

import asyncio

import httpx
import pandas as pd

from src.discovery.inscode_finder import HEADERS
from src.discovery.registry import InstrumentRegistry
from src.storage import underlying_store
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)


def _rows_to_df(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])
    df = pd.DataFrame(rows)
    out = pd.DataFrame(
        {
            "date": df["dEven"].astype(int),
            "open": df["priceFirst"].astype(float),
            "high": df["priceMax"].astype(float),
            "low": df["priceMin"].astype(float),
            "close": df["pClosing"].astype(float),
            "previous": df["priceYesterday"].astype(float),
            "volume": df["qTotTran5J"].astype(float),
        }
    )
    out = out[out["date"] > 0]
    out = out.sort_values("date").drop_duplicates(subset="date", keep="last").reset_index(drop=True)
    return underlying_store.add_adjusted_prices(out)


async def fetch_one(client: httpx.AsyncClient, ins_code: str) -> pd.DataFrame:
    url = f"{settings.tsetmc_base}/api/ClosingPrice/GetClosingPriceDailyList/{ins_code}/0"
    resp = await client.get(url)
    resp.raise_for_status()
    data = resp.json()
    rows = data.get("closingPriceDaily") or []
    return _rows_to_df(rows)


async def sync_all(
    registry: InstrumentRegistry | None = None,
    concurrency: int = 5,
    rate_limit: float = 5.0,
    force: bool = False,
) -> dict[str, int]:
    """Fetch and store daily price history for every resolved underlying."""
    registry = registry or InstrumentRegistry()
    await registry.initialize()
    underlyings = await registry.list_underlyings()

    if not force:
        underlyings = {s: c for s, c in underlyings.items() if not underlying_store.exists(s)}

    logger.info("underlying_crawl.start", total=len(underlyings))

    sem = asyncio.Semaphore(concurrency)
    interval = 1.0 / rate_limit
    counts = {"fetched": 0, "failed": 0}

    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=settings.crawl_timeout,
        follow_redirects=True,
        trust_env=not settings.bypass_proxy,
    ) as client:

        async def fetch(symbol: str, ins_code: str) -> None:
            async with sem:
                try:
                    df = await fetch_one(client, ins_code)
                    if not df.empty:
                        underlying_store.save(symbol, df)
                        counts["fetched"] += 1
                    await asyncio.sleep(interval)
                except Exception as exc:
                    logger.warning("underlying_crawl.error", symbol=symbol, error=str(exc))
                    counts["failed"] += 1

        await asyncio.gather(*[fetch(s, c) for s, c in underlyings.items()])

    logger.info("underlying_crawl.done", **counts)
    return counts
