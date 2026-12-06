# Plan: Phase 1 Stabilize the Builder Factory controls

Factory-Contract: v1
Status: draft
Gates: reviewer
Models: architect <configured model> · scout <configured model> · builder <configured model> · reviewer <configured model>
Created: 2026-12-06
Full suite: `node --test tests/*.test.mjs`

## 1. Goal
Make the documented controls hold on every platform: restricted roles fail closed, control-plane files are protected from agents, repository hooks are opt-in, bounded and cross-platform, missing gates and skills block, and CI runs on Linux, macOS and Windows. Source findings: F01, F02 (interim), F03, F04, F08, F09 (interim), F12, F13, F17 and F19 in `docs/architecture/02-engineering-critique.md`.

## 2. Context map
- `scripts/guard-scope.mjs` — `preToolUse` guard: payload normalisation (lines 8–106), role rules (130–151), hook runner (153–192), entry point (194–210).
- `tests/guard-scope.test.mjs` — spawn-based guard tests; path resolved from `process.cwd()` at line 8.
- `docs/architecture/evidence/probe-controls.mjs` — 19 behaviour probes; P02–P11, P13–P15 and A02–A04 show the gaps this plan closes.
- `com.github.copilot/agents/architect.agent.md` — dispatch (27–28), parallel batches (28), gates (32).
- `com.github.copilot/agents/builder.agent.md` — skill loading (19), escalation triggers (31–40).
- `examples/rajc-article-factory/.github/factory/hooks/check-article.mjs` — repository hook used by the overlay tests.
- `tests/rajc-article-overlay.test.mjs`, `tests/spike-plugin-layout.test.mjs` — cwd-relative paths; overlay tests write into `examples/`.
- `README.md` — install, enterprise mirroring, extension points.

## 3. Constraints and non-goals
- Must: keep Node built-in modules only and zero runtime dependencies.
- Must: keep the guard's decision output shape (`hookSpecificOutput` plus top-level `permissionDecision` fields).
- Must: keep plans without `Gates:` or `Skills:` valid.
- Must: keep all existing tests passing, changing an assertion only where this plan changes the behaviour on purpose.
- Must not: change agent roles, the plan template's sections, or any tool list.
- Out of scope: worktree isolation, contract schemas, agent catalog, hook hashes, evaluation harness (Phases 2 to 5).

## 4. Acceptance criteria
```gherkin
Feature: Phase 1 control stabilisation

  Scenario: Restricted role fails closed on an unknown tool
    Given a preToolUse payload for agent "architect"
    And the tool "move_file" with destination "src/x.js"
    When scripts/guard-scope.mjs evaluates the payload
    Then the decision is deny with reason "unknown-tool"

  Scenario: Unparseable payload is denied
    Given the guard receives "{not json" on stdin
    When the guard runs
    Then it exits 0 with a deny decision whose reason starts with "parse-error"

  Scenario: Control-plane files are protected from agents
    Given agent "builder" in a session not started in maintainer mode
    When it edits ".github/factory/hooks/check-article.mjs"
    Then the decision is deny with reason "control-plane"

  Scenario: Review agents cannot use write tools
    Given agent "reviewer" or any agent whose name ends in "-gate"
    When it calls a write-class tool on any path
    Then the decision is deny with reason "read-only-role"

  Scenario: Listed hooks run without the executable bit and from a subdirectory
    Given a deny-all hook listed in .github/factory/hooks.json without the executable bit
    And the session cwd is a subdirectory of the repository
    When agent "builder" edits a file
    Then the decision is deny with reason "policy-deny"

  Scenario: A hung hook is bounded
    Given a listed hook that sleeps for 30 seconds with timeoutMs 2000
    When the guard runs it
    Then the guard returns a deny decision with reason "hook-timeout" within 5 seconds

  Scenario: Unresolved gate blocks completion
    Given a plan whose Gates header names "missing-gate"
    When the architect reaches the gate step
    Then it records an escalation and does not report the plan done

  Scenario: CI covers three operating systems
    Given a pull request
    When the ci workflow runs
    Then node --test tests/*.test.mjs passes on ubuntu, macos and windows with Node 20 and 22
```

## 5. Interfaces and contracts
- Guard output: unchanged JSON shape. New `permissionDecisionReason` prefixes: `parse-error`, `unknown-tool`, `control-plane`, `read-only-role`, `outside-scope`, `hook-timeout`, `hook-error`, `policy-deny`.
- `scripts/lib/tool-classes.json`: `{ "<tool name>": "read" | "write" | "execute" }`; any tool not listed is `unknown`; for `architect`, `reviewer` and `*-gate` agents, `write` and `unknown` are denied unless every target path is extracted and allowed.
- Control-plane paths: `.github/agents/**`, `.github/factory/**`, `.github/skills/**`, `.github/instructions/**`, `.github/copilot-instructions.md`, `.github/copilot/settings.json`, `docs/plans/_TEMPLATE.plan.md`. Maintainer mode: environment variable `BUILDER_FACTORY_MAINTAINER=1` set by a person when starting the host.
- `.github/factory/hooks.json`: `{ "hooks": [ { "path": "check-article.mjs", "timeoutMs": 5000 } ] }`. When the manifest is absent, executable hooks still run as today and the guard writes a deprecation warning to stderr.
- Hook process environment: only `PATH`, `HOME`, `USERPROFILE`, `SystemRoot`, `TEMP`, `TMP`, `TMPDIR` and `NODE_OPTIONS` are passed.
- Repository root: `git rev-parse --show-toplevel` from the payload `cwd`, falling back to `cwd`.

## 6. Tasks
<!-- Parallel: yes only if the task's files overlap no other open task and it changes no interface another task uses -->

### T1 — Capture host payload fixtures
- Files: `tests/fixtures/payloads/README.md`, `tests/fixtures/payloads/vscode/`, `tests/fixtures/payloads/copilot-cli/`
- Depends on: none
- Parallel: no
- Steps:
  1. Add a temporary local hook that copies stdin to a file, outside the repository.
  2. In each supported host version, run sessions where `architect` and `builder` call edit, create, patch, shell and read tools.
  3. Remove secrets and personal paths, then save one JSON file per tool and host; record in the README whether the agent name is present and in which field.
- Verify: `node -e "for (const f of require('node:fs').readdirSync('tests/fixtures/payloads',{recursive:true})) if (String(f).endsWith('.json')) JSON.parse(require('node:fs').readFileSync('tests/fixtures/payloads/'+f,'utf8'))"`
- Done when: fixtures exist for both hosts and the README states the agent-name field per host.
- Escalate if: a host omits the agent name; the architect decides the fail-closed default for unidentified sessions.
- [ ] T1 done

### T2 — Fail closed for restricted roles
- Files: `scripts/guard-scope.mjs`, `scripts/lib/tool-classes.json`, `tests/guard-scope.test.mjs`
- Depends on: T1
- Parallel: no
- Steps:
  1. Replace the tool-name regex with `tool-classes.json` built from the T1 fixtures.
  2. Deny on JSON parse errors and URI decoding errors with reason `parse-error`.
  3. Parse `*** Move to:` and both `---` and `+++` unified-diff lines; deny restricted roles when a write-class or unknown tool yields no extractable path.
  4. Resolve the guard path in tests from `import.meta.url`; add tests for probes P04 to P11 and for each T1 fixture.
- Verify: `node --test tests/guard-scope.test.mjs`
- Done when: scenarios "Restricted role fails closed on an unknown tool" and "Unparseable payload is denied" pass, and probes P04 to P11 deny.
- Escalate if: a host's read-only tool cannot be told apart from a write tool by name and arguments.
- [ ] T2 done

### T3 — Protect the control plane and make review agents read-only
- Files: `scripts/guard-scope.mjs`, `tests/guard-scope.test.mjs`
- Depends on: T2
- Parallel: no
- Steps:
  1. Deny agent writes to control-plane paths unless `BUILDER_FACTORY_MAINTAINER=1`.
  2. Deny write-class and unknown tools for `reviewer` and agents whose name ends in `-gate`.
  3. Add tests for probes P15 and A04 and for maintainer mode.
- Verify: `node --test tests/guard-scope.test.mjs`
- Done when: scenarios "Control-plane files are protected from agents" and "Review agents cannot use write tools" pass.
- Escalate if: any packaged agent needs to write a control-plane path during normal operation.
- [ ] T3 done

### T4 — Opt-in, bounded, cross-platform repository hooks
- Files: `scripts/guard-scope.mjs`, `tests/guard-scope.test.mjs`, `examples/rajc-article-factory/.github/factory/hooks.json`, `tests/rajc-article-overlay.test.mjs`
- Depends on: T3
- Parallel: no
- Steps:
  1. Read `.github/factory/hooks.json` from the repository root; run listed `.mjs` hooks through `process.execPath` regardless of mode bits; refuse `.sh` on Windows with reason `hook-error`.
  2. Pass `timeout`, `killSignal` and the environment allowlist to `spawnSync`; report `hook-timeout`, `hook-error` (crash or spawn failure) and `policy-deny` (non-zero exit or deny JSON) separately.
  3. Keep the executable-bit fallback when no manifest exists and write a deprecation warning to stderr.
  4. Add the manifest to the example; make overlay tests copy the example into a temp directory and resolve paths from `import.meta.url`.
- Verify: `node --test tests/guard-scope.test.mjs tests/rajc-article-overlay.test.mjs`
- Done when: scenarios "Listed hooks run without the executable bit and from a subdirectory" and "A hung hook is bounded" pass, and probes P13 and P14 deny.
- Escalate if: a host treats a guard exit on timeout differently from a deny decision.
- [ ] T4 done

### T5 — Blocking rules for gates, skills and parallel dispatch
- Files: `com.github.copilot/agents/architect.agent.md`, `com.github.copilot/agents/builder.agent.md`, `tests/contracts.test.mjs`
- Depends on: none
- Parallel: yes
- Steps:
  1. Builder: add escalation trigger 9, "a skill named on `Skills:` is not found".
  2. Architect: "An unresolved gate is an escalation; never skip a listed gate. You may decline trivial findings and must record why in the Decision log." Replace "Skip trivial-review-only work".
  3. Architect: "Until worktree isolation exists, dispatch one builder at a time even when tasks are `Parallel: yes`."
  4. Add contract assertions for the three rules.
- Verify: `node --test tests/contracts.test.mjs`
- Done when: the new assertions pass and the scenario "Unresolved gate blocks completion" is described in the architect prompt.
- Escalate if: the change conflicts with `com.github.copilot/rules/plans.instructions.md`.
- [ ] T5 done

### T6 — CI, ownership and runtime declaration
- Files: `.github/workflows/ci.yml`, `.github/CODEOWNERS`, `.nvmrc`, `tests/spike-plugin-layout.test.mjs`
- Depends on: T4
- Parallel: no
- Steps:
  1. Add the workflow from `docs/architecture/06-devsecops-blueprint.md` section 6 with actions pinned to full commit SHAs.
  2. Add CODEOWNERS for `com.github.copilot/**`, `scripts/**`, `skills/**`, `.github/**` and `docs/plans/_TEMPLATE.plan.md`.
  3. Add `.nvmrc` with the lowest supported Node major version.
  4. Resolve paths in `tests/spike-plugin-layout.test.mjs` from `import.meta.url`.
- Verify: `node --test tests/*.test.mjs`
- Done when: the scenario "CI covers three operating systems" passes on a pull request.
- Escalate if: a Windows job fails for a reason outside the listed files.
- [ ] T6 done

### T7 — Release hygiene and documentation
- Files: `README.md`, `CHANGELOG.md`, `enterprise/marketplace.example.json`
- Depends on: T5, T6
- Parallel: no
- Steps:
  1. README: document the hook manifest, maintainer mode, serial dispatch and which controls remain advisory until Phase 3.
  2. CHANGELOG: entries for `v1.0.0` (baseline) and `v1.1.0` (this plan).
  3. Add a private-catalog example pinned to a 40-character commit SHA placeholder with instructions.
- Verify: `node --test tests/*.test.mjs`
- Done when: the full suite passes and the README describes every new deny reason.
- Escalate if: the version bump requires changing `plugin.json` or `marketplace.json` contracts beyond the version string.
- [ ] T7 done

## 7. Escalations
<!-- Orchestrated mode: the architect copies packets here. Manual relay: the builder appends them. ### E<n> — T<k> — <title> -->

## 8. Decision log
<!-- Architect appends: D<n> (resolves E<n>): decision — why — tasks changed -->

## 9. Progress log
<!-- One line per finished task: written by the architect in orchestrated mode, by the builder in manual relay -->
