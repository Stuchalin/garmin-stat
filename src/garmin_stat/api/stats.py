"""Эндпоинты статистики: активности и сон."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from ..analytics.metrics import sleep_quality_score
from ..models import Activity, SleepRecord
from ..runtime import Runtime
from .deps import get_runtime

router = APIRouter(prefix="/api/v1/stats", tags=["stats"])

PAGE_SIZE = 20


@router.get("/activities")
def list_activities(
    page: int = Query(1, ge=1),
    runtime: Runtime = Depends(get_runtime),
) -> dict:
    with runtime.db.session() as session:
        total = session.scalar(select(func.count()).select_from(Activity)) or 0
        rows = list(
            session.scalars(
                select(Activity)
                .order_by(Activity.start_time.desc())
                .offset((page - 1) * PAGE_SIZE)
                .limit(PAGE_SIZE)
            )
        )
    items = [
        {
            "id": a.id,
            "activity_type": a.activity_type,
            "start_time": a.start_time.isoformat() if a.start_time else None,
            "duration_s": a.duration_s,
            "distance_m": a.distance_m,
            "avg_hr": a.avg_hr,
            "calories": a.calories,
            "training_effect": a.training_effect,
        }
        for a in rows
    ]
    return {"items": items, "page": page, "page_size": PAGE_SIZE, "total": total}


@router.get("/activities/recent")
def recent_activities(
    days: int = Query(30, ge=1, le=365),
    runtime: Runtime = Depends(get_runtime),
) -> dict:
    """Все активности за окно `days` — для графиков (независимо от пагинации таблицы)."""
    from datetime import datetime, timedelta

    cutoff = datetime.now() - timedelta(days=days)
    with runtime.db.session() as session:
        rows = list(
            session.scalars(
                select(Activity)
                .where(Activity.start_time >= cutoff)
                .order_by(Activity.start_time)
            )
        )
    items = [
        {
            "id": a.id,
            "activity_type": a.activity_type,
            "start_time": a.start_time.isoformat() if a.start_time else None,
            "duration_s": a.duration_s,
            "distance_m": a.distance_m,
            "avg_hr": a.avg_hr,
            "calories": a.calories,
        }
        for a in rows
    ]
    return {"items": items, "days": days}


@router.get("/sleep")
def list_sleep(runtime: Runtime = Depends(get_runtime)) -> dict:
    cutoff = date.today() - timedelta(days=30)
    with runtime.db.session() as session:
        rows = list(
            session.scalars(
                select(SleepRecord)
                .where(SleepRecord.calendar_date >= cutoff)
                .order_by(SleepRecord.calendar_date)
            )
        )
    items = []
    for s in rows:
        score = sleep_quality_score(s)
        items.append(
            {
                "date": s.calendar_date.isoformat(),
                "total_sleep_s": s.total_sleep_s,
                "deep_s": s.deep_s,
                "light_s": s.light_s,
                "rem_s": s.rem_s,
                "awake_s": s.awake_s,
                "avg_spo2": s.avg_spo2,
                "avg_respiration": s.avg_respiration,
                "quality_score": score.value,
                "quality_flags": score.flags,
            }
        )
    return {"items": items}
