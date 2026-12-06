# 02 · Detailed engineering critique

Evidence-backed findings for Builder Factory at commit `21632f3` (branch `main`, 2026-12-06). Every finding cites files and line ranges; links open the exact lines on GitHub. Where behaviour depends on the host (Visual Studio Code or GitHub Copilot CLI) and cannot be verified from the repository, the finding says so and is typed as a **risk** rather than a **defect**.

## How to read this document

**Finding types**

| Type | Meaning |
| --- | --- |
| Defect | Verified in the code, and reproduced by a probe where marked `P..` or `A..` |
| Risk | Plausible failure that depends on host behaviour or usage the repository cannot show |
| Opportunity | Improvement that is not tied to a defect but unblocks the target architecture |

**Priority.** *Critical*: exploitable now or breaks core function. *High*: a documented control or guarantee does not hold, or failure is likely in enterprise use. *Medium*: a material reliability, maintainability or governance gap. *Low*: hygiene.

**Effort** (one engineer who knows the repository). *Small*: up to 2 days. *Medium*: up to 2 weeks. *Large*: more than 2 weeks.

**Probes.** IDs such as `P04` refer to [evidence/probe-controls.mjs](evidence/probe-controls.mjs). Run `node docs/architecture/evidence/probe-controls.mjs` from the repository root to reproduce them; the recorded output is in [evidence/probe-results.txt](evidence/probe-results.txt). The probes use temporary directories and never modify the repository.

## Scope and method

* Read all 40 tracked files (2,349 lines) and the four commits of history.
* Ran the suite: `node --test tests/*.test.mjs` passes 39 of 39 in about 1.1 s on Node 22.
* Probed `scripts/guard-scope.mjs` and the example `check-article.mjs` hook with 19 crafted payloads.
* Did not have access to GitHub repository settings (branch protection, secret scanning, Actions policy), to the Copilot hosts, or to the model providers. Statements about those are marked as assumptions.

## Findings summary

| ID | Finding | Type | Priority | Effort |
| --- | --- | --- | --- | --- |
| [F01](#f01) | Scope guard fails open on every unrecognised input | Defect | High | Medium |
| [F02](#f02) | Role and parallel-scope rules depend on inputs nothing supplies | Defect and risk | High | Medium |
| [F03](#f03) | Repository hooks run as code on every edit, unbounded and platform-dependent | Defect and risk | High | Medium |
| [F04](#f04) | Agents can modify the controls that judge them | Defect | High | Small |
| [F05](#f05) | Verification and gate verdicts are self-reported and non-binding | Defect | High | Medium |
| [F06](#f06) | No behavioural evaluation; model fallback is unevaluated and unrecorded | Opportunity | High | Large |
| [F07](#f07) | Deterministic checks are implemented as prompts; plans have no machine-readable contract | Opportunity | Medium | Medium |
| [F08](#f08) | Plan-level `Gates:` and `Skills:` are never resolved; missing ones fail silently | Defect | Medium | Small |
| [F09](#f09) | Parallel builders share one working tree | Risk | Medium | Medium |
| [F10](#f10) | Contracts are duplicated and have already drifted | Defect | Medium | Medium |
| [F11](#f11) | Consumer-side copies have no compatibility check with the installed plugin | Risk | Medium | Small |
| [F12](#f12) | Distribution is unpinned and unsigned; no releases | Risk | Medium | Small |
| [F13](#f13) | No CI, ownership rules or declared runtime; weak plan-to-commit traceability | Opportunity | Medium | Small |
| [F14](#f14) | No audit trail or telemetry for agent actions | Opportunity | Medium | Medium |
| [F15](#f15) | Repository text and plan-authored commands are trusted as instructions | Risk | Medium | Medium |
| [F16](#f16) | `guard-scope.mjs` mixes parsing, policy and process execution in one side-effecting script | Opportunity | Low | Small |
| [F17](#f17) | Tests depend on the working directory, write into the source tree and lock prose | Defect | Low | Small |
| [F18](#f18) | Example article checker over-matches and misses common edit shapes | Defect | Low | Small |
| [F19](#f19) | Ambiguous control wording and concurrent plan writes in manual relay | Risk | Low | Small |

No finding is rated Critical for the current single-author pilot. F01 to F05 become Critical once teams run orchestrated sessions with host auto-approval, because the scope guard is then the only boundary between the orchestrator and source code.

---

<a id="f01"></a>
### F01 · Scope guard fails open on every unrecognised input

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect | High | Medium | Security, runtime policy enforcement |

**Observation.** `scripts/guard-scope.mjs` is described as the component that "Enforces edit boundaries" ([ADR-0001:40](../adr/0001-plugin-distribution-and-repository-configuration.md#L40)), but every path it does not recognise ends in *allow*. It denies only when the payload is valid JSON, the tool name matches a keyword regex, and a target path sits under one of twelve known keys or in two patch formats.

**Evidence.**
* Invalid JSON exits 0 with no decision: [guard-scope.mjs:194–200](../../scripts/guard-scope.mjs#L194-L200). Probe `P10`.
* A payload with no recognised path key returns no decision: [guard-scope.mjs:133–134](../../scripts/guard-scope.mjs#L133-L134). Probes `P06` (`paths` array) and `P07` (patch text under `input`).
* Tools are classified by a substring regex: [guard-scope.mjs:5](../../scripts/guard-scope.mjs#L5), [:71–74](../../scripts/guard-scope.mjs#L71-L74). Shell tools and `move` tools never match. Probes `P04` (`move_file` with `source` and `destination`, the shape used by the Model Context Protocol reference filesystem server) and `P05` (shell write).
* Patch parsing ignores `*** Move to:` and unified-diff deletions without a `diff --git` header: [guard-scope.mjs:95–106](../../scripts/guard-scope.mjs#L95-L106). Probes `P08`, `P09`.
* A malformed `file://` URI throws an uncaught `URIError` in `decodeURI` and the process exits 1: [guard-scope.mjs:90–93](../../scripts/guard-scope.mjs#L90-L93). Probe `P11`. How each host treats a crashed hook is not documented in the repository.
* The plan required a "neutral pass-through exit when payloads do not match restricted edit operations": [plan:181](../plans/2026-12-06-agent-plugin-distribution.plan.md#L181). That choice is reasonable for unrestricted agents and unsafe for restricted ones.

**Impact.** The architect-only-edits-plans guarantee holds for the payload shapes in the tests and not in general. Any new host tool, MCP server or host upgrade that changes argument names silently disables the boundary.

**Risk.** Security and governance. Under host auto-approval the orchestrator can change source code; audit cannot rely on the separation of planning and implementation.

**Recommendation.** Make the guard fail closed for restricted roles. Classify tools from an explicit, versioned table built from captured host payloads instead of a regex. Treat "restricted role + edit-capable or unknown tool + paths not fully extracted" as deny. Catch every parse error and deny.

**Implementation approach.**
1. Capture real `preToolUse` payloads from each supported host version into `tests/fixtures/payloads/<host>/<tool>.json`.
2. Add `scripts/lib/tool-classes.json` mapping tool names to `read`, `write`, `execute` or `unknown`; unknown counts as write for restricted roles.
3. Parse every `apply_patch` directive (`Add`, `Update`, `Delete`, `Move to`) and both `---` and `+++` lines of unified diffs.
4. Wrap payload parsing and URI decoding in `try`/`catch` and return a deny decision with the error.
5. Promote probes `P04` to `P11` into `tests/guard-scope.test.mjs` with deny expectations.

---

<a id="f02"></a>
### F02 · Role and parallel-scope rules depend on inputs nothing supplies

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect (parallel scope) and risk (agent identity) | High | Medium | Orchestration, runtime policy |

**Observation.** Two of the guard's three rules need data the host may not send. The parallel-builder rule needs `parallel` and `taskFiles`; no code in the repository produces them. The architect rule needs the agent's name in the payload; no captured payload shows that either host provides it.

**Evidence.**
* `parallel` and `taskFiles` are read from payload fields or from `BUILDER_FACTORY_PARALLEL` and `BUILDER_FACTORY_TASK_FILES`: [guard-scope.mjs:38–55](../../scripts/guard-scope.mjs#L38-L55). A repository-wide search finds no writer of these fields or variables.
* The architect signals parallel mode only as prompt text, "`— report only, parallel`": [architect.agent.md:28](../../com.github.copilot/agents/architect.agent.md#L28).
* Only the tests inject the fields: [guard-scope.test.mjs:57–58](../../tests/guard-scope.test.mjs#L57-L58), [:113–114](../../tests/guard-scope.test.mjs#L113-L114).
* Agent identity is guessed from nine payload locations plus an environment variable: [guard-scope.mjs:22–32](../../scripts/guard-scope.mjs#L22-L32). The plan anticipated that hosts might "pass different JSON field names": [plan:185](../plans/2026-12-06-agent-plugin-distribution.plan.md#L185).
* Probes `P02` (no identity, edit allowed) and `P03` (parallel builder with prompt-only scope, edit allowed).

**Impact.** Up to three builders run at once ([architect.agent.md:28](../../com.github.copilot/agents/architect.agent.md#L28)) with no mechanical file isolation. If a host omits the agent name, the architect is unrestricted.

**Risk.** Reliability and governance. Overlapping edits and unreviewed out-of-scope changes; a control that exists in tests but not in production gives false assurance.

**Recommendation.** Stop relying on the pre-tool payload for task scope. Isolate parallel builders by construction and verify scope after the fact with a deterministic check that compares changed files with the task's `Files:` list. Verify agent identity with captured fixtures per host version and fail closed when it is missing for a restricted session.

**Implementation approach.**
1. Interim (Small): change the architect prompt to serialise batches until isolation exists, and say in the README that parallel scope is advisory.
2. Run each parallel builder in its own `git worktree` and merge sequentially (see [F09](#f09)).
3. Add `scripts/factory-scope-check.mjs <plan> <task>` that parses the task's `Files:` and fails when `git diff --name-only` plus untracked files exceed it; run it in the architect's post-batch step and in CI.
4. Add host fixtures that prove which field carries the agent name; document unsupported host versions.

---

<a id="f03"></a>
### F03 · Repository hooks run as code on every edit, unbounded and platform-dependent

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect (silent skip, no timeout) and risk (untrusted repositories) | High | Medium | Security, supply chain, portability |

**Observation.** For every edit-class tool call the guard executes each executable `.mjs` or `.sh` file in the workspace's `.github/factory/hooks/`. There is no allowlist, integrity check, timeout or environment filtering, and the hook receives the full tool payload, including proposed file content. In the other direction, hooks are silently skipped when the executable bit is missing or the session starts in a subdirectory.

**Evidence.**
* Hook discovery and execution: [guard-scope.mjs:172–192](../../scripts/guard-scope.mjs#L172-L192).
* `spawnSync` is called without `timeout` and without `env`, so hooks inherit the host process environment and any tokens in it: [guard-scope.mjs:187](../../scripts/guard-scope.mjs#L187). The only bound is the host's 10-second hook timeout: [hooks.json:6](../../com.github.copilot/hooks/hooks.json#L6).
* Hooks without an executable bit are skipped without a message: [guard-scope.mjs:185](../../scripts/guard-scope.mjs#L185). Probe `P13`. On Windows, Node reports file modes without execute bits, so every hook is skipped; `.sh` files also cannot be spawned directly there. The example already documents this dependency as a pitfall: [examples/…/copilot-instructions.md:25](../../examples/rajc-article-factory/.github/copilot-instructions.md#L25).
* The hooks directory is resolved from the payload `cwd`, not the repository root: [guard-scope.mjs:173](../../scripts/guard-scope.mjs#L173), [:202](../../scripts/guard-scope.mjs#L202). Probe `P14`.
* Only `.mjs` and `.sh` are considered; other files are ignored silently: [guard-scope.mjs:182](../../scripts/guard-scope.mjs#L182).

**Impact.** Cloning a repository and letting an agent propose one edit runs that repository's hook code with the developer's privileges and environment. Verification that teams rely on disappears without warning for Windows users and subdirectory sessions. One slow hook stalls every edit.

**Risk.** Security (code execution, secret exposure), reliability (stalls), and quality (silently missing checks).

**Recommendation.** Make hook execution explicit, bounded and visible: a declared hook manifest with content hashes, per-hook timeouts, a minimal environment, repository-root resolution, cross-platform invocation of `.mjs` through Node, and a warning when hooks exist but do not run.

**Implementation approach.**
1. Add `.github/factory/hooks.json` listing each hook with `path`, `sha256`, `timeoutMs` and `events`; run only listed hooks whose hash matches; protect the manifest with CODEOWNERS.
2. Call `spawnSync` with `timeout`, `killSignal` and an `env` allowlist (`PATH`, `HOME`, `SystemRoot`, plus declared variables).
3. Resolve the root with `git rev-parse --show-toplevel`, falling back to `cwd`.
4. Run `.mjs` through `process.execPath` regardless of mode bits; on Windows, refuse `.sh` with an explicit deny reason.
5. Pass hooks a reduced payload (`tool`, `targets`, proposed `content`) rather than the raw host payload.
6. Make `factory-doctor` list discovered hooks and whether each will run.

---

<a id="f04"></a>
### F04 · Agents can modify the controls that judge them

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect | High | Small | Governance, separation of duties |

**Observation.** Only the architect (plans) and a parallel builder (task files) are restricted. A builder in normal mode, the reviewer and custom gates can edit gate definitions, hooks, skills, instructions and settings. The builder also holds `execute`, so it can remove a hook's executable bit, after which the guard skips the hook silently.

**Evidence.**
* Role rules cover only `architect` and parallel `builder`: [guard-scope.mjs:136–149](../../scripts/guard-scope.mjs#L136-L149).
* Builder tools include `execute`: [builder.agent.md:6](../../com.github.copilot/agents/builder.agent.md#L6). Non-executable hooks are skipped: [guard-scope.mjs:185](../../scripts/guard-scope.mjs#L185).
* The reviewer is documented as never editing but holds `execute`: [reviewer.agent.md:3](../../com.github.copilot/agents/reviewer.agent.md#L3), [:6](../../com.github.copilot/agents/reviewer.agent.md#L6). The example gate is the same: [editorial-gate.agent.md:4](../../examples/rajc-article-factory/.github/agents/editorial-gate.agent.md#L4), [:8](../../examples/rajc-article-factory/.github/agents/editorial-gate.agent.md#L8).
* Probes `P15` (reviewer edit allowed) and `A04` (builder empties the article checker's banned-word list, allowed).

**Impact.** The checks that decide whether work ships can be weakened by the agent whose work they check, in the same session and the same diff.

**Risk.** Governance and integrity: a prompt-injected or mistaken builder can disable verification and still report `DONE`.

**Recommendation.** Treat the control plane as protected: deny agent writes to control-plane paths unless the plan names them and a human approves, require CODEOWNERS review for them, and flag pull requests that change controls and product code together. Give review agents a read-only execution environment.

**Implementation approach.**
1. Add a deny list to the guard for `.github/agents/**`, `.github/factory/**`, `.github/skills/**`, `.github/instructions/**`, `.github/copilot-instructions.md`, `.github/copilot/settings.json` and `docs/plans/_TEMPLATE.plan.md`, with an explicit plan-level opt-in (`Control-plane: T4`).
2. Extend the role rules to `reviewer` and any agent listed in `Gates:`: no writes.
3. Add `CODEOWNERS` entries for the same paths and a CI check that fails when a pull request mixes control-plane and product changes without a recorded decision.
4. Run reviewer test commands in a disposable checkout or container (see [06-devsecops-blueprint.md](06-devsecops-blueprint.md)).

---

<a id="f05"></a>
### F05 · Verification and gate verdicts are self-reported and non-binding

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect | High | Medium | Governance, auditability |

**Observation.** The evidence that a task passed is the builder's own sentence. The architect is told to trust it. Gate verdicts are free text, the orchestrator decides which findings to accept, and nothing mechanically stops completion after `Verdict: FIX FIRST`.

**Evidence.**
* "Trust the verify result": [architect.agent.md:29](../../com.github.copilot/agents/architect.agent.md#L29). The builder reports `Verify: <command> → passed` itself: [builder.agent.md:23–29](../../com.github.copilot/agents/builder.agent.md#L23-L29).
* Gates run at the orchestrator's discretion, including "Skip trivial-review-only work" and "Add accepted findings": [architect.agent.md:32](../../com.github.copilot/agents/architect.agent.md#L32).
* Verdicts are prose lines: [reviewer.agent.md:15–16](../../com.github.copilot/agents/reviewer.agent.md#L15-L16).
* The plan's progress log records narrative claims such as "passed (38/38)" with no stored output, commit or command evidence: [plan:293–301](../plans/2026-12-06-agent-plugin-distribution.plan.md#L293-L301).

**Impact.** There is no machine-verifiable chain from plan task to change to verification to gate decision. A model error or injected instruction can mark work done or skip a gate without trace.

**Risk.** Audit and compliance failure; release decisions cannot be reconstructed.

**Recommendation.** Produce evidence with deterministic tooling, make verdicts machine-readable, and make CI the system of record that re-runs verification and blocks merges on unresolved `FIX FIRST` verdicts unless a named human records an override.

**Implementation approach.**
1. `scripts/factory-verify.mjs <plan> <task>` runs the task's `Verify:` command and writes `{task, command, exitCode, durationMs, treeHash, startedAt}` as JSON.
2. Require gates to end with a fenced `verdict` JSON block validated against `contracts/verdict.schema.json`; keep the human-readable lines above it.
3. CI re-runs every `Verify:` command for the plan, validates verdicts for the head commit, and requires `SHIP` from every gate or a decision entry `D<n> (overrides <gate>)` approved through a pull-request review.
4. Remove "Trust the verify result" once CI evidence exists.

---

<a id="f06"></a>
### F06 · No behavioural evaluation; model fallback is unevaluated and unrecorded

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Opportunity | High | Large | AI quality, model governance |

**Observation.** Tests check frontmatter and the presence of phrases in prompts, not what the agents do. Each role falls back across three vendors' models, so a provider block silently changes the model that performs the role, and nothing measures whether the fallback still meets the role's bar or records which model actually ran.

**Evidence.**
* Static frontmatter assertions: [contracts.test.mjs:33–39](../../tests/contracts.test.mjs#L33-L39). Prompt-phrase assertions: [contracts.test.mjs:57–69](../../tests/contracts.test.mjs#L57-L69), [profiles-doctor.test.mjs:66–81](../../tests/profiles-doctor.test.mjs#L66-L81).
* The acceptance scenario "Blocked model provider falls back without breaking agent startup" ([plan:48–52](../plans/2026-12-06-agent-plugin-distribution.plan.md#L48-L52)) is verified only by the static check above.
* Three-vendor fallback lists per role: [architect.agent.md:4](../../com.github.copilot/agents/architect.agent.md#L4), [builder.agent.md:4](../../com.github.copilot/agents/builder.agent.md#L4), [reviewer.agent.md:4](../../com.github.copilot/agents/reviewer.agent.md#L4), [scout.agent.md:4](../../com.github.copilot/agents/scout.agent.md#L4). The `balanced` profile alone yields 12 role-and-model combinations.
* The model capability matrix exists only inside a test: [profiles-doctor.test.mjs:8–18](../../tests/profiles-doctor.test.mjs#L8-L18).
* The plan header records configuration, not runtime: [_TEMPLATE.plan.md:6](../plans/_TEMPLATE.plan.md#L6); the example plans literally say "configured": [examples/…/stateless-agents-article.plan.md:6](../../examples/rajc-article-factory/docs/plans/2026-12-06-stateless-agents-article.plan.md#L6).

**Impact.** Prompt regressions and fallback quality drops are invisible until a human notices bad output. The cost and quality trade-offs behind the five profiles cannot be demonstrated.

**Risk.** Quality and reliability; in regulated settings, inability to show which model produced a change.

**Recommendation.** Add an evaluation harness with golden tasks per role, run it for every role-and-model combination in each shipped profile, set acceptance thresholds, and record the runtime model in task evidence.

**Implementation approach.**
1. `evals/<role>/` fixtures: small repositories plus inputs and graders. Scout: correctness of `file:line` answers. Builder: verify pass rate and scope adherence. Reviewer: recall on seeded defects. Architect: plan-lint validity and task sizing.
2. Run on a schedule and before each release in an isolated environment, driving the host non-interactively where it supports that.
3. Move the capability matrix into `catalog/models.json` and have tests read it.
4. Add `model` to the evidence record from F05; flag runs that used a fallback.

---

<a id="f07"></a>
### F07 · Deterministic checks are implemented as prompts; plans have no machine-readable contract

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Opportunity | Medium | Medium | Maintainability, testability |

**Observation.** `factory-doctor` asks a model to count lines, parse headers, split comma lists and check file existence. `factory-configure` asks a model to copy files and edit frontmatter. Plans are free-form Markdown that only models parse, so the rules about sections, tasks, dependencies and parallel overlap are checked nowhere deterministically.

**Evidence.**
* Doctor checks: [factory-doctor/SKILL.md:12–16](../../skills/factory-doctor/SKILL.md#L12-L16). Configure steps: [factory-configure/SKILL.md:12–15](../../skills/factory-configure/SKILL.md#L12-L15).
* Their tests assert prose, not behaviour: [profiles-doctor.test.mjs:66–81](../../tests/profiles-doctor.test.mjs#L66-L81).
* The parallel rule ("files overlap no other open task") is stated in three places and computed in none: [architect.agent.md:22](../../com.github.copilot/agents/architect.agent.md#L22), [plans.instructions.md:12](../../com.github.copilot/rules/plans.instructions.md#L12), [_TEMPLATE.plan.md:40](../plans/_TEMPLATE.plan.md#L40).

**Impact.** Audits are not reproducible, cost tokens and cannot run in CI, so `factory-doctor` cannot serve as a release gate.

**Risk.** Maintainability; silent contract violations in plans.

**Recommendation.** Implement the deterministic parts as Node scripts with JSON output and keep the skills as thin wrappers that run the script and explain the result.

**Implementation approach.**
1. `scripts/plan-lint.mjs`: header fields, nine sections in order, task fields, acyclic `Depends on`, `Parallel: yes` overlap detection, `Verify:` present, gate and skill resolution (F08).
2. `scripts/factory-doctor.mjs`: the five existing checks plus hook discovery (F03) and copy drift (F11).
3. Rewrite both skills to call the scripts; replace prose assertions with fixture tests.

---

<a id="f08"></a>
### F08 · Plan-level `Gates:` and `Skills:` are never resolved; missing ones fail silently

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect | Medium | Small | Governance, correctness |

**Observation.** The doctor resolves gates only in the template, not in each plan, and never checks `Skills:`. Neither the architect nor the builder prompt says what to do when a named gate or skill does not exist.

**Evidence.**
* Doctor parses the template's `Gates:` only: [factory-doctor/SKILL.md:14–15](../../skills/factory-doctor/SKILL.md#L14-L15); for open plans it checks only the contract line: [:13](../../skills/factory-doctor/SKILL.md#L13).
* Plans override gates: [examples/…/stateless-agents-article.plan.md:5](../../examples/rajc-article-factory/docs/plans/2026-12-06-stateless-agents-article.plan.md#L5).
* Builder loads named skills with no missing-skill trigger among its eight escalation rules: [builder.agent.md:19](../../com.github.copilot/agents/builder.agent.md#L19), [:31–40](../../com.github.copilot/agents/builder.agent.md#L31-L40).
* Architect runs listed gates with no unresolved-gate rule: [architect.agent.md:32](../../com.github.copilot/agents/architect.agent.md#L32).

**Impact.** A typo removes a governance gate or a domain rule set without anyone noticing.

**Risk.** Governance bypass by accident.

**Recommendation.** Resolve every gate and skill per plan, deterministically, and make an unresolved name a blocking escalation.

**Implementation approach.** Add resolution to `plan-lint` (F07); add builder trigger 9 "named skill not found"; add to the architect: "An unresolved gate is `BLOCKED`; never skip it."

---

<a id="f09"></a>
### F09 · Parallel builders share one working tree

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Risk | Medium | Medium | Reliability, concurrency |

**Observation.** Parallel safety rests on the architect declaring non-overlapping file lists and no shared-interface change. Builders still share one checkout, so one builder's verify command runs against another builder's half-finished edits, shared caches and lock files.

**Evidence.** Up to three concurrent builders: [architect.agent.md:28](../../com.github.copilot/agents/architect.agent.md#L28). Interface independence is a judgement: [architect.agent.md:22](../../com.github.copilot/agents/architect.agent.md#L22). Each builder runs its own verify: [builder.agent.md:21](../../com.github.copilot/agents/builder.agent.md#L21). The full suite runs only after the batch: [architect.agent.md:31](../../com.github.copilot/agents/architect.agent.md#L31).

**Impact.** Flaky or misattributed verify results, wasted fix attempts and escalations that are really interference.

**Risk.** Reliability and cost.

**Recommendation.** Give each parallel builder its own worktree and merge results sequentially with the scope check from F02.

**Implementation approach.** `git worktree add .factory/wt/<task>`; builder runs there; architect merges in task order, runs `factory-scope-check` and the full suite after each merge; serialise until this exists.

---

<a id="f10"></a>
### F10 · Contracts are duplicated and have already drifted

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect | Medium | Medium | Maintainability, interface consistency |

**Observation.** Several contracts exist in multiple hand-maintained copies. Some copies are tested for equality inside this repository; others have already diverged.

**Evidence.**
* **Verdict format.** The reviewer separates fields with em dashes ([reviewer.agent.md:15](../../com.github.copilot/agents/reviewer.agent.md#L15)); the contract and the example gate use hyphens ([plan:105](../plans/2026-12-06-agent-plugin-distribution.plan.md#L105), [editorial-gate.agent.md:14](../../examples/rajc-article-factory/.github/agents/editorial-gate.agent.md#L14)).
* **Escalation heading.** Hyphens in the builder ([builder.agent.md:48](../../com.github.copilot/agents/builder.agent.md#L48)); em dashes in the template ([_TEMPLATE.plan.md:67](../plans/_TEMPLATE.plan.md#L67)).
* **Hook payload parsing.** `toolInput()` is copied verbatim ([guard-scope.mjs:61–69](../../scripts/guard-scope.mjs#L61-L69), [check-article.mjs:9–13](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L9-L13)) while the path-key sets differ ([guard-scope.mjs:6](../../scripts/guard-scope.mjs#L6) has 12 keys, [check-article.mjs:7](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L7) has 8). Probe `A03`: a post created with key `filename` bypasses the article check.
* **Model lists** appear in agent frontmatter, in `profiles.json` ([profiles.json:2–19](../../skills/factory-configure/profiles.json#L2-L19)) and in a test ([contracts.test.mjs:6–23](../../tests/contracts.test.mjs#L6-L23)); nothing checks that the `balanced` profile equals the shipped agents.
* **Version `1.0.0`** is hand-written in [plugin.json:4](../../plugin.json#L4), [marketplace.json:10](../../marketplace.json#L10), the override stamp ([factory-configure/SKILL.md:14](../../skills/factory-configure/SKILL.md#L14)) and tests ([spike-plugin-layout.test.mjs:10–16](../../tests/spike-plugin-layout.test.mjs#L10-L16), [profiles-doctor.test.mjs:70](../../tests/profiles-doctor.test.mjs#L70)).
* **Unslop rules** are listed in [README.md:78–105](../../README.md#L78-L105) and [unslop-voice/SKILL.md:27–54](../../examples/rajc-article-factory/.github/skills/unslop-voice/SKILL.md#L27-L54) and encoded in [check-article.mjs:5–6](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L5-L6). The checker also rejects curly quotes ([check-article.mjs:96](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L96)), which none of the 28 rules mention; the plan attributes this to "Unslop Rule 15" ([plan:234](../plans/2026-12-06-agent-plugin-distribution.plan.md#L234)), which is actually the `substrate` rule.
* **Plan rule** exists in three copies; equality is tested only inside this repository ([spike-plugin-layout.test.mjs:53–56](../../tests/spike-plugin-layout.test.mjs#L53-L56), [skills-init.test.mjs:22–31](../../tests/skills-init.test.mjs#L22-L31)).

**Impact.** Every contract change needs several coordinated edits; parsers and graders cannot rely on formats; drift is already producing a bypass (`A03`).

**Risk.** Maintainability and correctness.

**Recommendation.** One source of truth per contract, with generated or tested copies.

**Implementation approach.**
1. `contracts/` with JSON Schemas for plan header, task block, escalation packet and verdict; normalise separators to plain hyphens everywhere.
2. `scripts/lib/hook-payload.mjs` exported for repository hooks, so hooks import one parser instead of copying it.
3. `catalog/models.json` (identifier, vendor, supported efforts); test that the `balanced` profile equals agent frontmatter.
4. Tests read the version from `plugin.json`; derive the override stamp from it.
5. Generate the rule list in the README and skill from one data file in the example, or test their equality.

---

<a id="f11"></a>
### F11 · Consumer-side copies have no compatibility check with the installed plugin

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Risk | Medium | Small | Distribution, version management |

**Observation.** `factory-init` copies the plan rule and template into consuming repositories, and `factory-configure` can copy whole agent prompts as stamped overrides. Nothing compares those copies with the installed plugin after an upgrade. Stamped overrides re-create the prompt forking that ADR-0001 rejected, and same-named agents under `.github/agents/` produced duplicate entries in Spike 0.

**Evidence.**
* Copies: [factory-init/SKILL.md:12–13](../../skills/factory-init/SKILL.md#L12-L13). Full prompt overrides with a fixed stamp: [factory-configure/SKILL.md:14](../../skills/factory-configure/SKILL.md#L14).
* Manual synchronisation: [README.md:35](../../README.md#L35). Doctor has no drift or stamp check: [factory-doctor/SKILL.md:12–16](../../skills/factory-doctor/SKILL.md#L12-L16).
* ADR rejected generating agent files into repositories: [ADR-0001:76–78](../adr/0001-plugin-distribution-and-repository-configuration.md#L76-L78). Duplicate entries: [ADR-0001:62](../adr/0001-plugin-distribution-and-repository-configuration.md#L62).

**Impact.** After an upgrade, consumers run stale plan rules or stale prompts without knowing, and agent resolution may be ambiguous.

**Risk.** Version incompatibility and inconsistent behaviour across repositories.

**Recommendation.** Make the doctor detect drift and stale stamps, prefer host preferences over prompt copies, and make overrides regenerable.

**Implementation approach.** Doctor compares copied files byte-for-byte with the plugin's bundled templates and compares the override stamp with the installed `plugin.json` version; `factory-configure --regenerate` rewrites stamped overrides from the current prompts.

---

<a id="f12"></a>
### F12 · Distribution is unpinned and unsigned; no releases

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Risk | Medium | Small | Supply chain |

**Observation.** Commit pinning is recommended for enterprises but not shown. The only shipped configuration tracks the default branch, the repository has no tags or releases, and nothing signs or attests what consumers install, although the plugin ships executable hooks.

**Evidence.**
* Settings reference the repository with no ref or SHA: [.github/copilot/settings.json:4–7](../../.github/copilot/settings.json#L4-L7). Catalog source is `./`: [marketplace.json:9](../../marketplace.json#L9).
* Pinning is prose only: [README.md:41](../../README.md#L41), [ADR-0001:84](../adr/0001-plugin-distribution-and-repository-configuration.md#L84).
* The plugin runs code on every tool call: [hooks.json:5](../../com.github.copilot/hooks/hooks.json#L5).
* History: four commits on `main`, no tags (`git ls-remote`).

**Impact.** A broken or compromised `main` reaches every consumer that copied the dogfooding configuration.

**Risk.** Supply-chain compromise; unreproducible installs.

**Recommendation.** Release with semantic version tags, signed tags, release notes and build provenance; ship a pinned enterprise catalog example; make the doctor warn on unpinned sources.

**Implementation approach.** `enterprise/marketplace.example.json` with a 40-character SHA; GitHub release workflow with artifact attestations; `CHANGELOG.md` with migration notes per `Factory-Contract` version. Also note that the dogfooding settings may install the published branch rather than the working copy; the ADR already advises isolated `COPILOT_HOME` for that ([ADR-0001:85](../adr/0001-plugin-distribution-and-repository-configuration.md#L85)).

---

<a id="f13"></a>
### F13 · No CI, ownership rules or declared runtime; weak plan-to-commit traceability

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Opportunity | Medium | Small | Quality engineering, auditability |

**Observation.** Tests run only when a person or agent runs them. There is no `.github/workflows/`, `CODEOWNERS`, `SECURITY.md`, `CONTRIBUTING.md` or Node version declaration, although the code needs a recent Node (`node:test` with `t.after`, `String.prototype.replaceAll`). The whole nine-task plan landed in one commit.

**Evidence.**
* Absent files confirmed by listing `.github/` and the root.
* Runtime features: [guard-scope.test.mjs:26](../../tests/guard-scope.test.mjs#L26), [guard-scope.mjs:58](../../scripts/guard-scope.mjs#L58).
* Commit `2425a5d` changes 36 files (+1,680/−197) under the message "add factory-configure, factory-doctor, and factory-init skills", while it also adds the guard, hooks, example overlay and tests.

**Impact.** Platform-specific regressions (F03 on Windows) never surface; reviewers cannot map plan tasks to commits.

**Risk.** Quality and audit.

**Recommendation.** Add CI on Linux, macOS and Windows with two Node LTS versions, CODEOWNERS for the control plane, branch protection with required checks, a declared Node version (`.nvmrc`, or `engines` in a dependency-free `package.json` once both hosts are confirmed to tolerate one at the plugin root), and one commit per task with a `Plan-Task:` trailer.

**Implementation approach.** See the pipeline in [06-devsecops-blueprint.md](06-devsecops-blueprint.md).

---

<a id="f14"></a>
### F14 · No audit trail or telemetry for agent actions

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Opportunity | Medium | Medium | Observability |

**Observation.** The guard returns a decision to the host and records nothing. A crashing hook and a policy denial produce the same message. No record links a change to an agent, model, plan task or check result.

**Evidence.** Decisions are written only to stdout: [guard-scope.mjs:203–210](../../scripts/guard-scope.mjs#L203-L210). Errors and denials share "local hook failed": [guard-scope.mjs:154–155](../../scripts/guard-scope.mjs#L154-L155) (compare probes `P12` and `A01`).

**Impact.** Nobody can answer "which agent and model changed this file, under which task, and which checks passed?" Cost and quality cannot be measured.

**Risk.** Incident response and compliance.

**Recommendation.** Write structured decision events and separate error from denial.

**Implementation approach.** Append JSON Lines events (`timestamp`, `session`, `agent`, `tool`, `targets`, `decision`, `reason`, `plan`, `task`) to `.factory/audit/` (git-ignored locally, uploaded by CI); use `hook_error` and `policy_deny` reasons; export to the organisation's telemetry pipeline where the host allows.

---

<a id="f15"></a>
### F15 · Repository text and plan-authored commands are trusted as instructions

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Risk | Medium | Medium | Security, prompt injection |

**Observation.** Agents load repository instructions and any skill a plan names, and the builder executes whatever `Verify:` command the plan contains. The security escalation trigger is advisory. Nothing records who may change these instruction sources.

**Evidence.** Skill loading: [builder.agent.md:19](../../com.github.copilot/agents/builder.agent.md#L19). Custom instructions included: [builder.agent.md:7](../../com.github.copilot/agents/builder.agent.md#L7), [reviewer.agent.md:7](../../com.github.copilot/agents/reviewer.agent.md#L7), [scout.agent.md:8](../../com.github.copilot/agents/scout.agent.md#L8). Plan-authored command: [_TEMPLATE.plan.md:50](../plans/_TEMPLATE.plan.md#L50), executed at [builder.agent.md:21](../../com.github.copilot/agents/builder.agent.md#L21). Advisory trigger: [builder.agent.md:39](../../com.github.copilot/agents/builder.agent.md#L39).

**Impact.** A malicious or careless change to a skill, plan or instruction file can steer an agent that holds `execute`.

**Risk.** Security.

**Recommendation.** Protect instruction sources with CODEOWNERS, restrict `Verify:` commands to patterns declared in the project map, and test injection resistance in the evaluation suite.

**Implementation approach.** `plan-lint` rejects `Verify:` commands that do not start with a command listed under `## Commands`; add injected-instruction fixtures to `evals/` (F06); keep host command approval on for non-allowlisted commands.

---

<a id="f16"></a>
### F16 · `guard-scope.mjs` mixes parsing, policy and process execution in one side-effecting script

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Opportunity | Low | Small | Code structure, SOLID |

**Observation.** The script reads stdin at module load, so none of its functions can be imported and unit-tested; tests must spawn processes. Role policy is hard-coded, so a new role means editing code. Payload aliases are guessed in long `??` chains, and one path-key check is duplicated.

**Evidence.** Top-level side effects: [guard-scope.mjs:194–210](../../scripts/guard-scope.mjs#L194-L210); tests spawn the script: [guard-scope.test.mjs:10–18](../../tests/guard-scope.test.mjs#L10-L18). Hard-coded roles: [guard-scope.mjs:136–149](../../scripts/guard-scope.mjs#L136-L149). Alias chains: [:22–32](../../scripts/guard-scope.mjs#L22-L32), [:42–43](../../scripts/guard-scope.mjs#L42-L43), [:61–62](../../scripts/guard-scope.mjs#L61-L62). Redundant check: [:78](../../scripts/guard-scope.mjs#L78) and [:84](../../scripts/guard-scope.mjs#L84).

**Impact.** Fixing F01 to F04 safely is harder than it needs to be.

**Risk.** Maintainability.

**Recommendation.** Split into pure modules behind a thin entry point, with policy as data.

**Implementation approach.** `scripts/lib/payload.mjs` (host adapters), `scripts/lib/policy.mjs` (decision from `policy.json`: role to write globs and tool classes), `scripts/lib/hooks.mjs` (runner); `guard-scope.mjs` only wires stdin to stdout. Keep zero dependencies.

---

<a id="f17"></a>
### F17 · Tests depend on the working directory, write into the source tree and lock prose

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect | Low | Small | Testing |

**Observation.** Some tests resolve paths from `process.cwd()`, so 18 of 39 fail when the suite runs from another directory. Overlay tests create and delete folders inside `examples/`. Several tests assert exact prose or a whole manifest.

**Evidence.** Cwd-relative paths: [guard-scope.test.mjs:8](../../tests/guard-scope.test.mjs#L8), [rajc-article-overlay.test.mjs:8](../../tests/rajc-article-overlay.test.mjs#L8), [spike-plugin-layout.test.mjs:9](../../tests/spike-plugin-layout.test.mjs#L9). Writes into the tree: [rajc-article-overlay.test.mjs:73–74](../../tests/rajc-article-overlay.test.mjs#L73-L74), [:102–104](../../tests/rajc-article-overlay.test.mjs#L102-L104), [:135–137](../../tests/rajc-article-overlay.test.mjs#L135-L137). Whole-manifest equality: [spike-plugin-layout.test.mjs:10–16](../../tests/spike-plugin-layout.test.mjs#L10-L16). The convention "tests run from the repository root" is documented ([.github/copilot-instructions.md:23](../../.github/copilot-instructions.md#L23)), which limits the impact.

**Impact.** IDE test runners and CI jobs that change directory fail; an interrupted run leaves stray posts in the example.

**Recommendation.** Resolve from `import.meta.url`, copy the overlay into a temp directory, and assert schema properties instead of literal text.

**Implementation approach.** One small pull request touching four test files.

---

<a id="f18"></a>
### F18 · Example article checker over-matches and misses common edit shapes

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Defect (example scope) | Low | Small | Domain hook correctness |

**Observation.** The reference hook teams will copy bans words everywhere, including code blocks and legitimate technical uses, and previews only single-replacement edits. Parse errors end in allow.

**Evidence.** Rule 21 bans `surface` only "when you mean an interface or effect" ([README.md:98](../../README.md#L98)), but the checker rejects every occurrence: [check-article.mjs:6](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L6), [:101–104](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L101-L104). No fenced-code exclusion: [:92–106](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L92-L106). Preview handles only `file_text`, `content`, `old_str` and `new_str`: [:34–43](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L34-L43). Probe `A02`: an `edits[]` payload, the shape used by the MCP reference filesystem server's `edit_file`, passes. Parse errors return no targets: [:56–60](../../examples/rajc-article-factory/.github/factory/hooks/check-article.mjs#L56-L60). The plan flagged multi-edit payloads as an escalation condition: [plan:226](../plans/2026-12-06-agent-plugin-distribution.plan.md#L226).

**Impact.** False positives in technical articles; early feedback missed for multi-edit tools (the builder's verify step still catches violations on disk).

**Recommendation.** Skip fenced code, handle `edits[]`, and deny on parse errors for article paths.

**Implementation approach.** Small change in the example plus three tests.

---

<a id="f19"></a>
### F19 · Ambiguous control wording and concurrent plan writes in manual relay

| Type | Priority | Effort | Area |
| --- | --- | --- | --- |
| Risk | Low | Small | Prompt clarity, concurrency |

**Observation.** "Skip trivial-review-only work" sits inside the gate step and can be read as permission to skip gates. In manual relay mode, several builder chats may append to one plan file.

**Evidence.** [architect.agent.md:32](../../com.github.copilot/agents/architect.agent.md#L32); [plans.instructions.md:10](../../com.github.copilot/rules/plans.instructions.md#L10).

**Recommendation.** Reword to "Never skip a listed gate; you may decline trivial findings and must record why in the Decision log." Allow manual relay builders to write only to per-task progress files or serialise manual relay.

---

## Strengths to keep

These are deliberate, well-executed choices. The target architecture builds on them.

| Strength | Evidence |
| --- | --- |
| Clear role separation with least-privilege tool lists: scout is read-only, the architect has no `execute`, the architect cannot be invoked by a model, and scout cannot be picked by a user. | [scout.agent.md:6–7](../../com.github.copilot/agents/scout.agent.md#L6-L7), [architect.agent.md:6–7](../../com.github.copilot/agents/architect.agent.md#L6-L7) |
| Escalate-instead-of-guess protocol with eight explicit triggers and a compact packet format. This is the best governance asset in the repository. | [builder.agent.md:31–54](../../com.github.copilot/agents/builder.agent.md#L31-L54) |
| Plan as contract: Given/When/Then acceptance criteria, a single writer in orchestrated mode, and a decision log that ties each decision to the escalation it resolves. The plan file shows this working (E1 to E3, D1 to D6). | [_TEMPLATE.plan.md:21–34](../plans/_TEMPLATE.plan.md#L21-L34), [plans.instructions.md:9–11](../../com.github.copilot/rules/plans.instructions.md#L9-L11), [plan:244–288](../plans/2026-12-06-agent-plugin-distribution.plan.md#L244-L288) |
| Versioned plan contract with backward-compatible defaults. | [README.md:58](../../README.md#L58) |
| Clean ownership boundary between the packaged plugin and consumer repositories, proven by an example overlay and an isolation test. | [ADR-0001:28–47](../adr/0001-plugin-distribution-and-repository-configuration.md#L28-L47), [rajc-article-overlay.test.mjs:166–173](../../tests/rajc-article-overlay.test.mjs#L166-L173) |
| Zero runtime dependencies and Node built-ins only, which keeps the supply-chain surface small. | [.github/copilot-instructions.md:22](../../.github/copilot-instructions.md#L22) |
| Provider-neutral prompts enforced by a test, so prompts never contradict the active fallback model. | [contracts.test.mjs:41–49](../../tests/contracts.test.mjs#L41-L49) |
| Evidence-led decisions: Spike 0 tested host behaviour before the layout was fixed, and the ADR records the results. | [ADR-0001:56–64](../adr/0001-plugin-distribution-and-repository-configuration.md#L56-L64) |
| Fast, dependency-free tests (39 in about one second) and byte-parity tests for copied templates. | [skills-init.test.mjs:22–31](../../tests/skills-init.test.mjs#L22-L31) |

## Immediate corrective actions versus longer-term improvements

**Immediate (Phase 1, about two weeks).** These close the gap between what the documentation promises and what the code enforces, without changing the architecture.

| Action | Findings | Effort |
| --- | --- | --- |
| Fail closed for restricted roles; catch parse and URI errors; parse all patch directives | F01 | Medium |
| Serialise parallel batches until worktree isolation exists; document parallel scope as advisory | F02, F09 | Small |
| Opt-in hook manifest; bound hooks (timeout, environment allowlist); run `.mjs` through Node; resolve the repository root; warn on skipped hooks (hashes follow in Phase 3) | F03 | Small |
| Protect control-plane paths from agent writes; forbid writes by reviewer and gates | F04 | Small |
| Treat unresolved gates and skills as blocking; reword the gate step | F08, F19 | Small |
| Add CI on three operating systems, CODEOWNERS and a Node version declaration; tag today's state `v1.0.0` and the Phase 1 result `v1.1.0`; publish a pinned enterprise example | F12, F13 | Small |
| Fix cwd-dependent tests | F17 | Small |

**Longer term (Phases 2 to 5).** These change how the platform works and are sequenced in [07-transformation-roadmap.md](07-transformation-roadmap.md): deterministic toolchain and contracts (F07, F10), evidence and binding verdicts (F05), compatibility checks (F11), audit trail (F14), injection defences (F15), evaluation harness (F06), worktree isolation (F09), guard refactor (F16) and example hardening (F18).
