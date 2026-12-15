"""MCP resources: read-only data the app (or user) chooses to load."""

import datetime as dt
from typing import Annotated, Any

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ResourceError
from pydantic import Field

from daylock_mcp.api import DayLockApi, DayLockApiError
from daylock_mcp.config import Settings
from daylock_mcp.server import AppContext, mcp

def _api(ctx: Context) -> DayLockApi:
    app: AppContext = ctx.request_context.lifespan_context
    return app.api

@mcp.resource(
    "daylock://today",
    name="today",
    title="Today's tasks",
    description="Today's date and all tasks scheduled for today, with status.",
    mime_type="application/json",
)
async def today_tasks() -> dict[str, Any]:
    # Static resources get no Context in mcp v2, so this read uses its own short-lived client.
    today = dt.date.today().isoformat()
    api = DayLockApi.from_settings(Settings())
    try:
        tasks = await api.list_tasks(date=today)
    except DayLockApiError as exc:
        raise ResourceError(str(exc)) from exc
    finally:
        await api.aclose()
    return {"date": today, "tasks": tasks}


@mcp.resource(
    "daylock://calendar/{year}/{month}",
    name="calendar",
    title="Month calendar",
    description="Per-day task counts for a month, e.g. daylock://calendar/2026/12",
    mime_type="application/json",
)
async def month_calendar(
    ctx: Context,
    year: Annotated[int, Field(ge=1970, le=9999)],
    month: Annotated[int, Field(ge=1, le=12)],
) -> dict[str, Any]:
    try:
        return await _api(ctx).get_calendar(year, month)
    except DayLockApiError as exc:
        raise ResourceError(str(exc)) from exc