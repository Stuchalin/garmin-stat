"""P1 — regression: неуспешная синхронизация не запускает downstream."""
from datetime import date, timedelta

from sqlalchemy import func, select

from garmin_stat.analytics.service import CACHE_KEY
from garmin_stat.config import AppConfig
from garmin_stat.db import Database
from garmin_stat.models import Recommendation
from garmin_stat.runtime import Runtime
from tests.conftest import FakeGarminClient


class FailingClient:
    """Синхронизация отработает, но вернёт SyncResult.ok=False (без исключения наружу)."""

    def get_activities(self, start, end):
        raise RuntimeError("garmin недоступен")

    def get_sleep(self, cdate):
        return {"calendar_date": cdate, "total_sleep_s": None}

    def get_steps(self, cdate):
        return None


def test_failed_sync_skips_downstream():
    rt = Runtime(
        AppConfig(db_path=":memory:"),
        db=Database(":memory:"),
        client_factory=lambda: FailingClient(),
    )
    # предзаполняем кэш и перехватываем downstream-вызовы
    rt.analytics.cache.set(CACHE_KEY, {"sentinel": True})
    calls: list[str] = []
    rt.recommendations.generate = lambda *a, **k: calls.append("generate")
    rt.recommendations.detect_and_record_anomalies = lambda *a, **k: calls.append("anomaly")

    result = rt.run_sync()

    assert result["ok"] is False
    # кэш НЕ инвалидирован
    assert rt.analytics.cache.get(CACHE_KEY) == {"sentinel": True}
    # рекомендации/аномалии НЕ пересчитывались
    assert calls == []
    # last_synced_at НЕ обновлён
    assert rt.sync_state.last_synced_at is None
    assert rt.sync_state.running is False
    with rt.db.session() as s:
        assert s.scalar(select(func.count()).select_from(Recommendation)) == 0


def test_concurrent_run_sync_is_guarded_by_lock():
    rt = Runtime(
        AppConfig(db_path=":memory:"),
        db=Database(":memory:"),
        client_factory=lambda: FakeGarminClient(),
    )
    calls: list[str] = []
    rt.recommendations.generate = lambda *a, **k: calls.append("generate")
    rt.recommendations.detect_and_record_anomalies = lambda *a, **k: calls.append("anomaly")

    # имитируем, что синхронизация уже идёт (lock удержан)
    assert rt._sync_lock.acquire(blocking=False)
    try:
        result = rt.run_sync()
    finally:
        rt._sync_lock.release()

    assert result == {"ok": False, "error": "sync_already_running"}
    assert calls == []  # downstream не запускался


def test_successful_sync_runs_downstream():
    rt = Runtime(
        AppConfig(db_path=":memory:"),
        db=Database(":memory:"),
        client_factory=lambda: FakeGarminClient(),
    )
    rt.analytics.cache.set(CACHE_KEY, {"sentinel": True})

    result = rt.run_sync(start=date.today() - timedelta(days=3), end=date.today(), incremental=False)

    assert result["ok"] is True
    # кэш инвалидирован
    assert rt.analytics.cache.get(CACHE_KEY) is None
    # last_synced_at обновлён
    assert rt.sync_state.last_synced_at is not None
