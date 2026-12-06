import datetime as dt
import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from ..db import NOW, TASK_SELECT, get_db, get_or_create_day, prune_empty_calendar
from ..models import Status, Task, TaskCreate, TaskUpdate

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def fetch_task(db: sqlite3.Connection, task_id: int) -> Task:
    row = db.execute(TASK_SELECT + " WHERE t.id = ?", (task_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return Task(**dict(row))


def log_history(
    db: sqlite3.Connection,
    task: Task,
    action: str,
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    detail: Optional[str] = None,
) -> None:
    db.execute(
        """INSERT INTO task_history (task_id, task_title, task_date, action, from_status, to_status, detail)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (task.id, task.title, task.date.isoformat(), action, from_status, to_status, detail),
    )


# Timestamp side effects of moving into each status.
STATUS_TIMESTAMPS = {
    "pending": f"started_at = NULL, completed_at = NULL",
    "in_progress": f"started_at = COALESCE(started_at, {NOW}), completed_at = NULL",
    "done": f"started_at = COALESCE(started_at, {NOW}), completed_at = {NOW}",
}


def get_today() -> dt.date:
    """Server's local date. A dependency so tests can pin it."""
    return dt.date.today()


def ensure_not_locked(task: Task, today: dt.date) -> None:
    """Tasks whose date has passed are read-only."""
    if task.date < today:
        raise HTTPException(status_code=403, detail="This task's date has passed, so it can no longer be changed.")


def ensure_not_past(target: dt.date, today: dt.date) -> None:
    if target < today:
        raise HTTPException(status_code=400, detail="Tasks can't be scheduled on a date that has already passed.")


@router.get("", response_model=list[Task])
def list_tasks(
    date: Optional[dt.date] = None,
    year: Optional[int] = Query(None, ge=1970, le=9999),
    month: Optional[int] = Query(None, ge=1, le=12),
    status_: Optional[Status] = Query(None, alias="status"),
    db: sqlite3.Connection = Depends(get_db),
):
    where, params = [], []
    if date:
        where.append("m.year = ? AND m.month = ? AND d.day = ?")
        params += [date.year, date.month, date.day]
    if year:
        where.append("m.year = ?")
        params.append(year)
    if month:
        where.append("m.month = ?")
        params.append(month)
    if status_:
        where.append("t.status = ?")
        params.append(status_)
    sql = TASK_SELECT
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY m.year DESC, m.month DESC, d.day DESC, t.id DESC"
    return [Task(**dict(r)) for r in db.execute(sql, params).fetchall()]


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: int, db: sqlite3.Connection = Depends(get_db)):
    return fetch_task(db, task_id)


@router.post("", response_model=Task, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    db: sqlite3.Connection = Depends(get_db),
    today: dt.date = Depends(get_today),
):
    ensure_not_past(payload.date, today)
    day_id = get_or_create_day(db, payload.date)
    cur = db.execute(
        "INSERT INTO tasks (day_id, title, description, status) VALUES (?, ?, ?, ?)",
        (day_id, payload.title.strip(), payload.description, payload.status),
    )
    task_id = cur.lastrowid
    if payload.status != "pending":
        db.execute(f"UPDATE tasks SET {STATUS_TIMESTAMPS[payload.status]} WHERE id = ?", (task_id,))
    task = fetch_task(db, task_id)
    log_history(db, task, "created", to_status=task.status)
    db.commit()
    return task


@router.put("/{task_id}", response_model=Task)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: sqlite3.Connection = Depends(get_db),
    today: dt.date = Depends(get_today),
):
    current = fetch_task(db, task_id)
    ensure_not_locked(current, today)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "date" in changes:
        ensure_not_past(changes["date"], today)

    sets: list[str] = []
    params: list = []
    edited: list[str] = []

    title = changes.get("title", current.title).strip()
    if title != current.title:
        sets.append("title = ?")
        params.append(title)
        edited.append("title")
    if "description" in changes and changes["description"] != current.description:
        sets.append("description = ?")
        params.append(changes["description"])
        edited.append("description")

    new_date = changes.get("date", current.date)
    moved = new_date != current.date
    if moved:
        sets.append("day_id = ?")
        params.append(get_or_create_day(db, new_date))

    new_status = changes.get("status", current.status)
    status_changed = new_status != current.status
    if status_changed:
        sets.append("status = ?")
        params.append(new_status)
        sets.append(STATUS_TIMESTAMPS[new_status])

    if not sets:
        return current

    db.execute(
        f"UPDATE tasks SET {', '.join(sets)}, updated_at = {NOW} WHERE id = ?",
        (*params, task_id),
    )
    updated = fetch_task(db, task_id)

    if edited:
        log_history(db, updated, "updated", detail=", ".join(edited))
    if moved:
        log_history(db, updated, "moved", detail=f"{current.date.isoformat()} → {new_date.isoformat()}")
        prune_empty_calendar(db)
    if status_changed:
        log_history(db, updated, "status_changed", from_status=current.status, to_status=new_status)

    db.commit()
    return updated


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: sqlite3.Connection = Depends(get_db),
    today: dt.date = Depends(get_today),
):
    current = fetch_task(db, task_id)
    ensure_not_locked(current, today)
    log_history(db, current, "deleted", from_status=current.status)
    db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))  # history.task_id -> NULL
    prune_empty_calendar(db)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
