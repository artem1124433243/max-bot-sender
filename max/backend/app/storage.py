from typing import Optional

from .config import get_settings
from .db import connect, init_db

settings = get_settings()


def init_storage() -> None:
    init_db(settings.db.path)


def _execute(sql: str, params: tuple = ()) -> int:
    conn = connect(settings.db.path)
    try:
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def _query(sql: str, params: tuple = ()) -> list:
    conn = connect(settings.db.path)
    try:
        return [dict(row) for row in conn.execute(sql, params)]
    finally:
        conn.close()


def add_channel(title: str, max_chat_id: str, organization: str = "", curator_email: str = "") -> int:
    return _execute(
        """
        INSERT INTO channels (title, max_chat_id, organization, curator_email)
        VALUES (?, ?, ?, ?)
        """,
        (title, max_chat_id, organization, curator_email),
    )


def get_channel(channel_id: int) -> Optional[dict]:
    rows = _query("SELECT * FROM channels WHERE id = ?", (channel_id,))
    return rows[0] if rows else None


def list_channels(active_only: bool = False) -> list:
    sql = "SELECT * FROM channels"
    if active_only:
        sql += " WHERE is_active = 1"
    return _query(sql + " ORDER BY title")


def upsert_channel(title: str, max_chat_id: str, organization: str = "", curator_email: str = "") -> int:
    conn = connect(settings.db.path)
    try:
        conn.execute(
            """
            INSERT INTO channels (title, max_chat_id, organization, curator_email)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(max_chat_id) DO UPDATE SET
                title = excluded.title,
                organization = excluded.organization,
                curator_email = excluded.curator_email
            """,
            (title, max_chat_id, organization, curator_email),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id FROM channels WHERE max_chat_id = ?", (max_chat_id,)
        ).fetchone()
        return row["id"] if row else 0
    finally:
        conn.close()


def save_content_plan(
    period_start: str,
    period_end: str,
    items: list,
    source_file: str = "",
) -> int:
    conn = connect(settings.db.path)
    try:
        conn.execute("UPDATE content_plans SET is_active = 0")
        cursor = conn.execute(
            """
            INSERT INTO content_plans (period_start, period_end, source_file)
            VALUES (?, ?, ?)
            """,
            (period_start, period_end, source_file),
        )
        plan_id = cursor.lastrowid
        conn.executemany(
            """
            INSERT INTO content_plan_items (plan_id, publish_date, title, content)
            VALUES (?, ?, ?, ?)
            """,
            [
                (plan_id, item["publish_date"], item["title"], item["content"])
                for item in items
            ],
        )
        conn.commit()
        return plan_id
    finally:
        conn.close()


def list_content_plans() -> list:
    return _query("SELECT * FROM content_plans ORDER BY period_start DESC")


def get_plan_items(publish_date: str) -> list:
    return _query(
        """
        SELECT items.*
        FROM content_plan_items AS items
        JOIN content_plans AS plans ON plans.id = items.plan_id
        WHERE plans.is_active = 1 AND items.publish_date = ?
        ORDER BY items.id
        """,
        (publish_date,),
    )


def create_publication(
    publish_date: str,
    content: str,
    channel_id: int,
    item_id: Optional[int] = None,
) -> int:
    return _execute(
        """
        INSERT INTO publications (publish_date, content, channel_id, item_id)
        VALUES (?, ?, ?, ?)
        """,
        (publish_date, content, channel_id, item_id),
    )


def set_publication_status(
    publication_id: int,
    status: str,
    error: str = "",
    max_message_id: str = "",
) -> None:
    _execute(
        """
        UPDATE publications
        SET status = ?,
            error = ?,
            max_message_id = ?,
            sent_at = CASE WHEN ? = 'sent' THEN datetime('now') ELSE sent_at END
        WHERE id = ?
        """,
        (status, error, max_message_id, status, publication_id),
    )


def list_publications(
    publish_date: Optional[str] = None,
    channel_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 100,
) -> list:
    sql = """
        SELECT publications.*, channels.title AS channel_title
        FROM publications
        JOIN channels ON channels.id = publications.channel_id
        WHERE 1 = 1
    """
    params = []
    if publish_date:
        sql += " AND publications.publish_date = ?"
        params.append(publish_date)
    if channel_id:
        sql += " AND publications.channel_id = ?"
        params.append(channel_id)
    if status:
        sql += " AND publications.status = ?"
        params.append(status)
    sql += " ORDER BY publications.publish_date DESC, publications.id DESC LIMIT ?"
    params.append(limit)
    return _query(sql, tuple(params))


def start_run() -> int:
    return _execute("INSERT INTO runs DEFAULT VALUES")


def finish_run(
    run_id: int,
    status: str,
    channels_total: int = 0,
    channels_sent: int = 0,
    channels_failed: int = 0,
    note: str = "",
) -> None:
    _execute(
        """
        UPDATE runs
        SET finished_at = datetime('now'),
            status = ?,
            channels_total = ?,
            channels_sent = ?,
            channels_failed = ?,
            note = ?
        WHERE id = ?
        """,
        (status, channels_total, channels_sent, channels_failed, note, run_id),
    )


def add_run_result(
    run_id: int,
    status: str,
    publication_id: Optional[int] = None,
    channel_id: Optional[int] = None,
    message: str = "",
) -> int:
    return _execute(
        """
        INSERT INTO run_results (run_id, publication_id, channel_id, status, message)
        VALUES (?, ?, ?, ?, ?)
        """,
        (run_id, publication_id, channel_id, status, message),
    )


def list_runs(limit: int = 50) -> list:
    return _query("SELECT * FROM runs ORDER BY started_at DESC, id DESC LIMIT ?", (limit,))


def get_run(run_id: int) -> Optional[dict]:
    rows = _query("SELECT * FROM runs WHERE id = ?", (run_id,))
    return rows[0] if rows else None


def list_run_results(run_id: int) -> list:
    return _query(
        """
        SELECT run_results.*, channels.title AS channel_title
        FROM run_results
        LEFT JOIN channels ON channels.id = run_results.channel_id
        WHERE run_results.run_id = ?
        ORDER BY run_results.id
        """,
        (run_id,),
    )
