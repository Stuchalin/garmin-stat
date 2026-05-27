"""Сервис аналитики: считает метрики по запросу из БД с кэшированием."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select

from ..models import Activity, SleepRecord
from .cache import TTLCache
from .metrics import (
    TRAINING_FORM_WARMUP_DAYS,
    compute_training_form_series,
    recovery_score,
    sleep_quality_score,
    training_load,
)
from .trends import classify_trend

CACHE_KEY = "analytics"


class AnalyticsService:
    def __init__(self, session_factory, cache: TTLCache | None = None) -> None:
        self.session_factory = session_factory
        self.cache = cache or TTLCache()

    def invalidate(self) -> None:
        """Сбросить кэш — вызывается после записи новых данных синхронизацией."""
        self.cache.invalidate(CACHE_KEY)

    def get_analytics(self, today: date | None = None, force: bool = False) -> dict[str, Any]:
        if not force:
            cached = self.cache.get(CACHE_KEY)
            if cached is not None:
                return cached
        result = self.compute(today or date.today())
        self.cache.set(CACHE_KEY, result)
        return result

    def compute(self, today: date) -> dict[str, Any]:
        with self.session_factory() as session:
            sleeps = list(
                session.scalars(
                    select(SleepRecord)
                    .where(SleepRecord.calendar_date >= today - timedelta(days=30))
                    .order_by(SleepRecord.calendar_date)
                )
            )
            activities = list(
                session.scalars(
                    select(Activity)
                    .where(Activity.start_time >= datetime.combine(today - timedelta(days=28), datetime.min.time()))
                    .order_by(Activity.start_time)
                )
            )
            earliest = session.scalar(select(Activity.start_time).order_by(Activity.start_time))

        latest_sleep = sleeps[-1] if sleeps else None
        sleep_metric = sleep_quality_score(latest_sleep) if latest_sleep else None

        days_available = (today - earliest.date()).days if earliest else 0
        load_7d = [a for a in activities if a.start_time.date() > today - timedelta(days=7)]
        prev_7d = [
            a
            for a in activities
            if today - timedelta(days=14) < a.start_time.date() <= today - timedelta(days=7)
        ]
        load_metric = training_load(load_7d, days_available)
        prev_load = training_load(prev_7d, days_available).value or 0.0
        load_metric_trend = _load_trend(load_metric.value or 0.0, prev_load)

        load_baseline = (training_load(activities, days_available).value or 0.0) / 4 or None
        hrv_today = latest_sleep.avg_hrv if latest_sleep else None
        hrv_baseline = _mean([s.avg_hrv for s in sleeps[:-1]]) if len(sleeps) > 1 else None
        recovery = recovery_score(
            sleep_score=sleep_metric.value if sleep_metric else None,
            recent_load=load_metric.value,
            load_baseline=load_baseline,
            hrv=hrv_today,
            hrv_baseline=hrv_baseline,
        )

        trends = {
            "sleep_duration": _trend([s.total_sleep_s for s in sleeps]),
            "resting_hr": _trend([s.resting_hr for s in sleeps]),
            "activity_volume": _trend(_daily_volume(activities, today)),
        }

        return {
            "date": today.isoformat(),
            "sleep_score": _metric_dict(sleep_metric),
            "training_load": {
                **_metric_dict(load_metric),
                "trend": load_metric_trend,
            },
            "recovery": _metric_dict(recovery),
            "trends": trends,
        }

    def training_form(self, days: int, today: date | None = None) -> dict[str, Any]:
        today = today or date.today()
        window_start = today - timedelta(days=days - 1)
        fetch_from = window_start - timedelta(days=TRAINING_FORM_WARMUP_DAYS)

        with self.session_factory() as session:
            activities = list(
                session.scalars(
                    select(Activity)
                    .where(Activity.start_time >= datetime.combine(fetch_from, datetime.min.time()))
                    .order_by(Activity.start_time)
                )
            )

        points = compute_training_form_series(
            activities,
            window_start,
            today,
            warmup_days=TRAINING_FORM_WARMUP_DAYS,
        )
        return {
            "days": days,
            "points": [
                {
                    "date": point.date.isoformat(),
                    "daily_load": point.daily_load,
                    "atl": point.atl,
                    "ctl": point.ctl,
                    "tsb": point.tsb,
                }
                for point in points
            ],
        }


def _metric_dict(metric: Any) -> dict[str, Any]:
    if metric is None:
        return {"value": None, "flags": ["incomplete"], "factors": {}}
    return {"value": metric.value, "flags": metric.flags, "factors": metric.factors}


def _trend(values: list[Any]) -> dict[str, Any]:
    t = classify_trend([v for v in values if v is not None])
    return {"direction": t.direction, "confidence": t.confidence, "reason": t.reason}


def _load_trend(current: float, previous: float) -> str:
    if previous <= 0:
        return "stable"
    delta = (current - previous) / previous
    if delta > 0.1:
        return "increasing"
    if delta < -0.1:
        return "decreasing"
    return "stable"


def _daily_volume(activities: list[Activity], today: date) -> list[float]:
    by_day: dict[date, float] = {}
    for a in activities:
        d = a.start_time.date()
        by_day[d] = by_day.get(d, 0.0) + (a.duration_s or 0) / 60
    return [by_day.get(today - timedelta(days=i), 0.0) for i in range(29, -1, -1)]


def _mean(values: list[Any]) -> float | None:
    nums = [v for v in values if v is not None]
    return sum(nums) / len(nums) if nums else None
