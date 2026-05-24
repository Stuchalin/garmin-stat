"""Синхронизация данных Garmin в локальную БД: инкрементальная и backfill."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Activity, SleepRecord
from .client import GarminClient

logger = logging.getLogger(__name__)


@dataclass
class SyncResult:
    activities_upserted: int = 0
    sleep_upserted: int = 0
    start: date | None = None
    end: date | None = None
    ok: bool = True
    error: str | None = None


class SyncService:
    def __init__(
        self,
        client: GarminClient,
        session_factory,
        history_days: int = 90,
    ) -> None:
        self.client = client
        self.session_factory = session_factory
        self.history_days = history_days

    # --- публичный API --------------------------------------------------
    def sync(
        self,
        start: date | None = None,
        end: date | None = None,
        incremental: bool = True,
    ) -> SyncResult:
        """Синхронизировать диапазон [start, end].

        Если start/end не заданы — выбирается окно: при `incremental` от последней
        локальной записи, иначе — `history_days` назад. Явный диапазон используется
        для backfill более ранних периодов.
        """
        today = date.today()
        end = end or today
        if start is None:
            start = self._incremental_start(end) if incremental else end - timedelta(
                days=self.history_days
            )
        result = SyncResult(start=start, end=end)
        try:
            with self.session_factory() as session:
                result.activities_upserted = self._sync_activities(session, start, end)
                result.sleep_upserted = self._sync_sleep(session, start, end)
                session.commit()
        except Exception as exc:  # noqa: BLE001 — синхронизация не должна ронять сервер
            logger.exception("Синхронизация Garmin упала")
            result.ok = False
            result.error = str(exc)
        return result

    def backfill(self, start: date, end: date) -> SyncResult:
        """Догрузка произвольного прошлого диапазона без дублирования записей."""
        return self.sync(start=start, end=end, incremental=False)

    # --- внутреннее -----------------------------------------------------
    def _incremental_start(self, end: date) -> date:
        with self.session_factory() as session:
            latest = session.scalar(select(Activity.start_time).order_by(Activity.start_time.desc()))
            latest_sleep = session.scalar(
                select(SleepRecord.calendar_date).order_by(SleepRecord.calendar_date.desc())
            )
        candidates = [d for d in (latest.date() if latest else None, latest_sleep) if d]
        if candidates:
            return min(max(candidates), end)
        return end - timedelta(days=self.history_days)

    def _sync_activities(self, session: Session, start: date, end: date) -> int:
        count = 0
        for norm in self.client.get_activities(start, end):
            if norm.get("start_time") is None:
                continue
            # merge выполняет upsert по первичному ключу (activityId) — без дубликатов.
            session.merge(Activity(**norm))
            count += 1
        return count

    def _sync_sleep(self, session: Session, start: date, end: date) -> int:
        count = 0
        day = start
        while day <= end:
            norm = self.client.get_sleep(day)
            # Суточные шаги — отдельный источник (дневная сводка), хранятся по дате.
            norm["steps"] = self.client.get_steps(day)
            self._upsert_sleep(session, day, norm)
            count += 1
            day += timedelta(days=1)
        return count

    @staticmethod
    def _upsert_sleep(session: Session, day: date, norm: dict) -> None:
        existing = session.get(SleepRecord, day)
        new_has_sleep = norm.get("total_sleep_s") is not None
        if existing is not None and existing.total_sleep_s is not None and not new_has_sleep:
            # Не затираем уже сохранённые данные сна временно пустым payload Garmin.
            # Свежие шаги (отдельный источник) при этом всё же обновляем.
            if norm.get("steps") is not None:
                existing.steps = norm["steps"]
            return
        session.merge(SleepRecord(**norm))
