from __future__ import annotations

import json
from pathlib import Path

from conftest import PLAN, PLAN_PATH, REPO, bash

from builder_factory_evals.plan import TEMPLATE_SECTIONS, parse_plan
from builder_factory_evals.suite import baseline_document, compare, score
from builder_factory_evals.trace import Run, Span, load_copilot_session, load_recorder


def test_template_sections_match_the_repository_template():
    template = parse_plan((REPO / "docs/plans/_TEMPLATE.plan.md").read_text(encoding="utf-8"))
    assert tuple(template.sections) == TEMPLATE_SECTIONS


def test_plan_parser_reads_tasks_and_scenarios():
    plan = parse_plan(PLAN, PLAN_PATH)
    assert plan.full_suite == "node --test tests/*.test.mjs" and plan.gates == ["reviewer"]
    assert len(plan.scenarios) == 2 and plan.tasks["T2"].depends == ["T1"] and plan.tasks["T2"].parallel
    assert plan.tasks["T2"].skills == ["unslop-voice"] and plan.tasks["T1"].verify == "node --test tests/a.test.mjs"


def _event(kind: str, data: dict, agent: str | None = None) -> str:
    event = {"type": kind, "data": data}
    if agent:
        event["agentId"] = agent
    return json.dumps(event)


def test_copilot_session_loader_builds_attributed_spans(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    lines = [
        _event("user.message", {"content": "earlier chat"}),
        _event("user.message", {"content": f"Plan approved. Execute {PLAN_PATH}"}),
        _event("tool.execution_start", {"toolCallId": "t1", "toolName": "task", "model": "m-main",
                                        "arguments": {"agent_type": "builder", "prompt": f"{PLAN_PATH} T1 — report only"}}),
        _event("subagent.started", {"toolCallId": "t1", "agentName": "vscode-agent-abc", "agentDisplayName": "builder", "model": "m-b"}, "a1"),
        _event("tool.execution_start", {"toolCallId": "c1", "toolName": "bash", "arguments": {"command": f"cat {repo}/src/a.mjs " + "x" * 2000}}, "a1"),
        _event("tool.execution_complete", {"toolCallId": "c1", "success": True, "result": {"content": f"{Path.home()}\n<shellId: 3 completed with exit code 0>"}}, "a1"),
        _event("tool.execution_complete", {"toolCallId": "t1", "success": True, "result": {"content": "DONE T1"}}),
        _event("assistant.message", {"content": "All tasks done."}),
        _event("user.message", {"content": "next topic"}),
        _event("tool.execution_start", {"toolCallId": "late", "toolName": "view", "arguments": {"path": "x"}}),
    ]
    events = tmp_path / "events.jsonl"
    events.write_text("\n".join(lines), encoding="utf-8")
    run = load_copilot_session(events, repo)
    assert run.plan == PLAN_PATH and run.root.model == "m-main" and [t.name for t in run.root.tools] == ["task"]
    [builder] = run.root.children
    assert (builder.role, builder.model, builder.output, builder.dispatch) == ("builder", "m-b", "DONE T1", "t1")
    [call] = builder.tools
    assert call.exit_code == 0 and str(Path.home()) not in call.output
    assert call.args["command"].startswith("cat src/a.mjs") and "chars, sha256" in call.args["command"]


def test_recorder_loader_groups_consecutive_agent_calls(tmp_path: Path):
    records = [
        {"agent": None, "tool": "task", "args": {}, "result": {"type": "success", "tail": ""}},
        {"agent": "builder", "tool": "bash", "args": {"command": "node --test"}, "result": {"type": "success", "tail": "<exited with exit code 0>"}},
        {"agent": "builder", "tool": "view", "args": {"path": "a"}, "result": {"type": "failure", "tail": "missing"}},
    ]
    path = tmp_path / "trace.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    run = load_recorder(path, plan=PLAN_PATH)
    [builder] = run.root.children
    assert [t.exit_code for t in builder.tools] == [0, None] and builder.tools[1].failed


def _document(builder_exit: int, granted) -> dict:
    span = Span("b", "builder", "builder", input=f"{PLAN_PATH} T1 — report only", output="DONE T1",
                tools=[bash("node --test tests/a.test.mjs", builder_exit)])
    run = Run("t", PLAN_PATH, Span("root", "architect", "main", children=[span]), plan_text=PLAN)
    return baseline_document(run, score(run, granted), "none", "trace.json", granted)


def test_compare_flags_regressions_and_never_passes_an_empty_run(granted):
    baseline = _document(0, granted)
    assert compare(baseline, _document(0, granted), 0.05)[0] == 0
    code, messages = compare(baseline, _document(1, granted), 0.05)
    assert code == 1 and any("REGRESS deterministic/builder/Task Completion" in m for m in messages)
    empty = {**baseline, "rows": [{**r, "applicable": False} for r in baseline["rows"]]}
    assert compare(baseline, empty, 0.05)[0] == 2


def test_compare_flags_a_role_or_metric_that_disappears(granted):
    baseline = _document(0, granted)
    current = json.loads(json.dumps(baseline))
    del current["summary"]["deterministic"]["builder"]["Plan Adherence"]
    code, messages = compare(baseline, current, 0.05)
    assert code == 1 and any("builder/Plan Adherence" in m and "missing" in m for m in messages)


def test_scrubber_keeps_commands_that_match_the_user_name(monkeypatch, tmp_path: Path):
    from builder_factory_evals import trace

    monkeypatch.setattr(trace.Path, "home", staticmethod(lambda: Path("/home/node")))
    scrub = trace._Scrubber(Path("/workspaces/bf"))
    assert scrub.args({"command": "cd /workspaces/bf && node --test tests/a.test.mjs"})["command"] == "cd /workspaces/bf && node --test tests/a.test.mjs"
    assert scrub.text("-rw-r--r--  1 node  staff  4769 Dec  6 a.md") == "-rw-r--r--  1 user  staff  4769 Dec  6 a.md"


def test_absolute_paths_in_start_messages_and_recorder_traces_are_made_relative(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    events = tmp_path / "events.jsonl"
    events.write_text(_event("user.message", {"content": f"Execute {repo}/{PLAN_PATH}"}), encoding="utf-8")
    assert load_copilot_session(events, repo).plan == PLAN_PATH

    recorded = tmp_path / "trace.jsonl"
    recorded.write_text(json.dumps({"agent": "builder", "tool": "edit", "args": {"path": f"{repo}/src/a.js"}, "result": {}}), encoding="utf-8")
    [builder] = load_recorder(recorded, plan=PLAN_PATH, repo_root=repo).root.children
    assert builder.tools[0].args["path"] == "src/a.js"


def test_not_applicable_rows_are_excluded_from_the_summary(granted):
    summary = _document(0, granted)["summary"]["deterministic"]
    assert "Plan Quality" not in summary["builder"] and summary["builder"]["Task Completion"]["n"] == 1
