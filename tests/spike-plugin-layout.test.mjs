import assert from "node:assert/strict";
import { access, readFile, readdir } from "node:fs/promises";
import test from "node:test";

const readJson = async (path) => JSON.parse(await readFile(path, "utf8"));


test("plugin manifest matches the Agent Plugins 1.0 contract", async () => {
  const manifest = await readJson("plugin.json");
  assert.deepEqual(manifest, {
    $schema: "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
    name: "builder-factory",
    version: "1.0.0",
    description: "Four-agent plan, scout, build, and review workflow for GitHub Copilot",
    license: "MIT",
  });
  assert.match(manifest.name, /^[a-z0-9]+(?:-[a-z0-9]+)*$/);
});


test("marketplace catalog exposes the local plugin", async () => {
  const marketplace = await readJson("marketplace.json");
  assert.equal(marketplace.name, "builder-factory-marketplace");
  assert.deepEqual(marketplace.owner, { name: "Raj Champaneriya" });
  assert.match(marketplace.name, /^[a-z0-9]+(?:-[a-z0-9]+)*$/);
  assert.deepEqual(marketplace.plugins, [
    { name: "builder-factory", source: "./", version: "1.0.0" },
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
  await Promise.all(paths.map((path) => access(path)));
});


test("dogfooding layout avoids duplicate agents and syncs the CLI rule", async () => {
  const localAgents = await readdir(".github/agents").catch((error) => {
    if (error.code === "ENOENT") return [];
    throw error;
  });
  assert.deepEqual(
    localAgents.filter((name) => ["architect.agent.md", "scout.agent.md", "builder.agent.md", "reviewer.agent.md"].includes(name)),
    [],
  );
  assert.equal(
    await readFile(".github/instructions/plans.instructions.md", "utf8"),
    await readFile("com.github.copilot/rules/plans.instructions.md", "utf8"),
  );
  const settings = await readJson(".github/copilot/settings.json");
  assert.equal(settings.enabledPlugins["builder-factory@builder-factory-marketplace"], true);
});
