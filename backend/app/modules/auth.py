import hashlib
import hmac
import json
import time
from typing import Optional
from urllib.parse import parse_qsl

from ..config import get_settings
from ..errors import MaxBotError


class AuthError(MaxBotError):
    code = "unauthorized"
    http_status = 401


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


def check_request(init_data: str) -> None:
    settings = get_settings()
    if not settings.app.require_auth:
        return
    result = validate_init_data(init_data)
    if not result["ok"]:
        raise AuthError(result.get("message"))
