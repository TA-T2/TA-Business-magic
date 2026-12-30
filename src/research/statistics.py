"""Dependency-light statistics for Engle-Granger pair screening."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CointegrationResult:
    alpha: float
    beta: float
    adf_stat: float
    critical_1pct: float
    critical_5pct: float
    critical_10pct: float
    stationary_5pct: bool
    half_life: float
    observations: int
    p_value: float | None = None
    test_method: str = "dependency-light Engle-Granger"


def ols(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    design = np.column_stack([np.ones(len(x)), x])
    coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)
    residuals = y - design @ coefficients
    return coefficients, residuals, float(np.sum(residuals**2))


def adf_statistic(series: np.ndarray, max_lags: int = 5) -> float:
    """ADF t-stat with intercept; lag order selected by BIC."""
    values = np.asarray(series, dtype=float)
    delta = np.diff(values)
    best: tuple[float, float] | None = None
    for lags in range(min(max_lags, max(len(delta) // 10, 0)) + 1):
        start = lags
        target = delta[start:]
        if len(target) < lags + 10:
            continue
        columns = [np.ones(len(target)), values[start:-1]]
        columns.extend(delta[start - lag - 1: -lag - 1] for lag in range(lags))
        design = np.column_stack(columns)
        coef, *_ = np.linalg.lstsq(design, target, rcond=None)
        residual = target - design @ coef
        dof = len(target) - design.shape[1]
        variance = float(residual @ residual) / max(dof, 1)
        covariance = variance * np.linalg.pinv(design.T @ design)
        standard_error = float(np.sqrt(max(covariance[1, 1], 1e-18)))
        statistic = float(coef[1] / standard_error)
        bic = len(target) * np.log(max(float(residual @ residual) / len(target), 1e-18)) + design.shape[1] * np.log(len(target))
        if best is None or bic < best[0]:
            best = (bic, statistic)
    return best[1] if best else float("nan")


def estimate_half_life(spread: np.ndarray) -> float:
    lagged = spread[:-1]
    change = np.diff(spread)
    coefficients, _, _ = ols(change, lagged)
    speed = coefficients[1]
    return float(-np.log(2) / speed) if speed < 0 else float("inf")


def engle_granger(log_y: np.ndarray, log_x: np.ndarray) -> tuple[CointegrationResult, np.ndarray]:
    if len(log_y) != len(log_x) or len(log_y) < 30:
        raise ValueError("cointegration test requires equal series with at least 30 observations")
    coefficients, residuals, _ = ols(np.asarray(log_y), np.asarray(log_x))
    statistic = adf_statistic(residuals)
    # Prefer statsmodels' MacKinnon implementation when it is available in the
    # research environment. The dependency-light fallback keeps the core image
    # and offline tests usable without scipy/statsmodels.
    p_value: float | None = None
    method = "dependency-light Engle-Granger"
    critical = (-3.90, -3.34, -3.04)
    try:
        from statsmodels.tsa.stattools import coint

        statistic_sm, p_value_sm, critical_sm = coint(
            np.asarray(log_y, dtype=float), np.asarray(log_x, dtype=float),
            trend="c", autolag="aic",
        )
        statistic = float(statistic_sm)
        p_value = float(p_value_sm)
        critical = tuple(float(value) for value in critical_sm)
        method = "statsmodels Engle-Granger/MacKinnon"
    except (ImportError, ValueError, TypeError):
        pass
    result = CointegrationResult(
        alpha=float(coefficients[0]), beta=float(coefficients[1]), adf_stat=statistic,
        critical_1pct=critical[0], critical_5pct=critical[1], critical_10pct=critical[2],
        stationary_5pct=bool(statistic < critical[1]), half_life=estimate_half_life(residuals),
        observations=len(residuals), p_value=p_value, test_method=method,
    )
    return result, residuals
