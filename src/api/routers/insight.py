from __future__ import annotations

from fastapi import APIRouter, HTTPException

from src.chain import candles as candle_builder
from src.chain import tick_chain
from src.discovery.registry import InstrumentRegistry
from src.insight.divergence import compute as compute_divergence
from src.storage import clean_store, underlying_store
from src.storage import option_daily_store
import pandas as pd

router = APIRouter(prefix="/insight", tags=["insight"])


@router.get("/divergence/{ins_code}")
async def get_divergence(ins_code: str):
    """Compare an option's recent price move against its underlying's.

    Flags when the option appears to be lagging the underlying's move,
    or moving opposite to what its contract type would normally imply.
    See src/insight/divergence.py for the heuristic and its limits.
    """
    registry = InstrumentRegistry()
    await registry.initialize()
    inst = await registry.get(ins_code)
    if inst is None:
        raise HTTPException(status_code=404, detail="instrument not found")
    if not inst.underlying:
        raise HTTPException(status_code=404, detail="underlying unknown for this instrument")

    baseline = option_daily_store.candles(ins_code, "1D")
    if baseline:
        option_candles = pd.DataFrame(baseline)
    else:
        dates = clean_store.list_dates(ins_code)
        if not dates:
            raise HTTPException(status_code=404, detail="no option price history")
        ticks = tick_chain.build(ins_code, dates[0], dates[-1])
        if ticks.empty:
            raise HTTPException(status_code=404, detail="no tick data in range")
        option_candles = candle_builder.build_candles(ticks, "1D")

    underlying_daily = underlying_store.load(inst.underlying)
    if underlying_daily is None or underlying_daily.empty:
        raise HTTPException(status_code=404, detail="underlying price history not synced yet")

    insight = compute_divergence(option_candles, underlying_daily, inst.contract_type)
    return {
        "ins_code": ins_code,
        "underlying": inst.underlying,
        "contract_type": inst.contract_type,
        **insight.__dict__,
    }
