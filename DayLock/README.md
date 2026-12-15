# DayLock

**A daily discipline tracker where yesterday is final.**

Plan your daily goals on a calendar, mark them as started or done, and review your progress over time. Once a day has passed it **locks**: its tasks can't be edited, re-dated or deleted. Your history is an honest record of what you actually did.

Built with **FastAPI + SQLite** on the backend and **React + TypeScript (Vite)** on the frontend.

---

## Features

- **Calendar view.** A month grid showing each day's progress (`done/total`) and a status bar. Today is outlined, and past days with unfinished work are flagged.
- **Daily tasks.** You pick a title from a fixed list (**Gym, Communication, AI, Cloud/DevOps, SAP BTP**) and can add free-text details. Each task moves through **Pending → In progress → Done**.
- **Day lock.** When a date has passed, its tasks become read-only, and no new tasks can be scheduled on past dates. The API enforces this, not just the UI.
- **History tracker.**
  - Stat tiles: total, completed, in progress, pending, overdue, completion rate, and tasks finished in the last 7 days.
  - An activity log grouped by day, which you can filter (Finished, Started, Created, Edited, Deleted).
  - The log keeps a copy of each task's title and date, so a task's history survives even if the task is deleted.
- **Automatic timestamps.** The app records `started_at` and `completed_at` when a task's status changes.

---

## Rules

| Situation | Allowed? |
|---|---|
| Add, edit, start, finish, reopen or delete a task dated **today or later** | ✅ |
| Change or delete a task dated **in the past** | ❌ `403` |
| Create a task on a past date, or move a task into the past | ❌ `400` |
| Use a title outside the allowed list | ❌ `422` |

"Today" is the server's local date.

---

## Tech stack

| Layer | Tech |
|---|---|
| API | Python 3.12, FastAPI, Pydantic v2, Uvicorn |
| Database | SQLite (raw SQL via the built-in `sqlite3` module, no ORM) |
| Frontend | React 19, TypeScript, Vite |
| Tests | pytest + FastAPI `TestClient` |

---

## Database design

Tasks hang off a month → day hierarchy, and every change is written to an append-only log.

```mermaid
erDiagram
    months ||--o{ month_days : has
    month_days ||--o{ tasks : has
    tasks |o--o{ task_history : "logged in"

    months {
        int id PK
        int year
        int month
    }
    month_days {
        int id PK
        int month_id FK
        int day
    }
    tasks {
        int id PK
        int day_id FK
        text title
        text description
        text status
        text started_at
        text completed_at
    }
    task_history {
        int id PK
        int task_id FK "NULL after delete"
        text task_title "snapshot"
        text task_date "snapshot"
        text action
        text from_status
        text to_status
        text changed_at
    }
```

- **Unique keys.** `(year, month)` and `(month_id, day)` are unique. Month and day rows are created automatically when you add a task, and removed when they no longer have any tasks.
- **History is kept after deletes.** When a task is deleted, its `task_history.task_id` becomes `NULL` (`ON DELETE SET NULL`). The log still has the task's title and date, because it stores its own copy of them.
- **Schema file:** the full schema is in [`backend/app/schema.sql`](backend/app/schema.sql). It's applied automatically on startup.

---

## API

Interactive docs (Swagger) are at **http://localhost:8000/docs** while the backend is running.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/tasks` | List tasks. Optional filters: `date=YYYY-MM-DD`, `year`, `month`, `status` |
| `GET` | `/api/tasks/{id}` | Get one task |
| `POST` | `/api/tasks` | Create a task `{ title, date, status?, description? }` |
| `PUT` | `/api/tasks/{id}` | Update one or more fields (same fields as create) |
| `DELETE` | `/api/tasks/{id}` | Delete a task |
| `GET` | `/api/calendar/{year}/{month}` | Task counts per day, split by status |
| `GET` | `/api/history` | Activity log. Filters: `action`, `to_status`, `limit`, `offset` |
| `GET` | `/api/history/summary` | Tracker numbers: totals, overdue, completion rate, last 7 days |
| `GET` | `/api/health` | Health check |

Example: create a task, then list everything you've finished.

```bash
curl -X POST localhost:8000/api/tasks -H "Content-Type: application/json" \
  -d '{"title":"Gym","date":"2026-12-08","description":"1 hr legs + core"}'

curl "localhost:8000/api/history?action=status_changed&to_status=done"
```

---

## Project structure

```
DayLock/
├── backend/
│   ├── app/
│   │   ├── main.py            # App setup, CORS, router registration
│   │   ├── models.py          # Pydantic request/response models, allowed titles
│   │   ├── db.py              # Connection, shared SQL, month/day helpers, migration
│   │   ├── schema.sql         # Table definitions
│   │   └── routers/
│   │       ├── tasks.py       # Task CRUD + day-lock rules + history logging
│   │       ├── calendar.py    # Per-day counts for a month
│   │       └── history.py     # Activity log + tracker summary
│   ├── tests/test_api.py
│   └── requirements.txt
└── frontend/
    ├── vite.config.ts         # Dev proxy: /api → localhost:8000
    └── src/
        ├── App.tsx            # Tabs, shared state, refresh
        ├── api.ts             # Typed fetch client
        ├── types.ts           # Shared types, title list
        ├── dates.ts           # Local-date helpers
        └── components/
            ├── Calendar.tsx   # Month grid
            ├── DayPanel.tsx   # Selected day's tasks (read-only when past)
            ├── TaskForm.tsx   # Create / edit form
            ├── HistoryView.tsx# Tracker tiles + activity log
            ├── StatusBadge.tsx
            └── StatusBar.tsx
```

---

## Getting started

**Prerequisites:** Python 3.12+ and Node.js 20+.

### 1. Backend (port 8000)

```bash
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt     # macOS/Linux: .venv/bin/python
.venv\Scripts\python -m uvicorn app.main:app --reload --env-file .env
```

`backend/app.db` is created on the first start. Set the `DB_PATH` environment variable to store it somewhere else.

### 2. Frontend (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. The Vite dev server forwards `/api` requests to the backend.

### 3. Tests

```bash
cd backend
.venv\Scripts\python -m pytest
```

> **Tip:** run tools as `python -m <tool>` rather than `uvicorn` / `pytest` directly. The `.exe` launchers inside a venv store absolute paths, so they break if the project folder is moved or renamed. `python -m` always works.

---

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DB_PATH` | `backend/app.db` | SQLite database file location |

To change the allowed task titles, edit **both** `TaskTitle` in `backend/app/models.py` and `TASK_TITLES` in `frontend/src/types.ts`.
