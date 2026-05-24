"""Схема конфигурации приложения: переменные окружения + .env + опциональный файл плагинов."""
from __future__ import annotations

import json
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

DEFAULT_DB_PATH = str(Path.home() / ".garminconnect" / "garmin_stat.db")


def _get_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass
class AppConfig:
    garmin_history_days: int = 90
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    sync_interval_minutes: int = 60
    db_path: str = DEFAULT_DB_PATH
    # Если задан — все /api/* требуют Bearer/X-API-Token. Обязателен при внешнем bind.
    api_token: str | None = None
    # Конфиг плагинов под namespaced-ключами: {"<plugin-name>": {...}}.
    plugins: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def load(cls, env_file: str | None = ".env", config_file: str | None = None) -> "AppConfig":
        if env_file and Path(env_file).exists():
            load_dotenv(env_file)

        plugins = _load_plugin_config(config_file or os.environ.get("GARMIN_STAT_CONFIG"))

        cfg = cls(
            garmin_history_days=_get_int("GARMIN_HISTORY_DAYS", 90),
            telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN") or None,
            telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID") or None,
            sync_interval_minutes=_get_int("SYNC_INTERVAL_MINUTES", 60),
            db_path=os.environ.get("DB_PATH") or DEFAULT_DB_PATH,
            api_token=os.environ.get("API_TOKEN") or None,
            plugins=plugins,
        )
        # Встроенный плагин уведомлений берёт Telegram-настройки из env, если они не
        # заданы явно в файле конфигурации плагинов.
        notif = cfg.plugins.setdefault("notifications", {})
        notif.setdefault("bot_token", cfg.telegram_bot_token)
        notif.setdefault("chat_id", cfg.telegram_chat_id)
        return cfg

    def plugin_config(self, name: str) -> dict[str, Any]:
        """Namespaced-конфиг плагина; пустой словарь, если ключ отсутствует."""
        return dict(self.plugins.get(name, {}))


def _load_plugin_config(path: str | None) -> dict[str, dict[str, Any]]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    raw = p.read_text(encoding="utf-8")
    if p.suffix == ".toml":
        data = tomllib.loads(raw)
    else:
        data = json.loads(raw)
    plugins = data.get("plugins", {})
    return {k: dict(v) for k, v in plugins.items() if isinstance(v, dict)}
