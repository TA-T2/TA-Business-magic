from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.api.routers.auth import get_current_user
from src.auth.store import User
from src.discovery.live_quotes_store import LiveQuotesStore
from src.discovery.registry import InstrumentRegistry
from src.portfolio.store import PortfolioStore

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


class AddPositionBody(BaseModel):
    ins_code: str
    side: str  # 'long' | 'short'
    quantity: float
    entry_price: float
    entry_date: str = ""
    notes: str = ""


async def _enrich(position, registry: InstrumentRegistry, quotes: LiveQuotesStore) -> dict:
    inst = await registry.get(position.ins_code)
    quote = await quotes.get(position.ins_code)
    current_price = (quote.last_price or quote.close_price) if quote else None

    pnl = None
    pnl_pct = None
    if current_price is not None:
        direction = 1 if position.side == "long" else -1
        # Premium P&L per contract, scaled by lot size and position direction.
        lot_size = inst.lot_size if inst else 1000
        pnl = direction * (current_price - position.entry_price) * position.quantity * lot_size
        if position.entry_price:
            pnl_pct = direction * (current_price - position.entry_price) / position.entry_price * 100

    return {
        "id": position.id,
        "ins_code": position.ins_code,
        "name": inst.name if inst else position.ins_code,
        "contract_type": inst.contract_type if inst else "",
        "underlying": inst.underlying if inst else "",
        # Prefer the live quote's strike/expiry — the static registry's
        # strike field is frequently 0 (TSETMC's discovery endpoint often
        # omits it), while the live MarketWatch feed always has it.
        "strike": (quote.strike if quote and quote.strike else None) or (inst.strike if inst else 0),
        "expiry_date": (quote.expiry_date if quote else None) or (inst.expiry_date if inst else 0),
        "side": position.side,
        "quantity": position.quantity,
        "entry_price": position.entry_price,
        "entry_date": position.entry_date,
        "notes": position.notes,
        "current_price": current_price,
        "pnl": round(pnl, 2) if pnl is not None else None,
        "pnl_pct": round(pnl_pct, 2) if pnl_pct is not None else None,
    }


@router.get("")
async def list_positions(user: User = Depends(get_current_user)):
    store = PortfolioStore()
    registry = InstrumentRegistry()
    await registry.initialize()
    quotes = LiveQuotesStore()

    positions = await store.list_for_user(user.id)
    enriched = [await _enrich(p, registry, quotes) for p in positions]

    total_pnl = sum(p["pnl"] for p in enriched if p["pnl"] is not None)
    total_cost = sum(abs(p["entry_price"] * p["quantity"]) for p in enriched)

    return {
        "positions": enriched,
        "summary": {
            "total_positions": len(enriched),
            "total_pnl": round(total_pnl, 2),
            "total_cost_basis": round(total_cost, 2),
        },
    }


@router.post("")
async def add_position(body: AddPositionBody, user: User = Depends(get_current_user)):
    if body.side not in ("long", "short"):
        raise HTTPException(status_code=400, detail="side must be 'long' or 'short'")
    if body.quantity <= 0 or body.entry_price < 0:
        raise HTTPException(status_code=400, detail="invalid quantity or entry price")

    registry = InstrumentRegistry()
    await registry.initialize()
    inst = await registry.get(body.ins_code)
    if inst is None:
        raise HTTPException(status_code=404, detail="instrument not found")

    store = PortfolioStore()
    position = await store.add(
        user.id, body.ins_code, body.side, body.quantity, body.entry_price, body.entry_date, body.notes
    )
    return await _enrich(position, registry, LiveQuotesStore())


@router.delete("/{position_id}")
async def delete_position(position_id: int, user: User = Depends(get_current_user)):
    store = PortfolioStore()
    ok = await store.delete(position_id, user.id)
    if not ok:
        raise HTTPException(status_code=404, detail="position not found")
    return {"deleted": True}
