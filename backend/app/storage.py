from datetime import date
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


def count_channels(active_only: bool = True) -> int:
    sql = "SELECT COUNT(*) AS total FROM channels"
    if active_only:
        sql += " WHERE is_active = 1"
    return _query(sql)[0]["total"]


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


def add_plan_item(plan_id: int, publish_date: str, title: str, content: str) -> int:
    conn = connect(settings.db.path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO content_plan_items (plan_id, publish_date, title, content)
            VALUES (?, ?, ?, ?)
            """,
            (plan_id, publish_date, title, content),
        )
        conn.execute(
            """
            UPDATE content_plans
            SET period_start = MIN(period_start, ?),
                period_end = MAX(period_end, ?)
            WHERE id = ?
            """,
            (publish_date, publish_date, plan_id),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_active_plan() -> Optional[dict]:
    rows = _query("SELECT * FROM content_plans WHERE is_active = 1 ORDER BY id DESC LIMIT 1")
    return rows[0] if rows else None


def list_plan_items_with_stats(plan_id: int) -> list:
    return _query(
        """
        SELECT items.*,
               COUNT(publications.id) AS publications_total,
               SUM(CASE WHEN publications.status = 'sent' THEN 1 ELSE 0 END) AS publications_sent,
               SUM(CASE WHEN publications.status = 'failed' THEN 1 ELSE 0 END) AS publications_failed
        FROM content_plan_items AS items
        LEFT JOIN publications ON publications.item_id = items.id
        WHERE items.plan_id = ?
        GROUP BY items.id
        ORDER BY items.publish_date, items.id
        """,
        (plan_id,),
    )


def publications_stats(publish_date: Optional[str] = None) -> dict:
    sql = """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END) AS sent,
               SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed
        FROM publications
    """
    params = ()
    if publish_date:
        sql += " WHERE publish_date = ?"
        params = (publish_date,)
    row = _query(sql, params)[0]
    return {
        "total": row["total"] or 0,
        "sent": row["sent"] or 0,
        "failed": row["failed"] or 0,
    }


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
            sent_at = CASE WHEN ? = 'sent' THEN datetime('now', 'localtime') ELSE sent_at END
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
        SELECT publications.*, channels.title AS channel_title,
               content_plan_items.title AS item_title
        FROM publications
        JOIN channels ON channels.id = publications.channel_id
        LEFT JOIN content_plan_items ON content_plan_items.id = publications.item_id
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
        SET finished_at = datetime('now', 'localtime'),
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


def _date_filter(value: str) -> Optional[str]:
    value = value.strip()
    if len(value) == 10 and value[4] == "-":
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
    if len(value) == 10 and value[2] == ".":
        try:
            return date.fromisoformat(f"{value[6:10]}-{value[3:5]}-{value[0:2]}").isoformat()
        except ValueError:
            return None
    return None


def list_runs(
    limit: int = 50,
    period_days: Optional[int] = None,
    status: Optional[str] = None,
    query: Optional[str] = None,
) -> list:
    sql = "SELECT * FROM runs WHERE 1 = 1"
    params = []
    if period_days:
        sql += " AND started_at >= datetime('now', ?)"
        params.append(f"-{int(period_days)} days")
    if status == "ok":
        sql += " AND channels_failed = 0"
    elif status == "errors":
        sql += " AND channels_failed > 0"
    if query:
        value = query.strip()
        if value.isdigit():
            sql += " AND id = ?"
            params.append(int(value))
        else:
            target = _date_filter(value)
            if target:
                sql += " AND started_at LIKE ?"
                params.append(f"{target}%")
            else:
                sql += " AND 0"
    sql += " ORDER BY started_at DESC, id DESC LIMIT ?"
    params.append(limit)
    return _query(sql, tuple(params))


def get_run(run_id: int) -> Optional[dict]:
    rows = _query("SELECT * FROM runs WHERE id = ?", (run_id,))
    return rows[0] if rows else None


def list_run_results(run_id: int) -> list:
    return _query(
        """
        SELECT run_results.*, channels.title AS channel_title,
               publications.content AS publication_content,
               content_plan_items.title AS material_title,
               content_plan_items.id AS item_id
        FROM run_results
        LEFT JOIN channels ON channels.id = run_results.channel_id
        LEFT JOIN publications ON publications.id = run_results.publication_id
        LEFT JOIN content_plan_items ON content_plan_items.id = publications.item_id
        WHERE run_results.run_id = ?
        ORDER BY run_results.id
        """,
        (run_id,),
    )


def list_run_publications(run_id: int) -> list:
    return _query(
        """
        SELECT publications.*, channels.title AS channel_title
        FROM publications
        JOIN channels ON channels.id = publications.channel_id
        WHERE publications.id IN (
            SELECT publication_id FROM run_results WHERE run_id = ? AND publication_id IS NOT NULL
        )
        ORDER BY publications.id
        """,
        (run_id,),
    )
