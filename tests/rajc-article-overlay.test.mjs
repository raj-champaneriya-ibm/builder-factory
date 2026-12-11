import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { PATH_KEYS } from "../scripts/lib/payload.mjs";
import { repoPath, withTempDir } from "./helpers.mjs";

const overlay = repoPath("examples/rajc-article-factory");
const checkerPath = ".github/factory/hooks/check-article.mjs";
const checker = path.join(overlay, checkerPath);
const guard = repoPath("scripts/guard-scope.mjs");
const article = path.join(overlay, "content/blog/2026/12/stateless-agents-beat-long-sessions/index.md");
const learningsDraft = path.join(overlay, "content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md");

function runChecker(filePath) {
  return spawnSync(process.execPath, [checker, filePath], { cwd: overlay, encoding: "utf8" });
}

function hookWorkspace(t) {
  const cwd = withTempDir(t, "article-hook-");
  fs.cpSync(path.join(overlay, ".github/factory"), path.join(cwd, ".github/factory"), { recursive: true });
  return cwd;
}

function runHook(cwd, tool_name, toolArgs) {
  return spawnSync(process.execPath, [guard], {
    cwd, input: JSON.stringify({ cwd, agent: "writer", tool_name, toolArgs }), encoding: "utf8",
  });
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
  const directory = withTempDir(t, "rajc-sloppy-");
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

  const directory = withTempDir(t, "rajc-publish-guard-");
  const prematurePublish = path.join(directory, "index.md");
  const source = fs.readFileSync(learningsDraft, "utf8");
  fs.writeFileSync(prematurePublish, source.replace(/^draft:\s*true$/m, "draft: false"));

  const publishResult = runChecker(prematurePublish);
  assert.notEqual(publishResult.status, 0);
  assert.match(publishResult.stderr, /unresolved \[TK: marker:/);
});

test("scope guard validates a newly created Hugo post from stringified args", (t) => {
  const cwd = hookWorkspace(t);
  const proposed = `---
title: "A title for the hook test"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
This crucial claim is not ready.
`;
  for (const key of PATH_KEYS) {
    const result = runHook(cwd, "create", JSON.stringify({ [key]: "content/blog/2026/12/hook-test/index.md", file_text: proposed }));
    assert.equal(result.status, 0, result.stderr);
    const decision = JSON.parse(result.stdout);
    assert.equal(decision.permissionDecision, "deny", key);
    assert.match(decision.permissionDecisionReason, /banned Unslop word "crucial"/, key);
  }
});

test("scope guard previews an edit that fixes an existing invalid draft", (t) => {
  const cwd = hookWorkspace(t);
  const draft = path.join(cwd, "content/blog/2026/12/edit-hook-test/index.md");
  fs.mkdirSync(path.dirname(draft), { recursive: true });
  fs.writeFileSync(draft, `---
title: "A title for the edit test"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
A crucial claim needs a concrete word.
`);
  const result = runHook(cwd, "edit", {
    file_path: draft,
    old_str: "A crucial claim",
    new_str: "A disputed claim",
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout.trim(), "");
  assert.match(fs.readFileSync(draft, "utf8"), /crucial/, "the preToolUse disk content remains unchanged");
});

test("scope guard previews sequential edits without interpreting replacement tokens", (t) => {
  const cwd = hookWorkspace(t);
  const draft = path.join(cwd, "content/blog/2026/12/dollar-hook-test/index.md");
  fs.mkdirSync(path.dirname(draft), { recursive: true });
  fs.writeFileSync(draft, `---
title: "A title for the dollar test"
date: 2026-12-06
draft: false
description: "A useful article description for a completed post."
---
The crucial review costs $100.
`);
  const edits = [
    { oldText: "crucial review costs $100", newText: "review costs $250" },
    { oldText: "$250", newText: "$& per run" },
  ];
  const result = runHook(cwd, "edit", { file_path: draft, edits: [...edits, { oldText: "$& per run", newText: "$250 per run" }] });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout.trim(), "");
  const rejected = runHook(cwd, "edit", {
    file_path: draft, edits: [...edits, { oldText: "$& per run", newText: "$250 per crucial run" }],
  });
  assert.match(JSON.parse(rejected.stdout).permissionDecisionReason, /:7: banned Unslop word "crucial"/);
  assert.match(fs.readFileSync(draft, "utf8"), /costs \$100/);
});

test("fenced examples are ignored and prose after the closing fence keeps its line number", (t) => {
  const draft = path.join(withTempDir(t, "article-fence-"), "index.md");
  const source = fs.readFileSync(article, "utf8").split("\n---\n")[0];
  const content = [source, "---", "````text", "crucial", "```", "crucial", "````", "~~~", "crucial", "~~~", "crucial"].join("\n");
  fs.writeFileSync(draft, content);
  const result = runChecker(draft);
  assert.equal(result.status, 1);
  assert.match(result.stderr, new RegExp(`:${content.split("\n").length}: banned Unslop word "crucial"`));
  assert.equal(result.stderr.trim().split("\n").length, 1);
});

test("the standalone hook rejects malformed stdin with a diagnostic", () => {
  const result = spawnSync(process.execPath, [checker], { cwd: overlay, input: "{", encoding: "utf8" });
  assert.equal(result.status, 1);
  assert.notEqual(result.stderr.trim(), "");
});

test("packaged plugin and root skills contain no rajc overlay terms", () => {
  const forbidden = /rajc|unslop|editorial-gate/i;
  for (const directory of [repoPath("com.github.copilot"), repoPath("skills")]) {
    for (const filePath of allFiles(directory)) {
      assert.doesNotMatch(fs.readFileSync(filePath, "utf8"), forbidden, filePath);
    }
  }
});
