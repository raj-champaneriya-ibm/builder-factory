import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { extractPatchPaths, parseHookPayload } from "../scripts/lib/payload.mjs";
import { evaluatePolicy } from "../scripts/lib/policy.mjs";

const cwd = path.resolve("fixture-workspace");
const parse = (payload) => parseHookPayload(JSON.stringify(payload), {}, cwd);

test("normalizes prefixed role, structured argument aliases, and all array targets", () => {
  const parsed = parse({
    agent: { name: "builder-factory:builder" }, toolArgs: JSON.stringify({ paths: ["one.md", "./two.md", "./one.md"] }),
    toolName: "Edit", parallel: true, taskFiles: '["one.md", "two.md"]',
  });
  assert.equal(parsed.agent, "builder");
  assert.deepEqual(parsed.targets, [path.join(cwd, "one.md"), path.join(cwd, "two.md")]);
  assert.equal(evaluatePolicy(parsed, {}), null);
});

test("extracts both path operands of move and delete edits without mistaking hunk contents for headers", () => {
  assert.deepEqual(extractPatchPaths("*** Update File: old.md\n*** Move to: new.md"), ["old.md", "new.md"]);
  assert.deepEqual(extractPatchPaths("--- a/old.md\n+++ /dev/null\n@@ -1 +0,0 @@\n--- example\n--- a/next.md\n+++ b/next.md"), [
    "old.md", "next.md", "next.md",
  ]);
  assert.deepEqual(parse({ toolName: "move_file", toolInput: { source: "old.md", destination: "new.md" } }).targets, [
    path.join(cwd, "old.md"), path.join(cwd, "new.md"),
  ]);
});

test("normalizes native file URLs and returns explicit parse failures for invalid input", () => {
  const uri = process.platform === "win32" ? "file:///C:/workspace/a%20b.md" : "file:///workspace/a%20b.md";
  assert.deepEqual(parse({ toolInput: { uri } }).targets, [
    path.resolve(process.platform === "win32" ? "C:/workspace/a b.md" : "/workspace/a b.md"),
  ]);
  for (const parsed of [
    parseHookPayload("{", {}, cwd),
    parse({ toolInput: "{invalid" }),
    parse({ toolInput: { uri: "file:///workspace/%ZZ" } }),
    parse({ agent: "builder", parallel: true, taskFiles: "[invalid" }),
    parse({ toolName: "move_file", toolInput: { source: "old.md" } }),
  ]) {
    assert.equal(parsed.ok, false);
    assert.match(evaluatePolicy(parsed, {}).permissionDecisionReason, /^parse-error:/);
  }
});
