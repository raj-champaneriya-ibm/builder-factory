import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";

const guard = path.resolve("scripts/guard-scope.mjs");

function invoke(cwd, payload) {
  const result = spawnSync(process.execPath, [guard], {
    cwd,
    input: JSON.stringify(payload),
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout.trim() ? JSON.parse(result.stdout) : null;
}

function decision(result) {
  return result?.hookSpecificOutput?.permissionDecision ?? result?.permissionDecision;
}

function workspace(t) {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), "guard-scope-"));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  return cwd;
}

function edit(agent, filePath, extra = {}) {
  return {
    cwd: extra.cwd,
    hook_event_name: "preToolUse",
    agent,
    tool_name: "edit",
    tool_input: { file_path: filePath },
    ...extra,
  };
}

test("allows architect edits under docs/plans", (t) => {
  const cwd = workspace(t);
  assert.equal(invoke(cwd, edit("architect", "docs/plans/feature.plan.md", { cwd })), null);
});

test("blocks architect edits outside docs/plans", (t) => {
  const cwd = workspace(t);
  const result = invoke(cwd, edit("architect", "src/index.mjs", { cwd }));
  assert.equal(decision(result), "deny");
  assert.match(result.hookSpecificOutput.permissionDecisionReason, /docs\/plans/);
});

test("blocks parallel builder edits outside task files", (t) => {
  const cwd = workspace(t);
  const result = invoke(cwd, edit("builder", "src/out-of-scope.mjs", {
    cwd,
    parallel: true,
    taskFiles: ["scripts/guard-scope.mjs", "tests/guard-scope.test.mjs"],
  }));
  assert.equal(decision(result), "deny");
  assert.match(result.hookSpecificOutput.permissionDecisionReason, /task files/);
});

test("missing consuming repository hooks directory is a no-op", (t) => {
  const cwd = workspace(t);
  const result = invoke(cwd, {
    cwd,
    tool_name: "read",
    tool_input: { file_path: "README.md" },
  });
  assert.equal(result, null);
});

test("chains local hooks and reports the first failure", (t) => {
  const cwd = workspace(t);
  const hooks = path.join(cwd, ".github", "factory", "hooks");
  fs.mkdirSync(hooks, { recursive: true });
  const marker = path.join(cwd, "hook-ran.txt");
  fs.writeFileSync(path.join(hooks, "01-record.mjs"), [
    "import fs from \"node:fs\";",
    "fs.readFileSync(0, \"utf8\");",
    "fs.writeFileSync(" + JSON.stringify(marker) + ", \"ran\");",
  ].join("\n"));
  fs.chmodSync(path.join(hooks, "01-record.mjs"), 0o755);
  fs.writeFileSync(path.join(hooks, "02-fail.sh"), "#!/bin/sh\necho \"policy failed\" >&2\nexit 7\n");
  fs.chmodSync(path.join(hooks, "02-fail.sh"), 0o755);

  const result = invoke(cwd, {
    cwd,
    tool_name: "edit",
    tool_input: { file_path: "README.md" },
  });
  assert.equal(fs.readFileSync(marker, "utf8"), "ran");
  assert.equal(decision(result), "deny");
  assert.match(result.hookSpecificOutput.permissionDecisionReason, /policy failed/);
});


test("normalizes stringified tool args and plugin-prefixed agents", (t) => {
  const cwd = workspace(t);
  const architect = invoke(cwd, {
    cwd,
    agent: "builder-factory:architect",
    toolName: "insertEditIntoFile",
    toolArgs: JSON.stringify({ file_path: "src/index.mjs", file_text: "export {};\n" }),
  });
  assert.equal(decision(architect), "deny");
  assert.match(architect.hookSpecificOutput.permissionDecisionReason, /docs\/plans/);

  const builder = invoke(cwd, {
    cwd,
    agent: "builder-factory:builder",
    parallel: true,
    taskFiles: ["scripts/guard-scope.mjs"],
    toolName: "write",
    toolArgs: JSON.stringify({ filePath: "unlisted.mjs", content: "export {};\n" }),
  });
  assert.equal(decision(builder), "deny");
  assert.match(builder.hookSpecificOutput.permissionDecisionReason, /task files/);
});

test("read-only tools pass through without running local hooks", (t) => {
  const cwd = workspace(t);
  const hooks = path.join(cwd, ".github", "factory", "hooks");
  fs.mkdirSync(hooks, { recursive: true });
  const marker = path.join(cwd, "hook-ran.txt");
  const hook = path.join(hooks, "record.mjs");
  fs.writeFileSync(hook, "import fs from \"node:fs\"; fs.writeFileSync(" + JSON.stringify(marker) + ", \"ran\");");
  fs.chmodSync(hook, 0o755);

  const result = invoke(cwd, {
    cwd,
    toolName: "readFile",
    toolArgs: JSON.stringify({ filePath: "README.md" }),
  });
  assert.equal(result, null);
  assert.equal(fs.existsSync(marker), false);
});
