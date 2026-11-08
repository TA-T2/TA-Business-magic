"""Basic tests for the cleaner module."""
import json
from pathlib import Path

import pytest

from src.clean.cleaner import clean
from src.clean.quality import check


FIXTURE = Path("data/fixtures/sample_trade_history.json")


def load_fixture() -> dict:
    return json.loads(FIXTURE.read_text())


def test_clean_returns_sorted_df():
    raw = load_fixture()
    result = clean(raw, "TEST123", 20240706)
    df = result.df

    assert not df.empty
    assert list(df.columns[:3]) == ["ts_tehran", "ts_utc", "h_even"]
    # Should be sorted oldest first
    times = df["ts_tehran"].tolist()
    assert times == sorted(times)


def test_clean_correct_row_count():
    raw = load_fixture()
    result = clean(raw, "TEST123", 20240706)
    # Fixture has 4 valid rows
    assert len(result.df) == 4
    assert result.dropped == 0


def test_clean_empty_input():
    result = clean({"tradeHistory": []}, "TEST", 20240706)
    assert result.df.empty
    assert result.reason == "empty"


def test_quality_check_flags_no_data():
    import pandas as pd
    report = check(pd.DataFrame(), "TEST", 20240706, dropped=5)
    assert not report.has_data
    assert report.dropped_ticks == 5


def test_quality_check_valid_data():
    raw = load_fixture()
    result = clean(raw, "TEST123", 20240706)
    report = check(result.df, "TEST123", 20240706, result.dropped)
    assert report.has_data
    assert report.total_ticks == 4
    assert report.price_range[0] > 0
