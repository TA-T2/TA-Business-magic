"""Storage for the live option-market snapshot (live_quotes table).

Refreshed by src/crawl/marketwatch_scraper.py every few minutes. This
is a snapshot, not a time series — each refresh overwrites prior values
for the same insCode.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from src.utils.settings import settings


@dataclass
class LiveQuote:
    ins_code: str
    contract_type: str
    pair_ins_code: str
    underlying_ins_code: str
    underlying_name: str
    underlying_price: float
    strike: float
    expiry_date: int
    remained_days: int
    last_price: float
    close_price: float
    prev_close: float
    open_interest: float
    bid_price: float
    bid_vol: float
    ask_price: float
    ask_vol: float
    volume: float
    trades: float
    updated_at: str = ""


class LiveQuotesStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path

    def _connect(self):
        return aiosqlite.connect(str(self.db_path))

    async def upsert_many(self, quotes: list[LiveQuote], replace: bool = False) -> None:
        if not quotes:
            return
        now = datetime.utcnow().isoformat()
        rows = []
        for q in quotes:
            q.updated_at = now
            rows.append(asdict(q))

        columns = list(rows[0].keys())
        placeholders = ", ".join(f":{c}" for c in columns)
        updates = ", ".join(f"{c}=excluded.{c}" for c in columns if c != "ins_code")
        sql = (
            f"INSERT INTO live_quotes ({', '.join(columns)}) VALUES ({placeholders}) "
            f"ON CONFLICT(ins_code) DO UPDATE SET {updates}"
        )
        async with self._connect() as db:
            await db.executemany(sql, rows)
            if replace:
                # A complete MarketWatch refresh is authoritative: contracts
                # that disappeared are expired/inactive and must not remain in
                # the live chain or portfolio mark-to-market snapshot.
                await db.execute("DELETE FROM live_quotes WHERE updated_at != ?", (now,))
                # A contract is active only when it is present in the latest
                # complete MarketWatch snapshot. Expiry alone is insufficient:
                # some future contracts are discovered before trading starts.
                await db.execute("UPDATE instruments SET is_active=0")
                await db.execute(
                    """
                    UPDATE instruments SET is_active=1
                    WHERE ins_code IN (SELECT ins_code FROM live_quotes)
                    """
                )
            await db.commit()

    async def get(self, ins_code: str) -> Optional[LiveQuote]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM live_quotes WHERE ins_code=?", (ins_code,)) as cur:
                row = await cur.fetchone()
                return LiveQuote(**dict(row)) if row else None

    async def list(self, limit: int = 5000) -> list[LiveQuote]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM live_quotes ORDER BY volume DESC, trades DESC LIMIT ?", (limit,)
            ) as cur:
                rows = await cur.fetchall()
                return [LiveQuote(**dict(r)) for r in rows]

    async def get_underlying_price(self, underlying_ins_code: str) -> Optional[float]:
        async with self._connect() as db:
            async with db.execute(
                "SELECT underlying_price FROM live_quotes WHERE underlying_ins_code=? ORDER BY updated_at DESC LIMIT 1",
                (underlying_ins_code,),
            ) as cur:
                row = await cur.fetchone()
                return row[0] if row else None

    async def list_for_underlying(self, underlying_ins_code: str) -> list[LiveQuote]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM live_quotes WHERE underlying_ins_code=? ORDER BY strike", (underlying_ins_code,)
            ) as cur:
                rows = await cur.fetchall()
                return [LiveQuote(**dict(r)) for r in rows]

    async def count(self) -> int:
        async with self._connect() as db:
            async with db.execute("SELECT COUNT(*) FROM live_quotes") as cur:
                row = await cur.fetchone()
                return row[0] if row else 0

    async def last_updated(self) -> Optional[str]:
        async with self._connect() as db:
            async with db.execute("SELECT MAX(updated_at) FROM live_quotes") as cur:
                row = await cur.fetchone()
                return row[0] if row else None
