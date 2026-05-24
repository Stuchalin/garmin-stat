"""9.9 — тесты сохранения рекомендаций и дедупликации за 24 часа."""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from garmin_stat.models import Activity, Recommendation, SleepRecord
from tests.conftest import make_activity, make_sleep


def _seed_low_sleep(runtime, today):
    with runtime.db.session() as s:
        for i in range(1, 8):
            d = today - timedelta(days=i)
            # 6 часов сна -> сработает правило дефицита сна
            s.merge(SleepRecord(**make_sleep(d, total_s=21600)))
        s.merge(Activity(**make_activity(1, datetime.combine(today - timedelta(days=1), datetime.min.time()))))
        s.commit()


def _count_key(runtime, key):
    with runtime.db.session() as s:
        return s.scalar(select(func.count()).select_from(Recommendation).where(Recommendation.key == key))


def test_generate_persists_with_timestamp(runtime):
    today = date.today()
    _seed_low_sleep(runtime, today)
    now = datetime(2026, 5, 24, 12, 0)
    recs = runtime.recommendations.generate(today=today, now=now)
    assert any(r.key == "sleep_deficit" for r in recs)
    with runtime.db.session() as s:
        row = s.scalar(select(Recommendation).where(Recommendation.key == "sleep_deficit"))
    assert row.created_at == now


def test_dedup_within_24h(runtime):
    today = date.today()
    _seed_low_sleep(runtime, today)
    now = datetime(2026, 5, 24, 12, 0)
    runtime.recommendations.generate(today=today, now=now)
    runtime.recommendations.generate(today=today, now=now + timedelta(hours=5))
    assert _count_key(runtime, "sleep_deficit") == 1


def test_new_row_after_24h(runtime):
    today = date.today()
    _seed_low_sleep(runtime, today)
    now = datetime(2026, 5, 24, 12, 0)
    runtime.recommendations.generate(today=today, now=now)
    runtime.recommendations.generate(today=today, now=now + timedelta(hours=25))
    assert _count_key(runtime, "sleep_deficit") == 2
