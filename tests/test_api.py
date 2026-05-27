"""9.5 — интеграционные тесты REST API через httpx.AsyncClient."""
from datetime import date, datetime, time, timedelta

import httpx
import pytest

from garmin_stat.api.app import create_app
from garmin_stat.config import AppConfig
from garmin_stat.db import Database
from garmin_stat.models import Activity, Recommendation, SleepRecord
from garmin_stat.runtime import Runtime
from tests.conftest import make_activity, make_sleep


@pytest.fixture
def client_app(runtime):
    app = create_app(runtime)
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test"), runtime


async def test_activities_pagination(client_app):
    client, runtime = client_app
    with runtime.db.session() as s:
        for i in range(25):
            s.merge(Activity(**make_activity(i + 1, datetime(2026, 5, 1) + timedelta(hours=i))))
        s.commit()
    async with client:
        r1 = await client.get("/api/v1/stats/activities?page=1")
        r2 = await client.get("/api/v1/stats/activities?page=2")
    assert r1.json()["total"] == 25
    assert len(r1.json()["items"]) == 20
    assert len(r2.json()["items"]) == 5


async def test_sleep_endpoint_has_quality_score(client_app):
    client, runtime = client_app
    with runtime.db.session() as s:
        s.merge(SleepRecord(**make_sleep(date.today() - timedelta(days=1))))
        s.commit()
    async with client:
        r = await client.get("/api/v1/stats/sleep")
    items = r.json()["items"]
    assert items and items[0]["quality_score"] is not None


async def test_recommendations_sorted_by_severity(client_app):
    client, runtime = client_app
    now = datetime.now()
    with runtime.db.session() as s:
        s.add(Recommendation(key="all_good", title="ok", description="", severity="info", created_at=now, metrics={}))
        s.add(Recommendation(key="training_spike", title="spike", description="", severity="alert", created_at=now, metrics={}))
        s.add(Recommendation(key="sleep_deficit", title="sleep", description="", severity="warning", created_at=now, metrics={}))
        s.commit()
    async with client:
        r = await client.get("/api/v1/recommendations")
    severities = [item["severity"] for item in r.json()]
    assert severities == ["alert", "warning", "info"]


async def test_analytics_and_sync_status(client_app):
    client, _ = client_app
    async with client:
        a = await client.get("/api/v1/analytics")
        s = await client.get("/api/v1/sync/status")
    assert "sleep_score" in a.json()
    assert s.json()["running"] is False


async def test_training_form_endpoint_default_empty_series(client_app):
    client, _ = client_app
    async with client:
        response = await client.get("/api/v1/analytics/training-form")

    payload = response.json()
    points = payload["points"]
    assert response.status_code == 200
    assert payload["days"] == 90
    assert len(points) == 90
    assert [p["date"] for p in points] == sorted(p["date"] for p in points)
    assert all(p["daily_load"] == 0 for p in points)
    assert all(p["atl"] == 0 for p in points)
    assert all(p["ctl"] == 0 for p in points)
    assert all(p["tsb"] == 0 for p in points)


async def test_training_form_endpoint_activity_inside_window(client_app):
    client, runtime = client_app
    activity_date = date.today() - timedelta(days=3)
    with runtime.db.session() as s:
        s.merge(Activity(**make_activity(1, datetime.combine(activity_date, time(hour=7)))))
        s.commit()

    async with client:
        response = await client.get("/api/v1/analytics/training-form?days=7")

    payload = response.json()
    activity_point = next(p for p in payload["points"] if p["date"] == activity_date.isoformat())
    assert response.status_code == 200
    assert payload["days"] == 7
    assert len(payload["points"]) == 7
    assert activity_point["daily_load"] > 0
    assert all(p["tsb"] == round(p["ctl"] - p["atl"], 1) for p in payload["points"])


async def test_training_form_endpoint_validates_days(client_app):
    client, _ = client_app
    async with client:
        too_short = await client.get("/api/v1/analytics/training-form?days=5")
        too_long = await client.get("/api/v1/analytics/training-form?days=400")

    assert too_short.status_code == 422
    assert too_long.status_code == 422


async def test_recent_activities_endpoint(client_app):
    client, runtime = client_app
    with runtime.db.session() as s:
        s.merge(Activity(**make_activity(1, datetime.now() - timedelta(days=3))))
        s.merge(Activity(**make_activity(2, datetime.now() - timedelta(days=400))))  # вне окна
        s.commit()
    async with client:
        r = await client.get("/api/v1/stats/activities/recent?days=30")
    ids = [a["id"] for a in r.json()["items"]]
    assert ids == [1]


async def test_api_requires_token_when_set():
    rt = Runtime(
        AppConfig(db_path=":memory:", api_token="secret"),
        db=Database(":memory:"),
        client_factory=lambda: None,
    )
    app = create_app(rt)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r1 = await client.get("/api/v1/sync/status")
        assert r1.status_code == 401
        r2 = await client.get("/api/v1/sync/status", headers={"Authorization": "Bearer secret"})
        assert r2.status_code == 200
        r3 = await client.get("/api/v1/sync/status", headers={"X-API-Token": "secret"})
        assert r3.status_code == 200
