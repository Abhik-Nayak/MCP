import datetime as dt
import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, Query

from ..db import TASK_SELECT, get_db
from ..models import Action, HistoryEntry, HistoryPage, Status, TrackerSummary

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=HistoryPage)
def list_history(
    action: Optional[Action] = None,
    to_status: Optional[Status] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: sqlite3.Connection = Depends(get_db),
):
    """Activity log, newest first. e.g. ?action=status_changed&to_status=done lists finished tasks."""
    where, params = [], []
    if action:
        where.append("action = ?")
        params.append(action)
    if to_status:
        where.append("to_status = ?")
        params.append(to_status)
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    total = db.execute(f"SELECT COUNT(*) FROM task_history {clause}", params).fetchone()[0]
    rows = db.execute(
        f"SELECT * FROM task_history {clause} ORDER BY changed_at DESC, id DESC LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()
    return HistoryPage(total=total, items=[HistoryEntry(**dict(r)) for r in rows])


@router.get("/summary", response_model=TrackerSummary)
def tracker_summary(
    today: Optional[dt.date] = Query(None, description="Client's local date; defaults to server date"),
    db: sqlite3.Connection = Depends(get_db),
):
    today = today or dt.date.today()
    week_start = (today - dt.timedelta(days=6)).isoformat()
    row = db.execute(
        f"""
        SELECT COUNT(*)                                          AS total,
               COALESCE(SUM(status = 'pending'), 0)              AS pending,
               COALESCE(SUM(status = 'in_progress'), 0)          AS in_progress,
               COALESCE(SUM(status = 'done'), 0)                 AS done,
               COALESCE(SUM(status != 'done' AND date < ?), 0)   AS overdue,
               COALESCE(SUM(substr(completed_at, 1, 10) >= ?), 0) AS completed_last_7_days
        FROM ({TASK_SELECT})
        """,
        (today.isoformat(), week_start),
    ).fetchone()
    data = dict(row)
    data["completion_rate"] = round(data["done"] / data["total"], 4) if data["total"] else 0.0
    return TrackerSummary(**data)
