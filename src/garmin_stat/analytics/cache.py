"""Простой TTL-кэш в памяти с инвалидацией. Источник времени внедряется для тестов."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

DEFAULT_TTL_S = 15 * 60


class TTLCache:
    def __init__(self, ttl_s: float = DEFAULT_TTL_S, time_fn: Callable[[], float] = time.monotonic) -> None:
        self.ttl_s = ttl_s
        self._time = time_fn
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if self._time() >= expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (self._time() + self.ttl_s, value)

    def invalidate(self, key: str | None = None) -> None:
        """Сбросить ключ или весь кэш (при записи новых данных синхронизацией)."""
        if key is None:
            self._store.clear()
        else:
            self._store.pop(key, None)
