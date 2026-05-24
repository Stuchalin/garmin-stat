"""Оркестрация рекомендаций: генерация, дедупликация, аномалии, события."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select

from ..analytics.metrics import training_load
from ..analytics.service import AnalyticsService
from ..models import Activity, AnomalyRecord, Recommendation, SleepRecord
from ..plugins.base import PluginEvent
from ..plugins.bus import EventBus
from .anomaly import detect_anomalies
from .rules import RuleContext, evaluate_rules, severity_rank

DEDUP_WINDOW = timedelta(hours=24)


class RecommendationService:
    def __init__(
        self,
        session_factory,
        analytics: AnalyticsService,
        bus: EventBus | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.analytics = analytics
        self.bus = bus

    # --- генерация рекомендаций ----------------------------------------
    def generate(self, today: date | None = None, now: datetime | None = None) -> list[Recommendation]:
        today = today or date.today()
        now = now or datetime.now()
        ctx = self._build_context(today)
        candidates = evaluate_rules(ctx)

        saved: list[Recommendation] = []
        new_keys: set[str] = set()
        with self.session_factory() as session:
            for cand in candidates:
                rec, is_new = self._upsert(session, cand, now)
                saved.append(rec)
                if is_new:
                    new_keys.add(rec.key)
            session.commit()
            for rec in saved:
                session.refresh(rec)

        # Публикуем событие только для НОВЫХ рекомендаций — при дедуп-обновлении
        # (та же рекомендация в окне 24ч) уведомление не дублируется.
        for rec in saved:
            if rec.key in new_keys:
                self._publish(
                    "recommendation_generated",
                    {
                        "key": rec.key,
                        "title": rec.title,
                        "description": rec.description,
                        "severity": rec.severity,
                    },
                )
        return saved

    def _build_context(self, today: date) -> RuleContext:
        with self.session_factory() as session:
            last7 = list(
                session.scalars(
                    select(SleepRecord)
                    .where(SleepRecord.calendar_date > today - timedelta(days=7))
                    .order_by(SleepRecord.calendar_date)
                )
            )
            acts28 = list(
                session.scalars(
                    select(Activity).where(
                        Activity.start_time
                        >= datetime.combine(today - timedelta(days=28), datetime.min.time())
                    )
                )
            )
            earliest = session.scalar(select(Activity.start_time).order_by(Activity.start_time))

        sleep_hours = [s.total_sleep_s / 3600 for s in last7 if s.total_sleep_s]
        avg_sleep = sum(sleep_hours) / len(sleep_hours) if sleep_hours else None

        days_available = (today - earliest.date()).days if earliest else 0
        load7 = [a for a in acts28 if a.start_time.date() > today - timedelta(days=7)]
        training_load_7d = training_load(load7, days_available).value
        load_4w_avg = (training_load(acts28, days_available).value or 0.0) / 4 or None

        recovery_recent = [
            self.analytics.compute(today - timedelta(days=i))["recovery"]["value"]
            for i in (2, 1, 0)
        ]

        return RuleContext(
            avg_sleep_hours_7d=avg_sleep,
            training_load_7d=training_load_7d,
            training_load_4w_avg=load_4w_avg,
            recovery_recent=recovery_recent,
        )

    def _upsert(self, session, cand, now: datetime) -> tuple[Recommendation, bool]:
        existing = session.scalar(
            select(Recommendation)
            .where(
                Recommendation.key == cand.key,
                Recommendation.created_at >= now - DEDUP_WINDOW,
            )
            .order_by(Recommendation.created_at.desc())
        )
        if existing is not None:
            existing.created_at = now
            existing.title = cand.title
            existing.description = cand.description
            existing.severity = cand.severity
            existing.metrics = cand.metrics
            return existing, False
        rec = Recommendation(
            key=cand.key,
            title=cand.title,
            description=cand.description,
            severity=cand.severity,
            created_at=now,
            metrics=cand.metrics,
        )
        session.add(rec)
        return rec, True

    # --- обнаружение аномалий ------------------------------------------
    def detect_and_record_anomalies(
        self, today: date | None = None, now: datetime | None = None
    ) -> list[AnomalyRecord]:
        today = today or date.today()
        now = now or datetime.now()
        with self.session_factory() as session:
            sleeps = list(
                session.scalars(
                    select(SleepRecord)
                    .where(SleepRecord.calendar_date <= today)
                    .order_by(SleepRecord.calendar_date)
                )
            )
            if not sleeps or sleeps[-1].calendar_date != today:
                return []
            latest = sleeps[-1]
            history = sleeps[:-1]
            data = {
                "resting_hr": (latest.resting_hr, [s.resting_hr for s in history]),
                "sleep_duration_s": (
                    latest.total_sleep_s,
                    [s.total_sleep_s for s in history],
                ),
                "steps": (latest.steps, [s.steps for s in history]),
            }
            anomalies = detect_anomalies(data)
            day_start = datetime.combine(today, datetime.min.time())
            records: list[AnomalyRecord] = []
            fresh: list = []
            for a in anomalies:
                # Дедуп в пределах дня: одна и та же аномалия по метрике не
                # записывается и не порождает событие повторно при каждой синхронизации.
                already = session.scalar(
                    select(AnomalyRecord).where(
                        AnomalyRecord.metric == a.metric,
                        AnomalyRecord.detected_at >= day_start,
                    )
                )
                if already is not None:
                    continue
                rec = AnomalyRecord(
                    metric=a.metric,
                    value=a.value,
                    mean=a.mean,
                    std=a.std,
                    z_score=a.z_score,
                    detected_at=now,
                )
                session.add(rec)
                records.append(rec)
                fresh.append(a)
            session.commit()
            for r in records:
                session.refresh(r)

        for a in fresh:
            self._publish(
                "anomaly_detected",
                {
                    "metric": a.metric,
                    "value": a.value,
                    "mean": a.mean,
                    "std": a.std,
                    "z_score": a.z_score,
                },
            )
        return records

    # --- чтение для API -------------------------------------------------
    def list_active(self, now: datetime | None = None) -> list[Recommendation]:
        now = now or datetime.now()
        with self.session_factory() as session:
            rows = list(
                session.scalars(
                    select(Recommendation)
                    .where(Recommendation.created_at >= now - DEDUP_WINDOW)
                    .order_by(Recommendation.created_at.desc())
                )
            )
        # последняя на ключ, затем сортировка по важности
        latest_per_key: dict[str, Recommendation] = {}
        for r in rows:
            latest_per_key.setdefault(r.key, r)
        result = list(latest_per_key.values())
        result.sort(key=lambda r: (severity_rank(r.severity), r.created_at), reverse=True)
        return result

    def _publish(self, name: str, payload: dict[str, Any]) -> None:
        if self.bus is not None:
            self.bus.publish(PluginEvent(name=name, payload=payload))
