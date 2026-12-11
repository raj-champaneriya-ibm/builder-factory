import assert from "node:assert/strict";
import test from "node:test";
import { parseFrontmatter, readText } from "./helpers.mjs";

test("factory-init skill is discoverable from the plugin skills layout", () => {
  const { frontmatter, body } = parseFrontmatter(readText("skills/factory-init/SKILL.md"));
  assert.match(frontmatter, /^name: factory-init$/m);
  assert.match(frontmatter, /^description: \S.+$/m);
  for (const instruction of [
    "package manifest",
    ".github/copilot-instructions.md",
    ".github/instructions/plans.instructions.md",
    "docs/plans/_TEMPLATE.plan.md",
    ".github/copilot/settings.json",
  ]) {
    assert.ok(body.includes(instruction), `skill must explain ${instruction}`);
  }
});

test("bundled plan and instruction templates exactly match canonical sources", () => {
  assert.equal(
    readText("skills/factory-init/templates/_TEMPLATE.plan.md"),
    readText("docs/plans/_TEMPLATE.plan.md"),
  );
  assert.equal(
    readText("skills/factory-init/templates/plans.instructions.md"),
    readText("com.github.copilot/rules/plans.instructions.md"),
  );
});

test("plan template declares v1, gates, skills, and nine ordered sections", () => {
  const template = readText("docs/plans/_TEMPLATE.plan.md");
  assert.match(template, /^Factory-Contract: v1$/m);
  assert.match(template, /^Gates: reviewer$/m);
  assert.doesNotMatch(template, /Claude Opus|GPT-6\.1 Sol|MAI Code|Gemini 4 Neon/);
  assert.match(template, /^- Skills: /m);
  const sections = [...template.matchAll(/^## (\d+)\. /gm)].map((match) => Number(match[1]));
  assert.deepEqual(sections, [1, 2, 3, 4, 5, 6, 7, 8, 9]);
});

test("copilot instructions template stays below 60 lines", () => {
  const instructions = readText("skills/factory-init/templates/copilot-instructions.md");
  assert.ok(instructions.trimEnd().split("\n").length < 60);
  assert.match(instructions, /Test one file:/);
  assert.match(instructions, /All tests:/);
  assert.match(instructions, /docs\/plans\/_TEMPLATE\.plan\.md/);
});
