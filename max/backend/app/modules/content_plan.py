import csv
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from .. import storage

COLUMNS = ("дата", "заголовок", "текст")


def parse_date(value: str) -> Optional[date]:
    value = str(value).strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def _read_rows(path: Path) -> list:
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        sheet = load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = [[cell or "" for cell in row] for row in sheet.iter_rows(values_only=True)]
    else:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = [[cell.strip() for cell in row] for row in csv.reader(fh, delimiter=";")]
    return [row for row in rows if any(str(cell).strip() for cell in row)]


def load_plan(path: Optional[Path] = None, today: Optional[date] = None) -> dict:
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

        if not all(values.values()):
            errors.append({"line": line, "empty_fields": [name for name in COLUMNS if not values[name]]})
            continue

        item_date = parse_date(values["дата"])
        if item_date is None:
            errors.append({"line": line, "invalid_date": values["дата"]})
            continue

        items.append(
            {
                "publish_date": item_date.isoformat(),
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

    period_start = min(item["publish_date"] for item in items)
    period_end = max(item["publish_date"] for item in items)
    if not (period_start <= today.isoformat() <= period_end):
        return {
            "status": "outdated",
            "message": "Контент-план неактуален: текущая дата вне периода плана",
            "details": {"period_start": period_start, "period_end": period_end},
        }

    plan_id = storage.save_content_plan(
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


def get_material_for_date(publish_date: Optional[date] = None) -> dict:
    target = (publish_date or date.today()).isoformat()

    items = storage.get_plan_items(target)
    if items:
        item = items[0]
        return {
            "status": "ready",
            "message": "Материал на дату найден",
            "item_id": item["id"],
            "title": item["title"],
            "content": item["content"],
            "publish_date": target,
        }

    plans = storage.list_content_plans()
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
