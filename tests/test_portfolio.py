from datetime import date, timedelta

from src.api.routers.portfolio import _latest_historical_price, _portfolio_performance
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


def test_portfolio_performance_uses_saved_closes_and_current_price(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "option_daily_dir", tmp_path)
    yesterday = int((date.today() - timedelta(days=1)).strftime("%Y%m%d"))
    option_daily_store.save("123", [
        {"dEven": yesterday, "zTotTran": 2, "pClosing": 100},
    ])
    positions = [{
        "ins_code": "123", "side": "long", "quantity": 2, "lot_size": 1000,
        "entry_price": 90, "entry_date": "", "current_price": 120, "cost_basis": 180_000,
    }]

    result = _portfolio_performance(positions, 2)

    assert len(result["points"]) == 2
    assert result["points"][0]["pnl"] == 20_000
    assert result["points"][1]["pnl"] == 60_000
    assert result["pnl_change"] == 40_000
