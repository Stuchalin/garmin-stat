"""9.4 — интеграционные тесты синхронизации с мокнутым GarminClient."""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from garmin_stat.analytics.service import AnalyticsService
from garmin_stat.garmin.sync import SyncService
from garmin_stat.models import Activity, AnomalyRecord, SleepRecord
from garmin_stat.recommendations.service import RecommendationService
from tests.conftest import FakeGarminClient, make_activity, make_sleep


def _count(session_factory, model):
    with session_factory() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_initial_sync_stores_activities_and_sleep(session_factory):
    today = date.today()
    acts = [make_activity(1, datetime.combine(today - timedelta(days=2), datetime.min.time()))]
    sleeps = {today - timedelta(days=2): make_sleep(today - timedelta(days=2))}
    client = FakeGarminClient(acts, sleeps)
    svc = SyncService(client, session_factory, history_days=5)

    result = svc.sync(start=today - timedelta(days=5), end=today, incremental=False)

    assert result.ok
    assert _count(session_factory, Activity) == 1
    assert _count(session_factory, SleepRecord) == 6  # 5 дней назад .. сегодня


def test_dedup_on_repeated_sync(session_factory):
    today = date.today()
    acts = [make_activity(1, datetime.combine(today - timedelta(days=1), datetime.min.time()))]
    client = FakeGarminClient(acts, {})
    svc = SyncService(client, session_factory, history_days=3)

    svc.sync(start=today - timedelta(days=3), end=today, incremental=False)
    svc.sync(start=today - timedelta(days=3), end=today, incremental=False)

    assert _count(session_factory, Activity) == 1  # без дубликатов (merge по PK)


def test_missing_sleep_stored_as_null(session_factory):
    today = date.today()
    client = FakeGarminClient([], {})  # сон не задан -> null-записи
    svc = SyncService(client, session_factory, history_days=2)

    svc.sync(start=today - timedelta(days=2), end=today, incremental=False)

    with session_factory() as s:
        rows = list(s.scalars(select(SleepRecord)))
    assert len(rows) == 3
    assert all(r.total_sleep_s is None for r in rows)


def test_empty_sleep_payload_does_not_overwrite_existing(session_factory):
    today = date.today()
    # уже сохранены реальные данные сна за день
    with session_factory() as s:
        s.merge(SleepRecord(**make_sleep(today, total_s=27000, steps=8000)))
        s.commit()

    # Garmin временно отдаёт пустой payload за тот же день
    client = FakeGarminClient([], {})  # get_sleep -> null-поля, get_steps -> None
    svc = SyncService(client, session_factory, history_days=1)
    svc.sync(start=today, end=today, incremental=False)

    with session_factory() as s:
        rec = s.get(SleepRecord, today)
    assert rec.total_sleep_s == 27000  # сохранённые данные не затёрты NULL-ами


def test_steps_from_get_steps_reach_sleep_record(session_factory):
    today = date.today()
    sleeps = {today: make_sleep(today, steps=12345)}
    client = FakeGarminClient([], sleeps)
    svc = SyncService(client, session_factory, history_days=1)

    svc.sync(start=today, end=today, incremental=False)

    with session_factory() as s:
        rec = s.get(SleepRecord, today)
    assert rec.steps == 12345


def test_steps_feed_anomaly_pipeline(session_factory):
    today = date.today()
    # 24 дня базовой линии шагов (с вариативностью) + аномальный сегодняшний день
    sleeps = {}
    for i in range(1, 25):
        d = today - timedelta(days=i)
        sleeps[d] = make_sleep(d, steps=8000 + (i % 5) * 50, resting_hr=55.0)
    sleeps[today] = make_sleep(today, steps=30000, resting_hr=55.0)

    client = FakeGarminClient([], sleeps)
    SyncService(client, session_factory, history_days=30).sync(
        start=today - timedelta(days=24), end=today, incremental=False
    )

    recs = RecommendationService(session_factory, AnalyticsService(session_factory))
    recs.detect_and_record_anomalies(today=today)

    with session_factory() as s:
        metrics = [r.metric for r in s.scalars(select(AnomalyRecord))]
    assert "steps" in metrics


def test_incremental_starts_after_latest(session_factory):
    today = date.today()
    # уже есть запись 5 дней назад
    existing = make_activity(1, datetime.combine(today - timedelta(days=5), datetime.min.time()))
    with session_factory() as s:
        s.merge(Activity(**existing))
        s.commit()
    client = FakeGarminClient([], {})
    svc = SyncService(client, session_factory, history_days=90)

    svc.sync(incremental=True)

    # запрошенное начало — не глубже последней локальной записи
    assert client.activity_calls[0][0] >= today - timedelta(days=5)
