from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from src.utils.settings import settings

router = APIRouter(prefix="/research", tags=["research"])


def _runs():
    settings.research_dir.mkdir(parents=True, exist_ok=True)
    return sorted((p for p in settings.research_dir.iterdir() if (p / "result.json").is_file()), reverse=True)


@router.get("/runs")
async def list_runs():
    return [json.loads((path / "result.json").read_text(encoding="utf-8")) for path in _runs()]


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    if "/" in run_id or ".." in run_id:
        raise HTTPException(400, "invalid run id")
    result = settings.research_dir / run_id / "result.json"
    if not result.is_file():
        raise HTTPException(404, "research run not found")
    return json.loads(result.read_text(encoding="utf-8"))
