import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, Field

Status = Literal["pending", "in_progress", "done"]
Action = Literal["created", "updated", "status_changed", "moved", "deleted"]

# Allowed task titles (the UI dropdown). Keep in sync with TASK_TITLES in frontend/src/types.ts.
# Only new/edited tasks are checked; older tasks keep whatever title they were saved with.
TaskTitle = Literal["Gym", "Communication", "AI", "Cloud/DevOps", "SAP BTP"]


class TaskCreate(BaseModel):
    title: TaskTitle
    description: str = Field(default="", max_length=2000)
    date: dt.date
    status: Status = "pending"


class TaskUpdate(BaseModel):
    title: Optional[TaskTitle] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    date: Optional[dt.date] = None
    status: Optional[Status] = None


class Task(BaseModel):
    id: int
    title: str
    description: str
    status: Status
    date: dt.date
    created_at: str
    updated_at: str
    started_at: Optional[str]
    completed_at: Optional[str]


class DaySummary(BaseModel):
    day: int
    total: int
    pending: int
    in_progress: int
    done: int


class CalendarMonth(BaseModel):
    year: int
    month: int
    days_in_month: int
    days: list[DaySummary]


class HistoryEntry(BaseModel):
    id: int
    task_id: Optional[int]
    task_title: str
    task_date: dt.date
    action: Action
    from_status: Optional[Status]
    to_status: Optional[Status]
    detail: Optional[str]
    changed_at: str


class HistoryPage(BaseModel):
    total: int
    items: list[HistoryEntry]


class TrackerSummary(BaseModel):
    total: int
    pending: int
    in_progress: int
    done: int
    overdue: int
    completion_rate: float
    completed_last_7_days: int
