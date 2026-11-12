"""Tests for shared datetime utilities."""
from src.utils.datetime_utils import (
    heven_to_time_str,
    heven_to_datetime,
    jdate_to_gregorian_int,
    gregorian_int_to_jdate,
    is_trading_day,
)


def test_heven_to_time_str():
    assert heven_to_time_str(90005) == "09:00:05"
    assert heven_to_time_str(104045) == "10:40:45"
    assert heven_to_time_str(235959) == "23:59:59"


def test_heven_to_datetime_tehran_tz():
    dt = heven_to_datetime(20230524, 90005)
    assert dt.year == 2023 and dt.month == 5 and dt.day == 24
    assert dt.hour == 9 and dt.minute == 0 and dt.second == 5
    assert dt.tzinfo is not None


def test_jdate_gregorian_roundtrip():
    jdate = 14020315
    greg = jdate_to_gregorian_int(jdate)
    back = gregorian_int_to_jdate(greg)
    assert back == jdate


def test_is_trading_day_excludes_friday_saturday():
    # 2024-01-05 is a Friday, 2024-01-06 is a Saturday
    assert not is_trading_day(20240105)
    assert not is_trading_day(20240106)
    # 2024-01-07 is a Sunday — trading day in Iran
    assert is_trading_day(20240107)
