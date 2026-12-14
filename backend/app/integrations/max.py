from maxapi import Bot
from maxapi.exceptions import InvalidToken, MaxApiError
from maxapi.types import InputMediaBuffer
from maxapi.enums import ParseMode, UploadType

from ..config import get_settings

_bot = None


def get_bot():
    global _bot
    if _bot is None:
        token = get_settings().max_api.bot_token.get_secret_value()
        if token:
            _bot = Bot(token=token)
    return _bot


async def close_bot():
    global _bot
    if _bot is not None:
        await _bot.close_session()
        _bot = None


def to_dict(data) -> dict:
    if hasattr(data, "model_dump"):
        return data.model_dump()
    return data or {}


async def api_call(method: str, *args, **kwargs) -> dict:
    if get_settings().max_api.transport == "mock":
        answer = mock_answer(method, args)
        if "__error__" in answer:
            return {"ok": False, "message": answer["__error__"]}
        return {"ok": True, "data": answer}

    bot = get_bot()
    if bot is None:
        return {"ok": False, "message": "Токен бота не задан"}

    try:
        return {"ok": True, "data": await getattr(bot, method)(*args, **kwargs)}
    except InvalidToken:
        return {"ok": False, "message": "Неверный токен бота"}
    except MaxApiError as exc:
        raw = exc.raw if isinstance(exc.raw, dict) else {}
        message = str(raw.get("message") or f"HTTP {exc.code}")
        return {"ok": False, "code": exc.code, "message": message}
    except Exception as exc:
        return {"ok": False, "message": f"Сеть: {exc}"}


async def get_chat(chat_id):
    return await api_call("get_chat_by_id", int(chat_id))


async def get_membership(chat_id):
    return await api_call("get_me_from_chat", int(chat_id))


async def send_message(chat_id, text: str):
    return await api_call("send_message", int(chat_id), text=text)


async def send_photo(chat_id, text: str, image_path) -> dict:
    if get_settings().max_api.transport == "mock":
        return await api_call("send_message", int(chat_id), text=text)

    bot = get_bot()
    if bot is None:
        return {"ok": False, "message": "Токен бота не задан"}

    try:
        media = InputMediaBuffer(
            buffer=image_path.read_bytes(),
            filename=image_path.name,
            type=UploadType.IMAGE,
        )
        upload = await bot.upload_media(media)
        return {
            "ok": True,
            "data": await bot.send_message(int(chat_id), text=text, attachments=[upload]),
        }
    except InvalidToken:
        return {"ok": False, "message": "Неверный токен бота"}
    except MaxApiError as exc:
        raw = exc.raw if isinstance(exc.raw, dict) else {}
        message = str(raw.get("message") or f"HTTP {exc.code}")
        return {"ok": False, "code": exc.code, "message": message}
    except Exception as exc:
        return {"ok": False, "message": f"Сеть: {exc}"}


async def send_markup_message(chat_id: int, text: str, image_path=None, markup: bool = True) -> dict:
    if get_settings().max_api.transport == "mock":
        return {"ok": True, "data": {"message": {"mid": 1, "text": text}, "recipient": {"chat_id": chat_id}}}

    bot = get_bot()
    if bot is None:
        return {"ok": False, "message": "Токен бота не задан"}
    try:
        attachments = []
        if image_path:
            media = InputMediaBuffer(
                buffer=image_path.read_bytes(),
                filename=image_path.name,
                type=UploadType.IMAGE,
            )
            attachments.append(await bot.upload_media(media))
        fmt = ParseMode.MARKDOWN if markup else None
        return {
            "ok": True,
            "data": await bot.send_message(
                int(chat_id), text=text, attachments=attachments or None, format=fmt
            ),
        }
    except InvalidToken:
        return {"ok": False, "message": "Неверный токен бота"}
    except MaxApiError as exc:
        raw = exc.raw if isinstance(exc.raw, dict) else {}
        message = str(raw.get("message") or f"HTTP {exc.code}")
        return {"ok": False, "code": exc.code, "message": message}
    except Exception as exc:
        return {"ok": False, "message": f"Сеть: {exc}"}


async def check_connection() -> dict:
    if get_settings().max_api.transport == "mock":
        return {"status": "ok", "message": "Мок-режим: соединение имитируется", "transport": "mock"}

    result = await api_call("get_me")
    if not result["ok"]:
        return {"status": "error", "message": result.get("message", ""), "transport": "http"}

    me = to_dict(result["data"])
    return {
        "status": "ok",
        "message": "Соединение с MAX API установлено",
        "transport": "http",
        "bot": {
            "user_id": me.get("user_id"),
            "name": me.get("first_name") or me.get("name"),
            "username": me.get("username"),
        },
    }


def mock_answer(method: str, args: tuple) -> dict:
    if method == "get_me":
        return {"user_id": 1, "first_name": "Тестовый бот", "username": "test_bot"}
    if method == "send_message":
        chat_id = str(args[0])
        if chat_id.endswith("777"):
            return {"__error__": "Канал не найден"}
        if chat_id.endswith("888"):
            return {"__error__": "Бот не имеет прав на публикацию"}
        if chat_id.endswith("999"):
            return {"__error__": "Тестовый сбой отправки"}
        text = next((arg for arg in args if isinstance(arg, str)), "")
        return {"message": {"mid": 1, "text": text}, "recipient": {"chat_id": args[0]}}
    if method == "get_chat_by_id":
        chat_id = str(args[0])
        if chat_id.endswith("999"):
            return {"__error__": "Канал не найден"}
        return {"chat_id": args[0], "title": f"Канал {args[0]}", "status": "active"}
    if method == "get_me_from_chat":
        return {"user_id": 1, "is_admin": True, "is_owner": False}
    return {}
