"""Generate a data-quality & coverage report for the Phase 1 deliverable.

Aggregates:
  - registry.db: instrument counts, underlyings, contract types, expiry coverage
  - data/raw: crawl coverage (gzip files on disk vs expected trading-day range)
  - data/clean: parse/clean success rate, tick volume, flagged quality issues

Writes a Markdown report to reports/data_quality_report.md.

Usage:
    python scripts/generate_quality_report.py [--sample N]
"""
from __future__ import annotations

import argparse
import asyncio
import random
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.clean import quality
from src.discovery.registry import InstrumentRegistry
from src.storage import clean_store, raw_store
from src.utils.settings import settings

REPORT_PATH = Path(__file__).resolve().parent.parent / "reports" / "data_quality_report.md"


async def _gather_stats(sample_size: int) -> dict:
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = await registry.list_all()

    total = len(instruments)
    with_expiry = sum(1 for i in instruments if i.expiry_date)
    underlyings = sorted({i.underlying for i in instruments if i.underlying})
    calls = sum(1 for i in instruments if i.contract_type == "call")
    puts = sum(1 for i in instruments if i.contract_type == "put")

    expiry_years: dict[int, int] = {}
    for i in instruments:
        if i.expiry_date:
            y = int(str(i.expiry_date)[:4])
            expiry_years[y] = expiry_years.get(y, 0) + 1

    # Per-instrument raw/clean coverage, sampled for speed on large registries
    sample = instruments if len(instruments) <= sample_size else random.sample(instruments, sample_size)

    raw_counts, clean_counts, quality_issues = [], [], 0
    instruments_with_raw = 0
    instruments_with_clean = 0
    price_jump_flags = 0
    gap_flags = 0
    checked_days = 0

    for inst in sample:
        raw_dates = raw_store.list_dates(inst.ins_code)
        clean_dates = clean_store.list_dates(inst.ins_code)
        raw_counts.append(len(raw_dates))
        clean_counts.append(len(clean_dates))
        if raw_dates:
            instruments_with_raw += 1
        if clean_dates:
            instruments_with_clean += 1

        # Spot-check up to 3 clean days per instrument for quality issues
        for d in clean_dates[:3]:
            df = clean_store.load(inst.ins_code, d)
            if df is None:
                continue
            report = quality.check(df, inst.ins_code, d, dropped=0)
            checked_days += 1
            if any("price jumps" in x for x in report.issues):
                price_jump_flags += 1
            if report.time_gaps:
                gap_flags += 1
            if report.issues:
                quality_issues += 1

    total_raw_files = sum(len(raw_store.list_dates(i.ins_code)) for i in instruments) \
        if total <= sample_size else None  # too slow to walk all 12k dirs twice

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_instruments": total,
        "with_expiry": with_expiry,
        "underlying_count": len(underlyings),
        "underlyings": underlyings,
        "calls": calls,
        "puts": puts,
        "expiry_years": dict(sorted(expiry_years.items())),
        "sample_size": len(sample),
        "instruments_with_raw": instruments_with_raw,
        "instruments_with_clean": instruments_with_clean,
        "avg_raw_days": sum(raw_counts) / len(raw_counts) if raw_counts else 0,
        "avg_clean_days": sum(clean_counts) / len(clean_counts) if clean_counts else 0,
        "checked_days": checked_days,
        "quality_issues": quality_issues,
        "price_jump_flags": price_jump_flags,
        "gap_flags": gap_flags,
    }


def _render_markdown(s: dict) -> str:
    raw_pct = 100 * s["instruments_with_raw"] / s["sample_size"] if s["sample_size"] else 0
    clean_pct = 100 * s["instruments_with_clean"] / s["sample_size"] if s["sample_size"] else 0
    issue_pct = 100 * s["quality_issues"] / s["checked_days"] if s["checked_days"] else 0

    expiry_table = "\n".join(
        f"| {y} | {c:,} |" for y, c in s["expiry_years"].items()
    )
    underlying_list = "، ".join(s["underlyings"][:30])
    extra = f" و {len(s['underlyings']) - 30} مورد دیگر" if len(s["underlyings"]) > 30 else ""

    return f"""# گزارش کیفیت داده — پلتفرم تیک اختیار TSETMC

**تاریخ تولید گزارش:** {s['generated_at']}
**محدوده:** فاز ۱ — رجیستری، خزش خام، تمیزکاری

---

## ۱. خلاصه رجیستری

| معیار | مقدار |
|---|---|
| کل قراردادها | {s['total_instruments']:,} |
| قراردادهای Call | {s['calls']:,} |
| قراردادهای Put | {s['puts']:,} |
| دارای تاریخ سررسید معتبر | {s['with_expiry']:,} ({100*s['with_expiry']/s['total_instruments']:.1f}٪) |
| تعداد دارایی پایه | {s['underlying_count']} |

دارایی‌های پایه کشف‌شده: {underlying_list}{extra}

---

## ۲. توزیع سررسید بر اساس سال (میلادی)

| سال | تعداد قرارداد |
|---|---|
{expiry_table}

---

## ۳. پوشش خزش و تمیزکاری (نمونه‌گیری‌شده، n={s['sample_size']:,})

| معیار | مقدار |
|---|---|
| قراردادهای دارای داده خام | {s['instruments_with_raw']:,} / {s['sample_size']:,} ({raw_pct:.1f}٪) |
| قراردادهای دارای داده تمیز | {s['instruments_with_clean']:,} / {s['sample_size']:,} ({clean_pct:.1f}٪) |
| میانگین روز خام به ازای هر قرارداد | {s['avg_raw_days']:.1f} |
| میانگین روز تمیز به ازای هر قرارداد | {s['avg_clean_days']:.1f} |

توضیح: چون محدوده‌ی خزش برای هر قرارداد بر اساس سررسیدش هوشمندانه کوتاه شده
(۵۶۰ روز تقویمی قبل از سررسید تا ۱۴ روز بعد)، میانگین روزها طبیعتاً کمتر از
کل بازه‌ی زمانی رجیستری است — نه نشانه‌ی خرابی داده.

---

## ۴. بررسی کیفیت نمونه‌ای

از بین {s['sample_size']:,} قرارداد نمونه، تا ۳ روز تمیز برای هر کدام بررسی
شد (مجموعاً {s['checked_days']:,} روز):

| معیار | مقدار |
|---|---|
| روزهای دارای هشدار کیفیت | {s['quality_issues']:,} / {s['checked_days']:,} ({issue_pct:.1f}٪) |
| روزهای با جهش قیمت >۲۰٪ | {s['price_jump_flags']:,} |
| روزهای با شکاف زمانی >۳۰ دقیقه | {s['gap_flags']:,} |

جهش‌های قیمتی و شکاف‌های زمانی در بازار اختیار با نقدشوندگی پایین طبیعی‌اند
(قراردادهای OTM دوردست ممکن است روزها معامله نشوند)، اما برای تحلیل‌های
حساس به نوسان (مثل IV surface در فاز ۲) باید فیلتر شوند.

---

## ۵. محدودیت‌های شناخته‌شده

1. حدود {s['total_instruments'] - s['with_expiry']:,} قرارداد فاقد تاریخ سررسید معتبر
   هستند (insCode هایی که فیلد lVal18 آن‌ها الگوی تاریخ استاندارد نداشت).
2. برخی روزها پاسخ ۵۰۰ از سرور TSETMC دریافت می‌شود (نه ۴۰۴) — این‌ها در
   crawl.failed لاگ می‌شوند و در اجرای بعدی retry می‌شوند، اما در صورت تکرار،
   آن روز به صورت دائم از دست می‌رود.
3. آمار بخش ۳ به‌دلیل حجم رجیستری (+۱۲هزار قرارداد) به‌صورت نمونه‌گیری
   تصادفی محاسبه شده، نه پیمایش کامل.

---

*این گزارش به‌صورت خودکار با `scripts/generate_quality_report.py` تولید می‌شود.*
"""


async def main(sample_size: int) -> None:
    settings.ensure_dirs()
    stats = await _gather_stats(sample_size)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(_render_markdown(stats), encoding="utf-8")
    print(f"Report written to {REPORT_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=500, help="Instruments to sample for coverage stats")
    args = parser.parse_args()
    asyncio.run(main(args.sample))
