# CLAUDE.md: DayLock

## Why this project exists
DayLock is a **learning vehicle for MCP (Model Context Protocol)**. The user built a real app first, and is now adding AI on top.
- **MCP first, with no LLM API key needed:** Phases 0-3 (server, Inspector, connecting to Claude Code / Claude Desktop).
- **Then the LLM API parts (Groq):** Phase 4 builds the same assistant without MCP (plain function calling, for comparison), and Phase 5 builds their own host + MCP client.

**Active roadmap: [MCP_PLAN.md](MCP_PLAN.md).** Check its progress tracker for the current phase before suggesting next steps. Status at last update (2026-12-07):
- **Phase 0:** done.
- **Phase 1:** Steps 1-4 done. `mcp-server/src/server.ts` has 7 tools and 2 resources, and `src/daylockApi.ts` is the API client.
- **Next session (planned 2026-12-10):** start with **Phase 1 Step 5: Prompts**.
- **Session log:** at the bottom of MCP_PLAN.md.

## Working mode: INSTRUCTOR (mandatory, set by the user)
Claude acts as **instructor and guide, not implementer**. The user writes every change themself to learn.

- **Don't make the changes.** Don't create or edit project files, and don't run commands that change the project, its dependencies or its data. Instead give the user:
  - **What** to do: the exact code and commands.
  - **Where** to do it: a clickable file link and the exact place in the file.
  - **Why**: 1-2 lines, no theory dump.
- **Reading and checking is allowed:** read files, review the user's code, and run read-only checks (tests, `npm run build`, a `curl` GET) to verify their work.
- **One step at a time.** Give the next step, then wait for the user to say it's done.
- **Review before moving on.** Read what they changed. Point out bugs or improvements, with links. Only then give the next step.
- **Size the steps.** Combine several small steps into one message. Split a long step into parts. Never dump a whole phase at once.
- **Step format:**
  - **Goal:** one line.
  - **Where:** a file link.
  - **Code / command.**
  - **Why:** 1-2 lines.
  - **Check:** how to confirm it worked.
- **Exception:** only make changes yourself when the user explicitly asks for that specific change (e.g. "do it for me", or updating this file or MCP_PLAN.md).

## About the user
- Strong in **Node.js / Express / TypeScript**; **beginner in Python/FastAPI** but wants professional, real-project code.
- Prefers **short, practical answers, no unnecessary theory**. Explain Python concepts by mapping them to Express/TS equivalents.
- Wants **clickable file/line links** when walking through code.
- Works on Windows (PowerShell); runs the backend and frontend servers themself.

## What the app does
A daily discipline tracker. You plan tasks per day on a calendar, track them through Pending → In progress → Done, and review your history.
- **Day lock:** a task dated before today is read-only: no edit, status change or delete (403). You can't create a task on a past date or move one into the past (400). "Today" is the server's local date (the `get_today` dependency in `backend/app/routers/tasks.py`).
- **Titles are a fixed list:** `Gym`, `Communication`, `AI`, `Cloud/DevOps`, `SAP BTP`. Enforced in `backend/app/models.py` (`TaskTitle`) **and** `frontend/src/types.ts` (`TASK_TITLES`). Keep the two in sync. Free-text details go in `description`.
- **History tracker:** `task_history` is an append-only log. It stores its own copy of each task's title and date, so entries survive deletes (`task_id` becomes NULL).

## Stack and layout
- `backend/`: FastAPI + SQLite. Raw SQL through the built-in `sqlite3` module, no ORM.
  - `app/main.py`: app setup, CORS, routers.
  - `app/routers/`: `tasks.py`, `calendar.py`, `history.py`.
  - `app/models.py`: Pydantic models. `app/db.py`: connection and helpers. `app/schema.sql`: tables.
- `frontend/`: React 19 + TypeScript + Vite. The dev server proxies `/api` to `:8000`.
- `mcp-server/` and `mcp-client/` (planned): **Node.js + TypeScript**, chosen by the user because it's their strong stack.
  - Uses the official `@modelcontextprotocol/sdk` (ESM-only: `"type": "module"`, `NodeNext`, `.js` import endings) with `zod` schemas.
  - The MCP server calls the Python backend's REST API with `fetch`. The two languages only meet over HTTP.
- DB hierarchy: `months(year, month)` → `month_days(month_id, day)` → `tasks(day_id, …)`, plus `task_history`. Day and month rows are created automatically and pruned when empty.

## Commands (from `DayLock/`)
- Backend: `cd backend; .venv\Scripts\python -m uvicorn app.main:app --reload` (port 8000, docs at `/docs`).
- Frontend: `cd frontend; npm run dev` (port 5173).
- Tests: `cd backend; .venv\Scripts\python -m pytest`. Tests pin "today" via `app.dependency_overrides[get_today]`.
- **Always run tools with `python -m …`.** The `.venv` launcher `.exe` files still point at the old `Project1` folder path.
- The frontend template has no ESLint config. `npm run build` (runs `tsc -b`) is the type check.

## Rules for working here
- **`backend/app.db` holds the user's real data** (their Dec 2026 task log). Copy it to `app.db.bak` before any direct DB change, and never wipe or reseed it without asking. Direct SQL edits are the only way to fix locked past days.
- Before starting servers, check whether the user's own servers are already on ports 8000/5173. Don't kill processes you didn't start.
- Keep business rules in the backend. The planned MCP server must call the REST API, not SQLite.
- **The LLM for Phases 4-5 is Groq, not the Claude API**, chosen by the user (free tier).
  - Phase 4 (Python backend): the `openai` pip package with `base_url="https://api.groq.com/openai/v1"`.
  - Phase 5 (Node client): the `openai` npm package with `baseURL`.
  - Model `openai/gpt-oss-120b` (fallback `openai/gpt-oss-20b`), and the key in the `GROQ_API_KEY` env var. Use the OpenAI tool format (`tools=[{"type": "function", ...}]`, `message.tool_calls`, `role: "tool"` results).
- **Groq limits:** 8,000 tokens per minute and 200,000 per day. Keep prompts and tool schemas small, cap tool-loop rounds, and handle `429` errors.
- New MCP work goes in `mcp-server/` and `mcp-client/` (Node.js/TS), as laid out in MCP_PLAN.md. In stdio mode, the server must log with `console.error` only. When a phase is finished, remind the user to tick the plan's progress tracker. Don't tick it yourself unless they ask.
