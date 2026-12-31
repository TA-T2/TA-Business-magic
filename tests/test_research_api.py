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


def test_research_runs_normalize_non_finite_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(research.settings, "research_dir", tmp_path)
    run = tmp_path / "A-B-2"
    run.mkdir()
    (run / "result.json").write_text('{"run_id":"A-B-2","metrics":{"profit_factor":NaN}}')
    response = TestClient(app).get("/api/research/runs")
    assert response.status_code == 200
    assert response.json()[0]["metrics"]["profit_factor"] is None
