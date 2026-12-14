CREATE TABLE IF NOT EXISTS content_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    source_file TEXT,
    uploaded_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS content_plan_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL REFERENCES content_plans(id) ON DELETE CASCADE,
    publish_date TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    UNIQUE (plan_id, publish_date, title)
);

CREATE INDEX IF NOT EXISTS idx_plan_items_date ON content_plan_items (publish_date);

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    max_chat_id TEXT NOT NULL UNIQUE,
    organization TEXT,
    curator_email TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS publications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    publish_date TEXT NOT NULL,
    content TEXT NOT NULL,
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

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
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
