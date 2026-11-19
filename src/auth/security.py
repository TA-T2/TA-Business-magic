"""Password hashing and session tokens — stdlib only.

No bcrypt/PyJWT dependency: the project vendors wheels for offline
Docker builds (see Dockerfile), so adding a new dependency means also
re-vendoring its wheel. hashlib.pbkdf2_hmac (600k iterations, per
OWASP's 2023 guidance for PBKDF2-SHA256) and a plain HMAC-signed token
cover the same ground without that step.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from src.utils.settings import settings

PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> tuple[str, str]:
    """Returns (hash_hex, salt_hex)."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return digest.hex(), salt


def verify_password(password: str, hash_hex: str, salt_hex: str) -> bool:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), PBKDF2_ITERATIONS)
    return hmac.compare_digest(digest.hex(), hash_hex)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_token(user_id: int, email: str) -> str:
    """Minimal HMAC-signed, base64url token: payload.signature."""
    payload = {"uid": user_id, "email": email, "exp": int(time.time()) + settings.token_ttl_hours * 3600}
    payload_b = _b64url(json.dumps(payload).encode())
    sig = hmac.new(settings.secret_key.encode(), payload_b.encode(), hashlib.sha256).hexdigest()
    return f"{payload_b}.{sig}"


def verify_token(token: str) -> dict | None:
    """Returns the payload dict if valid and unexpired, else None."""
    try:
        payload_b, sig = token.split(".", 1)
    except ValueError:
        return None

    expected_sig = hmac.new(settings.secret_key.encode(), payload_b.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None

    try:
        payload = json.loads(_b64url_decode(payload_b))
    except Exception:
        return None

    if payload.get("exp", 0) < time.time():
        return None

    return payload
