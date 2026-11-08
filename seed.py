"""Seed script — loads fixture data into the registry and clean store.

Useful for testing the API locally without running a full crawl.

Usage:
    python seed.py
"""
import asyncio
import json
from pathlib import Path

from src.clean import cleaner
from src.discovery.registry import Instrument, InstrumentRegistry
from src.storage import clean_store, raw_store
from src.utils.settings import settings

FIXTURE = Path("data/fixtures/sample_trade_history.json")

SAMPLE_INSTRUMENTS = [
    Instrument(
        ins_code="TEST_CALL_001",
        name="ضخودرو۰۳۰۲",
        underlying="IKCO",
        contract_type="call",
        strike=15000.0,
        expiry_date=20240320,
        lot_size=1000,
        is_active=True,
    ),
    Instrument(
        ins_code="TEST_PUT_001",
        name="طخودرو۰۳۰۲",
        underlying="IKCO",
        contract_type="put",
        strike=15000.0,
        expiry_date=20240320,
        lot_size=1000,
        is_active=True,
    ),
    Instrument(
        ins_code="TEST_CALL_002",
        name="ضفولا۰۴۰۱",
        underlying="MOBARAKEH",
        contract_type="call",
        strike=8000.0,
        expiry_date=20240620,
        lot_size=1000,
        is_active=True,
    ),
]


async def main():
    settings.ensure_dirs()

    if not FIXTURE.exists():
        print(f"Fixture not found: {FIXTURE}")
        return

    registry = InstrumentRegistry()
    await registry.initialize()

    raw = json.loads(FIXTURE.read_text())

    for inst in SAMPLE_INSTRUMENTS:
        await registry.upsert(inst)

        # Save raw fixture
        raw_store.save(inst.ins_code, 20240706, raw)

        # Clean and save
        result = cleaner.clean(raw, inst.ins_code, 20240706)
        if result.df is not None and not result.df.empty:
            clean_store.save(inst.ins_code, 20240706, result.df)

        print(f"  seeded: {inst.ins_code} ({inst.name})")

    total = await registry.count()
    print(f"\nDone. {total} instruments in registry.")


if __name__ == "__main__":
    asyncio.run(main())
