"""Планировщик автоматической синхронизации (APScheduler)."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from .runtime import Runtime

logger = logging.getLogger(__name__)

JOB_ID = "garmin-sync"


def build_scheduler(runtime: Runtime, interval_minutes: int | None = None) -> BackgroundScheduler:
    interval = interval_minutes or runtime.config.sync_interval_minutes
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        runtime.run_sync,  # сам по себе не бросает — сбой не валит планировщик
        trigger="interval",
        minutes=interval,
        id=JOB_ID,
        replace_existing=True,
        max_instances=1,
    )
    return scheduler
