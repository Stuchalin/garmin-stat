"""9.3 — юнит-тесты обнаружения аномалий (z-оценка)."""
from garmin_stat.recommendations.anomaly import detect_anomalies, detect_anomaly


def test_anomaly_detected():
    history = [55.0] * 20
    history[0] = 54.0
    history[1] = 56.0  # ненулевой std
    a = detect_anomaly("resting_hr", 80.0, history)
    assert a is not None
    assert a.metric == "resting_hr"
    assert abs(a.z_score) > 2.5


def test_no_anomaly_within_range():
    history = list(range(50, 70))  # 20 точек
    a = detect_anomaly("resting_hr", 60.0, history)
    assert a is None


def test_insufficient_baseline_skips():
    history = [55.0] * 10  # < 14
    a = detect_anomaly("resting_hr", 90.0, history)
    assert a is None


def test_detect_anomalies_multiple_metrics():
    base = [55.0, 54.0, 56.0] + [55.0] * 17
    data = {
        "resting_hr": (85.0, base),
        "steps": (8000, [8000] * 20),
    }
    found = detect_anomalies(data)
    metrics = {a.metric for a in found}
    assert "resting_hr" in metrics
    assert "steps" not in metrics
