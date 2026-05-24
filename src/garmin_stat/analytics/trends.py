"""Анализ трендов временных рядов метрик."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MIN_POINTS = 14


@dataclass
class Trend:
    direction: str | None  # "increasing" | "stable" | "decreasing" | None
    confidence: float = 0.0  # R^2 линейной аппроксимации
    reason: str | None = None


def classify_trend(
    values: list[float],
    min_points: int = MIN_POINTS,
    rel_threshold: float = 0.05,
) -> Trend:
    """Классифицировать направление по наклону линейной регрессии.

    Возвращает increasing/stable/decreasing с уверенностью (R^2). При нехватке
    точек — direction=None, reason="insufficient_data".
    """
    series = [v for v in values if v is not None]
    if len(series) < min_points:
        return Trend(direction=None, confidence=0.0, reason="insufficient_data")

    x = np.arange(len(series), dtype=float)
    y = np.asarray(series, dtype=float)
    slope, intercept = np.polyfit(x, y, 1)

    # R^2 как уверенность.
    pred = slope * x + intercept
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    confidence = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

    # Порог значимого изменения — относительно среднего уровня ряда.
    mean = float(y.mean()) or 1.0
    total_change = slope * (len(series) - 1)
    if abs(total_change) < abs(mean) * rel_threshold:
        direction = "stable"
    elif slope > 0:
        direction = "increasing"
    else:
        direction = "decreasing"

    return Trend(direction=direction, confidence=round(confidence, 3))
