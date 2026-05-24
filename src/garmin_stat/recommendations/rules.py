"""Правила генерации рекомендаций на основе текущей аналитики (чистые функции)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SLEEP_DEFICIT_HOURS = 7.0
OVERTRAINING_RATIO = 1.2
RECOVERY_THRESHOLD = 40.0
RECOVERY_STREAK = 3

SEVERITY_ORDER = {"alert": 3, "warning": 2, "info": 1}


@dataclass
class RuleContext:
    avg_sleep_hours_7d: float | None = None
    training_load_7d: float | None = None
    training_load_4w_avg: float | None = None
    recovery_recent: list[float] = field(default_factory=list)  # последние дни, новые в конце


@dataclass
class RecCandidate:
    key: str
    title: str
    description: str
    severity: str
    metrics: dict[str, Any] = field(default_factory=dict)


def evaluate_rules(ctx: RuleContext) -> list[RecCandidate]:
    recs: list[RecCandidate] = []

    if ctx.avg_sleep_hours_7d is not None and ctx.avg_sleep_hours_7d < SLEEP_DEFICIT_HOURS:
        deficit = round(SLEEP_DEFICIT_HOURS - ctx.avg_sleep_hours_7d, 1)
        recs.append(
            RecCandidate(
                key="sleep_deficit",
                title="Увеличьте длительность сна",
                description=(
                    f"Средний сон за 7 дней — {ctx.avg_sleep_hours_7d:.1f} ч, "
                    f"это на {deficit} ч ниже целевых {SLEEP_DEFICIT_HOURS:.0f} ч."
                ),
                severity="warning",
                metrics={
                    "avg_sleep_hours_7d": ctx.avg_sleep_hours_7d,
                    "deficit_hours": deficit,
                },
            )
        )

    if (
        ctx.training_load_7d is not None
        and ctx.training_load_4w_avg
        and ctx.training_load_7d > OVERTRAINING_RATIO * ctx.training_load_4w_avg
    ):
        recs.append(
            RecCandidate(
                key="training_spike",
                title="Обнаружен скачок тренировочной нагрузки",
                description=(
                    f"Нагрузка за 7 дней ({ctx.training_load_7d:.0f}) превышает "
                    f"{OVERTRAINING_RATIO:.0%} от 4-недельного среднего "
                    f"({ctx.training_load_4w_avg:.0f}). Снизьте интенсивность."
                ),
                severity="alert",
                metrics={
                    "training_load_7d": ctx.training_load_7d,
                    "training_load_4w_avg": ctx.training_load_4w_avg,
                },
            )
        )

    recent = [r for r in ctx.recovery_recent if r is not None]
    if len(recent) >= RECOVERY_STREAK and all(
        r < RECOVERY_THRESHOLD for r in recent[-RECOVERY_STREAK:]
    ):
        recs.append(
            RecCandidate(
                key="low_recovery_streak",
                title="Серия низкого восстановления",
                description=(
                    f"Оценка восстановления ниже {RECOVERY_THRESHOLD:.0f} "
                    f"{RECOVERY_STREAK} дня подряд. Запланируйте день отдыха."
                ),
                severity="warning",
                metrics={"recovery_recent": recent[-RECOVERY_STREAK:]},
            )
        )

    if not recs:
        recs.append(
            RecCandidate(
                key="all_good",
                title="Все метрики в порядке",
                description="Сон, нагрузка и восстановление в пределах нормы.",
                severity="info",
            )
        )
    return recs


def severity_rank(severity: str) -> int:
    return SEVERITY_ORDER.get(severity, 0)
