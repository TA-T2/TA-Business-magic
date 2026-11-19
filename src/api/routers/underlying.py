from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, HTTPException

from src.discovery.live_quotes_store import LiveQuotesStore
from src.discovery.registry import InstrumentRegistry
from src.storage import underlying_store

router = APIRouter(prefix="/underlying", tags=["underlying"])


@router.get("/{symbol}/candles")
async def get_underlying_candles(symbol: str):
    """Daily OHLCV for an underlying asset (stock/ETF)."""
    df = underlying_store.load(symbol)
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail="no price history for this underlying")

    result = df.copy()
    result["date"] = result["date"].astype(str)
    return result.to_dict(orient="records")


@router.get("/{symbol}/live-chain")
async def get_live_chain(symbol: str):
    """Live call/put chain for a registry underlying symbol (e.g. 'ARZS') —
    resolves symbol -> underlying insCode, then looks up live_quotes.
    Requires both `sync-underlyings` and `live-update` to have run."""
    registry = InstrumentRegistry()
    await registry.initialize()
    ins_code = await registry.get_underlying_ins_code(symbol)
    if not ins_code:
        raise HTTPException(status_code=404, detail="underlying not resolved yet")

    store = LiveQuotesStore()
    quotes = await store.list_for_underlying(ins_code)
    if not quotes:
        raise HTTPException(status_code=404, detail="no live quotes for this underlying")
    return [asdict(q) for q in quotes]
