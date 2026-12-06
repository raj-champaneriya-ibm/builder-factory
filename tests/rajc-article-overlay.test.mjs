import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";

const root = process.cwd();
const overlay = path.join(root, "examples/rajc-article-factory");
const checker = path.join(overlay, ".github/factory/hooks/check-article.mjs");
const guard = path.join(root, "scripts/guard-scope.mjs");
const article = path.join(overlay, "content/blog/2026/12/stateless-agents-beat-long-sessions/index.md");
const learningsDraft = path.join(overlay, "content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md");

function runChecker(filePath) {
  return spawnSync(process.execPath, [checker, filePath], { cwd: overlay, encoding: "utf8" });
}

function allFiles(directory, found = []) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const target = path.join(directory, entry.name);
    if (entry.isDirectory()) allFiles(target, found);
    else found.push(target);
  }
  return found;
}

test("sloppy draft fails with exact rule citations", (t) => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "rajc-sloppy-"));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const draft = path.join(directory, "index.md");
  fs.writeFileSync(draft, `---
title: "A title for the draft"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
A crucial — vector leads to [TK: verified cost]. The agent’s plan is not ready.
`);

  const result = runChecker(draft);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /:7: em dash:/);
  assert.match(result.stderr, /:7: banned Unslop word "crucial":/);
  assert.match(result.stderr, /:7: abstract metaphor noun "vector":/);
  assert.match(result.stderr, /:7: curly quote:/);
  assert.match(result.stderr, /:7: unresolved \[TK: marker:/);
});

test("matured Hugo post passes all article rules", () => {
  const result = runChecker(article);
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, "");
});

test("draft learnings post with TK placeholders passes until draft is set to false", (t) => {
  const draftResult = runChecker(learningsDraft);
  assert.equal(draftResult.status, 0, draftResult.stderr);
  assert.equal(draftResult.stderr, "");

  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "rajc-publish-guard-"));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const prematurePublish = path.join(directory, "index.md");
  const source = fs.readFileSync(learningsDraft, "utf8");
  fs.writeFileSync(prematurePublish, source.replace(/^draft:\s*true$/m, "draft: false"));

  const publishResult = runChecker(prematurePublish);
  assert.notEqual(publishResult.status, 0);
  assert.match(publishResult.stderr, /unresolved \[TK: marker:/);
});

test("scope guard validates a newly created Hugo post from stringified args", (t) => {
  const draft = path.join(overlay, "content/blog/2026/12/hook-test/index.md");
  t.after(() => fs.rmSync(path.dirname(draft), { recursive: true, force: true }));
  const proposed = `---
title: "A title for the hook test"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
This crucial claim is not ready.
`;
  const payload = {
    cwd: overlay,
    hook_event_name: "preToolUse",
    agent: "writer",
    tool_name: "create",
    toolArgs: JSON.stringify({ file_path: "content/blog/2026/12/hook-test/index.md", file_text: proposed }),
  };
  const result = spawnSync(process.execPath, [guard], {
    cwd: overlay,
    input: JSON.stringify(payload),
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stderr);
  const decision = JSON.parse(result.stdout);
  assert.equal(decision.hookSpecificOutput.permissionDecision, "deny");
  assert.match(decision.hookSpecificOutput.permissionDecisionReason, /banned Unslop word "crucial"/);
});

test("scope guard previews an edit that fixes an existing invalid draft", (t) => {
  const draft = path.join(overlay, "content/blog/2026/12/edit-hook-test/index.md");
  fs.mkdirSync(path.dirname(draft), { recursive: true });
  t.after(() => fs.rmSync(path.dirname(draft), { recursive: true, force: true }));
  fs.writeFileSync(draft, `---
title: "A title for the edit test"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
A crucial claim needs a concrete word.
`);
  const payload = {
    cwd: overlay,
    hook_event_name: "preToolUse",
    agent: "writer",
    tool_name: "edit",
    toolArgs: JSON.stringify({
      file_path: "content/blog/2026/12/edit-hook-test/index.md",
      old_str: "A crucial claim",
      new_str: "A disputed claim",
    }),
  };
  const result = spawnSync(process.execPath, [guard], {
    cwd: overlay,
    input: JSON.stringify(payload),
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout.trim(), "");
  assert.match(fs.readFileSync(draft, "utf8"), /crucial/, "the preToolUse disk content remains unchanged");
});

test("scope guard preserves dollar amounts in edit previews", (t) => {
  const draft = path.join(overlay, "content/blog/2026/12/dollar-hook-test/index.md");
  fs.mkdirSync(path.dirname(draft), { recursive: true });
  t.after(() => fs.rmSync(path.dirname(draft), { recursive: true, force: true }));
  fs.writeFileSync(draft, `---
title: "A title for the dollar test"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
The review costs $100.
`);
  const payload = {
    cwd: overlay,
    hook_event_name: "preToolUse",
    agent: "writer",
    tool_name: "edit",
    toolArgs: JSON.stringify({
      file_path: "content/blog/2026/12/dollar-hook-test/index.md",
      old_str: "The review costs $100.",
      new_str: "The review costs $250 per run.",
    }),
  };
  const result = spawnSync(process.execPath, [guard], {
    cwd: overlay,
    input: JSON.stringify(payload),
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout.trim(), "");
});

test("packaged plugin and root skills contain no rajc overlay terms", () => {
  const forbidden = /rajc|unslop|editorial-gate/i;
  for (const directory of [path.join(root, "com.github.copilot"), path.join(root, "skills")]) {
    for (const filePath of allFiles(directory)) {
      assert.doesNotMatch(fs.readFileSync(filePath, "utf8"), forbidden, filePath);
    }
  }
});
