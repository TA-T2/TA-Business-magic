from src.storage import option_daily_store
from src.utils.settings import settings


def test_daily_baseline_builds_candles(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "option_daily_dir", tmp_path)
    option_daily_store.save("123", [
        {"dEven": 20240101, "zTotTran": 2, "priceFirst": 90, "priceMax": 110, "priceMin": 85, "pClosing": 100, "qTotTran5J": 50},
        {"dEven": 20240102, "zTotTran": 0, "pClosing": 100},
    ])
    candles = option_daily_store.candles("123", "1D")
    assert len(candles) == 1
    assert candles[0]["open"] == 90
    assert candles[0]["close"] == 100


def test_coverage_distinguishes_traded_empty_and_corrupt(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "option_daily_dir", tmp_path)
    option_daily_store.save("traded", [{"dEven": 20240101, "zTotTran": 1}])
    option_daily_store.save("empty", [])
    (tmp_path / "broken.json.gz").write_bytes(b"not-gzip")

    result = option_daily_store.coverage()
    assert result.files == 3
    assert result.with_trades == 1
    assert result.empty == 1
    assert result.corrupt == 1
    assert option_daily_store.inspect("traded").traded_days == 1
    assert option_daily_store.inspect("empty").audited is True
    assert option_daily_store.inspect("broken").corrupt is True
    assert option_daily_store.inspect("missing").audited is False
