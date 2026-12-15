"""MCP tools: actions the LLM can decide to call."""

import datetime as dt
from collections.abc import Awaitable
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from daylock_mcp.api import DayLockApi, DayLockApiError
from daylock_mcp.server import AppContext, mcp

# Same allowed values as backend/app/models.py
TaskTitle = Literal["Gym", "Communication", "AI", "Cloud/DevOps", "SAP BTP"]
Status = Literal["pending", "in_progress", "done"]
Action = Literal["created", "updated", "status_changed", "moved", "deleted"]

TaskId = Annotated[int, Field(gt=0, description="Task id (get it from list_tasks)")]
Description = Annotated[str, Field(max_length=2000, description="Details, e.g. '1 hr legs + core'")]

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


def _api(ctx: Context) -> DayLockApi:
    app: AppContext = ctx.request_context.lifespan_context
    return app.api


async def _call[T](awaitable: Awaitable[T]) -> T:
    """Turn backend errors into ToolError so the model sees the real reason."""
    try:
        return await awaitable
    except DayLockApiError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(title="List tasks for a day", annotations=READ_ONLY)
async def list_tasks(
    ctx: Context,
    date: Annotated[dt.date, Field(description="Day to list, format YYYY-MM-DD")],
    status: Status | None = None,
) -> list[dict[str, Any]]:
    """List DayLock tasks for one date, with their status (pending, in_progress, done)."""
    return await _call(_api(ctx).list_tasks(date=date.isoformat(), status=status))


@mcp.tool(
    title="Create a task",
    annotations=ToolAnnotations(destructive_hint=False, open_world_hint=False),
)
async def create_task(
    ctx: Context,
    title: TaskTitle,
    date: Annotated[dt.date, Field(description="Today or a future date, YYYY-MM-DD")],
    description: Description = "",
    status: Status = "pending",
) -> dict[str, Any]:
    """Create a DayLock task for today or a future date.

    Past dates are rejected because days lock once they pass.
    """
    return await _call(
        _api(ctx).create_task(
            title=title, date=date.isoformat(), description=description, status=status
        )
    )


@mcp.tool(
    title="Change a task's status",
    annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True, open_world_hint=False),
)
async def set_task_status(ctx: Context, task_id: TaskId, status: Status) -> dict[str, Any]:
    """Set a task to pending, in_progress (started) or done.

    Only tasks dated today or later can change. Use list_tasks first to find the task id.
    """
    return await _call(_api(ctx).update_task(task_id, status=status))


@mcp.tool(
    title="Edit a task",
    annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True, open_world_hint=False),
)
async def update_task(
    ctx: Context,
    task_id: TaskId,
    title: TaskTitle | None = None,
    date: Annotated[dt.date | None, Field(description="New date, YYYY-MM-DD (not in the past)")] = None,
    description: Description | None = None,
) -> dict[str, Any]:
    """Change a task's title, date or details. Only send the fields to change.

    Only tasks dated today or later can be edited, and they can't move to a past date.
    Use set_task_status to change status.
    """
    return await _call(
        _api(ctx).update_task(
            task_id,
            title=title,
            date=date.isoformat() if date else None,
            description=description,
        )
    )


@mcp.tool(title="Month overview", annotations=READ_ONLY)
async def get_calendar(
    ctx: Context,
    year: Annotated[int, Field(ge=1970, le=9999)],
    month: Annotated[int, Field(ge=1, le=12)],
) -> dict[str, Any]:
    """Per-day task counts (total, pending, in_progress, done) for one month.

    Only days that have tasks are listed.
    """
    return await _call(_api(ctx).get_calendar(year, month))


@mcp.tool(title="Activity history", annotations=READ_ONLY)
async def get_history(
    ctx: Context,
    action: Action | None = None,
    to_status: Status | None = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 20,
) -> dict[str, Any]:
    """The activity log, newest first.

    Filter with action and to_status, e.g. action=status_changed + to_status=done
    lists finished tasks.
    """
    return await _call(_api(ctx).get_history(action=action, to_status=to_status, limit=limit))


@mcp.tool(title="Progress summary", annotations=READ_ONLY)
async def get_tracker_summary(ctx: Context) -> dict[str, Any]:
    """Overall progress: totals by status, overdue count, completion rate,
    and tasks finished in the last 7 days."""
    return await _call(_api(ctx).get_tracker_summary())