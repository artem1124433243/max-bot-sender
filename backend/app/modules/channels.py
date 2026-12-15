import csv
import re
from pathlib import Path
from typing import Optional

from .. import storage
from ..errors import ChannelError

TITLE_NAMES = ("название", "title", "канал")
ID_NAMES = ("идентификатор", "id", "chat_id", "max_chat_id")
ORG_NAMES = ("организация", "organization", "учреждение")
CURATOR_NAMES = ("куратор", "curator", "email", "почта")

CHAT_ID_RE = re.compile(r"^-?\d+$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _read_rows(path: Path) -> list:
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        sheet = load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = [[cell or "" for cell in row] for row in sheet.iter_rows(values_only=True)]
    else:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = [[cell.strip() for cell in row] for row in csv.reader(fh, delimiter=";")]
    return [row for row in rows if any(str(cell).strip() for cell in row)]


def _find_col(header: list, names: tuple) -> Optional[int]:
    for idx, cell in enumerate(header):
        if str(cell).strip().lower() in names:
            return idx
    return None


def _cell(row: list, idx: Optional[int]) -> str:
    return str(row[idx]).strip() if idx is not None and idx < len(row) else ""


def validate_channel(
    title: str, max_chat_id: str, curator_email: str = "", link: str = ""
) -> Optional[str]:
    if not title:
        return "Укажите название канала"
    if not max_chat_id and not link:
        return "Укажите ссылку на канал или ID канала"
    if max_chat_id and not CHAT_ID_RE.match(max_chat_id):
        return "Идентификатор канала должен быть числом"
    if curator_email and not EMAIL_RE.match(curator_email):
        return "Некорректный email куратора"
    if link and not re.match(r"^https?://", link):
        return "Ссылка на канал должна начинаться с http:// или https://"
    return None


def _normalize_link(link: str) -> str:
    return (link or "").strip().rstrip("/").lower()


def _resolve_link(link: str) -> Optional[dict]:
    value = _normalize_link(link)
    if not value:
        return None
    for item in storage.list_discovered_channels():
        if _normalize_link(item.get("link") or "") == value:
            return item
    return None


def _link_error() -> ChannelError:
    return ChannelError(
        "Не удалось определить ID по ссылке: MAX не отдаёт ID канала по ссылке. "
        "Добавьте бота администратором в канал — ID появится в разделе «Найдены ботом»."
    )


def load_registry(path: Optional[Path] = None) -> dict:
    from ..config import get_settings

    path = Path(path or get_settings().registry.path)

    if not path.exists():
        return {"status": "not_found", "message": f"Файл реестра каналов не найден: {path}"}

    rows = _read_rows(path)
    if not rows:
        return {"status": "bad_format", "message": "Файл реестра пуст"}

    header = rows[0]
    title_col = _find_col(header, TITLE_NAMES)
    id_col = _find_col(header, ID_NAMES)
    if title_col is None or id_col is None:
        return {"status": "bad_format", "message": "Нет столбцов «название» и «идентификатор»"}

    org_col = _find_col(header, ORG_NAMES)
    curator_col = _find_col(header, CURATOR_NAMES)

    channels = []
    errors = []
    seen_ids = set()

    for line, row in enumerate(rows[1:], start=2):
        title = _cell(row, title_col)
        chat_id = _cell(row, id_col)
        organization = _cell(row, org_col)
        curator = _cell(row, curator_col)

        if not title:
            errors.append({"line": line, "field": "название"})
        elif not chat_id or not CHAT_ID_RE.match(chat_id):
            errors.append({"line": line, "field": "идентификатор", "value": chat_id})
        elif chat_id in seen_ids:
            errors.append({"line": line, "field": "идентификатор", "value": chat_id, "duplicate": True})
        elif curator and not EMAIL_RE.match(curator):
            errors.append({"line": line, "field": "куратор", "value": curator})
        else:
            seen_ids.add(chat_id)
            channels.append(
                {
                    "title": title,
                    "max_chat_id": chat_id,
                    "organization": organization,
                    "curator_email": curator,
                }
            )

    if errors or not channels:
        return {
            "status": "invalid_rows",
            "message": "В реестре есть некорректные или незаполненные записи",
            "details": {"rows_with_errors": errors[:20]},
        }

    for ch in channels:
        storage.upsert_channel(
            title=ch["title"],
            max_chat_id=ch["max_chat_id"],
            organization=ch["organization"],
            curator_email=ch["curator_email"],
        )

    return {"status": "loaded", "message": "Реестр каналов загружен", "details": {"channels": len(channels)}}


def add_channel(payload: dict) -> dict:
    title = (payload.get("title") or "").strip()
    max_chat_id = (payload.get("max_chat_id") or "").strip()
    link = (payload.get("link") or "").strip()
    organization = (payload.get("organization") or "").strip()
    curator_email = (payload.get("curator_email") or "").strip()
    error = validate_channel(title, max_chat_id, curator_email, link)
    if error:
        raise ChannelError(error)
    if not max_chat_id:
        found = _resolve_link(link)
        if found is None:
            raise _link_error()
        max_chat_id = str(found["chat_id"])
        link = found.get("link") or link
    if any(item["max_chat_id"] == max_chat_id for item in storage.list_channels()):
        raise ChannelError("Канал с таким идентификатором уже есть в реестре")
    channel_id = storage.add_channel(
        title, max_chat_id, organization, curator_email, link=link
    )
    return {"status": "created", "item": storage.get_channel(channel_id)}


def edit_channel(channel_id: int, payload: dict) -> dict:
    current = storage.get_channel(channel_id)
    if current is None:
        raise ChannelError("Канал не найден")
    title = (payload.get("title", current["title"]) or "").strip()
    max_chat_id = (payload.get("max_chat_id", current["max_chat_id"]) or "").strip()
    link = (payload.get("link", current.get("link") or "") or "").strip()
    organization = (payload.get("organization", current.get("organization") or "") or "").strip()
    curator_email = (payload.get("curator_email", current.get("curator_email") or "") or "").strip()
    error = validate_channel(title, max_chat_id, curator_email, link)
    if error:
        raise ChannelError(error)
    if not max_chat_id:
        found = _resolve_link(link)
        if found is None:
            raise _link_error()
        max_chat_id = str(found["chat_id"])
        link = found.get("link") or link
    duplicate = next(
        (
            item
            for item in storage.list_channels()
            if item["max_chat_id"] == max_chat_id and item["id"] != channel_id
        ),
        None,
    )
    if duplicate is not None:
        raise ChannelError("Канал с таким идентификатором уже есть в реестре")
    active = payload.get("is_active", current.get("is_active", 1))
    item = storage.update_channel(
        channel_id, title, max_chat_id, organization, curator_email, int(bool(active)), link=link
    )
    return {"status": "updated", "item": item}


def promote_discovered(chat_id: str) -> dict:
    found = storage.get_discovered_channel(chat_id)
    if found is None:
        raise ChannelError("Канал не найден среди обнаруженных ботом")
    existing = next(
        (item for item in storage.list_channels() if item["max_chat_id"] == str(found["chat_id"])),
        None,
    )
    if existing is not None:
        storage.delete_discovered_channel(chat_id)
        return {"status": "exists", "item": existing}
    channel_id = storage.add_channel(
        found["title"],
        str(found["chat_id"]),
        link=found.get("link") or "",
    )
    storage.delete_discovered_channel(chat_id)
    return {"status": "created", "item": storage.get_channel(channel_id)}


def toggle_channel(channel_id: int, active: bool) -> dict:
    current = storage.get_channel(channel_id)
    if current is None:
        raise ChannelError("Канал не найден")
    return {"status": "updated", "item": storage.set_channel_active(channel_id, active)}


def delete_channel(channel_id: int, owner_id: Optional[int] = None) -> dict:
    current = storage.get_channel(channel_id)
    if current is None:
        raise ChannelError("Канал не найден")
    owner = storage.get_user_by_id(owner_id) if owner_id is not None else None
    if owner is not None and not storage.is_chief(owner):
        if storage.channel_in_use(channel_id) or storage.channel_curator_count(channel_id) > 1:
            storage.remove_curator_channel(owner_id, channel_id)
            return {"status": "unlinked"}
        storage.remove_curator_channel(owner_id, channel_id)
        storage.delete_channel(channel_id)
        return {"status": "deleted"}
    if storage.channel_in_use(channel_id):
        raise ChannelError("Канал уже участвовал в публикациях — отключите его вместо удаления")
    storage.delete_channel(channel_id)
    return {"status": "deleted"}


def channel_ids_exist(channel_ids: Optional[list]) -> bool:
    if not channel_ids:
        return True
    existing = {item["id"] for item in storage.list_channels()}
    return all(int(channel_id) in existing for channel_id in channel_ids)
