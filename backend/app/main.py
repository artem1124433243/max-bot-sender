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
from .modules import auth, geo, journal, notifier
from .modules.bot_menu import start_bot_menu, stop_bot_menu
from .modules.channels import (
    add_channel,
    delete_channel,
    edit_channel,
    load_registry,
    toggle_channel,
)
from .modules.content_plan import decode_item, get_material_for_date, load_plan, parse_channel_ids
from .modules.mailer import notify_plan, notify_publication
from .modules.publications import publish_for_date
from .modules.schedule import next_run_at, run_daily
from .modules.uploads import image_path, save_image

settings = get_settings()

logging.basicConfig(level=logging.DEBUG if settings.app.debug else logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIST = BASE_DIR.parent / "max" / "dist"

PERIOD_DAYS = {"7d": 7, "30d": 30}

PUBLIC_PATHS = (
    "/health",
    "/api/v1/config",
    "/api/v1/auth/validate",
    "/api/v1/auth/login",
    "/api/v1/auth/login/status",
)


class ValidatePayload(BaseModel):
    init_data: str = ""


class LoginPayload(BaseModel):
    token: str = ""
    init_data: str = ""


class PlanItemPayload(BaseModel):
    publish_date: str
    title: str
    content: str
    channel_ids: Optional[list] = None
    image: Optional[str] = None
    image_name: str = ""


class PlanItemUpdatePayload(BaseModel):
    publish_date: str
    title: str
    content: str
    channel_ids: Optional[list] = None
    image: Optional[str] = None
    image_name: Optional[str] = None


class ImagePayload(BaseModel):
    data: str
    filename: str = ""


class ChannelPayload(BaseModel):
    title: str
    max_chat_id: str
    organization: str = ""
    curator_email: str = ""
    is_active: Optional[int] = None


class UserPayload(BaseModel):
    identifier: str = ""
    first_name: str = ""
    role: str = "user"
    has_access: bool = True


class RolePayload(BaseModel):
    role: str = "user"


class AccessPayload(BaseModel):
    has_access: bool = True


async def require_auth(request: Request) -> None:
    path = request.url.path
    if path in PUBLIC_PATHS or not path.startswith("/api/"):
        return
    auth.request_user(request)


async def require_admin(request: Request) -> dict:
    return auth.require_admin(request)


async def require_chief(request: Request) -> dict:
    return auth.require_chief(request)


async def daily_job() -> None:
    owners = storage.list_users()
    for user in owners:
        if not user.get("has_access"):
            continue
        result = await publish_for_date(user["id"])
        logger.info("Плановый запуск owner=%s: %s", user["id"], result.get("status"))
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
    version="0.2.0",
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


@app.api_route("/health", methods=["GET", "HEAD"])
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/config")
async def config() -> dict:
    return settings.public_dump()


@app.post("/api/v1/auth/validate")
async def auth_validate(payload: ValidatePayload) -> dict:
    return auth.validate_init_data(payload.init_data)


@app.post("/api/v1/auth/login")
async def auth_login(payload: LoginPayload, request: Request) -> dict:
    if payload.init_data and not payload.token:
        return auth.login_init_data(payload.init_data)
    token = (payload.token or "").strip()
    user = storage.get_user_by_token(token)
    if user is None or not user.get("has_access"):
        raise auth.AuthError("Неверный токен или доступ не выдан")
    ip = geo.client_ip(
        request.headers, request.client.host if request.client else ""
    )
    info = await asyncio.to_thread(geo.describe, ip)
    login_request = await asyncio.to_thread(
        storage.create_login_request, user["id"], user.get("user_id"), info["ip_mask"], info["city"]
    )
    if settings.app.max_confirmation:
        sent = await notifier.send_login_confirmation(
            user, login_request["request_id"], info["ip_mask"], info["city"]
        )
        if not sent["ok"]:
            if sent.get("message", "").startswith("Аккаунт MAX не привязан"):
                raise HTTPException(status_code=409, detail=sent["message"])
            raise HTTPException(
                status_code=502,
                detail="Не удалось отправить подтверждение в MAX. Откройте бота и повторите вход.",
            )
    else:
        storage.resolve_login_request(login_request["request_id"], "confirmed")
        login_request = storage.get_login_request(login_request["request_id"])
        return {
            "status": "confirmed",
            "user": auth.profile(user),
            "ip_mask": info["ip_mask"],
            "city": info["city"],
        }
    return {
        "status": "pending",
        "request_id": login_request["request_id"],
        "ip_mask": info["ip_mask"],
        "city": info["city"],
        "expires_in": 300,
    }


@app.get("/api/v1/auth/login/status")
async def auth_login_status(request_id: str) -> dict:
    login_request = storage.get_login_request(request_id)
    if login_request is None:
        raise NotFoundError("Запрос входа не найден")
    status = login_request["status"]
    if status == "pending":
        return {"status": "pending"}
    if status == "confirmed":
        user = storage.get_user_by_id(login_request["record_id"])
        if user is None or not user.get("has_access"):
            return {"status": "rejected", "message": "Доступ отозван"}
        return {"status": "confirmed", "user": auth.profile(user)}
    if status == "rejected":
        raise auth.ForbiddenError("Вход отклонён в MAX")
    raise HTTPException(status_code=410, detail="Время подтверждения входа истекло")


@app.get("/api/v1/auth/me")
async def auth_me(request: Request) -> dict:
    return {"user": auth.profile(auth.request_user(request))}


@app.get("/api/v1/dashboard")
async def dashboard(request: Request) -> dict:
    user = auth.request_user(request)
    return journal.dashboard(user["id"])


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
    return {"items": storage.list_channels(active_only=False)}


@app.post("/api/v1/channels")
async def channels_add(payload: ChannelPayload, _: dict = Depends(require_admin)) -> dict:
    return add_channel(payload.model_dump())


@app.put("/api/v1/channels/{channel_id}")
async def channels_edit(
    channel_id: int, payload: ChannelPayload, _: dict = Depends(require_admin)
) -> dict:
    return edit_channel(channel_id, payload.model_dump(exclude_none=True))


@app.post("/api/v1/channels/{channel_id}/toggle")
async def channels_toggle(
    channel_id: int, payload: AccessPayload, _: dict = Depends(require_admin)
) -> dict:
    return toggle_channel(channel_id, payload.has_access)


@app.delete("/api/v1/channels/{channel_id}")
async def channels_delete(channel_id: int, _: dict = Depends(require_admin)) -> dict:
    return delete_channel(channel_id)


@app.post("/api/v1/channels/load")
async def channels_load(_: dict = Depends(require_admin)) -> dict:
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
async def plans(request: Request) -> dict:
    user = auth.request_user(request)
    return {"items": storage.list_content_plans(user["id"])}


@app.post("/api/v1/plans/load")
async def plans_load(request: Request) -> dict:
    user = auth.request_user(request)
    result = load_plan(user["id"])
    await asyncio.to_thread(notify_plan, result)
    return result


@app.get("/api/v1/plans/current")
async def plans_current(request: Request, status: Optional[str] = Query(default=None)) -> dict:
    user = auth.request_user(request)
    return journal.content_plan(user["id"], status)


@app.post("/api/v1/plans/items")
async def plans_add_item(payload: PlanItemPayload, request: Request) -> dict:
    user = auth.request_user(request)
    try:
        date_cls.fromisoformat(payload.publish_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Некорректная дата") from exc
    if not payload.title.strip() or not payload.content.strip():
        raise HTTPException(status_code=400, detail="Заполните заголовок и текст")

    channel_ids = parse_channel_ids(payload.channel_ids)
    image_name = ""
    if payload.image:
        saved = save_image(payload.image, payload.image_name)
        if saved is None:
            raise HTTPException(status_code=400, detail="Некорректное изображение")
        image_name = saved["name"]

    period = payload.publish_date
    plan_id = storage.ensure_plan(user["id"], period, period)
    try:
        item_id = storage.add_plan_item(
            user["id"],
            plan_id,
            payload.publish_date,
            payload.title.strip(),
            payload.content.strip(),
            channel_ids,
            image_name,
            payload.image_name,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=409, detail="Материал на эту дату с таким заголовком уже есть"
        ) from exc
    return {"status": "created", "id": item_id}


@app.put("/api/v1/plans/items/{item_id}")
async def plans_update_item(item_id: int, payload: PlanItemUpdatePayload, request: Request) -> dict:
    user = auth.request_user(request)
    try:
        date_cls.fromisoformat(payload.publish_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Некорректная дата") from exc
    if not payload.title.strip() or not payload.content.strip():
        raise HTTPException(status_code=400, detail="Заполните заголовок и текст")
    current = storage.get_plan_item(user["id"], item_id)
    if current is None:
        raise NotFoundError("Материал не найден")

    image_name = None
    new_image_name = None
    if payload.image is not None:
        if payload.image.startswith("data:"):
            saved = save_image(payload.image, payload.image_name or "")
            if saved is None:
                raise HTTPException(status_code=400, detail="Некорректное изображение")
            image_name = saved["name"]
            new_image_name = saved["original_name"]
        elif payload.image == "":
            image_name = ""
            new_image_name = ""
    elif payload.image_name is not None:
        new_image_name = payload.image_name
        if payload.image_name == "":
            image_name = ""

    channel_ids = parse_channel_ids(payload.channel_ids)
    try:
        item = storage.update_plan_item(
            user["id"],
            item_id,
            payload.publish_date,
            payload.title.strip(),
            payload.content.strip(),
            channel_ids,
            image_name,
            new_image_name,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=409, detail="Материал на эту дату с таким заголовком уже есть"
        ) from exc
    return {"status": "updated", "item": decode_item(item) if item else None}


@app.delete("/api/v1/plans/items/{item_id}")
async def plans_delete_item(item_id: int, request: Request) -> dict:
    user = auth.request_user(request)
    if not storage.delete_plan_item(user["id"], item_id):
        raise NotFoundError("Материал не найден")
    return {"status": "deleted"}


@app.post("/api/v1/uploads/image")
async def upload_image(payload: ImagePayload, request: Request) -> dict:
    auth.request_user(request)
    saved = save_image(payload.data, payload.filename)
    if saved is None:
        raise HTTPException(status_code=400, detail="Некорректное изображение")
    return {"status": "saved", "image": saved["name"], "image_name": saved["original_name"]}


@app.get("/api/v1/uploads/{name}")
async def uploaded_image(name: str) -> FileResponse:
    path = image_path(name)
    if path is None:
        raise NotFoundError("Изображение не найдено")
    return FileResponse(path)


@app.get("/api/v1/plans/material")
async def plans_material(
    request: Request,
    date: Optional[str] = Query(default=None),
    item_id: Optional[int] = Query(default=None),
) -> dict:
    user = auth.request_user(request)
    return get_material_for_date(
        user["id"], date_cls.fromisoformat(date) if date else None, item_id=item_id
    )


@app.get("/api/v1/publications")
async def publications(
    request: Request,
    date: Optional[str] = Query(default=None),
    channel_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
) -> dict:
    user = auth.request_user(request)
    return {"items": journal.publications(user["id"], date, channel_id, status, limit)}


@app.get("/api/v1/publications/export.csv")
async def publications_export(
    request: Request,
    date: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
) -> Response:
    user = auth.request_user(request)
    content = journal.export_csv(user["id"], date, status)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="journal.csv"'},
    )


@app.post("/api/v1/publications/run")
async def publications_run(
    request: Request,
    date: Optional[str] = Query(default=None),
    channel_ids: Optional[str] = Query(default=None),
    item_id: Optional[int] = Query(default=None),
) -> dict:
    user = auth.request_user(request)
    result = await publish_for_date(
        user["id"],
        date_cls.fromisoformat(date) if date else None,
        channel_ids=parse_channel_ids(channel_ids),
        item_id=item_id,
    )
    await asyncio.to_thread(notify_publication, result)
    return result


@app.post("/api/v1/plans/items/{item_id}/run")
async def plan_item_run(item_id: int, request: Request) -> dict:
    user = auth.request_user(request)
    item = storage.get_plan_item(user["id"], item_id)
    if item is None:
        raise NotFoundError("Материал не найден")
    decode_item(item)
    current = storage.get_plan_item(user["id"], item_id)
    channel_ids = current.get("channel_ids")
    result = await publish_for_date(
        user["id"],
        date_cls.fromisoformat(item["publish_date"]),
        channel_ids=parse_channel_ids(channel_ids) if channel_ids else [],
        item_id=item_id,
    )
    await asyncio.to_thread(notify_publication, result)
    return result


@app.get("/api/v1/runs")
async def runs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
    period: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
) -> dict:
    user = auth.request_user(request)
    return {
        "items": journal.runs(
            user["id"],
            limit=limit,
            period_days=PERIOD_DAYS.get(period or ""),
            status=None if status in (None, "", "all") else status,
            query=q,
        )
    }


@app.get("/api/v1/runs/{run_id}")
async def run(run_id: int, request: Request) -> dict:
    user = auth.request_user(request)
    data = journal.run_details(user["id"], run_id)
    if data is None:
        raise NotFoundError(f"Запуск {run_id} не найден")
    return data


@app.get("/api/v1/admin/users")
async def admin_users(_: dict = Depends(require_admin)) -> dict:
    items = []
    for user in storage.list_users():
        item = auth.profile(user, include_token=False)
        items.append(item)
    return {"items": items}


@app.post("/api/v1/admin/users")
async def admin_add_user(payload: UserPayload, admin: dict = Depends(require_admin)) -> dict:
    if payload.role == "admin" and not storage.is_chief(admin):
        raise HTTPException(status_code=403, detail="Назначать администраторов может только главный администратор")
    user = storage.add_user_placeholder(payload.identifier, payload.first_name)
    if user is None:
        raise HTTPException(status_code=400, detail="Укажите телефон или ID пользователя MAX")
    was_existing = bool(user.get("has_access"))
    if payload.role == "admin" and not storage.is_admin(user):
        user = storage.set_role(user["id"], "admin") or user
    if payload.has_access and not was_existing:
        user = storage.grant_access(user["id"]) or user
    if user and user.get("user_id"):
        if payload.role == "admin":
            await notifier.notify_admin_added(user)
        elif payload.has_access:
            await notifier.notify_access_granted(user)
    return {"status": "created", "item": auth.profile(user, include_token=False)}


@app.post("/api/v1/admin/users/{record_id}/access")
async def admin_set_access(
    record_id: int, payload: AccessPayload, admin: dict = Depends(require_admin)
) -> dict:
    target = storage.get_user_by_id(record_id)
    if target is None:
        raise NotFoundError("Пользователь не найден")
    if storage.is_chief(target) and not payload.has_access:
        raise HTTPException(status_code=400, detail="Нельзя отозвать доступ у главного администратора")
    if storage.is_admin(target) and not storage.is_chief(admin):
        raise HTTPException(status_code=403, detail="Отозвать доступ администратору может только главный администратор")
    user = storage.grant_access(record_id) if payload.has_access else storage.revoke_access(record_id)
    if user and user.get("user_id"):
        if payload.has_access:
            await notifier.notify_access_granted(user)
        else:
            await notifier.notify_access_revoked(user)
    return {"status": "updated", "item": auth.profile(user, include_token=False) if user else None}


@app.post("/api/v1/admin/users/{record_id}/role")
async def admin_set_role(
    record_id: int, payload: RolePayload, admin: dict = Depends(require_admin)
) -> dict:
    target = storage.get_user_by_id(record_id)
    if target is None:
        raise NotFoundError("Пользователь не найден")
    if storage.is_chief(target):
        raise HTTPException(status_code=400, detail="Нельзя изменить роль главного администратора")
    if payload.role not in ("admin", "user"):
        raise HTTPException(status_code=400, detail="Недопустимая роль")
    if not storage.is_chief(admin) and payload.role == "admin":
        raise HTTPException(status_code=403, detail="Назначать администраторов может только главный администратор")
    was_admin = storage.is_admin(target)
    user = storage.set_role(record_id, payload.role)
    if user and user.get("user_id"):
        if payload.role == "admin" and not was_admin:
            await notifier.notify_admin_added(user)
        elif payload.role == "user" and was_admin:
            await notifier.notify_admin_removed(user)
    return {"status": "updated", "item": auth.profile(user, include_token=False) if user else None}


@app.delete("/api/v1/admin/users/{record_id}")
async def admin_delete_user(record_id: int, admin: dict = Depends(require_admin)) -> dict:
    target = storage.get_user_by_id(record_id)
    if target is None:
        raise NotFoundError("Пользователь не найден")
    if storage.is_chief(target):
        raise HTTPException(status_code=400, detail="Нельзя удалить главного администратора")
    if storage.is_admin(target) and not storage.is_chief(admin):
        raise HTTPException(status_code=403, detail="Удалить администратора может только главный администратор")
    storage.delete_user(record_id)
    if target.get("user_id"):
        await notifier.notify_user_deleted(target)
    return {"status": "deleted"}


if FRONTEND_DIST.exists():

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
    async def frontend(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise NotFoundError("Маршрут не найден")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
