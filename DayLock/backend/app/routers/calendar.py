import calendar as cal
import sqlite3

from fastapi import APIRouter, Depends, Path

from ..db import get_db
from ..models import CalendarMonth, DaySummary

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get("/{year}/{month}", response_model=CalendarMonth)
def month_summary(
    year: int = Path(ge=1970, le=9999),
    month: int = Path(ge=1, le=12),
    db: sqlite3.Connection = Depends(get_db),
):
    """Per-day task counts for one month (only days that have tasks are listed)."""
    rows = db.execute(
        """
        SELECT d.day,
               COUNT(t.id)                    AS total,
               SUM(t.status = 'pending')      AS pending,
               SUM(t.status = 'in_progress')  AS in_progress,
               SUM(t.status = 'done')         AS done
        FROM months m
        JOIN month_days d ON d.month_id = m.id
        JOIN tasks t      ON t.day_id = d.id
        WHERE m.year = ? AND m.month = ?
        GROUP BY d.day
        ORDER BY d.day
        """,
        (year, month),
    ).fetchall()
    return CalendarMonth(
        year=year,
        month=month,
        days_in_month=cal.monthrange(year, month)[1],
        days=[DaySummary(**dict(r)) for r in rows],
    )
