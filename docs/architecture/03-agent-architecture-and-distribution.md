# 03 · Agent architecture and distribution model

This document describes how agents are implemented, organised, distributed, orchestrated and consumed today (C4 levels 2 to 4), assesses the split between foundational and use-case-specific agents, and recommends a distribution model that scales. Level 1 (system context) is in [01-executive-assessment.md](01-executive-assessment.md). Everything under "Current" is verified in the repository; everything under "Target" or "Recommended" is a proposal.

## 1. Vocabulary

| Term | Meaning in this pack | In Builder Factory today |
| --- | --- | --- |
| Foundational agent | Reusable, platform-level agent that any repository can use | `architect`, `scout`, `builder`, `reviewer` in `com.github.copilot/agents/` |
| Use-case-specific agent | Agent that encodes one domain's judgement | `editorial-gate` in the example overlay |
| Skill | Instructions an agent loads on demand | Platform: `factory-init`, `factory-configure`, `factory-doctor`. Domain: `unslop-voice` |
| Hook | Executable check the host runs before a tool call | Platform: `scripts/guard-scope.mjs`. Domain: `check-article.mjs` |
| Gate | Agent run after all tasks that returns `Verdict: SHIP` or `Verdict: FIX FIRST` | `reviewer` (default), `editorial-gate` (example) |
| Host | The Copilot runtime that loads and executes all of the above | Visual Studio Code or GitHub Copilot CLI |

## 2. Containers (C4 level 2, current)

![Containers, current](diagrams/previews/A2-containers-current.png)

| Container | Technology | Responsibility | Owner (per ADR-0001) |
| --- | --- | --- | --- |
| Copilot host runtime | Visual Studio Code or Copilot CLI (external) | Loads plugin, agents, rules and skills; routes each agent to a model; executes tools; runs `preToolUse` hooks; asks the user for permission | GitHub (vendor) |
| Agent definitions | Markdown prompts with YAML frontmatter | Four roles, tool lists, model fallback order, reasoning effort | Builder Factory |
| Plan rule and templates | Copilot instruction file, Markdown | Plan ownership rules; plan template with `Factory-Contract: v1`; project-map template | Builder Factory |
| Platform skills | Markdown skills, one JSON data file | Initialise, configure and audit a consuming repository | Builder Factory |
| Scope guard | Node.js script behind `hooks.json` | Deny out-of-scope edits; chain repository hooks | Builder Factory |
| Consuming repository | Git working tree | Project map, plan-rule copy, plans, custom gates and overrides, domain skills, hooks, source and tests | Consuming team |
| Model providers | Hosted models from four vendors (external) | Execute each agent's reasoning | Vendors, selected by organisation policy |
| GitHub | Git hosting and plugin marketplace (external) | Source of the plugin; enterprise mirror | Platform maintainer, enterprise administrator |

Two facts shape everything else. First, **the host, not the plugin, executes everything**: the plugin is configuration plus one script. Second, **all state lives in repository files**: the plan file is the shared memory between agents, and sessions are disposable, as the example article argues ([examples/…/stateless-agents-beat-long-sessions/index.md](../../examples/rajc-article-factory/content/blog/2026/12/stateless-agents-beat-long-sessions/index.md)).

## 3. Agents and shared capabilities (C4 level 3, current)

![Agent components, current](diagrams/previews/A4-components-current.png)

### 3.1 Agent inventory

| Agent | Tier | Tools | Invocation | Output contract | Write scope as documented | Write scope as enforced |
| --- | --- | --- | --- | --- | --- | --- |
| `architect` | Foundational orchestrator | read, search, edit, agent, todo | User only (`disable-model-invocation: true`) | Plan file; replies under 300 words | `docs/plans/**` ([architect.agent.md:14](../../com.github.copilot/agents/architect.agent.md#L14)) | Guard rule, only if the host sends the agent name; fails open (F01, F02) |
| `scout` | Foundational service | read, search | Subagent only (`user-invocable: false`) | `Q / A / Where / Tests / Unknowns` ([scout.agent.md:15–21](../../com.github.copilot/agents/scout.agent.md#L15-L21)) | None | Host tool list: enforced |
| `builder` | Foundational worker | read, search, edit, execute, todo | Subagent (orchestrated) or user (manual relay) | `DONE` or `BLOCKED` packet ([builder.agent.md:23–54](../../com.github.copilot/agents/builder.agent.md#L23-L54)) | Listed files, plus up to two support files; only listed files when parallel | Parallel rule only; its inputs are never supplied (F02) |
| `reviewer` | Foundational gate | read, search, execute | Subagent (default gate) | Up to eight findings and a verdict ([reviewer.agent.md:15–16](../../com.github.copilot/agents/reviewer.agent.md#L15-L16)) | None ("never edits") | Not enforced; `execute` can write (F04) |
| `editorial-gate` | Use-case-specific gate | read, search, execute | Subagent via `Gates:` | Up to eight findings and a verdict ([editorial-gate.agent.md:13–15](../../examples/rajc-article-factory/.github/agents/editorial-gate.agent.md#L13-L15)) | None ("do not edit files") | Not enforced (F04) |

Each foundational agent has an ordered fallback list of three models from different vendors and a portable reasoning effort; the custom gate sets neither, so its model choice falls to the host.

### 3.2 Skills and hooks

| Capability | Tier | Kind | Behaviour |
| --- | --- | --- | --- |
| `factory-init` | Foundational | Prompt skill | Writes the project map, copies the plan rule and template ([factory-init/SKILL.md:10–15](../../skills/factory-init/SKILL.md#L10-L15)) |
| `factory-configure` | Foundational | Prompt skill plus `profiles.json` | Applies one of five model profiles via host preferences or stamped prompt copies; registers gates |
| `factory-doctor` | Foundational | Prompt skill | Audits project map, contract line and template gates |
| `guard-scope.mjs` | Foundational | Node hook | Role-based edit denial; runs repository hooks |
| `unslop-voice` | Use-case-specific | Prompt skill | Interview, drafting and 28 style rules for one website |
| `check-article.mjs` | Use-case-specific | Node hook and CLI | Front-matter and style validation, including a preview of the proposed edit |

### 3.3 Interfaces between agents

| From → to | Request | Response | Where defined |
| --- | --- | --- | --- |
| architect → scout | Up to three focused questions | One answer block per question with `file:line` | [architect.agent.md:20](../../com.github.copilot/agents/architect.agent.md#L20), [scout.agent.md:15–21](../../com.github.copilot/agents/scout.agent.md#L15-L21) |
| architect → builder | `<plan path> <task ID> — report only[, parallel]` | `DONE T<n>` or `BLOCKED T<n>` with an escalation packet | [architect.agent.md:27–28](../../com.github.copilot/agents/architect.agent.md#L27-L28), [builder.agent.md:13–16](../../com.github.copilot/agents/builder.agent.md#L13-L16) |
| architect → gate | Plan path | Findings and `Verdict: SHIP` or `Verdict: FIX FIRST` | [plan:102–105](../plans/2026-12-06-agent-plugin-distribution.plan.md#L102-L105) |
| builder → skill | Name on the task's `Skills:` line | Skill instructions loaded into context | [builder.agent.md:19](../../com.github.copilot/agents/builder.agent.md#L19) |
| host → guard | `preToolUse` JSON on stdin | Deny decision JSON on stdout, or nothing | [guard-scope.mjs:117–128](../../scripts/guard-scope.mjs#L117-L128), [:194–210](../../scripts/guard-scope.mjs#L194-L210) |
| guard → repository hook | Raw host payload on stdin | Exit code, optional decision JSON | [guard-scope.mjs:153–192](../../scripts/guard-scope.mjs#L153-L192) |

All agent-to-agent interfaces are natural-language conventions. Only the plan has a version marker (`Factory-Contract: v1`).

## 4. Orchestration and execution (C4 level 4, current)

![Dynamic view, current](diagrams/previews/A6-dynamic-current.png)

**Pattern.** A supervisor (the architect) coordinates specialists through a shared document (the plan). Discovery is by name: the host resolves bare names to the packaged agents and custom gate names to files in `.github/agents/`. There is no registry, capability metadata or version negotiation. Composition is an ordered list of gates per plan. Monitoring is the chat transcript and the plan's progress log.

**Two modes.** In *orchestrated* mode the architect is the only plan writer and dispatches builders with `report only`. In *manual relay* mode a person opens a fresh builder chat per task and the builder may tick its own task ([plans.instructions.md:9–10](../../com.github.copilot/rules/plans.instructions.md#L9-L10)).

**Representative use case.** The example "publish an article" plan, because it exercises every extension point: a domain skill, a domain hook, and two gates (`Gates: editorial-gate, reviewer`).

| Step | Actor | What happens | Enforcement point and how it is enforced |
| --- | --- | --- | --- |
| 1 | Developer → architect | States the goal | — |
| 2 | Architect → scout | Up to three questions; scout reads code | **E1** Scout cannot edit: host tool list (enforced) |
| 3 | Architect | Copies the template and writes the plan | **E2** Architect writes only plans: scope guard (plugin script, fails open). **E3** Plan ownership: rule text (prompt only) |
| 4 | Architect → developer | Stops for approval | **E4** Human approval: prompt tells the architect to stop (prompt only; the host does not enforce it) |
| 5 | Architect → builder | `<plan> T1 — report only` | — |
| 6 | Builder | Loads `unslop-voice` | Missing skill is not detected (F08) |
| 7 | Builder → host | Proposes an edit to the post | **E5** Guard plus `check-article` preview (plugin and repository scripts; fail open on unknown shapes; skipped on Windows). **E6** Host permission prompt (host; bypassed under auto-approval) |
| 8 | Builder | Runs `Verify:` and returns `DONE` | **E7** Verification: self-reported (F05) |
| 9 | Architect | Ticks the task, appends progress | Plan file |
| 10 | Architect → gates | Runs `editorial-gate`, then `reviewer` (which inspects `git diff` and runs acceptance tests) | **E8** Gate verdicts: model judgement, advisory (F05) |
| 11 | Architect → developer | Turns accepted findings into tasks or reports completion | Architect discretion |

**Trust boundaries.**
* **TB1 Developer machine.** Host, Node.js, plugin cache and repository share one user account; hooks run with the user's environment (F03).
* **TB2 Model providers.** Every prompt, including repository content, crosses to the vendor that serves the role. Which vendors are allowed is decided by the fallback lists and organisation policy.
* **TB3 Plugin supply chain.** Code fetched from the marketplace runs locally on every tool call (F12).
* **TB4 Repository content.** Instructions, skills, plans and hooks in the repository are treated as trusted instructions and code (F15).

## 5. Assessment of the foundational and use-case-specific split

**What works.** The boundary is clear and tested. Foundational agents contain no domain terms, which a test enforces ([rajc-article-overlay.test.mjs:166–173](../../tests/rajc-article-overlay.test.mjs#L166-L173)); domain judgement enters only through four extension points ([README.md:51–58](../../README.md#L51-L58)). Roles are cohesive: one plans, one reads, one writes, one judges.

**Issues.**

| Issue | Evidence | Consequence at scale |
| --- | --- | --- |
| Tier exists only as a folder location | No metadata on any agent states tier, owner, risk or contract version | Nobody can list which agents exist, who owns them or which are safe to reuse |
| Duplicated capabilities likely | Every repository writes its own gates, skills and hooks; no catalog to find existing ones | Ten teams write ten security gates with ten verdict formats |
| Inconsistent interfaces | Verdict and escalation separators already differ (F10); the custom gate omits model and effort settings | Orchestrator and graders cannot parse outputs reliably |
| Name-based discovery with collisions | Same-named agents under `.github/agents/` create duplicate entries ([ADR-0001:62](../adr/0001-plugin-distribution-and-repository-configuration.md#L62)); `factory-configure` can create exactly such copies (F11) | Ambiguous resolution; a local file can shadow a platform role |
| Unmanaged dependencies | A plan depends on gates and skills by name; nothing resolves them (F08) | Silent loss of a gate or rule set |
| No version compatibility model | Gates and skills carry no contract version; consumer copies are not checked against the installed plugin (F11) | Upgrades break or silently diverge per repository |
| Governance gaps | No approval step for new agents, no risk tier, no retirement process | Uncontrolled proliferation of agents holding `execute` |

## 6. Recommended distribution model (target)

![Distribution tiers and ownership](diagrams/previews/B1-distribution-ownership.png)

### 6.1 Three tiers with clear ownership

| Tier | Owner | Contents | Distribution | Change approval |
| --- | --- | --- | --- | --- |
| **T1 Foundational platform** | Platform engineering | The four roles, policy guard, deterministic toolchain, contract schemas, model catalog | Core plugin, semantic versioning, signed releases, pinned by commit in the enterprise catalog | Platform maintainers, security review for every release |
| **T2 Shared capability packs** | AI centre of excellence, with named maintainers per pack | Reusable gates (for example security, licence, accessibility), skills and hook libraries | Separate plugins in the private marketplace, each with its own version and conformance tests | Pack maintainers; security review when the pack holds `execute` or ships hooks |
| **T3 Domain agents** | Product or domain team | Repository-local gates, skills and hooks such as `editorial-gate`, `unslop-voice`, `check-article.mjs` | Consuming repository, registered in the catalog | Domain owner via CODEOWNERS; platform review only for higher risk tiers |

Today's files map directly: everything in `com.github.copilot/`, `skills/` and `scripts/` is T1; the example overlay is T3; T2 does not exist yet.

### 6.2 Contracts every agent must declare

Keep host-facing frontmatter unchanged (the host may reject unknown keys) and add a sidecar catalog entry per agent, for example `catalog/agents.json` in each plugin or `.github/factory/catalog.json` in a repository.

```json
{
  "id": "builder-factory:builder",
  "tier": "T1",
  "owner": "platform-engineering",
  "version": "1.1.0",
  "contract": "factory-contract/v1",
  "role": "worker",
  "risk": "R2",
  "tools": ["read", "search", "edit", "execute", "todo"],
  "writeScope": "task-files",
  "inputs": "contracts/task-request.schema.json",
  "outputs": ["contracts/done.schema.json", "contracts/escalation.schema.json"],
  "modelPolicy": { "profiles": ["balanced", "high-assurance"], "recordRuntimeModel": true },
  "evaluation": { "suite": "evals/builder", "minPassRate": 0.85 },
  "status": "ga"
}
```

```json
{
  "id": "rajc:editorial-gate",
  "tier": "T3",
  "owner": "rajc-editorial",
  "version": "0.3.0",
  "contract": "factory-contract/v1",
  "role": "gate",
  "risk": "R1",
  "tools": ["read", "search"],
  "writeScope": "none",
  "outputs": ["contracts/verdict.schema.json"],
  "status": "incubating"
}
```

Risk tiers R0 to R4 are defined in [05-agent-governance-framework.md](05-agent-governance-framework.md).

### 6.3 Discovery and consumption

1. The private marketplace remains the install channel; a generated catalog index lists every T1 and T2 agent with owner, risk, contract version and evaluation status.
2. Gates in plans use qualified names (`pack:gate`) for T2 and bare names only for T1 roles and the repository's own T3 gates.
3. `plan-lint` resolves every gate and skill against installed plugins and the repository catalog and rejects unknown, deprecated or contract-incompatible ones.
4. Consumers pin each plugin by commit; the doctor reports unpinned sources and stale copies.

### 6.4 Reuse principles

* **Contract first.** No agent ships without schema-valid inputs and outputs.
* **One capability, one owner.** Search the catalog before writing a gate; extend rather than duplicate.
* **Promote on second use.** When a second team copies a T3 gate or skill, move it to a T2 pack.
* **Configure, do not fork.** Change models through profiles and host preferences, not by copying prompt bodies.
* **Deterministic before generative.** Prefer a script check for anything a script can decide; reserve model judgement for what it cannot.
* **Least privilege by tier.** Gates are read-only; only workers write; only the orchestrator writes plans.
* **Pin and attest.** Every installed plugin is pinned by commit and traceable to a signed release.

### 6.5 Promotion and versioning

* **Promotion T3 → T2:** used by two or more teams, conforms to contracts, has an evaluation suite and an accountable maintainer.
* **Semantic versioning per agent and per contract.** Breaking an output schema is a major version; adding an optional field is minor.
* **Compatibility matrix in CI:** each T1 release runs the conformance tests of every registered T2 pack and a sample of T3 gates.
* **Deprecation window:** announce in the catalog, warn in the doctor for one minor release, block in `plan-lint` after that, then remove.

![Agent components, target](diagrams/previews/A5-components-target.png)
