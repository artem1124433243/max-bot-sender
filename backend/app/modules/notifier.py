import logging

from maxapi.types import ButtonsPayload, CallbackButton

from .. import storage
from ..config import get_settings
from ..integrations.max import get_bot, to_dict

logger = logging.getLogger(__name__)


async def send_user_message(user_id: int, text: str) -> dict:
    if not user_id:
        return {"ok": False, "message": "Не указан пользователь MAX"}
    if get_settings().max_api.transport == "mock":
        return {"ok": True, "data": {"message": {"mid": 1, "text": text}}}
    bot = get_bot()
    if bot is None:
        return {"ok": False, "message": "Токен бота не задан"}
    try:
        result = await bot.send_message(user_id=int(user_id), text=text)
        return {"ok": True, "data": to_dict(result)}
    except Exception as exc:
        logger.exception("Не удалось отправить сообщение пользователю %s", user_id)
        return {"ok": False, "message": str(exc)}


async def notify_access_granted(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"],
        "Вам выдан доступ к боту публикаций.\n\n"
        "Откройте меню /start — там кнопка «Открыть панель» и ваш личный токен.",
    )


async def notify_access_revoked(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"], "Доступ к боту публикаций отозван. Обратитесь к администратору."
    )


async def notify_curator_added(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"],
        "Вам назначены каналы для публикаций в боте «Пульс».\n\n"
        "Откройте /start — там кнопка «Открыть панель», ваш токен и доступные каналы.",
    )


async def notify_channel_discovered(chat_id: str, title: str, link: str = "") -> None:
    chief = storage.get_chief_admin()
    if not chief or not chief.get("user_id"):
        return
    lines = [
        "🆔 Бот добавлен в новый канал",
        f"Название: {title or '—'}",
        f"ID канала: {chat_id}",
    ]
    if link:
        lines.append(f"Ссылка: {link}")
    lines.append("Добавить канал в реестр можно в разделе «Админка» панели.")
    await send_user_message(chief["user_id"], "\n".join(lines))


async def send_login_confirmation(user: dict, request_id: str, ip_mask: str, city: str) -> dict:
    user_id = user.get("user_id") if user else None
    if not user_id:
        return {
            "ok": False,
            "message": (
                "Аккаунт MAX не привязан. Откройте бота, отправьте /bind и свой email "
                "(указанный главным администратором), затем повторите вход."
            ),
        }
    if get_settings().max_api.transport == "mock":
        return {"ok": True, "data": {"message": {"mid": 1}}}
    bot = get_bot()
    if bot is None:
        return {"ok": False, "message": "Токен бота не задан"}
    text = (
        "🔐 Запрос на вход в панель публикаций\n\n"
        f"IP: {ip_mask}\n"
        f"Город: {city}\n\n"
        "Подтвердите вход, если это вы. Иначе отклоните запрос."
    )
    buttons = ButtonsPayload(
        buttons=[
            [
                CallbackButton(text="✅ Подтвердить", payload=f"login_confirm:{request_id}"),
                CallbackButton(text="❌ Отклонить", payload=f"login_reject:{request_id}"),
            ]
        ]
    ).pack()
    try:
        result = await bot.send_message(user_id=int(user_id), text=text, attachments=[buttons])
        return {"ok": True, "data": to_dict(result)}
    except Exception as exc:
        logger.exception("Не удалось отправить запрос подтверждения входа")
        return {"ok": False, "message": str(exc)}


async def notify_user_deleted(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"], "Вы удалены из бота публикаций. Доступ больше не действует."
    )
