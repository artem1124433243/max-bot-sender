import logging
from html import escape

from maxapi.enums import ParseMode
from maxapi.types import ButtonsPayload, CallbackButton

from .. import storage
from ..config import get_settings
from ..integrations.max import get_bot, get_logo_attachment, to_dict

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
        logo = await get_logo_attachment()
        attachments = [logo] if logo is not None else None
        result = await bot.send_message(
            user_id=int(user_id),
            text=text,
            attachments=attachments,
            format=ParseMode.HTML,
        )
        return {"ok": True, "data": to_dict(result)}
    except Exception as exc:
        logger.exception("Не удалось отправить сообщение пользователю %s", user_id)
        return {"ok": False, "message": str(exc)}


async def notify_access_granted(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"],
        "<b>Вам выдан доступ к боту публикаций</b>\n\n"
        "Откройте меню /start — там кнопка <b>«Панель»</b> со ссылкой на вход.",
    )


async def notify_access_revoked(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"],
        "<b>Доступ к боту публикаций отозван</b>\n\n<i>Обратитесь к администратору.</i>",
    )


async def notify_curator_added(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"],
        "<b>Вам назначены каналы для публикаций</b>\n\n"
        "Откройте /start — там кнопка <b>«Панель»</b> со ссылкой на вход и доступные каналы.",
    )


async def notify_channel_discovered(chat_id: str, title: str, link: str = "") -> None:
    chief = storage.get_chief_admin()
    if not chief or not chief.get("user_id"):
        return
    lines = [
        "<b>🆔 Бот добавлен в новый канал</b>",
        "",
        f"<b>Название:</b> {escape(str(title or '—'))}",
        f"<b>ID канала:</b> <code>{escape(str(chat_id))}</code>",
    ]
    if link:
        lines.append(f"<b>Ссылка:</b> {escape(str(link))}")
    lines.append("")
    lines.append("<i>Добавить канал в реестр можно в разделе «Админка» панели.</i>")
    await send_user_message(chief["user_id"], "\n".join(lines))


async def send_login_confirmation(user: dict, request_id: str, ip_mask: str, city: str) -> dict:
    user_id = user.get("user_id") if user else None
    if not user_id:
        return {
            "ok": False,
            "message": (
                "Аккаунт MAX не привязан. Откройте бота, подтвердите телефон "
                "или обратитесь к главному администратору."
            ),
        }
    if get_settings().max_api.transport == "mock":
        return {"ok": True, "data": {"message": {"mid": 1}}}
    bot = get_bot()
    if bot is None:
        return {"ok": False, "message": "Токен бота не задан"}
    text = (
        "<b>🔐 Запрос на вход в панель публикаций</b>\n\n"
        f"<b>IP:</b> <code>{escape(str(ip_mask))}</code>\n"
        f"<b>Город:</b> {escape(str(city))}\n\n"
        "<i>Подтвердите вход, если это вы. Иначе отклоните запрос.</i>"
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
        logo = await get_logo_attachment()
        attachments = [logo] if logo is not None else []
        attachments.append(buttons)
        result = await bot.send_message(
            user_id=int(user_id),
            text=text,
            attachments=attachments,
            format=ParseMode.HTML,
        )
        return {"ok": True, "data": to_dict(result)}
    except Exception as exc:
        logger.exception("Не удалось отправить запрос подтверждения входа")
        return {"ok": False, "message": str(exc)}


async def notify_user_deleted(user: dict) -> None:
    if not user or not user.get("user_id"):
        return
    await send_user_message(
        user["user_id"],
        "<b>Вы удалены из бота публикаций</b>\n\n<i>Доступ больше не действует.</i>",
    )
