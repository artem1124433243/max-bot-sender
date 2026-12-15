import re
import secrets
import sqlite3
from pathlib import Path

from .config import get_settings

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def normalize_phone(value: str | None) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    return f"+{digits}" if digits else ""


def new_token() -> str:
    return secrets.token_urlsafe(24)


def connect(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _columns(conn: sqlite3.Connection, table: str) -> set:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    return bool(
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
    )


def ensure_chief_admin(conn: sqlite3.Connection, settings=None) -> int:
    settings = settings or get_settings()
    phone = normalize_phone(settings.app.chief_admin_phone)
    configured_token = settings.app.chief_admin_token.strip()
    user_id = settings.app.chief_admin_user_id

    row = conn.execute(
        "SELECT * FROM bot_users WHERE phone = ? OR role = 'chief_admin' ORDER BY CASE WHEN phone = ? THEN 0 ELSE 1 END, id LIMIT 1",
        (phone, phone),
    ).fetchone()

    if row is None:
        token = configured_token or new_token()
        cursor = conn.execute(
            """
            INSERT INTO bot_users
                (user_id, phone, first_name, username, token, role, has_access, token_custom)
            VALUES (?, ?, ?, ?, ?, 'chief_admin', 1, 0)
            """,
            (user_id, phone, "Главный администратор", "", token),
        )
        conn.commit()
        return cursor.lastrowid

    token = row["token"]
    if not row["token_custom"] and configured_token:
        token = configured_token
    new_user_id = row["user_id"]
    if new_user_id is None and user_id is not None:
        conflict = conn.execute(
            "SELECT id FROM bot_users WHERE user_id = ? AND id <> ?",
            (user_id, row["id"]),
        ).fetchone()
        if conflict is None:
            new_user_id = user_id
    conn.execute(
        """
        UPDATE bot_users
        SET user_id = ?, phone = ?, token = ?, role = 'chief_admin', has_access = 1,
            updated_at = datetime('now', 'localtime')
        WHERE id = ?
        """,
        (new_user_id, phone, token, row["id"]),
    )
    conn.commit()
    return row["id"]


def _migrate_legacy(conn: sqlite3.Connection, settings) -> None:
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")

    tables = [
        "content_plans",
        "content_plan_items",
        "channels",
        "publications",
        "runs",
        "run_results",
    ]
    for table in tables:
        conn.execute(f"ALTER TABLE {table} RENAME TO old_{table}")

    for index in (
        "idx_plan_items_date",
        "idx_publications_channel",
        "idx_publications_date",
        "idx_publications_status",
        "idx_run_results_run",
        "idx_runs_started",
    ):
        conn.execute(f"DROP INDEX IF EXISTS {index}")
    conn.commit()

    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    chief_id = ensure_chief_admin(conn, settings)

    conn.execute(
        """
        INSERT INTO content_plans (id, owner_id, period_start, period_end, source_file, uploaded_at, is_active)
        SELECT id, ?, period_start, period_end, source_file, uploaded_at, is_active FROM old_content_plans
        """,
        (chief_id,),
    )
    conn.execute(
        """
        INSERT INTO content_plan_items (id, plan_id, publish_date, title, content)
        SELECT id, plan_id, publish_date, title, content FROM old_content_plan_items
        """
    )
    conn.execute(
        """
        INSERT INTO channels (id, title, max_chat_id, organization, curator_email, is_active, created_at)
        SELECT id, title, max_chat_id, organization, curator_email, is_active, created_at FROM old_channels
        """
    )
    conn.execute(
        """
        INSERT INTO publications (id, owner_id, publish_date, content, channel_id, item_id, status, error,
                                  max_message_id, created_at, sent_at)
        SELECT id, ?, publish_date, content, channel_id, item_id, status, error,
               max_message_id, created_at, sent_at FROM old_publications
        """,
        (chief_id,),
    )
    conn.execute(
        """
        INSERT INTO runs (id, owner_id, started_at, finished_at, status, channels_total, channels_sent,
                          channels_failed, note)
        SELECT id, ?, started_at, finished_at, status, channels_total, channels_sent,
               channels_failed, note FROM old_runs
        """,
        (chief_id,),
    )
    conn.execute(
        """
        INSERT INTO run_results (id, run_id, publication_id, channel_id, status, message, created_at)
        SELECT id, run_id, publication_id, channel_id, status, message, created_at FROM old_run_results
        """
    )

    for table in reversed(tables):
        conn.execute(f"DROP TABLE old_{table}")
    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.commit()


def _migrate_bot_users(conn: sqlite3.Connection) -> None:
    if not _table_exists(conn, "bot_users"):
        return
    cols = _columns(conn, "bot_users")
    sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'bot_users'"
    ).fetchone()["sql"] or ""
    if (
        "last_name" in cols
        and "email" in cols
        and "'admin'" not in sql
        and "'curator'" in sql
    ):
        return
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("ALTER TABLE bot_users RENAME TO legacy_bot_users")
    for index in ("idx_bot_users_phone", "idx_bot_users_user", "idx_bot_users_email"):
        conn.execute(f"DROP INDEX IF EXISTS {index}")
    conn.execute(
        """
        CREATE TABLE bot_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            phone TEXT,
            first_name TEXT,
            last_name TEXT,
            username TEXT,
            email TEXT,
            token TEXT NOT NULL UNIQUE,
            role TEXT NOT NULL DEFAULT 'curator'
                CHECK (role IN ('chief_admin', 'curator')),
            has_access INTEGER NOT NULL DEFAULT 0,
            token_custom INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        )
        """
    )
    conn.commit()

    def value(name: str, default: str) -> str:
        return name if name in cols else default

    conn.execute(
        f"""
        INSERT INTO bot_users
            (id, user_id, phone, first_name, last_name, username, email, token, role,
             has_access, token_custom, created_at, updated_at)
        SELECT id, user_id, phone, {value("first_name", "''")},
               {value("last_name", "''")}, {value("username", "''")},
               {value("email", "''")}, token,
               CASE WHEN role = 'chief_admin' THEN 'chief_admin' ELSE 'curator' END,
               {value("has_access", "0")}, {value("token_custom", "0")},
               {value("created_at", "datetime('now', 'localtime')")},
               {value("updated_at", "datetime('now', 'localtime')")}
        FROM legacy_bot_users
        """
    )
    conn.execute("DROP TABLE legacy_bot_users")
    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.commit()


def init_db(db_path: Path, settings=None) -> None:
    settings = settings or get_settings()
    conn = connect(db_path)
    try:
        _migrate_bot_users(conn)
        has_legacy = _table_exists(conn, "content_plans") and "owner_id" not in _columns(
            conn, "content_plans"
        )
        if has_legacy:
            _migrate_legacy(conn, settings)
        else:
            conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            ensure_chief_admin(conn, settings)
            conn.commit()
        for blocked_user_id in settings.app.blocked_user_ids:
            conn.execute(
                "DELETE FROM bot_users WHERE user_id = ? AND role <> 'chief_admin'",
                (blocked_user_id,),
            )
            conn.execute("DELETE FROM login_requests WHERE max_user_id = ?", (blocked_user_id,))
        conn.commit()
        if "link" not in _columns(conn, "channels"):
            conn.execute("ALTER TABLE channels ADD COLUMN link TEXT")
            conn.commit()
    finally:
        conn.close()
