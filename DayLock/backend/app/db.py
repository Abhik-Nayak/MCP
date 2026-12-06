import os
import sqlite3
from datetime import date
from pathlib import Path
from typing import Iterator

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
DB_PATH = os.getenv("DB_PATH", str(Path(__file__).resolve().parent.parent / "app.db"))

NOW = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"

# Every task query joins up the hierarchy so a task carries its calendar date.
TASK_SELECT = """
SELECT t.id, t.title, t.description, t.status, t.created_at, t.updated_at,
       t.started_at, t.completed_at,
       printf('%04d-%02d-%02d', m.year, m.month, d.day) AS date
FROM tasks t
JOIN month_days d ON d.id = t.day_id
JOIN months m     ON m.id = d.month_id
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def get_or_create_day(db: sqlite3.Connection, d: date) -> int:
    """Return the month_days.id for a date, creating parent/child rows as needed."""
    db.execute("INSERT OR IGNORE INTO months (year, month) VALUES (?, ?)", (d.year, d.month))
    month_id = db.execute(
        "SELECT id FROM months WHERE year = ? AND month = ?", (d.year, d.month)
    ).fetchone()["id"]
    db.execute("INSERT OR IGNORE INTO month_days (month_id, day) VALUES (?, ?)", (month_id, d.day))
    return db.execute(
        "SELECT id FROM month_days WHERE month_id = ? AND day = ?", (month_id, d.day)
    ).fetchone()["id"]


def prune_empty_calendar(db: sqlite3.Connection) -> None:
    """Remove day/month rows that no longer have any tasks."""
    db.execute("DELETE FROM month_days WHERE NOT EXISTS (SELECT 1 FROM tasks WHERE day_id = month_days.id)")
    db.execute("DELETE FROM months WHERE NOT EXISTS (SELECT 1 FROM month_days WHERE month_id = months.id)")


def init_db() -> None:
    conn = connect()
    try:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(tasks)")}
        legacy = bool(cols) and "day_id" not in cols
        if legacy:
            conn.execute("ALTER TABLE tasks RENAME TO tasks_v1")
        conn.executescript(SCHEMA_PATH.read_text())
        if legacy:
            _migrate_v1(conn)
        conn.commit()
    finally:
        conn.close()


def _migrate_v1(conn: sqlite3.Connection) -> None:
    """Move rows from the original flat tasks table into the month/day hierarchy."""
    for row in conn.execute("SELECT * FROM tasks_v1 ORDER BY id").fetchall():
        created = row["created_at"]
        day_id = get_or_create_day(conn, date.fromisoformat(created[:10]))
        status = "done" if row["completed"] else "pending"
        iso = created.replace(" ", "T") + ("Z" if not created.endswith("Z") else "")
        conn.execute(
            """INSERT INTO tasks (id, day_id, title, description, status, created_at, updated_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (row["id"], day_id, row["title"], row["description"], status, iso, iso,
             iso if status == "done" else None),
        )
        conn.execute(
            """INSERT INTO task_history (task_id, task_title, task_date, action, to_status, changed_at)
               VALUES (?, ?, ?, 'created', ?, ?)""",
            (row["id"], row["title"], created[:10], status, iso),
        )
    conn.execute("DROP TABLE tasks_v1")
