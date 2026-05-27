"""Эндпоинт текущей аналитики."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ..analytics.metrics import DEFAULT_TRAINING_FORM_DAYS
from ..runtime import Runtime
from .deps import get_runtime

router = APIRouter(prefix="/api/v1", tags=["analytics"])


@router.get("/analytics")
def get_analytics(runtime: Runtime = Depends(get_runtime)) -> dict:
    return runtime.analytics.get_analytics()


@router.get("/analytics/training-form")
def get_training_form(
    days: int = Query(DEFAULT_TRAINING_FORM_DAYS, ge=7, le=365),
    runtime: Runtime = Depends(get_runtime),
) -> dict:
    return runtime.analytics.training_form(days)
