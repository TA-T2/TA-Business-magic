"""Cox-Ross-Rubinstein binomial option valuation."""
from __future__ import annotations

import math


def binomial_price(spot: float, strike: float, t_years: float, rate: float, vol: float, is_call: bool, steps: int = 200) -> float:
    if min(spot, strike, t_years, vol) <= 0 or steps < 2:
        return 0.0
    dt = t_years / steps
    up = math.exp(vol * math.sqrt(dt))
    down = 1 / up
    growth = math.exp(rate * dt)
    probability = min(1.0, max(0.0, (growth - down) / (up - down)))
    discount = math.exp(-rate * dt)
    values = []
    for index in range(steps + 1):
        terminal = spot * up ** (steps - index) * down ** index
        values.append(max(terminal - strike, 0) if is_call else max(strike - terminal, 0))
    for level in range(steps - 1, -1, -1):
        values = [discount * (probability * values[i] + (1 - probability) * values[i + 1]) for i in range(level + 1)]
    return round(values[0], 2)


def strategy_rankings(*, is_call: bool, spot: float, strike: float, days: int, iv: float | None) -> list[dict]:
    moneyness = (spot / strike - 1) if strike else 0
    volatility = iv or 0.5
    near_expiry = days <= 30
    if is_call:
        candidates = [
            ("bull_call_spread", "اسپرد صعودی خرید", 72 + (8 if moneyness < 0 else 2), "ریسک و هزینه ورود را نسبت به خرید ساده محدود می‌کند."),
            ("covered_call", "کاورد کال", 64 + (8 if moneyness > 0 else 0), "برای سهم پایه موجود، از افت زمانی درآمد می‌سازد و رشد را محدود می‌کند."),
            ("long_call", "خرید اختیار خرید", 58 + (8 if volatility < 0.45 else -8), "دیدگاه صعودی مستقیم دارد، اما افت زمانی و IV بالا به زیان خریدار است."),
        ]
    else:
        candidates = [
            ("bear_put_spread", "اسپرد نزولی فروش", 72 + (8 if moneyness > 0 else 2), "ریسک پرداخت پرمیوم را محدود می‌کند و برای دیدگاه نزولی مناسب‌تر است."),
            ("protective_put", "اختیار فروش محافظ", 68 + (7 if volatility < 0.55 else -4), "کف زیان سهم پایه را مشخص می‌کند؛ هزینه بیمه همان پرمیوم است."),
            ("long_put", "خرید اختیار فروش", 56 + (8 if volatility < 0.45 else -8), "نزول مستقیم را پوشش می‌دهد، ولی از افت زمانی آسیب می‌بیند."),
        ]
    adjustment = -7 if near_expiry else 0
    return [
        {"key": key, "title": title, "score": max(0, min(100, score + adjustment)), "reason": reason,
         "risk": "بالا" if key in {"long_call", "long_put"} else "کنترل‌شده"}
        for key, title, score, reason in sorted(candidates, key=lambda item: item[2], reverse=True)
    ]
