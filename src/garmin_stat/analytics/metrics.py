"""Чистые функции вычисления метрик здоровья (0–100 и т.п.)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

IDEAL_SLEEP_S = 8 * 3600
SUFFICIENT_HISTORY_DAYS = 7
ATL_TAU_DAYS = 7
CTL_TAU_DAYS = 28
TRAINING_FORM_WARMUP_DAYS = 60
DEFAULT_TRAINING_FORM_DAYS = 90


@dataclass
class Metric:
    value: float | None
    flags: list[str] = field(default_factory=list)
    factors: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TrainingFormPoint:
    date: date
    daily_load: float
    atl: float
    ctl: float
    tsb: float


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def sleep_quality_score(record: Any) -> Metric:
    """Оценка качества сна 0–100 из длительности, фаз и непрерывности.

    `record` — объект/словарь с полями total_sleep_s, deep_s, light_s, rem_s, awake_s.
    """
    total = _get(record, "total_sleep_s")
    if not total:
        return Metric(value=None, flags=["incomplete"])

    flags: list[str] = []
    duration = _clamp(total / IDEAL_SLEEP_S * 100)

    deep = _get(record, "deep_s")
    rem = _get(record, "rem_s")
    awake = _get(record, "awake_s")

    components = [(duration, 0.5)]
    if deep is not None and rem is not None:
        # Идеал: ~50% (deep+rem) от общего сна.
        restorative = (deep + rem) / total
        stage_score = _clamp(restorative / 0.5 * 100)
        components.append((stage_score, 0.3))
    else:
        flags.append("incomplete")

    if awake is not None:
        continuity = _clamp((1 - awake / (total + awake)) * 100)
        components.append((continuity, 0.2))
    else:
        flags.append("incomplete")

    weight = sum(w for _, w in components)
    score = sum(v * w for v, w in components) / weight
    return Metric(value=round(score, 1), flags=sorted(set(flags)))


def training_load(activities: list[Any], days_available: int) -> Metric:
    """Тренировочная нагрузка за окно: сумма (минуты × интенсивность по пульсу)."""
    load = 0.0
    for act in activities:
        load += _activity_load(act)
    flags = [] if days_available >= SUFFICIENT_HISTORY_DAYS else ["limited_data"]
    return Metric(value=round(load, 1), flags=flags)


def compute_training_form_series(
    activities: list[Any],
    window_start: date,
    window_end: date,
    warmup_days: int = TRAINING_FORM_WARMUP_DAYS,
) -> list[TrainingFormPoint]:
    """Ряд ATL/CTL/TSB по дням для окна [window_start, window_end]."""
    daily: dict[date, float] = {}
    for act in activities:
        start_time = _get(act, "start_time")
        if start_time is None:
            continue
        activity_date = start_time.date()
        daily[activity_date] = daily.get(activity_date, 0.0) + _activity_load(act)

    atl_alpha = 1 / ATL_TAU_DAYS
    ctl_alpha = 1 / CTL_TAU_DAYS
    atl = 0.0
    ctl = 0.0
    start = window_start - timedelta(days=warmup_days)
    span = (window_end - start).days
    points: list[TrainingFormPoint] = []

    for i in range(span + 1):
        current_date = start + timedelta(days=i)
        load = daily.get(current_date, 0.0)
        atl = atl * (1 - atl_alpha) + load * atl_alpha
        ctl = ctl * (1 - ctl_alpha) + load * ctl_alpha
        if current_date >= window_start:
            atl_out = round(atl, 1)
            ctl_out = round(ctl, 1)
            points.append(
                TrainingFormPoint(
                    date=current_date,
                    daily_load=round(load, 1),
                    atl=atl_out,
                    ctl=ctl_out,
                    tsb=round(ctl_out - atl_out, 1),
                )
            )

    return points


def _activity_load(act: Any) -> float:
    duration_s = _get(act, "duration_s") or 0
    minutes = duration_s / 60
    return minutes * _intensity_factor(_get(act, "avg_hr"))


def _intensity_factor(avg_hr: float | None) -> float:
    if not avg_hr:
        return 1.0
    if avg_hr < 100:
        return 1.0
    if avg_hr < 140:
        return 2.0
    if avg_hr < 160:
        return 3.0
    return 4.0


def recovery_score(
    sleep_score: float | None,
    recent_load: float | None,
    load_baseline: float | None,
    hrv: float | None,
    hrv_baseline: float | None,
) -> Metric:
    """Оценка восстановления 0–100 из тренда HRV, качества сна и нагрузки."""
    factors: dict[str, Any] = {}
    components: list[tuple[float, float]] = []
    flags: list[str] = []

    if sleep_score is not None:
        factors["sleep"] = sleep_score
        components.append((sleep_score, 0.4))

    if recent_load is not None and load_baseline:
        ratio = recent_load / load_baseline if load_baseline else 1.0
        load_component = _clamp(100 - (ratio - 1) * 100)
        factors["training_load"] = round(load_component, 1)
        components.append((load_component, 0.3))

    if hrv is not None and hrv_baseline:
        hrv_component = _clamp(50 + (hrv - hrv_baseline) / hrv_baseline * 50)
        factors["hrv"] = round(hrv_component, 1)
        components.append((hrv_component, 0.3))
    else:
        flags.append("hrv_missing")

    if not components:
        return Metric(value=None, flags=["incomplete"], factors=factors)

    weight = sum(w for _, w in components)
    score = sum(v * w for v, w in components) / weight
    return Metric(value=round(score, 1), flags=flags, factors=factors)


def _get(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)
