from src.crawl import fast_crawler
from src.storage import option_daily_store
from src.utils.settings import settings
import asyncio


def test_indexed_trading_dates_excludes_empty_days(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "option_daily_dir", tmp_path)
    option_daily_store.save("123", [
        {"dEven": 20240103, "zTotTran": 2},
        {"dEven": 20240101, "zTotTran": 0},
        {"dEven": 20240102, "zTotTran": 1},
    ])

    assert fast_crawler._indexed_trading_dates("123") == [20240102, 20240103]


def test_rate_gate_spaces_requests():
    async def run():
        gate = fast_crawler._RateGate(100)
        start = asyncio.get_running_loop().time()
        await gate.wait()
        await gate.wait()
        return asyncio.get_running_loop().time() - start

    assert asyncio.run(run()) >= 0.009
