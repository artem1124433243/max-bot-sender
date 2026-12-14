import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import date as date_cls
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from . import storage
from .config import BASE_DIR, get_settings
from .errors import NotFoundError, register_error_handlers
from .integrations.channels_check import verify_channels
from .integrations.max import check_connection, close_bot
from .modules import auth, journal
from .modules.bot_menu import start_bot_menu, stop_bot_menu
from .modules.channels import load_registry
from .modules.content_plan import get_material_for_date, load_plan
from .modules.mailer import notify_plan, notify_publication
from .modules.publications import publish_for_date
from .modules.schedule import next_run_at, run_daily

settings = get_settings()

logging.basicConfig(level=logging.DEBUG if settings.app.debug else logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIST = BASE_DIR.parent / "max" / "dist"

PERIOD_DAYS = {"7d": 7, "30d": 30}

PUBLIC_PATHS = ("/health", "/api/v1/config", "/api/v1/auth/validate")


class ValidatePayload(BaseModel):
    init_data: str = ""


class PlanItemPayload(BaseModel):
    publish_date: str
    title: str
    content: str


async def require_auth(request: Request) -> None:
    path = request.url.path
    if path in PUBLIC_PATHS or not path.startswith("/api/"):
        return
    auth.check_request(request.headers.get("X-Init-Data", ""))


async def daily_job() -> None:
    result = await publish_for_date()
    logger.info("Плановый запуск: %s", result.get("status"))
    await asyncio.to_thread(notify_publication, result)


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init_storage()
    task = None
    if settings.schedule.enabled:
        task = asyncio.create_task(
            run_daily(settings.schedule.hour, settings.schedule.minute, daily_job)
        )
    await start_bot_menu()
    yield
    if task is not None:
        task.cancel()
    await stop_bot_menu()
    await close_bot()


app = FastAPI(
    title=settings.app.name,
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[Depends(require_auth)],
)
app.state.settings = settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/config")
async def config() -> dict:
    return settings.public_dump()


@app.post("/api/v1/auth/validate")
async def auth_validate(payload: ValidatePayload) -> dict:
    return auth.validate_init_data(payload.init_data)


@app.get("/api/v1/dashboard")
async def dashboard() -> dict:
    return journal.dashboard()


@app.get("/api/v1/schedule")
async def schedule() -> dict:
    return {
        "enabled": settings.schedule.enabled,
        "hour": settings.schedule.hour,
        "minute": settings.schedule.minute,
        "timezone": settings.app.timezone,
        "next_run_at": next_run_at(settings.schedule.hour, settings.schedule.minute),
    }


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
    result = load_plan()
    await asyncio.to_thread(notify_plan, result)
    return result


@app.get("/api/v1/plans/current")
async def plans_current(status: Optional[str] = Query(default=None)) -> dict:
    return journal.content_plan(status)


@app.post("/api/v1/plans/items")
async def plans_add_item(payload: PlanItemPayload) -> dict:
    try:
        date_cls.fromisoformat(payload.publish_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Некорректная дата") from exc
    if not payload.title.strip() or not payload.content.strip():
        raise HTTPException(status_code=400, detail="Заполните заголовок и текст")
    plan = storage.get_active_plan()
    if plan is None:
        raise HTTPException(status_code=400, detail="Контент-план не загружен")
    item_id = storage.add_plan_item(
        plan["id"], payload.publish_date, payload.title.strip(), payload.content.strip()
    )
    return {"status": "created", "id": item_id}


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
    return {"items": journal.publications(date, channel_id, status, limit)}


@app.get("/api/v1/publications/export.csv")
async def publications_export(
    date: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
) -> Response:
    content = journal.export_csv(date, status)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="journal.csv"'},
    )


@app.post("/api/v1/publications/run")
async def publications_run(date: Optional[str] = Query(default=None)) -> dict:
    result = await publish_for_date(date_cls.fromisoformat(date) if date else None)
    await asyncio.to_thread(notify_publication, result)
    return result


@app.get("/api/v1/runs")
async def runs(
    limit: int = Query(default=50, ge=1, le=500),
    period: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> dict:
    return {
        "items": journal.runs(
            limit=limit,
            period_days=PERIOD_DAYS.get(period or ""),
            status=None if status in (None, "", "all") else status,
            query=q,
        )
    }


@app.get("/api/v1/runs/{run_id}")
async def run(run_id: int) -> dict:
    data = journal.run_details(run_id)
    if data is None:
        raise NotFoundError(f"Запуск {run_id} не найден")
    return data


if FRONTEND_DIST.exists():

    @app.get("/{full_path:path}")
    async def frontend(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise NotFoundError("Маршрут не найден")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
