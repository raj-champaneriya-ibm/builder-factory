---
title: "Architecture decision record 0001 for Builder Factory plugin distribution"
description: "Distribute Builder Factory agents, rules, skills, and hooks as an Agent Plugins 1.0 package while keeping repository configuration and extensions in the consuming repository."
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

Accepted on 2026-12-06 and validated by the `rajc.work` extension case.

## Context

Builder Factory contains four custom agents, a project map, a scoped plan rule, a plan template, initialization and configuration skills, and a pre-edit scope hook. Copying `.github/agents/` and related files into every repository creates fork drift, duplicates provider configuration, and forces teams to merge workflow updates manually.

The package must load in Visual Studio Code and GitHub Copilot CLI, tolerate blocked model providers through ordered fallbacks, and let teams add review gates, domain skills, instructions, and verification hooks without editing packaged plugin files.

## Decision

Distribute Builder Factory as an Agent Plugins 1.0 package at the repository root with `plugin.json` and `marketplace.json`. Keep project-specific configuration and custom extensions in each consuming repository.

### File boundary

| Location | Owner | Purpose |
| --- | --- | --- |
| `plugin.json` | Builder Factory | Declares schema, package name, version, description, and license. |
| `marketplace.json` | Builder Factory | Publishes the stable `builder-factory-marketplace` catalog. |
| `com.github.copilot/agents/*.agent.md` | Builder Factory | Defines the four roles with ordered model fallbacks. |
| `com.github.copilot/rules/plans.instructions.md` | Builder Factory | Enforces plan ownership in Visual Studio Code. |
| `com.github.copilot/hooks/hooks.json` | Builder Factory | Runs the packaged scope guard and chains repository hooks. |
| `skills/factory-init/` | Builder Factory | Initializes repository instructions, plan rule, and versioned template. |
| `skills/factory-configure/` | Builder Factory | Applies profiles and registers custom gates. |
| `skills/factory-doctor/` | Builder Factory | Audits the versioned repository contract. |
| `scripts/guard-scope.mjs` | Builder Factory | Enforces edit boundaries and runs local checks. |
| `.github/copilot-instructions.md` | Consuming repository | Maps layout and commands in under 60 lines. |
| `.github/instructions/plans.instructions.md` | Consuming repository | Exposes the copied plan rule to Copilot CLI. |
| `.github/copilot/settings.json` | Consuming repository | Enables the selected marketplace and plugin without overwriting owner policy. |
| `docs/plans/_TEMPLATE.plan.md` | Consuming repository | Declares `Factory-Contract: v1`, default gates, and task skills. |
| `.github/agents/*.agent.md` | Consuming repository | Defines intentional overrides or custom gates. |
| `.github/skills/*/SKILL.md` | Consuming repository | Defines domain instructions requested by `Skills:`. |
| `.github/factory/hooks/*` | Consuming repository | Supplies executable verification checks. |

### Extension mechanisms

1. Packaged agents use ordered multi-provider `model` arrays and portable reasoning effort. Default agents do not set `model-policy: required`, and their prompt bodies do not name a model. `/factory-configure` offers `balanced`, `budget`, `openai-only`, `anthropic-only`, and `high-assurance` profiles. It uses persistent subagent preferences when available or stamped repository overrides when not.
2. Plan templates declare `Factory-Contract: v1` and `Gates: reviewer`. Missing `Gates:` remains backwards compatible with the `reviewer` default. Custom gate agents accept a plan path and end under 250 words with `Verdict: SHIP` or `Verdict: FIX FIRST`; the architect runs them in declared order after task execution.
3. A task may name comma-separated skills in `Skills:`. The builder loads matching `.github/skills/<name>/SKILL.md` files only for that task. Domain instructions stay out of the short project map.
4. The packaged pre-edit hook invokes `scripts/guard-scope.mjs`. It rejects out-of-scope edits and runs executable scripts from `.github/factory/hooks/` for allowed edits. Managed-hook policies still apply independently.

### Empirical Spike 0 findings

Spike 0 established the following behavior:

* `copilot plugin install ./` succeeds for a local checkout; `copilot plugin install .` is rejected.
* Bare `architect`, `scout`, `builder`, and `reviewer` subagent names resolve from the installed plugin. Qualified names also resolve.
* Keeping the same roles under `.github/agents/` creates duplicate agent entries, so the repository dogfooding layout must contain no duplicate `.github/agents/*.agent.md` files.
* Copilot CLI did not discover `com.github.copilot/rules/plans.instructions.md` from the installed plugin. `/factory-init` therefore copies the identical rule to `.github/instructions/plans.instructions.md` for CLI parity while retaining the packaged rule for Visual Studio Code.
* Isolated plugin installation and the package layout tests pass with no npm dependency.

## Alternatives considered

### Keep manual file copy

Rejected because upstream fixes require manual merges across every repository and copied agent files drift from model and protocol defaults.

### Put every file in the plugin cache

Rejected because consuming repositories need a Git-tracked project map, plan template, gate list, domain skills, and local checks. The plugin cache is an update target, not repository configuration.

### Generate agent files into every repository

Rejected because it recreates duplication and invites hand edits. Repository overrides are reserved for explicit configuration profiles or custom gates.

## Consequences

* Developers install a checkout with `copilot plugin install ./`, or use the public GitHub or Visual Studio Code plugin installer, then run `/factory-init` and `/factory-doctor` once.
* The stable public marketplace is `builder-factory-marketplace`; plugin references use `builder-factory@builder-factory-marketplace`.
* Enterprise teams can mirror the repository and catalog privately. Their `marketplace.json` pins the plugin source to a full 40-character commit hash, and their organization enables the pinned plugin through reviewed settings. They commit no secrets.
* This repository `.github/copilot/settings.json` demonstrates local dogfooding. Contributors can still use isolated `COPILOT_HOME` directories for cache-sensitive validation.
* `Factory-Contract: v1` remains readable when optional plan fields are added later.

## Validation case

`examples/rajc-article-factory/` matures a brief into a Hugo post for `rajc.work` without modifying any file under `com.github.copilot/` or `skills/`.

1. `.github/copilot-instructions.md` maps Hugo posts, voice rules, plans, and a single-post command in under 60 lines.
2. `.github/skills/unslop-voice/SKILL.md` supplies CTO-level openings, cost/risk/time framing, `[TK: ...]` evidence placeholders, the Clarity flow, and all 28 Unslop rules.
3. `.github/agents/editorial-gate.agent.md` implements the custom verdict contract and is selected through `Gates: editorial-gate, reviewer`.
4. `.github/factory/hooks/check-article.mjs` checks Hugo frontmatter and rejects em dashes, en dashes, banned words, bold-colon prefixes, abstract metaphor nouns, and unresolved `[TK:` markers on published posts.

The positive article check, negative draft checks, hook chaining, and plugin-isolation assertions are covered by `tests/rajc-article-overlay.test.mjs`.
