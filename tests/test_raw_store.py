from src.storage import raw_store
from src.storage.compact_raw import compact
from src.utils.settings import settings


def test_empty_manifest_is_resumable(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "raw_dir", tmp_path)
    raw_store.save_empty_dates("123", {20240101, 20240102})

    assert raw_store.exists("123", 20240101)
    assert not raw_store.exists("123", 20240103)
    assert raw_store.list_dates("123") == []


def test_compact_preserves_trade_days(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "raw_dir", tmp_path)
    raw_store.save("123", 20240101, {"tradeHistory": []})
    raw_store.save("123", 20240102, {"tradeHistory": [{"pTran": 100}]})

    result = compact()

    assert result.empty_files == 1
    assert result.kept_files == 1
    assert raw_store.exists("123", 20240101)
    assert raw_store.load("123", 20240101) is None
    assert raw_store.load("123", 20240102)["tradeHistory"]
