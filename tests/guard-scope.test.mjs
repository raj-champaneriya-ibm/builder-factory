import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { repoPath, withTempDir } from "./helpers.mjs";

const guard = repoPath("scripts/guard-scope.mjs");

function invoke(cwd, payload, extraEnv = {}) {
  const result = spawnSync(process.execPath, [guard], {
    cwd,
    env: { ...process.env, BUILDER_FACTORY_MAINTAINER: "0", ...extraEnv },
    input: typeof payload === "string" ? payload : JSON.stringify(payload),
    encoding: "utf8",
    timeout: 8000,
  });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout.trim() ? JSON.parse(result.stdout) : null;
}

function decision(result) {
  return result?.hookSpecificOutput?.permissionDecision ?? result?.permissionDecision;
}

const workspace = (t) => withTempDir(t, "guard-scope-");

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
    tool_name: "edit",
    tool_input: { file_path: "README.md" },
  });
  assert.equal(result, null);
});

test("chains local hooks and reports the first failure", { skip: process.platform === "win32" }, (t) => {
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
  const marker = path.join(cwd, "hook-ran.txt");
  installHooks(cwd, "record.mjs", `import fs from "node:fs"; fs.writeFileSync(${JSON.stringify(marker)}, "ran");`);

  const result = invoke(cwd, {
    cwd,
    toolName: "readFile",
    toolArgs: JSON.stringify({ filePath: "README.md" }),
  });
  assert.equal(result, null);
  assert.equal(fs.existsSync(marker), false);
});

test("restricted roles deny unknown tools and structured writes outside their policy", (t) => {
  const cwd = workspace(t);
  for (const [payload, reason] of [
    [{ agent: "architect", tool_name: "unclassified" }, "unknown-tool"],
    [{ agent: "architect", tool_name: "move_file", tool_input: { source: "docs/plans/a.md", destination: "archive.md" } }, "outside-scope"],
    [edit("reviewer", "docs/plans/a.md"), "read-only-role"],
    [edit("editorial-gate", "docs/plans/a.md"), "read-only-role"],
    [edit("builder", ".github/factory/hooks.json"), "control-plane"],
    [edit("architect", "docs/plans/_TEMPLATE.plan.md"), "control-plane"],
    [edit("builder", ".github"), "control-plane"],
  ]) {
    const result = invoke(cwd, payload);
    assert.equal(result.permissionDecision, "deny");
    assert.equal(result.permissionDecisionReason, result.hookSpecificOutput.permissionDecisionReason);
    assert.ok(result.permissionDecisionReason.startsWith(`${reason}:`), result.permissionDecisionReason);
  }
  assert.equal(invoke(cwd, edit("builder", ".github/factory/hooks.json"), { BUILDER_FACTORY_MAINTAINER: "1" }), null);
});

test("malformed input returns a structured parse denial", (t) => {
  const cwd = workspace(t);
  for (const input of ["{", { toolName: "edit", toolInput: { uri: "file:///workspace/%ZZ" } }]) {
    assert.match(invoke(cwd, input).permissionDecisionReason, /^parse-error:/);
  }
});

function installHooks(cwd, name, source, hooks = [name]) {
  const folder = path.join(cwd, ".github", "factory", "hooks");
  fs.mkdirSync(folder, { recursive: true });
  fs.writeFileSync(path.join(folder, name), source, { mode: 0o644 });
  fs.writeFileSync(path.join(folder, "..", "hooks.json"), JSON.stringify({ hooks }));
}

test("manifest selects non-executable Node hooks from the repository root with a reduced environment", (t) => {
  const cwd = workspace(t);
  const git = spawnSync("git", ["init", "--quiet"], { cwd, encoding: "utf8" });
  assert.equal(git.status, 0, git.stderr);
  const sub = path.join(cwd, "nested");
  fs.mkdirSync(sub);
  installHooks(cwd, "check.mjs", `
    if (process.env.BUILDER_FACTORY_TEST_PRIVATE) throw new Error("unexpected environment variable");
    console.log(JSON.stringify({ decision: "deny", reason: "fixture rule" }));
  `);
  fs.writeFileSync(path.join(cwd, ".github/factory/hooks/extra.mjs"), "throw new Error('unlisted hook');", { mode: 0o755 });
  const result = invoke(sub, edit("builder", "content.md"), { BUILDER_FACTORY_TEST_PRIVATE: "sentinel" });
  assert.match(result.permissionDecisionReason, /^policy-deny: check\.mjs: fixture rule$/);
  const protectedEdit = invoke(sub, edit("builder", "../.github/factory/hooks.json"));
  assert.match(protectedEdit.permissionDecisionReason, /^control-plane:/);
});

test("missing manifest does not activate non-executable scripts", (t) => {
  const cwd = workspace(t);
  installHooks(cwd, "check.mjs", "throw new Error('hook must remain inactive');");
  fs.unlinkSync(path.join(cwd, ".github/factory/hooks.json"));
  assert.equal(invoke(cwd, edit("builder", "content.md")), null);
});

test("invalid manifests deny rather than falling back to discovery", (t) => {
  const cwd = workspace(t);
  installHooks(cwd, "check.mjs", "", ["missing.mjs"]);
  assert.match(invoke(cwd, edit("builder", "content.md")).permissionDecisionReason, /^hook-error:/);
});

test("a hung Node hook returns a timeout decision", (t) => {
  const cwd = workspace(t);
  installHooks(cwd, "check.mjs", "setInterval(() => {}, 1000);");
  assert.match(invoke(cwd, edit("builder", "content.md")).permissionDecisionReason, /^hook-timeout: check\.mjs$/);
});
