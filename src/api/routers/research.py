from __future__ import annotations

import json
import math

from fastapi import APIRouter, HTTPException

from src.utils.settings import settings

router = APIRouter(prefix="/research", tags=["research"])


def _runs():
    settings.research_dir.mkdir(parents=True, exist_ok=True)
    return sorted((p for p in settings.research_dir.iterdir() if (p / "result.json").is_file()), reverse=True)


def _studies():
    settings.research_dir.mkdir(parents=True, exist_ok=True)
    return sorted((p for p in settings.research_dir.iterdir() if (p / "study.json").is_file()), reverse=True)


def _json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def _read_json(path):
    return _json_safe(json.loads(path.read_text(encoding="utf-8")))


@router.get("/runs")
async def list_runs():
    return [_read_json(path / "result.json") for path in _runs()]


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    if "/" in run_id or ".." in run_id:
        raise HTTPException(400, "invalid run id")
    result = settings.research_dir / run_id / "result.json"
    if not result.is_file():
        raise HTTPException(404, "research run not found")
    return _read_json(result)


@router.get("/studies")
async def list_studies():
    """Return complete batch studies for the presentation dashboard."""
    return [_read_json(path / "study.json") for path in _studies()]


@router.get("/studies/latest")
async def latest_study():
    studies = _studies()
    if not studies:
        raise HTTPException(404, "research study not found")
    return _read_json(studies[0] / "study.json")
