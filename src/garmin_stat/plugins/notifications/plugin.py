"""Встроенный плагин уведомлений: шлёт в Telegram при alert-рекомендациях и аномалиях."""
from __future__ import annotations

import logging

from ..base import GarminStatPlugin, PluginContext, PluginEvent
from .channel import NotificationChannel
from .telegram import TelegramChannel

logger = logging.getLogger(__name__)


class NotificationPlugin(GarminStatPlugin):
    name = "notifications"
    version = "1.0.0"

    def __init__(self, channel: NotificationChannel | None = None) -> None:
        # channel можно внедрить для тестов; иначе строится из конфига в on_startup.
        self._channel = channel

    def on_startup(self, context: PluginContext) -> None:
        if self._channel is None:
            self._channel = TelegramChannel(
                bot_token=context.config.get("bot_token"),
                chat_id=context.config.get("chat_id"),
            )
        if not self._channel.is_configured():
            logger.debug("Канал уведомлений не настроен — плагин работает вхолостую")

    def on_event(self, event: PluginEvent) -> None:
        if self._channel is None or not self._channel.is_configured():
            logger.debug("Уведомления отключены, событие %r пропущено", event.name)
            return

        title, body = self._format(event)
        if title is None:
            return
        try:
            self._channel.send(title, body)
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось отправить уведомление для %r", event.name)

    @staticmethod
    def _format(event: PluginEvent) -> tuple[str | None, str]:
        p = event.payload
        if event.name == "anomaly_detected":
            metric = p.get("metric", "метрика")
            return (
                f"Аномалия: {metric}",
                f"Значение {p.get('value')} (z={p.get('z_score')}, "
                f"среднее {p.get('mean')}).",
            )
        if event.name == "recommendation_generated" and p.get("severity") == "alert":
            return p.get("title", "Рекомендация"), p.get("description", "")
        return None, ""
