import csv
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from .. import storage
from .uploads import save_image

COLUMNS = ("дата", "заголовок", "текст")


def parse_date(value: str) -> Optional[date]:
    value = str(value).strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def parse_publish_value(value: str) -> Optional[str]:
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) == 10:
        parsed = parse_date(text)
        return parsed.isoformat() if parsed else None
    try:
        return datetime.fromisoformat(text.replace("Z", "")).strftime("%Y-%m-%dT%H:%M")
    except ValueError:
        return None


def parse_cell_value(value) -> Optional[str]:
    if isinstance(value, datetime):
        if value.hour == 0 and value.minute == 0 and value.second == 0:
            return value.date().isoformat()
        return value.strftime("%Y-%m-%dT%H:%M")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            parsed_dt = datetime.strptime(text, fmt)
            if parsed_dt.hour == 0 and parsed_dt.minute == 0 and parsed_dt.second == 0:
                return parsed_dt.date().isoformat()
            return parsed_dt.strftime("%Y-%m-%dT%H:%M")
        except ValueError:
            pass
    parsed = parse_publish_value(text)
    if parsed is not None:
        return parsed
    parsed_date = parse_date(text)
    return parsed_date.isoformat() if parsed_date else None


def _read_rows(path: Path) -> list:
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        sheet = load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = [[cell or "" for cell in row] for row in sheet.iter_rows(values_only=True)]
    else:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = [[cell.strip() for cell in row] for row in csv.reader(fh, delimiter=";")]
    return [row for row in rows if any(str(cell).strip() for cell in row)]


def load_plan(owner_id: int, path: Optional[Path] = None, today: Optional[date] = None) -> dict:
    from ..config import get_settings

    path = Path(path or get_settings().plan.path)
    today = today or date.today()

    if not path.exists():
        return {"status": "not_found", "message": f"Файл контент-плана не найден: {path}"}

    rows = _read_rows(path)
    if not rows:
        return {"status": "bad_format", "message": "Файл пустой"}

    header = [str(cell).strip().lower() for cell in rows[0]]
    if not all(name in header for name in COLUMNS):
        return {
            "status": "bad_format",
            "message": "Нет столбцов «дата», «заголовок», «текст»",
            "details": {"header": [str(cell) for cell in rows[0]]},
        }
    cols = {name: header.index(name) for name in COLUMNS}

    items = []
    errors = []
    for line, row in enumerate(rows[1:], start=2):
        values = {name: str(row[cols[name]]).strip() if cols[name] < len(row) else "" for name in COLUMNS}
        raw_date = row[cols["дата"]] if cols["дата"] < len(row) else ""

        if not all(values.values()):
            errors.append({"line": line, "empty_fields": [name for name in COLUMNS if not values[name]]})
            continue

        publish_value = parse_cell_value(raw_date)
        if publish_value is None:
            errors.append({"line": line, "invalid_date": values["дата"]})
            continue

        items.append(
            {
                "publish_date": publish_value,
                "title": values["заголовок"],
                "content": values["текст"],
            }
        )

    if errors or not items:
        return {
            "status": "empty_fields",
            "message": "В контент-плане есть незаполненные или некорректные строки",
            "details": {"rows_with_errors": errors[:20]},
        }

    period_start = min(item["publish_date"][:10] for item in items)
    period_end = max(item["publish_date"][:10] for item in items)
    if not (period_start <= today.isoformat() <= period_end):
        return {
            "status": "outdated",
            "message": "Контент-план неактуален: текущая дата вне периода плана",
            "details": {"period_start": period_start, "period_end": period_end},
        }

    plan_id = storage.save_content_plan(
        owner_id=owner_id,
        period_start=period_start,
        period_end=period_end,
        items=items,
        source_file=path.name,
    )
    return {
        "status": "loaded",
        "message": "Контент-план загружен",
        "plan_id": plan_id,
        "details": {"period_start": period_start, "period_end": period_end, "items": len(items)},
    }


def parse_channel_ids(raw) -> Optional[list]:
    if raw is None:
        return None
    if isinstance(raw, str):
        values = [item.strip() for item in raw.split(",") if item.strip()]
    elif isinstance(raw, (list, tuple)):
        values = list(raw)
    else:
        return None
    result = []
    for value in values:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if number not in result:
            result.append(number)
    return result


def decode_item(item: dict) -> dict:
    raw = item.get("channel_ids") or ""
    item["channel_ids"] = [int(value) for value in str(raw).split(",") if value.strip().isdigit()]
    return item


def save_item_image(data: str, filename: str = "") -> Optional[dict]:
    if not data:
        return None
    return save_image(data, filename)


def get_material_for_date(
    owner_id: int,
    publish_date: Optional[date] = None,
    item_id: Optional[int] = None,
) -> dict:
    target = (publish_date or date.today()).isoformat()

    item = None
    if item_id:
        item = storage.get_plan_item(owner_id, item_id)
        if item is not None:
            target = str(item["publish_date"])[:10]
    if item is None:
        items = storage.get_plan_items(owner_id, target)
        if items:
            item = items[0]

    if item is not None:
        decode_item(item)
        raw_publish = str(item["publish_date"])
        if "T" in raw_publish:
            publish_at = raw_publish
        else:
            from ..config import get_settings

            schedule = get_settings().schedule
            publish_at = raw_publish + f"T{schedule.hour:02d}:{schedule.minute:02d}"
        return {
            "status": "ready",
            "message": "Материал на дату найден",
            "item_id": item["id"],
            "title": item["title"],
            "content": item["content"],
            "publish_date": raw_publish[:10],
            "publish_at": publish_at,
            "time": publish_at[11:16],
            "channel_ids": item["channel_ids"],
            "image": item.get("image") or "",
            "image_name": item.get("image_name") or "",
        }

    plans = storage.list_content_plans(owner_id)
    if not plans:
        return {"status": "no_plan", "message": "Активный контент-план не загружен", "publish_date": target}

    plan = plans[0]
    if not (plan["period_start"] <= target <= plan["period_end"]):
        return {
            "status": "no_plan_period",
            "message": "Контент-план не покрывает указанную дату",
            "publish_date": target,
            "details": {"period_start": plan["period_start"], "period_end": plan["period_end"]},
        }

    return {
        "status": "no_material",
        "message": "На указанную дату в контент-плане нет материала",
        "publish_date": target,
        "details": {"plan_id": plan["id"]},
    }
