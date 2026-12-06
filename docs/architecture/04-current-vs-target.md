# 04 · Current state versus target state

This comparison separates what exists (verified at commit `21632f3`) from what is proposed. The target is reached incrementally; no element requires a rewrite.

## 1. Side by side

![Containers, current](diagrams/previews/A2-containers-current.png)
![Containers, target](diagrams/previews/A3-containers-target.png)

| Dimension | Current (fact) | Target (proposal) | Change type | Findings |
| --- | --- | --- | --- | --- |
| Agent roles | Four roles with least-privilege tool lists; architect is user-only; scout is subagent-only | Same four roles | **Keep** | — |
| Plan contract | Markdown template, `Factory-Contract: v1`, nine sections, Given/When/Then acceptance, parsed only by models | Same Markdown, plus JSON Schemas for header, task, escalation and verdict, validated by `plan-lint` | **Refactor** | F07, F10 |
| Escalation protocol | Eight triggers, compact packet, decision log linked to escalations | Same, plus "named skill not found" and "unresolved gate" triggers; packet validated by schema | **Keep and extend** | F08 |
| Edit-scope enforcement | One regex-driven hook; fails open; depends on host fields nobody supplies | Fail-closed policy engine with a tool-class table from captured payloads, plus after-the-fact scope check from `git diff` | **Redesign** | F01, F02, F16 |
| Control-plane protection | None; agents may edit gates, hooks, skills, instructions and settings | Protected paths, CODEOWNERS, CI check for mixed control-plane changes, read-only review agents | **Add** | F04 |
| Repository hooks | Any executable `.mjs` or `.sh`, full payload and environment, no timeout, skipped on Windows and subdirectories | Declared manifest with hashes, timeouts, minimal environment, repository-root resolution, cross-platform | **Redesign** | F03 |
| Verification evidence | Builder's own summary line | `factory-verify` evidence records; CI re-runs as system of record | **Add** | F05 |
| Gate verdicts | Prose; orchestrator chooses which findings to accept | Schema-valid verdict block; CI blocks on `FIX FIRST` without a recorded human override | **Redesign** | F05 |
| Repository audit (`factory-doctor`) | Prompt that asks a model to count lines and parse headers | Node script with JSON output, run by the skill, developers and CI | **Refactor** | F07, F11 |
| Model configuration | Fallback lists in frontmatter and five profiles; capability matrix inside a test | `catalog/models.json` as single source; profiles generated or tested against it; runtime model recorded | **Refactor** | F06, F10 |
| Agent evaluation | None | Golden-task suites per role, run per role and model, with release thresholds | **Add** | F06 |
| Parallel execution | Up to three builders in one working tree | One worktree per builder, sequential merge with scope check | **Redesign** | F09 |
| Agent catalog and ownership | Folder location only | Catalog entries with tier, owner, risk, contract version, evaluation status | **Add** | §6 of [03](03-agent-architecture-and-distribution.md) |
| Distribution | Plugin plus marketplace; unpinned settings; no tags | Signed, attested, semantic-versioned releases; pinned enterprise catalog; capability packs as separate plugins | **Extend** | F12 |
| Consumer copies | Plan rule, template and optional prompt overrides copied by skills; no drift check | Doctor detects drift and stale stamps; overrides regenerable | **Refactor** | F11 |
| Quality engineering | 39 local tests; no CI | CI on Linux, macOS and Windows with two Node versions; CodeQL; secret scanning; branch protection | **Add** | F13, F17 |
| Observability | None | JSON Lines decision log; metrics on escalations, denials, fallbacks and gate outcomes | **Add** | F14 |
| Prompt-injection defence | Repository text fully trusted | CODEOWNERS on instruction sources; allow-listed `Verify:` commands; adversarial evaluation fixtures | **Add** | F15 |

## 2. What should remain unchanged

* The four-role split and the principle "the architect decides; cheaper agents read and type" ([architect.agent.md:10](../../com.github.copilot/agents/architect.agent.md#L10)).
* Least-privilege tool lists, `disable-model-invocation` on the architect and `user-invocable: false` on the scout.
* Escalate-instead-of-guess, the packet format and the `D<n> (resolves E<n>)` decision log.
* The plan file as the single shared state, with one writer in orchestrated mode.
* The plugin-versus-repository boundary in ADR-0001 and the four extension points.
* Zero runtime dependencies and Node built-ins only.
* Provider-neutral prompt text and its test.

## 3. What should be refactored

* `scripts/guard-scope.mjs` into pure modules with policy as data (F16), as the base for the redesign below.
* Duplicated contracts into one source each: schemas, model catalog, version, hook payload parser (F10).
* Prompt-only checks in `factory-doctor` and parts of `factory-configure` into scripts (F07).
* Tests that depend on the working directory or assert prose (F17).

## 4. What should be redesigned

* **Edit-scope enforcement**: from "deny known bad shapes" to "allow known good shapes for restricted roles", plus host-independent after-the-fact scope verification (F01, F02).
* **Repository hook execution**: from implicit discovery to declared, hashed, bounded execution (F03).
* **Gate and verification semantics**: from advisory prose to binding, machine-readable decisions with human overrides on record (F05).
* **Parallel execution**: from shared tree to isolated worktrees (F09).

## 5. Foundational capabilities that are missing

| Capability | Purpose |
| --- | --- |
| Contract schemas (`contracts/`) | Machine-checkable interfaces for plans, tasks, escalations and verdicts |
| Deterministic toolchain (`plan-lint`, `factory-doctor`, `factory-verify`, `factory-scope-check`) | Same checks for agents, developers and CI |
| Policy engine with captured host fixtures | Fail-closed edit and execution policy per role |
| Evidence and audit store | Who did what, with which model, under which task, and which checks passed |
| Agent catalog | Discovery, ownership, risk tier, contract version, evaluation status |
| Evaluation harness | Behavioural quality per role and model; release thresholds |
| Release pipeline | Signed tags, provenance attestations, pinned catalogs |

## 6. Governance mechanisms to introduce

Ownership and risk tier per agent; registration before use; contract conformance as an automated gate; evaluation thresholds; protected control plane; binding gates with recorded overrides; release authorisation by tier; incident playbooks with a kill switch (disable or re-pin the plugin); deprecation windows. Details are in [05-agent-governance-framework.md](05-agent-governance-framework.md).

## 7. Automate versus keep under human oversight

| Automate | Keep under human oversight |
| --- | --- |
| Plan structure, gate and skill resolution, parallel-overlap detection | Plan approval before execution (today a prompt instruction; target: recorded approval) |
| Scope verification from `git diff` against task files | Decisions on public interfaces, schemas, migrations and new dependencies (already the architect's call per [architect.agent.md:39](../../com.github.copilot/agents/architect.agent.md#L39); target: human sign-off for R3 and above) |
| Re-running `Verify:` commands and recording evidence | Overrides of a `FIX FIRST` verdict |
| Schema validation of verdicts and packets | Changes to control-plane files |
| Contract conformance and evaluation thresholds | Release authorisation for T1 and for any agent rated R3 or R4 |
| Secret scanning, code scanning, dependency policy | Security exceptions and risk acceptance |
| Drift detection for consumer copies and stamps | Incident severity calls and retirement decisions |

## 8. Dynamic behaviour, before and after

![Dynamic view, current](diagrams/previews/A6-dynamic-current.png)
![Dynamic view, target](diagrams/previews/A7-dynamic-target.png)

In the current flow, four of eight enforcement points are mechanical: two of those fail open (E2, E5) and a third disappears under host auto-approval (E6). The other four are prompt instructions or model judgement. In the target flow every enforcement point is either mechanical and fail-closed, or a recorded human decision.

## 9. Why not a rewrite

The defects sit in about 340 lines of script (`guard-scope.mjs`, `check-article.mjs`) and in the absence of tooling around otherwise sound prompts. The prompt protocols already encode the right behaviour, the boundaries are right, and the tests are fast. Each target capability can be added behind the existing interfaces, one plan at a time, using Builder Factory's own workflow.
