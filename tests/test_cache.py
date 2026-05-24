"""9.8 — юнит-тесты TTL-кэша аналитики."""
from garmin_stat.analytics.cache import TTLCache


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_cache_hit_within_ttl():
    clock = FakeClock()
    cache = TTLCache(ttl_s=100, time_fn=clock)
    cache.set("k", 42)
    clock.now = 50
    assert cache.get("k") == 42


def test_cache_expires_after_ttl():
    clock = FakeClock()
    cache = TTLCache(ttl_s=100, time_fn=clock)
    cache.set("k", 42)
    clock.now = 150
    assert cache.get("k") is None


def test_invalidate_clears_value():
    cache = TTLCache(ttl_s=100, time_fn=FakeClock())
    cache.set("k", 1)
    cache.invalidate("k")
    assert cache.get("k") is None


def test_invalidate_all():
    cache = TTLCache(ttl_s=100, time_fn=FakeClock())
    cache.set("a", 1)
    cache.set("b", 2)
    cache.invalidate()
    assert cache.get("a") is None and cache.get("b") is None
