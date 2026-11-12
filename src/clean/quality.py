"""Data quality checks and reporting.

After cleaning, we validate the data and produce a simple quality report
so we can track coverage and catch issues early.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class QualityReport:
    ins_code: str
    date_int: int
    total_ticks: int
    dropped_ticks: int
    has_data: bool
    price_range: tuple[float, float] = (0.0, 0.0)
    volume_total: int = 0
    time_gaps: list[int] = field(default_factory=list)  # gaps > 30 min in seconds
    issues: list[str] = field(default_factory=list)

    @property
    def coverage_pct(self) -> float:
        total = self.total_ticks + self.dropped_ticks
        if total == 0:
            return 0.0
        return round(100.0 * self.total_ticks / total, 2)

    def to_dict(self) -> dict:
        return {
            "ins_code": self.ins_code,
            "date_int": self.date_int,
            "total_ticks": self.total_ticks,
            "dropped_ticks": self.dropped_ticks,
            "coverage_pct": self.coverage_pct,
            "has_data": self.has_data,
            "price_min": self.price_range[0],
            "price_max": self.price_range[1],
            "volume_total": self.volume_total,
            "large_gaps": len(self.time_gaps),
            "issues": self.issues,
        }


def check(
    df: pd.DataFrame,
    ins_code: str,
    date_int: int,
    dropped: int = 0,
) -> QualityReport:
    """Run quality checks on a cleaned tick DataFrame."""
    if df.empty:
        return QualityReport(
            ins_code=ins_code,
            date_int=date_int,
            total_ticks=0,
            dropped_ticks=dropped,
            has_data=False,
            issues=["no data"],
        )

    issues = []

    price_min = float(df["price"].min())
    price_max = float(df["price"].max())
    volume_total = int(df["volume"].sum())

    # Check for suspicious price jumps (> 20% in one tick)
    prices = df["price"].values
    if len(prices) > 1:
        pct_changes = abs(prices[1:] - prices[:-1]) / prices[:-1]
        big_jumps = int((pct_changes > 0.20).sum())
        if big_jumps > 0:
            issues.append(f"{big_jumps} price jumps >20%")

    # Find large time gaps
    if "ts_tehran" in df.columns and len(df) > 1:
        # pandas Timedelta.total_seconds() is unit-agnostic — avoids
        # assuming a fixed datetime64 resolution (ns vs us vs s), which
        # differs between pandas versions.
        diffs_sec = df["ts_tehran"].diff().dt.total_seconds().dropna()
        gaps = [int(d) for d in diffs_sec if d > 1800]  # > 30 minutes
    else:
        gaps = []

    if dropped > 0:
        issues.append(f"{dropped} ticks dropped during cleaning")

    return QualityReport(
        ins_code=ins_code,
        date_int=date_int,
        total_ticks=len(df),
        dropped_ticks=dropped,
        has_data=True,
        price_range=(price_min, price_max),
        volume_total=volume_total,
        time_gaps=gaps,
        issues=issues,
    )
