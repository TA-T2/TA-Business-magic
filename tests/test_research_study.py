import json

from src.research import study


def test_study_keeps_all_candidates(monkeypatch, tmp_path):
    class Candidate:
        symbol_y = "A"
        symbol_x = "B"
        def to_dict(self): return {"symbol_y": "A", "symbol_x": "B"}

    monkeypatch.setattr(study, "screen", lambda *args, **kwargs: [Candidate()])
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "result.json").write_text(json.dumps({"metrics": {"total_return": .1}, "verdict": {}}))
    monkeypatch.setattr(study, "run_experiment", lambda *args, **kwargs: run_dir)
    monkeypatch.setattr(study, "build", lambda path: (path / "report.html", path / "summary.md"))
    monkeypatch.setattr(study.settings, "research_dir", tmp_path)
    result = study.run_study("2025-01-01", limit=10)
    assert result["candidates_found"] == 1
    assert result["evaluated"] == 1
    assert result["positive_oos_count"] == 1
