# Plan: Baseline agent evaluations with DeepEval

Factory-Contract: v1
Status: done
Gates: reviewer
Models: architect <configured model> · scout <configured model> · builder <configured model> · reviewer <configured model>
Created: 2026-12-15
Full suite: `node --test tests/*.test.mjs && evals/.venv/bin/python -m pytest -q evals/tests`

## 1. Goal
Measure the four packaged agents on six dimensions (Task Completion, Step Efficiency, Argument Correctness, Tool Correctness, Plan Adherence, Plan Quality) and record a baseline from a real orchestrated run. A later change to an agent prompt, model profile, or hook is then judged against numbers instead of impressions.

## 2. Context map
- `com.github.copilot/agents/*.agent.md` — role contracts: tool lists, dispatch grammar, report formats, escalation triggers.
- `docs/plans/_TEMPLATE.plan.md` — plan contract that Plan Quality checks.
- `scripts/lib/payload.mjs` — hook payload parser reused by the trace recorder.
- `~/.copilot/session-state/<id>/events.jsonl` — Copilot host event log with tool arguments, results, and subagent attribution.
- Session `0c8e8fea` executed `2026-12-06-agent-plugin-distribution.plan.md` with 10 builder, 1 scout, and 2 reviewer dispatches.

## 3. Constraints and non-goals
- Must: Add `deepeval` as the only new dependency, isolated in the Python project under `evals/`. The plugin stays Node-only with zero runtime dependencies.
- Must: Run every deterministic metric offline. LLM-judged DeepEval metrics run only when a judge is configured explicitly.
- Must: Keep the trace recorder opt-in, never block a tool call, and redact long arguments.
- Must not: Commit raw session logs or absolute home-directory paths.
- Out of scope: CI wiring, judge calibration against human labels, and evaluating gates other than `reviewer`.

## 4. Acceptance criteria
```gherkin
Feature: Agent evaluation baseline

  Scenario: Deterministic baseline runs offline
    Given the committed trace fixture and plan
    When `python -m builder_factory_evals baseline` runs with no judge configured
    Then every role receives the six dimension scores with reasons
    And no network call or judge model is used

  Scenario: Regression is detected
    Given a stored baseline
    When a later trace scores lower than the baseline beyond the tolerance
    Then `python -m builder_factory_evals compare` exits 1 and names the role and metric

  Scenario: Unverified completion is not a pass
    Given a builder report that says DONE without a passing verify command after its last edit
    When Task Completion runs
    Then the score is 0

  Scenario: Recorder stays out of the way
    Given BUILDER_FACTORY_TRACE_DIR is unset
    When the postToolUse recorder runs
    Then it writes nothing and exits 0
```

## 5. Interfaces and contracts
- `BUILDER_FACTORY_TRACE_DIR`: directory for recorder JSONL; unset disables recording.
- `BF_EVAL_JUDGE`: `none` (default), `azure`, `ollama`, or `openai`. `openai` also needs `BF_EVAL_ALLOW_PUBLIC_JUDGE=1`.
- Baseline file schema: `builder-factory-evals/baseline@1`.
- `compare` exit codes: 0 pass, 1 regression, 2 skipped (nothing to grade, never a pass).

## 6. Tasks

### T1 — Opt-in postToolUse trace recorder
- Files: `scripts/record-trace.mjs`, `com.github.copilot/hooks/hooks.json`, `tests/record-trace.test.mjs`, `.gitignore`
- Depends on: none
- Parallel: no
- Steps:
  1. Add `scripts/record-trace.mjs` that appends one redacted JSON line per tool call when `BUILDER_FACTORY_TRACE_DIR` is set.
  2. Register it on `postToolUse` in `hooks.json` and ignore `.copilot-tracking/evals/`.
- Verify: `node --test tests/*.test.mjs`
- Done when: the recorder is a no-op when unset and writes redacted JSONL when set.
- Escalate if: a host rejects a second hook event in `hooks.json`.
- [x] T1 done

### T2 — Python evaluation package and metrics
- Files: `evals/pyproject.toml`, `evals/builder_factory_evals/*.py`, `evals/tests/*.py`
- Depends on: none
- Parallel: no
- Steps:
  1. Load Copilot `events.jsonl` and recorder JSONL into one span model with portable, redacted arguments.
  2. Parse `Factory-Contract: v1` plans and the agents' `tools:` frontmatter.
  3. Implement the six dimensions as deterministic DeepEval `BaseMetric` subclasses and wire DeepEval's judged metrics behind `BF_EVAL_JUDGE`.
- Verify: `evals/.venv/bin/python -m pytest -q evals/tests`
- Done when: each metric has a passing and a failing synthetic case.
- Escalate if: a DeepEval metric needs a judge even in deterministic mode.
- [x] T2 done

### T3 — Record the baseline from session `0c8e8fea`
- Files: `evals/datasets/2026-12-06-agent-plugin-distribution.trace.json`, `evals/baselines/2026-12-06-agent-plugin-distribution.baseline.json`
- Depends on: T2
- Parallel: no
- Steps:
  1. Import session `0c8e8fea` with `import-session` and confirm the fixture holds no home path or user name.
  2. Write the baseline with no judge and check that two runs produce identical rows.
- Verify: `evals/.venv/bin/python -m builder_factory_evals compare --trace evals/datasets/2026-12-06-agent-plugin-distribution.trace.json --baseline evals/baselines/2026-12-06-agent-plugin-distribution.baseline.json`
- Done when: compare exits 0 against its own baseline.
- Escalate if: the fixture would need raw client or personal data.
- [x] T3 done

### T4 — Document the evaluation workflow
- Files: `evals/README.md`, `README.md`, `.github/copilot-instructions.md`
- Depends on: T3
- Parallel: no
- Steps:
  1. Write `evals/README.md` with the dimension rules, capture steps, judge setup, and baseline findings.
  2. Link it from `README.md` and add the eval commands to `.github/copilot-instructions.md`.
- Verify: `node --test tests/*.test.mjs`
- Done when: README links the eval guide and project instructions list the eval commands under 60 lines.
- Escalate if: none.
- [x] T4 done

## 7. Escalations

## 8. Decision log
- D1: Deterministic metrics are the gate; DeepEval LLM metrics run beside them for calibration only — a judge is non-deterministic and sends traces off the machine — all tasks.
- D2: Use the host `events.jsonl` as the primary trace and the recorder as a host-independent fallback — the event log already carries arguments, results, and subagent attribution — T1, T3.

## 9. Progress log
- T1 done — Added the opt-in `postToolUse` recorder with redaction — `node --test tests/*.test.mjs` passed.
- T2 done — Added the trace loaders, plan parser, six deterministic metrics, and the judged layer — `evals/.venv/bin/python -m pytest -q evals/tests` passed.
- T3 done — Recorded the baseline from session `0c8e8fea`; compare passes on the fixture and exits 1 on an injected verify failure — compare passed.
- T4 done — Documented the evaluation workflow and linked it from the README — `node --test tests/*.test.mjs` passed.
