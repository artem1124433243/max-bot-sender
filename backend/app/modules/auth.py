import hashlib
import hmac
import json
import time
from typing import Optional
from urllib.parse import parse_qsl

from .. import storage
from ..config import get_settings
from ..errors import MaxBotError


class AuthError(MaxBotError):
    code = "unauthorized"
    http_status = 401


class ForbiddenError(MaxBotError):
    code = "forbidden"
    http_status = 403


def validate_init_data(init_data: str) -> dict:
    settings = get_settings()
    token = settings.max_api.bot_token.get_secret_value()

    if not init_data:
        return {"ok": False, "message": "Не передан initData"}

    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", "")
    if not received_hash:
        return {"ok": False, "message": "В initData нет подписи"}

    if not token:
        return {"ok": False, "message": "На сервере не задан токен бота"}

    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated, received_hash):
        return {"ok": False, "message": "Подпись initData не совпадает"}

    auth_date = int(pairs.get("auth_date") or 0)
    if auth_date and time.time() - auth_date > 86400:
        return {"ok": False, "message": "Срок действия initData истёк"}

    user: Optional[dict] = None
    raw_user = pairs.get("user")
    if raw_user:
        try:
            user = json.loads(raw_user)
        except ValueError:
            user = None

    return {
        "ok": True,
        "user": user,
        "auth_date": auth_date or None,
        "start_param": pairs.get("start_param"),
    }


def profile(user: dict, include_token: bool = True) -> dict:
    return {
        "id": user["id"],
        "user_id": user.get("user_id"),
        "phone": user.get("phone") or "",
        "first_name": user.get("first_name") or "",
        "last_name": user.get("last_name") or "",
        "email": user.get("email") or "",
        "username": user.get("username") or "",
        "role": user.get("role") or "curator",
        "has_access": bool(user.get("has_access")),
        "is_admin": storage.is_admin(user),
        "is_chief": storage.is_chief(user),
        "token": (user.get("token") or "") if include_token else "",
    }


def _active_user(token: str) -> Optional[dict]:
    user = storage.get_user_by_token(token)
    if user is None:
        return None
    if not user.get("has_access"):
        return None
    return user


def login(token: str) -> dict:
    user = _active_user((token or "").strip())
    if user is None:
        raise AuthError("Неверный токен или доступ не выдан")
    return {"ok": True, "user": profile(user)}


def login_init_data(init_data: str) -> dict:
    result = validate_init_data(init_data)
    if not result["ok"]:
        raise AuthError(result.get("message"))
    raw = result.get("user") or {}
    user_id = raw.get("id")
    if not user_id:
        raise AuthError("В initData нет пользователя")
    user = storage.get_or_create_user(
        int(user_id),
        first_name=raw.get("first_name") or "",
        username=raw.get("username") or "",
    )
    if user is None or not user.get("has_access"):
        raise AuthError("Доступ к боту не выдан")
    return {"ok": True, "user": profile(user)}


def require_token_user(token: str) -> dict:
    settings = get_settings()
    user = _active_user(token)
    if user is not None:
        return user
    if settings.app.require_auth:
        raise AuthError("Требуется авторизация")
    chief = storage.get_chief_admin()
    if chief is None:
        raise AuthError("Главный администратор не настроен")
    return chief


def request_user(request) -> dict:
    user = getattr(request.state, "user", None)
    if user is not None:
        return user
    token = request.headers.get("X-Auth-Token", "") or request.query_params.get("token", "")
    user = require_token_user(token)
    request.state.user = user
    return user


def require_admin(request) -> dict:
    user = request_user(request)
    if not storage.is_chief(user):
        raise ForbiddenError("Действие доступно только главному администратору")
    return user


def require_chief(request) -> dict:
    user = request_user(request)
    if not storage.is_chief(user):
        raise ForbiddenError("Действие доступно только главному администратору")
    return user
