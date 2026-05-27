"""9.1 — юнит-тесты аналитических вычислений."""
from datetime import date, datetime, timedelta

from garmin_stat.analytics.metrics import (
    compute_training_form_series,
    recovery_score,
    sleep_quality_score,
    training_load,
)
from tests.conftest import make_activity, make_sleep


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


def test_training_form_empty_series_has_zero_points():
    window_start = date(2026, 5, 1)
    window_end = date(2026, 5, 7)

    points = compute_training_form_series([], window_start, window_end)

    assert len(points) == 7
    assert [p.date for p in points] == [window_start + timedelta(days=i) for i in range(7)]
    assert all(p.daily_load == 0 for p in points)
    assert all(p.atl == 0 for p in points)
    assert all(p.ctl == 0 for p in points)
    assert all(p.tsb == 0 for p in points)


def test_training_form_spike_fatigue_then_recovery():
    window_start = date(2026, 5, 1)
    window_end = date(2026, 5, 30)
    activities = [make_activity(1, datetime(2026, 5, 1, 7), duration_s=3600, avg_hr=150)]

    points = compute_training_form_series(activities, window_start, window_end)

    spike = points[0]
    assert spike.daily_load == 180.0
    assert spike.atl > spike.ctl
    assert spike.tsb < 0
    assert points[-1].tsb > 0
    assert all(p.tsb == round(p.ctl - p.atl, 1) for p in points)


def test_training_form_warmup_activity_affects_window_start():
    window_start = date(2026, 5, 10)
    window_end = date(2026, 5, 12)
    activities = [make_activity(1, datetime(2026, 5, 7, 7), duration_s=3600, avg_hr=150)]

    points = compute_training_form_series(activities, window_start, window_end, warmup_days=10)

    assert len(points) == 3
    assert all(p.daily_load == 0 for p in points)
    assert points[0].atl > 0
    assert points[0].ctl > 0
    assert any(p.tsb != 0 for p in points)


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
