from __future__ import annotations

from datetime import date
import math

from fastapi import APIRouter, HTTPException

from src.discovery.live_quotes_store import LiveQuotesStore
from src.discovery.registry import InstrumentRegistry
from src.pricing.black_scholes import implied_volatility, price_and_greeks
from src.pricing.binomial import binomial_price, strategy_rankings
from src.utils.settings import settings
from src.storage import option_daily_store, underlying_store

router = APIRouter(prefix="/pricing", tags=["pricing"])


def _years_to_expiry(expiry_date: int) -> float:
    if not expiry_date:
        return 0.0
    s = str(expiry_date)
    exp = date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    days = (exp - date.today()).days
    return max(days, 0) / 365.0


def _historical_inputs(inst):
    rows = [
        r for r in option_daily_store.load(inst.ins_code)
        if float(r.get("zTotTran") or 0) > 0 and int(r.get("dEven") or 0) < int(inst.expiry_date or 0)
    ]
    if not rows or not inst.underlying:
        return None
    row = max(rows, key=lambda r: int(r.get("dEven") or 0))
    valuation = int(row.get("dEven") or 0)
    prices = underlying_store.load(inst.underlying)
    if prices is None or prices.empty:
        return None
    eligible = prices[prices["date"].astype(int) <= valuation]
    if eligible.empty:
        return None
    spot = float(eligible.iloc[-1]["close"])
    history = eligible.tail(31)["close"].astype(float)
    returns = history.pct_change().dropna()
    realized_vol = float(returns.std() * math.sqrt(252)) if len(returns) >= 10 else 0.5
    expiry = str(inst.expiry_date)
    value = str(valuation)
    exp_date = date(int(expiry[:4]), int(expiry[4:6]), int(expiry[6:8]))
    value_date = date(int(value[:4]), int(value[4:6]), int(value[6:8]))
    return {
        "spot": spot, "strike": inst.strike,
        "market_price": float(row.get("pClosing") or row.get("pDrCotVal") or 0),
        "t_years": max((exp_date - value_date).days, 0) / 365,
        "valuation_date": valuation, "fallback_vol": max(realized_vol, 0.01),
    }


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
    historical = None if quote else _historical_inputs(inst)
    if quote is None and historical is None:
        raise HTTPException(status_code=404, detail="pricing inputs are not available")

    t_years = _years_to_expiry(quote.expiry_date or inst.expiry_date) if quote else historical["t_years"]
    is_call = inst.contract_type == "call"
    market_price = (quote.last_price or quote.close_price) if quote else historical["market_price"]
    spot = quote.underlying_price if quote else historical["spot"]
    strike = (quote.strike or inst.strike) if quote else historical["strike"]

    iv = implied_volatility(
        market_price=market_price,
        spot=spot,
        strike=strike,
        t_years=t_years,
        rate=settings.risk_free_rate,
        is_call=is_call,
    )

    result = {
        "ins_code": ins_code,
        "spot": spot,
        "strike": strike,
        "market_price": market_price,
        "days_to_expiry": round(t_years * 365),
        "risk_free_rate": settings.risk_free_rate,
        "implied_vol": iv,
        "valuation_date": historical["valuation_date"] if historical else None,
        "data_source": "historical_close" if historical else "live",
    }

    vol_used = iv or (historical["fallback_vol"] if historical else None)
    if vol_used:
        greeks = price_and_greeks(spot, strike, t_years, settings.risk_free_rate, vol_used, is_call)
        result["binomial_price"] = binomial_price(spot, strike, t_years, settings.risk_free_rate, vol_used, is_call)
        result["model_gap_pct"] = round((result["binomial_price"] / greeks.price - 1) * 100, 2) if greeks.price else None
        result["theoretical_price"] = greeks.price
        result["delta"] = greeks.delta
        result["gamma"] = greeks.gamma
        result["theta"] = greeks.theta
        result["vega"] = greeks.vega
        result["rho"] = greeks.rho
        if not iv:
            result["note"] = "IV قابل حل نبود؛ گرین‌ها با نوسان تاریخی دارایی پایه برآورد شده‌اند."
    else:
        result["note"] = "implied volatility could not be solved (price outside no-arbitrage bounds or missing data)"

    result["strategies"] = strategy_rankings(is_call=is_call, spot=spot, strike=strike, days=round(t_years * 365), iv=iv)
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
