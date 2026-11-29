from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, HTTPException

from src.discovery.live_quotes_store import LiveQuotesStore

router = APIRouter(prefix="/live", tags=["live"])


@router.get("/status")
async def status():
    store = LiveQuotesStore()
    return {"quotes": await store.count(), "last_updated": await store.last_updated()}


@router.get("/quotes")
async def list_quotes():
    return [asdict(q) for q in await LiveQuotesStore().list()]


@router.get("/quotes/{ins_code}")
async def get_quote(ins_code: str):
    store = LiveQuotesStore()
    quote = await store.get(ins_code)
    if quote is None:
        raise HTTPException(status_code=404, detail="no live quote for this instrument")
    return asdict(quote)


@router.get("/chain/{underlying_ins_code}")
async def get_chain(underlying_ins_code: str):
    """Live call/put pairs for one underlying, by its insCode (not symbol) —
    use the `underlying_ins_code` field from any /api/live/quotes/{ins_code}
    response, or /api/underlying-code/{symbol} to resolve a registry symbol."""
    store = LiveQuotesStore()
    quotes = await store.list_for_underlying(underlying_ins_code)
    return [asdict(q) for q in quotes]
