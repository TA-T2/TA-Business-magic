"""Black-Scholes pricing, Greeks, and implied volatility.

Standard European option model (TSETMC options settle European-style).
No external dependency — just math.erf for the normal CDF.

Note on units: Iranian option premiums/strikes are in Rials, and time
is in years (T = days_to_expiry / 365). The risk-free rate is a flat
assumption (settings.risk_free_rate) — there's no Iranian T-bill curve
feed in this pipeline, so this is a simplification, same as most
retail option tools.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


@dataclass
class Greeks:
    price: float
    delta: float
    gamma: float
    theta: float  # per calendar day
    vega: float  # per 1 vol point (0.01)
    rho: float  # per 1% rate change


def _d1_d2(spot: float, strike: float, t_years: float, rate: float, vol: float) -> tuple[float, float]:
    d1 = (math.log(spot / strike) + (rate + 0.5 * vol * vol) * t_years) / (vol * math.sqrt(t_years))
    d2 = d1 - vol * math.sqrt(t_years)
    return d1, d2


def price_and_greeks(
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    vol: float,
    is_call: bool,
) -> Greeks:
    """Price + Greeks for a European option. Returns zeros if inputs are
    degenerate (expired, zero vol, non-positive spot/strike)."""
    if spot <= 0 or strike <= 0 or t_years <= 0 or vol <= 0:
        return Greeks(price=0.0, delta=0.0, gamma=0.0, theta=0.0, vega=0.0, rho=0.0)

    d1, d2 = _d1_d2(spot, strike, t_years, rate, vol)
    sqrt_t = math.sqrt(t_years)
    disc = math.exp(-rate * t_years)

    if is_call:
        price = spot * _norm_cdf(d1) - strike * disc * _norm_cdf(d2)
        delta = _norm_cdf(d1)
        theta_year = (
            -(spot * _norm_pdf(d1) * vol) / (2 * sqrt_t) - rate * strike * disc * _norm_cdf(d2)
        )
        rho = strike * t_years * disc * _norm_cdf(d2) / 100
    else:
        price = strike * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
        delta = _norm_cdf(d1) - 1
        theta_year = (
            -(spot * _norm_pdf(d1) * vol) / (2 * sqrt_t) + rate * strike * disc * _norm_cdf(-d2)
        )
        rho = -strike * t_years * disc * _norm_cdf(-d2) / 100

    gamma = _norm_pdf(d1) / (spot * vol * sqrt_t)
    vega = spot * _norm_pdf(d1) * sqrt_t / 100

    return Greeks(
        price=round(price, 2),
        delta=round(delta, 4),
        gamma=round(gamma, 6),
        theta=round(theta_year / 365, 2),
        vega=round(vega, 2),
        rho=round(rho, 2),
    )


def implied_volatility(
    market_price: float,
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    is_call: bool,
    tolerance: float = 1e-4,
    max_iterations: int = 100,
) -> float | None:
    """Solve for volatility via bisection (robust, no derivative needed).

    Returns None if it can't converge (e.g. market_price outside the
    no-arbitrage bounds, or degenerate inputs).
    """
    if spot <= 0 or strike <= 0 or t_years <= 0 or market_price <= 0:
        return None

    lo, hi = 1e-4, 5.0  # 0.01% to 500% annualized vol
    price_lo = price_and_greeks(spot, strike, t_years, rate, lo, is_call).price
    price_hi = price_and_greeks(spot, strike, t_years, rate, hi, is_call).price

    if market_price < price_lo or market_price > price_hi:
        return None

    for _ in range(max_iterations):
        mid = (lo + hi) / 2
        p = price_and_greeks(spot, strike, t_years, rate, mid, is_call).price
        if abs(p - market_price) < tolerance * max(market_price, 1):
            return round(mid, 4)
        if p < market_price:
            lo = mid
        else:
            hi = mid

    return round((lo + hi) / 2, 4)
