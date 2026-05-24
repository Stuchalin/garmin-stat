"""Стабильный контракт плагинов v1."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from .bus import EventBus

PLUGIN_API_VERSION = "v1"


@dataclass
class PluginContext:
    """Передаётся плагину при старте.

    `session_factory` — фабрика короткоживущих сессий БД (не долгоживущая сессия):
    плагин открывает сессию на время операции и закрывает её, что безопасно для
    lifecycle и многопоточности (читать данные — по соглашению, не писать в ядро).
    """

    session_factory: "Callable[[], Session] | None" = None
    config: dict[str, Any] = field(default_factory=dict)
    bus: "EventBus | None" = None


@dataclass
class PluginEvent:
    """Именованное событие на шине плагинов."""

    name: str
    payload: dict[str, Any] = field(default_factory=dict)


class GarminStatPlugin(ABC):
    """Базовый класс, который обязаны реализовывать плагины (API v1)."""

    #: человекочитаемое имя плагина (также namespaced-ключ его конфига)
    name: str = "unnamed-plugin"
    #: версия плагина
    version: str = "0.0.0"

    def on_startup(self, context: PluginContext) -> None:
        """Вызывается один раз при инициализации плагина."""

    @abstractmethod
    def on_event(self, event: PluginEvent) -> None:
        """Вызывается на каждое событие шины, на которое подписан плагин."""
