import asyncio
import logging
from datetime import date
from typing import Optional

from maxapi import Dispatcher
from maxapi.types import (
    BotCommand,
    ButtonsPayload,
    CallbackButton,
    RequestContactButton,
)

from .. import storage
from ..config import get_settings
from ..db import normalize_phone
from ..integrations.max import get_bot, get_chat, to_dict
from . import journal, notifier
# from .mailer import notify_publication
from .publications import publish_for_date

logger = logging.getLogger(__name__)

STATUS_LABELS = {
    "success": "успешно",
    "partial": "частично",
    "failed": "с ошибками",
    "blocked": "заблокирован",
    "no_channels": "нет активных каналов",
    "no_plan": "нет контент-плана",
    "no_material": "нет материала на дату",
    "no_plan_period": "план не покрывает дату",
}

_dp = None
_task = None
_run_lock = asyncio.Lock()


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
        [CallbackButton(text="🖥 Панель", payload="panel")],
        [CallbackButton(text="🔌 Проверить каналы", payload="verify")],
    ]
    if user.get("role") == "chief_admin":
        rows.append([CallbackButton(text="🆔 ID каналов", payload="channels")])
    if with_contact:
        rows.append([RequestContactButton(text="📱 Подтвердить телефон")])
    return ButtonsPayload(buttons=rows).pack()


def _panel_buttons():
    return ButtonsPayload(
        buttons=[[CallbackButton(text="♻️ Сбросить токен", payload="reset_token")]]
    ).pack()


def _contact_buttons():
    return ButtonsPayload(
        buttons=[[RequestContactButton(text="📱 Подтвердить телефон")]]
    ).pack()


def _menu_text(user: dict) -> str:
    role = user.get("role")
    lines = [
        "Пульс — робот публикаций",
        "",
        "Управляйте рассылкой кнопками ниже или командами:",
        "/status — состояние робота",
        "/run — запустить рассылку",
        "/plan — контент-план",
        "/journal — последние публикации",
    ]
    if role == "chief_admin":
        lines.append("/channels — ID каналов и каналы, найденные ботом")
        lines.append("")
        lines.append("Вы главный администратор. Кураторы и каналы — в разделе «Админка» панели.")
    else:
        lines.append("")
        lines.append("Доступные вам каналы и материалы — в панели.")
    return "\n".join(lines)


def _no_access_text() -> str:
    return (
        "Доступ к боту публикаций не выдан.\n\n"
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
    lines = ["🆔 Каналы и их ID"]
    if channels:
        lines.append("")
        lines.append("Реестр:")
        for channel in channels:
            mark = "" if channel.get("is_active") else " (выключен)"
            line = f"• {channel['title']} — ID {channel['max_chat_id']}{mark}"
            if channel.get("link"):
                line += f"\n  {channel['link']}"
            lines.append(line)
    else:
        lines.append("")
        lines.append("Реестр пока пуст.")
    if discovered:
        lines.append("")
        lines.append("Найдены ботом (добавьте в реестр в «Админке»):")
        for channel in discovered:
            line = f"• {channel['title']} — ID {channel['chat_id']}"
            if channel.get("link"):
                line += f"\n  {channel['link']}"
            lines.append(line)
    else:
        lines.append("")
        lines.append(
            "Чтобы узнать ID канала, добавьте бота администратором в канал — "
            "он пришлёт ID в этот чат."
        )
    return "\n".join(lines)


def _panel_text(user: dict) -> str:
    token = user.get("token") or ""
    base = get_settings().app.public_url.rstrip("/")
    url = _panel_url(token)
    lines = [
        "🖥 Панель управления",
        "",
        "Ссылка для быстрого входа в панель:",
    ]
    if url:
        lines.append(url)
    else:
        lines.append("не настроена")
    lines.append("")
    lines.append(f"Ссылка на панель: {base or 'не настроена'}")
    lines.append(f"Токен входа: {token or 'не указан'}")
    lines.append("")
    lines.append("Никому не передавайте ссылку: она открывает личный доступ.")
    return "\n".join(lines)



def _status_text(owner_id: int) -> str:
    data = journal.dashboard(owner_id)
    channels = data["channels"]
    robot = data["robot"]
    last = data["last_run"]
    plan = data["plan"]

    lines = [
        "📊 Статус робота",
        f"Каналы: {channels['total']} (активных {channels['active']})",
        f"Расписание: {'включено' if robot['schedule_enabled'] else 'выключено'}",
    ]
    if robot.get("next_run_at"):
        lines.append(f"Следующий запуск: {robot['next_run_at'].replace('T', ' в ')}")

    if last:
        lines.append(
            f"Последний запуск: {last['started_at'][:16].replace('-', '.')} — "
            f"{STATUS_LABELS.get(last['status'], last['status'])}"
        )
        lines.append(
            f"Каналов {last['channels_total']}, успешно {last['channels_sent']}, "
            f"ошибок {last['channels_failed']}"
        )
    else:
        lines.append("Последний запуск: ещё не было")

    lines.append(f"Контент-план: {plan['label']} ({plan['note'].lower()})")
    return "\n".join(lines)


def _plan_text(owner_id: int) -> str:
    data = journal.content_plan(owner_id)
    plan = data["plan"]
    items = data["items"]
    summary = data["summary"]

    lines = [
        "📅 Контент-план",
        f"Период: {plan['label']}",
        f"Статус: {plan['note']}",
        f"Материалов: {summary['items']}, успешно {summary['sent']}, ошибок {summary['failed']}",
    ]
    if items:
        lines.append("")
        for item in items[:6]:
            title = item["title"]
            if len(title) > 60:
                title = title[:57] + "…"
            lines.append(f"• {item['publish_date']} {item.get('time', '')} — {title}")
        if len(items) > 6:
            lines.append(f"…и ещё {len(items) - 6}")
    return "\n".join(lines)


def _journal_text(owner_id: int) -> str:
    rows = journal.publications(owner_id, limit=8)
    if not rows:
        return "📓 Журнал публикаций\n\nПубликаций пока нет."

    lines = ["📓 Журнал публикаций", ""]
    for row in rows:
        channel = row.get("channel_title") or f"Канал #{row['channel_id']}"
        status = journal.STATUS_LABELS.get(row["status"], row["status"])
        lines.append(f"• {row['publish_date']} — {channel}: {status}")
        if row["status"] == "failed" and row.get("error"):
            error = row["error"]
            if len(error) > 60:
                error = error[:57] + "…"
            lines.append(f"  {error}")
    return "\n".join(lines)


async def _run_text(owner_id: int) -> str:
    async with _run_lock:
        result = await publish_for_date(owner_id)
    # await asyncio.to_thread(notify_publication, result)
    status = result.get("status", "failed")
    if status in ("no_channels", "no_plan", "no_material", "no_plan_period"):
        return f"🚀 Запуск не выполнен: {STATUS_LABELS.get(status, status)}"

    lines = [
        f"🚀 Запуск #{result.get('run_id', '—')}",
        f"Статус: {STATUS_LABELS.get(status, status)}",
        f"Каналов: {result.get('total', 0)}",
        f"Успешно: {result.get('sent', 0)}",
        f"Ошибок: {result.get('failed', 0)}",
    ]
    if status == "partial":
        lines.append("Проверьте ошибки в панели: раздел «Ошибки».")
    return "\n".join(lines)


async def _verify_text(owner_id: int) -> str:
    from ..integrations.channels_check import verify_channels

    channels = storage.list_channels_for_owner(owner_id, active_only=True)
    if not channels:
        return "🔌 Проверка каналов\n\nНет доступных активных каналов."

    results = await verify_channels(channels)
    ok = sum(1 for item in results if item["status"] == "ok")
    lines = [
        "🔌 Проверка каналов",
        f"Доступно: {ok} из {len(results)}",
    ]
    for item in results:
        if item["status"] != "ok":
            lines.append(f"• {item['chat_id']}: {item.get('message') or item['status']}")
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
    await event.answer(new_text=answer, attachments=[])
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
        chat_id = event.chat_id
        settings = get_settings()
        record = storage.update_user_profile(
            user_id, getattr(user, "first_name", "") or "", getattr(user, "username", "") or ""
        )
        if settings.app.chief_admin_user_id and record and record.get("role") != "chief_admin":
            if user_id == settings.app.chief_admin_user_id:
                record = storage.bind_phone(user_id, settings.app.chief_admin_phone) or record
        if record is None or not record.get("has_access"):
            await event.send(_no_access_text(), attachments=[_contact_buttons()])
            return
        if normalize_phone(record.get("phone")) != normalize_phone(settings.app.chief_admin_phone) and record.get("role") == "chief_admin":
            await event.send(
                f"Подтвердите телефон {settings.app.chief_admin_phone}, чтобы привязать аккаунт.",
                attachments=[_contact_buttons()],
            )
        await event.send(_menu_text(record), attachments=[_menu_buttons(record)])

    @dp.message_created()
    async def on_message(event):
        message = event.message
        sender = message.sender
        user_id = sender.user_id if sender else None
        if user_id is None:
            return
        first_name = getattr(sender, "first_name", "") or ""
        username = getattr(sender, "username", "") or ""
        record = storage.update_user_profile(user_id, first_name, username)
        phone = _extract_phone(message)
        if phone:
            record = storage.bind_phone(user_id, phone) or record
            if record and record.get("has_access"):
                await event.send(
                    f"Телефон подтверждён: {record.get('phone')}",
                    attachments=[_menu_buttons(record)],
                )
            else:
                settings = get_settings()
                text = (
                    "Доступ не выдан. Обратитесь к администратору."
                    if normalize_phone(phone) != normalize_phone(settings.app.chief_admin_phone)
                    else "Телефон подтверждён, но доступ ещё не выдан."
                )
                await event.send(text)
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
                        await event.send(
                            "Аккаунт MAX привязан, но доступ куратора отозван. "
                            "Обратитесь к главному администратору."
                        )
                        return
                    await event.send(
                        "Аккаунт MAX привязан.",
                        attachments=[_menu_buttons(bound)],
                    )
                    return
                await event.send("Почта не найдена среди кураторов. Проверьте адрес или обратитесь к главному администратору.")
                return
            await event.send(_no_access_text())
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
            await event.send(_menu_text(record), attachments=[_menu_buttons(record)])
            return
        try:
            answer = await _dispatch(payload, record)
        except Exception as exc:
            logger.exception("Ошибка команды бота")
            answer = f"Не удалось выполнить действие: {exc}"
        await event.send(answer, attachments=[_menu_buttons(record)])

    @dp.message_callback()
    async def on_callback(event):
        user_id = event.callback.user.user_id
        sender = event.callback.user
        record = storage.update_user_profile(
            user_id, getattr(sender, "first_name", "") or "", getattr(sender, "username", "") or ""
        )
        if record is None or not record.get("has_access"):
            await event.answer(new_text=_no_access_text(), attachments=[])
            return
        payload = event.callback.payload or ""
        if await _handle_login_callback(payload, user_id, event):
            return
        panel_action = payload in ("panel", "reset_token")
        try:
            answer = await _dispatch(payload, record)
        except Exception as exc:
            logger.exception("Ошибка кнопки бота")
            answer = f"Не удалось выполнить действие: {exc}"
        attachments = [_panel_buttons()] if panel_action else [_menu_buttons(record)]
        await event.answer(new_text=answer, attachments=attachments)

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
