"""Option-vs-underlying divergence heuristic.

The idea: if the underlying asset moved meaningfully but the option
barely moved, or moved the "wrong" direction for its type, that's worth
flagging to the user — it can mean thin liquidity, stale quotes, or a
mispriced contract. This is a simple, explainable heuristic — not a
Greeks-based theoretical fair-value model (that needs Phase 2's pricing
work: IV surface, Black-Scholes, etc).

Expected direction:
  - call: should move the same direction as the underlying
  - put:  should move the opposite direction of the underlying
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

LOOKBACK_DAYS = 5
MOVE_THRESHOLD_PCT = 2.0   # underlying move considered "meaningful"
STALL_THRESHOLD_PCT = 1.0  # option move considered "basically unchanged"


@dataclass
class DivergenceInsight:
    has_data: bool
    underlying_pct: float = 0.0
    option_pct: float = 0.0
    days_compared: int = 0
    flag: str = "insufficient_data"  # normal | lagging | inverse | insufficient_data
    message: str = ""


def _pct_change(closes: pd.Series) -> float:
    if len(closes) < 2 or closes.iloc[0] == 0:
        return 0.0
    return float((closes.iloc[-1] - closes.iloc[0]) / closes.iloc[0] * 100)


def compute(
    option_candles: pd.DataFrame,  # columns: ts (str date-like), close
    underlying_daily: pd.DataFrame,  # columns: date (int yyyymmdd), close
    contract_type: str,
    lookback: int = LOOKBACK_DAYS,
) -> DivergenceInsight:
    if option_candles is None or option_candles.empty or underlying_daily is None or underlying_daily.empty:
        return DivergenceInsight(has_data=False, message="داده کافی برای مقایسه موجود نیست")

    opt = option_candles.copy()
    opt["date"] = pd.to_datetime(opt["ts"]).dt.strftime("%Y%m%d").astype(int)
    opt = opt.sort_values("date").drop_duplicates(subset="date", keep="last")

    common_dates = sorted(set(opt["date"]) & set(underlying_daily["date"]))
    if len(common_dates) < 2:
        return DivergenceInsight(has_data=False, message="تاریخ‌های مشترک کافی بین سهام و اختیار موجود نیست")

    window = common_dates[-lookback:]
    opt_w = opt[opt["date"].isin(window)].sort_values("date")
    und_w = underlying_daily[underlying_daily["date"].isin(window)].sort_values("date")

    option_pct = _pct_change(opt_w["close"])
    underlying_pct = _pct_change(und_w["close"])

    expected_sign = 1 if contract_type == "call" else -1
    underlying_moved = abs(underlying_pct) >= MOVE_THRESHOLD_PCT
    option_stalled = abs(option_pct) < STALL_THRESHOLD_PCT

    flag = "normal"
    message = f"حرکت اختیار ({option_pct:+.1f}٪) همسو و متناسب با حرکت دارایی پایه ({underlying_pct:+.1f}٪) است."

    if underlying_moved and option_stalled:
        flag = "lagging"
        direction = "رشد" if underlying_pct > 0 else "افت"
        message = (
            f"دارایی پایه در {len(window)} روز اخیر {abs(underlying_pct):.1f}٪ {direction} کرده، "
            f"اما قیمت این اختیار تقریباً بدون تغییر مانده ({option_pct:+.1f}٪). "
            f"این می‌تواند نشانه نقدشوندگی پایین یا عدم به‌روزرسانی قیمت این قرارداد باشد."
        )
    elif underlying_moved and (option_pct * underlying_pct * expected_sign) < 0:
        flag = "inverse"
        kind = "Call" if contract_type == "call" else "Put"
        message = (
            f"دارایی پایه {underlying_pct:+.1f}٪ و این قرارداد {kind} {option_pct:+.1f}٪ حرکت کرده‌اند — "
            f"جهت حرکت برخلاف انتظار معمول یک {kind} است. ممکن است ناشی از نقدشوندگی پایین یا عوامل دیگر (سررسید نزدیک، تغییر نوسان ضمنی) باشد."
        )

    return DivergenceInsight(
        has_data=True,
        underlying_pct=round(underlying_pct, 2),
        option_pct=round(option_pct, 2),
        days_compared=len(window),
        flag=flag,
        message=message,
    )
