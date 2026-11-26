"""Scrape TSETMC's option MarketWatch — the "دیده‌بان" endpoint the
professor pointed at. One request per flow (bourse / fara-bourse)
returns EVERY active option contract, paired call+put, with bid/ask,
last price, open interest, and — critically — the underlying's own
insCode and current price inline. No per-contract requests needed.

This powers the live option chain, portfolio mark-to-market, and
Black-Scholes pricing's spot price input. It is a *snapshot* refreshed
every few minutes (see `python main.py live-update`), not historical
tick data — that's still the job of the Phase 1 tick crawler.

Endpoint: GET /api/Instrument/GetInstrumentOptionMarketWatch/{flow}
"""
from __future__ import annotations

import httpx

from src.discovery.inscode_finder import HEADERS
from src.discovery.live_quotes_store import LiveQuote, LiveQuotesStore
from src.storage.live_snapshot_store import save_if_changed
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

OPTION_FLOWS = [1, 2]


def _to_date_int(date_str: str) -> int:
    """endDate/beginDate are already Gregorian yyyymmdd strings here
    (unlike lVal18's embedded expiry, which is Jalali)."""
    try:
        return int(date_str)
    except Exception:
        return 0


def _row_to_quotes(row: dict) -> list[LiveQuote]:
    strike = float(row.get("strikePrice") or 0)
    expiry = _to_date_int(str(row.get("endDate") or ""))
    remained = int(row.get("remainedDay") or 0)
    underlying_ins_code = row.get("uaInsCode") or ""
    underlying_name = row.get("lval30_UA") or ""
    underlying_price = float(row.get("pDrCotVal_UA") or row.get("pClosing_UA") or 0)

    out = []
    for side, suffix in (("call", "C"), ("put", "P")):
        ins_code = row.get(f"insCode_{suffix}")
        if not ins_code:
            continue
        out.append(
            LiveQuote(
                ins_code=ins_code,
                contract_type=side,
                pair_ins_code=row.get(f"insCode_{'P' if suffix == 'C' else 'C'}") or "",
                underlying_ins_code=underlying_ins_code,
                underlying_name=underlying_name,
                underlying_price=underlying_price,
                strike=strike,
                expiry_date=expiry,
                remained_days=remained,
                last_price=float(row.get(f"pDrCotVal_{suffix}") or 0),
                close_price=float(row.get(f"pClosing_{suffix}") or 0),
                prev_close=float(row.get(f"priceYesterday_{suffix}") or 0),
                open_interest=float(row.get(f"oP_{suffix}") or 0),
                bid_price=float(row.get(f"pMeDem_{suffix}") or 0),
                bid_vol=float(row.get(f"qTitMeDem_{suffix}") or 0),
                ask_price=float(row.get(f"pMeOf_{suffix}") or 0),
                ask_vol=float(row.get(f"qTitMeOf_{suffix}") or 0),
                volume=float(row.get(f"qTotTran5J_{suffix}") or 0),
                trades=float(row.get(f"zTotTran_{suffix}") or 0),
            )
        )
    return out


async def _fetch_flow(client: httpx.AsyncClient, flow: int) -> list[dict]:
    url = f"{settings.tsetmc_base}/api/Instrument/GetInstrumentOptionMarketWatch/{flow}"
    resp = await client.get(url)
    resp.raise_for_status()
    data = resp.json()
    return data.get("instrumentOptMarketWatch") or []


async def refresh(store: LiveQuotesStore | None = None) -> int:
    """Fetch both flows and upsert into live_quotes. Returns quote count."""
    store = store or LiveQuotesStore()
    quotes: list[LiveQuote] = []
    successful_flows = 0

    async with httpx.AsyncClient(
        headers=HEADERS,
        timeout=settings.crawl_timeout,
        follow_redirects=True,
        trust_env=not settings.bypass_proxy,
    ) as client:
        for flow in OPTION_FLOWS:
            try:
                rows = await _fetch_flow(client, flow)
                for row in rows:
                    quotes.extend(_row_to_quotes(row))
                successful_flows += 1
                logger.info("marketwatch.flow_fetched", flow=flow, pairs=len(rows))
            except Exception as exc:
                logger.warning("marketwatch.flow_error", flow=flow, error=str(exc))

    complete = successful_flows == len(OPTION_FLOWS)
    await store.upsert_many(quotes, replace=complete)
    snapshot = save_if_changed(quotes, complete=complete)
    logger.info(
        "marketwatch.refreshed",
        quotes=len(quotes),
        complete=complete,
        snapshot=str(snapshot) if snapshot else None,
    )
    return len(quotes)
