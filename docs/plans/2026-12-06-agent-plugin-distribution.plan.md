# Plan: Distribute Builder Factory as an Agent Plugins 1.0 package

Status: draft
Factory-Contract: v1
Models: architect Claude Opus 5.5 · scout GPT-6.1 Sol · builder MAI Code 2 · reviewer Gemini 4 Neon
Gates: reviewer
Created: 2026-12-06
Full suite: `node --test tests/*.test.mjs`

## 1. Goal

Package Builder Factory as an Agent Plugins 1.0 plugin and marketplace catalog for Visual Studio Code and GitHub Copilot CLI so teams install updates without forking core agent files. Prove that downstream repositories can tune models, attach custom specialist gates, load domain skills, and enforce shell checks by building a complete `rajc.work` idea-to-article workflow in `examples/rajc-article-factory/` without modifying any packaged plugin file.

## 2. Context map

- `README.md` — Documents manual file-copy installation, four-provider pricing, orchestrated mode, and manual relay mode.
- `.github/copilot-instructions.md` — Starter 32-line project map template with placeholder layout and test commands.
- `.github/instructions/plans.instructions.md` — Write-ownership rules scoped to `docs/plans/**`, hardcodes `MAI Code 2` in prose.
- `.github/agents/architect.agent.md` — Orchestrator on `claude-opus-5.5` with `disable-model-invocation: true`, calls `scout`, `builder`, and `reviewer`.
- `.github/agents/scout.agent.md` — Read-only codebase mapper on `gpt-6.1-sol` with `model-policy: required` and `user-invocable: false`.
- `.github/agents/builder.agent.md` — Single-task executor on `mai-code-2` with `model-policy: required` and 8 escalation triggers, hardcodes `MAI Code 2` in description.
- `.github/agents/reviewer.agent.md` — Read-only acceptance checker on `gemini-4-neon`, returns up to 8 findings and `Verdict: SHIP` or `Verdict: FIX FIRST`.
- `docs/plans/_TEMPLATE.plan.md` — Nine-section plan contract shared across agents, lacks contract version and `Gates:` header.
- `docs/adr/0001-plugin-distribution-and-repository-configuration.md` — Accepted decision defining the Agent Plugins 1.0 layout, file boundary, four extension mechanisms, and `rajc.work` validation case.
- Existing automated tests: none found. Node standard library `node:test` runs with zero external dependencies.

## 3. Constraints and non-goals

- Must: Conform to the Agent Plugins 1.0 manifest schema (`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`) and load in both Visual Studio Code and GitHub Copilot CLI.
- Must: Validate subagent name resolution from a plugin-loaded `architect` agent in Spike 0 before deleting `.github/agents/`.
- Must: Remove model names from prompt bodies and rule files, replace single-provider locks with multi-provider fallback arrays using `low`, `medium`, or `high` effort, and omit `model-policy: required` on default plugin agents.
- Must: Implement all scripts and tests using only Node built-in modules (`node:fs`, `node:path`, `node:child_process`, `node:assert`, `node:test`) with zero `npm install` requirement.
- Must: Prove all four extension points (`Gates:`, `Skills:`, `.github/instructions/`, and `.github/factory/hooks/`) in `examples/rajc-article-factory/` without editing any file under `com.github.copilot/` or `skills/`.
- Must not: Break backwards compatibility with existing nine-section plans that omit `Gates:` or `Skills:`.
- Out of scope: GitHub Copilot Cloud Agent repository-level packaging, external MCP server bundles, and publishing to third-party community registries.

## 4. Acceptance criteria

```gherkin
Feature: Distributable Agent Plugins 1.0 package and rajc.work editorial extension

  Scenario: Plugin manifest and marketplace catalog validate cleanly
    Given the repository root contains plugin.json and marketplace.json
    When the plugin layout test suite runs
    Then plugin.json conforms to the Agent Plugins 1.0 schema fields and name rules
    And com.github.copilot contains architect, scout, builder, and reviewer agents plus plans.instructions.md

  Scenario: Blocked model provider falls back without breaking agent startup
    Given an organization policy disables one of the four default model providers
    When Visual Studio Code or GitHub Copilot CLI loads com.github.copilot/agents/*.agent.md
    Then every agent defines an ordered multi-provider model array with portable reasoning-effort
    And no agent prompt body or rule file contradicts the active fallback model

  Scenario: Onboarding skill initializes a consuming repository
    Given an uninitialized consuming repository without .github/copilot-instructions.md or docs/plans/_TEMPLATE.plan.md
    When a developer runs /factory-init and /factory-doctor
    Then .github/copilot-instructions.md is created under 60 lines
    And docs/plans/_TEMPLATE.plan.md includes Factory-Contract: v1 and Gates: reviewer

  Scenario: Scope guard hook enforces write boundaries and chains local hooks
    Given com.github.copilot/hooks/hooks.json configures scripts/guard-scope.mjs on preToolUse
    When architect attempts to edit src/app.js or parallel builder attempts to edit an unlisted file
    Then scripts/guard-scope.mjs rejects the edit with a non-allowing hook decision
    And edits inside allowed paths run executable scripts in .github/factory/hooks/ when present

  Scenario: Idea-to-article workflow for rajc.work runs without editing plugin files
    Given examples/rajc-article-factory configures editorial-gate, unslop-voice skill, and check-article.mjs hook
    When check-article.mjs runs against a draft containing an em dash, banned AI vocabulary, or unresolved TK markers on a non-draft post
    Then the check fails naming the exact line and rule violation
    When check-article.mjs runs against the completed rajc.work Hugo post with executive opening and clean prose
    Then the check exits 0 and no file under com.github.copilot/ or skills/ is modified
```

## 5. Interfaces and contracts

### Root `plugin.json`

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
  "name": "builder-factory",
  "version": "1.0.0",
  "description": "Four-agent plan, scout, build, and review workflow for GitHub Copilot",
  "license": "MIT"
}
```

### Root `marketplace.json`

- `name`: `"builder-factory-marketplace"` (stable identifier for `<plugin>@<marketplace>` settings).
- `plugins`: single entry `{ "name": "builder-factory", "source": "./", "version": "1.0.0" }`.

### Plan header and task extension fields (`Factory-Contract: v1`)

- Plan header adds:
  - `Factory-Contract: v1`
  - `Gates: reviewer` (comma-separated agent names; defaults to `reviewer` when omitted).
- Task block adds optional line:
  - `- Skills: <comma-separated skill names, or omit when none>`

### Custom gate verdict contract

- Input: `<plan path>` passed by `architect`.
- Output: up to 8 findings formatted as `[high|medium|low] path:line - problem - fix in one line`, ending with `Verdict: SHIP` or `Verdict: FIX FIRST`, total length under 250 words.

### Default multi-provider fallback arrays

- `architect`: `['claude-opus-5.5', 'gpt-6.2-astra', 'gemini-4-carbon']`, `reasoning-effort: high`, `disable-model-invocation: true`
- `scout`: `['gpt-6.1-sol', 'claude-sonnet-5', 'gemini-4-neon']`, `reasoning-effort: low`, `user-invocable: false`
- `builder`: `['mai-code-2', 'gpt-6.1-terra', 'claude-haiku-5.5']`, `reasoning-effort: high`
- `reviewer`: `['gemini-4-neon', 'gpt-6.1-sol', 'claude-sonnet-5']`, `reasoning-effort: medium`

## 6. Tasks
<!-- Parallel: yes only if the task's files overlap no other open task and it changes no interface another task uses -->

### T1 — Spike 0: validate Agent Plugins 1.0 loading and subagent name resolution
- Files: `plugin.json`, `marketplace.json`, `com.github.copilot/agents/architect.agent.md`, `com.github.copilot/agents/scout.agent.md`, `tests/spike-plugin-layout.test.mjs`
- Depends on: none
- Parallel: no
- Steps:
  1. Create `plugin.json` and `marketplace.json` matching Section 5 contracts.
  2. Copy all four agent files into `com.github.copilot/agents/` and copy `.github/instructions/plans.instructions.md` into `com.github.copilot/rules/plans.instructions.md`.
  3. Write `tests/spike-plugin-layout.test.mjs` using `node:test` to verify manifest fields, schema URL, naming constraints, and directory layout.
  4. Install or register the local plugin in GitHub Copilot CLI (`copilot plugin install .` or `--plugin-dir .`) and record whether `architect` resolves `scout`, `builder`, and `reviewer` by bare name or `builder-factory:<name>`, and whether `.github/agents/` creates duplicate entries when opening this repository.
- Verify: `node --test tests/spike-plugin-layout.test.mjs`
- Done when: `spike-plugin-layout.test.mjs` passes and subagent name resolution plus duplicate-agent behavior are confirmed with command output.
- Escalate if: Visual Studio Code and GitHub Copilot CLI require incompatible subagent prefixes (`scout` versus `builder-factory:scout`) or reject `com.github.copilot/rules/plans.instructions.md`.
- [ ] T1 done

### T2 — Decouple core agent prompts, fallback models, and repo dogfooding layout
- Files: `com.github.copilot/agents/architect.agent.md`, `com.github.copilot/agents/scout.agent.md`, `com.github.copilot/agents/builder.agent.md`, `com.github.copilot/agents/reviewer.agent.md`, `com.github.copilot/rules/plans.instructions.md`, `tests/contracts.test.mjs`
- Depends on: T1
- Parallel: no
- Steps:
  1. Remove hardcoded model names from prompt text and descriptions across the four agents and `plans.instructions.md`.
  2. Update `model` arrays and `reasoning-effort` in all four agents to match Section 5, and remove `model-policy: required` from default plugin files.
  3. Update `architect.agent.md` to check `Factory-Contract: v1`, fall back to the bundled template in `skills/factory-init/templates/_TEMPLATE.plan.md` when `docs/plans/_TEMPLATE.plan.md` is missing, and execute every agent listed in `Gates:` in order (defaulting to `reviewer` when `Gates:` is absent).
  4. Update `builder.agent.md` to load any repository skills listed in a task's optional `Skills:` line.
  5. Remove duplicate `.github/agents/*.agent.md` and `.github/instructions/plans.instructions.md` once `.github/copilot/settings.json` enables local dogfooding per T1 findings, and verify with `tests/contracts.test.mjs`.
- Verify: `node --test tests/contracts.test.mjs`
- Done when: All four plugin agents and `plans.instructions.md` pass frontmatter, fallback-array, model-neutral prose, `Gates:`, and `Skills:` contract assertions.
- Escalate if: Removing `.github/agents/` breaks local development before `.github/copilot/settings.json` is added.
- [ ] T2 done

### T3 — Build `/factory-init` skill and upgrade `_TEMPLATE.plan.md` to contract v1
- Files: `docs/plans/_TEMPLATE.plan.md`, `skills/factory-init/SKILL.md`, `skills/factory-init/templates/_TEMPLATE.plan.md`, `skills/factory-init/templates/copilot-instructions.md`, `tests/skills-init.test.mjs`
- Depends on: T2
- Parallel: yes
- Steps:
  1. Update `docs/plans/_TEMPLATE.plan.md` and `skills/factory-init/templates/_TEMPLATE.plan.md` with `Factory-Contract: v1`, `Gates: reviewer`, model-neutral header placeholders, and optional `- Skills:` on task blocks while keeping the exact nine-section order.
  2. Create `skills/factory-init/templates/copilot-instructions.md` under 60 lines.
  3. Write `skills/factory-init/SKILL.md` instructing the agent to inspect a consuming repository's package manifest and test runner, populate `.github/copilot-instructions.md` under 60 lines, copy `_TEMPLATE.plan.md` into `docs/plans/`, and optionally create `.github/copilot/settings.json`.
  4. Write `tests/skills-init.test.mjs` checking skill discovery layout (`skills/<name>/SKILL.md`), template parity, nine-section order, and 60-line limit.
- Verify: `node --test tests/skills-init.test.mjs`
- Done when: `skills-init.test.mjs` passes and both `_TEMPLATE.plan.md` copies match byte-for-byte.
- Escalate if: Adding `Factory-Contract: v1` or `Gates:` conflicts with any rule in `plans.instructions.md`.
- [ ] T3 done

### T4 — Build `/factory-configure` model profiles and `/factory-doctor` validator skill
- Files: `skills/factory-configure/SKILL.md`, `skills/factory-configure/profiles.json`, `skills/factory-doctor/SKILL.md`, `tests/profiles-doctor.test.mjs`
- Depends on: T2
- Parallel: yes
- Steps:
  1. Create `skills/factory-configure/profiles.json` defining five named profiles: `balanced`, `budget`, `openai-only`, `anthropic-only`, and `high-assurance`, each mapping `architect`, `scout`, `builder`, and `reviewer` to valid model IDs and portable effort levels.
  2. Write `skills/factory-configure/SKILL.md` to switch profiles via `/subagents` preferences or stamped `.github/agents/` overrides (`<!-- generated by builder-factory@1.0.0 -->`) and register custom agents in `Gates:`.
  3. Write `skills/factory-doctor/SKILL.md` to audit a consuming repository's `.github/copilot-instructions.md` line count (<60 lines), single-file test command, `Factory-Contract: v1` header, and existence of every agent named in `Gates:`.
  4. Write `tests/profiles-doctor.test.mjs` validating `profiles.json` schema, valid effort values per model, and skill frontmatter.
- Verify: `node --test tests/profiles-doctor.test.mjs`
- Done when: All five profiles and both skills pass schema and frontmatter tests.
- Escalate if: Any model identifier in `profiles.json` does not support the assigned `reasoning-effort` value.
- [ ] T4 done

### T5 — Implement `preToolUse` scope guard and consuming-repository hook runner
- Files: `com.github.copilot/hooks/hooks.json`, `scripts/guard-scope.mjs`, `tests/guard-scope.test.mjs`
- Depends on: T2
- Parallel: yes
- Steps:
  1. Create `com.github.copilot/hooks/hooks.json` invoking `node "${PLUGIN_ROOT}/scripts/guard-scope.mjs"` on `preToolUse` with a 10-second timeout.
  2. Implement `scripts/guard-scope.mjs` with Node built-in modules to read the hook JSON payload from `stdin`, deny `architect` file writes outside `docs/plans/**`, deny `builder` file writes outside listed task files when `parallel` mode is active, and delegate to executable `.mjs` or `.sh` scripts in `.github/factory/hooks/` when that directory exists.
  3. Return a neutral pass-through exit when payloads do not match restricted edit operations so normal permission prompts remain unchanged.
  4. Write `tests/guard-scope.test.mjs` covering allowed `architect` plan edits, blocked `architect` `src/` edits, blocked parallel `builder` out-of-scope edits, missing `.github/factory/hooks/` no-op behavior, and chained local hook failures.
- Verify: `node --test tests/guard-scope.test.mjs`
- Done when: All five hook scenarios pass in `tests/guard-scope.test.mjs` on Node without external packages.
- Escalate if: Visual Studio Code and GitHub Copilot CLI pass different JSON field names for target file paths in `preToolUse` payloads.
- [ ] T5 done

### T6 — Prove extensibility end-to-end with the `rajc.work` idea-to-article overlay
- Files: `examples/rajc-article-factory/.github/copilot-instructions.md`, `examples/rajc-article-factory/.github/skills/unslop-voice/SKILL.md`, `examples/rajc-article-factory/.github/agents/editorial-gate.agent.md`, `examples/rajc-article-factory/.github/factory/hooks/check-article.mjs`, `tests/rajc-article-overlay.test.mjs`
- Depends on: T3, T4, T5
- Parallel: no
- Steps:
  1. Create `examples/rajc-article-factory/.github/copilot-instructions.md` (<60 lines) mapping Hugo posts (`content/blog/YYYY/MM/<slug>/index.md`), `style/voice.md` seed rules, single-post check command (`node .github/factory/hooks/check-article.mjs <path>`), and `docs/plans/`.
  2. Create `examples/rajc-article-factory/.github/skills/unslop-voice/SKILL.md` combining the `rajc.work` voice rules (executive business-outcome opening, cost/risk/time framing, `[TK: ...]` placeholders for unverified numbers, CTO-level titles), Clarity interview/drafting flow, and the 28 Unslop rules.
  3. Create `examples/rajc-article-factory/.github/agents/editorial-gate.agent.md` implementing the Section 5 gate verdict contract (`Verdict: SHIP` or `Verdict: FIX FIRST` under 250 words).
  4. Create `examples/rajc-article-factory/.github/factory/hooks/check-article.mjs` that validates Hugo YAML frontmatter (`title`, `date`, `draft`, `description`) and rejects em dashes, en dashes, banned Unslop words (`additionally`, `crucial`, `delve`, `enhance`, `foster`, `landscape`, `pivotal`, `showcase`, `testament`, `underscore`, `vibrant`), bold-colon list prefixes, abstract metaphor nouns (`substrate`, `wedge`, `vector`, `nexus`, `primitive`, `harness`, `surface`, `scaffolding`, `paradigm`, `ratchet`, `north star`, `flywheel`), and unresolved `[TK:` markers when `draft: false`.
  5. Write `tests/rajc-article-overlay.test.mjs` with a sample `rajc.work` article plan (`Gates: editorial-gate, reviewer`, `Skills: unslop-voice`), verifying that a sloppy draft fails `check-article.mjs` with specific rule citations, a clean `rajc.work` article draft passes, and `git diff com.github.copilot/ skills/` stays empty.
- Verify: `node --test tests/rajc-article-overlay.test.mjs`
- Done when: `rajc-article-overlay.test.mjs` passes both negative (sloppy draft rejected) and positive (clean `rajc.work` post accepted) cases with zero edits to core plugin directories.
- Escalate if: Expressing the editorial workflow requires any change to `com.github.copilot/agents/` that was not already introduced in T2.
- [ ] T6 done

### T7 — Update `README.md` and `.github/copilot-instructions.md` for plugin distribution
- Files: `README.md`, `.github/copilot-instructions.md`, `.github/copilot/settings.json`
- Depends on: T6
- Parallel: no
- Steps:
  1. Update `.github/copilot-instructions.md` under 60 lines to map `builder-factory` itself (`com.github.copilot/`, `skills/`, `scripts/`, `examples/`, `tests/`, `docs/adr/`, `docs/plans/`) and set single-file and full-suite `node --test` commands.
  2. Add `.github/copilot/settings.json` for local dogfooding if validated in T1.
  3. Rewrite the installation and customization sections of `README.md` to cover 1-command public plugin install, `/factory-init`, private enterprise `marketplace.json` commit-hash pinning, `/factory-configure` model profiles, custom `Gates:` / `Skills:` / `hooks/`, and the `examples/rajc-article-factory/` reference overlay, applying the 28 Unslop rules to all new prose.
- Verify: `node --test tests/*.test.mjs`
- Done when: Full test suite passes, `.github/copilot-instructions.md` is under 60 lines, and `README.md` documents public install, enterprise mirroring, and all four extension points.
- Escalate if: Local dogfooding via `.github/copilot/settings.json` conflicts with contributor local plugin caches.
- [ ] T7 done

## 7. Escalations
<!-- Orchestrated mode: the architect copies packets here. Manual relay: the builder appends them. ### E<n> — T<k> — <title> -->

## 8. Decision log
<!-- Architect appends: D<n> (resolves E<n>): decision — why — tasks changed -->

- D1: Adopt Agent Plugins 1.0 package with consuming-repository configuration and `Gates:` / `Skills:` / `hooks` extensions — avoids prompt fork drift while supporting enterprise blocked-provider policies and custom workflows (`docs/adr/0001-plugin-distribution-and-repository-configuration.md`) — defines T1 through T7.

## 9. Progress log
<!-- One line per finished task: written by the architect in orchestrated mode, by the builder in manual relay -->
