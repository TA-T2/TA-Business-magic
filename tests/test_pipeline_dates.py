import pytest

from src import pipeline


class _Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"closingPriceDaily": [
            {"dEven": 20240101, "zTotTran": 0},
            {"dEven": 20240102, "zTotTran": 3},
            {"dEven": 20240103, "zTotTran": 1},
        ]}


class _Client:
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return None
    async def get(self, url): return _Response()


@pytest.mark.asyncio
async def test_traded_dates_uses_daily_index(monkeypatch):
    monkeypatch.setattr(pipeline.httpx, "AsyncClient", lambda **kwargs: _Client())
    assert await pipeline._traded_dates("123") == [20240102, 20240103]
