import logging
from contextlib import asynccontextmanager
from datetime import date as date_cls
from typing import Optional

from fastapi import FastAPI, Query

from . import storage
from .config import get_settings
from .errors import NotFoundError, register_error_handlers
from .integrations.channels_check import verify_channels
from .integrations.max import check_connection, close_bot
from .modules.channels import load_registry
from .modules.content_plan import get_material_for_date, load_plan
from .modules.publications import publish_for_date

settings = get_settings()

logging.basicConfig(level=logging.DEBUG if settings.app.debug else logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init_storage()
    yield
    await close_bot()


app = FastAPI(title=settings.app.name, version="0.1.0", lifespan=lifespan)
app.state.settings = settings
register_error_handlers(app)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/config")
async def config() -> dict:
    return settings.public_dump()


@app.get("/api/v1/channels")
async def channels() -> dict:
    return {"items": storage.list_channels()}


@app.post("/api/v1/channels/load")
async def channels_load() -> dict:
    return load_registry()


@app.post("/api/v1/channels/verify")
async def channels_verify() -> dict:
    channels = storage.list_channels(active_only=True)
    if not channels:
        return {"status": "empty", "message": "В реестре нет активных каналов", "results": []}

    results = await verify_channels(channels)
    ok = sum(1 for r in results if r["status"] == "ok")
    return {
        "status": "checked" if ok == len(results) else "partial",
        "checked": len(results),
        "ok": ok,
        "results": results,
    }


@app.get("/api/v1/max-api/status")
async def max_api_status() -> dict:
    return await check_connection()


@app.get("/api/v1/plans")
async def plans() -> dict:
    return {"items": storage.list_content_plans()}


@app.post("/api/v1/plans/load")
async def plans_load() -> dict:
    return load_plan()


@app.get("/api/v1/plans/material")
async def plans_material(date: Optional[str] = Query(default=None)) -> dict:
    return get_material_for_date(date_cls.fromisoformat(date) if date else None)


@app.get("/api/v1/publications")
async def publications(
    date: Optional[str] = Query(default=None),
    channel_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
) -> dict:
    return {
        "items": storage.list_publications(
            publish_date=date,
            channel_id=channel_id,
            status=status,
            limit=limit,
        )
    }


@app.post("/api/v1/publications/run")
async def publications_run(date: Optional[str] = Query(default=None)) -> dict:
    return await publish_for_date(date_cls.fromisoformat(date) if date else None)


@app.get("/api/v1/runs")
async def runs(limit: int = Query(default=50, ge=1, le=500)) -> dict:
    return {"items": storage.list_runs(limit=limit)}


@app.get("/api/v1/runs/{run_id}")
async def run(run_id: int) -> dict:
    data = storage.get_run(run_id)
    if data is None:
        raise NotFoundError(f"Запуск {run_id} не найден")
    data["results"] = storage.list_run_results(run_id)
    return data
