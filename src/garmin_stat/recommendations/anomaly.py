"""Обнаружение аномалий по z-оценке относительно собственного базового уровня."""
from __future__ import annotations

import statistics
from dataclasses import dataclass

Z_THRESHOLD = 2.5
MIN_BASELINE_POINTS = 14


@dataclass
class Anomaly:
    metric: str
    value: float
    mean: float
    std: float
    z_score: float


def detect_anomaly(
    metric: str,
    value: float | None,
    history: list[float],
    threshold: float = Z_THRESHOLD,
    min_points: int = MIN_BASELINE_POINTS,
) -> Anomaly | None:
    """Вернуть Anomaly, если |z| > threshold; иначе None.

    При недостаточном базовом уровне (<min_points) обнаружение пропускается.
    """
    clean = [h for h in history if h is not None]
    if value is None or len(clean) < min_points:
        return None
    mean = statistics.fmean(clean)
    std = statistics.pstdev(clean)
    if std == 0:
        return None
    z = (value - mean) / std
    if abs(z) <= threshold:
        return None
    return Anomaly(
        metric=metric,
        value=float(value),
        mean=round(mean, 2),
        std=round(std, 2),
        z_score=round(z, 2),
    )


def detect_anomalies(
    data: dict[str, tuple[float | None, list[float]]],
    threshold: float = Z_THRESHOLD,
    min_points: int = MIN_BASELINE_POINTS,
) -> list[Anomaly]:
    found: list[Anomaly] = []
    for metric, (value, history) in data.items():
        anomaly = detect_anomaly(metric, value, history, threshold, min_points)
        if anomaly is not None:
            found.append(anomaly)
    return found
