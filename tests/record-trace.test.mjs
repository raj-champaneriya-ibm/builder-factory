import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { readJson, repoPath, withTempDir } from "./helpers.mjs";

const recorder = repoPath("scripts/record-trace.mjs");

function record(cwd, payload, env = {}) {
  const { BUILDER_FACTORY_TRACE_DIR: _unset, ...base } = process.env;
  const result = spawnSync(process.execPath, [recorder], {
    cwd,
    env: { ...base, ...env },
    input: typeof payload === "string" ? payload : JSON.stringify(payload),
    encoding: "utf8",
    timeout: 8000,
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout, "", "the recorder never returns a hook decision");
}

const payload = (cwd) => ({
  cwd,
  sessionId: "s-1",
  timestamp: "2026-12-15T10:00:00.000Z",
  toolName: "bash",
  toolArgs: JSON.stringify({ command: "node --test tests/a.test.mjs", body: "x".repeat(1000) }),
  toolResult: { resultType: "success", textResultForLlm: `${"log\n".repeat(200)}<exited with exit code 0>` },
});

test("hooks.json registers the recorder on postToolUse", () => {
  const { hooks } = readJson("com.github.copilot/hooks/hooks.json");
  assert.match(hooks.postToolUse[0].command, /scripts\/record-trace\.mjs/);
});

test("records nothing when BUILDER_FACTORY_TRACE_DIR is unset", (t) => {
  const cwd = withTempDir(t, "record-trace-");
  record(cwd, payload(cwd));
  assert.deepEqual(fs.readdirSync(cwd), []);
});

test("appends one redacted JSONL record per tool call", (t) => {
  const cwd = withTempDir(t, "record-trace-");
  const env = { BUILDER_FACTORY_TRACE_DIR: "traces", BUILDER_FACTORY_AGENT: "builder-factory:builder" };
  record(cwd, payload(cwd), env);
  record(cwd, payload(cwd), env);
  const lines = fs.readFileSync(path.join(cwd, "traces", "2026-12-15-s-1.jsonl"), "utf8").trim().split("\n").map((line) => JSON.parse(line));
  assert.equal(lines.length, 2);
  const [entry] = lines;
  assert.equal(entry.agent, "builder");
  assert.equal(entry.tool, "bash");
  assert.equal(entry.args.command, "node --test tests/a.test.mjs");
  assert.deepEqual(Object.keys(entry.args.body).sort(), ["length", "redacted", "sha256"]);
  assert.equal(entry.result.type, "success");
  assert.ok(entry.result.tail.endsWith("<exited with exit code 0>") && entry.result.tail.length <= 300);
});

test("malformed input never fails the tool call", (t) => {
  const cwd = withTempDir(t, "record-trace-");
  record(cwd, "{not json", { BUILDER_FACTORY_TRACE_DIR: "traces" });
  assert.equal(fs.existsSync(path.join(cwd, "traces")), false);
});
