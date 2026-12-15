"""MCP prompts: reusable message templates the user picks (e.g. from a / menu)."""

import datetime as dt
import json
from typing import Annotated, get_args

from mcp.server.mcpserver import Context
from pydantic import Field

from daylock_mcp.server import AppContext, mcp
from daylock_mcp.tools import TaskTitle

@mcp.prompt(title="Daily review")
async def daily_review(
    ctx: Context,
    date: Annotated[str | None, Field(description="Day to review, YYYY-MM-DD (default: today)")] = None,
) -> str:
    """Review one day's DayLock tasks: done, in progress, missed, plus one suggestion."""
    day = date or dt.date.today().isoformat()
    app: AppContext = ctx.request_context.lifespan_context
    tasks = await app.api.list_tasks(date=day)
    return (
        f"Review my DayLock day {day}. Tasks (JSON):\n{json.dumps(tasks, indent=2)}\n\n"
        "Group them into Done, In progress and Missed/Pending. "
        "Then give one concrete suggestion for tomorrow. Keep it under 120 words."
    )

@mcp.prompt(title="Plan tomorrow")
def plan_tomorrow(
    focus: Annotated[str | None, Field(description="Optional focus, e.g. 'more AI practice'")] = None,
) -> str:
    """Plan tomorrow's DayLock tasks from my categories and recent misses."""
    priority = f"Prioritise: {focus}." if focus else "Prioritise categories I missed recently."
    return (
        f"Today is {dt.date.today().isoformat()}. Plan my DayLock tasks for tomorrow.\n"
        "1. Call get_tracker_summary and get_history (to_status=done, limit=20) "
        "to see what I finish and what I miss.\n"
        f"2. Suggest one task per category ({', '.join(get_args(TaskTitle))}) "
        "with a short, concrete description.\n"
        f"3. {priority}\n"
        "4. Show me the plan and wait for my confirmation before calling create_task."
    )