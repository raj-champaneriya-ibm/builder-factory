import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

const EDIT_TOOL_PATTERN = /(edit|write|create|patch|applypatch|replace|delete|remove|rename|save)/i;
const PATH_KEYS = new Set(["path", "file", "filePath", "file_path", "target", "targetPath", "target_path", "targetFile", "target_file", "fileName", "filename", "uri"]);

function firstString(...values) {
  for (const value of values) {
    if (typeof value === "string" && value.trim()) return value.trim();
    if (value && typeof value === "object" && typeof value.name === "string" && value.name.trim()) return value.name.trim();
  }
  return "";
}

function nested(payload, key) {
  return [payload?.metadata, payload?.context, payload?.factory, payload?.session]
    .map((value) => value?.[key])
    .find((value) => value !== undefined);
}

function agentName(payload) {
  return firstString(
    payload?.agent,
    payload?.agentName,
    payload?.agent_name,
    nested(payload, "agent"),
    nested(payload, "agentName"),
    nested(payload, "agent_name"),
    process.env.BUILDER_FACTORY_AGENT,
  ).replace(/^[^:]+:/, "").toLowerCase();
}

function truthy(value) {
  return value === true || value === 1 || /^(true|1|yes|parallel)$/i.test(String(value ?? ""));
}

function parallelMode(payload) {
  return truthy(payload?.parallel ?? payload?.mode ?? nested(payload, "parallel") ?? nested(payload, "mode") ?? process.env.BUILDER_FACTORY_PARALLEL);
}

function taskFiles(payload) {
  const value = payload?.taskFiles ?? payload?.task_files ?? payload?.files ?? payload?.scope?.files ?? payload?.task?.files ?? nested(payload, "taskFiles") ?? nested(payload, "task_files") ?? process.env.BUILDER_FACTORY_TASK_FILES;
  if (Array.isArray(value)) return value.filter((item) => typeof item === "string");
  if (typeof value !== "string") return [];
  if (value.trim().startsWith("[")) {
    try {
      const parsed = JSON.parse(value);
      if (Array.isArray(parsed)) return parsed.filter((item) => typeof item === "string");
    } catch {
      return [];
    }
  }
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function toolName(payload) {
  return firstString(payload?.toolName, payload?.tool_name, typeof payload?.tool === "string" ? payload.tool : payload?.tool?.name).replaceAll(" ", "");
}

function toolInput(payload) {
  const value = payload?.toolInput ?? payload?.tool_input ?? payload?.toolArgs ?? payload?.tool_args ?? payload?.arguments ?? payload?.input ?? payload?.tool?.input ?? payload?.tool?.arguments ?? {};
  if (typeof value !== "string") return value;
  try {
    return JSON.parse(value);
  } catch {
    return {};
  }
}

function isEditTool(payload) {
  const tool = toolName(payload);
  return Boolean(tool && EDIT_TOOL_PATTERN.test(tool));
}

function collectPaths(value, found = [], key = "") {
  if (typeof value === "string") {
    if (PATH_KEYS.has(key)) found.push(...stripFileUri(value));
    if (key === "patch" || key === "diff") found.push(...pathsFromPatch(value));
    return found;
  }
  if (!value || typeof value !== "object") return found;
  for (const [childKey, childValue] of Object.entries(value)) {
    if (typeof childValue === "string" && PATH_KEYS.has(childKey)) found.push(...stripFileUri(childValue));
    else collectPaths(childValue, found, childKey);
  }
  return found;
}

function stripFileUri(value) {
  if (!value.trim()) return [];
  return [value.startsWith("file://") ? decodeURI(value.slice(7)) : value];
}

function pathsFromPatch(patch) {
  const found = [];
  for (const line of patch.split("\n")) {
    let match = line.match(/^\*\*\* (?:Add|Update|Delete) File: (.+)$/);
    if (match) found.push(match[1].trim());
    match = line.match(/^\+\+\+ (?:b\/)?(.+)$/);
    if (match && match[1] !== "/dev/null") found.push(match[1].trim());
    match = line.match(/^diff --git a\/(.+) b\/(.+)$/);
    if (match) found.push(match[2].trim());
  }
  return found;
}

function relativePath(cwd, target) {
  const absolute = path.isAbsolute(target) ? path.normalize(target) : path.resolve(cwd, target);
  return path.relative(cwd, absolute).split(path.sep).join("/");
}

function outsideWorkspace(target) {
  return target.startsWith("../") || target === ".." || path.isAbsolute(target);
}

function denial(reason, targets) {
  const detail = `${reason}: ${targets.join(", ")}`;
  return {
    hookSpecificOutput: {
      hookEventName: "preToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: detail,
    },
    permissionDecision: "deny",
    permissionDecisionReason: detail,
  };
}

function deniedScope(payload, cwd) {
  if (!isEditTool(payload)) return null;

  const targets = [...new Set(collectPaths(toolInput(payload)))].map((target) => relativePath(cwd, target));
  if (!targets.length) return null;

  const agent = agentName(payload);
  if (agent === "architect") {
    const blocked = targets.filter((target) => outsideWorkspace(target) || !(target.startsWith("docs/plans/") && target.length > "docs/plans/".length));
    if (blocked.length) return denial("architect edits are limited to docs/plans/**", blocked);
  }

  if (agent === "builder" && parallelMode(payload)) {
    const allowed = new Set(taskFiles(payload).map((target) => relativePath(cwd, target)));
    const blocked = targets.filter((target) => !allowed.has(target));
    if (blocked.length) {
      const detail = allowed.size ? blocked : blocked.map((target) => `${target} (no task files provided)`);
      return denial("parallel builder edits are limited to task files", detail);
    }
  }
  return null;
}

function localHookDecision(result, hookName) {
  if (result.error) return denial(`local hook failed (${hookName})`, [result.error.message]);
  if (result.status !== 0) return denial(`local hook failed (${hookName})`, [result.stderr?.trim() || `exit code ${result.status ?? "unknown"}`]);

  const output = result.stdout?.trim();
  if (!output) return null;
  try {
    const parsed = JSON.parse(output);
    const decision = parsed?.hookSpecificOutput?.permissionDecision ?? parsed?.permissionDecision ?? parsed?.decision;
    if (parsed?.continue === false || /^(deny|block|reject)$/i.test(String(decision ?? ""))) {
      const reason = parsed?.hookSpecificOutput?.permissionDecisionReason ?? parsed?.permissionDecisionReason ?? parsed?.reason ?? "denied";
      return denial(`local hook denied the tool (${hookName})`, [reason]);
    }
  } catch {
    return null;
  }
  return null;
}

function runLocalHooks(cwd, rawPayload) {
  const directory = path.join(cwd, ".github", "factory", "hooks");
  if (!fs.existsSync(directory)) return null;
  let entries;
  try {
    entries = fs.readdirSync(directory, { withFileTypes: true });
  } catch {
    return null;
  }

  const hooks = entries.filter((entry) => entry.isFile() && /\.(?:mjs|sh)$/i.test(entry.name)).sort((a, b) => a.name.localeCompare(b.name));
  for (const entry of hooks) {
    const hookPath = path.join(directory, entry.name);
    if ((fs.statSync(hookPath).mode & 0o111) === 0) continue;
    const isModule = entry.name.toLowerCase().endsWith(".mjs");
    const result = spawnSync(isModule ? process.execPath : hookPath, isModule ? [hookPath] : [], { cwd, input: rawPayload, encoding: "utf8" });
    const failed = localHookDecision(result, entry.name);
    if (failed) return failed;
  }
  return null;
}

const rawPayload = fs.readFileSync(0, "utf8");
let payload;
try {
  payload = JSON.parse(rawPayload);
} catch {
  process.exit(0);
}

const cwd = path.resolve(firstString(payload?.cwd, payload?.workspaceRoot, payload?.workspace_root, process.cwd()));
const scopeDenial = deniedScope(payload, cwd);
if (scopeDenial) {
  process.stdout.write(JSON.stringify(scopeDenial));
  process.exit(0);
}

const localDenial = isEditTool(payload) ? runLocalHooks(cwd, rawPayload) : null;
if (localDenial) process.stdout.write(JSON.stringify(localDenial));
