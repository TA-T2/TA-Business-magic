from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routers import research


def test_research_runs_are_exposed(tmp_path, monkeypatch):
    monkeypatch.setattr(research.settings, "research_dir", tmp_path)
    run = tmp_path / "A-B-1"
    run.mkdir()
    (run / "result.json").write_text('{"run_id":"A-B-1","metrics":{"total_return":0.1}}')
    client = TestClient(app)
    assert client.get("/api/research/runs").json()[0]["run_id"] == "A-B-1"
    assert client.get("/api/research/runs/A-B-1").status_code == 200
    assert client.get("/api/research/runs/missing").status_code == 404
