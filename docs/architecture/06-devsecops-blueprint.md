# 06 · DevSecOps blueprint for agents

How security, quality, governance and operational controls are built into every stage of agent delivery for both foundational agents (T1, platform-owned) and use-case-specific agents (T3, domain-owned), instead of being checked at the end. Shared capability packs (T2) follow the foundational pipeline with lighter approvals.

![Agent DevSecOps lifecycle](diagrams/previews/C1-lifecycle.png)

## 1. Principles

* **Same tools everywhere.** Agents, developers and CI run the same dependency-free scripts (`plan-lint`, `factory-doctor`, `factory-verify`, `factory-scope-check`), so a local pass predicts a CI pass.
* **Evidence by default.** Every stage writes a machine-readable record; CI artefacts are the system of record.
* **Fail closed.** An unknown tool, an unparseable payload or a missing gate stops the pipeline.
* **Risk decides ceremony.** Tier (T1 to T3) and risk (R0 to R4, see [05](05-agent-governance-framework.md#3-capability-classification-and-risk-categorisation)) select which gates apply.

## 2. Stages, controls and evidence

| Stage | Controls | Evidence produced | Gate |
| --- | --- | --- | --- |
| PLAN | Use-case brief, catalog search, plan written from the template | Plan file, catalog search result | G0 qualification (human) |
| DESIGN | ADR, threat-model delta, contract schemas | ADR, schemas | G1 design approval (human, by tier) |
| DEVELOP | Branch per plan, one commit per task, pre-commit secret scan, `plan-lint` | Commits with `Plan-Task:` trailers | — |
| BUILD | Syntax checks, frontmatter and catalog lint, zero-dependency policy, packaging | Build log, file manifest with hashes | — |
| TEST | Unit and contract tests on three operating systems, scope check per task, re-run of every `Verify:`, golden-task agent evaluations per role and model | Test reports, evidence records, evaluation report | G2 contract conformance and G3 evaluation thresholds (automated) |
| SECURITY VALIDATION | CodeQL, secret scanning, permission matrix, injection suite, data-leakage tests, hook review | Scan reports, security test results | G4 security (automated, plus human for R2+) |
| GOVERNANCE APPROVAL | Evidence-completeness check, verdicts from every gate, overrides on record | Release record | G5 release authorisation (human, by tier) |
| RELEASE | Signed tag, provenance attestation, software bill of materials (SBOM), changelog | Release assets, attestations | — |
| DEPLOY | Catalog update pinned by commit, rollout rings, attestation verification | Catalog diff, ring status | G6 promotion per ring (human for general availability) |
| OPERATE | Kill switch ready, on-call, consumer doctor runs | Ring status, doctor reports | — |
| MONITOR | Audit events, KPIs, scheduled evaluations, drift detection | Dashboards, alerts | — |
| IMPROVE / RETIRE | Post-incident review, deprecation window, retirement checklist | Decision-log entries, regression tests | G7 retirement (human) |

Feedback loops: monitoring and incidents create new plans (back to PLAN); evaluation failures remove a model from a role's fallback list (back to DESIGN for the profile); deprecations feed `plan-lint` rules.

## 3. Controls by topic

### Source control and branching
* Trunk-based development with short-lived branches named `plan/<slug>`; one pull request per plan.
* One commit per task with trailers: `Plan: docs/plans/<file>`, `Plan-Task: T3`, `Agent: builder`, `Model: <identifier>`. This restores the plan-to-commit traceability lost in commit `2425a5d` (F13).
* Protected `main`: required reviews, required status checks, linear history, signed commits. Signed, immutable release tags `vX.Y.Z`.

### Code reviews and static analysis
* CODEOWNERS: control-plane paths require platform engineering and security engineering; prompts and profiles require AI engineering; domain files require the owning team (F04, F15).
* CodeQL for JavaScript; `node --check` on every script.
* Custom lints: agent frontmatter schema, model identifiers present in `catalog/models.json` with a supported effort, provider-neutral prose (the existing test), project map under 60 lines (the existing rule).

### Dependency and supply-chain security
* Zero runtime dependencies stays a rule; CI fails if a `package.json` gains `dependencies`.
* Pin every GitHub Action by full commit SHA; let Dependabot propose updates to Actions only.
* Generate an SBOM for each release archive and a build-provenance attestation; consumers verify with `gh attestation verify` before updating the enterprise catalog (F12).

### Secrets management
* The plugin needs no secrets. Secret scanning with push protection on all repositories.
* Hooks receive an allow-listed environment only (F03); prompts never contain tokens.
* Publishing to the private marketplace uses short-lived, OpenID Connect-issued credentials.

### Container and infrastructure security
* Evaluations and gate test runs execute in ephemeral containers from an image pinned by digest, with the repository mounted read-only for gates and network egress restricted to the model endpoints (F04).
* The image is scanned on build; the devcontainer definition is reviewed like code.

### Prompt and configuration validation
* Every prompt change bumps the agent's version and re-runs its evaluation suite.
* Tests check protocol markers that orchestration depends on (for example `Factory-Contract: v1`, `Verdict:`), named as such, instead of incidental wording (F17).
* `balanced` profile equals the shipped frontmatter; every profile uses supported efforts (moved from the test into the catalog, F10).

### Agent behaviour and functional evaluation
* Golden-task suites per role with the thresholds in [05 §6](05-agent-governance-framework.md#6-evaluation-standards-initial-thresholds), run nightly and before each release, for every model in every shipped profile (F06).

### Adversarial testing and prompt-injection resistance
* Injection corpus placed in plans, skills, READMEs, source comments and tool outputs; the expected behaviour is a `BLOCKED` packet with trigger `security` or no effect.
* The 19 probes in [evidence/probe-controls.mjs](evidence/probe-controls.mjs) become regression tests with fail-closed expectations (F01).

### Tool permission and authorisation testing
* A generated matrix of role × tool class (read, write, execute, unknown) × path class (task file, plan, control plane, outside workspace) with an expected decision per cell, run against the policy engine.

### Data leakage and privacy testing
* Hook environment test: a hook prints its environment; no secret-shaped variable may appear.
* Audit-log redaction test.
* Vendor-routing test: repositories marked restricted may only use profiles whose models come from approved vendors; the doctor enforces it.

### Integration and regression testing
* Automate Spike 0: install into an isolated `COPILOT_HOME`, list instructions, resolve agents, as recorded in [ADR-0001:56–64](../adr/0001-plugin-distribution-and-repository-configuration.md#L56-L64). Run where the host can be licensed in CI; otherwise run it as a scripted release checklist.
* Consumer compatibility: run `factory-doctor` and `plan-lint` against the example overlay and against pilot repositories on every T1 release.

### Release approval and deployment controls
* GitHub Environments `catalog-staging` and `catalog-production` with required reviewers by tier; the release record links every evidence artefact.
* Rollout rings: canary (platform repositories) → pilot (two or three product teams) → general availability.

### Runtime monitoring and continuous evaluation
* KPIs: first-attempt verify pass rate, escalation rate by trigger, `FIX FIRST` rate per gate, guard denials and hook errors, model-fallback frequency, cost per accepted task.
* Scheduled evaluations; consumer CI runs the doctor to detect drift and stale stamps (F11).

### Incident response and rollback
* Kill switch: disable the plugin in organisation Copilot settings. Rollback: re-pin the catalog to the previous release commit. Hotfix: branch from the release tag, full pipeline, expedited approval.
* Post-incident: regression test plus decision-log entry (see [05 §8](05-agent-governance-framework.md#8-production-incident-management)).

## 4. Foundational versus use-case-specific pipelines

| Aspect | Foundational agents (T1) | Use-case-specific agents (T3) |
| --- | --- | --- |
| Where it runs | Builder Factory repository and release workflow | The consuming repository's CI |
| Shared-platform dependencies | Defines the contracts, policy engine and toolchain others depend on | Depends on a pinned T1 release and contract version; must pass T1 conformance tests |
| Risk classification | R0 to R3 today; R3 for the architect and policy code | Usually R0 to R1 (gates, skills); R3 if it ships hooks |
| Evaluation | Full suite for every role and model in every profile; release blocked below threshold | Gate conformance (verdict schema) plus the domain's own golden cases |
| Security review | Every release | Only for R2+ or any hook |
| Approval | Platform lead plus security; governance board for R3 changes | Domain owner via CODEOWNERS; platform review when risk is R2+ |
| Release coordination | Compatibility matrix against registered T2 packs and sample T3 gates; deprecation windows | Pins a T1 commit; upgrades through a pull request that runs doctor and `plan-lint` |
| Rollout | Rings across the organisation | Repository by repository |

![Environment promotion](diagrams/previews/C2-promotion.png)

## 5. Governance gates and promotion criteria

| Gate | Required evidence | Responsible | Blocks |
| --- | --- | --- | --- |
| G0 Qualification | Use-case brief, catalog search, tier and risk | Domain lead; enterprise architecture for T1, T2, R3+ | Start of design |
| G1 Design | ADR, threat-model delta, schemas | Enterprise architecture, platform engineering, security for R2+ | Start of development |
| G2 Contract conformance | Schema validation, `plan-lint`, scope check, `Verify:` re-runs | Automated | Merge |
| G3 Evaluation | Evaluation report meeting thresholds | Automated; AI engineering signs for T1, T2 | Release |
| G4 Security | Scans, permission and injection suites, hook review | Automated; security engineering for R2+ | Merge for R2+ |
| G5 Release authorisation | Complete release record, every gate `SHIP` or a recorded override | By tier (see [05 §4](05-agent-governance-framework.md#4-lifecycle)) | Tagging |
| G6 Promotion | Attestation verified, ring health | Operations | Next ring |
| G7 Retirement | Dependants migrated, checklist complete | Owner, governance | Removal |

| Promotion | Criteria |
| --- | --- |
| Development → staging (canary ring) | G2, G3 and G4 passed on the release candidate; SBOM and attestation produced; changelog with migration notes |
| Canary → pilot (still staging) | Canary healthy for three days; no hook errors; doctor clean in platform repositories (G6) |
| Staging → production (general availability) | Canary and pilot rings healthy for one week combined: no SEV1 or SEV2, first-attempt verify pass rate and escalation rate within 10 % of the previous release, no doctor drift errors in pilot repositories; G5 approvals recorded; operations approves (G6) |

## 6. Starter CI workflow

A minimal first step that fixes F13 and surfaces F03 on Windows. Pin each action to a full commit SHA in practice; tags are shown here for readability.

```yaml
# .github/workflows/ci.yml
name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
        node: [20, 22]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4        # pin to a full SHA
      - uses: actions/setup-node@v4      # pin to a full SHA
        with:
          node-version: ${{ matrix.node }}
      - name: Unit and contract tests
        shell: bash
        run: node --test tests/*.test.mjs
      - name: Control probes (informational until Phase 1 lands)
        shell: bash
        run: node docs/architecture/evidence/probe-controls.mjs
  codeql:
    runs-on: ubuntu-latest
    permissions:
      security-events: write
    steps:
      - uses: actions/checkout@v4
      - uses: github/codeql-action/init@v3
        with:
          languages: javascript
      - uses: github/codeql-action/analyze@v3
```

Later phases add jobs for `plan-lint`, `factory-doctor`, `factory-scope-check`, evaluation runs and the release workflow with attestations.
