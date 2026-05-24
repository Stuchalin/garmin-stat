"""Доступ к Garmin Connect и синхронизация данных."""
from .client import GarminClient, normalize_activity, normalize_sleep
from .sync import SyncResult, SyncService

__all__ = [
    "GarminClient",
    "normalize_activity",
    "normalize_sleep",
    "SyncService",
    "SyncResult",
]
