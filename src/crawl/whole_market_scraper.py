"""Fetch every TSETMC market instrument in a single MarketWatch request."""
from __future__ import annotations

import httpx

from src.discovery.inscode_finder import HEADERS
from src.discovery.market_quotes_store import MarketQuote, MarketQuotesStore
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)
MARKETWATCH_URL = (
    "/api/ClosingPrice/GetMarketWatch?market=0&industrialGroup="
    "&paperTypes[0]=1&showTraded=false&withBestLimits=true&hEven=0&refID=0"
)


def _number(value, default=0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


async def refresh(store: MarketQuotesStore | None = None) -> int:
    store = store or MarketQuotesStore()
    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=max(settings.crawl_timeout, 60),
        follow_redirects=True,
        trust_env=not settings.bypass_proxy,
    ) as client:
        response = await client.get(f"{settings.tsetmc_base}{MARKETWATCH_URL}")
        response.raise_for_status()
        rows = response.json().get("marketwatch") or []

    quotes: list[MarketQuote] = []
    for row in rows:
        levels = row.get("blDs") or []
        best = levels[0] if levels else {}
        quotes.append(MarketQuote(
            ins_code=str(row.get("insCode") or ""),
            symbol=str(row.get("lva") or "").strip(),
            name=str(row.get("lvc") or "").strip(),
            last_price=_number(row.get("pdv") or row.get("pDrCotVal")),
            close_price=_number(row.get("pcl") or row.get("pClosing")),
            yesterday_price=_number(row.get("py")),
            first_price=_number(row.get("pf")),
            high_price=_number(row.get("pmx")),
            low_price=_number(row.get("pmn")),
            volume=_number(row.get("qtj") or row.get("qTotTran5J")),
            trades=_number(row.get("ztt") or row.get("zTotTran")),
            value=_number(row.get("qtc") or row.get("qTotCap")),
            eps=_number(row.get("eps")),
            pe=_number(row.get("pe"), None) if row.get("pe") is not None else None,
            bid_price=_number(best.get("pmd")),
            bid_volume=_number(best.get("qmd")),
            ask_price=_number(best.get("pmo")),
            ask_volume=_number(best.get("qmo")),
        ))
    quotes = [quote for quote in quotes if quote.ins_code and quote.symbol]
    await store.replace(quotes)
    logger.info("whole_market.refreshed", quotes=len(quotes))
    return len(quotes)
