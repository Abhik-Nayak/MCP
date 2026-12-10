# DayLock × MCP: Build Plan

**Goal:** let an AI assistant use DayLock in plain language ("What did I finish this week?", "Add Gym for tomorrow", "Start my AI task").

**Order:** MCP first, with no LLM API key needed (Phases 0-3). Then the LLM-powered parts (Phases 4-5), where you see the same thing done without MCP and build your own AI host.

---

## How we work through this plan (instructor mode)

> **Instruction for Claude. Follow this in every session.** Full rules are in [CLAUDE.md](CLAUDE.md#working-mode-instructor-mandatory-set-by-the-user).

- Claude is the **instructor**. The user writes every line of code and runs every command.
- For each step, Claude gives the **goal**, **where** (a file link), the **code or command**, **why** (1-2 lines), and a **check**.
- Go **one step at a time**: Claude gives a step, the user does it and says "done", Claude reviews the change, then gives the next step.
- **Small steps can be grouped. Long steps are split.** Never give a whole phase at once.
- Claude may read files and run read-only checks (tests, build) to verify. Claude doesn't make changes unless the user explicitly asks.

---

## 1. Why MCP? (the short answer)

You're right: an LLM can already call your functions. That's **function calling** (tool use): you send tool schemas with the request, the model replies "call `create_task` with these arguments", your code runs it and sends back the result. MCP doesn't make the model smarter, and it doesn't replace function calling. MCP *uses* function calling under the hood.

What MCP adds is a **standard way to package and connect tools**:

| | Function calling only | With MCP |
|---|---|---|
| Where the tools live | Inside your app's code | In a separate **MCP server** (its own process or service) |
| Who can use them | Only the app you wrote them in | Any MCP-capable app: Claude Desktop, Claude Code, VS Code, Cursor, your own app |
| Adding a new app | Copy the tool code and schemas into it | Point the app at the server. No code changes |
| Tool list | Hard-coded in each request | Found when the app connects (`tools/list`) |
| Beyond tools | Tools only | Tools + **Resources** (read-only data) + **Prompts** (reusable templates) |

**Node analogy:** function calling is like writing your DB queries inside each route handler. MCP is like putting them behind a REST API with a spec, so any client can use them. MCP is that spec, written for AI apps.

**An MCP server contains no LLM.** It only exposes tools. The model comes from whichever app connects to it, which is why Phases 1-3 need no API key.

**You don't need MCP when:** you have one app, one model provider, and a few tools that only that app uses. Plain function calling is simpler there. Use MCP when the tools should work in **more than one AI app**, or come from someone else.

---

## 2. MCP terms you will implement

| Term | What it is | In DayLock |
|---|---|---|
| **Host** | The AI app the user talks to. It runs the LLM loop | Claude Code / Claude Desktop (Phase 3), your own `chat.ts` (Phase 5) |
| **Client** | The connector inside the host. One client per server connection | Inside Claude Code (Phase 3), `Client` in `chat.ts` (Phase 5) |
| **Server** | The process that exposes capabilities over MCP | `mcp-server/src/server.ts` (Phase 1) |
| **Tool** | An action the **model** decides to call | `list_tasks`, `create_task`, `set_task_status`, … |
| **Resource** | Read-only data identified by a URI. The **app** decides when to load it | `daylock://today`, `daylock://calendar/2026/12` |
| **Prompt** | A reusable prompt template. The **user** picks it (often as a slash command) | `daily_review`, `plan_tomorrow` |
| **Transport** | How client and server exchange messages | **stdio** (local process, Phases 1-5), **Streamable HTTP** (remote, Phase 6) |
| **JSON-RPC 2.0** | The message format on the wire | You'll read the raw messages in Phase 2 |
| **Lifecycle** | `initialize` → `initialized` → requests | You'll see this in the Inspector (Phase 2) |
| **Capabilities** | What each side supports, agreed during `initialize` | Your server will declare tools, resources and prompts |

---

## 3. Target architecture

```
  Phases 1-3, 5 (MCP)
  ┌──────────────┐  stdio / HTTP  ┌────────────────┐       ┌──────────────┐
  │ Host         │◄──JSON-RPC────►│ DayLock MCP    │──────►│ DayLock REST │
  │ (Inspector,  │                │ server         │ fetch │ API + SQLite │
  │  Claude Code,│                │ (Node.js / TS) │       │ (Python,     │
  │  chat.ts)    │                │ tools/res/prmpt│       │  rules here) │
  │  └ MCP client│                └────────────────┘       └──────▲───────┘
  └──────┬───────┘                                                │
         │ LLM (Claude Code's own, or Groq gpt-oss in Phase 5)    │ same REST API
         ▼                                                        │
       LLM                                                        │
                                                                  │
  Phase 4 (no MCP: the comparison)                                │
  ┌──────────────────────────────────────────┐                    │
  │ DayLock backend: /api/assistant          │────────────────────┘
  │ tools hard-coded here, calls Groq LLM    │
  └──────────────────────────────────────────┘
```

**Key design decisions:**
- **The MCP server calls the DayLock REST API.** It doesn't touch SQLite directly, so the business rules (day lock, allowed titles, history logging) stay in one place. The MCP server is a thin adapter, the same way a BFF layer would be in Node.
- **The MCP server and client are Node.js/TypeScript, and the backend stays Python.** They only talk over HTTP and MCP, so the languages don't need to match. The official TypeScript SDK is `@modelcontextprotocol/sdk`.

---

## 4. Folder layout when done

```
DayLock/
├── backend/                       # Python (FastAPI). Unchanged, except Phase 4
│   └── app/routers/assistant.py   # Phase 4: AI without MCP (Python)
├── mcp-server/                    # Phase 1: the MCP server (Node.js + TS)
│   ├── package.json  tsconfig.json
│   ├── src/
│   │   ├── server.ts              # McpServer: tools, resources, prompts
│   │   └── daylockApi.ts          # small fetch wrapper around the REST API
│   ├── build/                     # compiled JS (what hosts run)
│   └── test/server.test.ts        # Phase 7
└── mcp-client/                    # Phase 5: your own host + client (Node.js + TS)
    ├── package.json  tsconfig.json
    └── src/chat.ts
```

---

# Part A: MCP first (no LLM API key needed)

## Phase 0: Setup (20 min)

1. In `mcp-server/`: run `npm init -y`, then:
   - Set `"type": "module"` in `package.json`. The SDK is ESM-only.
   - Install `@modelcontextprotocol/sdk` and `zod`. Use the zod version the SDK's README says.
   - Install `typescript`, `tsx` and `@types/node` as dev dependencies.
2. `tsconfig.json`: set `module` / `moduleResolution` to `NodeNext`, `outDir` to `build`, `rootDir` to `src`, and turn on `strict`.
3. Add these scripts to `package.json`:
   - `build`: `tsc`
   - `dev`: `tsx src/server.ts`
   - `inspect`: `npx @modelcontextprotocol/inspector node build/server.js`

**Done when:**
- [ ] `npm run build` compiles an empty `src/server.ts` without errors
- [ ] The DayLock backend runs on `:8000`

---

## Phase 1: Build the DayLock MCP server (1 day)

1. `src/daylockApi.ts`: a small `fetch` client for the REST API.
   - The base URL comes from `process.env.DAYLOCK_API_URL` (default `http://localhost:8000`).
   - Throw a clear `Error` when the response isn't OK, and include the backend's `detail` message.
2. `src/server.ts` using the TypeScript SDK's `McpServer`:
   ```ts
   import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
   import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
   import { z } from "zod";

   const server = new McpServer({ name: "daylock", version: "1.0.0" });

   server.registerTool("list_tasks",
     { description: "List DayLock tasks for a date (YYYY-MM-DD)", inputSchema: { date: z.string() } },
     async ({ date }) => ({ content: [{ type: "text", text: JSON.stringify(await api.tasksForDate(date)) }] })
   );

   await server.connect(new StdioServerTransport());   // stdio transport
   ```
   The Zod shape becomes the tool's JSON Schema (`inputSchema`) automatically.
3. **Tools** (actions):
   - `list_tasks`, `create_task`, `set_task_status`, `update_task`, `get_calendar`, `get_history`, `get_tracker_summary`
   - Leave `delete_task` out for now, because deleting can't be undone.
   - For `title` and `status`, use `z.enum([...])` with the backend's allowed values, so the model sees the valid options.
4. **Resources** (read-only context), with `server.registerResource`:
   - `daylock://today`: today's tasks and status.
   - `daylock://calendar/{year}/{month}`: a resource template (`new ResourceTemplate(...)`), which takes parameters.
5. **Prompts** (user-picked templates), with `server.registerPrompt`:
   - `daily_review`: "Summarize today: done, in progress, missed; suggest one improvement."
   - `plan_tomorrow`: "Plan tomorrow from my categories and recent misses."
6. **Errors:** when the backend refuses something (e.g. the 403 day lock), return `{ content: [...], isError: true }` with the backend's message. Don't crash the server.
7. Log with **`console.error` only**. In stdio mode, stdout carries the protocol, so a stray `console.log` breaks it.

**Done when:**
- [x] `npm run build` passes, and `node build/server.js` starts and waits silently (it's listening on stdin)
- [x] Every tool has a clear one-line description and typed parameters

---

## Phase 2: See how MCP works inside (half a day)

1. Run the Inspector with `npm run inspect`, which starts `node build/server.js` over stdio. Rebuild first after any change.
2. Click through and watch the **raw JSON-RPC** messages:
   ```
   → initialize          (client version + capabilities)
   ← result              (server name + capabilities: tools, resources, prompts)
   → notifications/initialized
   → tools/list          ← [{name, description, inputSchema}, ...]
   → tools/call {name:"list_tasks", arguments:{date:"2026-12-02"}}
   ← {content:[{type:"text", text:"..."}], isError:false}
   → resources/read {uri:"daylock://today"}
   → prompts/get {name:"daily_review"}
   ```
3. Call a tool with bad input and a locked date. Check how errors come back (`isError: true`).
4. Compare the `tools/list` output with your `registerTool` calls. The `inputSchema` was generated from your Zod shapes.
5. Write 5-10 lines in your own notes on what `initialize` agrees on and what each message does.

**Done when:**
- [ ] You can explain the message sequence without looking at it
- [ ] You can match each `tools/list` entry to its `registerTool` call

---

## Phase 3: Plug into real hosts, with zero code changes (1-2 hours)

The host brings its own LLM, which is why no API key is needed here.

1. **Claude Code:**
   ```
   claude mcp add daylock -- node C:\GitProjects\MCP\DayLock\mcp-server\build\server.js
   ```
2. **Claude Desktop:** add the same command to `%APPDATA%\Claude\claude_desktop_config.json` under `mcpServers`:
   - `"command": "node"`
   - `"args": ["C:\\GitProjects\\MCP\\DayLock\\mcp-server\\build\\server.js"]`

   Use absolute paths.
3. Try it:
   - "What did I finish this week?"
   - "Add Communication for tomorrow"
   - Use the `daily_review` prompt
   - Attach `daylock://today`
4. Optional: add it to VS Code or Cursor too. It's the same server and the same config shape.

**Done when:**
- [ ] The same server works in 2 different hosts
- [ ] The day-lock refusal shows up correctly in a host

**What to notice:** one server, many AI apps, and you didn't write any host code. **That's the reason for MCP.** Part B shows what you'd have to write without it.

---

# Part B: The LLM-powered parts (Groq API key needed)

**LLM provider: Groq** (free tier), through its OpenAI-compatible API.

| Setting | Value |
|---|---|
| Base URL | `https://api.groq.com/openai/v1` |
| SDK | The official OpenAI SDK, pointed at Groq with `base_url`: the `openai` pip package in Phase 4 (Python backend) and the `openai` npm package in Phase 5 (Node client) |
| Model | **`openai/gpt-oss-120b`**: the most reliable at tool calling of the three models available |
| Fallback model | `openai/gpt-oss-20b`: faster, but makes more tool-call mistakes |
| API key | Stored in the `GROQ_API_KEY` env var. Never commit it |

**Rate limits:** 30 requests per minute, 1,000 per day, **8,000 tokens per minute**, 200,000 tokens per day. Tokens per minute is the real limit, because every request resends the system prompt, the tool schemas and the history. Expect about 1-3 questions per minute. To stay under it:
- Keep tool descriptions short.
- Start a fresh conversation for each test.
- Cap the tool loop at about 5 rounds.
- On a `429` error, wait a minute.

## Phase 4: The same AI assistant WITHOUT MCP (half a day)

Now build it the "normal" way: plain function calling inside your backend. This is the comparison that shows what MCP saved you, and it's also what Claude Code does internally. **This phase is Python** (it lives in the FastAPI backend), which also gives you some FastAPI practice.

1. **API key:** create one at https://console.groq.com and set it with `setx GROQ_API_KEY "gsk_..."`, then open a new terminal. Install `openai` in the `backend` venv.
2. Create `backend/app/routers/assistant.py` with `POST /api/assistant` that takes `{ "message": "..." }`.
3. Define 4 tools as **hand-written** schemas in OpenAI format: `list_tasks(date)`, `create_task(title, date, description?)`, `set_task_status(task_id, status)`, `get_tracker_summary()`.
   ```python
   {"type": "function", "function": {
       "name": "list_tasks",
       "description": "List DayLock tasks for a date.",
       "parameters": {"type": "object",
                      "properties": {"date": {"type": "string", "description": "YYYY-MM-DD"}},
                      "required": ["date"]}}}
   ```
4. Write the **manual tool loop** (on purpose; it shows you the mechanics):
   ```python
   client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=os.environ["GROQ_API_KEY"])
   messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_message}]

   for _ in range(5):                                   # cap rounds (rate limits)
       resp = client.chat.completions.create(model="openai/gpt-oss-120b",
                                             messages=messages, tools=TOOLS)
       msg = resp.choices[0].message
       if not msg.tool_calls:                           # no tool needed -> final answer
           break
       messages.append(msg.model_dump(exclude_none=True))   # assistant turn incl. tool_calls
       for call in msg.tool_calls:                      # one "tool" message per call
           args = json.loads(call.function.arguments)
           messages.append({"role": "tool", "tool_call_id": call.id,
                            "content": run_tool(call.function.name, args)})
   ```
5. Each tool runs your existing logic (call the task functions, or the REST API internally).
6. Put today's date in the system prompt, so "tomorrow" and "this week" resolve correctly.
7. **Errors:** if the API returns 403 (locked day), return the error as the tool message's content, e.g. `{"error": "Dec 1 is locked"}`, and let the model explain it to the user. The OpenAI format has no `is_error` flag. Catch `openai.RateLimitError` (429) and return a friendly "try again in a minute".

**Done when:**
- [ ] "What did I finish on Dec 2?" returns the right tasks
- [ ] "Add Gym for tomorrow, 1 hour legs" creates the task
- [ ] "Mark Dec 1 Gym as done" is refused politely (day lock)

**What to notice:** compare this with Phases 1-3:
- These tools live only inside this backend. No other AI app can use them.
- You hand-wrote the schemas that `tools/list` gave you for free.
- A second app would need all of this code copied into it.

---

## Phase 5: Build your own host + client (1 day)

Now put the two halves together: your own AI app that uses your MCP server, like Claude Code does.

1. **Set up `mcp-client/`** the same way as the server (`"type": "module"`, TypeScript, `tsx`). Install `@modelcontextprotocol/sdk` and `openai` (npm).
2. **`src/chat.ts`**, a terminal chat using `node:readline`:
   ```ts
   import { Client } from "@modelcontextprotocol/sdk/client/index.js";
   import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";

   const mcp = new Client({ name: "daylock-chat", version: "1.0.0" });
   await mcp.connect(new StdioClientTransport({ command: "node", args: ["../mcp-server/build/server.js"] }));

   const { tools } = await mcp.listTools();
   const openaiTools = tools.map(t => ({ type: "function" as const,
     function: { name: t.name, description: t.description, parameters: t.inputSchema } }));
   ```
   - Run the same Groq tool loop as Phase 4, written in TS with `new OpenAI({ baseURL: "https://api.groq.com/openai/v1", apiKey: process.env.GROQ_API_KEY })`.
   - Each tool call becomes `await mcp.callTool({ name, arguments: JSON.parse(call.function.arguments) })`.
   - Join the text items in `result.content` and send them back as the `tool` message.
3. **Compare with Phase 4.** The loop is the same idea, in another language. The difference is that the tool list now comes from the server when you connect, so a new tool on the server shows up here with no client change.
4. **Swap the model:** change `gpt-oss-120b` to `gpt-oss-20b` and nothing else. The MCP server doesn't care which LLM is used. That's MCP being model-agnostic.

**Done when:**
- [ ] `npx tsx src/chat.ts` answers DayLock questions through MCP
- [ ] A new tool added to the server appears in `chat.ts` without touching the client

---

# Part C: Going further

## Phase 6: Remote server over HTTP (half a day, optional)

1. Add an HTTP entry point (`src/http.ts`): an Express app that serves `/mcp` through the SDK's `StreamableHTTPServerTransport`, on its own port such as **8001** (the backend uses 8000). Keep the stdio entry point too.
2. Connect the Inspector over HTTP (no key needed), and switch `chat.ts` to `StreamableHTTPClientTransport`.
3. Add a simple bearer-token check. Never expose a server that can change data without auth. (MCP's full answer for remote servers is OAuth. Read about it, but don't build it yet.)
4. Note: some LLM APIs can connect to a remote MCP server themselves. The Claude API's MCP connector is one example. It isn't part of this plan because we're using Groq, and it needs a public HTTPS URL.

**Done when:**
- [ ] Two clients can use one running server at the same time

---

## Phase 7: Make it production-ready (half a day)

1. **Errors:** turn REST errors into clear tool errors ("Dec 1 is locked; past days can't be changed").
2. **Config:** read `DAYLOCK_API_URL` and the token from env vars. No hard-coded URLs.
3. **Tests (`vitest`):** connect a `Client` to your server in-process with the SDK's `InMemoryTransport.createLinkedPair()`, so no subprocess is needed. Run them against the backend on a test DB (`DB_PATH`), covering the happy path, a locked day and an invalid title.
4. **Tool descriptions:** reread every description and parameter name. They act as the model's instructions.
5. **Docs:** add an "MCP" section to `README.md` with how to run the server and connect a host.

**Done when:**
- [ ] Tests pass
- [ ] A teammate can connect the server using only the README

---

## Gotchas to remember

- **stdout is the protocol in stdio mode.** Use `console.error`, never `console.log`.
- **Hosts run the compiled `build/server.js`.** Run `npm run build` after every change, then restart the host or reconnect.
- **Hosts need absolute paths** to `server.js`.
- **The SDK is ESM-only:** use `"type": "module"`, `NodeNext`, and `.js` endings in import paths, even in `.ts` files.
- **The backend must be running.** The MCP server is only an adapter.
- **Keep business rules in the backend**, not in the MCP server.
- **Tool descriptions are prompts.** Vague descriptions cause wrong tool calls.
- **Be careful with destructive tools** (delete). Add them last, and make it obvious what they do.

---

## Progress tracker

**Part A: MCP (no API key)**
- [x] Phase 0: Setup (done 2026-12-07)
- [ ] Phase 1: MCP server (tools, resources, prompts). **In progress:** Steps 1-4 done; **next is Step 5 (Prompts)**
- [ ] Phase 2: Inspect JSON-RPC internals
- [ ] Phase 3: Connected to Claude Code + Claude Desktop

**Part B: LLM API (Groq key needed)**
- [ ] Phase 4: AI without MCP (`/api/assistant`)
- [ ] Phase 5: Own host + client (`chat.ts`)

**Part C: Going further**
- [ ] Phase 6: Streamable HTTP (optional)
- [ ] Phase 7: Errors, config, tests, docs

---

## Session log

| Date | Done | Next session starts with |
|---|---|---|
| 2026-12-07 | **Phase 0** complete (Node/TS project, tsconfig, build, scripts). **Phase 1 Steps 1-4**: `src/daylockApi.ts` (fetch client + `DayLockApiError`); `src/server.ts` with 7 tools (`list_tasks`, `create_task`, `set_task_status`, `update_task`, `get_calendar`, `get_history`, `get_tracker_summary`), `run()`/`ok()`/`fail()` error helpers (`isError: true`), and 2 resources (`daylock://today`, template `daylock://calendar/{year}/{month}`). All verified with the Inspector CLI. | **2026-12-10**: Phase 1 **Step 5: Prompts** (`daily_review`, `plan_tomorrow`), then finish Phase 1 → Phase 2 (Inspector UI + JSON-RPC internals) |
