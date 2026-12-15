from __future__ import annotations

import itertools
from pathlib import Path

import pytest

from builder_factory_evals.metrics import METRICS
from builder_factory_evals.roles import load_role_tools
from builder_factory_evals.suite import build_cases
from builder_factory_evals.trace import Run, Span, ToolUse

REPO = Path(__file__).resolve().parents[2]
PLAN_PATH = "docs/plans/2026-01-01-sample.plan.md"
PLAN = f"""# Plan: Sample

Factory-Contract: v1
Status: approved
Gates: reviewer
Full suite: `node --test tests/*.test.mjs`

## 1. Goal
Ship a sample.

## 2. Context map
- `src/a.mjs` — entry.

## 3. Constraints and non-goals
- Must: stay small.

## 4. Acceptance criteria
```gherkin
Feature: Sample

  Scenario: happy path
    Given a request
    When it runs
    Then it succeeds

  Scenario: failure
    Given a bad request
    When it runs
    Then it fails
```

## 5. Interfaces and contracts
None.

## 6. Tasks

### T1 — First
- Files: `src/a.mjs`, `tests/a.test.mjs`
- Depends on: none
- Parallel: no
- Steps:
  1. Change a.
- Verify: `node --test tests/a.test.mjs`
- Done when: a passes.
- Escalate if: none.
- [ ] T1 done

### T2 — Second
- Files: `src/b.mjs`
- Depends on: T1
- Parallel: yes
- Skills: unslop-voice
- Steps:
  1. Change b.
- Verify: `node --test tests/b.test.mjs`
- Done when: b passes.
- Escalate if: none.
- [ ] T2 done

### T3 — Third
- Files: `src/c.mjs`
- Depends on: T1
- Parallel: yes
- Steps:
  1. Change c.
- Verify: `node --test tests/c.test.mjs`
- Done when: c passes.
- Escalate if: none.
- [ ] T3 done

## 7. Escalations

## 8. Decision log

## 9. Progress log
"""

_ids = itertools.count()


def tool(name: str, ok: bool | None = True, exit_code: int | None = None, **args) -> ToolUse:
    return ToolUse(id=f"call{next(_ids):06d}", name=name, args=args, ok=ok, exit_code=exit_code)


def bash(command: str, exit_code: int = 0) -> ToolUse:
    return tool("bash", exit_code=exit_code, command=command)


def dispatch(role: str, prompt: str, output: str, tools: list[ToolUse] | None = None) -> tuple[ToolUse, Span]:
    call = tool("task", agent_type=role, prompt=prompt)
    return call, Span(id=f"s{next(_ids)}", role=role, name=role, input=prompt, output=output, dispatch=call.id, tools=tools or [])


def builder_prompt(task: str, parallel: bool = False) -> str:
    return f"{PLAN_PATH} {task} — report only" + (", parallel" if parallel else "")


@pytest.fixture(scope="session")
def granted() -> dict[str, set[str]]:
    return load_role_tools(REPO / "com.github.copilot" / "agents")


@pytest.fixture
def measure(granted):
    """Score one span (or a whole run when the span is the root) and return {metric name: metric}."""

    def run(span: Span, plan: str | None = PLAN, root: Span | None = None) -> dict:
        root = root or (span if span.role == "architect" else Span(id="root", role="architect", name="main", children=[span]))
        cases = {s_span.id: case for _label, s_span, case in build_cases(Run("t", PLAN_PATH if plan else None, root, plan_text=plan), granted)}
        results = {}
        for metric_cls in METRICS:
            metric = metric_cls()
            metric.measure(cases[span.id])
            results[metric.name] = metric
        return results

    return run
