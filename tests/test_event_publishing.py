"""P2.1 — события не публикуются повторно (нет спама уведомлений)."""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from garmin_stat.models import Activity, AnomalyRecord, SleepRecord
from garmin_stat.plugins.base import PluginEvent
from tests.conftest import make_activity, make_sleep


def _seed_low_sleep(runtime, today):
    with runtime.db.session() as s:
        for i in range(1, 8):
            s.merge(SleepRecord(**make_sleep(today - timedelta(days=i), total_s=21600)))
        s.merge(Activity(**make_activity(1, datetime.combine(today - timedelta(days=1), datetime.min.time()))))
        s.commit()


def test_recommendation_event_published_only_for_new(runtime):
    today = date.today()
    _seed_low_sleep(runtime, today)
    events: list[PluginEvent] = []
    runtime.bus.subscribe("recommendation_generated", events.append)

    now = datetime(2026, 5, 24, 12, 0)
    runtime.recommendations.generate(today=today, now=now)
    first = len(events)
    assert first >= 1  # дефицит сна опубликован

    # повторная генерация в окне 24ч — дедуп, событий больше не публикуется
    runtime.recommendations.generate(today=today, now=now + timedelta(hours=2))
    assert len(events) == first


def test_anomaly_deduplicated_within_day(runtime):
    today = date.today()
    with runtime.db.session() as s:
        for i in range(1, 25):
            # лёгкая вариативность базовой линии (иначе std=0 и аномалия не считается)
            s.merge(SleepRecord(**make_sleep(today - timedelta(days=i), resting_hr=54.0 + (i % 3))))
        # сегодня аномальный пульс покоя
        s.merge(SleepRecord(**make_sleep(today, resting_hr=95.0)))
        s.commit()

    events: list[PluginEvent] = []
    runtime.bus.subscribe("anomaly_detected", events.append)

    now = datetime.combine(today, datetime.min.time()) + timedelta(hours=8)
    runtime.recommendations.detect_and_record_anomalies(today=today, now=now)
    runtime.recommendations.detect_and_record_anomalies(today=today, now=now + timedelta(hours=1))

    with runtime.db.session() as s:
        count = s.scalar(
            select(func.count()).select_from(AnomalyRecord).where(AnomalyRecord.metric == "resting_hr")
        )
    assert count == 1  # одна запись на метрику за день
    assert sum(1 for e in events if e.payload["metric"] == "resting_hr") == 1
