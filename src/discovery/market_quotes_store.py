"""Current whole-market snapshot from TSETMC's MarketWatch feed."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone

import aiosqlite

from src.utils.settings import settings


@dataclass
class MarketQuote:
    ins_code: str
    symbol: str
    name: str
    last_price: float
    close_price: float
    yesterday_price: float
    first_price: float
    high_price: float
    low_price: float
    volume: float
    trades: float
    value: float
    eps: float
    pe: float | None
    bid_price: float
    bid_volume: float
    ask_price: float
    ask_volume: float
    updated_at: str = ""


class MarketQuotesStore:
    async def replace(self, quotes: list[MarketQuote]) -> None:
        if not quotes:
            return
        now = datetime.now(timezone.utc).isoformat()
        rows = []
        for quote in quotes:
            quote.updated_at = now
            rows.append(asdict(quote))
        columns = list(rows[0])
        placeholders = ", ".join(f":{key}" for key in columns)
        updates = ", ".join(f"{key}=excluded.{key}" for key in columns if key != "ins_code")
        async with aiosqlite.connect(settings.db_path) as db:
            await db.executemany(
                f"INSERT INTO market_quotes ({', '.join(columns)}) VALUES ({placeholders}) "
                f"ON CONFLICT(ins_code) DO UPDATE SET {updates}",
                rows,
            )
            await db.execute("DELETE FROM market_quotes WHERE updated_at != ?", (now,))
            await db.commit()

    async def list(self, limit: int = 5000) -> list[dict]:
        async with aiosqlite.connect(settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            rows = await (await db.execute(
                "SELECT * FROM market_quotes ORDER BY value DESC LIMIT ?", (limit,)
            )).fetchall()
            return [dict(row) for row in rows]

    async def get_by_symbol(self, symbol: str) -> dict | None:
        async with aiosqlite.connect(settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            row = await (await db.execute(
                "SELECT * FROM market_quotes WHERE symbol=? LIMIT 1", (symbol,)
            )).fetchone()
            return dict(row) if row else None

    async def list_underlying_quotes(self) -> list[dict]:
        """Join resolved option underlyings to the current market snapshot."""
        async with aiosqlite.connect(settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            rows = await (await db.execute(
                "SELECT u.symbol AS underlying, u.name, u.ins_code, "
                "m.symbol AS market_symbol, m.last_price, m.close_price, "
                "m.yesterday_price, m.volume, m.value, m.updated_at "
                "FROM underlyings u LEFT JOIN market_quotes m ON m.ins_code=u.ins_code "
                "ORDER BY u.symbol"
            )).fetchall()
            return [dict(row) for row in rows]
