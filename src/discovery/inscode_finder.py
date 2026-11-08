"""Discover all options instrument codes (insCode) from TSETMC.

Strategy (from the project specification):
1. For every trading day since 1402-01-01 (Jalali), fetch the list of all
   traded instruments that day.
2. Keep only options contracts (identified by their name pattern and type code).
3. Accumulate unique insCodes across all days.
4. Fetch instrument detail for each new insCode and store in the registry.

This approach naturally captures expired contracts because they appear in the
daily traded list on the days they were actually traded.

Endpoints used:
- Traded instruments:  GET /api/MarketData/GetTradedInstrumentInDay/{yyyymmdd}
- Instrument detail:   GET /api/Instrument/GetInstrumentInfo/{insCode}
"""
from __future__ import annotations

import asyncio
import re
from datetime import date, timedelta
from typing import Any

import httpx

from src.discovery.registry import Instrument, InstrumentRegistry
from src.utils.datetime_utils import jdate_to_gregorian_int
from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

# TSETMC browser-like headers (required to avoid 403)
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

# Options instrument name patterns:
# Call options in Iran start with ض, put options start with ط (common pattern)
# More robustly we filter by instrument type code
OPTIONS_TYPE_CODES = {"67", "68", "69", "70"}  # common TSETMC option type codes

# Jalali start date — 1402/01/01 → Gregorian 2023/03/21
JALALI_START = (1402, 1, 1)


def _jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    import jdatetime

    return jdatetime.date(jy, jm, jd).togregorian()


def _all_trading_dates_since_start() -> list[int]:
    """Generate all potential trading days (Sun–Thu) from project start to today."""
    # Iran trades Sun=6, Mon=0, Tue=1, Wed=2, Thu=3 in Python's weekday()
    IRAN_TRADING_DAYS = {6, 0, 1, 2, 3}
    start = _jalali_to_gregorian(*JALALI_START)
    end = date.today()
    result = []
    cur = start
    while cur <= end:
        if cur.weekday() in IRAN_TRADING_DAYS:
            result.append(int(cur.strftime("%Y%m%d")))
        cur += timedelta(days=1)
    return result


def _is_option(instrument: dict) -> bool:
    """Return True if the instrument dict represents an options contract."""
    # Filter by type code if available
    type_code = str(instrument.get("cIsin", "") or "")
    name = instrument.get("lVal18AFC", "") or ""
    # Options names typically contain digits and start with ض or ط
    # Also check instrument type (instrumentType, lSecVal, etc.)
    instr_type = str(instrument.get("cSecVal", "")).strip()
    if instr_type in OPTIONS_TYPE_CODES:
        return True
    # Fallback: name-based heuristic
    if re.match(r"^[ضط].{2,}", name):
        return True
    return False


def _parse_contract_type(name: str) -> str:
    """Guess call/put from the instrument name prefix."""
    if name.startswith("ض"):
        return "call"
    if name.startswith("ط"):
        return "put"
    return "unknown"


class InsCodeFinder:
    """Discovers all options instrument codes from TSETMC."""

    def __init__(
        self,
        registry: InstrumentRegistry | None = None,
        rate_limit: float = 2.0,
    ) -> None:
        self.registry = registry or InstrumentRegistry()
        self.rate_limit = rate_limit
        self._min_interval = 1.0 / rate_limit

    async def run(self) -> int:
        """Run full discovery. Returns number of new instruments found."""
        await self.registry.initialize()

        dates = _all_trading_dates_since_start()
        logger.info("discovery.start", total_dates=len(dates))

        known_codes: set[str] = set()
        for inst in await self.registry.list_all():
            known_codes.add(inst.ins_code)

        new_codes: set[str] = set()

        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=settings.crawl_timeout,
            follow_redirects=True,
            trust_env=not settings.bypass_proxy,
        ) as client:
            for i, date_int in enumerate(dates):
                try:
                    daily_instruments = await self._fetch_daily_instruments(
                        client, date_int
                    )
                    options = [d for d in daily_instruments if _is_option(d)]
                    for opt in options:
                        code = opt.get("insCode") or opt.get("instrumentID") or ""
                        if code and code not in known_codes:
                            new_codes.add(code)
                            known_codes.add(code)

                    if i % 50 == 0:
                        logger.info(
                            "discovery.progress",
                            date=date_int,
                            done=i + 1,
                            total=len(dates),
                            new_codes=len(new_codes),
                        )
                    await asyncio.sleep(self._min_interval)

                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 404:
                        # No data for this date (weekend / holiday)
                        continue
                    logger.warning(
                        "discovery.http_error",
                        date=date_int,
                        status=exc.response.status_code,
                    )
                except Exception as exc:
                    logger.warning("discovery.error", date=date_int, error=str(exc))

            # Fetch details for every new code
            logger.info("discovery.fetch_details", count=len(new_codes))
            for code in new_codes:
                try:
                    detail = await self._fetch_instrument_detail(client, code)
                    if detail:
                        instrument = self._build_instrument(code, detail)
                        await self.registry.upsert(instrument)
                    await asyncio.sleep(self._min_interval)
                except Exception as exc:
                    logger.warning(
                        "discovery.detail_error", ins_code=code, error=str(exc)
                    )

        total = await self.registry.count()
        logger.info(
            "discovery.done",
            new_found=len(new_codes),
            total_in_registry=total,
        )
        return len(new_codes)

    async def _fetch_daily_instruments(
        self, client: httpx.AsyncClient, date_int: int
    ) -> list[dict]:
        """Fetch list of all traded instruments for a given date."""
        url = f"{settings.tsetmc_base}/api/MarketData/GetTradedInstrumentInDay/{date_int}"
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
        # Response key varies; try common keys
        for key in ("instrumentTradeDataList", "tradeData", "data", "Data"):
            if key in data:
                return data[key] or []
        # If it's already a list
        if isinstance(data, list):
            return data
        return []

    async def _fetch_instrument_detail(
        self, client: httpx.AsyncClient, ins_code: str
    ) -> dict | None:
        """Fetch detailed metadata for a single instrument."""
        url = f"{settings.tsetmc_base}/api/Instrument/GetInstrumentInfo/{ins_code}"
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            # Try common keys
            for key in ("instrumentInfo", "instrumentDetail", "data", "Data"):
                if key in data:
                    return data[key]
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    @staticmethod
    def _build_instrument(ins_code: str, detail: dict) -> Instrument:
        """Build an Instrument dataclass from a raw API detail dict."""
        name = detail.get("lVal18AFC") or detail.get("lVal18") or ins_code
        name_en = detail.get("lVal18") or detail.get("lVal30") or ""
        underlying = detail.get("baseSymbol") or detail.get("lVal18AFCBase") or ""
        lot_size = int(detail.get("qTitNShe") or detail.get("zTitad") or 1000)

        # Strike price
        strike_raw = detail.get("strikePrice") or detail.get("priceStrike") or 0
        try:
            strike = float(strike_raw)
        except (TypeError, ValueError):
            strike = 0.0

        # Expiry
        expiry_raw = detail.get("lastTradingDate") or detail.get("endDate") or 0
        try:
            expiry_date = int(expiry_raw)
        except (TypeError, ValueError):
            expiry_date = 0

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
    """CLI entry point."""
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    finder = InsCodeFinder()
    new_count = await finder.run()
    print(f"\n✅ Discovery complete. {new_count} new instruments found.")


if __name__ == "__main__":
    asyncio.run(main())
