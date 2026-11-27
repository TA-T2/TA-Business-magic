from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query

from src.discovery.registry import InstrumentRegistry

router = APIRouter(prefix="/instruments", tags=["instruments"])
_registry = InstrumentRegistry()
_refresh_tasks: dict[str, asyncio.Task] = {}
_refresh_results: dict[str, dict] = {}


@router.get("")
async def list_instruments(
    underlying: str | None = Query(None),
    contract_type: str | None = Query(None),
    active_only: bool = Query(False),
):
    await _registry.initialize()
    instruments = await _registry.list_all(active_only=active_only)

    if underlying:
        instruments = [i for i in instruments if i.underlying == underlying]
    if contract_type:
        instruments = [i for i in instruments if i.contract_type == contract_type]

    return [i.to_dict() for i in instruments]


@router.get("/{ins_code}")
async def get_instrument(ins_code: str):
    await _registry.initialize()
    inst = await _registry.get(ins_code)
    if inst is None:
        raise HTTPException(status_code=404, detail="instrument not found")
    return inst.to_dict()


async def _refresh_instrument(ins_code: str, expiry_date: int) -> None:
    from src.pipeline import run_instrument

    _refresh_results[ins_code] = {"status": "running"}
    try:
        result = await run_instrument(ins_code, expiry_date=expiry_date)
        _refresh_results[ins_code] = {
            "status": "completed",
            "crawled": result.crawled,
            "skipped": result.skipped,
            "failed": result.failed,
            "cleaned": result.cleaned,
        }
    except Exception as exc:
        _refresh_results[ins_code] = {"status": "failed", "detail": str(exc)}
    finally:
        _refresh_tasks.pop(ins_code, None)


@router.post("/{ins_code}/refresh")
async def refresh_instrument(ins_code: str):
    """Refresh the selected contract's chart immediately, then queue ticks."""
    await _registry.initialize()
    inst = await _registry.get(ins_code)
    if inst is None:
        raise HTTPException(status_code=404, detail="instrument not found")
    from src.pipeline import _traded_dates

    traded_dates = await _traded_dates(ins_code, inst.expiry_date)
    if ins_code not in _refresh_tasks:
        task = asyncio.create_task(_refresh_instrument(ins_code, inst.expiry_date))
        _refresh_tasks[ins_code] = task
    return {"status": "queued", "daily_candles": len(traded_dates)}


@router.get("/{ins_code}/refresh")
async def refresh_status(ins_code: str):
    if ins_code in _refresh_tasks:
        return _refresh_results.get(ins_code, {"status": "running"})
    return _refresh_results.get(ins_code, {"status": "idle"})
