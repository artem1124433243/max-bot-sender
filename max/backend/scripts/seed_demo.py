"""Демонстрационные данные для локальной разработки.

Заполняет реестр каналов, публикации и запуски так, как это сделал бы
реальный прогон рассылки: часть каналов успешна, часть завершилась ошибкой.
Запуск: python -m scripts.seed_demo
"""

from app import storage
from app.db import connect
from app.config import get_settings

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

YESTERDAY = ("2026-12-09 09:00:00", "2026-12-09 09:14:00")
TODAY = ("2026-12-10 09:00:00", "2026-12-10 09:17:00")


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


def main() -> None:
    storage.init_storage()

    if storage.list_channels():
        print("Реестр уже заполнен — данные не добавляю.")
        return

    channels = [
        {
            "id": storage.upsert_channel(title, chat_id, organization, email),
            "title": title,
        }
        for title, chat_id, organization, email in CHANNELS
    ]

    text = "Памятка для родителей: безопасность в интернете"

    for publish_date, (started_at, finished_at), with_errors in (
        ("2026-12-09", YESTERDAY, False),
        ("2026-12-10", TODAY, True),
    ):
        run_id = storage.start_run()
        sent = 0
        failed = 0

        for channel in channels:
            publication_id = storage.create_publication(publish_date, text, channel["id"])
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

    print(f"Готово: каналов {len(channels)}, запусков 2.")


if __name__ == "__main__":
    main()
