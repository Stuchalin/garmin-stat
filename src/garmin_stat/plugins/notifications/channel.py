"""Абстракция канала уведомлений: новые каналы добавляются без правки ядра."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class NotificationChannel(ABC):
    """Канал доставки уведомления (Telegram, email, webhook, ...)."""

    @abstractmethod
    def is_configured(self) -> bool:
        """True, если канал настроен и готов отправлять."""

    @abstractmethod
    def send(self, title: str, body: str) -> None:
        """Отправить сообщение. Должен бросать при ошибке доставки."""
