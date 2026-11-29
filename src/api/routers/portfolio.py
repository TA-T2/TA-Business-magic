from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from src.api.routers.auth import get_current_user
from src.auth.store import User
from src.discovery.live_quotes_store import LiveQuotesStore
from src.discovery.registry import InstrumentRegistry
from src.portfolio.store import PortfolioStore
from src.storage import option_daily_store

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


class AddPositionBody(BaseModel):
    ins_code: str
    side: str  # 'long' | 'short'
    quantity: float
    entry_price: float
    entry_date: str = ""
    notes: str = ""


class UpdateWeightBody(BaseModel):
    target_weight: float


def _latest_historical_price(ins_code: str) -> tuple[float | None, str | None]:
    """Return the latest traded daily close for inactive/expired contracts."""
    rows = option_daily_store.load(ins_code)
    traded = [row for row in rows if float(row.get("zTotTran") or 0) > 0]
    if not traded:
        return None, None
    latest = max(traded, key=lambda row: int(row.get("dEven") or 0))
    price = float(latest.get("pClosing") or latest.get("pDrCotVal") or 0)
    date_int = int(latest.get("dEven") or 0)
    return (price or None), (str(date_int) if date_int else None)


def _parse_entry_date(value: str) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value[:10]).date()
    except ValueError:
        return None


def _portfolio_performance(positions: list[dict], days: int) -> dict:
    """Build a daily mark-to-market curve from saved closes and today's quote."""
    end = date.today()
    start = end - timedelta(days=max(days - 1, 1)) if days else date.min
    series: list[tuple[dict, list[tuple[date, float]]]] = []
    dates: set[date] = {end}

    for position in positions:
        history: list[tuple[date, float]] = []
        for row in option_daily_store.load(position["ins_code"]):
            if float(row.get("zTotTran") or 0) <= 0:
                continue
            raw_date = str(int(row.get("dEven") or 0))
            if len(raw_date) != 8:
                continue
            try:
                day = datetime.strptime(raw_date, "%Y%m%d").date()
            except ValueError:
                continue
            price = float(row.get("pClosing") or row.get("pDrCotVal") or 0)
            if price > 0:
                history.append((day, price))

        if position["current_price"] is not None:
            history.append((end, float(position["current_price"])))
        history = sorted(dict(history).items())
        entry_day = _parse_entry_date(position.get("entry_date", ""))
        history = [(day, price) for day, price in history if not entry_day or day >= entry_day]
        if history:
            dates.update(day for day, _ in history if day >= start)
        series.append((position, history))

    points = []
    for day in sorted(dates):
        if day < start:
            continue
        total_pnl = total_value = total_basis = 0.0
        valued = 0
        for position, history in series:
            available = [price for quote_day, price in history if quote_day <= day]
            if not available:
                continue
            price = available[-1]
            direction = 1 if position["side"] == "long" else -1
            units = position["quantity"] * position["lot_size"]
            total_pnl += direction * (price - position["entry_price"]) * units
            total_value += abs(price * units)
            total_basis += position["cost_basis"]
            valued += 1
        if valued:
            points.append({
                "date": day.isoformat(),
                "pnl": round(total_pnl, 2),
                "market_value": round(total_value, 2),
                "return_pct": round(total_pnl / total_basis * 100, 2) if total_basis else 0,
            })

    if not points:
        return {"days": days, "points": [], "pnl_change": 0, "return_change_pct": 0}
    first, last = points[0], points[-1]
    pnl_change = last["pnl"] - first["pnl"]
    opening_value = first["market_value"] - first["pnl"]
    return {
        "days": days,
        "points": points,
        "pnl_change": round(pnl_change, 2),
        "return_change_pct": round(pnl_change / abs(opening_value) * 100, 2) if opening_value else 0,
    }


async def _enrich(position, registry: InstrumentRegistry, quotes: LiveQuotesStore) -> dict:
    inst = await registry.get(position.ins_code)
    quote = await quotes.get(position.ins_code)
    current_price = (quote.last_price or quote.close_price) if quote else None
    price_source = "live" if current_price is not None else "unavailable"
    price_updated_at = quote.updated_at if quote and current_price is not None else None
    if current_price is None:
        current_price, price_updated_at = _latest_historical_price(position.ins_code)
        if current_price is not None:
            price_source = "historical"

    pnl = None
    pnl_pct = None
    lot_size = inst.lot_size if inst else 1000
    if current_price is not None:
        direction = 1 if position.side == "long" else -1
        # Premium P&L per contract, scaled by lot size and position direction.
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
        "lot_size": lot_size,
        "entry_price": position.entry_price,
        "entry_date": position.entry_date,
        "notes": position.notes,
        "target_weight": position.target_weight,
        "current_price": current_price,
        "price_source": price_source,
        "price_updated_at": price_updated_at,
        "pnl": round(pnl, 2) if pnl is not None else None,
        "pnl_pct": round(pnl_pct, 2) if pnl_pct is not None else None,
        "cost_basis": round(abs(position.entry_price * position.quantity * lot_size), 2),
        "market_value": round(abs(current_price * position.quantity * lot_size), 2) if current_price is not None else None,
    }


@router.get("")
async def list_positions(
    days: int = Query(30, ge=0, le=3650),
    user: User = Depends(get_current_user),
):
    store = PortfolioStore()
    registry = InstrumentRegistry()
    await registry.initialize()
    quotes = LiveQuotesStore()

    positions = await store.list_for_user(user.id)
    enriched = [await _enrich(p, registry, quotes) for p in positions]

    total_pnl = sum(p["pnl"] for p in enriched if p["pnl"] is not None)
    total_cost = sum(p["cost_basis"] for p in enriched)
    total_market_value = sum(p["market_value"] for p in enriched if p["market_value"] is not None)
    valued = [p for p in enriched if p["pnl"] is not None]
    live = [p for p in enriched if p["price_source"] == "live"]
    historical = [p for p in enriched if p["price_source"] == "historical"]
    winners = sum(1 for p in valued if p["pnl"] > 0)

    return {
        "positions": enriched,
        "performance": _portfolio_performance(enriched, days),
        "summary": {
            "total_positions": len(enriched),
            "total_pnl": round(total_pnl, 2),
            "total_cost_basis": round(total_cost, 2),
            "total_market_value": round(total_market_value, 2),
            "return_pct": round(total_pnl / total_cost * 100, 2) if total_cost else 0,
            "win_rate": round(winners / len(valued) * 100, 1) if valued else 0,
            "live_positions": len(live),
            "historical_positions": len(historical),
            "valued_positions": len(valued),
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


@router.patch("/{position_id}/weight")
async def update_position_weight(
    position_id: int,
    body: UpdateWeightBody,
    user: User = Depends(get_current_user),
):
    if body.target_weight < 0 or body.target_weight > 100:
        raise HTTPException(status_code=400, detail="target weight must be between 0 and 100")
    store = PortfolioStore()
    if not await store.update_weight(position_id, user.id, body.target_weight):
        raise HTTPException(status_code=404, detail="position not found")
    return {"updated": True, "target_weight": body.target_weight}
