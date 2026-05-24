"""Сборка и связывание сервисов приложения из конфигурации."""
from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date, datetime

from .analytics.cache import TTLCache
from .analytics.service import AnalyticsService
from .config import AppConfig
from .db import Database
from .garmin.client import GarminClient
from .garmin.sync import SyncService
from .plugins.bus import EventBus
from .plugins.loader import load_plugins
from .recommendations.service import RecommendationService

logger = logging.getLogger(__name__)


@dataclass
class SyncState:
    last_synced_at: datetime | None = None
    running: bool = False
    last_result: dict | None = None


class Runtime:
    def __init__(
        self,
        config: AppConfig,
        db: Database | None = None,
        client_factory: Callable[[], GarminClient] | None = None,
    ) -> None:
        self.config = config
        self.db = db or Database(config.db_path)
        self.bus = EventBus()
        self.cache = TTLCache()
        self.analytics = AnalyticsService(self.db.session, self.cache)
        self.recommendations = RecommendationService(self.db.session, self.analytics, self.bus)
        self.sync_state = SyncState()
        self._client_factory = client_factory
        self.plugins: list = []
        # Сериализует синхронизацию+пересчёт: исключает гонку конкурентных запусков
        # (планировщик + ручной POST /sync) и связанный с ней race в дедупликации.
        self._sync_lock = threading.Lock()

    def load_plugins(self) -> None:
        self.plugins = load_plugins(self.bus, self.db.session, self.config.plugin_config)

    def build_sync_service(self) -> SyncService:
        factory = self._client_factory or (lambda: GarminClient.from_tokens())
        return SyncService(factory(), self.db.session, self.config.garmin_history_days)

    def run_sync(
        self,
        start: date | None = None,
        end: date | None = None,
        incremental: bool = True,
    ) -> dict:
        """Выполнить синхронизацию + пересчёт рекомендаций/аномалий. Не бросает."""
        if not self._sync_lock.acquire(blocking=False):
            logger.info("Синхронизация уже выполняется — параллельный запуск пропущен")
            return {"ok": False, "error": "sync_already_running"}
        self.sync_state.running = True
        try:
            result = self.build_sync_service().sync(start, end, incremental)
            self.sync_state.last_result = asdict(result)
            # Downstream-пересчёт только при успешной синхронизации — иначе
            # рекомендации/аномалии строились бы на устаревших/частичных данных.
            if not result.ok:
                logger.warning("Синхронизация неуспешна, downstream пропущен: %s", result.error)
                return self.sync_state.last_result
            self.analytics.invalidate()
            try:
                self.recommendations.generate()
                self.recommendations.detect_and_record_anomalies()
            except Exception:  # noqa: BLE001
                logger.exception("Пересчёт рекомендаций после синхронизации упал")
            self.sync_state.last_synced_at = datetime.now()
            return self.sync_state.last_result
        except Exception as exc:  # noqa: BLE001
            logger.exception("run_sync упал")
            self.sync_state.last_result = {"ok": False, "error": str(exc)}
            return self.sync_state.last_result
        finally:
            self.sync_state.running = False
            self._sync_lock.release()
