"""9.2 — юнит-тесты правил рекомендаций."""
from garmin_stat.recommendations.rules import RuleContext, evaluate_rules


def _keys(recs):
    return {r.key for r in recs}


def test_sleep_deficit_rule():
    recs = evaluate_rules(RuleContext(avg_sleep_hours_7d=6.0, training_load_7d=100, training_load_4w_avg=100, recovery_recent=[70, 70, 70]))
    assert "sleep_deficit" in _keys(recs)
    rec = next(r for r in recs if r.key == "sleep_deficit")
    assert rec.severity == "warning"


def test_overtraining_rule():
    recs = evaluate_rules(RuleContext(avg_sleep_hours_7d=8.0, training_load_7d=200, training_load_4w_avg=100, recovery_recent=[70, 70, 70]))
    rec = next(r for r in recs if r.key == "training_spike")
    assert rec.severity == "alert"


def test_low_recovery_streak_rule():
    recs = evaluate_rules(RuleContext(avg_sleep_hours_7d=8.0, training_load_7d=100, training_load_4w_avg=100, recovery_recent=[30, 35, 39]))
    rec = next(r for r in recs if r.key == "low_recovery_streak")
    assert rec.severity == "warning"


def test_all_good_fallback():
    recs = evaluate_rules(RuleContext(avg_sleep_hours_7d=8.0, training_load_7d=100, training_load_4w_avg=100, recovery_recent=[80, 80, 80]))
    assert _keys(recs) == {"all_good"}
    assert recs[0].severity == "info"
