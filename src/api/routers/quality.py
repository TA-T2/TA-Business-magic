from __future__ import annotations

from fastapi import APIRouter, HTTPException

from src.clean import cleaner, quality as quality_checker
from src.storage import clean_store, raw_store
from src.storage import option_daily_store
from src.discovery.registry import InstrumentRegistry

router = APIRouter(prefix="/quality", tags=["quality"])


@router.get("/coverage/all")
async def get_market_coverage():
    """Coverage audit for the complete option registry."""
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all()
    total = len(instruments)
    statuses = [option_daily_store.inspect(inst.ins_code) for inst in instruments]
    audited = sum(status.audited for status in statuses)
    corrupt = sum(status.corrupt for status in statuses)
    with_trades = sum(status.audited and not status.corrupt and status.traded_days > 0 for status in statuses)
    without_trades = sum(
        status.audited and not status.corrupt and status.traded_days == 0
        for status in statuses
    )
    return {
        "total_instruments": total,
        "audited": audited,
        "with_trades": with_trades,
        "without_reported_trades": without_trades,
        "corrupt": corrupt,
        "missing": total - audited,
        "coverage_pct": round(100 * audited / total, 2) if total else 0,
    }


@router.get("/{ins_code}/{date_int}")
async def get_quality_report(ins_code: str, date_int: int):
    """Quality report for one instrument on one date."""
    raw = raw_store.load(ins_code, date_int)
    if raw is None:
        raise HTTPException(status_code=404, detail="no raw data for this date")

    result = cleaner.clean(raw, ins_code, date_int)
    report = quality_checker.check(result.df, ins_code, date_int, result.dropped)
    return report.to_dict()


@router.get("/{ins_code}")
async def get_quality_summary(ins_code: str):
    """Aggregated quality summary across all dates for an instrument."""
    raw_dates = raw_store.list_dates(ins_code)
    clean_dates = clean_store.list_dates(ins_code)

    baseline = option_daily_store.inspect(ins_code)
    expected_tick_dates = {
        int(row.get("dEven") or 0)
        for row in option_daily_store.load(ins_code)
        if int(row.get("dEven") or 0) > 0 and float(row.get("zTotTran") or 0) > 0
    }
    confirmed_empty = raw_store.load_empty_dates(ins_code)
    audited_tick_dates = expected_tick_dates & (set(raw_dates) | confirmed_empty)

    total_ticks = 0
    total_dropped = 0
    days_with_data = 0

    for d in clean_dates:
        df = clean_store.load(ins_code, d)
        if df is not None and not df.empty:
            total_ticks += len(df)
            days_with_data += 1

    coverage_pct = round(100.0 * days_with_data / len(raw_dates), 1) if raw_dates else 0.0

    return {
        "ins_code": ins_code,
        "raw_days": len(raw_dates),
        "clean_days": len(clean_dates),
        "days_with_data": days_with_data,
        "coverage_pct": coverage_pct,
        "total_ticks": total_ticks,
        "daily_audited": baseline.audited,
        "daily_traded_days": baseline.traded_days,
        "daily_indexed_days": baseline.indexed_days,
        "daily_corrupt": baseline.corrupt,
        "tick_expected_days": len(expected_tick_dates),
        "tick_audited_days": len(audited_tick_dates),
        "tick_confirmed_empty_days": len(expected_tick_dates & confirmed_empty),
        "tick_coverage_pct": round(100 * len(audited_tick_dates) / len(expected_tick_dates), 1) if expected_tick_dates else 100.0,
        "daily_status": (
            "corrupt" if baseline.corrupt else
            "has_trades" if baseline.traded_days else
            "no_reported_trades" if baseline.audited else
            "not_audited"
        ),
    }
