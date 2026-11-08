from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from src.storage import clean_store, raw_store

router = APIRouter(prefix="/ticks", tags=["ticks"])


@router.get("/{ins_code}/{date_int}")
async def get_ticks(ins_code: str, date_int: int):
    """Return clean tick data for one instrument on one date."""
    df = clean_store.load(ins_code, date_int)
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail="no tick data for this date")

    # Convert datetimes to ISO strings for JSON serialization
    result = df.copy()
    for col in ["ts_tehran", "ts_utc"]:
        if col in result.columns:
            result[col] = result[col].astype(str)

    return result.to_dict(orient="records")


@router.get("/{ins_code}")
async def list_tick_dates(ins_code: str):
    """Return all dates we have clean tick data for."""
    dates = clean_store.list_dates(ins_code)
    raw_dates = raw_store.list_dates(ins_code)
    return {
        "ins_code": ins_code,
        "clean_dates": dates,
        "raw_dates": raw_dates,
        "clean_count": len(dates),
        "raw_count": len(raw_dates),
    }
