from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from src.chain import candles as candle_builder
from src.chain import tick_chain
from src.storage import clean_store
from src.storage import option_daily_store

router = APIRouter(prefix="/candles", tags=["candles"])


@router.get("/{ins_code}")
async def get_candles(
    ins_code: str,
    resolution: str = Query("5T", description="Candle size: 1T, 5T, 15T, 30T, 1H, 1D"),
    start: int | None = Query(None, description="Start date yyyymmdd"),
    end: int | None = Query(None, description="End date yyyymmdd"),
):
    # The official daily index is the canonical complete baseline. Tick files
    # may still be backfilling, so never let a partial tick set truncate D/W/M.
    if resolution in {"1D", "1W", "1M"}:
        baseline = option_daily_store.candles(ins_code, resolution)
        if baseline:
            return baseline

    dates = clean_store.list_dates(ins_code)
    if not dates:
        try:
            baseline = option_daily_store.candles(ins_code, resolution)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        if baseline:
            return baseline
        raise HTTPException(status_code=404, detail="no data for this instrument")

    s = start or dates[0]
    e = end or dates[-1]

    ticks = tick_chain.build(ins_code, s, e)
    if ticks.empty:
        raise HTTPException(status_code=404, detail="no tick data in range")

    try:
        df = candle_builder.build_candles(ticks, resolution)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = df.copy()
    if "ts" in result.columns:
        result["ts"] = result["ts"].astype(str)

    return result.to_dict(orient="records")
