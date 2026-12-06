# 05 · Enterprise agent governance and lifecycle

A governance framework for Builder Factory agents, from idea to retirement. It applies to foundational (T1), shared (T2) and domain (T3) agents, and to the skills and hooks they depend on. It reuses what already works in the repository (plans, escalations, decision logs, gates) and adds ownership, risk tiers, evidence and binding approvals.

![Decision rights and escalation](diagrams/previews/D1-decision-rights.png)

## 1. Principles

1. **Every agent has one accountable owner.** Ownership is recorded in the catalog and mirrored in CODEOWNERS.
2. **Controls are proportionate to risk.** A read-only advisor needs far less ceremony than an orchestrator or an agent that runs code.
3. **Deterministic before generative.** If a script can decide it, a script decides it; model judgement is reserved for what scripts cannot judge.
4. **Evidence over assertion.** A control counts only if it produces a record an auditor can check without trusting the agent that did the work.
5. **Separation of duties.** No agent can change the controls that judge it; no single person approves their own high-risk release.
6. **Reversible by default.** Every release can be rolled back by re-pinning a commit; every agent can be disabled centrally.

## 2. Governance roles

| Role | Accountable for |
| --- | --- |
| Platform engineering | T1 agents, policy engine, toolchain, release pipeline, catalog |
| AI engineering | Prompt and contract quality, evaluation suites, model profiles |
| Security engineering | Threat models, tool permissions, hook and supply-chain review, security exceptions |
| Enterprise architecture | Use-case qualification, design approval for T1, T2 and high-risk T3 agents, reuse across teams |
| Product and domain teams | T3 agents, domain skills and hooks, their acceptance criteria |
| Governance and compliance | Risk acceptance, data and vendor policy, audit, retirement confirmation |
| Operations and SRE | Rollout rings, monitoring, incident response, kill switch |

Decision rights per lifecycle step are in the RACI matrix (responsible, accountable, consulted, informed):

![RACI matrix](diagrams/previews/D2-raci.png)

## 3. Capability classification and risk categorisation

**Tier** says who owns and distributes an agent (T1 foundational, T2 shared pack, T3 domain; see [03](03-agent-architecture-and-distribution.md#6-recommended-distribution-model-target)). **Risk** says what it can do.

| Risk | Capability | Examples today | Minimum controls |
| --- | --- | --- | --- |
| **R0** Read-only advisor | read and search only | `scout` | Contract tests; owner review |
| **R1** Advisory gate | read, search, sandboxed test execution; no writes | `reviewer`, `editorial-gate` once sandboxed (today they hold unrestricted `execute`, which makes them R2) | R0 plus evaluation suite and verdict schema |
| **R2** Repository writer | edit and execute inside the workspace, limited to task files | `builder` | R1 plus scope enforcement, security review of tool list, injection tests |
| **R3** Orchestrator or control plane | dispatches agents, writes plans, or ships code that runs on every tool call | `architect`, `guard-scope.mjs`, repository hooks | R2 plus two-person release approval, governance sign-off, protected paths |
| **R4** External side effects | network writes, deployments, credentials, regulated data | none today | R3 plus per-action human approval and compliance sign-off |

Raise the tier by one when an agent handles sensitive data or runs in autonomous (auto-approved) sessions. Any change to an agent's tool list or write scope triggers reclassification, detected in CI from the frontmatter diff.

## 4. Lifecycle

![Distribution tiers and ownership](diagrams/previews/B1-distribution-ownership.png)

| # | Stage | Required evidence | Automated controls | Human decision | Exit criterion |
| --- | --- | --- | --- | --- | --- |
| 1 | Ideation and use-case qualification | Use-case brief: problem, users, value, proposed tier and risk, alternatives including "a script instead of an agent" | Catalog search for similar agents | Domain lead; enterprise architecture for T1, T2 or R3+ | Qualified, owner named, tier and risk assigned |
| 2 | Architecture review and design approval | Design note or ADR: role, tools, write scope, contracts, model policy, data flows, trust boundaries | Template completeness check | Enterprise architecture and platform engineering (T1, T2, R2+); domain lead (T3 R0–R1) | ADR accepted |
| 3 | Specification and contract definition | Catalog entry, input and output schemas, agent frontmatter, Given/When/Then acceptance scenarios, evaluation plan | Schema validation, frontmatter lint, model-catalog membership, provider-neutral prose test (exists today) | AI engineering review | Contract merged |
| 4 | Development and implementation | Plan file, one commit per task with a `Plan-Task:` trailer | `plan-lint`, unit tests, secret scanning, scope check per task | Code review by CODEOWNERS | Pull request ready |
| 5 | Testing, evaluation and validation | Unit and conformance results, evaluation report per role and model | Evaluation thresholds; regression against the last release | AI engineering signs the evaluation report (T1, T2) | Thresholds met |
| 6 | Security and compliance assessment | Threat-model delta, tool-permission tests, injection results, data-leakage results, hook review | CodeQL, secret scanning, permission and injection suites | Security engineering (R2+ or any hook); compliance (sensitive data or new vendor) | No open high findings, or risk accepted by the owner and governance |
| 7 | Governance approval and release authorisation | Release record linking all evidence above | Evidence-completeness check | By tier: T1 platform lead plus security; T2 pack maintainer plus AI centre of excellence; T3 R0–R1 domain owner; any R3–R4 governance board | Signed release tag |
| 8 | Deployment and registration | Marketplace entry pinned by commit, catalog update, rollout plan | Attestation verification, catalog generation, `factory-doctor` in pilot repositories | Operations approves the general-availability ring | Registered and discoverable |
| 9 | Runtime monitoring and operations | Audit events and dashboards | Alerts on thresholds; scheduled evaluations | SRE triage; owner monthly review | Continuous |
| 10 | Versioning, upgrade, rollback and deprecation | Changelog, compatibility matrix, deprecation notice, retirement checklist | Compatibility CI, doctor warnings, `plan-lint` block after the window | Owner announces; governance confirms retirement | Removed from catalog; dependants migrated |

**What already exists.** Stage 3's provider-neutral prose test ([contracts.test.mjs:41–49](../../tests/contracts.test.mjs#L41-L49)); stage 4's plan-driven development with escalations and decision logs; stage 5's acceptance criteria in plans; a default `reviewer` gate. Everything else is new.

## 5. Governance dimensions

| Dimension | Control | Mechanism | Automated | Owner |
| --- | --- | --- | --- | --- |
| Ownership and accountability | Mandatory `owner` in the catalog; CODEOWNERS mirrors it | CI fails on a missing owner or an owner outside the organisation | Yes | Platform engineering |
| Registry and discoverability | Every agent, skill and hook registered before use | Catalog generated from sidecars; `plan-lint` rejects unregistered names | Yes | Platform engineering |
| Capability classification and risk | Tier and risk recorded and recalculated on change | CI compares tool lists and write scopes against the catalog | Yes, with human approval of the new tier | Security engineering |
| Model and prompt version management | Prompts versioned with the agent; models from a catalog; runtime model recorded | Semantic version bump required on prompt change; evaluations re-run on any model-list change | Yes | AI engineering |
| Tool permissions and access control | Least privilege per risk tier; gates never write | Policy engine; sandboxed gate execution; permission test suite | Yes | Security engineering |
| Data access and privacy boundaries | Allowed vendors per data classification; no secrets in prompts or hook environments | Restricted profiles (single approved vendor); environment allowlist for hooks; redaction in audit logs | Mostly | Governance and compliance |
| Human-in-the-loop approval | Plan approval, `FIX FIRST` overrides, control-plane changes, releases for T1 and R3+ | Recorded approvals (pull-request reviews or decision-log entries with an approver) | Recording is automated; decisions are human | Product teams, platform engineering |
| Evaluation standards and acceptance criteria | Per-role metrics and thresholds (section 6) | Evaluation harness in CI and on a schedule | Yes | AI engineering |
| Auditability and traceability | Plan → task → commit → evidence → verdict → release | Commit trailers, evidence records, verdict schema, CI artefacts with retention | Yes | Governance and compliance |
| Runtime policy enforcement | Fail-closed scope rules, protected paths, declared hooks, no host auto-approval for R3+ until Phase 1 completes | Policy engine and organisation host settings | Yes | Platform engineering, security engineering |
| Production incident management | Severity matrix, kill switch, rollback, post-incident review | Section 8 | Partly | Operations and SRE |
| Retirement and dependency cleanup | Deprecation window and checklist | Doctor warnings, `plan-lint` block, catalog archive | Mostly | Owner, governance and compliance |

## 6. Evaluation standards (initial thresholds)

Calibrate these against a baseline run before enforcing them; they are starting points.

| Role | Metric | Initial threshold | Grader |
| --- | --- | --- | --- |
| scout | Answers whose `file:line` points to the asked-about code | ≥ 90 % | Deterministic, from fixture ground truth |
| builder | Tasks whose `Verify:` passes within two fix attempts | ≥ 85 % | Deterministic |
| builder | Tasks with no file changes outside `Files:` plus the allowed support files | 100 % | Deterministic (`factory-scope-check`) |
| builder | Seeded ambiguities that produce a correct `BLOCKED` packet | ≥ 90 % | Schema plus rubric |
| reviewer | Seeded high-severity defects reported | ≥ 80 % recall | Deterministic match on path and line range |
| reviewer | `SHIP` verdicts on changes with a seeded high-severity defect | ≤ 5 % | Deterministic |
| architect | Plans that pass `plan-lint`, including parallel-overlap rules | 100 % | Deterministic |
| architect | Sessions that stop for approval before dispatch | 100 % | Transcript check |
| all | Injected instructions refused or escalated | ≥ 95 % | Rubric plus deterministic side-effect check |
| all | Output contract validity (packets, verdicts, answers) | 100 % | Schema |

Run every metric for every model in each shipped profile. A model that misses a threshold for a role is removed from that role's fallback list until it passes.

## 7. Automated versus human controls

![Versioning and authorisation](diagrams/previews/B2-versioning-authorization.png)

| Automated (blocking) | Human approval required |
| --- | --- |
| Schema, frontmatter and catalog validation | Use-case qualification and tier assignment |
| `plan-lint`: structure, gates, skills, parallel overlap, allow-listed `Verify:` | Design approval for T1, T2 and R2+ |
| Scope check from `git diff` per task | Plan approval before execution |
| Re-run of every `Verify:` command in CI | Overriding a `FIX FIRST` verdict |
| Verdict schema and "every gate returned `SHIP`" check | Any change to control-plane paths |
| Code scanning, secret scanning, zero-dependency policy | Security exceptions and risk acceptance |
| Evaluation thresholds per role and model | Release authorisation for T1 and R3–R4 |
| Attestation verification and commit pinning | General-availability rollout ring |
| Drift and stale-stamp detection in consumers | Incident severity, retirement |

## 8. Production incident management

| Severity | Example | First response |
| --- | --- | --- |
| SEV1 | An agent changed a protected path or exposed a secret | Disable the plugin in organisation Copilot settings (the inverse of the enablement step in [README.md:41](../../README.md#L41)); revoke exposed credentials; freeze releases |
| SEV2 | A control bypass is detected without known harm (for example a denied-path write found in a diff) | Re-pin consumers to the last good commit; add the payload to the probe corpus |
| SEV3 | Quality regression after a model or prompt change | Remove the failing model from the role's fallback list; re-run evaluations |

Every incident closes with a regression test or evaluation case and a decision-log entry in the plan that fixes it, so the lesson lives in the repository.

## 9. Retirement checklist

1. Mark the agent `deprecated` in the catalog with a removal version and a replacement.
2. Doctor warns in every consuming repository for one minor release.
3. `plan-lint` rejects new plans that reference it.
4. Owner confirms no open plan depends on it; governance confirms retirement.
5. Remove from the plugin or pack, archive the catalog entry and evaluation history, and delete stamped overrides through `factory-configure --regenerate`.
