import path from "node:path";

export const TOOL_CLASSES = new Map([
  ...["read", "readfile", "read_file", "view", "search", "grep", "glob", "list", "list_directory", "agent", "todo"].map((tool) => [tool, "read"]),
  ...["edit", "write", "create", "patch", "apply_patch", "applypatch", "inserteditintofile", "replace", "delete", "remove", "rename", "move", "save",
    "edit_file", "write_file", "create_file", "delete_file", "move_file", "movefile", "rename_file", "renamefile", "str_replace"].map((tool) => [tool, "write"]),
  ...["execute", "bash", "shell", "terminal", "run_in_terminal", "runinterminal"].map((tool) => [tool, "execute"]),
]);
export const CONTROL_PLANE_PREFIXES = [
  ".github/agents/", ".github/factory/", ".github/skills/", ".github/instructions/",
  ".github/copilot-instructions.md", ".github/copilot/settings.json", "docs/plans/_TEMPLATE.plan.md",
];

export function denial(reason) {
  const decision = { permissionDecision: "deny", permissionDecisionReason: reason };
  return { hookSpecificOutput: { hookEventName: "preToolUse", ...decision }, ...decision };
}

export function evaluatePolicy(parsed, env = process.env, root = parsed.cwd) {
  if (!parsed.ok) return denial(`parse-error: ${parsed.error}`);
  const { agent, toolName, targets, parallel, taskFiles } = parsed;
  const toolClass = TOOL_CLASSES.get(toolName) ?? "unknown";
  if (toolClass === "read") return null;
  if ((agent === "reviewer" || agent.endsWith("-gate")) && ["write", "unknown"].includes(toolClass)) {
    return denial("read-only-role: review roles cannot use edit or unknown tools");
  }
  const scoped = agent === "architect" || (agent === "builder" && parallel);
  if ((scoped && toolClass === "unknown") || (agent === "architect" && toolClass === "execute")) {
    return denial("unknown-tool: tool is not allowed for this role");
  }

  const relative = targets.map((target) => path.relative(root, target).split(path.sep).join("/"));
  const protectedTarget = relative.some((file) => CONTROL_PLANE_PREFIXES.some((entry) => {
    const [target, control] = [file, entry].map((value) => value.toLowerCase());
    return !target || control === target || control.startsWith(`${target}/`) || (control.endsWith("/") && target.startsWith(control));
  }));
  if (protectedTarget && env.BUILDER_FACTORY_MAINTAINER !== "1") {
    return denial("control-plane: protected path requires maintainer mode");
  }
  if (toolClass !== "write") return null;
  if (agent === "architect" && (!relative.length || relative.some((target) => !target.startsWith("docs/plans/")))) {
    return denial("outside-scope: architect edits are limited to docs/plans/**");
  }
  if (agent === "builder" && parallel && (!targets.length || targets.some((target) => !taskFiles.includes(target)))) {
    return denial("outside-scope: parallel builder edits are limited to task files");
  }
  return null;
}
