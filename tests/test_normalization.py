"""Контрактные тесты нормализации сырых payload Garmin Connect."""
from datetime import date, datetime

from garmin_stat.garmin.client import normalize_activity, normalize_sleep

# Записанные образцы ответов Garmin Connect (форма как у реального API).
RAW_ACTIVITY = {
    "activityId": 123456789,
    "activityName": "Morning Run",
    "activityType": {"typeKey": "running"},
    "startTimeLocal": "2026-05-20 07:30:00",
    "duration": 3600.0,
    "distance": 10000.0,
    "averageHR": 150,
    "calories": 600,
    "aerobicTrainingEffect": 3.2,
}

RAW_SLEEP = {
    "dailySleepDTO": {
        "sleepStartTimestampLocal": 1747780200000,
        "sleepEndTimestampLocal": 1747807200000,
        "sleepTimeSeconds": 27000,
        "deepSleepSeconds": 6000,
        "lightSleepSeconds": 15000,
        "remSleepSeconds": 6000,
        "awakeSleepSeconds": 600,
        "averageSpO2Value": 96,
        "averageRespirationValue": 14,
    },
    "avgOvernightHrv": 48,
    "restingHeartRate": 52,
}


def test_normalize_activity_maps_fields():
    n = normalize_activity(RAW_ACTIVITY)
    assert n["id"] == 123456789
    assert n["activity_type"] == "running"
    assert n["start_time"] == datetime(2026, 5, 20, 7, 30, 0)
    assert n["duration_s"] == 3600.0
    assert n["distance_m"] == 10000.0
    assert n["avg_hr"] == 150
    assert n["calories"] == 600
    assert n["training_effect"] == 3.2


def test_normalize_activity_type_as_string_and_effect_fallback():
    raw = dict(RAW_ACTIVITY)
    raw["activityType"] = "cycling"
    del raw["aerobicTrainingEffect"]
    raw["trainingEffect"] = 2.5
    n = normalize_activity(raw)
    assert n["activity_type"] == "cycling"
    assert n["training_effect"] == 2.5


def test_normalize_sleep_maps_fields():
    cdate = date(2026, 5, 20)
    n = normalize_sleep(cdate, RAW_SLEEP)
    assert n["calendar_date"] == cdate
    assert n["total_sleep_s"] == 27000
    assert n["deep_s"] == 6000
    assert n["rem_s"] == 6000
    assert n["avg_spo2"] == 96
    assert n["avg_respiration"] == 14
    assert n["avg_hrv"] == 48
    assert n["resting_hr"] == 52
    assert n["start_time"] is not None and n["end_time"] is not None


def test_normalize_sleep_missing_data_is_null():
    cdate = date(2026, 5, 21)
    n = normalize_sleep(cdate, None)
    assert n["calendar_date"] == cdate
    assert n["total_sleep_s"] is None
    assert n["deep_s"] is None
    assert n["resting_hr"] is None


def test_normalize_sleep_empty_dto_is_null():
    cdate = date(2026, 5, 22)
    n = normalize_sleep(cdate, {"dailySleepDTO": {}})
    assert n["total_sleep_s"] is None
