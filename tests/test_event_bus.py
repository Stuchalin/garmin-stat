"""9.6 — юнит-тесты шины событий плагинов."""
from garmin_stat.plugins.base import PluginEvent
from garmin_stat.plugins.bus import EventBus


def test_publish_delivers_to_subscribers():
    bus = EventBus()
    received = []
    bus.subscribe("evt", lambda e: received.append(e.payload))
    bus.publish(PluginEvent("evt", {"x": 1}))
    assert received == [{"x": 1}]


def test_no_subscribers_is_noop():
    EventBus().publish(PluginEvent("nobody", {}))  # не должно бросать


def test_handler_exception_isolation():
    bus = EventBus()
    calls = []

    def bad(_e):
        raise RuntimeError("boom")

    def good(_e):
        calls.append("ok")

    bus.subscribe("evt", bad)
    bus.subscribe("evt", good)
    bus.publish(PluginEvent("evt", {}))  # исключение в bad не мешает good

    assert calls == ["ok"]
