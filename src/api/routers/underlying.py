from __future__ import annotations

from fastapi import APIRouter, HTTPException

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
