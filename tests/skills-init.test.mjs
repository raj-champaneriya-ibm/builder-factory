import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const root = new URL("../", import.meta.url);
const read = (path) => readFile(new URL(path, root), "utf8");

test("factory-init skill is discoverable from the plugin skills layout", async () => {
  const skill = await read("skills/factory-init/SKILL.md");
  assert.match(skill, /^---\nname: factory-init\ndescription: .+\n---\n/);
  for (const instruction of [
    "package manifest",
    ".github/copilot-instructions.md",
    ".github/instructions/plans.instructions.md",
    "docs/plans/_TEMPLATE.plan.md",
    ".github/copilot/settings.json",
  ]) {
    assert.ok(skill.includes(instruction), `skill must explain ${instruction}`);
  }
});

test("bundled plan and instruction templates exactly match canonical sources", async () => {
  assert.equal(
    await read("skills/factory-init/templates/_TEMPLATE.plan.md"),
    await read("docs/plans/_TEMPLATE.plan.md"),
  );
  assert.equal(
    await read("skills/factory-init/templates/plans.instructions.md"),
    await read("com.github.copilot/rules/plans.instructions.md"),
  );
});

test("plan template declares v1, gates, skills, and nine ordered sections", async () => {
  const template = await read("docs/plans/_TEMPLATE.plan.md");
  assert.match(template, /^Factory-Contract: v1$/m);
  assert.match(template, /^Gates: reviewer$/m);
  assert.doesNotMatch(template, /Claude Opus|GPT-6\.1 Sol|MAI Code|Gemini 4 Neon/);
  assert.match(template, /^- Skills: /m);
  const sections = [...template.matchAll(/^## (\d+)\. /gm)].map((match) => Number(match[1]));
  assert.deepEqual(sections, [1, 2, 3, 4, 5, 6, 7, 8, 9]);
});

test("copilot instructions template stays below 60 lines", async () => {
  const instructions = await read("skills/factory-init/templates/copilot-instructions.md");
  assert.ok(instructions.trimEnd().split("\n").length < 60);
  assert.match(instructions, /Test one file:/);
  assert.match(instructions, /All tests:/);
  assert.match(instructions, /docs\/plans\/_TEMPLATE\.plan\.md/);
});
