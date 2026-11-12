"""Tests for quality-check edge cases not covered in test_cleaner.py."""
import pandas as pd

from src.clean.quality import check


def _df(rows):
    """rows: list of (ts_str, price, volume)"""
    df = pd.DataFrame(rows, columns=["ts_tehran", "price", "volume"])
    df["ts_tehran"] = pd.to_datetime(df["ts_tehran"])
    return df


def test_flags_large_price_jump():
    df = _df([
        ("2024-01-01 09:00:00", 100, 1),
        ("2024-01-01 09:01:00", 130, 1),  # +30% jump
    ])
    report = check(df, "TEST", 20240101, dropped=0)
    assert any("price jumps" in i for i in report.issues)


def test_flags_large_time_gap():
    df = _df([
        ("2024-01-01 09:00:00", 100, 1),
        ("2024-01-01 11:00:00", 101, 1),  # 2h gap > 30min threshold
    ])
    report = check(df, "TEST", 20240101, dropped=0)
    assert len(report.time_gaps) == 1
    assert report.time_gaps[0] > 1800


def test_coverage_pct_computation():
    df = _df([("2024-01-01 09:00:00", 100, 1)] * 8)
    report = check(df, "TEST", 20240101, dropped=2)
    assert report.total_ticks == 8
    assert report.dropped_ticks == 2
    assert report.coverage_pct == 80.0


def test_no_issues_on_clean_data():
    df = _df([
        ("2024-01-01 09:00:00", 100, 1),
        ("2024-01-01 09:01:00", 101, 1),
        ("2024-01-01 09:02:00", 102, 1),
    ])
    report = check(df, "TEST", 20240101, dropped=0)
    assert report.issues == []
    assert report.has_data
