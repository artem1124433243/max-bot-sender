import csv
import io
import os
from datetime import date
from pathlib import Path
from typing import Optional

from .. import storage
from ..config import get_settings
from .schedule import next_run_at

MONTHS = [
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
]

STATUS_LABELS = {
    "sent": "Успешно",
    "failed": "Ошибка",
    "pending": "В очереди",
    "skipped": "Пропущено",
}


def _day_label(value: date) -> str:
    return f"{value.day} {MONTHS[value.month - 1]}"


def _period_label(start: date, end: date) -> str:
    if start.year == end.year and start.month == end.month:
        return f"{start.day} - {end.day} {MONTHS[end.month - 1]} {end.year}"
    return f"{_day_label(start)} {start.year} - {_day_label(end)} {end.year}"


def plan_info(plan: Optional[dict]) -> dict:
    if plan is None:
        return {
            "status": "missing",
            "label": "Нет плана",
            "note": "Контент-план не загружен",
        }

    start = date.fromisoformat(plan["period_start"])
    end = date.fromisoformat(plan["period_end"])
    today = date.today()

    if end < today:
        status = "expired"
        note = "План истёк, загрузите новый"
    elif start > today:
        status = "planned"
        note = f"План начнётся {_day_label(start)}"
    else:
        status = "actual"
        note = "Материалы на текущую неделю найдены"

    return {
        "id": plan["id"],
        "period_start": plan["period_start"],
        "period_end": plan["period_end"],
        "status": status,
        "label": _period_label(start, end),
        "note": note,
    }


def dashboard() -> dict:
    settings = get_settings()
    runs = storage.list_runs(limit=5)
    last_run = runs[0] if runs else None
    prev_run = runs[1] if len(runs) > 1 else None

    plan = storage.get_active_plan()
    info = plan_info(plan)
    if plan is not None:
        items = storage.list_plan_items_with_stats(plan["id"])
        info["items"] = len(items)

    today = date.today().isoformat()

    if last_run is not None and last_run["status"] == "running":
        robot_state = "processing"
    elif last_run is not None and last_run["started_at"][:10] == today:
        robot_state = "error" if last_run["channels_failed"] > 0 else "success"
    else:
        robot_state = "waiting"

    journal_date = last_run["started_at"][:10] if last_run else None
    journal_stats = storage.publications_stats(journal_date) if journal_date else {
        "total": 0,
        "sent": 0,
        "failed": 0,
    }

    return {
        "channels": {
            "total": storage.count_channels(active_only=False),
            "active": storage.count_channels(active_only=True),
        },
        "robot": {
            "state": robot_state,
            "schedule_enabled": settings.schedule.enabled,
            "next_run_at": next_run_at(settings.schedule.hour, settings.schedule.minute),
            "timezone": settings.app.timezone,
        },
        "last_run": last_run,
        "prev_run": prev_run,
        "plan": info,
        "journal": {
            "date": journal_date,
            "updated_at": last_run["finished_at"] if last_run else None,
            "publications": journal_stats["total"],
        },
        "publications": storage.publications_stats(today),
        "recent_runs": runs,
    }


def content_plan(status: Optional[str] = None) -> dict:
    plan = storage.get_active_plan()
    info = plan_info(plan)
    if plan is None:
        return {
            "plan": info,
            "items": [],
            "summary": {
                "items": 0,
                "channels": storage.count_channels(),
                "publications": 0,
                "sent": 0,
                "failed": 0,
            },
        }

    items = storage.list_plan_items_with_stats(plan["id"])
    settings = get_settings()
    item_time = f"{settings.schedule.hour:02d}:{settings.schedule.minute:02d}"
    for item in items:
        item["time"] = item_time
        if item["publications_failed"]:
            item["status"] = "failed"
        elif item["publications_sent"]:
            item["status"] = "sent"
        else:
            item["status"] = "pending"

    all_items = items
    if status in ("sent", "failed", "pending"):
        items = [item for item in items if item["status"] == status]

    return {
        "plan": info,
        "items": items,
        "summary": {
            "items": len(all_items),
            "channels": storage.count_channels(),
            "publications": sum(item["publications_total"] for item in all_items),
            "sent": sum(item["publications_sent"] or 0 for item in all_items),
            "failed": sum(item["publications_failed"] or 0 for item in all_items),
        },
    }


def publications(
    publish_date: Optional[str] = None,
    channel_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 100,
) -> list:
    return storage.list_publications(
        publish_date=publish_date,
        channel_id=channel_id,
        status=status,
        limit=limit,
    )


def export_csv(publish_date: Optional[str] = None, status: Optional[str] = None) -> str:
    rows = storage.list_publications(publish_date=publish_date, status=status, limit=10000)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Дата", "Канал", "Материал", "Статус", "Ошибка", "Отправлено"])
    for row in rows:
        writer.writerow(
            [
                row["publish_date"],
                row["channel_title"],
                row["item_title"] or "",
                STATUS_LABELS.get(row["status"], row["status"]),
                row["error"] or "",
                row["sent_at"] or "",
            ]
        )
    return "\ufeff" + buffer.getvalue()


def save_journal_file(path: Optional[Path] = None) -> str:
    target = Path(path or get_settings().journal.path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".tmp")
    temp.write_text(export_csv(), encoding="utf-8", newline="")
    os.replace(temp, target)
    return str(target)


def _build_logs(run: dict, results: list) -> list:
    logs = []

    if run.get("finished_at"):
        logs.append(
            {
                "time": run["finished_at"],
                "message": (
                    f"Журнал сформирован: каналов {run['channels_total']}, "
                    f"успешно {run['channels_sent']}, ошибок {run['channels_failed']}"
                ),
                "level": "info",
            }
        )

    for item in results:
        if item["status"] == "failed":
            title = item.get("channel_title") or f"Канал #{item.get('channel_id')}"
            logs.append(
                {
                    "time": item["created_at"],
                    "message": f"{title} — недоступен: {item.get('message') or 'ошибка'}",
                    "level": "error",
                }
            )

    material = next((item["material_title"] for item in results if item.get("material_title")), None)
    if material:
        logs.append(
            {"time": run["started_at"], "message": f"Нашёл материал: {material}", "level": "info"}
        )

    logs.append({"time": run["started_at"], "message": "Проверил контент-план", "level": "info"})
    logs.append({"time": run["started_at"], "message": "Робот запустился", "level": "info"})
    return logs


def runs(
    limit: int = 50,
    period_days: Optional[int] = None,
    status: Optional[str] = None,
    query: Optional[str] = None,
) -> list:
    return storage.list_runs(limit=limit, period_days=period_days, status=status, query=query)


def run_details(run_id: int) -> Optional[dict]:
    data = storage.get_run(run_id)
    if data is None:
        return None
    data["results"] = storage.list_run_results(run_id)
    data["logs"] = _build_logs(data, data["results"])
    return data
