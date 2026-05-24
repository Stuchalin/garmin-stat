"""Внутрипроцессная синхронная шина событий с изоляцией исключений."""
from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable

from .base import PluginEvent

logger = logging.getLogger(__name__)

Handler = Callable[[PluginEvent], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: Handler) -> None:
        self._handlers[event_name].append(handler)

    def publish(self, event: PluginEvent) -> None:
        """Синхронно вызвать всех подписчиков. Исключение в одном обработчике
        логируется и не мешает остальным."""
        for handler in list(self._handlers.get(event.name, [])):
            try:
                handler(event)
            except Exception:  # noqa: BLE001 — изоляция обработчиков по контракту
                logger.exception(
                    "Обработчик события %r упал, продолжаем остальные", event.name
                )
