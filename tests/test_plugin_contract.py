"""9.14 — тесты контракта интерфейса плагина."""
from garmin_stat.plugins import loader
from garmin_stat.plugins.base import GarminStatPlugin, PluginContext, PluginEvent
from garmin_stat.plugins.bus import EventBus


class RecordingPlugin(GarminStatPlugin):
    name = "rec"

    def __init__(self):
        self.started_ctx: PluginContext | None = None
        self.events: list[PluginEvent] = []

    def on_startup(self, context: PluginContext) -> None:
        self.started_ctx = context

    def on_event(self, event: PluginEvent) -> None:
        self.events.append(event)


def test_on_startup_receives_context(monkeypatch, db):
    plugin = RecordingPlugin()
    monkeypatch.setattr(loader, "discover_plugins", lambda: [plugin])
    bus = EventBus()

    loader.load_plugins(bus, db.session, lambda name: {"k": "v"})

    assert isinstance(plugin.started_ctx, PluginContext)
    assert plugin.started_ctx.config == {"k": "v"}
    # Плагину передаётся ФАБРИКА сессий, а не долгоживущая shared-сессия.
    factory = plugin.started_ctx.session_factory
    assert callable(factory)


def test_session_factory_returns_fresh_independent_sessions(monkeypatch, db):
    plugin = RecordingPlugin()
    monkeypatch.setattr(loader, "discover_plugins", lambda: [plugin])
    loader.load_plugins(EventBus(), db.session, lambda name: {})

    factory = plugin.started_ctx.session_factory
    s1 = factory()
    s2 = factory()
    try:
        # каждый вызов даёт НОВЫЙ независимый объект сессии (не один shared long-lived)
        assert s1 is not s2
        from sqlalchemy.orm import Session

        assert isinstance(s1, Session) and isinstance(s2, Session)
    finally:
        s1.close()
        s2.close()


def test_on_event_called_on_anomaly(monkeypatch, db):
    plugin = RecordingPlugin()
    monkeypatch.setattr(loader, "discover_plugins", lambda: [plugin])
    bus = EventBus()
    loader.load_plugins(bus, db.session, lambda name: {})

    bus.publish(PluginEvent("anomaly_detected", {"metric": "resting_hr"}))

    assert len(plugin.events) == 1
    assert plugin.events[0].name == "anomaly_detected"
