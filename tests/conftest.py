"""Общие фикстуры тестов."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from garmin_stat.config import AppConfig
from garmin_stat.db import Database
from garmin_stat.models import Activity, SleepRecord
from garmin_stat.runtime import Runtime


@pytest.fixture
def db() -> Database:
    return Database(":memory:")


@pytest.fixture
def session_factory(db: Database):
    return db.session


class FakeGarminClient:
    """Подменяет GarminClient: отдаёт заранее заданные активности и сон."""

    def __init__(self, activities=None, sleep_by_date=None):
        self._activities = activities or []
        self._sleep = sleep_by_date or {}
        self.activity_calls: list[tuple[date, date]] = []
        self.sleep_calls: list[date] = []

    def get_activities(self, start: date, end: date):
        self.activity_calls.append((start, end))
        return [
            a
            for a in self._activities
            if start <= a["start_time"].date() <= end
        ]

    def get_sleep(self, cdate: date):
        self.sleep_calls.append(cdate)
        return self._sleep.get(
            cdate,
            {
                "calendar_date": cdate,
                "start_time": None,
                "end_time": None,
                "total_sleep_s": None,
                "deep_s": None,
                "light_s": None,
                "rem_s": None,
                "awake_s": None,
                "avg_spo2": None,
                "avg_respiration": None,
                "avg_hrv": None,
                "resting_hr": None,
                "steps": None,
            },
        )

    def get_steps(self, cdate: date):
        rec = self._sleep.get(cdate)
        return rec.get("steps") if rec else None


def make_sleep(cdate: date, total_s=25200, deep=5000, light=15000, rem=5200, awake=600,
               hrv=45.0, resting_hr=55.0, steps=8000) -> dict:
    return {
        "calendar_date": cdate,
        "start_time": datetime.combine(cdate, datetime.min.time()),
        "end_time": datetime.combine(cdate, datetime.min.time()) + timedelta(seconds=total_s),
        "total_sleep_s": total_s,
        "deep_s": deep,
        "light_s": light,
        "rem_s": rem,
        "awake_s": awake,
        "avg_spo2": 95.0,
        "avg_respiration": 14.0,
        "avg_hrv": hrv,
        "resting_hr": resting_hr,
        "steps": steps,
    }


def make_activity(act_id: int, start: datetime, duration_s=3600, avg_hr=150, distance_m=10000) -> dict:
    return {
        "id": act_id,
        "activity_type": "running",
        "start_time": start,
        "duration_s": duration_s,
        "distance_m": distance_m,
        "avg_hr": avg_hr,
        "calories": 600,
        "training_effect": 3.0,
    }


@pytest.fixture
def seed_db(session_factory):
    """Заполнить БД заданными активностями (dict) и записями сна (dict)."""

    def _seed(activities=(), sleeps=()):
        with session_factory() as s:
            for a in activities:
                s.merge(Activity(**a))
            for sl in sleeps:
                s.merge(SleepRecord(**sl))
            s.commit()

    return _seed


@pytest.fixture
def runtime(db: Database) -> Runtime:
    cfg = AppConfig(db_path=":memory:")
    return Runtime(cfg, db=db, client_factory=lambda: FakeGarminClient())
