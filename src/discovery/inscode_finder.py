"""Discover all options instrument codes (insCode) from TSETMC.

Strategy:
1. Fetch the live option market watch for all flows (flow=1 bourse, flow=2 fara-bourse).
2. Each row has insCode_C (call) and insCode_P (put) plus contract metadata.
3. Upsert all discovered instruments into the registry.

Endpoint used:
- Option market watch: GET /api/Instrument/GetInstrumentOptionMarketWatch/{flow}
- Instrument detail:   GET /api/Instrument/GetInstrumentInfo/{insCode}
"""
from __future__ import annotations

import asyncio

import httpx

from src.discovery.registry import Instrument, InstrumentRegistry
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


def _parse_contract_type(name: str) -> str:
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
            # Step 1: collect all insCodes from option market watch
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

            logger.info("discovery.fetch_details", count=len(new_codes))

            # Step 2: fetch and store instrument details for new codes
            for i, code in enumerate(new_codes):
                try:
                    detail = await self._fetch_instrument_detail(client, code)
                    if detail:
                        instrument = self._build_instrument(code, detail)
                        await self.registry.upsert(instrument)
                    if i % 20 == 0:
                        logger.info(
                            "discovery.detail_progress",
                            done=i + 1,
                            total=len(new_codes),
                        )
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
        lot_size = int(detail.get("qTitNShe") or detail.get("zTitad") or 1000)

        try:
            strike = float(detail.get("strikePrice") or detail.get("priceStrike") or 0)
        except (TypeError, ValueError):
            strike = 0.0

        try:
            expiry_date = int(detail.get("lastTradingDate") or detail.get("endDate") or 0)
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
    from src.utils.logger import configure_logging

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    finder = InsCodeFinder()
    new_count = await finder.run()
    print(f"\nDiscovery complete. {new_count} new instruments found.")


if __name__ == "__main__":
    asyncio.run(main())
