"""Tests for password hashing and session tokens."""
import time

from src.auth.security import create_token, hash_password, verify_password, verify_token


def test_hash_and_verify_roundtrip():
    h, salt = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", h, salt)
    assert not verify_password("wrong password", h, salt)


def test_hash_is_salted_differently_each_time():
    h1, salt1 = hash_password("same-password")
    h2, salt2 = hash_password("same-password")
    assert salt1 != salt2
    assert h1 != h2


def test_token_roundtrip():
    token = create_token(42, "user@example.com")
    payload = verify_token(token)
    assert payload is not None
    assert payload["uid"] == 42
    assert payload["email"] == "user@example.com"


def test_token_rejects_tampering():
    token = create_token(1, "a@b.com")
    payload_b, sig = token.split(".", 1)
    tampered = f"{payload_b}.{'0' * len(sig)}"
    assert verify_token(tampered) is None


def test_token_rejects_garbage():
    assert verify_token("not-a-token") is None
    assert verify_token("") is None


def test_token_expiry(monkeypatch):
    from src.utils.settings import settings

    monkeypatch.setattr(settings, "token_ttl_hours", 0)
    token = create_token(1, "a@b.com")
    time.sleep(1.1)
    assert verify_token(token) is None
