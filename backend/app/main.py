import asyncio
import logging
import re
from contextlib import asynccontextmanager
from datetime import date as date_cls, datetime
from zoneinfo import ZoneInfo
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from . import storage
from .config import BASE_DIR, get_settings
from .db import normalize_phone
from .errors import NotFoundError, register_error_handlers
from .integrations.channels_check import verify_channels
from .integrations.max import check_connection, close_bot
from .modules import auth, geo, journal, notifier
from .modules.bot_menu import start_bot_menu, stop_bot_menu
from .modules.channels import (
    add_channel,
    channel_ids_exist,
    delete_channel,
    edit_channel,
    load_registry,
    promote_discovered,
    toggle_channel,
)
from .modules.content_plan import decode_item, get_material_for_date, load_plan, parse_channel_ids, parse_publish_value
# from .modules.mailer import notify_plan, notify_publication
from .modules.publications import publish_for_date
from .modules.schedule import next_run_at, run_daily, run_due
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
    max_chat_id: str = ""
    link: str = ""
    organization: str = ""
    curator_email: str = ""
    is_active: Optional[int] = None


class CuratorPayload(BaseModel):
    first_name: str
    email: Optional[str] = None
    channel_ids: list[int] = []
    max_contact: Optional[str] = None


class AccessPayload(BaseModel):
    has_access: bool = True


def _drop_temp_holder(holder: Optional[dict], record_id: Optional[int]) -> Optional[dict]:
    if holder is None or holder["id"] == record_id:
        return None
    if (
        holder.get("role") == "curator"
        and not holder.get("has_access")
        and not storage.is_managed_curator(holder)
    ):
        storage.delete_user(holder["id"])
        return None
    return holder


def _curator_fields(payload: CuratorPayload, record_id: Optional[int] = None) -> tuple:
    first_name = payload.first_name.strip()
    if not first_name:
        raise HTTPException(status_code=400, detail="Укажите имя куратора")
    existing = storage.get_user_by_id(record_id) if record_id is not None else None
    if payload.email is None:
        email = (existing.get("email") or "") if existing else ""
    else:
        email = payload.email
    email = email.strip().lower()
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(status_code=400, detail="Укажите корректную почту куратора")
    if email:
        duplicate = storage.get_user_by_email(email)
        if duplicate is not None and duplicate["id"] != record_id:
            raise HTTPException(status_code=400, detail="Куратор с такой почтой уже существует")
    channel_ids = sorted(set(int(value) for value in payload.channel_ids))
    if not channel_ids_exist(channel_ids):
        raise HTTPException(status_code=400, detail="Канал не найден")
    phone = ""
    max_user_id = None
    if payload.max_contact is not None:
        contact = payload.max_contact.strip()
        if contact:
            digits = re.sub(r"\D", "", contact)
            if not digits:
                raise HTTPException(status_code=400, detail="Укажите телефон или ID пользователя MAX")
            if (
                contact.startswith("+")
                or (len(digits) == 11 and digits[0] in "78")
                or (len(digits) == 10 and digits[0] == "9")
            ):
                phone = normalize_phone(digits)
                holder = _drop_temp_holder(storage.get_user_by_phone(phone), record_id)
                if holder is not None:
                    raise HTTPException(status_code=400, detail="Этот телефон MAX уже привязан к другому пользователю")
                max_user_id = existing.get("user_id") if existing else None
            else:
                max_user_id = int(digits)
                holder = _drop_temp_holder(storage.get_user(max_user_id), record_id)
                if holder is not None:
                    raise HTTPException(status_code=400, detail="Этот ID MAX уже привязан к другому пользователю")
                phone = (existing.get("phone") or "") if existing else ""
    elif existing:
        phone = existing.get("phone") or ""
        max_user_id = existing.get("user_id")
    return first_name, email, channel_ids, phone, max_user_id


async def require_auth(request: Request) -> None:
    path = request.url.path
    if path in PUBLIC_PATHS or not path.startswith("/api/"):
        return
    auth.request_user(request)


async def require_admin(request: Request) -> dict:
    return auth.require_admin(request)


async def require_chief(request: Request) -> dict:
    return auth.require_chief(request)


_due_lock = asyncio.Lock()


async def due_job() -> None:
    if _due_lock.locked():
        return
    async with _due_lock:
        await _due_job()


async def _due_job() -> None:
    owners = storage.list_users()
    now = datetime.now(ZoneInfo(settings.app.timezone))
    today = now.date().isoformat()
    default_time = f"{settings.schedule.hour:02d}:{settings.schedule.minute:02d}"
    for user in owners:
        if not user.get("has_access"):
            continue
        if not storage.list_channels_for_owner(user["id"], active_only=True):
            continue
        for item in storage.list_due_plan_items(
            user["id"], today, now.strftime("%H:%M"), default_time
        ):
            result = await publish_for_date(user["id"], item_id=item["id"])
            logger.info(
                "Плановая публикация owner=%s item=%s: %s",
                user["id"],
                item["id"],
                result.get("status"),
            )
            # if result.get("status") not in ("no_material",):
            #     await asyncio.to_thread(notify_publication, result)


async def daily_job() -> None:
    owners = storage.list_users()
    for user in owners:
        if not user.get("has_access"):
            continue
        result = await publish_for_date(user["id"])
        logger.info("Плановый запуск owner=%s: %s", user["id"], result.get("status"))
        # await asyncio.to_thread(notify_publication, result)


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init_storage()
    task = None
    if settings.schedule.enabled:
        task = asyncio.create_task(run_due(due_job))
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
async def channels(request: Request) -> dict:
    user = auth.request_user(request)
    return {"items": storage.list_channels_for_owner(user["id"], active_only=False)}


@app.post("/api/v1/channels")
async def channels_add(payload: ChannelPayload, request: Request) -> dict:
    user = auth.request_user(request)
    result = add_channel(payload.model_dump())
    if user.get("role") == "curator":
        storage.add_curator_channel(user["id"], result["item"]["id"])
    return result


def _require_channel_owner(request: Request, channel_id: int) -> dict:
    user = auth.request_user(request)
    if not storage.is_chief(user):
        allowed = storage.curator_channel_ids(user["id"])
        if allowed is None or int(channel_id) not in allowed:
            raise auth.ForbiddenError("Канал не назначен вам как куратору")
    return user


@app.put("/api/v1/channels/{channel_id}")
async def channels_edit(
    channel_id: int, payload: ChannelPayload, request: Request
) -> dict:
    _require_channel_owner(request, channel_id)
    return edit_channel(channel_id, payload.model_dump(exclude_unset=True))


@app.post("/api/v1/channels/{channel_id}/toggle")
async def channels_toggle(
    channel_id: int, payload: AccessPayload, request: Request
) -> dict:
    _require_channel_owner(request, channel_id)
    return toggle_channel(channel_id, payload.has_access)


@app.delete("/api/v1/channels/{channel_id}")
async def channels_delete(request: Request, channel_id: int) -> dict:
    user = _require_channel_owner(request, channel_id)
    return delete_channel(channel_id, owner_id=user["id"])


@app.post("/api/v1/channels/load")
async def channels_load(_: dict = Depends(require_admin)) -> dict:
    return load_registry()


@app.get("/api/v1/channels/discovered")
async def channels_discovered(request: Request) -> dict:
    auth.request_user(request)
    return {"items": storage.list_unadded_discovered_channels()}


@app.post("/api/v1/channels/discovered/{chat_id}")
async def channels_promote_discovered(chat_id: str, request: Request) -> dict:
    user = auth.request_user(request)
    if user.get("role") == "curator":
        found = storage.get_discovered_channel(chat_id)
        if found is not None:
            existing = next(
                (
                    item
                    for item in storage.list_channels()
                    if item["max_chat_id"] == str(found["chat_id"])
                ),
                None,
            )
            if existing is not None:
                raise auth.ForbiddenError("Канал уже есть в реестре")
    result = promote_discovered(chat_id)
    item = result.get("item")
    if user.get("role") == "curator" and result.get("status") == "created" and item:
        storage.add_curator_channel(user["id"], item["id"])
    return result


@app.post("/api/v1/channels/verify")
async def channels_verify(request: Request) -> dict:
    user = auth.request_user(request)
    channels = storage.list_channels_for_owner(user["id"], active_only=True)
    if not channels:
        return {"status": "empty", "message": "Нет доступных активных каналов", "results": []}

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
    # await asyncio.to_thread(notify_plan, result)
    return result


@app.get("/api/v1/plans/current")
async def plans_current(request: Request, status: Optional[str] = Query(default=None)) -> dict:
    user = auth.request_user(request)
    return journal.content_plan(user["id"], status)


@app.post("/api/v1/plans/items")
async def plans_add_item(payload: PlanItemPayload, request: Request) -> dict:
    user = auth.request_user(request)
    publish_value = parse_publish_value(payload.publish_date)
    if publish_value is None:
        raise HTTPException(status_code=400, detail="Некорректная дата и время")
    if not payload.title.strip() or not payload.content.strip():
        raise HTTPException(status_code=400, detail="Заполните заголовок и текст")

    channel_ids = parse_channel_ids(payload.channel_ids)
    invalid = storage.validate_channel_ids_for_owner(user["id"], channel_ids)
    if invalid:
        raise HTTPException(status_code=400, detail=invalid)
    image_name = ""
    if payload.image:
        saved = save_image(payload.image, payload.image_name)
        if saved is None:
            raise HTTPException(status_code=400, detail="Некорректное изображение")
        image_name = saved["name"]

    period = publish_value[:10]
    plan_id = storage.ensure_plan(user["id"], period, period)
    try:
        item_id = storage.add_plan_item(
            user["id"],
            plan_id,
            publish_value,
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
    publish_value = parse_publish_value(payload.publish_date)
    if publish_value is None:
        raise HTTPException(status_code=400, detail="Некорректная дата и время")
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
    invalid = storage.validate_channel_ids_for_owner(user["id"], channel_ids)
    if invalid:
        raise HTTPException(status_code=400, detail=invalid)
    try:
        item = storage.update_plan_item(
            user["id"],
            item_id,
            publish_value,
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
    parsed_date = None
    if date:
        publish_value = parse_publish_value(date)
        if publish_value is None:
            raise HTTPException(status_code=400, detail="Некорректная дата и время")
        parsed_date = date_cls.fromisoformat(publish_value[:10])
    return get_material_for_date(user["id"], parsed_date, item_id=item_id)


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
    parsed_date = None
    if date:
        publish_value = parse_publish_value(date)
        if publish_value is None:
            raise HTTPException(status_code=400, detail="Некорректная дата и время")
        parsed_date = date_cls.fromisoformat(publish_value[:10])
    result = await publish_for_date(
        user["id"],
        parsed_date,
        channel_ids=parse_channel_ids(channel_ids),
        item_id=item_id,
    )
    # await asyncio.to_thread(notify_publication, result)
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
        date_cls.fromisoformat(str(item["publish_date"])[:10]),
        channel_ids=parse_channel_ids(channel_ids) if channel_ids else [],
        item_id=item_id,
    )
    # await asyncio.to_thread(notify_publication, result)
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
        if user.get("role") != "curator" or not storage.is_managed_curator(user):
            continue
        item = auth.profile(user, include_token=False)
        item["channel_ids"] = storage.list_curator_channel_ids(user["id"])
        items.append(item)
    return {"items": items}


@app.post("/api/v1/admin/users")
async def admin_add_curator(payload: CuratorPayload, _: dict = Depends(require_admin)) -> dict:
    first_name, email, channel_ids, phone, max_user_id = _curator_fields(payload)
    record_id = storage.add_curator(
        first_name, "", email, channel_ids, phone=phone, user_id=max_user_id
    )
    user = storage.get_user_by_id(record_id)
    if user and user.get("user_id"):
        await notifier.notify_access_granted(user)
    item = auth.profile(user, include_token=False)
    item["channel_ids"] = storage.list_curator_channel_ids(record_id)
    return {"status": "created", "item": item}


@app.put("/api/v1/admin/users/{record_id}")
async def admin_edit_curator(
    record_id: int, payload: CuratorPayload, _: dict = Depends(require_admin)
) -> dict:
    target = storage.get_user_by_id(record_id)
    if target is None:
        raise NotFoundError("Куратор не найден")
    if storage.is_chief(target):
        raise HTTPException(status_code=400, detail="Нельзя изменить главного администратора")
    first_name, email, channel_ids, phone, max_user_id = _curator_fields(payload, record_id)
    user = storage.update_curator(
        record_id, first_name, "", email, channel_ids, phone=phone, user_id=max_user_id
    )
    item = auth.profile(user, include_token=False) if user else None
    if item:
        item["channel_ids"] = storage.list_curator_channel_ids(record_id)
    return {"status": "updated", "item": item}


@app.post("/api/v1/admin/users/{record_id}/access")
async def admin_set_access(
    record_id: int, payload: AccessPayload, _: dict = Depends(require_admin)
) -> dict:
    target = storage.get_user_by_id(record_id)
    if target is None:
        raise NotFoundError("Куратор не найден")
    if storage.is_chief(target):
        raise HTTPException(status_code=400, detail="Нельзя отозвать доступ у главного администратора")
    user = storage.grant_access(record_id) if payload.has_access else storage.revoke_access(record_id)
    if user and user.get("user_id"):
        if payload.has_access:
            await notifier.notify_access_granted(user)
        else:
            await notifier.notify_access_revoked(user)
    item = auth.profile(user, include_token=False) if user else None
    if item:
        item["channel_ids"] = storage.list_curator_channel_ids(record_id)
    return {"status": "updated", "item": item}


@app.delete("/api/v1/admin/users/{record_id}")
async def admin_delete_user(record_id: int, _: dict = Depends(require_admin)) -> dict:
    target = storage.get_user_by_id(record_id)
    if target is None:
        raise NotFoundError("Куратор не найден")
    if storage.is_chief(target):
        raise HTTPException(status_code=400, detail="Нельзя удалить главного администратора")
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
