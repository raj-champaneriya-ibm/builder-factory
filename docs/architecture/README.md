# Architecture review pack

A principal-engineering review of Builder Factory at commit `21632f3` (2026-12-06): architecture, code quality, agent governance and DevSecOps, with current-state and target-state diagrams and a phased roadmap.

Facts in this pack are verified against the repository and cite files and lines. Proposals are labelled as target state. Where a statement depends on host behaviour that the repository cannot show, it is marked as an assumption or a risk.

## Start here

| If you are | Read | Then look at |
| --- | --- | --- |
| CTO or technology leader | [01 Executive assessment](01-executive-assessment.md) | [07 Roadmap](07-transformation-roadmap.md) timeline; diagrams A1 and A3 |
| Enterprise or solution architect | [01](01-executive-assessment.md), [03 Agent architecture](03-agent-architecture-and-distribution.md), [04 Current vs target](04-current-vs-target.md) | Diagrams A1 to A7, B1, B2 |
| Security or DevSecOps architect | [02 Critique](02-engineering-critique.md) F01 to F05, F12, F15; [06 DevSecOps blueprint](06-devsecops-blueprint.md) | Diagrams A6, A7, C1, C2 |
| AI or agent engineer | [03](03-agent-architecture-and-distribution.md), [05 Governance](05-agent-governance-framework.md) §3 and §6, [02](02-engineering-critique.md) | Diagrams A4, A5, B1 |
| Engineering lead or principal engineer | [02](02-engineering-critique.md), [07](07-transformation-roadmap.md), [Phase 1 plan](phase-1-stabilize.plan.md) | [Evidence probes](evidence/probe-controls.mjs) |

The documents follow a C4-inspired order: system context first, then containers, components and dynamic behaviour, then governance, security and operations.

## Artifacts

| File | Purpose |
| --- | --- |
| [01-executive-assessment.md](01-executive-assessment.md) | Bottom line, health scorecard, key risks, strategic recommendations, decisions requested |
| [02-engineering-critique.md](02-engineering-critique.md) | 19 findings (F01 to F19), each with observation, evidence, impact, risk, recommendation, implementation approach, priority and effort; strengths to keep; immediate versus longer-term actions |
| [03-agent-architecture-and-distribution.md](03-agent-architecture-and-distribution.md) | How agents are built, distributed, orchestrated and consumed today (C4 levels 2 to 4); assessment of the foundational and use-case-specific split; recommended three-tier distribution model |
| [04-current-vs-target.md](04-current-vs-target.md) | Side-by-side comparison: keep, refactor, redesign, add; automation versus human oversight |
| [05-agent-governance-framework.md](05-agent-governance-framework.md) | Lifecycle from ideation to retirement, risk tiers R0 to R4, governance dimensions, evaluation thresholds, incident management |
| [06-devsecops-blueprint.md](06-devsecops-blueprint.md) | Pipeline stages, controls by topic, foundational versus use-case-specific pipelines, gates G0 to G7, promotion criteria, starter CI workflow |
| [07-transformation-roadmap.md](07-transformation-roadmap.md) | Five phases with deliverables, dependencies, outcomes and measurable success criteria |
| [phase-1-stabilize.plan.md](phase-1-stabilize.plan.md) | Phase 1 written as a `Factory-Contract: v1` plan, ready for the architect agent; copy it to `docs/plans/` before use |
| [evidence/probe-controls.mjs](evidence/probe-controls.mjs) | 19 reproducible probes of the scope guard and the example article hook; recorded output in [evidence/probe-results.txt](evidence/probe-results.txt) |
| [diagrams/](diagrams/) | Four editable draw.io files (13 pages) and PNG previews |

## Diagrams

| File | Pages | Shows |
| --- | --- | --- |
| [A-enterprise-architecture-c4.drawio](diagrams/A-enterprise-architecture-c4.drawio) | A1 context · A2 containers (current) · A3 containers (target) · A4 components (current) · A5 components (target) · A6 dynamic view (current) · A7 dynamic view (target) | C4 levels 1 to 4 with progressive disclosure; trust boundaries TB1 to TB4; enforcement points E1 to E8 (current) and T1 to T9 (target) |
| [B-agent-governance-and-distribution.drawio](diagrams/B-agent-governance-and-distribution.drawio) | B1 tiers and ownership · B2 versioning, dependencies and authorisation | Platform-owned versus domain-owned agents, catalog, checkpoints, deprecation window, approvers by tier and risk |
| [C-agent-devsecops-lifecycle.drawio](diagrams/C-agent-devsecops-lifecycle.drawio) | C1 lifecycle · C2 environment promotion | Twelve stages for two tracks, gates, human checkpoints, evidence, feedback loops; promotion, rollback and kill switch |
| [D-governance-responsibility-model.drawio](diagrams/D-governance-responsibility-model.drawio) | D1 decision rights and escalation · D2 RACI matrix | What seven groups decide and approve per phase, handoffs, escalation path, responsible/accountable/consulted/informed matrix |

PNG previews of every page are in [diagrams/previews/](diagrams/previews/) and are embedded in the documents.

### Visual language

* Light background, black and dark-grey text, thin black borders; grey is used only for grouping and for proposed elements.
* **Current-state pages** carry a black "CURRENT STATE" badge; **target-state and framework pages** carry a white badge with a black border. The two are never mixed on one page.
* Shapes: rounded pill for people, thick border for the system in scope or a changed element, grey fill for external systems (current pages) or new capabilities (target pages), cylinder for file-based state and evidence, dashed rectangle for trust or ownership boundaries, hexagon for gates and enforcement points (black when mechanical, white when a human decision or a prompt instruction).
* Black tags such as `F03` link an element to a finding in [02-engineering-critique.md](02-engineering-critique.md). White tags such as `new` or `changed` mark target-state changes.

### How to maintain the diagrams

1. **Edit** the `.drawio` files in draw.io desktop, at [app.diagrams.net](https://app.diagrams.net), or in Visual Studio Code with the Draw.io Integration extension. Keep one topic per file and one abstraction level per page.
2. **Keep files uncompressed** (in draw.io: File, Properties, untick Compressed) so pull requests show readable XML diffs. The files are committed pretty-printed for the same reason.
3. **Use only standard shapes** (rectangle, rounded rectangle, cylinder, hexagon, swimlane, text). They render identically in every draw.io variant and in the validation renderer.
4. **Update the previews** after editing: export each page as PNG at 1.5× scale with the page name used in `previews/` (for example with the draw.io desktop command line, `drawio --export --format png --scale 1.5 --page-index <n> --output diagrams/previews/A2-containers-current.png diagrams/A-enterprise-architecture-c4.drawio`; check `drawio --help` for your version's flags).
5. **Keep text and diagrams consistent.** When a finding is fixed, update its status in [02](02-engineering-critique.md), remove or change its tag on current-state pages, and redraw the affected current-state page from the code, not from the target page.
6. **Review diagram changes like code.** Put `docs/architecture/` under CODEOWNERS for platform engineering and enterprise architecture.

### How the diagrams were validated

* XML parsed and checked for unique cell IDs, existing parents and existing edge terminals on every page.
* Every page decoded with mxGraph 4.2.2, the open-source engine draw.io is built on, in headless Chrome: decoded cell counts match the files on all 13 pages and no rendering errors occurred.
* Routed edges were checked automatically for passing through unrelated boxes; the only remaining hits are the deliberate gate hexagons placed on promotion arrows in C2.
* The previews were rendered from the same files and inspected page by page.
* The files were not opened in the draw.io desktop application itself, which was not available in the review environment.

## Reproducing the evidence

From the repository root:

```bash
node --test tests/*.test.mjs                       # 39 tests, all passing at 21632f3
node docs/architecture/evidence/probe-controls.mjs  # 19 probes of guard and hook behaviour
```

The probes create temporary directories, never modify the repository, and use Node built-in modules only, consistent with the repository's conventions. When a finding is fixed, move the matching probe into `tests/` with the expected decision.

## Conventions used in this pack

| Identifier | Meaning | Defined in |
| --- | --- | --- |
| F01 to F19 | Findings | [02](02-engineering-critique.md) |
| P01 to P15, A01 to A04 | Behaviour probes | [evidence/probe-controls.mjs](evidence/probe-controls.mjs) |
| TB1 to TB4 | Trust boundaries | [03 §4](03-agent-architecture-and-distribution.md#4-orchestration-and-execution-c4-level-4-current) |
| E1 to E8, T1 to T9 | Enforcement points, current and target | Diagrams A6 and A7 |
| T1, T2, T3 (tiers) | Foundational platform, shared capability pack, domain agent | [03 §6](03-agent-architecture-and-distribution.md#6-recommended-distribution-model-target) |
| R0 to R4 | Risk tiers | [05 §3](05-agent-governance-framework.md#3-capability-classification-and-risk-categorisation) |
| G0 to G7 | Lifecycle gates | [06 §5](06-devsecops-blueprint.md#5-governance-gates-and-promotion-criteria) |

The T1 to T9 enforcement points on diagram A7 are unrelated to the T1 to T3 tiers; the context always makes clear which is meant.

## Glossary

* **ADR**: architecture decision record.
* **C4**: a model that describes software at four levels: context, containers, components and code or dynamic behaviour.
* **CODEOWNERS**: a GitHub file that requires review by named owners for matching paths.
* **Gate**: an agent or check that runs after the tasks of a plan and returns `SHIP` or `FIX FIRST`.
* **Host**: the Copilot runtime (Visual Studio Code or GitHub Copilot CLI) that loads and executes the plugin.
* **MCP**: Model Context Protocol, a standard for connecting tools to AI agents.
* **RACI**: responsible, accountable, consulted, informed.
* **SBOM**: software bill of materials.
* **Worktree**: an additional Git working directory attached to the same repository, used to isolate parallel builders.
