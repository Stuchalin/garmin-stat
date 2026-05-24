"""9.12 — тесты догрузки (backfill)."""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from garmin_stat.garmin.sync import SyncService
from garmin_stat.models import Activity
from tests.conftest import FakeGarminClient, make_activity


def _count(session_factory):
    with session_factory() as s:
        return s.scalar(select(func.count()).select_from(Activity))


def test_backfill_earlier_range(session_factory):
    old_day = date.today() - timedelta(days=60)
    acts = [make_activity(1, datetime.combine(old_day, datetime.min.time()))]
    svc = SyncService(FakeGarminClient(acts, {}), session_factory, history_days=90)

    result = svc.backfill(old_day - timedelta(days=2), old_day + timedelta(days=2))

    assert result.ok
    assert _count(session_factory) == 1


def test_backfill_partial_overlap_no_duplicates(session_factory):
    day = date.today() - timedelta(days=30)
    # уже есть активность id=1 с пульсом 150
    with session_factory() as s:
        s.merge(Activity(**make_activity(1, datetime.combine(day, datetime.min.time()), avg_hr=150)))
        s.commit()

    # клиент отдаёт ту же id=1 (пульс 160) и новую id=2
    acts = [
        make_activity(1, datetime.combine(day, datetime.min.time()), avg_hr=160),
        make_activity(2, datetime.combine(day + timedelta(days=1), datetime.min.time())),
    ]
    svc = SyncService(FakeGarminClient(acts, {}), session_factory, history_days=90)
    svc.backfill(day - timedelta(days=1), day + timedelta(days=2))

    assert _count(session_factory) == 2  # без дубликатов
    with session_factory() as s:
        updated = s.get(Activity, 1)
    assert updated.avg_hr == 160  # существующая запись обновлена
