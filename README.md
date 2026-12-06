# Builder Factory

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
4. **Verification hooks.** Put executable checks in `.github/factory/hooks/`. The packaged pre-edit hook runs `scripts/guard-scope.mjs` and chains repository hooks for allowed edits.

Plans created before `Factory-Contract: v1` remain valid: omitted `Gates:` defaults to `reviewer`, and omitted `Skills:` loads no extra skill.

## Run the workflow

Select `architect` in VS Code or start a Copilot CLI session with:

```bash
copilot --agent architect
```

Ask the architect to write and stop at a plan, review `docs/plans/<date>-<topic>.plan.md`, then approve execution. In orchestrated mode the architect is the only plan writer and dispatches builders with `report only`. In manual relay mode, start a fresh builder chat for each task and send the plan path plus task ID.

For parallel tasks, every task must list non-overlapping files and avoid shared-interface changes. The full suite is `node --test tests/*.test.mjs`; a single file uses `node --test tests/<name>.test.mjs`.

## Editorial validation case

`examples/rajc-article-factory/` proves the four extension points without changing any file in `com.github.copilot/` or `skills/`. It adds the `editorial-gate` agent, the `unslop-voice` skill, repository writing instructions, and `.github/factory/hooks/check-article.mjs` to turn a brief into the finished Hugo post for `rajc.work`.

The example enforces the following 28 Unslop rules:

1. Never use an em dash.
2. Never use an en dash.
3. Do not use `additionally`.
4. Do not use `crucial`.
5. Do not use `delve`.
6. Do not use `enhance`.
7. Do not use `foster`.
8. Do not use `landscape`.
9. Do not use `pivotal`.
10. Do not use `showcase`.
11. Do not use `testament`.
12. Do not use `underscore`.
13. Do not use `vibrant`.
14. Do not prefix a list item with bold text followed by a colon.
15. Do not call an abstraction a `substrate`.
16. Do not call an abstraction a `wedge`.
17. Do not call an abstraction a `vector`.
18. Do not call an abstraction a `nexus`.
19. Do not call an abstraction a `primitive`.
20. Do not call an abstraction a `harness`.
21. Do not call an abstraction a `surface` when you mean an interface or effect.
22. Do not call an abstraction `scaffolding`.
23. Do not call an abstraction a `paradigm`.
24. Do not call an abstraction a `ratchet`.
25. Do not call an abstraction a `north star`.
26. Do not call an abstraction a `flywheel`.
27. Resolve every `[TK:` marker before `draft: false`.
28. Prefer a named actor, observable action, and measured consequence over a decorative abstraction.

## License

See [LICENSE](./LICENSE) for the MIT License terms.
