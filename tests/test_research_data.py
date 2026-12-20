import pandas as pd
import pytest

from src.research import data


def _series(start: str, values: list[float]) -> pd.DataFrame:
    dates = pd.date_range(start, periods=len(values), freq="D")
    return pd.DataFrame({"date": dates.strftime("%Y%m%d").astype(int), "close": values, "volume": 1})


def test_align_pair_uses_only_common_dates(monkeypatch):
    frames = {"A": _series("2024-01-01", [10, 11, 12]), "B": _series("2024-01-02", [20, 21, 22])}
    monkeypatch.setattr(data.underlying_store, "load", lambda symbol: frames[symbol])
    pair = data.align_pair("A", "B", min_observations=2)
    assert len(pair.frame) == 2
    assert pair.frame.index.min() == pd.Timestamp("2024-01-02")
    assert pair.coverage == pytest.approx(2 / 3)


def test_align_pair_rejects_short_overlap(monkeypatch):
    frames = {"A": _series("2024-01-01", [10, 11]), "B": _series("2024-01-02", [20, 21])}
    monkeypatch.setattr(data.underlying_store, "load", lambda symbol: frames[symbol])
    with pytest.raises(ValueError, match="overlapping"):
        data.align_pair("A", "B", min_observations=2)
