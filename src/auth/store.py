from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from src.auth.security import create_token, hash_password, verify_password
from src.utils.settings import settings


@dataclass
class User:
    id: int
    email: str
    display_name: str


class AuthStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path

    def _connect(self):
        return aiosqlite.connect(str(self.db_path))

    async def register(self, email: str, password: str, display_name: str = "") -> tuple[User | None, str | None]:
        """Returns (user, error_message)."""
        email = email.strip().lower()
        if not email or "@" not in email:
            return None, "ایمیل نامعتبر است"
        if len(password) < 6:
            return None, "رمز عبور باید حداقل ۶ کاراکتر باشد"

        async with self._connect() as db:
            async with db.execute("SELECT id FROM users WHERE email=?", (email,)) as cur:
                if await cur.fetchone():
                    return None, "این ایمیل قبلاً ثبت شده است"

            pw_hash, salt = hash_password(password)
            cursor = await db.execute(
                "INSERT INTO users (email, password_hash, password_salt, display_name, created_at) VALUES (?, ?, ?, ?, ?)",
                (email, pw_hash, salt, display_name or email.split("@")[0], datetime.utcnow().isoformat()),
            )
            await db.commit()
            user_id = cursor.lastrowid

        return User(id=user_id, email=email, display_name=display_name or email.split("@")[0]), None

    async def login(self, email: str, password: str) -> tuple[str | None, str | None]:
        """Returns (token, error_message)."""
        email = email.strip().lower()
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM users WHERE email=?", (email,)) as cur:
                row = await cur.fetchone()

        if row is None or not verify_password(password, row["password_hash"], row["password_salt"]):
            return None, "ایمیل یا رمز عبور اشتباه است"

        token = create_token(row["id"], row["email"])
        return token, None

    async def get_by_id(self, user_id: int) -> Optional[User]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM users WHERE id=?", (user_id,)) as cur:
                row = await cur.fetchone()
                if row is None:
                    return None
                return User(id=row["id"], email=row["email"], display_name=row["display_name"])
