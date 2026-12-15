import secrets
from datetime import date
from typing import Optional

from .config import get_settings
from .db import connect, init_db, new_token, normalize_phone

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


def _one(sql: str, params: tuple = ()) -> Optional[dict]:
    rows = _query(sql, params)
    return rows[0] if rows else None


def is_admin(user: Optional[dict]) -> bool:
    return is_chief(user)


def is_chief(user: Optional[dict]) -> bool:
    return bool(user and user.get("role") == "chief_admin")


def is_managed_curator(user: Optional[dict]) -> bool:
    if not user:
        return False
    return bool((user.get("email") or "").strip()) or bool(user.get("token_custom"))


def normalize_email(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def get_user(user_id: int) -> Optional[dict]:
    return _one("SELECT * FROM bot_users WHERE user_id = ?", (user_id,))


def get_user_by_id(record_id: int) -> Optional[dict]:
    return _one("SELECT * FROM bot_users WHERE id = ?", (record_id,))


def get_user_by_token(token: str) -> Optional[dict]:
    if not token:
        return None
    return _one("SELECT * FROM bot_users WHERE token = ?", (token,))


def get_user_by_phone(phone: str) -> Optional[dict]:
    value = normalize_phone(phone)
    if not value:
        return None
    return _one("SELECT * FROM bot_users WHERE phone = ?", (value,))


def get_user_by_email(email: str) -> Optional[dict]:
    value = normalize_email(email)
    if not value:
        return None
    return _one("SELECT * FROM bot_users WHERE lower(email) = ?", (value,))


def delete_user(record_id: int) -> None:
    _execute("DELETE FROM bot_users WHERE id = ? AND role <> 'chief_admin'", (record_id,))



def create_login_request(record_id: int, max_user_id: Optional[int], ip_mask: str, city: str) -> dict:
    request_id = new_token()
    _execute(
        """
        INSERT INTO login_requests (request_id, record_id, max_user_id, ip_mask, city, expires_at)
        VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime', '+5 minutes'))
        """,
        (request_id, record_id, max_user_id, ip_mask, city),
    )
    return get_login_request(request_id)


def get_login_request(request_id: str) -> Optional[dict]:
    if not request_id:
        return None
    row = _one("SELECT * FROM login_requests WHERE request_id = ?", (request_id,))
    if row is None:
        return None
    if row["status"] == "pending":
        expired = _one(
            "SELECT 1 AS expired FROM login_requests WHERE request_id = ? AND expires_at < datetime('now', 'localtime')",
            (request_id,),
        )
        if expired:
            _execute(
                "UPDATE login_requests SET status = 'expired', resolved_at = datetime('now', 'localtime') WHERE request_id = ?",
                (request_id,),
            )
            row = _one("SELECT * FROM login_requests WHERE request_id = ?", (request_id,))
    return row


def resolve_login_request(request_id: str, status: str) -> Optional[dict]:
    if status not in ("confirmed", "rejected"):
        return None
    _execute(
        """
        UPDATE login_requests
        SET status = ?, resolved_at = datetime('now', 'localtime')
        WHERE request_id = ? AND status = 'pending'
        """,
        (status, request_id),
    )
    return get_login_request(request_id)

def get_chief_admin() -> Optional[dict]:
    return _one(
        "SELECT * FROM bot_users WHERE role = 'chief_admin' ORDER BY id LIMIT 1"
    )


def list_users() -> list:
    return _query(
        "SELECT * FROM bot_users ORDER BY CASE role WHEN 'chief_admin' THEN 0 ELSE 1 END, id"
    )


def get_or_create_user(
    user_id: int,
    first_name: str = "",
    username: str = "",
    phone: str = "",
) -> dict:
    user = get_user(user_id)
    if user is not None:
        return user

    if phone:
        existing = get_user_by_phone(phone)
        if existing is not None and existing["user_id"] is None:
            _execute(
                """
                UPDATE bot_users
                SET user_id = ?, first_name = COALESCE(NULLIF(?, ''), first_name),
                    username = COALESCE(NULLIF(?, ''), username),
                    updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (user_id, first_name, username, existing["id"]),
            )
            return get_user(user_id)

    for _ in range(3):
        try:
            _execute(
                """
                INSERT INTO bot_users (user_id, phone, first_name, username, token)
                VALUES (?, NULLIF(?, ''), ?, ?, ?)
                """,
                (user_id, normalize_phone(phone), first_name, username, new_token()),
            )
            break
        except Exception:
            continue
    return get_user(user_id)


def update_user_profile(user_id: int, first_name: str = "", username: str = "") -> dict:
    user = get_or_create_user(user_id, first_name, username)
    if user is None:
        return {}
    if first_name or username:
        if user.get("role") == "curator" and user.get("first_name"):
            first_name = ""
        _execute(
            """
            UPDATE bot_users
            SET first_name = COALESCE(NULLIF(?, ''), first_name),
                username = COALESCE(NULLIF(?, ''), username),
                updated_at = datetime('now', 'localtime')
            WHERE user_id = ?
            """,
            (first_name, username, user_id),
        )
        user = get_user(user_id)
    return user


def bind_phone(user_id: int, phone: str) -> Optional[dict]:
    value = normalize_phone(phone)
    if not value:
        return get_user(user_id)
    user = get_user(user_id)
    if user is None:
        user = get_or_create_user(user_id)
    chief = get_chief_admin()
    if chief is not None and normalize_phone(chief.get("phone")) == value and chief["id"] != user["id"]:
        if user.get("role") == "curator" and not user.get("has_access"):
            _execute("DELETE FROM bot_users WHERE id = ?", (user["id"],))
            _execute(
                """
                UPDATE bot_users
                SET user_id = ?, first_name = COALESCE(NULLIF(?, ''), first_name),
                    username = COALESCE(NULLIF(?, ''), username),
                    updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (user_id, user.get("first_name", ""), user.get("username", ""), chief["id"]),
            )
            return get_user(user_id)
    conflict = _one(
        "SELECT id FROM bot_users WHERE phone = ? AND user_id IS NOT NULL AND user_id <> ?",
        (value, user_id),
    )
    target = get_user_by_phone(value)
    if target is not None and target["id"] != user["id"] and not target.get("user_id"):
        if user.get("role") == "curator" and not user.get("has_access"):
            _execute("DELETE FROM bot_users WHERE id = ?", (user["id"],))
        _execute(
            """
            UPDATE bot_users
            SET user_id = ?, first_name = COALESCE(NULLIF(?, ''), first_name),
                username = COALESCE(NULLIF(?, ''), username),
                updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (user_id, user.get("first_name", ""), user.get("username", ""), target["id"]),
        )
        return get_user(user_id)
    if conflict is None:
        _execute(
            "UPDATE bot_users SET phone = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (value, user["id"]),
        )
    return get_user(user_id)


def reset_user_token(user_id: int, first_name: str = "", username: str = "") -> dict:
    get_or_create_user(user_id, first_name, username)
    _execute(
        """
        UPDATE bot_users
        SET token = ?, token_custom = 1, updated_at = datetime('now', 'localtime')
        WHERE user_id = ?
        """,
        (new_token(), user_id),
    )
    return get_user(user_id)


def grant_access(record_id: int) -> Optional[dict]:
    _execute(
        """
        UPDATE bot_users
        SET has_access = 1, updated_at = datetime('now', 'localtime')
        WHERE id = ?
        """,
        (record_id,),
    )
    return get_user_by_id(record_id)


def revoke_access(record_id: int) -> Optional[dict]:
    _execute(
        """
        UPDATE bot_users
        SET has_access = 0, updated_at = datetime('now', 'localtime')
        WHERE id = ? AND role <> 'chief_admin'
        """,
        (record_id,),
    )
    return get_user_by_id(record_id)


def bind_curator_email(user_id: int, email: str) -> Optional[dict]:
    value = normalize_email(email)
    if not value:
        return None
    target = get_user_by_email(value)
    if target is None or target.get("role") != "curator":
        return None
    if target.get("user_id") not in (None, user_id):
        return None
    user = get_user(user_id)
    if user is not None and user["id"] != target["id"]:
        if user.get("has_access"):
            return None
        _execute("DELETE FROM bot_users WHERE id = ?", (user["id"],))
    _execute(
        """
        UPDATE bot_users
        SET user_id = ?, first_name = COALESCE(NULLIF(first_name, ''), NULLIF(?, '')),
            updated_at = datetime('now', 'localtime')
        WHERE id = ?
        """,
        (user_id, (user or {}).get("first_name") or "", target["id"]),
    )
    return get_user(user_id)


def add_curator(
    first_name: str,
    last_name: str,
    email: str = "",
    channel_ids: Optional[list] = None,
    has_access: bool = True,
    phone: str = "",
    user_id: Optional[int] = None,
) -> int:
    record_id = _execute(
        """
        INSERT INTO bot_users
            (first_name, last_name, email, phone, user_id, token, role, has_access, token_custom)
        VALUES (?, ?, ?, ?, ?, ?, 'curator', ?, 1)
        """,
        (
            first_name,
            last_name,
            normalize_email(email),
            phone or None,
            user_id,
            new_token(),
            1 if has_access else 0,
        ),
    )
    set_curator_channels(record_id, channel_ids or [])
    return record_id


def update_curator(
    record_id: int,
    first_name: str,
    last_name: str,
    email: str = "",
    channel_ids: Optional[list] = None,
    phone: str = "",
    user_id: Optional[int] = None,
) -> Optional[dict]:
    _execute(
        """
        UPDATE bot_users
        SET first_name = ?, last_name = ?, email = ?, phone = ?, user_id = ?,
            token_custom = 1, updated_at = datetime('now', 'localtime')
        WHERE id = ? AND role = 'curator'
        """,
        (first_name, last_name, normalize_email(email), phone or None, user_id, record_id),
    )
    if channel_ids is not None:
        set_curator_channels(record_id, channel_ids)
    return get_user_by_id(record_id)


def set_curator_channels(record_id: int, channel_ids: list) -> None:
    conn = connect(settings.db.path)
    try:
        conn.execute("DELETE FROM curator_channels WHERE record_id = ?", (record_id,))
        conn.executemany(
            "INSERT OR IGNORE INTO curator_channels (record_id, channel_id) VALUES (?, ?)",
            [(record_id, int(channel_id)) for channel_id in channel_ids],
        )
        conn.commit()
    finally:
        conn.close()


def add_curator_channel(record_id: int, channel_id: int) -> None:
    _execute(
        "INSERT OR IGNORE INTO curator_channels (record_id, channel_id) VALUES (?, ?)",
        (record_id, int(channel_id)),
    )


def list_curator_channel_ids(record_id: int) -> list:
    return [
        row["channel_id"]
        for row in _query(
            "SELECT channel_id FROM curator_channels WHERE record_id = ? ORDER BY channel_id",
            (record_id,),
        )
    ]


def curator_channel_ids(owner_id: int) -> Optional[set]:
    user = get_user_by_id(owner_id)
    if is_chief(user):
        return None
    if user is None or user.get("role") != "curator":
        return set()
    return set(list_curator_channel_ids(owner_id))


def list_unadded_discovered_channels() -> list:
    added = {str(item["max_chat_id"]) for item in list_channels()}
    return [item for item in list_discovered_channels() if str(item["chat_id"]) not in added]


def list_channels_for_owner(owner_id: int, active_only: bool = False) -> list:
    allowed = curator_channel_ids(owner_id)
    if allowed is None:
        return list_channels(active_only=active_only)
    if not allowed:
        return []
    placeholders = ",".join("?" for _ in allowed)
    sql = f"SELECT * FROM channels WHERE id IN ({placeholders})"
    if active_only:
        sql += " AND is_active = 1"
    return _query(sql + " ORDER BY title", tuple(sorted(allowed)))


def count_channels_for_owner(owner_id: int, active_only: bool = True) -> int:
    allowed = curator_channel_ids(owner_id)
    if allowed is None:
        return count_channels(active_only=active_only)
    if not allowed:
        return 0
    placeholders = ",".join("?" for _ in allowed)
    sql = f"SELECT COUNT(*) AS total FROM channels WHERE id IN ({placeholders})"
    if active_only:
        sql += " AND is_active = 1"
    return _query(sql, tuple(sorted(allowed)))[0]["total"]


def channels_by_ids_for_owner(owner_id: int, ids: list) -> list:
    channels = channels_by_ids(ids)
    allowed = curator_channel_ids(owner_id)
    if allowed is None:
        return channels
    return [channel for channel in channels if channel["id"] in allowed]


def validate_channel_ids_for_owner(owner_id: int, channel_ids: Optional[list]) -> Optional[str]:
    allowed = curator_channel_ids(owner_id)
    if allowed is None or not channel_ids:
        return None
    current = {item["id"] for item in list_channels()}
    if any(channel_id not in allowed for channel_id in channel_ids):
        if any(channel_id not in current for channel_id in channel_ids):
            return "Канал не найден"
        return "Канал не назначен вам как куратору"
    return None


def discover_channel(chat_id: str, title: str, link: str = "", is_channel: bool = False) -> dict:
    _execute(
        """
        INSERT INTO discovered_channels (chat_id, title, link, is_channel, discovered_at)
        VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
        ON CONFLICT(chat_id) DO UPDATE SET
            title = excluded.title,
            link = COALESCE(NULLIF(excluded.link, ''), discovered_channels.link),
            is_channel = excluded.is_channel,
            discovered_at = datetime('now', 'localtime')
        """,
        (str(chat_id), title or f"Канал {chat_id}", link or "", 1 if is_channel else 0),
    )
    return get_discovered_channel(str(chat_id))


def get_discovered_channel(chat_id: str) -> Optional[dict]:
    return _one("SELECT * FROM discovered_channels WHERE chat_id = ?", (str(chat_id),))


def list_discovered_channels() -> list:
    return _query("SELECT * FROM discovered_channels ORDER BY discovered_at DESC, chat_id")


def delete_discovered_channel(chat_id: str) -> None:
    _execute("DELETE FROM discovered_channels WHERE chat_id = ?", (str(chat_id),))


def find_user(identifier: str) -> Optional[dict]:
    value = (identifier or "").strip()
    if not value:
        return None
    if value.lstrip("+").isdigit() and len(value.lstrip("+")) <= 9:
        return get_user(int(value.lstrip("+")))
    if value.startswith("+") or len(value.lstrip("+")) > 9:
        user = get_user_by_phone(value)
        if user is not None:
            return user
        phone = normalize_phone(value)
        if phone:
            return _one("SELECT * FROM bot_users WHERE phone = ?", (phone,))
    return None


def add_user_placeholder(identifier: str, first_name: str = "") -> Optional[dict]:
    value = (identifier or "").strip()
    if not value:
        return None
    found = find_user(value)
    if found is not None:
        return found
    if value.startswith("+") or value.replace(" ", "").isdigit() and len(value) > 9:
        phone = normalize_phone(value)
        if phone:
            _execute(
                """
                INSERT INTO bot_users (phone, first_name, token)
                VALUES (?, ?, ?)
                """,
                (phone, first_name or "Администратор", new_token()),
            )
            return get_user_by_phone(phone)
    if value.isdigit():
        user_id = int(value)
        return get_or_create_user(user_id, first_name)
    return None


def add_channel(
    title: str,
    max_chat_id: str,
    organization: str = "",
    curator_email: str = "",
    link: str = "",
) -> int:
    return _execute(
        """
        INSERT INTO channels (title, max_chat_id, link, organization, curator_email)
        VALUES (?, ?, ?, ?, ?)
        """,
        (title, max_chat_id, link or "", organization, curator_email),
    )


def update_channel(
    channel_id: int,
    title: str,
    max_chat_id: str,
    organization: str = "",
    curator_email: str = "",
    is_active: int = 1,
    link: str = "",
) -> Optional[dict]:
    _execute(
        """
        UPDATE channels
        SET title = ?, max_chat_id = ?, link = ?, organization = ?, curator_email = ?, is_active = ?
        WHERE id = ?
        """,
        (title, max_chat_id, link or "", organization, curator_email, 1 if is_active else 0, channel_id),
    )
    return get_channel(channel_id)


def set_channel_active(channel_id: int, active: bool) -> Optional[dict]:
    _execute(
        "UPDATE channels SET is_active = ? WHERE id = ?",
        (1 if active else 0, channel_id),
    )
    return get_channel(channel_id)


def channel_in_use(channel_id: int) -> bool:
    return bool(
        _one(
            "SELECT 1 AS used FROM publications WHERE channel_id = ? LIMIT 1",
            (channel_id,),
        )
    )


def channel_curator_count(channel_id: int) -> int:
    return int(
        _one(
            "SELECT COUNT(*) AS total FROM curator_channels WHERE channel_id = ?",
            (channel_id,),
        )["total"]
    )


def delete_channel(channel_id: int) -> None:
    _execute("DELETE FROM channels WHERE id = ?", (channel_id,))


def remove_curator_channel(record_id: int, channel_id: int) -> None:
    _execute(
        "DELETE FROM curator_channels WHERE record_id = ? AND channel_id = ?",
        (record_id, int(channel_id)),
    )


def get_channel(channel_id: int) -> Optional[dict]:
    return _one("SELECT * FROM channels WHERE id = ?", (channel_id,))


def list_channels(active_only: bool = False) -> list:
    sql = "SELECT * FROM channels"
    if active_only:
        sql += " WHERE is_active = 1"
    return _query(sql + " ORDER BY title")


def channels_by_ids(ids: list) -> list:
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    return _query(
        f"SELECT * FROM channels WHERE id IN ({placeholders}) AND is_active = 1 ORDER BY title",
        tuple(ids),
    )


def count_channels(active_only: bool = True) -> int:
    sql = "SELECT COUNT(*) AS total FROM channels"
    if active_only:
        sql += " WHERE is_active = 1"
    return _query(sql)[0]["total"]


def upsert_channel(
    title: str,
    max_chat_id: str,
    organization: str = "",
    curator_email: str = "",
    link: str = "",
) -> int:
    conn = connect(settings.db.path)
    try:
        conn.execute(
            """
            INSERT INTO channels (title, max_chat_id, link, organization, curator_email)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(max_chat_id) DO UPDATE SET
                title = excluded.title,
                link = COALESCE(NULLIF(excluded.link, ''), channels.link),
                organization = excluded.organization,
                curator_email = excluded.curator_email
            """,
            (title, max_chat_id, link or "", organization, curator_email),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id FROM channels WHERE max_chat_id = ?", (max_chat_id,)
        ).fetchone()
        return row["id"] if row else 0
    finally:
        conn.close()


def save_content_plan(
    owner_id: int,
    period_start: str,
    period_end: str,
    items: list,
    source_file: str = "",
) -> int:
    conn = connect(settings.db.path)
    try:
        conn.execute("UPDATE content_plans SET is_active = 0 WHERE owner_id = ?", (owner_id,))
        cursor = conn.execute(
            """
            INSERT INTO content_plans (owner_id, period_start, period_end, source_file)
            VALUES (?, ?, ?, ?)
            """,
            (owner_id, period_start, period_end, source_file),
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


def ensure_plan(owner_id: int, period_start: str, period_end: str) -> int:
    plan = get_active_plan(owner_id)
    if plan is not None:
        return plan["id"]
    return _execute(
        """
        INSERT INTO content_plans (owner_id, period_start, period_end, source_file)
        VALUES (?, ?, ?, 'manual')
        """,
        (owner_id, period_start, period_end),
    )


def _recalc_plan_period(plan_id: int) -> None:
    _execute(
        """
        UPDATE content_plans
        SET period_start = COALESCE((SELECT MIN(substr(publish_date, 1, 10)) FROM content_plan_items WHERE plan_id = ?), period_start),
            period_end = COALESCE((SELECT MAX(substr(publish_date, 1, 10)) FROM content_plan_items WHERE plan_id = ?), period_end)
        WHERE id = ?
        """,
        (plan_id, plan_id, plan_id),
    )


def list_content_plans(owner_id: int) -> list:
    return _query(
        "SELECT * FROM content_plans WHERE owner_id = ? ORDER BY period_start DESC",
        (owner_id,),
    )


def add_plan_item(
    owner_id: int,
    plan_id: int,
    publish_date: str,
    title: str,
    content: str,
    channel_ids: Optional[list] = None,
    image: str = "",
    image_name: str = "",
) -> int:
    owner_plan = _one(
        "SELECT id FROM content_plans WHERE id = ? AND owner_id = ?", (plan_id, owner_id)
    )
    if owner_plan is None:
        return 0
    channels_value = (
        ",".join(str(int(item)) for item in channel_ids) if channel_ids is not None else ""
    )
    conn = connect(settings.db.path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO content_plan_items
                (plan_id, publish_date, title, content, channel_ids, image, image_name)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (plan_id, publish_date, title, content, channels_value, image, image_name),
        )
        conn.execute(
            """
            UPDATE content_plans
            SET period_start = MIN(period_start, ?),
                period_end = MAX(period_end, ?)
            WHERE id = ? AND owner_id = ?
            """,
            (str(publish_date)[:10], str(publish_date)[:10], plan_id, owner_id),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_plan_item(owner_id: int, item_id: int) -> Optional[dict]:
    return _one(
        """
        SELECT items.*, plans.owner_id
        FROM content_plan_items AS items
        JOIN content_plans AS plans ON plans.id = items.plan_id
        WHERE items.id = ? AND plans.owner_id = ?
        """,
        (item_id, owner_id),
    )


def update_plan_item(
    owner_id: int,
    item_id: int,
    publish_date: str,
    title: str,
    content: str,
    channel_ids: Optional[list] = None,
    image: Optional[str] = None,
    image_name: Optional[str] = None,
) -> Optional[dict]:
    item = get_plan_item(owner_id, item_id)
    if item is None:
        return None
    channels_value = (
        ",".join(str(int(value)) for value in channel_ids)
        if channel_ids is not None
        else item.get("channel_ids") or ""
    )
    new_image = item.get("image") if image is None else image
    new_name = item.get("image_name") if image_name is None else image_name
    _execute(
        """
        UPDATE content_plan_items
        SET publish_date = ?, title = ?, content = ?, channel_ids = ?, image = ?, image_name = ?
        WHERE id = ?
        """,
        (publish_date, title, content, channels_value, new_image or "", new_name or "", item_id),
    )
    _recalc_plan_period(item["plan_id"])
    return get_plan_item(owner_id, item_id)


def delete_plan_item(owner_id: int, item_id: int) -> bool:
    item = get_plan_item(owner_id, item_id)
    if item is None:
        return False
    _execute("UPDATE publications SET item_id = NULL WHERE item_id = ?", (item_id,))
    _execute("DELETE FROM content_plan_items WHERE id = ?", (item_id,))
    _recalc_plan_period(item["plan_id"])
    return True


def get_active_plan(owner_id: int) -> Optional[dict]:
    return _one(
        "SELECT * FROM content_plans WHERE owner_id = ? AND is_active = 1 ORDER BY id DESC LIMIT 1",
        (owner_id,),
    )


def list_due_plan_items(
    owner_id: int, today: str, now_hhmm: str, default_hhmm: str = "09:00"
) -> list:
    return _query(
        """
        SELECT items.*
        FROM content_plan_items AS items
        JOIN content_plans AS plans ON plans.id = items.plan_id
        WHERE plans.owner_id = ? AND plans.is_active = 1
          AND substr(items.publish_date, 1, 10) <= ?
          AND (
              substr(items.publish_date, 1, 10) < ?
              OR (length(items.publish_date) > 10 AND substr(items.publish_date, 12, 5) <= ?)
              OR (length(items.publish_date) = 10 AND ? <= ?)
          )
          AND NOT EXISTS (
              SELECT 1 FROM publications
              WHERE publications.item_id = items.id
                AND substr(publications.publish_date, 1, 10) = substr(items.publish_date, 1, 10)
          )
        ORDER BY items.publish_date, items.id
        """,
        (owner_id, today, today, now_hhmm, default_hhmm, now_hhmm),
    )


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


def publications_stats(owner_id: int, publish_date: Optional[str] = None) -> dict:
    sql = """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END) AS sent,
               SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed
        FROM publications
        WHERE owner_id = ?
    """
    params = [owner_id]
    if publish_date:
        sql += " AND publish_date = ?"
        params.append(publish_date)
    row = _query(sql, tuple(params))[0]
    return {
        "total": row["total"] or 0,
        "sent": row["sent"] or 0,
        "failed": row["failed"] or 0,
    }


def get_plan_items(owner_id: int, publish_date: str) -> list:
    return _query(
        """
        SELECT items.*
        FROM content_plan_items AS items
        JOIN content_plans AS plans ON plans.id = items.plan_id
        WHERE plans.owner_id = ? AND plans.is_active = 1 AND substr(items.publish_date, 1, 10) = ?
        ORDER BY items.publish_date, items.id
        """,
        (owner_id, publish_date),
    )


def create_publication(
    owner_id: int,
    publish_date: str,
    content: str,
    channel_id: int,
    item_id: Optional[int] = None,
    image: str = "",
    image_name: str = "",
) -> int:
    return _execute(
        """
        INSERT INTO publications (owner_id, publish_date, content, channel_id, item_id, image, image_name)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (owner_id, publish_date, content, channel_id, item_id, image, image_name),
    )


def set_publication_status(
    owner_id: int,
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
        WHERE id = ? AND owner_id = ?
        """,
        (status, error, max_message_id, status, publication_id, owner_id),
    )


def list_publications(
    owner_id: int,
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
        WHERE publications.owner_id = ?
    """
    params = [owner_id]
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


def start_run(owner_id: int) -> int:
    return _execute("INSERT INTO runs (owner_id) VALUES (?)", (owner_id,))


def finish_run(
    owner_id: int,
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
        WHERE id = ? AND owner_id = ?
        """,
        (status, channels_total, channels_sent, channels_failed, note, run_id, owner_id),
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
    owner_id: int,
    limit: int = 50,
    period_days: Optional[int] = None,
    status: Optional[str] = None,
    query: Optional[str] = None,
) -> list:
    sql = "SELECT * FROM runs WHERE owner_id = ?"
    params = [owner_id]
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


def get_run(owner_id: int, run_id: int) -> Optional[dict]:
    return _one("SELECT * FROM runs WHERE owner_id = ? AND id = ?", (owner_id, run_id))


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
