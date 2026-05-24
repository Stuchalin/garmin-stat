"""Движок рекомендаций: правила, обнаружение аномалий, сохранение."""
from .anomaly import Anomaly, detect_anomalies, detect_anomaly
from .rules import RecCandidate, RuleContext, evaluate_rules
from .service import RecommendationService

__all__ = [
    "RecCandidate",
    "RuleContext",
    "evaluate_rules",
    "Anomaly",
    "detect_anomaly",
    "detect_anomalies",
    "RecommendationService",
]
