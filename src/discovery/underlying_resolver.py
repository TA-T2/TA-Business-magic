"""Resolve each option's underlying symbol to its real TSETMC insCode,
so we can fetch the underlying's own price history for the divergence
insight.

Our registry stores `underlying` as the short Latin code parsed from the
option's English name (e.g. 'IKCO'), which TSETMC's search endpoint does
not accept. The full Persian underlying name is only available in the
option's own `lVal30` description field, e.g.:

    lVal30 = "اختيارف خودرو-900-1405/09/04"   ->  underlying = "خودرو"

So resolution is two hops per underlying symbol:
  1. Fetch one representative option's GetInstrumentInfo -> parse lVal30
     to get the full Persian underlying name.
  2. Search TSETMC for that name via GetInstrumentSearch, matching the
     result whose lVal18AFC equals it exactly -> that result's insCode
     is the underlying's own insCode.
"""
from __future__ import annotations

import asyncio
import re
import urllib.parse

import httpx

from src.discovery.inscode_finder import HEADERS
from src.discovery.registry import InstrumentRegistry
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

_LVAL30_RE = re.compile(r"اختيار[خف]\s*(.+?)-")


async def _fetch_detail(client: httpx.AsyncClient, ins_code: str) -> dict | None:
    url = f"{settings.tsetmc_base}/api/Instrument/GetInstrumentInfo/{ins_code}"
    resp = await client.get(url)
    resp.raise_for_status()
    data = resp.json()
    return data.get("instrumentInfo") or (data if isinstance(data, dict) else None)


async def _search(client: httpx.AsyncClient, query: str) -> list[dict]:
    q = urllib.parse.quote(query)
    url = f"{settings.tsetmc_base}/api/Instrument/GetInstrumentSearch/{q}"
    resp = await client.get(url)
    resp.raise_for_status()
    data = resp.json()
    return data.get("instrumentSearch") or []


async def resolve_all(
    registry: InstrumentRegistry | None = None,
    concurrency: int = 5,
    rate_limit: float = 5.0,
) -> dict[str, str]:
    """Resolve insCode for every distinct underlying symbol.

    Skips symbols already resolved. Returns {symbol: ins_code} for the
    full resolved set (old + newly resolved).
    """
    registry = registry or InstrumentRegistry()
    await registry.initialize()

    already = await registry.list_underlyings()
    all_instruments = await registry.list_all()

    representative: dict[str, str] = {}
    for inst in all_instruments:
        if inst.underlying and inst.underlying not in representative:
            representative[inst.underlying] = inst.ins_code

    pending = {sym: code for sym, code in representative.items() if sym not in already}
    logger.info("underlying_resolve.start", total=len(representative), pending=len(pending))

    if not pending:
        return already

    sem = asyncio.Semaphore(concurrency)
    interval = 1.0 / rate_limit
    resolved = 0
    unresolved: list[str] = []

    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=settings.crawl_timeout,
        follow_redirects=True,
        trust_env=not settings.bypass_proxy,
    ) as client:

        async def resolve_one(symbol: str, sample_ins_code: str) -> None:
            nonlocal resolved
            async with sem:
                try:
                    detail = await _fetch_detail(client, sample_ins_code)
                    lval30 = (detail or {}).get("lVal30") or ""
                    m = _LVAL30_RE.match(lval30)
                    if not m:
                        unresolved.append(symbol)
                        return
                    full_name = m.group(1).strip()

                    hits = await _search(client, full_name)
                    match = next((h for h in hits if h.get("lVal18AFC") == full_name), None)
                    if not match:
                        # lVal30 sometimes abbreviates multi-word fund names with a
                        # trailing ".<letter>" (e.g. "جوانه.ك" for "جوانه كوچك").
                        # Fall back to a prefix match on the main bourse market.
                        base = full_name.split(".")[0].strip()
                        if base and base != full_name:
                            hits = await _search(client, base)
                        match = next(
                            (h for h in hits if h.get("lVal18AFC", "").startswith(base) and h.get("flow") == 1),
                            None,
                        )
                    if match:
                        await registry.upsert_underlying(symbol, match["insCode"], match.get("lVal30", full_name))
                        resolved += 1
                    else:
                        unresolved.append(symbol)
                    await asyncio.sleep(interval)
                except Exception as exc:
                    logger.warning("underlying_resolve.error", symbol=symbol, error=str(exc))
                    unresolved.append(symbol)

        await asyncio.gather(*[resolve_one(s, c) for s, c in pending.items()])

    logger.info("underlying_resolve.done", resolved=resolved, unresolved=len(unresolved))
    if unresolved:
        logger.info("underlying_resolve.unresolved_symbols", symbols=unresolved[:20])

    return await registry.list_underlyings()
