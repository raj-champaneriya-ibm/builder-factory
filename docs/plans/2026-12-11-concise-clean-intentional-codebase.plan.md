# Plan: Refactor Builder Factory for concise, clean, and intentional code

Factory-Contract: v1
Status: done
Gates: reviewer
Models: architect configured · scout configured · builder configured · reviewer configured
Created: 2026-12-11
Full suite: `node --test tests/*.test.mjs`

## 1. Goal

Raise Builder Factory from an estimated 6.5/10 to 9/10 on conciseness, cleanliness, and intentionality without adding external dependencies or enterprise bloat. Extract pure modules behind thin CLI entry points, eliminate cross-file duplication and silent fail-open error paths, make every test hermetic and `import.meta.url`-rooted, and align prose contracts with executable code.

## 2. Context map

- `scripts/guard-scope.mjs` - 210-line `preToolUse` script mixing alias guessing, scope policy, hook spawning, and top-level `stdin` side effects.
- `examples/rajc-article-factory/.github/factory/hooks/check-article.mjs` - 129-line article validator duplicating payload parsing, compiling 23 regexes per line, and scanning code fences.
- `com.github.copilot/agents/*.agent.md` - Four packaged role prompts with minor separator drift, implicit missing-skill handling, and ambiguous gate-skipping wording.
- `skills/factory-configure/profiles.json` - Canonical role-to-model profile matrix currently duplicated in `tests/contracts.test.mjs`.
- `plugin.json` and `marketplace.json` - Canonical package metadata whose `1.0.0` version string is hardcoded across tests and skill prose.
- `docs/plans/_TEMPLATE.plan.md` and `skills/factory-init/templates/_TEMPLATE.plan.md` - Synchronized plan templates with em-dash escalation comments that differ from `builder.agent.md`.
- `README.md` - Package guide containing a dangling sentence at line 75 (`The example enforces the following 28 Unslop rules.`) after commit `f127ed3`.
- `tests/*.test.mjs` - 39 fast `node:test` checks with mixed quote styles, `process.cwd()` path coupling, duplicated frontmatter splitters, and source-tree writes in `examples/`.

## 3. Constraints and non-goals

- Must: Use only Node built-in modules (`node:fs`, `node:path`, `node:url`, `node:child_process`, `node:os`, `node:assert/strict`, `node:test`) with zero `npm` dependencies.
- Must: Keep total production JavaScript line count flat or smaller (~320 lines or fewer across `scripts/` and `examples/`) by removing duplication as modules split.
- Must: Preserve the `guard-scope.mjs` JSON denial output shape (`hookSpecificOutput` plus top-level `permissionDecision` and `permissionDecisionReason`) and backwards compatibility for plans omitting `Gates:` or `Skills:`.
- Must: Keep `examples/rajc-article-factory/` self-contained as a standalone consuming repository without relative imports reaching outside its directory.
- Must not: Recreate `.github/agents/` in the root repository, break byte parity across the three `plans.instructions.md` copies, or introduce provider names into prompt prose.
- Out of scope: External JSON Schema validator libraries, `git worktree` orchestration daemons, telemetry pipelines, and cryptographic release signing.

## 4. Acceptance criteria

```gherkin
Feature: Concise, clean, and intentional Builder Factory codebase

  Scenario: Pure payload and policy modules run without subprocess spawning
    Given scripts/lib/payload.mjs and scripts/lib/policy.mjs export pure functions
    When unit tests import them directly without spawning a child process
    Then malformed JSON, invalid file URIs, move_file calls, and patch Move/Delete directives produce deterministic decisions
    And scripts/guard-scope.mjs contains only CLI stdin/stdout wiring

  Scenario: Restricted roles and control-plane files fail closed intentionally
    Given preToolUse payloads for architect, reviewer, or a *-gate agent
    When the payload invokes an unknown tool, a malformed URI, or an out-of-scope write
    Then scripts/guard-scope.mjs denies the call with a categorized reason prefix
    And non-maintainer agent edits to .github/factory/**, .github/agents/**, or _TEMPLATE.plan.md are denied

  Scenario: Local repository hooks run predictably from subdirectories
    Given a non-executable .mjs hook listed in .github/factory/hooks.json
    And a session started from a subdirectory inside the git repository
    When an allowed edit tool runs through scripts/guard-scope.mjs
    Then the hook executes via process.execPath with a bounded timeout and minimal environment

  Scenario: Article validator matches documented rules without false positives or drift
    Given an article draft containing fenced code blocks, multi-edit payloads, or filename path keys
    When check-article.mjs validates the edit preview or file on disk
    Then prose inside fenced code blocks is ignored while body violations fail with exact line citations
    And every enforced check corresponds to a documented rule in unslop-voice/SKILL.md

  Scenario: Single sources of truth govern models, versions, templates, and hermetic tests
    Given tests run from a non-root working directory such as /tmp
    When node --test /path/to/repo/tests/*.test.mjs executes
    Then all suites pass without modifying any tracked directory under examples/
    And balanced profile models, plugin version strings, and template copies are verified from canonical files
```

## 5. Interfaces and contracts

### `scripts/lib/payload.mjs`

- `PATH_KEYS`: exported `ReadonlySet<string>` containing `path`, `file`, `filePath`, `file_path`, `target`, `targetPath`, `target_path`, `targetFile`, `target_file`, `fileName`, `filename`, `uri`.
- `parseHookPayload(rawStdin, env = process.env, fallbackCwd = process.cwd())`: pure function returning `{ ok: true, cwd, agent, toolName, toolInput, targets, parallel, taskFiles } | { ok: false, error }`.
- Uses `fileURLToPath(new URL(value))` for `file://` URIs (catching malformed escapes as `{ ok: false, error }`), preserves parent array keys (`paths: [...]`) during path extraction, and extracts paths from `*** Add/Update/Delete File:`, `*** Move to:`, `--- a/...`, `+++ b/...`, and `diff --git` across `patch`, `diff`, and `input` string fields.
- Reads parallel scope only from explicit `BUILDER_FACTORY_PARALLEL` and `BUILDER_FACTORY_TASK_FILES` environment variables plus documented `parallel` / `taskFiles` test shims, deleting speculative nested object scans.

### `scripts/lib/policy.mjs`

- `TOOL_CLASSES`: explicit map classifying known host tools into `"read"`, `"write"`, or `"execute"`, defaulting unrecognized names to `"unknown"`.
- `CONTROL_PLANE_PREFIXES`: `.github/agents/`, `.github/factory/`, `.github/skills/`, `.github/instructions/`, `.github/copilot-instructions.md`, `.github/copilot/settings.json`, `docs/plans/_TEMPLATE.plan.md`.
- `evaluatePolicy(parsed, env = process.env)`: pure function returning `null` (allow) or a denial object using reason prefixes `parse-error:`, `unknown-tool:`, `read-only-role:`, `control-plane:`, or `outside-scope:`:
  - `parsed.ok === false` denies with `parse-error:`.
  - `reviewer` and `*-gate` agents deny any `"write"` or `"unknown"` tool with `read-only-role:`.
  - `architect` denies `"execute"` and `"unknown"` tools, empty target sets on `"write"` tools, and any target outside `docs/plans/**` with `unknown-tool:` or `outside-scope:`.
  - Parallel `builder` denies targets outside `taskFiles` with `outside-scope:`.
  - Any edit targeting `CONTROL_PLANE_PREFIXES` without `env.BUILDER_FACTORY_MAINTAINER === "1"` denies with `control-plane:`.

### `scripts/lib/hooks.mjs` and `scripts/guard-scope.mjs`

- `resolveRepoRoot(cwd)`: runs `git rev-parse --show-toplevel` with `timeout: 1000`, falling back to `path.resolve(cwd)`.
- `runLocalHooks(cwd, rawPayload)`: runs filenames listed in `.github/factory/hooks.json` (`{"hooks":["check-article.mjs"]}`). Without the manifest, it retains executable-only discovery. Listed `.mjs` files run through Node without executable permissions; shell hooks still require executable permissions and are not supported on Windows.
- The hook chain has a shared five-second execution budget. Its environment allows `PATH`, `HOME`, `USERPROFILE`, `SystemRoot`, `TEMP`, `TMP`, and `TMPDIR`, not Node startup flags. Output distinguishes `hook-timeout:`, `hook-error:`, and `policy-deny:`.
- `scripts/guard-scope.mjs`: thin CLI entry point (~25 lines) reading stdin once, calling `parseHookPayload`, `evaluatePolicy`, and `runLocalHooks` (for `"write"` tools), and writing JSON decisions to stdout.

### Test and documentation contracts

- `tests/helpers.mjs`: exports `ROOT_DIR`, `repoPath(...segments)`, `readText(...segments)`, `readJson(...segments)`, `parseFrontmatter(markdown)`, and `withTempDir(t, prefix)`.
- Canonical version is `plugin.json#version`; canonical default role models are `skills/factory-configure/profiles.json#balanced`.
- Escalation headings, decision entries, and gate findings standardize on plain ASCII hyphens (`-`) across prompts and templates.

## 6. Tasks

<!-- Parallel: yes only if the task's files overlap no other open task and it changes no interface another task uses -->

### T1 - Extract pure payload, URI, and patch normalization

- Files: `scripts/lib/payload.mjs`, `tests/payload.test.mjs`
- Depends on: none
- Parallel: no
- Steps:
  1. Create `scripts/lib/payload.mjs` exporting `PATH_KEYS`, `extractPatchPaths`, and `parseHookPayload` with zero top-level I/O.
  2. Fix `collectPaths` to remove the duplicated `PATH_KEYS` check, propagate parent keys across array elements (`paths: [...]`), inspect `patch`, `diff`, and `input` patch bodies, and parse `*** Move to:` plus unified-diff deletion headers (`--- a/...` with `+++ /dev/null`).
  3. Replace `decodeURI(value.slice(7))` with `fileURLToPath(new URL(value))` inside a `try/catch` so Windows `file:///C:/...` paths normalize cleanly and malformed escapes return `{ ok: false, error }`.
  4. Trim speculative nested alias lookups to documented host fields and explicit `BUILDER_FACTORY_*` environment variables, and cover all edge cases with fast in-process unit tests in `tests/payload.test.mjs`.
- Verify: `node --test tests/payload.test.mjs`
- Done when: `parseHookPayload` handles valid, array-path, move/delete patch, Windows/POSIX `file://`, malformed JSON, and malformed URI inputs in under 50ms with zero child processes.
- Escalate if: Any existing host payload requires a nested metadata key not covered by `agent`, `tool_name`/`toolName`, or `tool_input`/`toolInput`/`toolArgs`.
- [x] T1 done

### T2 - Modularize scope policy and bounded cross-platform hook execution

- Files: `scripts/guard-scope.mjs`, `scripts/lib/policy.mjs`, `scripts/lib/hooks.mjs`, `tests/guard-scope.test.mjs`
- Depends on: T1
- Parallel: no
- Steps:
  1. Create `scripts/lib/policy.mjs` implementing `TOOL_CLASSES`, `CONTROL_PLANE_PREFIXES`, and pure `evaluatePolicy` so `architect`, `reviewer`, and `*-gate` roles fail closed on unknown/disallowed tools and non-maintainer sessions cannot overwrite control-plane files.
  2. Create `scripts/lib/hooks.mjs` to resolve the repository root, run manifest-listed `.mjs` hooks via `process.execPath`, bound the chain to five seconds, and distinguish hook timeouts, execution errors, and policy denials.
  3. Reduce `scripts/guard-scope.mjs` to a ~25-line CLI entry point delegating to `payload.mjs`, `policy.mjs`, and `hooks.mjs`.
  4. Resolve the guard script via `import.meta.url` in `tests/guard-scope.test.mjs` and add regression cases for malformed JSON, malformed `file://` URIs, `move_file`, `reviewer` writes, control-plane protection, subdirectory `cwd`, non-executable `.mjs` hooks, and hook timeouts.
- Verify: `node --test tests/guard-scope.test.mjs`
- Done when: All existing and new scope-guard scenarios pass and `scripts/guard-scope.mjs` has no inline policy or parser logic.
- Escalate if: A packaged workflow legitimately requires an agent to edit a path in `CONTROL_PLANE_PREFIXES` without maintainer opt-in.
- [x] T2 done

### T3 - Deduplicate and harden the example article validator

- Files: `examples/rajc-article-factory/.github/factory/hooks/check-article.mjs`, `examples/rajc-article-factory/.github/factory/hooks.json`, `examples/rajc-article-factory/.github/skills/unslop-voice/SKILL.md`, `examples/rajc-article-factory/.github/copilot-instructions.md`, `tests/rajc-article-overlay.test.mjs`
- Depends on: T1, T2
- Parallel: yes
- Steps:
  1. Precompile `BANNED_RE` and `ABSTRACT_RE` once at module load in `check-article.mjs`, skip lines inside fenced code blocks (` ``` ` and `~~~`), and align straight-quote enforcement explicitly with `unslop-voice/SKILL.md` so code and prose rules match 1:1.
  2. Support the full `PATH_KEYS` set (`filename`, `fileName`, `targetFile`, `target_file`), `fileURLToPath` URI decoding, sequential `edits: [{ oldText, newText }]` previews, and non-zero stderr failure on malformed JSON stdin while keeping `check-article.mjs` standalone.
  3. Update `examples/rajc-article-factory/.github/copilot-instructions.md` to reflect that `.mjs` hooks run through Node without requiring POSIX executable bits.
  4. Refactor `tests/rajc-article-overlay.test.mjs` to resolve paths from `import.meta.url`, run edit/create hook tests against temporary copies instead of mutating tracked `examples/` folders, and assert `PATH_KEYS` parity with `scripts/lib/payload.mjs`.
- Verify: `node --test tests/rajc-article-overlay.test.mjs`
- Done when: `check-article.mjs` is shorter than 115 lines, ignores code fences, catches `edits[]` and `filename` payloads, and leaves `git status` clean even if interrupted mid-test.
- Escalate if: Allowing technical words inside fenced code blocks conflicts with any existing published post in `examples/rajc-article-factory/content/blog/`.
- [x] T3 done

### T4 - Align agent prompts and plan templates to eliminate contract drift

- Files: `com.github.copilot/agents/architect.agent.md`, `com.github.copilot/agents/builder.agent.md`, `com.github.copilot/agents/reviewer.agent.md`, `docs/plans/_TEMPLATE.plan.md`, `skills/factory-init/templates/_TEMPLATE.plan.md`
- Depends on: T2
- Parallel: no
- Steps:
  1. Standardize escalation, decision, and finding separators to plain ASCII hyphens (`-`) across `architect.agent.md`, `builder.agent.md`, `reviewer.agent.md`, `docs/plans/_TEMPLATE.plan.md`, and `skills/factory-init/templates/_TEMPLATE.plan.md`.
  2. In `architect.agent.md`, replace `Skip trivial-review-only work` with explicit instructions: never skip a listed gate, treat an unresolved gate as `BLOCKED`, record declined trivial findings in the Decision log, and dispatch one builder at a time unless isolated worktrees or explicit `BUILDER_FACTORY_TASK_FILES` scope are configured.
  3. In `builder.agent.md`, add escalation trigger 9 (`Missing skill: a skill named in Skills: is absent under .github/skills/<name>/SKILL.md`).
  4. Keep `docs/plans/_TEMPLATE.plan.md` and `skills/factory-init/templates/_TEMPLATE.plan.md` byte-identical.
- Verify: `node --test tests/contracts.test.mjs tests/skills-init.test.mjs`
- Done when: All prompt and template separators match, missing gates and skills have explicit escalation behavior, and template byte-parity holds.
- Escalate if: Any rule change requires updating `com.github.copilot/rules/plans.instructions.md` (which must remain synchronized across all three rule copies).
- [x] T4 done

### T5 - Consolidate test helpers and single-source contract assertions

- Files: `tests/helpers.mjs`, `tests/contracts.test.mjs`, `tests/profiles-doctor.test.mjs`, `tests/skills-init.test.mjs`, `tests/spike-plugin-layout.test.mjs`
- Depends on: T1, T4
- Parallel: yes
- Steps:
  1. Create `tests/helpers.mjs` with `import.meta.url`-based `repoPath`, `readText`, `readJson`, `parseFrontmatter`, and `withTempDir` helpers using consistent ESM double-quote style.
  2. Refactor `tests/contracts.test.mjs` to derive expected default role models and reasoning efforts directly from `skills/factory-configure/profiles.json` (`balanced`), removing the duplicated hardcoded `agents` map, and add assertions for trigger 9 and mandatory gate execution.
  3. Refactor `tests/spike-plugin-layout.test.mjs` and `tests/profiles-doctor.test.mjs` to read the canonical version from `plugin.json` instead of hardcoding `"1.0.0"`, and resolve all paths via `tests/helpers.mjs` so tests pass from any working directory.
  4. Deduplicate frontmatter parsing across `contracts.test.mjs`, `profiles-doctor.test.mjs`, and `skills-init.test.mjs` via `parseFrontmatter`.
- Verify: `node --test tests/contracts.test.mjs tests/profiles-doctor.test.mjs tests/skills-init.test.mjs tests/spike-plugin-layout.test.mjs`
- Done when: Zero test files rely on `process.cwd()`, model defaults and package versions have a single source of truth, and quote/helper conventions are uniform across `tests/`.
- Escalate if: `balanced` in `profiles.json` is ever intended to diverge from shipped default agent frontmatter.
- [x] T5 done

### T6 - Repair README documentation scar and declare Node runtime floor

- Files: `README.md`, `.nvmrc`, `skills/factory-configure/SKILL.md`
- Depends on: T2, T4
- Parallel: yes
- Steps:
  1. Fix the dangling sentence at `README.md:75` (`The example enforces the following 28 Unslop rules.`) by linking directly to `examples/rajc-article-factory/.github/skills/unslop-voice/SKILL.md` instead of repeating the 28-rule list.
  2. Concisely document the fail-closed role boundaries, `BUILDER_FACTORY_MAINTAINER=1` control-plane override, cross-platform `.mjs` hook behavior, and serial-by-default builder dispatch in `README.md`.
  3. Clarify in `skills/factory-configure/SKILL.md` that the `<!-- generated by builder-factory@1.0.0 -->` override stamp tracks `plugin.json` `version`, and add `.nvmrc` pinning `22` as the zero-dependency Node LTS baseline.
- Verify: `node --test tests/*.test.mjs`
- Done when: `README.md` has no incomplete sections or stale hook caveats, `.nvmrc` declares the supported Node LTS major version, and the full test suite passes from both the repository root and `/tmp`.
- Escalate if: Minimum supported Node version must be `20` instead of `22` for existing contributor environments.
- [x] T6 done

## 7. Escalations

<!-- Orchestrated mode: the architect copies packets here. Manual relay: the builder appends them. ### E<n> - T<k> - <title> -->

## 8. Decision log

<!-- Architect appends: D<n> (resolves E<n>): decision - why - tasks changed -->

- D1: Require a manifest to activate non-executable hooks, as approved. Preserve executable-only discovery when no manifest exists. Leave Node startup flags out of the child environment. Applies to T2, T3, and T6.

## 9. Progress log

<!-- One line per finished task: written by the architect in orchestrated mode, by the builder in manual relay -->

- T1 done - normalization and policy tests run in-process without spawning tools.
- T2 done - structured denials, manifest activation, and hook timeout verified.
- T3 done - fence handling, sequential previews, and path aliases verified in temporary workspaces.
- T4 done - prompt contracts and byte-identical template copies verified.
- T5 done - profile and version parity verified against their canonical configuration.
- T6 done - documentation and Node baseline updated; 50 tests passed from the checkout and `/tmp` on macOS with Node.js 24. Node.js 22, Windows, and live Copilot host behavior were not exercised.
