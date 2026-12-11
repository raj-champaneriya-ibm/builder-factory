# docs(docs): add enterprise architecture review

This PR added an evidence-led enterprise architecture review for Builder Factory. It documented the verified current architecture, proposed target controls, ownership and lifecycle governance, DevSecOps gates, and a phased stabilization roadmap. It also included editable diagrams, rendered previews, reproducible probes, and a plan for addressing the findings.

## Changes

### Architecture and engineering assessment

- Added the **executive assessment** and engineering critique covering architecture health, 19 identified findings, supporting evidence, risks, strengths, and prioritized recommendations.
- Added C4-oriented current and target views for agent roles, interfaces, orchestration, trust boundaries, repository extension points, and the proposed T1/T2/T3 distribution model.
- Added current-versus-target analysis for contracts, enforcement, verification, model governance, distribution, quality engineering, observability, and prompt-injection defense.

### Governance and delivery framework

- Added agent ownership, risk classification, lifecycle, evaluation, approval, incident, and retirement guidance in the governance framework.
- Added a DevSecOps blueprint with source controls, evidence, gates G0 through G7, security validation, promotion criteria, rollback, monitoring, and a starter CI workflow.
- Added a five-phase transformation roadmap and a detailed Phase 1 stabilization plan.

### Diagrams and evidence

- Added four editable Draw.io sources and 13 rendered PNG previews for architecture, governance, lifecycle, promotion, decision-rights, and RACI views.
- Added a Node.js evidence harness and captured results for 19 guard and repository-hook probes.
- Added an architecture index that connected the documents, source diagrams, previews, evidence, and reproduction commands.

## Related Issues

None

## Notes

- This PR documented current gaps and proposed controls. It did not implement the target-state enforcement or governance mechanisms.
- The probe results demonstrated existing fail-open behavior and should be interpreted as evidence for follow-up stabilization work.
- Target-only paths named in diagrams and the Phase 1 plan represented future deliverables, not missing inputs for this change.

## Verification

- `node --test tests/*.test.mjs` passed with 39 tests and 0 failures.
- `node docs/architecture/evidence/probe-controls.mjs` completed all 19 informational probes and reproduced the captured evidence.
- Patch application and reverse-application checks passed.
- The secret-scanning commit hook reported no secrets.
