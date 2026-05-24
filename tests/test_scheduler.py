"""9.10 — тесты планировщика синхронизации."""
from garmin_stat.config import AppConfig
from garmin_stat.db import Database
from garmin_stat.runtime import Runtime
from garmin_stat.scheduler import JOB_ID, build_scheduler


def test_scheduler_registers_job(runtime):
    scheduler = build_scheduler(runtime, interval_minutes=1)
    job = scheduler.get_job(JOB_ID)
    assert job is not None


def test_run_sync_survives_client_failure():
    def boom():
        raise RuntimeError("нет токенов")

    rt = Runtime(AppConfig(db_path=":memory:"), db=Database(":memory:"), client_factory=boom)
    result = rt.run_sync()  # не должно бросать
    assert result["ok"] is False
    assert "error" in result
    assert rt.sync_state.running is False
