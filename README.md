---
title: Builder Factory
description: Install and configure a four-agent plan, scout, build, and review workflow for GitHub Copilot.
---

Builder Factory is an Agent Plugins 1.0 package for Visual Studio Code and GitHub Copilot CLI. It separates planning, codebase mapping, implementation, and review into four agents while keeping repository-specific instructions, plans, gates, skills, and hooks under version control.

The packaged `architect`, `scout`, `builder`, and `reviewer` each use an ordered multi-provider model fallback and portable `low`, `medium`, or `high` reasoning effort. Core prompt bodies contain no provider lock, so an organization policy that disables one provider can fall through to another without editing packaged files.

## Package layout

```text
plugin.json
marketplace.json
com.github.copilot/
  agents/                         architect, scout, builder, reviewer
  rules/plans.instructions.md    plan-file ownership for VS Code
  hooks/hooks.json               pre-edit scope guard
skills/
  factory-init/
  factory-configure/
  factory-doctor/
scripts/guard-scope.mjs
docs/plans/                       canonical template and project plans
examples/rajc-article-factory/    end-to-end repository overlay
```

## Install

Use Node.js 22 or later. No package installation is required. Install Git to resolve the repository root when starting a session from a subdirectory.

Install the checked-out repository locally from its root with the syntax confirmed by Spike 0:

```bash
copilot plugin install ./
```

`copilot plugin install .` is not accepted by the current Copilot CLI. For a public Copilot CLI install, run `copilot plugin install raj-champaneriya-ibm/builder-factory`. In Visual Studio Code, use the `builder-factory@builder-factory-marketplace` identifier from the repository `marketplace.json`.

After installation, run `/factory-init` in the consuming repository. It creates a repository-specific `.github/copilot-instructions.md` and `docs/plans/_TEMPLATE.plan.md`, and copies the plan ownership rule to `.github/instructions/plans.instructions.md`. That copy is required because Copilot CLI does not currently discover `com.github.copilot/rules/plans.instructions.md`; keep the two copies synchronized. Then run `/factory-doctor`.

This repository keeps `.github/copilot/settings.json` only as a dogfooding configuration. A consuming repository should create it only with configuration supplied by its owner, never by overwriting an existing marketplace or plugin policy.

## Enterprise mirroring

Mirror this repository into a private GitHub organization and create or publish a private `marketplace.json`. Pin the mirrored plugin source to a full 40-character commit hash, retain the stable marketplace identifier, and enable `builder-factory@builder-factory-marketplace` in the repository or organization Copilot settings. Pinning the commit instead of a moving branch makes plugin updates reviewable and reproducible.

Do not place organization secrets in marketplace or plugin settings. Administrators should validate model availability, managed-hook policy, and plugin-cache permissions before rollout.

## Configure models

Run `/factory-configure` to choose one of the bundled `balanced`, `budget`, `openai-only`, `anthropic-only`, or `high-assurance` profiles. The skill prefers persistent `/subagents` preferences when the host supports them. Otherwise it creates stamped `.github/agents/<role>.agent.md` overrides and changes only model order and reasoning effort.

Bare subagent names resolve to the packaged agents. Spike 0 also confirmed that qualified names resolve, while `.github/agents/` duplicates create duplicate agent entries. Therefore package roles live only in `com.github.copilot/agents/`; consuming repositories may add only intentional overrides or custom gates.

## Four extension points

1. **Custom gates (`Gates:`).** Add a local agent under `.github/agents/` and list it in the plan template header. Gates accept a plan path, report up to eight findings, and end with `Verdict: SHIP` or `Verdict: FIX FIRST`.
2. **Domain skills (`Skills:`).** Add skills under `.github/skills/` and name them on individual task blocks. The builder reads a skill only when that task requests it.
3. **Repository instructions.** Keep project paths, commands, and conventions in `.github/copilot-instructions.md` under 60 lines and scoped rules under `.github/instructions/`.
4. **Verification hooks.** Put trusted checks in `.github/factory/hooks/` and list their filenames in `.github/factory/hooks.json`, for example `{"hooks":["check-article.mjs"]}`. The guard runs listed checks in order on allowed edits, with a five-second total budget and a reduced environment. Listed `.mjs` checks run through Node without executable permissions; `.sh` checks require executable permissions and are not supported on Windows. When the manifest is absent, the guard still discovers executable hooks in name order. Only enable hooks in repositories you trust: they receive the original tool payload and run with your filesystem permissions.

Plans created before `Factory-Contract: v1` remain valid: omitted `Gates:` defaults to `reviewer`, and omitted `Skills:` loads no extra skill.

## Run the workflow

Select `architect` in VS Code or start a Copilot CLI session with:

```bash
copilot --agent architect
```

Ask the architect to write and stop at a plan, review `docs/plans/<date>-<topic>.plan.md`, then approve execution. In orchestrated mode the architect is the only plan writer and dispatches builders with `report only`. In manual relay mode, start a fresh builder chat for each task and send the plan path plus task ID.

Dispatch builders serially unless each has an isolated worktree or the host enforces separate task scopes. Parallel tasks must list non-overlapping files and avoid shared-interface changes. Prompt text alone does not set hook scope. The full suite is `node --test tests/*.test.mjs`; a single file uses `node --test tests/<name>.test.mjs`.

The pre-edit guard denies recognized out-of-scope writes and rejects unknown tools for an identified architect, reviewer, gate, or parallel builder. Direct writes to workflow controls require `BUILDER_FACTORY_MAINTAINER=1` in the host environment; this does not remove role limits. The guard depends on host-provided role and tool data. It is not a sandbox and does not inspect shell command effects; keep host approvals enabled.

## Evaluate the agents

`evals/` scores each role on Task Completion, Step Efficiency, Argument Correctness, Tool Correctness, Plan Adherence, and Plan Quality with [DeepEval](https://deepeval.com). Deterministic metrics run offline and gate regressions against a baseline recorded from a real orchestrated run; DeepEval's LLM-judged metrics run beside them only when you configure a judge. The baseline shows builders wrote every file through the shell, which the pre-edit guard never sees. Set `BUILDER_FACTORY_TRACE_DIR` to record tool calls through the optional `postToolUse` hook. See [evals/README.md](evals/README.md).

## Editorial validation case

`examples/rajc-article-factory/` proves the four extension points without changing any file in `com.github.copilot/` or `skills/`. It adds the `editorial-gate` agent, the `unslop-voice` skill, repository writing instructions, and `.github/factory/hooks/check-article.mjs` to turn a brief into the finished Hugo post for `rajc.work`.

The [Unslop voice skill](examples/rajc-article-factory/.github/skills/unslop-voice/SKILL.md) lists the 28 editorial rules and distinguishes automated checks from editorial judgment.

## License

See [LICENSE](./LICENSE) for the MIT License terms.
