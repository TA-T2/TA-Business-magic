from src.api.routers.portfolio import _latest_historical_price
from src.storage import option_daily_store
from src.utils.settings import settings


def test_latest_historical_price_uses_last_traded_close(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "option_daily_dir", tmp_path)
    option_daily_store.save("123", [
        {"dEven": 20240101, "zTotTran": 2, "pClosing": 100},
        {"dEven": 20240103, "zTotTran": 0, "pClosing": 999},
        {"dEven": 20240102, "zTotTran": 1, "pClosing": 120},
    ])

    assert _latest_historical_price("123") == (120.0, "20240102")


def test_latest_historical_price_is_empty_without_trades(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "option_daily_dir", tmp_path)
    option_daily_store.save("123", [{"dEven": 20240101, "zTotTran": 0, "pClosing": 100}])

    assert _latest_historical_price("123") == (None, None)
