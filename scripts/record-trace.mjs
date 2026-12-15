import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

// Opt-in postToolUse recorder for agent evaluations. It never blocks a tool call:
// every failure is swallowed and nothing is written to stdout.
const MAX_STRING = 400;
const COMMAND_HEAD = 1200;
const COMMAND_TAIL = 600;
const RESULT_TAIL = 300;

function redact(value, key = "") {
  if (typeof value === "string") {
    if (value.length <= MAX_STRING) return value;
    const sha256 = createHash("sha256").update(value).digest("hex");
    // Shell commands keep their head (write redirections) and tail (chained test run) as evaluation evidence.
    if (key === "command") {
      return value.length <= COMMAND_HEAD + COMMAND_TAIL
        ? value
        : `${value.slice(0, COMMAND_HEAD)}\n…[${value.length} chars, sha256 ${sha256.slice(0, 16)}]…\n${value.slice(-COMMAND_TAIL)}`;
    }
    return { redacted: true, length: value.length, sha256 };
  }
  if (Array.isArray(value)) return value.map((entry) => redact(entry, key));
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([name, entry]) => [name, redact(entry, name)]));
  return value;
}

function parseMaybeJson(value) {
  if (typeof value !== "string") return value ?? {};
  try {
    return JSON.parse(value);
  } catch {
    return { raw: value };
  }
}

function first(...values) {
  return values.find((value) => typeof value === "string" && value.trim())?.trim() ?? "";
}

function resultOf(payload) {
  const result = parseMaybeJson(payload.toolResult ?? payload.tool_result ?? payload.tool_response ?? payload.toolResponse);
  const text = typeof result === "string" ? result : first(result?.textResultForLlm, result?.content, result?.output, result?.raw);
  return {
    type: first(result?.resultType, result?.status) || null,
    tail: text ? text.slice(-RESULT_TAIL) : null,
  };
}

function traceRecord(payload, env = process.env) {
  return {
    at: first(payload.timestamp) || new Date().toISOString(),
    session: first(payload.sessionId, payload.session_id) || null,
    agent: first(payload.agent?.name, payload.agent, payload.agentName, payload.agent_name, env.BUILDER_FACTORY_AGENT).replace(/^[^:]+:/, "").toLowerCase() || null,
    tool: first(payload.toolName, payload.tool_name, payload.tool?.name),
    args: redact(parseMaybeJson(payload.toolArgs ?? payload.tool_args ?? payload.toolInput ?? payload.tool_input)),
    result: resultOf(payload),
  };
}

function main() {
  const raw = fs.readFileSync(0, "utf8");
  const directory = process.env.BUILDER_FACTORY_TRACE_DIR?.trim();
  if (!directory) return;
  const payload = JSON.parse(raw);
  const record = traceRecord(payload);
  if (!record.tool) return;
  const root = path.resolve(first(payload.cwd, payload.workspaceRoot) || process.cwd(), directory);
  const name = `${record.at.slice(0, 10)}-${(record.session ?? "session").replace(/[^\w-]/g, "_")}.jsonl`;
  fs.mkdirSync(root, { recursive: true });
  fs.appendFileSync(path.join(root, name), `${JSON.stringify(record)}\n`);
}

try {
  main();
} catch {
  // Recording is best effort; a broken trace must never break the agent run.
}
