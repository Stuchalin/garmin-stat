"""9.7 — юнит-тесты анализа трендов."""
from garmin_stat.analytics.trends import classify_trend


def test_increasing_trend():
    t = classify_trend([float(i) for i in range(20)])
    assert t.direction == "increasing"
    assert t.reason is None
    assert t.confidence > 0.9


def test_decreasing_trend():
    t = classify_trend([float(20 - i) for i in range(20)])
    assert t.direction == "decreasing"


def test_stable_trend():
    t = classify_trend([50.0 + (i % 2) * 0.1 for i in range(20)])
    assert t.direction == "stable"


def test_insufficient_data():
    t = classify_trend([1.0, 2.0, 3.0])  # < 14 точек
    assert t.direction is None
    assert t.reason == "insufficient_data"
