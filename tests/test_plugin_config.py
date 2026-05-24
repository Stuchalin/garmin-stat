"""9.15 — тесты загрузки конфига плагина."""
from garmin_stat.config import AppConfig


def test_plugin_config_present():
    cfg = AppConfig(plugins={"foo": {"a": 1}})
    assert cfg.plugin_config("foo") == {"a": 1}


def test_plugin_config_missing_returns_empty():
    cfg = AppConfig(plugins={"foo": {"a": 1}})
    assert cfg.plugin_config("missing") == {}


def test_load_plugin_config_from_toml(tmp_path, monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text("[plugins.foo]\na = 1\nb = \"x\"\n", encoding="utf-8")
    cfg = AppConfig.load(env_file=None, config_file=str(cfg_file))
    assert cfg.plugin_config("foo") == {"a": 1, "b": "x"}


def test_notifications_seeded_from_env(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token123")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "chat456")
    cfg = AppConfig.load(env_file=None)
    notif = cfg.plugin_config("notifications")
    assert notif["bot_token"] == "token123"
    assert notif["chat_id"] == "chat456"
