"""Shared datetime utilities for TSETMC tick data."""
from __future__ import annotations

import re
from datetime import datetime, timezone, timedelta

import pytz

TEHRAN_TZ = pytz.timezone("Asia/Tehran")
UTC_TZ = timezone.utc


def heven_to_time_str(heven: int) -> str:
    """Convert TSETMC hEven integer to HH:MM:SS string.

    Examples:
        90005  -> "09:00:05"
        104045 -> "10:40:45"
        235959 -> "23:59:59"
    """
    h = heven // 10000
    m = (heven % 10000) // 100
    s = heven % 100
    return f"{h:02d}:{m:02d}:{s:02d}"


def heven_to_datetime(date_int: int, heven: int) -> datetime:
    """Convert TSETMC date integer + hEven integer to a timezone-aware datetime.

    Args:
        date_int: Date as integer yyyymmdd (e.g. 20230524).
        heven: Time as integer (e.g. 104045 → 10:40:45).

    Returns:
        datetime in Asia/Tehran timezone.
    """
    date_str = str(date_int)
    time_str = heven_to_time_str(heven)
    naive = datetime.strptime(f"{date_str} {time_str}", "%Y%m%d %H:%M:%S")
    return TEHRAN_TZ.localize(naive)


def to_utc(dt: datetime) -> datetime:
    """Convert any aware datetime to UTC."""
    return dt.astimezone(UTC_TZ)


def jdate_to_gregorian_int(jdate_int: int) -> int:
    """Convert a Jalali date integer (yyyymmdd) to a Gregorian date integer.

    Args:
        jdate_int: Jalali date e.g. 14020315.

    Returns:
        Gregorian date integer e.g. 20230605.
    """
    import jdatetime  # lazy import

    s = str(jdate_int)
    jy, jm, jd = int(s[:4]), int(s[4:6]), int(s[6:8])
    gdate = jdatetime.date(jy, jm, jd).togregorian()
    return int(gdate.strftime("%Y%m%d"))


def gregorian_int_to_jdate(gdate_int: int) -> int:
    """Convert Gregorian date integer to Jalali date integer."""
    import jdatetime

    s = str(gdate_int)
    gy, gm, gd = int(s[:4]), int(s[4:6]), int(s[6:8])
    from datetime import date as _date

    jd = jdatetime.date.fromgregorian(date=_date(gy, gm, gd))
    return int(jd.strftime("%Y%m%d"))


def is_trading_day(date_int: int) -> bool:
    """Return True if the Gregorian date is an Iranian stock market trading day.

    TSETMC trades Sunday through Thursday (weekdays 6, 0, 1, 2, 3).
    Friday (4) and Saturday (5) are off.
    """
    from datetime import date as _date

    s = str(date_int)
    d = _date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    return d.weekday() in (0, 1, 2, 3, 6)


def trading_days_since(start_jdate_int: int) -> list[int]:
    """Return all Gregorian trading day integers from a Jalali start date to today.

    Args:
        start_jdate_int: Jalali date e.g. 14020101 (= 2023-03-21).

    Returns:
        List of Gregorian date integers for each trading day.
    """
    from datetime import date as _date

    start_greg = jdate_to_gregorian_int(start_jdate_int)
    today = int(_date.today().strftime("%Y%m%d"))
    return [d for d in date_range_gregorian(start_greg, today) if is_trading_day(d)]


def date_range_gregorian(start_int: int, end_int: int) -> list[int]:
    """Generate a list of Gregorian date integers from start to end (inclusive).

    Args:
        start_int: Start date as yyyymmdd integer.
        end_int: End date as yyyymmdd integer.

    Returns:
        List of date integers.
    """
    start = datetime.strptime(str(start_int), "%Y%m%d").date()
    end = datetime.strptime(str(end_int), "%Y%m%d").date()
    result = []
    current = start
    while current <= end:
        result.append(int(current.strftime("%Y%m%d")))
        current += timedelta(days=1)
    return result
