"""Канал уведомлений через Telegram Bot API."""
from __future__ import annotations

import requests

from .channel import NotificationChannel

TELEGRAM_API = "https://api.telegram.org"


class TelegramChannel(NotificationChannel):
    def __init__(
        self,
        bot_token: str | None,
        chat_id: str | None,
        *,
        api_base: str = TELEGRAM_API,
        timeout: float = 10.0,
    ) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_base = api_base
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.bot_token) and bool(self.chat_id)

    def send(self, title: str, body: str) -> None:
        url = f"{self.api_base}/bot{self.bot_token}/sendMessage"
        text = f"*{title}*\n{body}"
        resp = requests.post(
            url,
            json={"chat_id": self.chat_id, "text": text, "parse_mode": "Markdown"},
            timeout=self.timeout,
        )
        resp.raise_for_status()
