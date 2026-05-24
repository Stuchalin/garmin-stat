"""9.16 — тесты встроенного Telegram-плагина."""
from garmin_stat.plugins.base import PluginContext, PluginEvent
from garmin_stat.plugins.notifications.channel import NotificationChannel
from garmin_stat.plugins.notifications.plugin import NotificationPlugin
from garmin_stat.plugins.notifications.telegram import TelegramChannel


class FakeChannel(NotificationChannel):
    def __init__(self, configured=True):
        self._configured = configured
        self.sent: list[tuple[str, str]] = []

    def is_configured(self) -> bool:
        return self._configured

    def send(self, title: str, body: str) -> None:
        self.sent.append((title, body))


def _plugin(channel):
    p = NotificationPlugin(channel=channel)
    p.on_startup(PluginContext(session_factory=None, config={}))
    return p


def test_send_on_alert_recommendation():
    ch = FakeChannel()
    p = _plugin(ch)
    p.on_event(PluginEvent("recommendation_generated", {"severity": "alert", "title": "T", "description": "D"}))
    assert ch.sent == [("T", "D")]


def test_send_on_anomaly():
    ch = FakeChannel()
    p = _plugin(ch)
    p.on_event(PluginEvent("anomaly_detected", {"metric": "resting_hr", "value": 80, "z_score": 3.0, "mean": 55}))
    assert len(ch.sent) == 1
    assert "resting_hr" in ch.sent[0][0]


def test_no_send_on_warning_recommendation():
    ch = FakeChannel()
    p = _plugin(ch)
    p.on_event(PluginEvent("recommendation_generated", {"severity": "warning", "title": "T", "description": "D"}))
    assert ch.sent == []


def test_no_op_when_not_configured():
    ch = FakeChannel(configured=False)
    p = _plugin(ch)
    p.on_event(PluginEvent("anomaly_detected", {"metric": "resting_hr"}))
    assert ch.sent == []


def test_telegram_channel_posts(monkeypatch):
    calls = {}

    class Resp:
        def raise_for_status(self):
            calls["status_checked"] = True

    def fake_post(url, json, timeout):
        calls["url"] = url
        calls["json"] = json
        return Resp()

    monkeypatch.setattr("garmin_stat.plugins.notifications.telegram.requests.post", fake_post)
    ch = TelegramChannel("token123", "chat456")
    assert ch.is_configured()
    ch.send("Заголовок", "Тело")
    assert "token123" in calls["url"]
    assert calls["json"]["chat_id"] == "chat456"
    assert calls["status_checked"]


def test_telegram_not_configured_without_credentials():
    assert TelegramChannel(None, None).is_configured() is False
