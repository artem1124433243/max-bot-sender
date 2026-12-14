import asyncio
import logging
from datetime import date
from pathlib import Path
from typing import Optional

from .. import storage
from ..integrations.channels_check import verify_channels
from ..integrations.max import send_markup_message, to_dict
from . import journal
from .content_plan import get_material_for_date

logger = logging.getLogger(__name__)

SEND_ATTEMPTS = 3
RETRY_DELAY = 2


async def _send_with_retry(chat_id: str, text: str, image_path: Optional[Path] = None) -> dict:
    result = {}
    for attempt in range(1, SEND_ATTEMPTS + 1):
        result = await send_markup_message(chat_id, text, image_path if image_path and image_path.is_file() else None)
        if result["ok"]:
            return result
        if attempt < SEND_ATTEMPTS:
            await asyncio.sleep(RETRY_DELAY)
    return result


async def publish_for_date(
    owner_id: int,
    publish_date: Optional[date] = None,
    channel_ids: Optional[list] = None,
    item_id: Optional[int] = None,
    text: Optional[str] = None,
    image: Optional[str] = None,
    title: Optional[str] = None,
) -> dict:
    publish_date = publish_date or date.today()
    target = publish_date.isoformat()

    material = get_material_for_date(owner_id, publish_date, item_id=item_id)
    if material["status"] != "ready" and not text:
        return material

    if material.get("publish_date"):
        target = str(material["publish_date"])[:10]

    channels = (
        storage.channels_by_ids_for_owner(owner_id, channel_ids)
        if channel_ids
        else storage.list_channels_for_owner(owner_id, active_only=True)
    )
    if not channels:
        return {"status": "no_channels", "message": "Нет доступных активных каналов"}

    checks = await verify_channels(channels)
    access = {str(item["chat_id"]): item for item in checks}

    if text:
        message_text = text
    else:
        message_text = material["title"] + "\n\n" + material["content"]

    image_name = image if image is not None else material.get("image") or ""
    from .uploads import image_path

    saved_image = image_path(image_name) if image_name else None

    run_id = storage.start_run(owner_id)

    sent = 0
    for channel in channels:
        publication_id = storage.create_publication(
            owner_id=owner_id,
            publish_date=target,
            content=message_text,
            channel_id=channel["id"],
            item_id=material.get("item_id") if material.get("status") == "ready" else None,
            image=image_name,
            image_name=material.get("image_name") or "",
        )
        check = access.get(str(channel["max_chat_id"])) or {
            "status": "error",
            "message": "Канал не проверен",
        }

        if check["status"] != "ok":
            error = check.get("message") or "Канал недоступен"
            storage.set_publication_status(owner_id, publication_id, "failed", error=error)
            storage.add_run_result(run_id, "failed", publication_id, channel["id"], error)
            continue

        result = await _send_with_retry(channel["max_chat_id"], message_text, saved_image)

        if result["ok"]:
            data = to_dict(result.get("data"))
            message_id = str(((data.get("message") or {}).get("mid") or ""))
            storage.set_publication_status(
                owner_id, publication_id, "sent", max_message_id=message_id
            )
            storage.add_run_result(run_id, "sent", publication_id, channel["id"], "Отправлено")
            sent += 1
        else:
            error = result.get("message", "")
            storage.set_publication_status(owner_id, publication_id, "failed", error=error)
            storage.add_run_result(run_id, "failed", publication_id, channel["id"], error)

    total = len(channels)
    if sent == total:
        run_status = "success"
    elif sent == 0:
        run_status = "failed"
    else:
        run_status = "partial"

    storage.finish_run(owner_id, run_id, run_status, total, sent, total - sent)

    journal_path = None
    try:
        journal_path = journal.save_journal_file(owner_id)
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
