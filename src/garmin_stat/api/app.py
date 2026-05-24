"""Фабрика FastAPI-приложения: роутеры API + отдача статики фронтенда."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from ..runtime import Runtime
from . import analytics, recommendations, stats, sync

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def _extract_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.headers.get("x-api-token")


def create_app(runtime: Runtime) -> FastAPI:
    app = FastAPI(title="garmin-stat", version="0.1.0")
    app.state.runtime = runtime

    token = runtime.config.api_token
    if token:
        # Защита /api/* при заданном токене (обязателен при внешнем bind):
        # без него health-данные и запуск синхронизации были бы открыты.
        @app.middleware("http")
        async def _auth(request: Request, call_next):
            if request.url.path.startswith("/api/") and _extract_token(request) != token:
                return JSONResponse({"detail": "unauthorized"}, status_code=401)
            return await call_next(request)

    app.include_router(stats.router)
    app.include_router(analytics.router)
    app.include_router(recommendations.router)
    app.include_router(sync.router)

    # Скомпилированный фронтенд (Vite build) отдаётся из корня, если собран.
    if FRONTEND_DIST.exists():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")

    return app
