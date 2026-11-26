"""Compressed, append-only history for MarketWatch snapshots.

The SQLite ``live_quotes`` table serves the latest values. This store keeps
changed snapshots so intraday state remains auditable without millions of rows.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from src.discovery.live_quotes_store import LiveQuote
from src.utils.settings import settings


def save_if_changed(quotes: list[LiveQuote], complete: bool) -> Path | None:
    if not quotes:
        return None

    now = datetime.now(timezone.utc)
    payload = {
        "captured_at": now.isoformat(),
        "complete": complete,
        "quotes": [asdict(q) for q in sorted(quotes, key=lambda q: q.ins_code)],
    }
    # Exclude capture time from the equality check.
    digest_quotes = [
        {key: value for key, value in quote.items() if key != "updated_at"}
        for quote in payload["quotes"]
    ]
    digest_payload = json.dumps(
        {"complete": complete, "quotes": digest_quotes},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = hashlib.sha256(digest_payload).hexdigest()
    hash_path = settings.live_dir / ".latest_hash"
    if hash_path.exists() and hash_path.read_text(encoding="ascii").strip() == digest:
        return None

    folder = settings.live_dir / now.strftime("%Y%m%d")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{now.strftime('%H%M%S')}.json.gz"
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    hash_path.write_text(digest, encoding="ascii")
    return path


def snapshot_count() -> int:
    if not settings.live_dir.exists():
        return 0
    return sum(1 for _ in settings.live_dir.glob("*/*.json.gz"))
