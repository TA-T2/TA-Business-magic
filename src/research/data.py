"""Point-in-time preparation of synchronized adjusted price series."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd

from src.storage import underlying_store


@dataclass(frozen=True)
class PairData:
    symbol_y: str
    symbol_x: str
    frame: pd.DataFrame
    coverage: float


def available_symbols(min_rows: int = 252) -> list[str]:
    symbols: list[str] = []
    for file in sorted(underlying_store.underlying_dir().glob("*.parquet")):
        try:
            if len(pd.read_parquet(file, columns=["date"])) >= min_rows:
                symbols.append(file.stem)
        except Exception:
            continue
    return symbols


def load_adjusted(symbol: str) -> pd.DataFrame:
    frame = underlying_store.load(symbol)
    if frame is None or frame.empty:
        raise ValueError(f"price history not found for {symbol}")
    price = "adj_close" if "adj_close" in frame.columns else "close"
    out = frame[["date", price, "volume"]].rename(columns={price: "price"}).copy()
    out["date"] = pd.to_datetime(out["date"].astype(str), format="%Y%m%d", errors="coerce")
    out["price"] = pd.to_numeric(out["price"], errors="coerce")
    out["volume"] = pd.to_numeric(out["volume"], errors="coerce").fillna(0)
    return out.dropna(subset=["date", "price"]).query("price > 0").drop_duplicates("date").set_index("date").sort_index()


def align_pair(symbol_y: str, symbol_x: str, min_observations: int = 252, series: dict[str, pd.DataFrame] | None = None) -> PairData:
    y = (series[symbol_y] if series is not None else load_adjusted(symbol_y)).add_suffix("_y")
    x = (series[symbol_x] if series is not None else load_adjusted(symbol_x)).add_suffix("_x")
    joined = y.join(x, how="inner").dropna()
    denominator = max(min(len(y), len(x)), 1)
    coverage = len(joined) / denominator
    if len(joined) < min_observations:
        raise ValueError(f"{symbol_y}/{symbol_x} has only {len(joined)} overlapping observations")
    joined["log_y"] = np.log(joined["price_y"])
    joined["log_x"] = np.log(joined["price_x"])
    return PairData(symbol_y, symbol_x, joined, coverage)


def candidate_pairs(symbols: list[str] | None = None) -> list[tuple[str, str]]:
    return list(combinations(symbols or available_symbols(), 2))
