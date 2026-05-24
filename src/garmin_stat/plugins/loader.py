"""Обнаружение и загрузка плагинов через entry points группы `garmin_stat.plugins`."""
from __future__ import annotations

import logging
from collections.abc import Callable
from importlib.metadata import entry_points

from .base import GarminStatPlugin, PluginContext, PluginEvent
from .bus import EventBus

logger = logging.getLogger(__name__)

PLUGIN_GROUP = "garmin_stat.plugins"

# События ядра, на которые подписываются плагины через on_event.
CORE_EVENTS = ("anomaly_detected", "recommendation_generated")


def discover_plugins() -> list[GarminStatPlugin]:
    """Найти, импортировать и инстанцировать все зарегистрированные плагины.

    Сбой загрузки/инициализации одного плагина изолируется: он логируется и
    пропускается, остальные плагины продолжают загружаться.
    """
    plugins: list[GarminStatPlugin] = []
    for ep in entry_points(group=PLUGIN_GROUP):
        try:
            cls = ep.load()
            instance = cls()
            if not isinstance(instance, GarminStatPlugin):
                raise TypeError(
                    f"Плагин {ep.name!r} не реализует GarminStatPlugin"
                )
            plugins.append(instance)
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось загрузить плагин %r, пропускаем", ep.name)
    return plugins


def load_plugins(
    bus: EventBus,
    session_factory: Callable[[], object],
    config_for: Callable[[str], dict],
) -> list[GarminStatPlugin]:
    """Загрузить плагины, вызвать `on_startup` и подписать `on_event` на шину."""
    plugins = discover_plugins()
    for plugin in plugins:
        try:
            ctx = PluginContext(
                session_factory=session_factory,  # type: ignore[arg-type]
                config=config_for(plugin.name),
                bus=bus,
            )
            plugin.on_startup(ctx)
            for event_name in CORE_EVENTS:
                bus.subscribe(event_name, plugin.on_event)
        except Exception:  # noqa: BLE001
            logger.exception(
                "Сбой инициализации плагина %r, пропускаем", plugin.name
            )
    return plugins
