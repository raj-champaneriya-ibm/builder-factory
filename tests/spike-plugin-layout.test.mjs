import assert from "node:assert/strict";
import { access, readdir } from "node:fs/promises";
import test from "node:test";
import { readJson, readText, repoPath } from "./helpers.mjs";

const manifest = readJson("plugin.json");
const marketplace = readJson("marketplace.json");

test("plugin manifest matches the Agent Plugins 1.0 contract", () => {
  assert.equal(manifest.$schema, "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json");
  assert.equal(manifest.name, "builder-factory");
  assert.match(manifest.version, /^\d+\.\d+\.\d+$/);
  assert.match(manifest.description, /\S/);
  assert.equal(manifest.license, "MIT");
});

test("marketplace catalog exposes the local plugin at its declared version", () => {
  assert.equal(marketplace.name, "builder-factory-marketplace");
  assert.match(marketplace.owner.name, /\S/);
  assert.deepEqual(marketplace.plugins, [
    { name: manifest.name, source: "./", version: manifest.version },
  ]);
});

test("plugin layout contains every bundled agent and the plan rule", async () => {
  const paths = [
    "com.github.copilot/agents/architect.agent.md",
    "com.github.copilot/agents/scout.agent.md",
    "com.github.copilot/agents/builder.agent.md",
    "com.github.copilot/agents/reviewer.agent.md",
    "com.github.copilot/rules/plans.instructions.md",
  ];
  await Promise.all(paths.map((file) => access(repoPath(file))));
});

test("dogfooding layout avoids duplicate agents and syncs the CLI rule", async () => {
  const localAgents = await readdir(repoPath(".github/agents")).catch((error) => {
    if (error.code === "ENOENT") return [];
    throw error;
  });
  assert.deepEqual(
    localAgents.filter((name) => ["architect.agent.md", "scout.agent.md", "builder.agent.md", "reviewer.agent.md"].includes(name)),
    [],
  );
  assert.equal(
    readText(".github/instructions/plans.instructions.md"),
    readText("com.github.copilot/rules/plans.instructions.md"),
  );
  const settings = readJson(".github/copilot/settings.json");
  assert.equal(settings.enabledPlugins[`${manifest.name}@${marketplace.name}`], true);
});
