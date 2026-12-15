import asyncio
import logging
from datetime import date
from html import escape
from typing import Optional

from maxapi import Dispatcher
from maxapi.enums import ParseMode
from maxapi.types import (
    BotCommand,
    ButtonsPayload,
    CallbackButton,
    ClipboardButton,
    RequestContactButton,
)

from .. import storage
from ..config import get_settings
from ..db import normalize_phone
from ..integrations.max import get_bot, get_chat, get_logo_attachment, reset_logo_attachment, to_dict
from . import journal, notifier
# from .mailer import notify_publication
from .publications import publish_for_date

logger = logging.getLogger(__name__)

STATUS_LABELS = {
    "success": "✅ успешно",
    "partial": "⚠️ частично",
    "failed": "❌ с ошибками",
    "blocked": "⛔ заблокирован",
    "no_channels": "📭 нет активных каналов",
    "no_plan": "📋 нет контент-плана",
    "no_material": "📝 нет материала на дату",
    "no_plan_period": "📅 план не покрывает дату",
}

JOURNAL_ICONS = {
    "sent": "✅",
    "failed": "❌",
    "pending": "⏳",
    "skipped": "⏭",
}

_dp = None
_task = None
_run_lock = asyncio.Lock()


def _status_label(status: str) -> str:
    return STATUS_LABELS.get(status, escape(str(status)))


def _is_blocked(user_id: int) -> bool:
    return int(user_id) in set(get_settings().app.blocked_user_ids)


async def _message_attachments(keyboard=None) -> list:
    logo = await get_logo_attachment()
    attachments = [logo] if logo is not None else []
    if keyboard is not None:
        attachments.append(keyboard)
    return attachments


async def _send(event, text: str, keyboard=None):
    for attempt in range(2):
        attachments = await _message_attachments(keyboard)
        try:
            return await event.send(
                text,
                attachments=attachments or None,
                format=ParseMode.HTML,
            )
        except Exception:
            if attempt == 0 and attachments and await get_logo_attachment() is not None:
                reset_logo_attachment()
                continue
            raise


async def _answer(event, text: Optional[str] = None, keyboard=None, notification: Optional[str] = None):
    for attempt in range(2):
        attachments = await _message_attachments(keyboard)
        try:
            return await event.answer(
                notification=notification,
                new_text=text,
                attachments=attachments,
                format=ParseMode.HTML,
            )
        except Exception:
            if attempt == 0 and attachments and await get_logo_attachment() is not None:
                reset_logo_attachment()
                continue
            raise


def _panel_url(token: str = "") -> str:
    url = get_settings().app.public_url
    if not url:
        return ""
    base = url.rstrip("/") + "/"
    return f"{base}?token={token}" if token else base


def _menu_buttons(user: dict, with_contact: bool = False):
    rows = [
        [
            CallbackButton(text="📊 Статус", payload="status"),
            CallbackButton(text="🚀 Запустить", payload="run"),
        ],
        [
            CallbackButton(text="📅 Контент-план", payload="plan"),
            CallbackButton(text="📓 Журнал", payload="journal"),
        ],
        [
            CallbackButton(text="🖥 Панель", payload="panel"),
            CallbackButton(text="🔌 Проверить каналы", payload="verify"),
        ],
    ]
    if user.get("role") == "chief_admin":
        rows.append([CallbackButton(text="🆔 ID каналов", payload="channels")])
    if with_contact:
        rows.append([RequestContactButton(text="📱 Подтвердить телефон")])
    return ButtonsPayload(buttons=rows).pack()


def _panel_buttons(user: dict):
    rows = []
    token = user.get("token") or ""
    if token:
        rows.append([ClipboardButton(text="📋 Скопировать токен", payload=token)])
    rows.append([CallbackButton(text="♻️ Сбросить токен", payload="reset_token")])
    return ButtonsPayload(buttons=rows).pack()


def _contact_buttons():
    return ButtonsPayload(
        buttons=[[RequestContactButton(text="📱 Подтвердить телефон")]]
    ).pack()


def _menu_text(user: dict) -> str:
    role = user.get("role")
    lines = [
        "<b>Пульс</b> — робот публикаций",
        "",
        "Управляйте рассылкой кнопками ниже или командами:",
        "",
        "• /status — состояние робота",
        "• /run — запустить рассылку",
        "• /plan — контент-план",
        "• /journal — последние публикации",
    ]
    if role == "chief_admin":
        lines.append("• /channels — каналы и их ID")
        lines.append("")
        lines.append("<i>Вы главный администратор. Кураторы и каналы — в разделе «Админка» панели.</i>")
    else:
        lines.append("")
        lines.append("<i>Доступные вам каналы и материалы — в панели.</i>")
    return "\n".join(lines)


def _no_access_text() -> str:
    return (
        "<b>Доступ к боту публикаций не выдан</b>\n\n"
        "Если вы куратор, подтвердите телефон кнопкой ниже или обратитесь "
        "к главному администратору, чтобы указать ваш телефон или ID MAX."
    )


def _bind_email_text(text: str, command: str) -> str:
    body = text.strip()
    if command == "/bind":
        rest = body[len("/bind"):].strip()
        return rest.split()[0] if rest else ""
    if "@" in body and " " not in body:
        return body
    return ""


def _channels_text() -> str:
    channels = storage.list_channels(active_only=False)
    discovered = storage.list_discovered_channels()
    lines = ["<b>🆔 Каналы и их ID</b>"]
    if channels:
        lines.append("")
        lines.append("<b>Реестр</b>")
        for channel in channels:
            mark = "" if channel.get("is_active") else " <i>(выключен)</i>"
            title = escape(str(channel["title"]))
            chat_id = escape(str(channel["max_chat_id"]))
            line = f"• <b>{title}</b> — ID <code>{chat_id}</code>{mark}"
            if channel.get("link"):
                link = escape(str(channel["link"]), quote=True)
                line += f'\n  <a href="{link}">{link}</a>'
            lines.append(line)
    else:
        lines.append("")
        lines.append("<i>Реестр пока пуст.</i>")
    if discovered:
        lines.append("")
        lines.append("<b>Найдены ботом</b> <i>(добавьте в реестр в «Админке»)</i>")
        for channel in discovered:
            title = escape(str(channel["title"]))
            chat_id = escape(str(channel["chat_id"]))
            line = f"• <b>{title}</b> — ID <code>{chat_id}</code>"
            if channel.get("link"):
                link = escape(str(channel["link"]), quote=True)
                line += f'\n  <a href="{link}">{link}</a>'
            lines.append(line)
    else:
        lines.append("")
        lines.append(
            "<i>Чтобы узнать ID канала, добавьте бота администратором в канал — "
            "он пришлёт ID в этот чат.</i>"
        )
    return "\n".join(lines)


def _panel_text(user: dict) -> str:
    token = user.get("token") or ""
    base = get_settings().app.public_url.rstrip("/")
    url = _panel_url(token)
    lines = [
        "<b>🖥 Панель управления</b>",
        "",
        "Ссылка для быстрого входа в панель:",
    ]
    if url:
        safe_url = escape(url, quote=True)
        lines.append(f'<a href="{safe_url}">{safe_url}</a>')
    else:
        lines.append("не настроена")
    lines.append("")
    if base:
        safe_base = escape(base, quote=True)
        lines.append(f'Ссылка на панель: <a href="{safe_base}">{safe_base}</a>')
    else:
        lines.append("Ссылка на панель: не настроена")
    lines.append(f"Токен входа: <code>{escape(token)}</code>" if token else "Токен входа: не указан")
    lines.append("")
    lines.append("<i>Никому не передавайте ссылку: она открывает личный доступ.</i>")
    return "\n".join(lines)



def _status_text(owner_id: int) -> str:
    data = journal.dashboard(owner_id)
    channels = data["channels"]
    robot = data["robot"]
    last = data["last_run"]
    plan = data["plan"]

    lines = [
        "<b>📊 Статус робота</b>",
        "",
        "<b>Каналы</b>",
        f"Всего: <b>{channels['total']}</b> · активных: <b>{channels['active']}</b>",
        "",
        "<b>Расписание</b>",
        "Включено" if robot["schedule_enabled"] else "Выключено",
    ]
    if robot.get("next_run_at"):
        next_run = escape(str(robot["next_run_at"]).replace("T", " в "))
        lines.append(f"Следующий запуск: {next_run}")

    lines.append("")
    lines.append("<b>Последний запуск</b>")
    if last:
        started = escape(str(last["started_at"])[:16].replace("-", "."))
        lines.append(f"{started} — {_status_label(last['status'])}")
        lines.append(
            f"Каналов: {last['channels_total']} · успешно: {last['channels_sent']} · "
            f"ошибок: {last['channels_failed']}"
        )
    else:
        lines.append("<i>Ещё не было</i>")

    lines.append("")
    lines.append("<b>Контент-план</b>")
    lines.append(f"{escape(str(plan['label']))} <i>({escape(str(plan['note']).lower())})</i>")
    return "\n".join(lines)


def _plan_text(owner_id: int) -> str:
    data = journal.content_plan(owner_id)
    plan = data["plan"]
    items = data["items"]
    summary = data["summary"]

    lines = [
        "<b>📅 Контент-план</b>",
        "",
        f"<b>Период:</b> {escape(str(plan['label']))}",
        f"<b>Статус:</b> {escape(str(plan['note']))}",
        f"<b>Материалов:</b> {summary['items']} · опубликовано: {summary['sent']} · ошибок: {summary['failed']}",
    ]
    if items:
        lines.append("")
        lines.append("<b>Материалы</b>")
        for item in items[:6]:
            title = str(item["title"])
            if len(title) > 60:
                title = title[:57] + "…"
            publish = f"{escape(str(item['publish_date']))} {escape(str(item.get('time', '')))}".strip()
            lines.append(f"• <b>{publish}</b> — {escape(title)}")
        if len(items) > 6:
            lines.append(f"<i>…и ещё {len(items) - 6}</i>")
    return "\n".join(lines)


def _journal_text(owner_id: int) -> str:
    rows = journal.publications(owner_id, limit=8)
    if not rows:
        return "<b>📓 Журнал публикаций</b>\n\n<i>Публикаций пока нет.</i>"

    lines = ["<b>📓 Журнал публикаций</b>", ""]
    for row in rows:
        channel = escape(str(row.get("channel_title") or f"Канал #{row['channel_id']}"))
        raw_status = row["status"]
        status = escape(str(journal.STATUS_LABELS.get(raw_status, raw_status)))
        icon = JOURNAL_ICONS.get(raw_status, "•")
        lines.append(f"• <b>{escape(str(row['publish_date']))}</b> — {channel}")
        lines.append(f"  {icon} {status}")
        if raw_status == "failed" and row.get("error"):
            error = str(row["error"])
            if len(error) > 80:
                error = error[:77] + "…"
            lines.append(f"  <i>{escape(error)}</i>")
    return "\n".join(lines)


async def _run_text(owner_id: int) -> str:
    async with _run_lock:
        result = await publish_for_date(owner_id)
    # await asyncio.to_thread(notify_publication, result)
    status = result.get("status", "failed")
    if status in ("no_channels", "no_plan", "no_material", "no_plan_period"):
        return f"<b>🚀 Запуск не выполнен</b>\n\n<i>{_status_label(status)}</i>"

    lines = [
        f"<b>🚀 Запуск #{result.get('run_id', '—')}</b>",
        "",
        f"<b>Статус:</b> {_status_label(status)}",
        f"<b>Каналов:</b> {result.get('total', 0)}",
        f"<b>Успешно:</b> {result.get('sent', 0)}",
        f"<b>Ошибок:</b> {result.get('failed', 0)}",
    ]
    if status == "partial":
        lines.append("")
        lines.append("<i>Проверьте ошибки в панели: раздел «Ошибки».</i>")
    return "\n".join(lines)


async def _verify_text(owner_id: int) -> str:
    from ..integrations.channels_check import verify_channels

    channels = storage.list_channels_for_owner(owner_id, active_only=True)
    if not channels:
        return "<b>🔌 Проверка каналов</b>\n\n<i>Нет доступных активных каналов.</i>"

    results = await verify_channels(channels)
    ok = sum(1 for item in results if item["status"] == "ok")
    lines = [
        "<b>🔌 Проверка каналов</b>",
        f"Доступно: <b>{ok}</b> из {len(results)}",
    ]
    problems = [item for item in results if item["status"] != "ok"]
    if problems:
        lines.append("")
        lines.append("<b>Проблемы</b>")
        for item in problems:
            message = escape(str(item.get("message") or item["status"]))
            lines.append(f"• <code>{escape(str(item['chat_id']))}</code> — {message}")
    else:
        lines.append("")
        lines.append("<i>Все каналы доступны.</i>")
    return "\n".join(lines)


def _extract_phone(message) -> str:
    body = getattr(message, "body", None)
    attachments = getattr(body, "attachments", None) or []
    for attachment in attachments:
        payload = getattr(attachment, "payload", None)
        if payload is None:
            continue
        vcf_info = getattr(payload, "vcf_info", None)
        if vcf_info:
            from maxapi.utils.vcf import parse_vcf_info

            phone = parse_vcf_info(vcf_info).phone
            if phone:
                return normalize_phone(phone)
        max_info = getattr(payload, "max_info", None)
        if max_info is not None:
            phone = getattr(max_info, "phone", None)
            if phone:
                return normalize_phone(phone)
    return ""


async def _grant_or_bind(user_id: int, chat_id: int, phone: str = "", first_name: str = "", username: str = "") -> tuple:
    user = storage.update_user_profile(user_id, first_name, username)
    if phone:
        user = storage.bind_phone(user_id, phone) or user
    return user


async def _bind_email(user_id: int, email: str) -> Optional[dict]:
    return storage.bind_curator_email(user_id, email)


async def _handle_login_callback(payload: str, user_id: int, event) -> bool:
    if not (payload.startswith("login_confirm:") or payload.startswith("login_reject:")):
        return False
    request_id = payload.split(":", 1)[1]
    login_request = storage.get_login_request(request_id)
    if login_request is None or login_request.get("max_user_id") != user_id:
        await event.answer(notification="Запрос не найден или истёк")
        return True
    if login_request.get("status") != "pending":
        await event.answer(notification="Запрос уже обработан")
        return True
    status = "confirmed" if payload.startswith("login_confirm:") else "rejected"
    storage.resolve_login_request(request_id, status)
    answer = "✅ Вход подтверждён" if status == "confirmed" else "❌ Вход отклонён"
    await _answer(event, f"<b>{answer}</b>")
    return True


async def _dispatch(payload: str, user: dict) -> str:
    owner_id = user["id"]
    if payload == "status":
        return _status_text(owner_id)
    if payload == "run":
        return await _run_text(owner_id)
    if payload == "plan":
        return _plan_text(owner_id)
    if payload == "journal":
        return _journal_text(owner_id)
    if payload == "verify":
        return await _verify_text(owner_id)
    if payload == "channels":
        if user.get("role") != "chief_admin":
            return _menu_text(user)
        return _channels_text()
    if payload == "panel":
        return _panel_text(user)
    if payload == "reset_token":
        fresh = storage.reset_user_token(
            user["user_id"], user.get("first_name") or "", user.get("username") or ""
        )
        return _panel_text(fresh)
    return _menu_text(user)


def _user_from_event(event) -> dict:
    user_id = event.callback.user.user_id if getattr(event, "callback", None) else None
    return storage.get_user(user_id) if user_id else None


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    @dp.bot_added()
    async def on_bot_added(event):
        chat_id = str(event.chat_id)
        title = f"Канал {chat_id}"
        link = ""
        info = await get_chat(event.chat_id)
        if info.get("ok"):
            chat = to_dict(info.get("data"))
            title = chat.get("title") or title
            link = chat.get("link") or ""
        storage.discover_channel(chat_id, title, link, bool(getattr(event, "is_channel", False)))
        await notifier.notify_channel_discovered(chat_id, title, link)

    @dp.bot_removed()
    async def on_bot_removed(event):
        storage.delete_discovered_channel(str(event.chat_id))

    @dp.bot_started()
    async def on_started(event):
        user = event.user
        user_id = user.user_id
        if _is_blocked(user_id):
            return
        chat_id = event.chat_id
        settings = get_settings()
        record = storage.update_user_profile(
            user_id, getattr(user, "first_name", "") or "", getattr(user, "username", "") or ""
        )
        if settings.app.chief_admin_user_id and record and record.get("role") != "chief_admin":
            if user_id == settings.app.chief_admin_user_id:
                record = storage.bind_phone(user_id, settings.app.chief_admin_phone) or record
        if record is None or not record.get("has_access"):
            await _send(event, _no_access_text(), _contact_buttons())
            return
        if normalize_phone(record.get("phone")) != normalize_phone(settings.app.chief_admin_phone) and record.get("role") == "chief_admin":
            await _send(
                event,
                f"<b>Подтвердите телефон</b>\n\n<code>{escape(settings.app.chief_admin_phone)}</code>\n\n"
                "<i>Это нужно, чтобы привязать аккаунт.</i>",
                _contact_buttons(),
            )
        await _send(event, _menu_text(record), _menu_buttons(record))

    @dp.message_created()
    async def on_message(event):
        message = event.message
        sender = message.sender
        user_id = sender.user_id if sender else None
        if user_id is None or _is_blocked(user_id):
            return
        first_name = getattr(sender, "first_name", "") or ""
        username = getattr(sender, "username", "") or ""
        record = storage.update_user_profile(user_id, first_name, username)
        phone = _extract_phone(message)
        if phone:
            record = storage.bind_phone(user_id, phone) or record
            if record and record.get("has_access"):
                await _send(
                    event,
                    f"<b>Телефон подтверждён</b>\n\n<code>{escape(str(record.get('phone') or ''))}</code>",
                    _menu_buttons(record),
                )
            else:
                settings = get_settings()
                text = (
                    "<b>Доступ не выдан</b>\n\n<i>Обратитесь к администратору.</i>"
                    if normalize_phone(phone) != normalize_phone(settings.app.chief_admin_phone)
                    else "<b>Телефон подтверждён</b>\n\n<i>Доступ ещё не выдан.</i>"
                )
                await _send(event, text)
            return

        text = (message.body.text if message.body else "") or ""
        command = text.strip().split()[0].lower() if text.strip() else ""
        command = command.split("@")[0]

        if record is None or not record.get("has_access"):
            candidate = _bind_email_text(text, command)
            if candidate:
                bound = await _bind_email(user_id, candidate)
                if bound is not None:
                    if not bound.get("has_access"):
                        await _send(
                            event,
                            "<b>Аккаунт MAX привязан</b>\n\n"
                            "<i>Доступ куратора отозван. Обратитесь к главному администратору.</i>",
                        )
                        return
                    await _send(
                        event,
                        "<b>Аккаунт MAX привязан</b>",
                        _menu_buttons(bound),
                    )
                    return
                await _send(
                    event,
                    "<b>Почта не найдена среди кураторов</b>\n\n"
                    "<i>Проверьте адрес или обратитесь к главному администратору.</i>",
                )
                return
            await _send(event, _no_access_text())
            return

        if command == "/run":
            payload = "run"
        elif command == "/status":
            payload = "status"
        elif command == "/plan":
            payload = "plan"
        elif command == "/journal":
            payload = "journal"
        elif command == "/channels" and record.get("role") == "chief_admin":
            payload = "channels"
        else:
            await _send(event, _menu_text(record), _menu_buttons(record))
            return
        try:
            answer = await _dispatch(payload, record)
        except Exception as exc:
            logger.exception("Ошибка команды бота")
            answer = f"<b>Не удалось выполнить действие</b>\n\n<i>{escape(str(exc))}</i>"
        await _send(event, answer, _menu_buttons(record))

    @dp.message_callback()
    async def on_callback(event):
        user_id = event.callback.user.user_id
        if _is_blocked(user_id):
            return
        sender = event.callback.user
        record = storage.update_user_profile(
            user_id, getattr(sender, "first_name", "") or "", getattr(sender, "username", "") or ""
        )
        if record is None or not record.get("has_access"):
            await _answer(event, _no_access_text())
            return
        payload = event.callback.payload or ""
        if await _handle_login_callback(payload, user_id, event):
            return
        panel_action = payload in ("panel", "reset_token")
        try:
            answer = await _dispatch(payload, record)
        except Exception as exc:
            logger.exception("Ошибка кнопки бота")
            answer = f"<b>Не удалось выполнить действие</b>\n\n<i>{escape(str(exc))}</i>"
        if payload == "reset_token":
            record = storage.get_user(user_id) or record
        keyboard = _panel_buttons(record) if panel_action else _menu_buttons(record)
        await _answer(event, answer, keyboard)

    @dp.errors()
    async def on_error(event):
        logger.exception("Ошибка бота: %s", event.exception)

    return dp


async def start_bot_menu() -> None:
    global _dp, _task
    settings = get_settings()
    if settings.max_api.transport != "http":
        return
    if not settings.max_api.bot_token.get_secret_value():
        return

    bot = get_bot()
    if bot is None:
        return

    _dp = build_dispatcher()
    try:
        await bot.set_commands(
            BotCommand(name="start", description="Меню управления"),
            BotCommand(name="status", description="Состояние робота"),
            BotCommand(name="run", description="Запустить рассылку"),
            BotCommand(name="plan", description="Контент-план"),
            BotCommand(name="journal", description="Журнал публикаций"),
            BotCommand(name="channels", description="ID каналов"),
        )
    except Exception:
        logger.exception("Не удалось обновить команды бота")

    _task = asyncio.create_task(_dp.start_polling(bot))
    _task.add_done_callback(_polling_done)


def _polling_done(task) -> None:
    if task.cancelled():
        return
    error = task.exception()
    if error:
        logger.error("Опрос бота остановлен: %s", error)


async def stop_bot_menu() -> None:
    global _dp, _task
    if _dp is not None:
        try:
            await _dp.stop_polling()
        except Exception:
            logger.exception("Не удалось остановить опрос бота")
    if _task is not None:
        try:
            await _task
        except asyncio.CancelledError:
            pass
    _dp = None
    _task = None
