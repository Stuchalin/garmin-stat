"""Эндпоинты ручной синхронизации и её статуса."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends

from ..runtime import Runtime
from .deps import get_runtime

router = APIRouter(prefix="/api/v1", tags=["sync"])


@router.post("/sync")
def trigger_sync(
    background: BackgroundTasks,
    runtime: Runtime = Depends(get_runtime),
) -> dict:
    if runtime.sync_state.running:
        return {"status": "already_running"}
    job_id = uuid.uuid4().hex
    background.add_task(runtime.run_sync)
    return {"status": "started", "job_id": job_id}


@router.get("/sync/status")
def sync_status(runtime: Runtime = Depends(get_runtime)) -> dict:
    state = runtime.sync_state
    return {
        "last_synced_at": state.last_synced_at.isoformat() if state.last_synced_at else None,
        "running": state.running,
        "last_result": state.last_result,
    }
