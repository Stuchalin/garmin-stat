"""9.13 — тесты обнаружения плагинов через entry points."""
from garmin_stat.plugins import loader
from garmin_stat.plugins.base import GarminStatPlugin, PluginEvent


class GoodPlugin(GarminStatPlugin):
    name = "good"

    def on_event(self, event: PluginEvent) -> None:
        pass


class FakeEP:
    def __init__(self, name, loader_fn):
        self.name = name
        self._loader = loader_fn

    def load(self):
        return self._loader()


def test_plugin_discovered(monkeypatch):
    monkeypatch.setattr(loader, "entry_points", lambda group=None: [FakeEP("good", lambda: GoodPlugin)])
    plugins = loader.discover_plugins()
    assert [p.name for p in plugins] == ["good"]


def test_no_plugins(monkeypatch):
    monkeypatch.setattr(loader, "entry_points", lambda group=None: [])
    assert loader.discover_plugins() == []


def test_load_failure_isolated(monkeypatch):
    def boom():
        raise RuntimeError("сломанный плагин")

    monkeypatch.setattr(
        loader,
        "entry_points",
        lambda group=None: [FakeEP("bad", boom), FakeEP("good", lambda: GoodPlugin)],
    )
    plugins = loader.discover_plugins()
    assert [p.name for p in plugins] == ["good"]


def test_builtin_notifications_registered():
    # без патча: встроенный плагин уведомлений зарегистрирован через entry point
    names = [p.name for p in loader.discover_plugins()]
    assert "notifications" in names
