import os
import sqlite3
import tempfile

import pytest

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

import datetime as dt  # noqa: E402
from contextlib import contextmanager  # noqa: E402

from app import db as db_module  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.tasks import get_today  # noqa: E402

TODAY = dt.date(2026, 12, 7)
app.dependency_overrides[get_today] = lambda: TODAY


@pytest.fixture()
def client():
    if os.path.exists(db_module.DB_PATH):
        os.remove(db_module.DB_PATH)
    with TestClient(app) as c:
        yield c


@contextmanager
def today_is(d: dt.date):
    """Temporarily pretend the server's date is `d` (e.g. to create tasks that later become past)."""
    app.dependency_overrides[get_today] = lambda: d
    try:
        yield
    finally:
        app.dependency_overrides[get_today] = lambda: TODAY


def test_past_tasks_are_read_only(client):
    with today_is(dt.date(2026, 12, 1)):
        past = client.post("/api/tasks", json={"title": "Gym", "date": "2026-12-05", "status": "in_progress"}).json()

    for body in ({"status": "done"}, {"status": "pending"}, {"title": "AI"}, {"date": "2026-12-09"}):
        r = client.put(f"/api/tasks/{past['id']}", json=body)
        assert r.status_code == 403 and "passed" in r.json()["detail"]
    assert client.delete(f"/api/tasks/{past['id']}").status_code == 403

    unchanged = client.get(f"/api/tasks/{past['id']}").json()
    assert unchanged["title"] == "Gym" and unchanged["status"] == "in_progress"


def test_cannot_schedule_into_past(client):
    assert client.post("/api/tasks", json={"title": "Communication", "date": "2026-12-06"}).status_code == 400
    t = client.post("/api/tasks", json={"title": "Communication", "date": "2026-12-07"}).json()
    assert client.put(f"/api/tasks/{t['id']}", json={"date": "2026-12-06"}).status_code == 400
    assert client.put(f"/api/tasks/{t['id']}", json={"date": "2026-12-20"}).status_code == 200


def test_crud_flow(client):
    r = client.post("/api/tasks", json={"title": "AI", "description": "pytest", "date": "2026-12-07"})
    assert r.status_code == 201
    task = r.json()
    assert task["date"] == "2026-12-07" and task["status"] == "pending"

    assert client.get(f"/api/tasks/{task['id']}").json()["id"] == task["id"]
    assert len(client.get("/api/tasks", params={"date": "2026-12-07"}).json()) == 1
    assert client.get("/api/tasks", params={"date": "2026-12-08"}).json() == []

    r = client.put(f"/api/tasks/{task['id']}", json={"status": "in_progress"})
    assert r.json()["status"] == "in_progress" and r.json()["started_at"]

    r = client.put(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert r.json()["completed_at"]

    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert client.get(f"/api/tasks/{task['id']}").status_code == 404
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 404


def test_calendar_hierarchy_and_summary(client):
    for day, st in [("2026-12-07", "done"), ("2026-12-07", "pending"), ("2026-12-15", "in_progress")]:
        client.post("/api/tasks", json={"title": "Gym", "date": day, "status": st})
    with today_is(dt.date(2026, 11, 1)):
        client.post("/api/tasks", json={"title": "Cloud/DevOps", "date": "2026-11-30"})

    cal = client.get("/api/calendar/2026/12").json()
    assert cal["days_in_month"] == 31
    assert cal["days"] == [
        {"day": 7, "total": 2, "pending": 1, "in_progress": 0, "done": 1},
        {"day": 15, "total": 1, "pending": 0, "in_progress": 1, "done": 0},
    ]

    conn = sqlite3.connect(db_module.DB_PATH)
    assert conn.execute("SELECT COUNT(*) FROM months").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM month_days").fetchone()[0] == 3
    conn.close()


def test_move_prunes_empty_days_and_logs(client):
    t = client.post("/api/tasks", json={"title": "Gym", "date": "2026-12-08"}).json()
    r = client.put(f"/api/tasks/{t['id']}", json={"date": "2027-01-05", "title": "AI"})
    assert r.json()["date"] == "2027-01-05"
    assert client.get("/api/calendar/2026/12").json()["days"] == []

    conn = sqlite3.connect(db_module.DB_PATH)
    assert conn.execute("SELECT year, month FROM months").fetchall() == [(2027, 1)]
    conn.close()

    actions = [h["action"] for h in client.get("/api/history").json()["items"]]
    assert actions == ["moved", "updated", "created"]


def test_history_survives_delete_and_filters(client):
    t = client.post("/api/tasks", json={"title": "SAP BTP", "date": "2026-12-07"}).json()
    client.put(f"/api/tasks/{t['id']}", json={"status": "done"})
    client.delete(f"/api/tasks/{t['id']}")

    page = client.get("/api/history").json()
    assert page["total"] == 3
    assert all(h["task_id"] is None for h in page["items"])  # FK set NULL, snapshot kept
    assert page["items"][0]["action"] == "deleted"

    finished = client.get("/api/history", params={"action": "status_changed", "to_status": "done"}).json()
    assert finished["total"] == 1 and finished["items"][0]["task_title"] == "SAP BTP"


def test_tracker_summary(client):
    with today_is(dt.date(2026, 12, 1)):
        client.post("/api/tasks", json={"title": "Gym", "date": "2026-12-01"})
        client.post("/api/tasks", json={"title": "Communication", "date": "2026-12-02", "status": "done"})
    client.post("/api/tasks", json={"title": "AI", "date": "2026-12-07", "status": "in_progress"})

    s = client.get("/api/history/summary", params={"today": "2026-12-07"}).json()
    assert s["total"] == 3 and s["done"] == 1 and s["in_progress"] == 1 and s["pending"] == 1
    assert s["overdue"] == 1
    assert s["completion_rate"] == pytest.approx(1 / 3, abs=1e-3)


def test_validation(client):
    assert client.post("/api/tasks", json={"title": "", "date": "2026-12-07"}).status_code == 422
    assert client.post("/api/tasks", json={"title": "Communication"}).status_code == 422
    assert client.post("/api/tasks", json={"title": "Communication", "date": "2026-12-07", "status": "nope"}).status_code == 422
    assert client.get("/api/calendar/2026/13").status_code == 422
    # title must be one of the dropdown options
    assert client.post("/api/tasks", json={"title": "English communication", "date": "2026-12-07"}).status_code == 422
    t = client.post("/api/tasks", json={"title": "Gym", "date": "2026-12-07"}).json()
    assert client.put(f"/api/tasks/{t['id']}", json={"title": "Reading"}).status_code == 422


def test_migrates_v1_table(tmp_path, monkeypatch):
    path = tmp_path / "legacy.db"
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
           description TEXT NOT NULL DEFAULT '', completed INTEGER NOT NULL DEFAULT 0,
           created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"""
    )
    conn.execute("INSERT INTO tasks VALUES (5, 'Legacy', '', 1, '2026-12-06 10:00:00', '2026-12-06 10:00:00')")
    conn.commit()
    conn.close()

    monkeypatch.setattr(db_module, "DB_PATH", str(path))
    with TestClient(app) as c:
        task = c.get("/api/tasks/5").json()
        assert task["date"] == "2026-12-06" and task["status"] == "done"
