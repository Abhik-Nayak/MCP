-- Parent: one row per (year, month)
CREATE TABLE IF NOT EXISTS months (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    year  INTEGER NOT NULL CHECK (year BETWEEN 1970 AND 9999),
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    UNIQUE (year, month)
);

-- Child: one row per day of a month that has tasks
CREATE TABLE IF NOT EXISTS month_days (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    month_id INTEGER NOT NULL REFERENCES months(id) ON DELETE CASCADE,
    day      INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
    UNIQUE (month_id, day)
);

-- Tasks: many per day
CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    day_id       INTEGER NOT NULL REFERENCES month_days(id) ON DELETE CASCADE,
    title        TEXT    NOT NULL,
    description  TEXT    NOT NULL DEFAULT '',
    status       TEXT    NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending', 'in_progress', 'done')),
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    started_at   TEXT,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_day ON tasks(day_id);

-- History tracker: an append-only log. Title/date are snapshotted so entries
-- survive when the task is deleted (task_id becomes NULL).
CREATE TABLE IF NOT EXISTS task_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    task_title  TEXT NOT NULL,
    task_date   TEXT NOT NULL,
    action      TEXT NOT NULL
                CHECK (action IN ('created', 'updated', 'status_changed', 'moved', 'deleted')),
    from_status TEXT,
    to_status   TEXT,
    detail      TEXT,
    changed_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_history_changed ON task_history(changed_at DESC, id DESC);
