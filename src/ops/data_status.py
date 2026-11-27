from __future__ import annotations

import shutil
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.storage.live_snapshot_store import snapshot_count
from src.storage import option_daily_store
from src.utils.settings import settings


@dataclass
class DataStatus:
    instruments: int
    instruments_started: int
    instruments_with_clean_data: int
    real_raw_days: int
    clean_days: int
    option_daily_files: int
    option_daily_with_trades: int
    option_daily_empty: int
    option_daily_corrupt: int
    option_daily_coverage_pct: float
    empty_day_manifests: int
    resolved_underlyings: int
    underlying_price_files: int
    live_quotes: int
    market_quotes: int
    live_last_updated: str | None
    live_age_seconds: int | None
    live_snapshots: int
    disk_free_gb: float

    def to_dict(self) -> dict:
        return asdict(self)


def collect() -> DataStatus:
    conn = sqlite3.connect(settings.db_path)
    instrument_codes = [row[0] for row in conn.execute("SELECT ins_code FROM instruments")]
    instruments = len(instrument_codes)
    try:
        resolved = conn.execute(
            "SELECT COUNT(*) FROM underlyings WHERE ins_code IS NOT NULL AND ins_code != ''"
        ).fetchone()[0]
    except sqlite3.OperationalError:
        resolved = 0
    try:
        live_quotes = conn.execute("SELECT COUNT(*) FROM live_quotes").fetchone()[0]
        live_updated = conn.execute("SELECT MAX(updated_at) FROM live_quotes").fetchone()[0]
    except sqlite3.OperationalError:
        live_quotes, live_updated = 0, None
    try:
        market_quotes = conn.execute("SELECT COUNT(*) FROM market_quotes").fetchone()[0]
    except sqlite3.OperationalError:
        market_quotes = 0
    conn.close()

    live_age = None
    if live_updated:
        stamp = datetime.fromisoformat(live_updated)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        live_age = max(0, int((datetime.now(timezone.utc) - stamp).total_seconds()))

    raw_folders = [p for p in settings.raw_dir.iterdir() if p.is_dir()] if settings.raw_dir.exists() else []
    clean_folders = [p for p in settings.clean_dir.iterdir() if p.is_dir()] if settings.clean_dir.exists() else []
    real_raw_days = sum(1 for p in settings.raw_dir.glob("*/*.json.gz") if not p.name.startswith("_"))
    manifests = sum(1 for _ in settings.raw_dir.glob("*/_empty_dates.json.gz"))
    clean_days = sum(1 for _ in settings.clean_dir.glob("*/*.parquet"))
    baseline_statuses = [option_daily_store.inspect(code) for code in instrument_codes]
    baseline_files = sum(status.audited for status in baseline_statuses)
    baseline_corrupt = sum(status.corrupt for status in baseline_statuses)
    baseline_with_trades = sum(
        status.audited and not status.corrupt and status.traded_days > 0
        for status in baseline_statuses
    )
    baseline_empty = sum(
        status.audited and not status.corrupt and status.traded_days == 0
        for status in baseline_statuses
    )
    underlying_dir = settings.data_dir / "underlying"
    underlying_files = sum(1 for _ in underlying_dir.glob("*.parquet")) if underlying_dir.exists() else 0
    disk = shutil.disk_usage(settings.data_dir)

    return DataStatus(
        instruments=instruments,
        instruments_started=len(raw_folders),
        instruments_with_clean_data=len(clean_folders),
        real_raw_days=real_raw_days,
        clean_days=clean_days,
        option_daily_files=baseline_files,
        option_daily_with_trades=baseline_with_trades,
        option_daily_empty=baseline_empty,
        option_daily_corrupt=baseline_corrupt,
        option_daily_coverage_pct=round(100 * baseline_files / instruments, 2) if instruments else 0,
        empty_day_manifests=manifests,
        resolved_underlyings=resolved,
        underlying_price_files=underlying_files,
        live_quotes=live_quotes,
        market_quotes=market_quotes,
        live_last_updated=live_updated,
        live_age_seconds=live_age,
        live_snapshots=snapshot_count(),
        disk_free_gb=round(disk.free / (1024**3), 2),
    )
