from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException

from src.discovery.live_quotes_store import LiveQuotesStore
from src.discovery.registry import InstrumentRegistry
from src.pricing.black_scholes import implied_volatility, price_and_greeks
from src.utils.settings import settings

router = APIRouter(prefix="/pricing", tags=["pricing"])


def _years_to_expiry(expiry_date: int) -> float:
    if not expiry_date:
        return 0.0
    s = str(expiry_date)
    exp = date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    days = (exp - date.today()).days
    return max(days, 0) / 365.0


@router.get("/{ins_code}")
async def get_pricing(ins_code: str):
    """Black-Scholes theoretical price + Greeks + implied volatility for
    one option, using its live quote (spot, market price, days-to-expiry)
    as inputs. Requires `live-update` to have run at least once for this
    contract.
    """
    registry = InstrumentRegistry()
    await registry.initialize()
    inst = await registry.get(ins_code)
    if inst is None:
        raise HTTPException(status_code=404, detail="instrument not found")

    quote = await LiveQuotesStore().get(ins_code)
    if quote is None:
        raise HTTPException(status_code=404, detail="no live quote for this instrument — run live-update")

    t_years = _years_to_expiry(quote.expiry_date or inst.expiry_date)
    is_call = inst.contract_type == "call"
    market_price = quote.last_price or quote.close_price

    iv = implied_volatility(
        market_price=market_price,
        spot=quote.underlying_price,
        strike=quote.strike or inst.strike,
        t_years=t_years,
        rate=settings.risk_free_rate,
        is_call=is_call,
    )

    result = {
        "ins_code": ins_code,
        "spot": quote.underlying_price,
        "strike": quote.strike or inst.strike,
        "market_price": market_price,
        "days_to_expiry": round(t_years * 365),
        "risk_free_rate": settings.risk_free_rate,
        "implied_vol": iv,
    }

    if iv:
        greeks = price_and_greeks(quote.underlying_price, quote.strike or inst.strike, t_years, settings.risk_free_rate, iv, is_call)
        result["theoretical_price"] = greeks.price
        result["delta"] = greeks.delta
        result["gamma"] = greeks.gamma
        result["theta"] = greeks.theta
        result["vega"] = greeks.vega
        result["rho"] = greeks.rho
    else:
        result["note"] = "implied volatility could not be solved (price outside no-arbitrage bounds or missing data)"

    return result


@router.get("/chain/{symbol}")
async def get_chain_pricing(symbol: str, assumed_vol: float = 0.5):
    """Greeks + IV for every contract on one underlying's live chain —
    powers the IV-smile chart. `assumed_vol` seeds Greeks for contracts
    whose IV can't be solved (falls back to this flat vol).
    """
    registry = InstrumentRegistry()
    await registry.initialize()
    ins_code = await registry.get_underlying_ins_code(symbol)
    if not ins_code:
        raise HTTPException(status_code=404, detail="underlying not resolved yet")

    quotes = await LiveQuotesStore().list_for_underlying(ins_code)
    if not quotes:
        raise HTTPException(status_code=404, detail="no live quotes for this underlying")

    rows = []
    for q in quotes:
        t_years = _years_to_expiry(q.expiry_date)
        is_call = q.contract_type == "call"
        market_price = q.last_price or q.close_price
        iv = implied_volatility(market_price, q.underlying_price, q.strike, t_years, settings.risk_free_rate, is_call)
        vol_used = iv or assumed_vol
        greeks = price_and_greeks(q.underlying_price, q.strike, t_years, settings.risk_free_rate, vol_used, is_call)
        rows.append({
            "ins_code": q.ins_code,
            "contract_type": q.contract_type,
            "strike": q.strike,
            "expiry_date": q.expiry_date,
            "market_price": market_price,
            "implied_vol": iv,
            "delta": greeks.delta,
            "gamma": greeks.gamma,
            "theta": greeks.theta,
            "vega": greeks.vega,
        })

    return {"spot": quotes[0].underlying_price if quotes else 0, "contracts": rows}
