import asyncio
import logging
from datetime import date
from typing import Optional

from .. import storage
from ..integrations.channels_check import verify_channels
from ..integrations.max import send_message, to_dict
from . import journal
from .content_plan import get_material_for_date

logger = logging.getLogger(__name__)

SEND_ATTEMPTS = 3
RETRY_DELAY = 2


async def _send_with_retry(chat_id: str, text: str) -> dict:
    result = {}
    for attempt in range(1, SEND_ATTEMPTS + 1):
        result = await send_message(chat_id, text)
        if result["ok"]:
            return result
        if attempt < SEND_ATTEMPTS:
            await asyncio.sleep(RETRY_DELAY)
    return result


async def publish_for_date(publish_date: Optional[date] = None) -> dict:
    publish_date = publish_date or date.today()
    target = publish_date.isoformat()

    material = get_material_for_date(publish_date)
    if material["status"] != "ready":
        return material

    channels = storage.list_channels(active_only=True)
    if not channels:
        return {"status": "no_channels", "message": "В реестре нет активных каналов"}

    checks = await verify_channels(channels)
    access = {str(item["chat_id"]): item for item in checks}

    text = material["title"] + "\n\n" + material["content"]
    run_id = storage.start_run()

    sent = 0
    for channel in channels:
        publication_id = storage.create_publication(target, text, channel["id"], material.get("item_id"))
        check = access.get(str(channel["max_chat_id"])) or {
            "status": "error",
            "message": "Канал не проверен",
        }

        if check["status"] != "ok":
            error = check.get("message") or "Канал недоступен"
            storage.set_publication_status(publication_id, "failed", error=error)
            storage.add_run_result(run_id, "failed", publication_id, channel["id"], error)
            continue

        result = await _send_with_retry(channel["max_chat_id"], text)

        if result["ok"]:
            data = to_dict(result.get("data"))
            message_id = str(((data.get("message") or {}).get("mid") or ""))
            storage.set_publication_status(publication_id, "sent", max_message_id=message_id)
            storage.add_run_result(run_id, "sent", publication_id, channel["id"], "Отправлено")
            sent += 1
        else:
            error = result.get("message", "")
            storage.set_publication_status(publication_id, "failed", error=error)
            storage.add_run_result(run_id, "failed", publication_id, channel["id"], error)

    total = len(channels)
    if sent == total:
        run_status = "success"
    elif sent == 0:
        run_status = "failed"
    else:
        run_status = "partial"

    storage.finish_run(run_id, run_status, total, sent, total - sent)

    journal_path = None
    try:
        journal_path = journal.save_journal_file()
    except Exception:
        logger.exception("Не удалось сохранить журнал публикаций")

    return {
        "status": run_status,
        "run_id": run_id,
        "publish_date": target,
        "total": total,
        "sent": sent,
        "failed": total - sent,
        "journal_path": journal_path,
    }
