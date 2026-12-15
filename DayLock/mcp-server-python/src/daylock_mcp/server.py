from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server import MCPServer

from daylock_mcp.api import DayLockApi
from daylock_mcp.config import Settings

@dataclass
class AppContext:
    """Shared objects that live as long as the server process."""

    api: DayLockApi

@asynccontextmanager
async def lifespan(_server: MCPServer) -> AsyncIterator[AppContext]:
    """Runs once: setup before the first request, cleanup on shutdown."""
    api = DayLockApi.from_settings(Settings())
    try:
        yield AppContext(api=api)
    finally:
        await api.aclose()

mcp = MCPServer(
    name="daylock-py",
    version="0.1.0",
    instructions=(
        "Tools for DayLock, a daily task tracker. "
        "Past days are locked (read-only). Dates use YYYY-MM-DD."
    ),
    lifespan=lifespan,
)

# Import the modules that register tools. Their decorators run on import.
from daylock_mcp import prompts, resources, tools  # noqa: E402, F401