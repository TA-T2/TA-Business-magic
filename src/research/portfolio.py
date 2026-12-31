"""Equal-weight aggregation for a batch of out-of-sample pair experiments."""
from __future__ import annotations

import pandas as pd

from src.research.metrics import calculate_frame, PerformanceMetrics


def aggregate(result_dirs: list[str | object]) -> tuple[pd.DataFrame, dict[str, PerformanceMetrics]]:
    paths = [str(path) for path in result_dirs]
    series: dict[str, pd.DataFrame] = {}
    for path in paths:
        try:
            frame = pd.read_csv(f"{path}/equity.csv", parse_dates=["date"]).set_index("date")
        except (OSError, ValueError):
            continue
        if frame.empty:
            continue
        series[path] = frame
    if not series:
        return pd.DataFrame(), {}
    dates = sorted(set().union(*(frame.index for frame in series.values())))
    combined = pd.DataFrame(index=pd.DatetimeIndex(dates))
    for scenario, return_column in (("gross", "gross_return"), ("execution_only", "execution_return"), ("net", "net_return")):
        returns = pd.concat([frame[return_column].rename(path) for path, frame in series.items()], axis=1)
        combined[f"{scenario}_return"] = returns.mean(axis=1, skipna=True).fillna(0.0)
        combined[f"{scenario}_equity"] = (1 + combined[f"{scenario}_return"]).cumprod()
    metrics = {
        "gross": calculate_frame(combined, equity_column="gross_equity", return_column="gross_return"),
        "execution_only": calculate_frame(combined, equity_column="execution_only_equity", return_column="execution_only_return"),
        "net": calculate_frame(combined, equity_column="net_equity", return_column="net_return"),
    }
    return combined, metrics
