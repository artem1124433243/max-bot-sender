from datetime import date, datetime, timedelta

from app import storage
from app.config import get_settings
from app.db import connect

CHANNELS = [
    ("Школа N123", "700000001", "МАОУ СОШ 123", "curator123@example.ru"),
    ("Школа N172", "700000002", "МАОУ СОШ 172", "curator172@example.ru"),
    ("Школа N45", "700000003", "МБОУ СОШ 45", "curator45@example.ru"),
    ("Лицей N7", "700000004", "МАОУ Лицей 7", "curator7@example.ru"),
    ("Гимназия N12", "700000005", "МАОУ Гимназия 12", "curator12@example.ru"),
    ("Школа N88", "700000006", "МБОУ СОШ 88", "curator88@example.ru"),
    ("Школа N201", "700000007", "МАОУ СОШ 201", "curator201@example.ru"),
    ("Школа N34", "700000008", "МБОУ СОШ 34", "curator34@example.ru"),
]

ERRORS = {
    "Школа N172": "Не удалось получить доступ к каналу: бот не добавлен в чат",
    "Лицей N7": "Канал не найден в MAX",
    "Школа N34": "Превышено время ожидания ответа MAX API",
}

PLAN_ITEMS = [
    ("Памятка для родителей: безопасность в интернете", "Рассказываем о правилах безопасного поведения детей в сети."),
    ("Единый день безопасности дорожного движения", "Материалы для классного часа о правилах дорожного движения."),
    ("Профориентация: день открытых дверей", "Приглашаем старшеклассников на день открытых дверей."),
    ("Родительское собрание: итоги недели", "Ключевые вопросы и время проведения собрания."),
    ("Школьная олимпиада: результаты", "Поздравляем победителей и призёров олимпиады."),
]


def set_run_dates(run_id: int, started_at: str, finished_at: str) -> None:
    settings = get_settings()
    conn = connect(settings.db.path)
    try:
        conn.execute(
            "UPDATE runs SET started_at = ?, finished_at = ? WHERE id = ?",
            (started_at, finished_at, run_id),
        )
        conn.commit()
    finally:
        conn.close()


def seed_plan() -> list:
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    items = []
    for index, (title, content) in enumerate(PLAN_ITEMS):
        publish_date = monday + timedelta(days=index)
        items.append(
            {
                "publish_date": publish_date.isoformat(),
                "title": title,
                "content": content,
            }
        )
    storage.save_content_plan(
        items[0]["publish_date"],
        items[-1]["publish_date"],
        items,
        source_file="seed",
    )
    return storage.list_plan_items_with_stats(storage.get_active_plan()["id"])


def seed_run(channels: list, publish_date: str, started_at: str, finished_at: str, with_errors: bool, item_id):
    run_id = storage.start_run()
    sent = 0
    failed = 0

    for channel in channels:
        text = PLAN_ITEMS[0][0]
        publication_id = storage.create_publication(publish_date, text, channel["id"], item_id)
        error = ERRORS.get(channel["title"]) if with_errors else None

        if error:
            storage.set_publication_status(publication_id, "failed", error=error)
            storage.add_run_result(run_id, "failed", publication_id, channel["id"], error)
            failed += 1
        else:
            storage.set_publication_status(
                publication_id, "sent", max_message_id=str(publication_id + 1000)
            )
            storage.add_run_result(run_id, "sent", publication_id, channel["id"], "Отправлено")
            sent += 1

    status = "success" if failed == 0 else "partial"
    storage.finish_run(run_id, status, len(channels), sent, failed)
    set_run_dates(run_id, started_at, finished_at)


def main() -> None:
    storage.init_storage()

    if storage.list_channels():
        print("Реестр уже заполнен — данные не добавляю.")
        return

    channels = [
        {"id": storage.upsert_channel(title, chat_id, organization, email), "title": title}
        for title, chat_id, organization, email in CHANNELS
    ]

    items = seed_plan()
    today = date.today()
    today_item = next(
        (item for item in items if item["publish_date"] == today.isoformat()),
        items[0],
    )

    yesterday = today - timedelta(days=1)
    seed_run(
        channels,
        yesterday.isoformat(),
        f"{yesterday.isoformat()} 09:00:00",
        f"{yesterday.isoformat()} 09:14:00",
        False,
        None,
    )
    seed_run(
        channels,
        today.isoformat(),
        f"{today.isoformat()} 09:00:00",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        True,
        today_item["id"],
    )

    print(f"Готово: каналов {len(channels)}, план {len(items)} публикаций, запусков 2.")


if __name__ == "__main__":
    main()
