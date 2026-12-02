from .max import get_chat, get_membership, to_dict


def _status(result: dict) -> str:
    if result["ok"]:
        return "ok"
    if result.get("code") == 404:
        return "not_found"
    if result.get("code") == 403:
        return "no_rights"
    return "error"


async def verify_channel(chat_id: str) -> dict:
    chat_result = await get_chat(chat_id)
    status = _status(chat_result)
    if status != "ok":
        return {"chat_id": chat_id, "status": status, "message": chat_result.get("message", "")}

    chat = to_dict(chat_result["data"])
    if chat.get("status") in ("removed", "left"):
        return {"chat_id": chat_id, "status": "removed", "message": "Бот удалён из канала"}
    if chat.get("status") == "closed":
        return {"chat_id": chat_id, "status": "closed", "message": "Чат закрыт"}

    member_result = await get_membership(chat_id)
    status = _status(member_result)
    if status != "ok":
        return {"chat_id": chat_id, "status": status, "message": member_result.get("message", "")}

    member = to_dict(member_result["data"])
    if member.get("is_owner") or member.get("is_admin"):
        return {
            "chat_id": chat_id,
            "status": "ok",
            "message": "Канал доступен",
            "title": chat.get("title") or chat.get("name"),
        }
    return {"chat_id": chat_id, "status": "no_rights", "message": "Бот не имеет прав на публикацию"}


async def verify_channels(channels: list) -> list:
    results = []
    for channel in channels:
        result = await verify_channel(channel["max_chat_id"])
        result["channel_id"] = channel["id"]
        result["title"] = channel["title"]
        results.append(result)
    return results
