import asyncio
import logging
from datetime import date

from maxapi import Dispatcher
from maxapi.types import BotCommand, ButtonsPayload, CallbackButton, LinkButton

from .. import storage
from ..config import get_settings
from ..integrations.max import get_bot
from . import journal
from .mailer import notify_publication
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


def _buttons():
    rows = [
        [
            CallbackButton(text="📊 Статус", payload="status"),
            CallbackButton(text="🚀 Запустить", payload="run"),
        ],
        [
            CallbackButton(text="📅 Контент-план", payload="plan"),
            CallbackButton(text="📓 Журнал", payload="journal"),
        ],
        [CallbackButton(text="🔌 Проверить каналы", payload="verify")],
    ]
    url = get_settings().app.public_url
    if url:
        rows.append([LinkButton(text="🖥 Открыть панель", url=url)])
    return ButtonsPayload(buttons=rows).pack()


def _menu_text() -> str:
    return (
        "Пульс — робот публикаций\n\n"
        "Управляйте рассылкой кнопками ниже или командами:\n"
        "/status — состояние робота\n"
        "/run — запустить рассылку\n"
        "/plan — контент-план\n"
        "/journal — последние публикации"
    )


def _status_text() -> str:
    data = journal.dashboard()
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


def _plan_text() -> str:
    data = journal.content_plan()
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
            lines.append(f"• {item['publish_date']} — {title}")
        if len(items) > 6:
            lines.append(f"…и ещё {len(items) - 6}")
    return "\n".join(lines)


def _journal_text() -> str:
    rows = journal.publications(limit=8)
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


async def _run_text() -> str:
    async with _run_lock:
        result = await publish_for_date()
    await asyncio.to_thread(notify_publication, result)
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
        lines.append("Проверьте ошибки в панели: /maxbot или раздел «Ошибки».")
    return "\n".join(lines)


async def _verify_text() -> str:
    from ..integrations.channels_check import verify_channels

    channels = storage.list_channels(active_only=True)
    if not channels:
        return "🔌 Проверка каналов\n\nВ реестре нет активных каналов."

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


async def _dispatch(payload: str) -> str:
    if payload == "status":
        return _status_text()
    if payload == "run":
        return await _run_text()
    if payload == "plan":
        return _plan_text()
    if payload == "journal":
        return _journal_text()
    if payload == "verify":
        return await _verify_text()
    return _menu_text()


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    @dp.bot_started()
    async def on_started(event):
        await event.send(_menu_text(), attachments=[_buttons()])

    @dp.message_created()
    async def on_message(event):
        text = (event.message.body.text if event.message.body else "") or ""
        command = text.strip().split()[0].lower() if text.strip() else ""
        command = command.split("@")[0]
        if command == "/run":
            payload = "run"
        elif command == "/status":
            payload = "status"
        elif command == "/plan":
            payload = "plan"
        elif command == "/journal":
            payload = "journal"
        else:
            await event.send(_menu_text(), attachments=[_buttons()])
            return
        try:
            answer = await _dispatch(payload)
        except Exception as exc:
            logger.exception("Ошибка команды бота")
            answer = f"Не удалось выполнить действие: {exc}"
        await event.send(answer, attachments=[_buttons()])

    @dp.message_callback()
    async def on_callback(event):
        payload = event.callback.payload or ""
        try:
            answer = await _dispatch(payload)
        except Exception as exc:
            logger.exception("Ошибка кнопки бота")
            answer = f"Не удалось выполнить действие: {exc}"
        await event.answer(new_text=answer, attachments=[_buttons()])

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
