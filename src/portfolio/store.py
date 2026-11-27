from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from src.utils.settings import settings


@dataclass
class Position:
    id: int
    user_id: int
    ins_code: str
    side: str  # 'long' | 'short'
    quantity: float
    entry_price: float
    entry_date: str
    notes: str = ""
    target_weight: float = 0


class PortfolioStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path

    def _connect(self):
        return aiosqlite.connect(str(self.db_path))

    async def add(
        self,
        user_id: int,
        ins_code: str,
        side: str,
        quantity: float,
        entry_price: float,
        entry_date: str = "",
        notes: str = "",
    ) -> Position:
        async with self._connect() as db:
            cursor = await db.execute(
                "INSERT INTO portfolio_positions (user_id, ins_code, side, quantity, entry_price, entry_date, notes, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, ins_code, side, quantity, entry_price, entry_date or datetime.utcnow().strftime("%Y-%m-%d"), notes, datetime.utcnow().isoformat()),
            )
            await db.commit()
            return Position(
                id=cursor.lastrowid,
                user_id=user_id,
                ins_code=ins_code,
                side=side,
                quantity=quantity,
                entry_price=entry_price,
                entry_date=entry_date,
                notes=notes,
                target_weight=0,
            )

    async def list_for_user(self, user_id: int) -> list[Position]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM portfolio_positions WHERE user_id=? ORDER BY created_at DESC", (user_id,)
            ) as cur:
                rows = await cur.fetchall()
                return [
                    Position(
                        id=r["id"], user_id=r["user_id"], ins_code=r["ins_code"], side=r["side"],
                        quantity=r["quantity"], entry_price=r["entry_price"],
                        entry_date=r["entry_date"] or "", notes=r["notes"] or "",
                        target_weight=r["target_weight"] or 0,
                    )
                    for r in rows
                ]

    async def delete(self, position_id: int, user_id: int) -> bool:
        """Delete only if it belongs to user_id — prevents cross-user deletion."""
        async with self._connect() as db:
            cursor = await db.execute(
                "DELETE FROM portfolio_positions WHERE id=? AND user_id=?", (position_id, user_id)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def update_weight(self, position_id: int, user_id: int, target_weight: float) -> bool:
        async with self._connect() as db:
            cursor = await db.execute(
                "UPDATE portfolio_positions SET target_weight=? WHERE id=? AND user_id=?",
                (target_weight, position_id, user_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def get(self, position_id: int) -> Optional[Position]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM portfolio_positions WHERE id=?", (position_id,)) as cur:
                r = await cur.fetchone()
                if r is None:
                    return None
                return Position(
                    id=r["id"], user_id=r["user_id"], ins_code=r["ins_code"], side=r["side"],
                    quantity=r["quantity"], entry_price=r["entry_price"],
                    entry_date=r["entry_date"] or "", notes=r["notes"] or "",
                    target_weight=r["target_weight"] or 0,
                )
