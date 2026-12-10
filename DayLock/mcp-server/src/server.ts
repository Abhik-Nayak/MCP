import {
  McpServer,
  ResourceTemplate,
} from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import type { CallToolResult } from "@modelcontextprotocol/sdk/types.js";
import {
  api,
  DayLockApiError,
  TASK_STATUSES,
  TASK_TITLES,
} from "./daylockApi.js";

// 1. The server: its name/version are sent to the client during `initialize`
const server = new McpServer({ name: "daylock", version: "1.0.0" });
const DateStr = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/)
  .describe("Date as YYYY-MM-DD");
/** Server-local date as YYYY-MM-DD (same "today" the backend uses). */
const todayISO = () => new Date().toLocaleDateString("en-CA");

const ok = (data: unknown): CallToolResult => ({
  content: [{ type: "text", text: JSON.stringify(data, null, 2) }],
});

const fail = (message: string): CallToolResult => ({
  content: [{ type: "text", text: message }],
  isError: true,
});

/** Run a backend call and turn known failures into MCP tool errors (not crashes). */
async function run(call: () => Promise<unknown>): Promise<CallToolResult> {
  try {
    return ok(await call());
  } catch (e) {
    if (e instanceof DayLockApiError)
      return fail(`DayLock refused (${e.status}): ${e.message}`);
    if (e instanceof TypeError)
      return fail(
        "Can't reach the DayLock backend. Is it running on port 8000?",
      );
    throw e;
  }
}

// Tools
// 2. A tool = name + metadata (description + input schema) + handler
server.registerTool(
  "list_tasks",
  {
    title: "List tasks for a day",
    description:
      "List DayLock tasks for one date, with their status (pending, in_progress, done).",
    inputSchema: {
      date: DateStr,
    },
    annotations: { readOnlyHint: true },
  },
  async ({ date }) => run(() => api.tasksForDate(date)),
);

server.registerTool(
  "create_task",
  {
    title: "Create a task",
    description:
      "Create a DayLock task for today or a future date. Past dates are rejected because days lock once they pass.",
    inputSchema: {
      title: z.enum(TASK_TITLES).describe("Task category"),
      date: DateStr,
      description: z
        .string()
        .max(2000)
        .optional()
        .describe("Details, e.g. '1 hr legs + core'"),
      status: z.enum(TASK_STATUSES).optional().describe("Defaults to pending"),
    },
  },
  async (args) => run(() => api.createTask(args)),
);

server.registerTool(
  "set_task_status",
  {
    title: "Change a task's status",
    description:
      "Set a task to pending, in_progress (started) or done. Only tasks dated today or later can change. Use list_tasks first to find the task id.",
    inputSchema: {
      task_id: z.number().int().positive(),
      status: z.enum(TASK_STATUSES),
    },
    annotations: { idempotentHint: true },
  },
  async ({ task_id, status }) => run(() => api.updateTask(task_id, { status })),
);

server.registerTool(
  "update_task",
  {
    title: "Edit a task",
    description:
      "Change a task's title, date or details. Only tasks dated today or later can be edited, and they can't be moved to a past date. Use set_task_status to change status.",
    inputSchema: {
      task_id: z.number().int().positive(),
      title: z.enum(TASK_TITLES).optional(),
      date: DateStr.optional(),
      description: z.string().max(2000).optional(),
    },
  },
  async ({ task_id, ...changes }) =>
    run(() => api.updateTask(task_id, changes)),
);

server.registerTool(
  "get_calendar",
  {
    title: "Month overview",
    description:
      "Per-day task counts (total, pending, in_progress, done) for one month. Only days with tasks are listed.",
    inputSchema: {
      year: z.number().int().min(1970).max(9999),
      month: z.number().int().min(1).max(12),
    },
    annotations: { readOnlyHint: true },
  },
  async ({ year, month }) => run(() => api.calendar(year, month)),
);

server.registerTool(
  "get_history",
  {
    title: "Activity history",
    description:
      "The activity log, newest first. Filter with action and to_status, e.g. action=status_changed + to_status=done lists finished tasks.",
    inputSchema: {
      action: z
        .enum(["created", "updated", "status_changed", "moved", "deleted"])
        .optional(),
      to_status: z.enum(TASK_STATUSES).optional(),
      limit: z.number().int().min(1).max(50).default(20),
    },
    annotations: { readOnlyHint: true },
  },
  async (params) => run(() => api.history(params)),
);

server.registerTool(
  "get_tracker_summary",
  {
    title: "Progress summary",
    description:
      "Overall progress: totals by status, overdue count, completion rate and tasks finished in the last 7 days.",
    inputSchema: {},
    annotations: { readOnlyHint: true },
  },
  async () => run(() => api.summary()),
);

// Resources
// A static resource: one fixed URI
server.registerResource(
  "today",
  "daylock://today",
  {
    title: "Today's tasks",
    description: "Today's date and all tasks scheduled for today, with status.",
    mimeType: "application/json",
  },
  async (uri) => {
    const date = todayISO();
    const tasks = await api.tasksForDate(date);
    return {
      contents: [
        {
          uri: uri.href,
          mimeType: "application/json",
          text: JSON.stringify({ date, tasks }, null, 2),
        },
      ],
    };
  },
);

// A resource template: the URI has {variables}, like an Express route "/calendar/:year/:month"
server.registerResource(
  "calendar",
  new ResourceTemplate("daylock://calendar/{year}/{month}", {
    list: undefined,
  }),
  {
    title: "Month calendar",
    description:
      "Per-day task counts for a month, e.g. daylock://calendar/2026/12",
    mimeType: "application/json",
  },
  async (uri, { year, month }) => {
    const data = await api.calendar(Number(year), Number(month));
    return {
      contents: [
        {
          uri: uri.href,
          mimeType: "application/json",
          text: JSON.stringify(data, null, 2),
        },
      ],
    };
  },
);

//Prompt
// Prompt 1: the server fetches the data and puts it into the message
server.registerPrompt(
  "daily_review",
  {
    title: "Daily review",
    description:
      "Review one day's DayLock tasks: done, in progress, missed, plus one suggestion.",
    argsSchema: { date: DateStr.optional() },
  },
  async ({ date }) => {
    const day = date ?? todayISO();
    const tasks = await api.tasksForDate(day);
    return {
      description: `Daily review for ${day}`,
      messages: [
        {
          role: "user",
          content: {
            type: "text",
            text:
              `Review my DayLock day ${day}. Tasks (JSON):\n${JSON.stringify(tasks, null, 2)}\n\n` +
              `Group them into Done, In progress and Missed/Pending. ` +
              `Then give one concrete suggestion for tomorrow. Keep it under 120 words.`,
          },
        },
      ],
    };
  },
);

// Prompt 2: instructions only. The model gathers the data with your tools
server.registerPrompt(
  "plan_tomorrow",
  {
    title: "Plan tomorrow",
    description: "Plan tomorrow's DayLock tasks from my categories and recent misses.",
    argsSchema: { focus: z.string().optional().describe("Optional focus, e.g. 'more AI practice'") },
  },
  ({ focus }) => ({
    messages: [
      {
        role: "user",
        content: {
          type: "text",
          text:
            `Today is ${todayISO()}. Plan my DayLock tasks for tomorrow.\n` +
            `1. Call get_tracker_summary and get_history (to_status=done, limit=20) to see what I finish and what I miss.\n` +
            `2. Suggest one task per category (${TASK_TITLES.join(", ")}) with a short, concrete description.\n` +
            `3. ${focus ? `Prioritise: ${focus}.` : "Prioritise categories I missed recently."}\n` +
            `4. Show me the plan and wait for my confirmation before calling create_task.`,
        },
      },
    ],
  }),
);

// 3. Transport: talk JSON-RPC over stdin/stdout
const transport = new StdioServerTransport();
await server.connect(transport);
console.error("daylock mcp-server running on stdio"); // stderr only: stdout is the protocol
