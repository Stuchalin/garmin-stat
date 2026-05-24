"""Эндпоинт текущей аналитики."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..runtime import Runtime
from .deps import get_runtime

router = APIRouter(prefix="/api/v1", tags=["analytics"])


@router.get("/analytics")
def get_analytics(runtime: Runtime = Depends(get_runtime)) -> dict:
    return runtime.analytics.get_analytics()
