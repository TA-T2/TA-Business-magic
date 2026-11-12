"""Discover all options instrument codes (insCode) from TSETMC.

Two complementary strategies:
1. Live market watch  — fetches currently active option pairs via
   GetInstrumentOptionMarketWatch (fast, only active contracts).
2. Historical daily   — iterates every trading day since 1402/01/01 and
   fetches all instruments traded that day via GetMarketClosingPrice,
   then filters for options by name pattern. This surfaces expired contracts
   that are no longer in the live feed.

Endpoints used:
- Option market watch: GET /api/Instrument/GetInstrumentOptionMarketWatch/{flow}
- Daily history:       GET /api/ClosingPrice/GetInstrmentsHistoryInDay/{date}
- Instrument detail:   GET /api/Instrument/GetInstrumentInfo/{insCode}
"""
from __future__ import annotations

import asyncio

import httpx

from src.discovery.registry import Instrument, InstrumentRegistry
from src.utils.datetime_utils import trading_days_since
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
    "Referer": "https://www.tsetmc.com/",
    "Origin": "https://www.tsetmc.com",
}

# Flows: 1 = bourse options, 2 = fara-bourse options
OPTION_FLOWS = [1, 2]


def _parse_expiry_from_lval18(lval18: str) -> int:
    """Extract Gregorian expiry date from lVal18 like 'ARZS-O-14030524'.

    The last 8 characters are a Jalali date YYYYMMDD.
    Returns Gregorian int (yyyymmdd), or 0 if parsing fails.
    """
    if len(lval18) >= 8:
        jdate_str = lval18[-8:]
        if jdate_str.isdigit() and jdate_str[:2] == "14":
            try:
                from src.utils.datetime_utils import jdate_to_gregorian_int
                return jdate_to_gregorian_int(int(jdate_str))
            except Exception:
                pass
    return 0


def _parse_contract_type(name: str) -> str:
    if name.startswith("ض"):
        return "call"
    if name.startswith("ط"):
        return "put"
    return "unknown"


import re

_OPTION_NAME_EN_RE = re.compile(r"^[A-Z]+-O-\d{8}$")


def _is_option_name(name: str) -> bool:
    """Return True if the instrument name looks like an options contract.

    Cheap first-pass filter used during the historical day scan, where only
    the Persian display name is available. ض/ط also prefix some unrelated
    funds (طبیعت, طلا, ضمان...) — those are rejected later in
    _is_option_name_en() once we have the English name_en field.
    """
    return name.startswith("ض") or name.startswith("ط")


def _is_option_name_en(name_en: str) -> bool:
    """Strict check: name_en must match SYMBOL-O-yyyymmdd exactly.

    Applied when building the final Instrument record, after fetching
    instrument detail. Filters out ETFs/funds whose Persian name happens
    to start with ض/ط but aren't actually options (e.g. 'Tabiat10 MRB...',
    'Tala', 'TazminChari ETF-QR').
    """
    return bool(_OPTION_NAME_EN_RE.match(name_en or ""))


class InsCodeFinder:
    """Discovers all options instrument codes from TSETMC."""

    def __init__(
        self,
        registry: InstrumentRegistry | None = None,
        rate_limit: float = 5.0,
        concurrency: int = 5,
    ) -> None:
        self.registry = registry or InstrumentRegistry()
        self.rate_limit = rate_limit
        self.concurrency = concurrency
        self._min_interval = 1.0 / rate_limit

    async def run(
        self,
        historical: bool = False,
        start_jdate: int = 14020101,
    ) -> int:
        """Run discovery. Returns number of new instruments found.

        Args:
            historical: If True, also scan every trading day since start_jdate
                        to find expired contracts.
            start_jdate: Jalali start date for historical scan (default 1402/01/01).

        Resume behaviour: instruments already in the registry are skipped, so
        interrupted runs pick up where they left off.
        """
        await self.registry.initialize()

        known_codes: set[str] = set()
        for inst in await self.registry.list_all():
            known_codes.add(inst.ins_code)

        logger.info("discovery.start", already_known=len(known_codes))
        new_codes: set[str] = set()

        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=settings.crawl_timeout,
            follow_redirects=True,
            trust_env=not settings.bypass_proxy,
        ) as client:
            # Step 1: live market watch (active contracts only)
            for flow in OPTION_FLOWS:
                try:
                    items = await self._fetch_option_market_watch(client, flow)
                    logger.info("discovery.flow", flow=flow, rows=len(items))
                    for row in items:
                        for key in ("insCode_C", "insCode_P"):
                            code = row.get(key, "")
                            if code and code not in known_codes:
                                new_codes.add(code)
                                known_codes.add(code)
                    await asyncio.sleep(self._min_interval)
                except Exception as exc:
                    logger.warning("discovery.flow_error", flow=flow, error=str(exc))

            # Step 2: historical scan (finds expired contracts) — parallel
            if historical:
                await self._run_historical_scan(
                    client, start_jdate, known_codes, new_codes
                )

            logger.info("discovery.fetch_details", count=len(new_codes))

            # Step 3: fetch and store instrument details — parallel
            await self._fetch_all_details(client, list(new_codes))

        total = await self.registry.count()
        logger.info(
            "discovery.done",
            new_found=len(new_codes),
            total_in_registry=total,
        )
        return len(new_codes)

    async def _run_historical_scan(
        self,
        client: httpx.AsyncClient,
        start_jdate: int,
        known_codes: set[str],
        new_codes: set[str],
    ) -> None:
        """Scan every trading day concurrently and collect expired option insCodes."""
        days = trading_days_since(start_jdate)
        logger.info(
            "discovery.historical_start",
            trading_days=len(days),
            concurrency=self.concurrency,
        )

        sem = asyncio.Semaphore(self.concurrency)
        lock = asyncio.Lock()
        done = [0]

        async def process_day(date_int: int) -> None:
            async with sem:
                try:
                    rows = await self._fetch_daily_closing(client, date_int)
                    async with lock:
                        for row in rows:
                            code = row.get("insCode") or ""
                            if not code:
                                continue
                            name = row.get("lVal18AFC") or row.get("lVal18") or ""
                            if not _is_option_name(name):
                                continue
                            if code not in known_codes:
                                new_codes.add(code)
                                known_codes.add(code)
                        done[0] += 1
                        if done[0] % 100 == 0:
                            logger.info(
                                "discovery.historical_progress",
                                done=done[0],
                                total=len(days),
                                new_so_far=len(new_codes),
                            )
                    await asyncio.sleep(self._min_interval)
                except Exception as exc:
                    logger.warning(
                        "discovery.historical_day_error",
                        date=date_int,
                        error=str(exc),
                    )

        await asyncio.gather(*[process_day(d) for d in days])
        logger.info(
            "discovery.historical_done",
            total_days=len(days),
            new_codes_found=len(new_codes),
        )

    async def _fetch_all_details(
        self,
        client: httpx.AsyncClient,
        codes: list[str],
    ) -> None:
        """Fetch instrument detail for each code and upsert into registry — parallel."""
        if not codes:
            return

        sem = asyncio.Semaphore(self.concurrency)
        done = [0]

        async def fetch_one(code: str) -> None:
            async with sem:
                try:
                    detail = await self._fetch_instrument_detail(client, code)
                    if detail:
                        name_en = detail.get("lVal18") or detail.get("lVal30") or ""
                        if not _is_option_name_en(name_en):
                            logger.debug("discovery.rejected_non_option", ins_code=code, name_en=name_en)
                        else:
                            instrument = self._build_instrument(code, detail)
                            await self.registry.upsert(instrument)
                    done[0] += 1
                    if done[0] % 100 == 0:
                        logger.info(
                            "discovery.detail_progress",
                            done=done[0],
                            total=len(codes),
                        )
                    await asyncio.sleep(self._min_interval)
                except Exception as exc:
                    logger.warning(
                        "discovery.detail_error", ins_code=code, error=str(exc)
                    )

        await asyncio.gather(*[fetch_one(c) for c in codes])
        logger.info("discovery.details_done", total=len(codes))

    async def _fetch_daily_closing(
        self, client: httpx.AsyncClient, date_int: int
    ) -> list[dict]:
        """Fetch all instruments traded on date_int.

        Uses GetInstrmentsHistoryInDay which returns every instrument that had
        closing price data on that day, including insCode and name fields.
        """
        url = (
            f"{settings.tsetmc_base}/api/ClosingPrice/GetInstrmentsHistoryInDay"
            f"/{date_int}"
        )
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
        return data.get("closingPriceDailyHistoryWithInstDetails") or []

    async def _fetch_option_market_watch(
        self, client: httpx.AsyncClient, flow: int
    ) -> list[dict]:
        url = f"{settings.tsetmc_base}/api/Instrument/GetInstrumentOptionMarketWatch/{flow}"
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
        return data.get("instrumentOptMarketWatch") or []

    async def _fetch_instrument_detail(
        self, client: httpx.AsyncClient, ins_code: str
    ) -> dict | None:
        url = f"{settings.tsetmc_base}/api/Instrument/GetInstrumentInfo/{ins_code}"
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            return data.get("instrumentInfo") or (data if isinstance(data, dict) else None)
        except Exception:
            return None

    @staticmethod
    def _build_instrument(ins_code: str, detail: dict) -> Instrument:
        name = detail.get("lVal18AFC") or detail.get("lVal18") or ins_code
        name_en = detail.get("lVal18") or detail.get("lVal30") or ""
        underlying = detail.get("baseSymbol") or detail.get("lVal18AFCBase") or ""
        lot_size = int(detail.get("contractSize") or detail.get("zTitad") or 1000)

        try:
            strike = float(detail.get("strikePrice") or detail.get("priceStrike") or 0)
        except (TypeError, ValueError):
            strike = 0.0

        # Expiry encoded in lVal18: e.g. "ARZS-O-14030524" → Jalali 1403/05/24
        expiry_date = _parse_expiry_from_lval18(name_en)

        return Instrument(
            ins_code=ins_code,
            name=name,
            name_en=name_en,
            underlying=underlying,
            contract_type=_parse_contract_type(name),
            strike=strike,
            expiry_date=expiry_date,
            lot_size=lot_size,
        )


async def main() -> None:
    from src.utils.logger import configure_logging

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    finder = InsCodeFinder()
    new_count = await finder.run()
    print(f"\nDiscovery complete. {new_count} new instruments found.")


if __name__ == "__main__":
    asyncio.run(main())
