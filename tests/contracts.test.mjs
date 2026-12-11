import assert from "node:assert/strict";
import test from "node:test";
import { parseFrontmatter, readJson, readText } from "./helpers.mjs";

const { balanced: agents } = readJson("skills/factory-configure/profiles.json");
const models = new Set(Object.values(agents).flatMap(({ model }) => model));

function readAgent(name) {
  return parseFrontmatter(readText(`com.github.copilot/agents/${name}.agent.md`));
}

for (const [name, contract] of Object.entries(agents)) {
  test(`${name} uses portable fallback models and effort`, () => {
    const { frontmatter } = readAgent(name);
    const list = /^model:\s*\[([^\n]+)\]$/m.exec(frontmatter);
    assert.ok(list, `${name} must declare an ordered model array`);
    assert.deepEqual(list[1].split(",").map((model) => model.trim().replace(/^(['"])(.+)\1$/, "$2")), contract.model);
    assert.equal(/^reasoning-effort:\s*(\S+)$/m.exec(frontmatter)?.[1], contract["reasoning-effort"]);
    assert.doesNotMatch(frontmatter, /^model-policy: required$/m);
  });

  test(`${name} keeps model identifiers out of descriptions and prompt prose`, () => {
    const { frontmatter, body } = readAgent(name);
    const description = frontmatter.match(/^description: (.*)$/m)?.[1] ?? "";
    const prose = `${description}\n${body}`.toLowerCase();
    for (const model of models) {
      assert.ok(!prose.includes(model), `${name} prose mentions ${model}`);
    }
    assert.doesNotMatch(prose, /claude opus 5\.5|gpt-6\.1 sol|mai code 2|gemini 4 neon/);
  });
}

test("plan rules use model-neutral ownership language", () => {
  const rules = readText("com.github.copilot/rules/plans.instructions.md");
  assert.doesNotMatch(rules, /Claude|Gemini|GPT-\d|MAI Code|Opus|Sonnet|Haiku|Neon/i);
});

test("architect enforces v1, template fallback, and mandatory ordered gates", () => {
  const { body } = readAgent("architect");
  assert.match(body, /Factory-Contract: v1/);
  assert.match(body, /skills\/factory-init\/templates\/_TEMPLATE\.plan\.md/);
  assert.match(body, /every agent listed in the plan's `Gates:` header in order/);
  assert.match(body, /defaulting to `reviewer` when `Gates:` is absent/);
  assert.match(body, /cannot be resolved, record a `BLOCKED` escalation and do not mark the plan done/);
});

test("builder loads named repository skills and escalates when one is missing", () => {
  const { body } = readAgent("builder");
  assert.match(body, /task has a `Skills:` line/);
  assert.match(body, /load and follow every named repository skill/);
  assert.match(body, /Missing skill:.*`\.github\/skills\/<name>\/SKILL\.md`/);
});
