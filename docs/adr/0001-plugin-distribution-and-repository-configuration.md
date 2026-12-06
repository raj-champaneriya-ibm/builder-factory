---
title: "Architecture decision record 0001 for Builder Factory plugin distribution"
description: "Distribute the Builder Factory agents, rules, skills, and hooks as an Agent Plugins 1.0 package while keeping project instructions, plan templates, and custom gates in each consuming repository."
author: "Raj Champaneriya"
ms.date: 2026-12-06
ms.topic: reference
keywords:
  - architecture decision record
  - builder factory
  - agent plugins
  - github copilot
---

## Status

Accepted on 2026-12-06.

## Context

Builder Factory contains four custom agent files in `.github/agents/`, one project map in `.github/copilot-instructions.md`, one scoped rule file in `.github/instructions/plans.instructions.md`, and one plan template in `docs/plans/_TEMPLATE.plan.md`. Developers install Builder Factory by copying those seven files into each consuming repository.

Manual file copying fails in four ways when other teams adopt Builder Factory:

1. Teams that replace a disabled model identifier must edit `.github/agents/*.agent.md` in their consuming repository. Future upstream changes to Builder Factory require manual merge resolution in every consuming repository.
2. Model names appear in YAML frontmatter and again in Markdown instructions inside `builder.agent.md`, `plans.instructions.md`, and `_TEMPLATE.plan.md`. Changing one role's model requires coordinated edits across four files.
3. Both `scout.agent.md` and `builder.agent.md` set `model-policy: required` on a single provider. If an enterprise administrator disables Microsoft or OpenAI models in organization policy, both agents fail to start.
4. Teams that add custom review checks, domain writing or coding skills, or shell verification scripts must modify `architect.agent.md` and `builder.agent.md`.

Builder Factory targets individual developers on public GitHub repositories and engineering teams inside private GitHub enterprise organizations. Both Visual Studio Code and GitHub Copilot CLI install and update packages that conform to the Agent Plugins 1.0 specification.

## Decision

We will distribute Builder Factory as an Agent Plugins 1.0 package at the repository root with a `marketplace.json` catalog, while keeping project-specific configuration and custom extensions inside each consuming repository.

### File boundary

Developers install shared workflow files into the plugin cache and commit project files to each consuming repository:

| Location                                          | Owner                | Purpose                                                                                      |
|---------------------------------------------------|----------------------|----------------------------------------------------------------------------------------------|
| `plugin.json`                                     | Builder Factory      | Declares the Agent Plugins 1.0 schema, package name, and semantic version.                   |
| `marketplace.json`                                | Builder Factory      | Registers the repository as a plugin catalog for public or mirrored private GitHub installs. |
| `com.github.copilot/agents/*.agent.md`            | Builder Factory      | Defines the `architect`, `scout`, `builder`, and `reviewer` roles with model-neutral text.   |
| `com.github.copilot/rules/plans.instructions.md`  | Builder Factory      | Enforces write ownership on `docs/plans/**` in Visual Studio Code and GitHub Copilot CLI.    |
| `com.github.copilot/hooks/hooks.json`             | Builder Factory      | Runs `scripts/guard-scope.mjs` before file edits and chains repository hook scripts.         |
| `skills/factory-init/SKILL.md`                    | Builder Factory      | Generates `.github/copilot-instructions.md` and `docs/plans/_TEMPLATE.plan.md` on setup.     |
| `skills/factory-configure/SKILL.md`               | Builder Factory      | Configures single-provider or budget model profiles and registers custom gate agents.        |
| `skills/factory-doctor/SKILL.md`                  | Builder Factory      | Checks line limits, test commands, model availability, and plan contract headers.            |
| `.github/copilot-instructions.md`                 | Consuming repository | Stores the repository layout and test commands in under 60 lines.                            |
| `docs/plans/_TEMPLATE.plan.md`                    | Consuming repository | Stores the plan template with `Factory-Contract: v1` and the repository `Gates:` list.       |
| `.github/copilot/settings.json`                   | Consuming repository | Pins the marketplace repository and enables `builder-factory` for contributors.              |
| `.github/instructions/*.instructions.md`          | Consuming repository | Adds project rules and extra escalation conditions without editing plugin agents.            |
| `.github/agents/*.agent.md`                       | Consuming repository | Defines custom gate agents that return `Verdict: SHIP` or `Verdict: FIX FIRST`.              |
| `.github/skills/*/SKILL.md`                       | Consuming repository | Defines domain skills that `builder` loads only when a task names them.                      |
| `.github/factory/hooks/*`                         | Consuming repository | Supplies executable verification scripts invoked by `scripts/guard-scope.mjs`.               |

### Extension mechanisms

Teams customize Builder Factory by adding files in the consuming repository across four extension points:

1. Plugin agent frontmatter defines ordered multi-provider `model` arrays instead of single-provider locks. Default plugin agents omit `model-policy: required` and keep model names out of prompt text. Each agent sets `reasoning-effort` to `low`, `medium`, or `high`. Visual Studio Code and GitHub Copilot CLI then select the next enabled provider when organization policy blocks the primary model. Teams that need single-provider pinning run `/factory-configure` to set subagent preferences or write stamped agent overrides in `.github/agents/`.
2. Teams keep `Factory-Contract: v1` and `Gates: reviewer` in the plan template header. Teams add custom gate agents to `.github/agents/` and list them in `Gates:` in execution order. Each gate agent accepts a plan path, inspects the working tree, reports up to eight findings, and ends with `Verdict: SHIP` or `Verdict: FIX FIRST` in under 250 words. The `architect` agent runs every agent in `Gates:` after all tasks pass and converts `FIX FIRST` findings into new plan tasks.
3. Plan task blocks accept an optional `Skills:` field. When a task names a skill, the `builder` agent reads that skill from `.github/skills/` for that task run. Domain instructions stay out of the 60-line `.github/copilot-instructions.md` file.
4. Copilot runs `scripts/guard-scope.mjs` with Node standard library modules before file edits. That script rejects `architect` edits outside `docs/plans/**` and rejects `builder` edits outside task-listed files during parallel batches. When `.github/factory/hooks/` exists, the script executes each hook file in that directory. If an enterprise policy sets `allowManagedHooksOnly: true` and blocks unmanaged plugin hooks, the prompt rules in `architect.agent.md` and `builder.agent.md` still apply.

## Alternatives considered

### Keep manual file copy

Developers continue copying `.github/` and `docs/plans/` into each consuming repository. We rejected this option because any model swap or custom review step modifies the copied `.agent.md` files and stops `copilot plugin update` from delivering protocol fixes.

### Ship a read-only plugin with zero files in the consuming repository

All agents, rules, and plan templates stay inside the plugin cache, and teams commit nothing to `.github/` or `docs/plans/_TEMPLATE.plan.md` in the consuming repository. We rejected this option because `scout` and `builder` lose the 60-line project map in `.github/copilot-instructions.md` and spend tokens rediscovering test commands in every session. Teams also lose a Git-tracked file for declaring repository-specific `Gates:`.

### Ship a Node generator command that writes agent files into every repository

Developers run a Node command that renders `.github/agents/*.agent.md` from a local JSON file into the consuming repository. We rejected this option because that command commits four generated agent files into every consuming repository, requires Node package execution for updates instead of native plugin commands, and invites developers to edit generated prompt files by hand.

## Consequences

* Individual developers install the package with `copilot plugin install raj-champaneriya-ibm/builder-factory` or the Visual Studio Code plugin installer, then run `/factory-init` once per consuming repository.
* Enterprise security teams mirror `builder-factory` into a private GitHub organization repository and pin a 40-character commit hash in `.github/copilot/settings.json` under `extraKnownMarketplaces` and `enabledPlugins`.
* Moving `.github/agents/` to `com.github.copilot/agents/` prevents duplicate agent entries when contributors open the `builder-factory` repository itself.
* Spike 0 will test how a plugin-loaded `architect` agent resolves `scout`, `builder`, and `reviewer` subagent names in Visual Studio Code and GitHub Copilot CLI. Spike 0 will also test name resolution when a consuming repository overrides one agent in `.github/agents/`.
* In-flight plans written under `Factory-Contract: v1` remain readable when future plugin versions add optional plan fields.

## Validation case

We will test this architecture on an editorial workflow in `examples/rajc-article-factory/` that matures a raw article brief into a Hugo post for `rajc.work` without modifying any file inside `com.github.copilot/` or `skills/`. That workflow exercises every extension point on a non-code task:

1. Authors define the Hugo content path, the single-article verification command, and the `style/voice.md` path in `.github/copilot-instructions.md` in under 60 lines.
2. Authors package the `rajc.work` voice rules, the Clarity interview and drafting steps, and the 28 Unslop editing rules in `.github/skills/unslop-voice/SKILL.md` so `builder` loads them on drafting tasks through `Skills: unslop-voice`.
3. The `editorial-gate` agent in `.github/agents/editorial-gate.agent.md` implements the gate contract and checks executive opening paragraphs, cost or risk framing, unresolved `[TK:` to-come placeholder tags, and Unslop compliance through `Gates: editorial-gate, reviewer`.
4. Copilot runs `.github/factory/hooks/check-article.mjs` to reject Hugo Markdown drafts that contain em dashes, en dashes, banned AI vocabulary, bold-colon list prefixes, incomplete frontmatter fields, or `[TK:` tags when `draft` is set to `false`.
