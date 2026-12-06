import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const root = new URL('../', import.meta.url);
const agents = {
  architect: {
    effort: 'high',
    models: ['claude-opus-5.5', 'gpt-6.2-astra', 'gemini-4-carbon'],
  },
  scout: {
    effort: 'low',
    models: ['gpt-6.1-sol', 'claude-sonnet-5', 'gemini-4-neon'],
  },
  builder: {
    effort: 'high',
    models: ['mai-code-2', 'gpt-6.1-terra', 'claude-haiku-5.5'],
  },
  reviewer: {
    effort: 'medium',
    models: ['gemini-4-neon', 'gpt-6.1-sol', 'claude-sonnet-5'],
  },
};

function readAgent(name) {
  const text = readFileSync(new URL(`com.github.copilot/agents/${name}.agent.md`, root), 'utf8');
  const match = text.match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  assert.ok(match, `${name} must have YAML frontmatter`);
  return { frontmatter: match[1], body: match[2], text };
}

for (const [name, contract] of Object.entries(agents)) {
  test(`${name} uses portable fallback models and effort`, () => {
    const { frontmatter } = readAgent(name);
    const expectedModels = contract.models.map((model) => `'${model}'`).join(', ');
    assert.ok(frontmatter.split('\n').includes(`model: [${expectedModels}]`));
    assert.ok(frontmatter.split('\n').includes(`reasoning-effort: ${contract.effort}`));
    assert.doesNotMatch(frontmatter, /^model-policy: required$/m);
  });

  test(`${name} keeps model identifiers out of descriptions and prompt prose`, () => {
    const { frontmatter, body } = readAgent(name);
    const description = frontmatter.match(/^description: (.*)$/m)?.[1] ?? '';
    const prose = `${description}\n${body}`.toLowerCase();
    for (const model of Object.values(agents).flatMap(({ models }) => models)) {
      assert.ok(!prose.includes(model), `${name} prose mentions ${model}`);
    }
    assert.doesNotMatch(prose, /claude opus 5\.5|gpt-6\.1 sol|mai code 2|gemini 4 neon/);
  });
}

test('plan rules use model-neutral ownership language', () => {
  const rules = readFileSync(new URL('com.github.copilot/rules/plans.instructions.md', root), 'utf8');
  assert.doesNotMatch(rules, /Claude|Gemini|GPT-\d|MAI Code|Opus|Sonnet|Haiku|Neon/i);
});

test('architect enforces v1, template fallback, and ordered gates', () => {
  const { body } = readAgent('architect');
  assert.match(body, /Factory-Contract: v1/);
  assert.match(body, /skills\/factory-init\/templates\/_TEMPLATE\.plan\.md/);
  assert.match(body, /every agent listed in the plan's `Gates:` header in order/);
  assert.match(body, /defaulting to `reviewer` when `Gates:` is absent/);
});

test('builder loads repository skills named by a task', () => {
  const { body } = readAgent('builder');
  assert.match(body, /task has a `Skills:` line/);
  assert.match(body, /load and follow every named repository skill/);
});
