"""Эндпоинт активных рекомендаций (отсортированы по важности)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..runtime import Runtime
from .deps import get_runtime

router = APIRouter(prefix="/api/v1", tags=["recommendations"])


@router.get("/recommendations")
def get_recommendations(runtime: Runtime = Depends(get_runtime)) -> list[dict]:
    recs = runtime.recommendations.list_active()
    return [
        {
            "id": r.id,
            "key": r.key,
            "title": r.title,
            "description": r.description,
            "severity": r.severity,
            "created_at": r.created_at.isoformat(),
            "metrics": r.metrics,
        }
        for r in recs
    ]
