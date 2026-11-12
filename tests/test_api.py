"""API smoke tests — health, instruments, candles/ticks 404s, and a
full round trip through raw -> clean -> candle using fixture data.
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.clean import cleaner
from src.storage import clean_store
from src.utils.settings import settings

FIXTURE = Path("data/fixtures/sample_trade_history.json")

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_instruments_list_returns_array():
    r = client.get("/api/instruments")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_candles_404_for_unknown_instrument():
    r = client.get("/api/candles/DOES_NOT_EXIST")
    assert r.status_code == 404


def test_ticks_for_date_404_when_missing():
    r = client.get("/api/ticks/DOES_NOT_EXIST/20240101")
    assert r.status_code == 404


def test_candles_round_trip(tmp_path, monkeypatch):
    # Isolate storage to a temp dir so this doesn't touch real data/clean
    monkeypatch.setattr(settings, "clean_dir", tmp_path)

    ins_code = "API_TEST_001"
    date_int = 20240706
    raw = json.loads(FIXTURE.read_text())
    result = cleaner.clean(raw, ins_code, date_int)
    clean_store.save(ins_code, date_int, result.df)

    r = client.get(f"/api/candles/{ins_code}?resolution=1D")
    assert r.status_code == 200
    candles = r.json()
    assert len(candles) == 1
    assert candles[0]["open"] > 0
