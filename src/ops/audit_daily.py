"""Exhaustive validation of option daily, weekly and monthly candles."""
from __future__ import annotations

import asyncio
import warnings
from dataclasses import dataclass

from src.discovery.registry import InstrumentRegistry
from src.storage import option_daily_store
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class AuditResult:
    total: int
    audited: int
    with_trades: int
    no_trades: int
    corrupt: int
    missing: int
    invalid: int
    daily_ok: int
    weekly_ok: int
    monthly_ok: int
    failures: tuple[str, ...]


def _validate(ins_code: str) -> tuple[str, str | None]:
    status = option_daily_store.inspect(ins_code)
    if not status.audited:
        return "missing", ins_code
    if status.corrupt:
        return "corrupt", ins_code
    if not status.traded_days:
        return "no_trades", None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        for resolution in ("1D", "1W", "1M"):
            rows = option_daily_store.candles(ins_code, resolution)
            if not rows:
                return "invalid", f"{ins_code}:{resolution}:empty"
            for row in rows:
                values = (row["open"], row["high"], row["low"], row["close"])
                if any(value <= 0 for value in values) or row["high"] < row["low"]:
                    return "invalid", f"{ins_code}:{resolution}:ohlc"
    return "ok", None


async def run(concurrency: int = 8) -> AuditResult:
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all()
    semaphore = asyncio.Semaphore(concurrency)
    counts = {"ok": 0, "no_trades": 0, "corrupt": 0, "missing": 0, "invalid": 0}
    failures: list[str] = []
    lock = asyncio.Lock()

    async def one(ins_code: str) -> None:
        async with semaphore:
            status, detail = await asyncio.to_thread(_validate, ins_code)
        async with lock:
            counts[status] += 1
            if detail:
                failures.append(detail)
            done = sum(counts.values())
        if done % 1000 == 0:
            logger.info("daily_audit.progress", done=done, total=len(instruments), **counts)

    await asyncio.gather(*(one(inst.ins_code) for inst in instruments))
    return AuditResult(
        total=len(instruments), audited=len(instruments) - counts["missing"],
        with_trades=counts["ok"] + counts["invalid"], no_trades=counts["no_trades"],
        corrupt=counts["corrupt"], missing=counts["missing"], invalid=counts["invalid"],
        daily_ok=counts["ok"], weekly_ok=counts["ok"], monthly_ok=counts["ok"],
        failures=tuple(failures[:100]),
    )
