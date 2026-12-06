# 07 · Prioritised transformation roadmap

Five phases take Builder Factory from a well-designed pilot to a governed enterprise platform. Each phase is shippable on its own, and each is small enough to run through Builder Factory's own plan, build and review workflow. Durations assume one to two engineers who know the repository; they are estimates, not commitments.

## Timeline

| Phase | Weeks (indicative) | Theme | Findings closed |
| --- | --- | --- | --- |
| 1 Stabilize | 1–2 | Make documented controls hold | F01, F03 (part), F04, F08, F12, F13, F17, F19; interim for F02, F09 |
| 2 Standardize | 3–6 | One source of truth; deterministic toolchain | F05 (part), F07, F10, F11, F16, F18 |
| 3 Govern | 7–10 | Catalog, risk tiers, binding gates, evidence, audit | F03 (rest), F05, F14, F15 (part) |
| 4 Automate | 11–16 | DevSecOps pipeline, evaluation harness, signed releases | F06, F12 (rest), F15 |
| 5 Scale | 17 onwards | Isolation, capability packs, telemetry, rollout | F02 (rest), F09 |

## Phase 1 · Stabilize

**Goal.** Close the gap between what the documentation promises and what the code enforces, without changing the architecture.

| Deliverable | Detail | Findings |
| --- | --- | --- |
| Host payload fixtures | Captured `preToolUse` payloads for edit, create, patch, shell and read tools in each supported host version, including whether the agent name is present | F01, F02 |
| Fail-closed guard for restricted roles | Tool-class table instead of a regex; parse and URI errors deny; all patch directives parsed; probes P04 to P11 become tests | F01 |
| Control-plane protection | Agent writes to gates, hooks, skills, instructions, settings and the plan template denied unless a human starts the session in maintainer mode; `reviewer` and `*-gate` agents cannot use write tools | F04 |
| Bounded, cross-platform hooks | Opt-in hook manifest replaces the executable bit (with a deprecation fallback); per-hook timeout; environment allowlist; repository-root resolution; distinct `hook-error` and `policy-deny` reasons | F03 |
| Prompt fixes | Unresolved gate or skill is `BLOCKED`; "never skip a listed gate"; one builder at a time until worktree isolation exists | F02, F08, F09, F19 |
| CI and ownership | Matrix of Linux, macOS and Windows with Node 20 and 22; CodeQL; CODEOWNERS; Node version declared; tests path-independent | F13, F17 |
| Release hygiene | Tag `v1.1.0`; `CHANGELOG.md`; pinned `enterprise/marketplace.example.json`; README states which controls are advisory | F12 |

**Dependencies.** None. The fixture capture needs a developer with both hosts installed.

**Expected outcome.** The edit boundary and hook checks behave the same on every platform and for every known tool shape; regressions are caught before merge.

**Success criteria.**
* All 19 probes produce the intended decision, asserted by tests in CI.
* CI green on all six matrix cells, including the hook-chaining test on Windows.
* Zero control-plane paths writable by any agent in the permission tests.
* `v1.1.0` tagged and the pinned enterprise example published.

A ready-to-run plan for this phase, in the repository's own format, is in [phase-1-stabilize.plan.md](phase-1-stabilize.plan.md). Copy it to `docs/plans/` and ask the `architect` to review it.

## Phase 2 · Standardize

**Goal.** One source of truth for every contract, and deterministic tools that agents, developers and CI share.

| Deliverable | Detail | Findings |
| --- | --- | --- |
| Contract schemas | `contracts/` with JSON Schemas for plan header, task block, `DONE` packet, escalation packet, verdict and catalog entry; separators normalised | F10 |
| Deterministic toolchain | `plan-lint`, `factory-doctor`, `factory-verify`, `factory-scope-check` as dependency-free Node scripts with JSON output; skills become thin wrappers | F05, F07, F08 |
| Model catalog | `catalog/models.json` with vendor and supported efforts; profiles and frontmatter tested against it | F06, F10 |
| Hook SDK | `scripts/lib/hook-payload.mjs` exported for repository hooks; the example hook uses it and handles `edits[]` and fenced code | F10, F18 |
| Guard refactor | Pure modules with policy as data (`policy.json`) | F16 |
| Machine-readable verdicts | Gates end with a fenced JSON verdict block | F05 |
| Drift checks | Doctor compares consumer copies with bundled templates and the override stamp with the installed version | F11 |

**Dependencies.** Phase 1 fixtures and CI.

**Expected outcome.** Contracts change in one place; audits are reproducible and free to run.

**Success criteria.**
* Every plan in the repository and the example passes `plan-lint` in CI.
* `factory-doctor` gives identical results on three operating systems in under one second.
* A single-source check finds no duplicated contract definitions.
* Every gate output in the example validates against the verdict schema.

## Phase 3 · Govern

**Goal.** Ownership, risk tiers, binding approvals and an audit trail.

| Deliverable | Detail | Findings |
| --- | --- | --- |
| Agent catalog | Sidecar entries with owner, tier, risk, contract version, evaluation status; CODEOWNERS generated from it | — |
| Risk tiers R0 to R4 | Recorded per agent; CI requires re-approval when tools or write scope change | — |
| Binding gates and evidence | CI re-runs `Verify:` per task, stores evidence records, requires `SHIP` from every gate or a recorded human override; `Plan-Task:` trailers enforced | F05, F13 |
| Audit events | JSON Lines events for guard decisions, hook errors, verdicts and runtime model | F14 |
| Hook integrity | SHA-256 per hook in the manifest; manifest protected by CODEOWNERS | F03 |
| Command allowlist | `plan-lint` accepts only `Verify:` commands declared in the project map | F15 |
| Governance runbook | Lifecycle, approvals by tier, incident playbook, kill-switch drill ([05](05-agent-governance-framework.md)) | — |

**Dependencies.** Phase 2 schemas and toolchain.

**Expected outcome.** Every change is attributable to an agent, model, task and set of checks; approvals are on record.

**Success criteria.**
* 100 % of agents catalogued with an owner and a risk tier; CI fails otherwise.
* 100 % of merged plan tasks have evidence records and trailers.
* Zero merges with an unresolved `FIX FIRST` verdict and no override record.
* Kill-switch drill completed: plugin disabled and re-enabled, and a rollback by re-pinning done in under 30 minutes.

## Phase 4 · Automate

**Goal.** Integrated DevSecOps and continuous agent evaluation ([06](06-devsecops-blueprint.md)).

| Deliverable | Detail | Findings |
| --- | --- | --- |
| Evaluation harness | Golden tasks per role; nightly and pre-release; every role and model in every shipped profile; thresholds enforced; failing models leave the fallback list | F06 |
| Security suites | Injection corpus, permission matrix, data-leakage tests; gates execute in read-only containers | F04, F15 |
| Release pipeline | Signed tags, SBOM, provenance attestations, staging and production catalogs with required reviewers, rollout rings | F12 |
| Host smoke tests | Automated Spike 0 where the host can be licensed in CI; scripted checklist otherwise | — |

**Dependencies.** Phase 3 catalog and evidence; an environment that can run the hosts non-interactively.

**Expected outcome.** Releases carry their own proof of quality and provenance.

**Success criteria.**
* Evaluation results exist for 100 % of role and model combinations in shipped profiles; every release links its report.
* Injection resistance at or above 95 %; permission matrix at 100 %.
* 100 % of releases attested, and consumers verify attestations before updating the catalog.
* Merge to canary in under one working day.

## Phase 5 · Scale

**Goal.** Throughput, reuse and adoption across teams.

| Deliverable | Detail | Findings |
| --- | --- | --- |
| Isolated parallelism | One `git worktree` per builder, sequential merge with scope check; parallel batches re-enabled | F02, F09 |
| Shared capability packs | First two T2 packs (for example a security gate and a documentation gate) with conformance tests and a promotion process | — |
| Telemetry | Dashboards for first-attempt verify pass rate, escalations, denials, fallbacks, gate outcomes, cost per accepted task | F14 |
| Multi-team rollout | Onboarding kit, office hours, maturity tracking per consuming repository | — |

**Dependencies.** Phases 3 and 4.

**Success criteria (targets to confirm with a baseline).**
* Parallel batches cut wall-clock time on a benchmark plan by at least 30 % with zero scope violations.
* At least two T2 packs adopted by three or more teams each.
* At least ten consuming repositories on pinned releases with `factory-doctor` reporting READY.
* KPIs reviewed monthly by platform engineering and AI engineering.

## Roadmap risks and assumptions

| Item | Type | Mitigation |
| --- | --- | --- |
| Hosts may not expose the agent name in `preToolUse` payloads | Assumption to verify in Phase 1 | Fail closed for restricted sessions or require a maintainer-launched session; ask the host vendor for the field |
| Hosts may not run non-interactively in CI | Assumption | Run evaluations on a dedicated runner with a licensed host; keep deterministic graders host-independent |
| Model identifiers and capabilities change quickly | Risk | Model catalog plus scheduled evaluations; profiles updated through plans |
| Small team capacity | Risk | Phases are independent; Phase 1 alone removes the highest risks |
| Tighter controls slow developers | Risk | Maintainer mode for control-plane work; measure first-attempt verify pass rate before and after |

![Agent DevSecOps lifecycle](diagrams/previews/C1-lifecycle.png)
