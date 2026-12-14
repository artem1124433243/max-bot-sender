import csv
import re
from pathlib import Path
from typing import Optional

from .. import storage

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
