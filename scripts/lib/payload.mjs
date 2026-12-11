import path from "node:path";
import { fileURLToPath } from "node:url";

/** @type {ReadonlySet<string>} */
export const PATH_KEYS = new Set(["path", "file", "filePath", "file_path", "target", "targetPath", "target_path", "targetFile", "target_file", "fileName", "filename", "uri"]);
const PATCH_KEYS = new Set(["patch", "diff", "input"]);

export function extractPatchPaths(text) {
  const targets = [];
  let oldLines = 0;
  let newLines = 0;
  for (const line of text.split(/\r?\n/)) {
    if ((oldLines || newLines) && /^[ +-]/.test(line)) {
      if (line[0] !== "+") oldLines--;
      if (line[0] !== "-") newLines--;
      if (oldLines < 0 || newLines < 0) throw new TypeError("invalid diff hunk");
      continue;
    }
    const hunk = /^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@/.exec(line);
    if (hunk) [oldLines, newLines] = [Number(hunk[1] ?? 1), Number(hunk[2] ?? 1)];
    if (line.startsWith("diff --git ")) {
      const pair = /^diff --git a\/(.+) b\/(.+)$/.exec(line);
      if (!pair || pair[1].includes(" b/")) throw new TypeError("unsupported Git patch paths");
      targets.push(...pair.slice(1));
    }
    const directive = /^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$/.exec(line);
    if (directive) targets.push(directive[1]);
    const target = /^(?:---|\+\+\+) ([^\t]+)(?:\t|$)/.exec(line)?.[1];
    if (target && target !== "/dev/null") {
      if (target.startsWith('"')) throw new TypeError("unsupported quoted patch path");
      targets.push(target.replace(/^[ab]\//, ""));
    }
  }
  if (oldLines || newLines) throw new TypeError("incomplete diff hunk");
  return targets;
}

function collectPaths(value, key = "") {
  if (typeof value === "string") {
    if (PATH_KEYS.has(key) || key === "paths") return value.trim() ? [value] : [];
    return PATCH_KEYS.has(key) ? extractPatchPaths(value) : [];
  }
  if (Array.isArray(value)) return value.flatMap((entry) => collectPaths(entry, key));
  return value && typeof value === "object"
    ? Object.entries(value).flatMap(([name, entry]) => collectPaths(entry, name))
    : [];
}

function firstString(...values) {
  return values.map((value) => typeof value === "string" ? value.trim() : "").find(Boolean) ?? "";
}

function toAbsolute(cwd, target) {
  if (target.includes("\0")) throw new TypeError("invalid path");
  return path.resolve(cwd, /^file:\/\//i.test(target) ? fileURLToPath(target) : target);
}

function parseTaskFiles(value) {
  if (typeof value === "string") {
    value = value.trim().startsWith("[") ? JSON.parse(value) : value.split(",").map((item) => item.trim()).filter(Boolean);
  }
  if (!Array.isArray(value) || value.some((file) => typeof file !== "string" || !file.trim())) {
    throw new TypeError("invalid task files");
  }
  return value;
}

export function parseHookPayload(rawStdin, env = process.env, fallbackCwd = process.cwd()) {
  try {
    const payload = JSON.parse(rawStdin);
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) throw new TypeError("expected an event object");
    const cwd = toAbsolute(fallbackCwd, firstString(payload.cwd, payload.workspaceRoot, payload.workspace_root) || ".");
    const agent = firstString(payload.agent?.name, payload.agent, payload.agentName, payload.agent_name, env.BUILDER_FACTORY_AGENT)
      .replace(/^[^:]+:/, "").toLowerCase();
    const toolName = firstString(payload.toolName, payload.tool_name, payload.tool?.name, payload.tool).toLowerCase();
    const input = payload.toolInput ?? payload.tool_input ?? payload.toolArgs ?? payload.tool_args
      ?? payload.arguments ?? payload.input ?? payload.tool?.input ?? payload.tool?.arguments ?? {};
    const toolInput = typeof input === "string" ? JSON.parse(input) : input;
    const targets = collectPaths(toolInput);
    if (/^(move|rename)(?:_?file)?$/.test(toolName)) {
      const { source, destination, oldPath, newPath } = toolInput ?? {};
      const endpoints = [[source, oldPath], [destination, newPath]].map((values) => values.find((value) => typeof value === "string" && value.trim()));
      if (endpoints.includes(undefined)) throw new TypeError("move requires both paths");
      targets.push(...endpoints);
    }
    const parallel = /^(true|1|yes|parallel)$/i.test(String(payload.parallel ?? env.BUILDER_FACTORY_PARALLEL ?? ""));
    const taskFiles = parallel ? parseTaskFiles(payload.taskFiles ?? env.BUILDER_FACTORY_TASK_FILES ?? []) : [];
    const absolute = (target) => toAbsolute(cwd, target);
    return { ok: true, cwd, agent, toolName, toolInput, targets: [...new Set(targets.map(absolute))], parallel, taskFiles: taskFiles.map(absolute) };
  } catch (error) {
    if (!(error instanceof SyntaxError || error instanceof TypeError || error instanceof URIError)) throw error;
    return { ok: false, error: "invalid hook JSON, arguments, or paths" };
  }
}
