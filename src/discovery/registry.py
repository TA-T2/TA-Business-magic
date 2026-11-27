"""Instrument registry — stores metadata for all discovered instruments.

The registry uses a local SQLite database so it survives restarts and can
be queried efficiently without loading all raw files.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from src.utils.logger import get_logger
from src.utils.settings import settings

logger = get_logger(__name__)

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS instruments (
    ins_code        TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    name_en         TEXT,
    full_name       TEXT,
    underlying      TEXT,          -- underlying asset code (e.g. IKCO)
    contract_type   TEXT,          -- 'call' | 'put'
    strike          REAL,
    expiry_date     INTEGER,       -- yyyymmdd Gregorian
    lot_size        INTEGER,       -- shares per contract
    first_seen_date INTEGER,       -- yyyymmdd of first trade
    last_seen_date  INTEGER,       -- yyyymmdd of last tick fetch
    is_active       INTEGER DEFAULT 1,
    tick_days       INTEGER DEFAULT 0,   -- number of days with tick data
    created_at      TEXT,
    updated_at      TEXT
);

CREATE INDEX IF NOT EXISTS idx_underlying ON instruments(underlying);
CREATE INDEX IF NOT EXISTS idx_expiry     ON instruments(expiry_date);
CREATE INDEX IF NOT EXISTS idx_active     ON instruments(is_active);

CREATE TABLE IF NOT EXISTS underlyings (
    symbol          TEXT PRIMARY KEY,  -- e.g. 'ارزش' (matches instruments.underlying)
    ins_code        TEXT,              -- TSETMC insCode of the underlying equity/ETF
    name            TEXT,              -- full display name
    resolved_at     TEXT
);

-- Live snapshot from GetInstrumentOptionMarketWatch — refreshed every
-- few minutes by `python main.py live-update`. One row per *active*
-- option contract; carries its own underlying price/insCode inline,
-- so it doubles as the underlying resolver for active contracts.
CREATE TABLE IF NOT EXISTS live_quotes (
    ins_code            TEXT PRIMARY KEY,
    contract_type       TEXT,
    pair_ins_code       TEXT,
    underlying_ins_code TEXT,
    underlying_name     TEXT,
    underlying_price    REAL,
    strike              REAL,
    expiry_date         INTEGER,
    remained_days       INTEGER,
    last_price          REAL,
    close_price         REAL,
    prev_close          REAL,
    open_interest        REAL,
    bid_price            REAL,
    bid_vol               REAL,
    ask_price             REAL,
    ask_vol                REAL,
    volume                  REAL,
    trades                    REAL,
    updated_at                 TEXT
);

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    email           TEXT UNIQUE NOT NULL,
    password_hash   TEXT NOT NULL,
    password_salt   TEXT NOT NULL,
    display_name    TEXT,
    created_at      TEXT
);

CREATE TABLE IF NOT EXISTS portfolio_positions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    ins_code        TEXT NOT NULL,
    side            TEXT NOT NULL,     -- 'long' | 'short'
    quantity        REAL NOT NULL,     -- number of contracts
    entry_price     REAL NOT NULL,     -- premium paid/received per unit
    entry_date      TEXT,
    notes           TEXT,
    target_weight   REAL DEFAULT 0,
    created_at      TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_positions_user ON portfolio_positions(user_id);
CREATE INDEX IF NOT EXISTS idx_live_underlying ON live_quotes(underlying_ins_code);

CREATE TABLE IF NOT EXISTS market_quotes (
    ins_code        TEXT PRIMARY KEY,
    symbol          TEXT,
    name            TEXT,
    last_price      REAL,
    close_price     REAL,
    yesterday_price REAL,
    first_price     REAL,
    high_price      REAL,
    low_price       REAL,
    volume          REAL,
    trades          REAL,
    value           REAL,
    eps             REAL,
    pe              REAL,
    bid_price       REAL,
    bid_volume      REAL,
    ask_price       REAL,
    ask_volume      REAL,
    updated_at      TEXT
);
CREATE INDEX IF NOT EXISTS idx_market_symbol ON market_quotes(symbol);
"""


@dataclass
class Instrument:
    ins_code: str
    name: str
    name_en: str = ""
    full_name: str = ""
    underlying: str = ""
    contract_type: str = ""  # 'call' | 'put'
    strike: float = 0.0
    expiry_date: int = 0
    lot_size: int = 1000
    first_seen_date: int = 0
    last_seen_date: int = 0
    is_active: bool = True
    tick_days: int = 0
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_active"] = int(self.is_active)
        return d


class InstrumentRegistry:
    """Async SQLite-backed instrument registry."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path

    def _connect(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        return aiosqlite.connect(str(self.db_path))

    async def initialize(self) -> None:
        """Create tables if they don't exist."""
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            await db.executescript(CREATE_TABLE_SQL)
            columns = {
                row[1]
                for row in await (await db.execute("PRAGMA table_info(instruments)")).fetchall()
            }
            if "full_name" not in columns:
                await db.execute("ALTER TABLE instruments ADD COLUMN full_name TEXT DEFAULT ''")
            portfolio_columns = {
                row[1]
                for row in await (await db.execute("PRAGMA table_info(portfolio_positions)")).fetchall()
            }
            if "target_weight" not in portfolio_columns:
                await db.execute("ALTER TABLE portfolio_positions ADD COLUMN target_weight REAL DEFAULT 0")
            await db.commit()
        logger.info("registry.initialized", db=str(self.db_path))

    async def upsert(self, instrument: Instrument) -> None:
        """Insert or update an instrument record."""
        instrument.updated_at = datetime.utcnow().isoformat()
        d = instrument.to_dict()
        columns = ", ".join(d.keys())
        placeholders = ", ".join(f":{k}" for k in d)
        updates = ", ".join(
            f"{k}=excluded.{k}" for k in d if k != "ins_code"
        )
        sql = (
            f"INSERT INTO instruments ({columns}) VALUES ({placeholders}) "
            f"ON CONFLICT(ins_code) DO UPDATE SET {updates}"
        )
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            await db.execute(sql, d)
            await db.commit()

    async def get(self, ins_code: str) -> Optional[Instrument]:
        """Fetch a single instrument by insCode."""
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM instruments WHERE ins_code=?", (ins_code,)
            ) as cursor:
                row = await cursor.fetchone()
                if row is None:
                    return None
                return self._row_to_instrument(dict(row))

    async def list_all(self, active_only: bool = False) -> list[Instrument]:
        """Return all instruments, optionally filtering to active ones."""
        sql = "SELECT * FROM instruments"
        if active_only:
            sql += " WHERE is_active=1"
        sql += " ORDER BY name"
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql) as cursor:
                rows = await cursor.fetchall()
                return [self._row_to_instrument(dict(r)) for r in rows]

    async def count(self) -> int:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT COUNT(*) FROM instruments") as cur:
                row = await cur.fetchone()
                return row[0] if row else 0

    async def increment_tick_days(self, ins_code: str) -> None:
        """Increment the tick_days counter for an instrument."""
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            await db.execute(
                "UPDATE instruments SET tick_days=tick_days+1, updated_at=? WHERE ins_code=?",
                (datetime.utcnow().isoformat(), ins_code),
            )
            await db.commit()

    async def distinct_underlyings(self) -> list[str]:
        """Return all distinct non-empty underlying symbols in use."""
        async with self._connect() as db:
            async with db.execute(
                "SELECT DISTINCT underlying FROM instruments WHERE underlying != '' ORDER BY underlying"
            ) as cursor:
                rows = await cursor.fetchall()
                return [r[0] for r in rows]

    async def upsert_underlying(self, symbol: str, ins_code: str, name: str) -> None:
        async with self._connect() as db:
            await db.execute(
                "INSERT INTO underlyings (symbol, ins_code, name, resolved_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(symbol) DO UPDATE SET ins_code=excluded.ins_code, name=excluded.name, resolved_at=excluded.resolved_at",
                (symbol, ins_code, name, datetime.utcnow().isoformat()),
            )
            await db.commit()

    async def get_underlying_ins_code(self, symbol: str) -> Optional[str]:
        async with self._connect() as db:
            async with db.execute(
                "SELECT ins_code FROM underlyings WHERE symbol=?", (symbol,)
            ) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else None

    async def list_underlyings(self) -> dict[str, str]:
        """Return {symbol: ins_code} for all resolved underlyings."""
        async with self._connect() as db:
            async with db.execute("SELECT symbol, ins_code FROM underlyings") as cursor:
                rows = await cursor.fetchall()
                return {r[0]: r[1] for r in rows if r[1]}

    @staticmethod
    def _row_to_instrument(row: dict) -> Instrument:
        row["is_active"] = bool(row.get("is_active", 1))
        return Instrument(**row)
