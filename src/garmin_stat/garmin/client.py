"""Обёртка вокруг библиотеки `garminconnect`.

Изолирует библиотеку за стабильным интерфейсом, чтобы при необходимости заменить
её (garth уже умер из-за смены auth-флоу) пришлось править только этот модуль.
Нормализация сырых ответов вынесена в чистые функции для тестируемости.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

DEFAULT_TOKENSTORE = str(Path.home() / ".garminconnect")


def _parse_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)):
        # Garmin отдаёт миллисекунды эпохи для timestamp-полей.
        return datetime.fromtimestamp(value / 1000)
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(value.replace("Z", ""), fmt)
            except ValueError:
                continue
    return None


def normalize_activity(raw: dict[str, Any]) -> dict[str, Any]:
    """Сырой словарь активности Garmin -> поля модели Activity."""
    activity_type = None
    at = raw.get("activityType")
    if isinstance(at, dict):
        activity_type = at.get("typeKey")
    elif isinstance(at, str):
        activity_type = at
    return {
        "id": int(raw["activityId"]),
        "activity_type": activity_type,
        "start_time": _parse_dt(raw.get("startTimeLocal") or raw.get("startTimeGMT")),
        "duration_s": raw.get("duration"),
        "distance_m": raw.get("distance"),
        "avg_hr": raw.get("averageHR"),
        "calories": raw.get("calories"),
        "training_effect": raw.get("aerobicTrainingEffect") or raw.get("trainingEffect"),
    }


def normalize_sleep(cdate: date, raw: dict[str, Any] | None) -> dict[str, Any]:
    """Сырой ответ get_sleep_data -> поля модели SleepRecord.

    Для дней без данных (raw пустой) возвращает запись с null-полями сна.
    """
    base: dict[str, Any] = {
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
    }
    if not raw:
        return base
    dto = raw.get("dailySleepDTO") or {}
    if not dto.get("sleepTimeSeconds"):
        # Garmin вернул ответ, но без фактических данных сна.
        return base
    base.update(
        start_time=_parse_dt(dto.get("sleepStartTimestampLocal")),
        end_time=_parse_dt(dto.get("sleepEndTimestampLocal")),
        total_sleep_s=dto.get("sleepTimeSeconds"),
        deep_s=dto.get("deepSleepSeconds"),
        light_s=dto.get("lightSleepSeconds"),
        rem_s=dto.get("remSleepSeconds"),
        awake_s=dto.get("awakeSleepSeconds"),
        avg_spo2=dto.get("averageSpO2Value") or raw.get("averageSpO2Value"),
        avg_respiration=dto.get("averageRespirationValue")
        or raw.get("averageRespirationValue"),
        avg_hrv=raw.get("avgOvernightHrv"),
        resting_hr=raw.get("restingHeartRate"),
    )
    return base


class GarminClient:
    """Тонкая обёртка над garminconnect.Garmin."""

    def __init__(self, api: Any) -> None:
        self._api = api

    # --- аутентификация -------------------------------------------------
    @classmethod
    def login(
        cls,
        email: str,
        password: str,
        tokenstore: str = DEFAULT_TOKENSTORE,
        mfa_callback: Callable[[], str] | None = None,
    ) -> "GarminClient":
        from garminconnect import Garmin  # ленивый импорт

        # Каталог токенов должен существовать — garminconnect пишет туда файлы токенов.
        Path(tokenstore).expanduser().mkdir(parents=True, exist_ok=True)
        # garminconnect сам выполняет mobile SSO, при необходимости запрашивает
        # MFA-код через prompt_mfa и сохраняет DI-токены в каталог tokenstore.
        api = Garmin(email=email, password=password, prompt_mfa=mfa_callback)
        api.login(tokenstore)
        return cls(api)

    @classmethod
    def from_tokens(cls, tokenstore: str = DEFAULT_TOKENSTORE) -> "GarminClient":
        from garminconnect import Garmin

        api = Garmin()
        api.login(tokenstore)  # загружает кэшированные токены, авто-рефреш внутри
        return cls(api)

    # --- данные ---------------------------------------------------------
    def get_activities(self, start: date, end: date) -> list[dict[str, Any]]:
        raw = self._api.get_activities_by_date(start.isoformat(), end.isoformat())
        return [normalize_activity(a) for a in (raw or [])]

    def get_sleep(self, cdate: date) -> dict[str, Any]:
        raw = self._api.get_sleep_data(cdate.isoformat())
        return normalize_sleep(cdate, raw)

    def get_steps(self, cdate: date) -> int | None:
        """Суточные шаги берутся из дневной сводки (get_stats), не из данных сна."""
        stats = self._api.get_stats(cdate.isoformat()) or {}
        return stats.get("totalSteps")
