from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from src.crawl.whole_market_scraper import refresh
from src.discovery.market_quotes_store import MarketQuotesStore

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/quotes")
async def market_quotes(limit: int = Query(5000, ge=1, le=5000)):
    return await MarketQuotesStore().list(limit)


@router.get("/underlyings")
async def underlying_quotes():
    return await MarketQuotesStore().list_underlying_quotes()


@router.get("/quotes/{symbol}")
async def market_quote(symbol: str):
    quote = await MarketQuotesStore().get_by_symbol(symbol)
    if quote is None:
        raise HTTPException(status_code=404, detail="market symbol not found")
    return quote


@router.post("/refresh")
async def refresh_market():
    count = await refresh()
    return {"status": "completed", "quotes": count}
