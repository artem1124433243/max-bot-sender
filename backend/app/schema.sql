CREATE TABLE IF NOT EXISTS bot_users (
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
);

CREATE INDEX IF NOT EXISTS idx_bot_users_phone ON bot_users (phone);
CREATE INDEX IF NOT EXISTS idx_bot_users_user ON bot_users (user_id);
CREATE INDEX IF NOT EXISTS idx_bot_users_email ON bot_users (email);
CREATE UNIQUE INDEX IF NOT EXISTS idx_bot_users_single_chief
    ON bot_users (role) WHERE role = 'chief_admin';

CREATE TABLE IF NOT EXISTS content_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    source_file TEXT,
    uploaded_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_content_plans_owner ON content_plans (owner_id);

CREATE TABLE IF NOT EXISTS content_plan_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL REFERENCES content_plans(id) ON DELETE CASCADE,
    publish_date TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    channel_ids TEXT,
    image TEXT,
    image_name TEXT,
    UNIQUE (plan_id, publish_date, title)
);

CREATE INDEX IF NOT EXISTS idx_plan_items_date ON content_plan_items (publish_date);

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    max_chat_id TEXT NOT NULL UNIQUE,
    link TEXT,
    organization TEXT,
    curator_email TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS curator_channels (
    record_id INTEGER NOT NULL REFERENCES bot_users(id) ON DELETE CASCADE,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    PRIMARY KEY (record_id, channel_id)
);

CREATE INDEX IF NOT EXISTS idx_curator_channels_channel ON curator_channels (channel_id);

CREATE TABLE IF NOT EXISTS discovered_channels (
    chat_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    link TEXT,
    is_channel INTEGER NOT NULL DEFAULT 0,
    discovered_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS publications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    publish_date TEXT NOT NULL,
    content TEXT NOT NULL,
    image TEXT,
    image_name TEXT,
    channel_id INTEGER NOT NULL REFERENCES channels(id),
    item_id INTEGER REFERENCES content_plan_items(id),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'sent', 'failed', 'skipped')),
    error TEXT,
    max_message_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    sent_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_publications_date ON publications (publish_date);
CREATE INDEX IF NOT EXISTS idx_publications_channel ON publications (channel_id);
CREATE INDEX IF NOT EXISTS idx_publications_status ON publications (status);
CREATE INDEX IF NOT EXISTS idx_publications_owner ON publications (owner_id);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    started_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    finished_at TEXT,
    status TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'partial', 'blocked', 'failed')),
    channels_total INTEGER NOT NULL DEFAULT 0,
    channels_sent INTEGER NOT NULL DEFAULT 0,
    channels_failed INTEGER NOT NULL DEFAULT 0,
    note TEXT
);

CREATE INDEX IF NOT EXISTS idx_runs_started ON runs (started_at);
CREATE INDEX IF NOT EXISTS idx_runs_owner ON runs (owner_id);

CREATE TABLE IF NOT EXISTS run_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    publication_id INTEGER REFERENCES publications(id),
    channel_id INTEGER REFERENCES channels(id),
    status TEXT NOT NULL CHECK (status IN ('sent', 'failed', 'skipped')),
    message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_run_results_run ON run_results (run_id);

CREATE TABLE IF NOT EXISTS login_requests (
    request_id TEXT PRIMARY KEY,
    record_id INTEGER NOT NULL,
    max_user_id INTEGER,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'rejected', 'expired')),
    ip_mask TEXT,
    city TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    expires_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_login_requests_status ON login_requests (status);
