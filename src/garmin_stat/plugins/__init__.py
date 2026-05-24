"""Система плагинов garmin-stat: интерфейс v1, шина событий, загрузчик."""
from .base import GarminStatPlugin, PluginContext, PluginEvent
from .bus import EventBus
from .loader import discover_plugins, load_plugins

__all__ = [
    "GarminStatPlugin",
    "PluginContext",
    "PluginEvent",
    "EventBus",
    "discover_plugins",
    "load_plugins",
]
