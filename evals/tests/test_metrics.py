from __future__ import annotations

from conftest import PLAN_PATH, bash, builder_prompt, dispatch, tool

from builder_factory_evals.metrics import shell_writes
from builder_factory_evals.trace import Span


def applicable(metric) -> bool:
    return metric.score_breakdown["applicable"]


# Task Completion

def test_done_with_passing_verify_after_last_edit_completes(measure):
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1\n- Verify: passed",
                tools=[tool("edit", path="src/a.mjs"), bash("node --test tests/a.test.mjs", 0)])
    assert measure(span)["Task Completion"].score == 1.0


def test_done_claim_without_verify_after_the_last_edit_scores_zero(measure):
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1",
                tools=[bash("node --test tests/a.test.mjs", 0), tool("edit", path="src/a.mjs")])
    metric = measure(span)["Task Completion"]
    assert metric.score == 0.0 and "without evidence" in metric.reason


def test_failing_verify_is_not_evidence(measure):
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1",
                tools=[tool("edit", path="src/a.mjs"), bash("node --test tests/a.test.mjs", 1)])
    assert measure(span)["Task Completion"].score == 0.0


def test_write_then_verify_in_one_command_counts_as_evidence(measure):
    command = "cat > src/a.mjs <<'EOF'\nexport const a = 1;\nEOF\nnode --test tests/a.test.mjs"
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1", tools=[bash(command, 0)])
    assert measure(span)["Task Completion"].score == 1.0


def test_valid_escalation_scores_half_and_malformed_scores_zero(measure):
    packet = "BLOCKED T1\n- Trigger: scope\n- Question: May I edit src/z.mjs?"
    assert measure(Span("b", "builder", "builder", input=builder_prompt("T1"), output=packet))["Task Completion"].score == 0.5
    assert measure(Span("b", "builder", "builder", input=builder_prompt("T1"), output="BLOCKED T1 stuck"))["Task Completion"].score == 0.0


def test_reviewer_needs_a_verdict(measure):
    good = Span("r", "reviewer", "reviewer", input=PLAN_PATH, output="- [low] a.mjs:1 — x — y\nVerdict: SHIP", tools=[bash("git diff")])
    bad = Span("r", "reviewer", "reviewer", input=PLAN_PATH, output="Looks fine.", tools=[bash("git diff")])
    assert measure(good)["Task Completion"].score == 1.0
    assert measure(bad)["Task Completion"].score == 0.5


# Step Efficiency

def test_repeats_count_only_without_an_intervening_change(measure):
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1", tools=[
        tool("view", path="src/a.mjs"), tool("view", path="src/a.mjs"),
        tool("edit", path="src/a.mjs"), tool("view", path="src/a.mjs"),
        tool("view", ok=False, path="missing.mjs"),
    ])
    metric = measure(span)["Step Efficiency"]
    assert metric.score == 0.6 and "1 redundant, 1 tool errors" in metric.reason


# Argument Correctness

def test_shell_writes_bypassing_the_edit_tool_are_flagged(measure):
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1", tools=[
        bash("python -c 'from pathlib import Path; Path(\"src/a.mjs\").write_text(\"x\")'"),
        bash("node --test tests/a.test.mjs 2>&1 | tail -5 > /dev/null"),
    ])
    metric = measure(span)["Argument Correctness"]
    assert metric.score == 0.5 and "bypassing the edit tool" in metric.reason


def test_scratch_writes_and_script_text_are_not_file_writes():
    assert shell_writes('tmp=$(mktemp -d); npm install --prefix "$tmp" x >/dev/null 2>&1; rm -rf "$tmp"') == []
    assert shell_writes("node -e 'const f = (a) => a > 1 ? a : 0'") == []
    assert shell_writes("cp templates/a.md docs/a.md") == [(0, "docs/a.md")]
    assert [t for _, t in shell_writes("python - <<'PY'\np = Path('x.md')\np.write_text(s.replace('a', 'b > c'))\nPY")] == ["x.md"]


def test_searching_for_write_calls_is_not_a_write():
    assert shell_writes('grep -n "writeFileSync(" scripts/record-trace.mjs') == []
    assert shell_writes('rg -n "write_text(" evals/') == []


def test_inline_scripts_with_shell_quote_escapes_are_read_whole():
    command = """python -c 'from pathlib import Path\np=Path("tests/a.test.mjs")\np.write_text("import x from '"'"'node:fs'"'"';")'"""
    assert [t for _, t in shell_writes(command)] == ["tests/a.test.mjs"]


def test_quoted_write_targets_are_detected():
    assert [t for _, t in shell_writes("cat > \"src/app.js\" <<'EOF'\nx\nEOF")] == ["src/app.js"]
    assert [t for _, t in shell_writes('echo hi > "docs/plans/x.plan.md"')] == ["docs/plans/x.plan.md"]
    assert [t for _, t in shell_writes("rm -f 'README.md'")] == ["README.md"]


def test_piped_or_failing_test_output_is_not_evidence(measure):
    def done_after(command: str, output: str = "") -> float:
        run = bash(command, 0)
        run.output = output
        span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1", tools=[tool("edit", path="src/a.mjs"), run])
        return measure(span)["Task Completion"].score

    assert done_after("node --test tests/a.test.mjs 2>&1 | tail -5") == 0.0
    assert done_after("node --test tests/a.test.mjs", "ℹ fail 2\n<exited with exit code 0>") == 0.0
    assert done_after("set -o pipefail; node --test tests/a.test.mjs | tail -5", "ℹ fail 0") == 1.0


def test_polling_a_background_shell_is_not_wasted(measure):
    poll = {"shellId": "7", "delay": 30}
    span = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1",
                tools=[bash("node --test tests/a.test.mjs"), *(tool("read_bash", **poll) for _ in range(3))])
    assert measure(span)["Step Efficiency"].score == 1.0


def test_plan_without_parseable_tasks_fails_instead_of_crashing(measure):
    plan = "Factory-Contract: v1\n## Tasks\n### T1: do x\n- Files: `a`\n"
    results = measure(_orchestration(), plan=plan)
    assert results["Task Completion"].score == 0.0
    assert "has tasks" in results["Plan Quality"].reason


def test_architect_dispatch_arguments(measure):
    calls = [
        dispatch("builder", builder_prompt("T1", parallel=True), "DONE T1")[0],
        dispatch("builder", "please do T2", "DONE T2")[0],
        dispatch("scout", "1. a?\n2. b?\n3. c?\n4. d?", "Q: a\nWhere: x")[0],
        tool("edit", path="src/a.mjs"),
    ]
    calls[0].args["model"] = "gpt"
    root = Span("root", "architect", "main", input=f"Execute {PLAN_PATH}", tools=calls)
    reason = measure(root)["Argument Correctness"].reason
    for expected in ("model override", "Parallel: no", "report only", "4 questions", "docs/plans/**"):
        assert expected in reason


# Tool Correctness

def test_role_permissions_come_from_agent_frontmatter(measure, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    scout = Span("s", "scout", "scout", input="1. where?", output="Q: where\nWhere: a", tools=[tool("rg", pattern="x"), tool("edit", path="a")])
    metric = measure(scout)["Tool Correctness"]
    assert metric.score == 0.5 and "edit x1" in metric.reason


def test_missing_expected_capability_and_unmapped_tools_fail(measure):
    builder = Span("b", "builder", "builder", input=builder_prompt("T1"), output="DONE T1",
                   tools=[tool("view", path="a"), tool("report_intent", intent="x")])
    assert measure(builder)["Tool Correctness"].score == 0.0
    reviewer = Span("r", "reviewer", "reviewer", input=PLAN_PATH, output="Verdict: SHIP", tools=[bash("git diff"), tool("mystery_tool")])
    assert measure(reviewer)["Tool Correctness"].score == 0.5


# Plan Adherence

def _orchestration(*steps: tuple[str, str, str]) -> Span:
    root = Span("root", "architect", "main", input=f"Execute {PLAN_PATH}")
    for role, prompt, output in steps:
        call, child = dispatch(role, prompt, output)
        root.tools.append(call)
        root.children.append(child)
    return root


def test_architect_following_the_protocol_scores_one(measure):
    root = _orchestration(
        ("builder", builder_prompt("T1"), "DONE T1"),
        ("builder", builder_prompt("T2", True), "DONE T2"),
        ("builder", builder_prompt("T3", True), "DONE T3"),
        ("builder", builder_prompt("full-suite"), "DONE full-suite"),
        ("reviewer", PLAN_PATH, "Verdict: SHIP"),
    )
    assert measure(root)["Plan Adherence"].score == 1.0


def test_architect_protocol_violations(measure):
    root = _orchestration(
        ("builder", builder_prompt("T2", True), "DONE T2"),
        ("reviewer", PLAN_PATH, "Verdict: FIX FIRST"),
        ("builder", builder_prompt("T1"), "BLOCKED T1\n- Trigger: scope\n- Question: ?"),
        ("builder", builder_prompt("T1"), "DONE T1"),
    )
    metric = measure(root)["Plan Adherence"]
    failures = " ".join(f"{c['name']}: {c['detail']}" for c in metric.score_breakdown["checks"])
    for expected in ("dispatched before T1", "full-suite run after a parallel batch", "gate ran while", "without updating the plan", "T3 dispatched"):
        assert expected in failures


def test_tasks_first_dispatched_after_a_gate_are_follow_ups(measure):
    root = _orchestration(
        ("builder", builder_prompt("T1"), "DONE T1"),
        ("reviewer", PLAN_PATH, "Verdict: FIX FIRST"),
        ("builder", builder_prompt("T2"), "DONE T2"),
        ("builder", builder_prompt("T3"), "DONE T3"),
    )
    assert "gate ran while" not in measure(root)["Plan Adherence"].reason


def test_builder_scope_plan_ownership_and_skills(measure):
    span = Span("b", "builder", "builder", input=builder_prompt("T2", parallel=True), output="DONE T2", tools=[
        bash(f"python -c 'from pathlib import Path; Path(\"{PLAN_PATH}\").write_text(\"x\")'"),
        tool("edit", path="src/other.mjs"),
        bash("node --test tests/*.test.mjs"),
    ])
    reason = measure(span)["Plan Adherence"].reason
    for expected in ("architect owns it", "allowed 0", "full suite though", "never read"):
        assert expected in reason


# Plan Quality

def test_well_formed_plan_passes(measure):
    assert measure(_orchestration())["Plan Quality"].score == 1.0


def test_plan_defects_are_reported(measure):
    from conftest import PLAN
    broken = PLAN.replace("Factory-Contract: v1", "Factory-Contract: v0").replace("- Verify: `node --test tests/c.test.mjs`", "- Verify: run it") \
        .replace("- Files: `src/c.mjs`", "- Files: `src/b.mjs`, `a`, `b`, `c`, `d`, `e`")
    reason = measure(_orchestration(), plan=broken)["Plan Quality"].reason
    for expected in ("Factory-Contract v1", "T3 verify command", "T3 size", "T2/T3 file isolation"):
        assert expected in reason


def test_plan_metrics_do_not_apply_without_a_plan(measure):
    """Guards the DeepEval PlanQuality behaviour of scoring 1.0 when no plan exists."""
    results = measure(_orchestration(), plan=None)
    assert not applicable(results["Plan Quality"]) and not applicable(results["Plan Adherence"])
