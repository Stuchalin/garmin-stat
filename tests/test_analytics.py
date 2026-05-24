"""9.1 — юнит-тесты аналитических вычислений."""
from garmin_stat.analytics.metrics import recovery_score, sleep_quality_score, training_load
from tests.conftest import make_activity, make_sleep
from datetime import datetime


def test_sleep_score_full_data():
    rec = make_sleep_date()
    m = sleep_quality_score(rec)
    assert m.value is not None
    assert 0 <= m.value <= 100
    assert m.flags == []


def test_sleep_score_partial_data_incomplete():
    rec = make_sleep_date()
    rec["deep_s"] = None
    rec["rem_s"] = None
    m = sleep_quality_score(rec)
    assert m.value is not None
    assert "incomplete" in m.flags


def test_sleep_score_no_total_is_incomplete():
    m = sleep_quality_score({"total_sleep_s": None})
    assert m.value is None
    assert "incomplete" in m.flags


def test_training_load_sufficient_history():
    acts = [make_activity(i, datetime(2026, 5, 20, 7)) for i in range(3)]
    m = training_load(acts, days_available=30)
    assert m.value > 0
    assert "limited_data" not in m.flags


def test_training_load_limited_data():
    acts = [make_activity(1, datetime(2026, 5, 20, 7))]
    m = training_load(acts, days_available=3)
    assert "limited_data" in m.flags


def test_recovery_full():
    m = recovery_score(sleep_score=80, recent_load=100, load_baseline=100, hrv=50, hrv_baseline=45)
    assert m.value is not None
    assert "hrv" in m.factors
    assert "hrv_missing" not in m.flags


def test_recovery_missing_hrv():
    m = recovery_score(sleep_score=80, recent_load=100, load_baseline=100, hrv=None, hrv_baseline=None)
    assert m.value is not None
    assert "hrv_missing" in m.flags
    assert "hrv" not in m.factors


def make_sleep_date():
    from datetime import date

    return make_sleep(date(2026, 5, 20))
