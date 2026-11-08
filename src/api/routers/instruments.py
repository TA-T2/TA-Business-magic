from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from src.discovery.registry import InstrumentRegistry

router = APIRouter(prefix="/instruments", tags=["instruments"])
_registry = InstrumentRegistry()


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
