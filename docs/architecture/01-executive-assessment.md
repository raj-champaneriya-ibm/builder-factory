# 01 · Executive architecture assessment

**Repository:** `raj-champaneriya-ibm/builder-factory` at commit `21632f3` (2026-12-06)
**Scope:** 40 files, 2,349 lines: four agent prompts, three skills, one 210-line policy script, six test files, one worked example.
**Question answered:** Is the codebase well engineered, and can its agent architecture evolve into a secure, governed, maintainable and scalable enterprise AI platform?

## Bottom line

Builder Factory is a well-designed, deliberately small package. It splits software delivery across four AI agents (an *architect* that plans, a *scout* that reads code, a *builder* that implements one task, and a *reviewer* that checks the result) and distributes them as a GitHub Copilot plugin, while each consuming repository keeps its own instructions, plans, gates, skills and checks under version control.

The architecture can grow into an enterprise platform **without a rewrite**. The role design, the plan-as-contract protocol and the plugin-versus-repository boundary are the right foundations. What is missing is the layer that turns good intentions into enforced, evidenced controls. Today most guarantees are written as prompt instructions; the plugin's one mechanical control, the scope guard, fails open on any input it does not recognise; and there is no CI, evaluation, audit trail or release integrity.

The gap is concentrated, not spread. In our estimate, most of the target can be reached by hardening one script, adding a small deterministic toolchain (plan lint, doctor, verify, scope check), and wrapping the existing prompt contracts in schemas, evidence and evaluations.

## What the system is (C4 level 1)

![System context](diagrams/previews/A1-context.png)

*C4 is a four-level way of describing software: context, containers, components and dynamic behaviour. This pack uses it throughout; see [03-agent-architecture-and-distribution.md](03-agent-architecture-and-distribution.md) for levels 2 to 4.*

The plugin runs inside the developer's Copilot host (Visual Studio Code or Copilot CLI). The host loads the agents, routes each agent to the first available model in its fallback list across four model vendors, executes tools and calls the plugin's pre-edit hook. All state lives in the consuming repository as files.

## Architectural health scorecard

Scale: 1 absent, 2 initial, 3 defined, 4 managed, 5 optimised.

| Dimension | Score | Why |
| --- | --- | --- |
| Architecture and modularity | 4 | Clear roles, least-privilege tool lists, clean plugin and consumer split proven by an isolated example |
| Code quality and maintainability | 3 | Small and readable; contracts duplicated in several hand-kept copies that have already drifted (F10) |
| Security and policy enforcement | 2 | Guard fails open (F01), relies on inputs nothing supplies (F02), runs repository code on every edit (F03), controls are agent-editable (F04) |
| Governance and auditability | 2 | Excellent escalation and decision protocols, but evidence is self-reported and gate verdicts are advisory (F05) |
| Testing and quality engineering | 2 | 39 fast tests, but they check text and configuration rather than behaviour; no CI (F06, F13, F17) |
| Distribution and versioning | 3 | Agent Plugins packaging and a versioned plan contract; no releases, unpinned sources, unchecked consumer copies (F11, F12) |
| AI evaluation and model governance | 2 | Provider-neutral prompts and fallback lists exist; no evaluation and no record of which model ran (F06) |
| Observability and operations | 1 | No logs, metrics or audit events (F14) |

## Key risks

1. **The documented edit boundary is not enforced in general (F01, F02).** The guard blocks the payload shapes used in its tests. Unknown tools, shell commands, move operations, other argument names, malformed input and missing agent identity all pass. The parallel-builder rule depends on fields that no code supplies. In 16 of 19 probes the guard did not deny what the policy intends to deny; the three that behaved are control cases that mirror the existing tests.
2. **Repository files become code on the developer's machine (F03).** Every proposed edit runs all executable scripts in the repository's hooks folder, with the developer's environment variables and no time limit. The same hooks silently never run on Windows or from a subdirectory.
3. **Agents can disable their own checks (F04).** The builder can edit or un-execute the hooks and gates that judge its work; the reviewer, described as read-only, can run arbitrary commands.
4. **Completion and approval are taken on trust (F05).** The architect accepts the builder's own report that tests passed, and decides which gate findings to act on. Nothing records evidence that an auditor could check.
5. **Quality is unmeasured when models change (F06).** A provider block silently moves a role to another vendor's model; no evaluation shows it still performs, and no record shows which model produced a change.

None of these blocks the author's current pilot. All of them block enterprise rollout, and F01 to F05 become critical once sessions run with host auto-approval.

## Strengths to keep

* **Role separation with least privilege.** The scout is read-only, the architect cannot run commands, and the builder escalates instead of guessing through eight explicit triggers.
* **Plan as contract.** Given/When/Then acceptance criteria, a single writer, and a decision log that links each decision to the escalation it resolves.
* **Distribution boundary.** Shared mechanics live in the plugin; domain judgement (gates, skills, hooks) stays in each repository, and an example proves extension without editing core files.
* **Zero runtime dependencies** and provider-neutral prompts.

## Strategic recommendations

1. **Make controls fail closed and host-independent.** Restricted roles deny unknown tools and unparseable input; task scope is verified after the fact from `git diff`, not inferred from hook payloads (F01, F02).
2. **Protect the control plane.** Agents cannot write to gates, hooks, skills, instructions or settings without a plan entry and human review; review agents run read-only (F04).
3. **Replace prompt-only checks with a deterministic toolchain.** `plan-lint`, `factory-doctor`, `factory-verify` and `factory-scope-check` as dependency-free Node scripts that agents, developers and CI all run (F07, F08).
4. **Make evidence and verdicts machine-readable and binding.** CI re-runs verification and blocks merges on unresolved `FIX FIRST` verdicts unless a named human records an override (F05).
5. **Introduce an agent catalog with ownership and risk tiers.** Three tiers: platform-owned foundational agents, shared capability packs, and domain-owned agents, each with an owner, a contract version and an evaluation status (see [03](03-agent-architecture-and-distribution.md) and [05](05-agent-governance-framework.md)).
6. **Evaluate every role on every model it can fall back to,** and record the runtime model (F06).
7. **Release like a supply-chain component:** tagged, signed, attested, pinned by commit in enterprise catalogs (F12).

## Roadmap at a glance

| Phase | Outcome | Indicative duration |
| --- | --- | --- |
| 1 Stabilize | Documented controls actually hold; CI on three operating systems | 2 weeks |
| 2 Standardize | Contracts as schemas; deterministic toolchain; one source of truth | 3 to 4 weeks |
| 3 Govern | Agent catalog, risk tiers, binding gates, evidence and audit trail | 4 weeks |
| 4 Automate | DevSecOps pipeline, evaluation harness, signed releases | 4 to 6 weeks |
| 5 Scale | Capability packs, worktree parallelism, telemetry, multi-team rollout | ongoing |

Durations assume one to two engineers familiar with the repository. Details, dependencies and measurable exit criteria are in [07-transformation-roadmap.md](07-transformation-roadmap.md); a ready-to-run Phase 1 plan in the repository's own format is in [phase-1-stabilize.plan.md](phase-1-stabilize.plan.md).

## Decisions requested

1. Approve Phase 1 as a prerequisite for any use beyond the author's own repositories.
2. Decide whether orchestrated sessions may run with host auto-approval before Phase 1 is complete (recommendation: no).
3. Name owners for the three agent tiers: platform engineering for foundational agents, an AI centre of excellence for shared packs, product teams for domain agents.
4. Fund the evaluation harness in Phase 4; it is the only way to make model-routing and cost decisions on evidence.
