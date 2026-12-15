"""Assemble DeepEval test cases from a Run, score them, and compare against a stored baseline."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from typing import Any

from deepeval.metrics import (
    ArgumentCorrectnessMetric,
    PlanAdherenceMetric,
    PlanQualityMetric,
    StepEfficiencyMetric,
    TaskCompletionMetric,
)
from deepeval.test_case import LLMTestCase, ToolCall

from .metrics import DISPATCH, METRICS
from .roles import EXPECTED
from .trace import Run, Span

SCHEMA = "builder-factory-evals/baseline@1"
JUDGED = {
    "Task Completion": TaskCompletionMetric,
    "Step Efficiency": StepEfficiencyMetric,
    "Argument Correctness": ArgumentCorrectnessMetric,
    "Plan Adherence": PlanAdherenceMetric,
    "Plan Quality": PlanQualityMetric,
}
PLAN_ONLY = {"Plan Adherence", "Plan Quality"}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def span_label(index: int, span: Span) -> str:
    match = DISPATCH.search(span.input or "")
    return f"{index:02d}-{span.role}" + (f"-{match.group('task')}" if match else "")


def trace_dict(span: Span, plan_text: str | None, nested: bool) -> dict[str, Any]:
    """DeepEval's nested span shape (see ``trace_manager.create_nested_spans_dict``) for the judged metrics."""
    text = span.input or ""
    if plan_text and span.role == "architect":
        text += f"\n\nApproved plan the agent executed:\n{plan_text}"
    children = [{"name": t.name, "type": "tool", "input": t.args, "output": t.output, "children": []} for t in span.tools]
    if nested:
        children += [{"name": c.name, "type": "agent", "input": c.input, "output": c.output, "children": []} for c in span.children]
    return {"name": span.name, "type": "agent", "input": text, "output": span.output, "children": children}


def build_cases(run: Run, granted: dict[str, set[str]]) -> list[tuple[str, Span, LLMTestCase]]:
    cases = []
    for index, span in enumerate(run.root.walk()):
        label = span_label(index, span)
        role_tools = granted.get(span.role)
        case = LLMTestCase(
            name=label,
            input=span.input or f"{span.role} span",
            actual_output=span.output or "(no output)",
            tools_called=[ToolCall(name=t.name, input_parameters=t.args, output=t.output) for t in span.tools],
            expected_tools=[ToolCall(name=name) for name in EXPECTED.get(span.role, [])],
            metadata={"span": asdict(span), "role": span.role, "plan_text": run.plan_text, "plan_path": run.plan,
                      "granted": sorted(role_tools) if role_tools is not None else None},
        )
        case._trace_dict = trace_dict(span, run.plan_text, nested=span is run.root)
        cases.append((label, span, case))
    return cases


def score(run: Run, granted: dict[str, set[str]], judge=None) -> list[dict[str, Any]]:
    rows = []
    for label, span, case in build_cases(run, granted):
        task = DISPATCH.search(span.input or "")
        base = {"span": label, "role": span.role, "task": task.group("task") if task else None, "model": span.model}
        for metric_cls in METRICS:
            metric = metric_cls()
            metric.measure(case)
            rows.append({**base, "metric": metric.name, "layer": "deterministic", "score": metric.score, "success": metric.success,
                         "applicable": metric.score_breakdown["applicable"], "reason": metric.reason,
                         "failures": metric.score_breakdown["checks"]})
        if judge is None:
            continue
        for name, metric_cls in JUDGED.items():
            if name in PLAN_ONLY and not (span.role == "architect" and run.plan_text):
                continue
            if name == "Argument Correctness" and not span.tools:
                continue
            metric = metric_cls(model=judge, async_mode=False, threshold=0.5)
            try:
                metric.measure(case, _show_indicator=False)
                rows.append({**base, "metric": name, "layer": "judged", "score": metric.score, "success": metric.success,
                             "applicable": True, "reason": metric.reason, "failures": []})
            except Exception as exc:  # a judge outage must not erase the deterministic results
                rows.append({**base, "metric": name, "layer": "judged", "score": None, "success": False,
                             "applicable": False, "reason": f"judge error: {exc}", "failures": []})
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for row in rows:
        if not row["applicable"] or row["score"] is None:
            continue
        for role in (row["role"], "all"):
            bucket = summary.setdefault(row["layer"], {}).setdefault(role, {}).setdefault(row["metric"], [])
            bucket.append(row)
    return {
        layer: {
            role: {
                metric: {
                    "n": len(items),
                    "mean": round(sum(r["score"] for r in items) / len(items), 4),
                    "min": round(min(r["score"] for r in items), 4),
                    "pass_rate": round(sum(bool(r["success"]) for r in items) / len(items), 4),
                }
                for metric, items in metrics.items()
            }
            for role, metrics in roles.items()
        }
        for layer, roles in summary.items()
    }


def baseline_document(run: Run, rows: list[dict[str, Any]], judge_label: str, trace_path: str, granted: dict[str, set[str]]) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "deepeval": version("deepeval"),
        "judge": judge_label,
        "trace": trace_path,
        "trace_sha256": _sha(json.dumps(run.to_dict(), sort_keys=True)),
        "plan": run.plan,
        "plan_sha256": _sha(run.plan_text) if run.plan_text else None,
        "granted": {role: sorted(tools) for role, tools in sorted(granted.items())},
        "summary": summarize(rows),
        "rows": rows,
    }


def compare(baseline: dict[str, Any], current: dict[str, Any], tolerance: float) -> tuple[int, list[str]]:
    """Exit code 0 pass, 1 regression, 2 nothing graded. Only layers present in the current run are compared."""
    messages: list[str] = []
    if not any(r["applicable"] for r in current["rows"]):
        return 2, ["nothing to grade: no applicable rows in the current run"]
    regressions = 0
    for layer, roles in current["summary"].items():
        for role, metrics in baseline["summary"].get(layer, {}).items():
            for metric in metrics:
                if metric not in roles.get(role, {}):
                    regressions += 1
                    messages.append(f"REGRESS {layer}/{role}/{metric}: graded in the baseline, missing or not applicable now")
        for role, metrics in roles.items():
            for metric, now in metrics.items():
                before = baseline["summary"].get(layer, {}).get(role, {}).get(metric)
                if before is None:
                    messages.append(f"new     {layer}/{role}/{metric}: mean {now['mean']:.3f}")
                elif now["mean"] < before["mean"] - tolerance:
                    regressions += 1
                    messages.append(f"REGRESS {layer}/{role}/{metric}: mean {before['mean']:.3f} -> {now['mean']:.3f}")
                elif now["mean"] > before["mean"] + tolerance:
                    messages.append(f"improve {layer}/{role}/{metric}: mean {before['mean']:.3f} -> {now['mean']:.3f}")
    if baseline.get("trace_sha256") == current.get("trace_sha256"):
        previous = {(r["span"], r["metric"], r["layer"]): r for r in baseline["rows"]}
        for row in current["rows"]:
            old = previous.get((row["span"], row["metric"], row["layer"]))
            if old and old["success"] and not row["success"]:
                regressions += 1
                messages.append(f"REGRESS {row['span']}/{row['metric']}: passed in baseline, now {row['reason']}")
    return (1 if regressions else 0), messages


def table(summary: dict[str, Any], layer: str = "deterministic") -> str:
    roles = summary.get(layer, {})
    metrics = [m.name for m in METRICS] if layer == "deterministic" else list(JUDGED)
    order = [r for r in ("architect", "scout", "builder", "reviewer") if r in roles] + sorted(set(roles) - {"architect", "scout", "builder", "reviewer", "all"}) + ["all"]
    lines = [f"| {layer} | " + " | ".join(metrics) + " |", "|---" * (len(metrics) + 1) + "|"]
    for role in order:
        cells = []
        for metric in metrics:
            stat = roles.get(role, {}).get(metric)
            cells.append(f"{stat['mean']:.2f} (n={stat['n']}, pass {stat['pass_rate']:.0%})" if stat else "n/a")
        lines.append(f"| {role} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
