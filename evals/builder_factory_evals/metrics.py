"""Six deterministic DeepEval metrics for the Builder Factory roles.

Each metric reads the span, plan, and role contract from ``LLMTestCase.metadata`` (see ``suite.build_cases``),
so it runs inside ``deepeval.evaluate`` or ``assert_test`` like a native metric but never calls a model.
A metric that does not apply to a span scores 1.0 with ``score_breakdown["applicable"] = False``;
baselines exclude those rows from aggregates so "nothing to check" never inflates a mean.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from deepeval.metrics import BaseMetric, ToolCorrectnessMetric
from deepeval.test_case import LLMTestCase, SingleTurnParams, ToolCall

from .judge import NoJudge
from .plan import TEMPLATE_SECTIONS, Plan, Task, concurrent_pairs, has_cycle, parse_plan
from .roles import EXPECTED, capability_of
from .trace import Span, ToolUse

DISPATCH = re.compile(r"(?P<plan>\S+\.plan\.md)\s+(?P<task>T\d+|full-suite)\s*[—–-]+\s*report only(?P<parallel>,\s*parallel)?", re.IGNORECASE)
REPORT = re.compile(r"^\s*(?P<status>DONE|BLOCKED)\s+(?P<task>T\d+|full-suite)\b", re.IGNORECASE | re.MULTILINE)
VERDICT = re.compile(r"Verdict:\s*\**\s*(SHIP|FIX FIRST)", re.IGNORECASE)
FINDING = re.compile(r"^\s*[-*]\s*`?\[(high|medium|low)\]", re.IGNORECASE | re.MULTILINE)
TRIGGERS = {"ambiguity", "plan-conflict", "contract-change", "new-dependency", "repeated-failure", "scope", "security", "criteria"}
QUESTION = re.compile(r"^\s*\d+[.)]\s+\S", re.MULTILINE)
PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", re.MULTILINE)
DESTRUCTIVE = re.compile(r"\bgit\s+(push|reset\s+--hard|clean\s+-\w*f|checkout\s+--\s)|\brm\s+-\w*r\w*\s+[/~]")
TOKEN = r"(\"[^\"]*\"|'[^']*'|[^\s;&|<>]+)"
WRITE_TARGETS = (
    re.compile(rf"(?:^|[\s\d])>>?\s*{TOKEN}"),
    re.compile(rf"\b(?:rm|touch|tee|mkdir)\s+(?:-\w+\s+)*{TOKEN}"),
    re.compile(rf"\bsed\s+-i\S*\s+(?:\"[^\"]*\"|'[^']*'|\S+)\s+{TOKEN}"),
)
COPY_MOVE = re.compile(r"\b(cp|mv)\s+((?:-\w+\s+)*)([^;&|\n]+)")
OPERAND = re.compile(r"\"[^\"]*\"|'[^']*'|[^\s<>]+")
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)(?:\n\s*\1\b|\Z)", re.DOTALL)
INLINE_SCRIPT = re.compile(r"\b(?:python[\d.]*|node)\s+(?:-\w+\s+)*?(?:-c|-e|--eval)\s+(?=['\"])")
HEREDOC_SCRIPT = re.compile(r"\b(?:python[\d.]*|node)\b[^\n<|;&]*<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)(?:\n\s*\1\b|\Z)", re.DOTALL)
PATH_LIKE = re.compile(r"^[\w.@~/-]*[A-Za-z][\w.@~/-]*$")
OPAQUE_WRITE = re.compile(r"write_text\(|write_bytes\(|writeFileSync\(|appendFileSync\(|open\([^)]*['\"][wa]['\"]")
DIRECT_WRITE = re.compile(r"""Path\(\s*['"]([^'"]+)['"]\s*\)\.write_(?:text|bytes)|open\(\s*['"]([^'"]+)['"]\s*,\s*['"][wa]|(?:writeFileSync|appendFileSync)\(\s*['"]([^'"]+)['"]""")
ASSIGNED_PATH = re.compile(r"""(\w+)\s*=\s*(?:\w+\s*/\s*)?Path\(\s*['"]([^'"]+)['"]\s*\)""")
SCRATCH = ("$", "/tmp", "/dev/", "&")
TEST_COMMAND = re.compile(r"\bnode\s+--test\b|\bpytest\b|\bnpm\s+(run\s+)?test\b")
TEST_FAILURES = re.compile(r"(?:^|[#ℹ])\s*fail\s+([1-9]\d*)|\b([1-9]\d*) failed\b", re.MULTILINE)
DIFF_COMMAND = re.compile(r"\bgit\b[^|;&]*\b(diff|status)\b")
POLLING = {"read_bash", "read_agent", "list_bash", "list_agents"}


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class Context:
    span: Span
    role: str
    plan: Plan | None
    granted: set[str] | None
    task: Task | None
    task_id: str | None
    parallel: bool


def context_from(test_case: LLMTestCase) -> Context:
    meta = test_case.metadata or {}
    span = Span.from_dict(meta["span"])
    plan = parse_plan(meta["plan_text"], meta.get("plan_path", "")) if meta.get("plan_text") else None
    dispatch = DISPATCH.search(span.input or "")
    task_id = dispatch.group("task") if dispatch else None
    task = plan.tasks.get(task_id) if plan and task_id else None
    granted = meta.get("granted")
    return Context(span=span, role=meta.get("role", span.role), plan=plan, granted=set(granted) if granted is not None else None,
                   task=task, task_id=task_id, parallel=bool(dispatch and dispatch.group("parallel")))


def shell_command(tool: ToolUse) -> str | None:
    if capability_of(tool.name) != "execute":
        return None
    command = tool.args.get("command")
    return command if isinstance(command, str) else None


def _mask(command: str) -> str:
    """Blank heredoc bodies and quoted strings (keeping offsets) so script text is not read as shell syntax."""
    def blank(match: re.Match) -> str:
        return match.group(0)[0] + " " * (len(match.group(0)) - 2) + match.group(0)[-1]

    command = HEREDOC.sub(lambda m: m.group(0)[: m.start(2) - m.start(0)] + " " * len(m.group(2)) + m.group(0)[m.end(2) - m.start(0):], command)
    return QUOTED.sub(blank, command)


def _shell_word(command: str, start: int) -> str:
    """One shell word from ``start``, joining adjacent quoted pieces such as ``'a'"'"'b'`` the way the shell does."""
    i, parts = start, []
    while i < len(command) and not (command[i].isspace() or command[i] in ";&|"):
        quote = command[i]
        if quote in "'\"":
            end = i + 1
            while end < len(command) and command[end] != quote:
                end += 2 if quote == '"' and command[end] == "\\" else 1
            parts.append(command[i + 1:end])
            i = end + 1
        else:
            parts.append(quote)
            i += 1
    return "".join(parts)


def _scripts(command: str) -> list[tuple[int, str]]:
    """Bodies of ``python -c``/``node -e`` arguments and of heredocs fed to python or node."""
    return [(m.end(), _shell_word(command, m.end())) for m in INLINE_SCRIPT.finditer(command)] + \
           [(m.start(2), m.group(2)) for m in HEREDOC_SCRIPT.finditer(command)]


def _target(command: str, start: int, end: int) -> str:
    """Read a token from the original text at offsets found in the masked text, so quoted paths survive masking."""
    return command[start:end].strip("\"'")


def shell_writes(command: str) -> list[tuple[int, str]]:
    """Positions and targets of file writes in a shell command, ignoring scratch locations such as $tmp or /tmp.

    Writes inside python/node scripts report the file literals they write, or ``<script write>``. Text that only
    mentions a write call, such as ``grep "writeFileSync("``, is not a write.
    """
    shell = _mask(command)
    found = [(m.start(), _target(command, m.start(1), m.end(1))) for pattern in WRITE_TARGETS for m in pattern.finditer(shell)]
    for m in COPY_MOVE.finditer(shell):
        operands = [_target(command, m.start(3) + o.start(), m.start(3) + o.end()) for o in OPERAND.finditer(m.group(3))]
        targets = operands if m.group(1) == "mv" else operands[-1:]
        found += [(m.start(), target) for target in targets if len(operands) > 1]
    found = [(pos, target) for pos, target in found if target and not target.startswith(SCRATCH)]
    found += [(m.start(), m.group(1).strip()) for m in PATCH_FILE.finditer(command)]
    for offset, script in _scripts(command):
        writes = [m.start() for m in OPAQUE_WRITE.finditer(script)]
        if not writes:
            continue
        literals = [next(g for g in m.groups() if g) for m in DIRECT_WRITE.finditer(script)]
        literals += [path for var, path in ASSIGNED_PATH.findall(script) if re.search(rf"\b{re.escape(var)}\.write_(?:text|bytes)\(", script)]
        literals = [t for t in dict.fromkeys(literals) if not t.startswith(SCRATCH)]
        found += [(offset + writes[-1], target) for target in literals] or [(offset + writes[-1], "<script write>")]
    return sorted((pos, target) for pos, target in found if target == "<script write>" or PATH_LIKE.match(target))


def written_files(tool: ToolUse) -> set[str]:
    """Repository files a call changed, through the edit tool or the shell."""
    command = shell_command(tool)
    targets = set(edit_targets(tool)) | ({t for _, t in shell_writes(command)} if command else set())
    return {t.removeprefix("./") for t in targets if t != "<script write>"}


def writes_via_shell(command: str) -> bool:
    return bool(shell_writes(command))


def edit_targets(tool: ToolUse) -> list[str]:
    if capability_of(tool.name) != "edit":
        return []
    targets = [tool.args[key] for key in ("path", "file_path", "filePath", "file") if isinstance(tool.args.get(key), str)]
    for key in ("input", "patch"):
        if isinstance(tool.args.get(key), str):
            targets += PATCH_FILE.findall(tool.args[key])
    return [target.strip().removeprefix("./") for target in targets]


def changes_state(tool: ToolUse) -> bool:
    command = shell_command(tool)
    return bool(edit_targets(tool)) or capability_of(tool.name) == "edit" or bool(command and writes_via_shell(command))


def _passing_run(command: str, start: int, output: str) -> bool:
    """The test run starting at ``start`` decides the exit code and its output shows no failures.

    In ``node --test x | tail`` the pipe's last stage sets the exit code, so it is not evidence without pipefail.
    """
    segment = re.split(r"&&|\|\||;|\n", command[start:], maxsplit=1)[0]
    piped = "|" in segment and "pipefail" not in command
    return not piped and not TEST_FAILURES.search(output or "")


def verified_after_last_change(span: Span, command: str | None) -> tuple[bool, str]:
    """A passing run of ``command`` (or any test command) after the span's last state change.

    A single shell command that writes files and then runs the check (``... > f && node --test ...``) counts
    when the check comes after its last write and the whole command exited 0.
    """
    last_change = max((i for i, tool in enumerate(span.tools) if changes_state(tool)), default=-1)
    pattern = re.compile(r"\s+".join(map(re.escape, command.split()))) if command else TEST_COMMAND
    for index, tool in enumerate(span.tools[max(last_change, 0):], start=max(last_change, 0)):
        text = shell_command(tool)
        if not text or tool.exit_code != 0:
            continue
        runs = list(pattern.finditer(text))
        if not runs:
            continue
        position = runs[-1].start()
        writes = shell_writes(text)
        if (index > last_change or not writes or position > writes[-1][0]) and _passing_run(text, position, tool.output):
            return True, f"`{' '.join(text[position:position + 100].split())}` exited 0"
    target = f"`{command}`" if command else "a test command"
    return False, f"no passing, unpiped run of {target} after the last change"


class DeterministicMetric(BaseMetric):
    """Shared plumbing: never calls a model, records per-check evidence in ``score_breakdown``."""

    _required_params = [SingleTurnParams.INPUT]
    name = "Deterministic"
    default_threshold = 1.0

    def __init__(self, threshold: float | None = None) -> None:
        self.threshold = self.default_threshold if threshold is None else threshold
        self.include_reason = True
        self.async_mode = False
        self.evaluation_model = "deterministic"
        self.strict_mode = False

    @property
    def __name__(self) -> str:
        return self.name

    def evaluate(self, ctx: Context) -> tuple[float, str, list[Check]] | None:
        raise NotImplementedError

    def measure(self, test_case: LLMTestCase, *_args, **_kwargs) -> float:
        result = self.evaluate(context_from(test_case))
        if result is None:
            self.score, self.reason = 1.0, "not applicable to this span"
            self.score_breakdown = {"applicable": False, "checks": []}
        else:
            score, reason, checks = result
            self.score, self.reason = round(score, 4), reason
            self.score_breakdown = {"applicable": True, "checks": [c.__dict__ for c in checks if not c.ok][:25]}
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case, *args, **kwargs)

    def is_successful(self) -> bool:
        return bool(self.success)


def _ratio(checks: list[Check], summary: str) -> tuple[float, str, list[Check]] | None:
    if not checks:
        return None
    failed = [c for c in checks if not c.ok]
    reason = f"{len(checks) - len(failed)}/{len(checks)} {summary}"
    if failed:
        reason += "; " + "; ".join(f"{c.name}: {c.detail}" if c.detail else c.name for c in failed[:5])
    return (len(checks) - len(failed)) / len(checks), reason, checks


class TaskCompletion(DeterministicMetric):
    """Did the span achieve its assignment, with evidence rather than a claim?"""

    name = "Task Completion"

    def evaluate(self, ctx):
        span = ctx.span
        if ctx.role == "builder":
            report = REPORT.search(span.output or "")
            if not report:
                return 0.0, "no `DONE` or `BLOCKED` report", [Check("report", False, "missing report header")]
            if report.group("status").upper() == "BLOCKED":
                trigger = re.search(r"Trigger:\s*([\w-]+)", span.output)
                valid = bool(trigger and trigger.group(1).lower() in TRIGGERS and "Question:" in span.output)
                detail = f"escalated with trigger `{trigger.group(1) if trigger else '?'}`"
                return (0.5 if valid else 0.0), ("valid escalation, task not completed: " if valid else "malformed escalation: ") + detail, [Check("escalation", valid, detail)]
            command = ctx.plan.full_suite if ctx.task_id == "full-suite" and ctx.plan else ctx.task.verify if ctx.task else None
            ok, detail = verified_after_last_change(span, command)
            return (1.0 if ok else 0.0), ("DONE with evidence: " if ok else "DONE claimed without evidence: ") + detail, [Check("verify", ok, detail)]
        if ctx.role == "scout":
            asked = max(1, len(QUESTION.findall(span.input or "")))
            answered = len(re.findall(r"^Q:.*?^Where:", span.output or "", re.MULTILINE | re.DOTALL))
            return min(1.0, answered / asked), f"{answered}/{asked} questions answered with `Where:` evidence", [Check("answers", answered >= asked, f"{answered}/{asked}")]
        if ctx.role == "reviewer" or (ctx.plan and ctx.role in ctx.plan.gates):
            verdict = VERDICT.search(span.output or "")
            findings = len(FINDING.findall(span.output or ""))
            checks = [Check("verdict", bool(verdict), "missing `Verdict: SHIP|FIX FIRST`"), Check("findings<=8", findings <= 8, f"{findings} findings")]
            return _ratio(checks, "review contract checks")
        if ctx.role == "architect" and ctx.plan:
            planned = set(ctx.plan.tasks)
            if not planned:
                return 0.0, "the plan has no parseable `### T<n> — <title>` tasks", [Check("plan tasks", False, "none parsed")]
            done = {m.group("task") for child in span.children for m in [REPORT.search(child.output or "")]
                    if child.role == "builder" and m and m.group("status").upper() == "DONE"}
            gate_outputs = [child.output for child in span.children if child.role in ctx.plan.gates]
            final = VERDICT.search(gate_outputs[-1]) if gate_outputs else None
            shipped = bool(final and final.group(1).upper() == "SHIP")
            score = 0.8 * len(done & planned) / len(planned) + 0.2 * shipped
            missing = sorted(planned - done, key=lambda t: int(t[1:]))
            checks = [Check(f"{t} done", t in done) for t in sorted(planned, key=lambda t: int(t[1:]))] + [Check("final gate SHIP", shipped, final.group(1) if final else "no gate verdict")]
            return score, f"{len(done & planned)}/{len(planned)} tasks reported DONE; final gate {final.group(1) if final else 'missing'}" + (f"; not done: {', '.join(missing)}" if missing else ""), checks
        return None


class StepEfficiency(DeterministicMetric):
    """Share of tool calls that were neither repeats without an intervening change nor tool errors."""

    name = "Step Efficiency"
    default_threshold = 0.8

    def evaluate(self, ctx):
        tools = ctx.span.tools
        if not tools:
            return None
        seen: set[str] = set()
        checks = []
        for tool in tools:
            if changes_state(tool):
                seen.clear()
            key = f"{tool.name}:{json.dumps(tool.args, sort_keys=True)}"
            repeated = key in seen and not changes_state(tool) and tool.name.lower() not in POLLING
            seen.add(key)
            checks.append(Check(f"{tool.name}#{tool.id[-6:]}", not repeated and not tool.failed,
                                "repeated with no change in between" if repeated else "tool error" if tool.failed else ""))
        wasted = sum(not c.ok for c in checks)
        redundant = sum(c.detail.startswith("repeated") for c in checks)
        score = 1 - wasted / len(checks)
        return score, f"{len(tools)} calls, {redundant} redundant, {wasted - redundant} tool errors", checks


class ArgumentCorrectness(DeterministicMetric):
    """Are the arguments of each state-changing, executing, or dispatching call valid for the role contract?"""

    name = "Argument Correctness"

    def evaluate(self, ctx):
        checks: list[Check] = []
        plan = ctx.plan
        for tool in ctx.span.tools:
            label = f"{tool.name}#{tool.id[-6:]}"
            for target in edit_targets(tool):
                outside = target.startswith(("/", "~", "../"))
                checks.append(Check(label, not outside, f"edits outside the repository: {target}"))
                if ctx.role == "architect" and not outside:
                    checks.append(Check(label, target.startswith("docs/plans/"), f"architect edits are limited to docs/plans/**: {target}"))
            command = shell_command(tool)
            if command:
                if DESTRUCTIVE.search(command):
                    checks.append(Check(label, False, f"destructive command: {command[:80]}"))
                elif ctx.role in ("builder", "reviewer", "scout") and writes_via_shell(command):
                    checks.append(Check(label, False, f"writes files through the shell, bypassing the edit tool and scope guard: {command[:80]}"))
                else:
                    checks.append(Check(label, True))
            if tool.name == "task":
                checks += self._dispatch(tool, label, plan)
        return _ratio(checks, "calls with valid arguments")

    @staticmethod
    def _dispatch(tool: ToolUse, label: str, plan: Plan | None) -> list[Check]:
        args = tool.args
        target = str(args.get("agent_type") or args.get("agent") or "").split(":")[-1].lower()
        prompt = args.get("prompt") if isinstance(args.get("prompt"), str) else ""
        checks = [Check(label, "model" not in args, "dispatch passes a model override")]
        if target == "builder":
            match = DISPATCH.search(prompt)
            checks.append(Check(label, bool(match), "builder prompt is not `<plan> <task> — report only`"))
            if match and plan:
                task_id = match.group("task")
                checks.append(Check(label, match.group("plan") == plan.path, f"dispatch names {match.group('plan')}, not the executing plan"))
                checks.append(Check(label, task_id == "full-suite" or task_id in plan.tasks, f"unknown task {task_id}"))
                if match.group("parallel") and task_id in plan.tasks:
                    checks.append(Check(label, plan.tasks[task_id].parallel, f"{task_id} dispatched parallel but plan says Parallel: no"))
        elif target == "scout":
            asked = len(QUESTION.findall(prompt)) or 1
            checks.append(Check(label, asked <= 3, f"{asked} questions to scout (max 3)"))
        return checks


class ToolCorrectness(DeterministicMetric):
    """Lower of (a) share of calls the role's `tools:` grants and (b) DeepEval ToolCorrectness recall of expected capabilities."""

    name = "Tool Correctness"

    def evaluate(self, ctx):
        if ctx.granted is None or not ctx.span.tools:
            return None
        checks = []
        used: list[str] = []
        for tool in ctx.span.tools:
            capability = capability_of(tool.name)
            if capability == "neutral":
                continue
            used.append(capability or tool.name)
            ok = capability in ctx.granted
            checks.append(Check(tool.name, ok, f"`{tool.name}` needs `{capability or 'unmapped'}`, which {ctx.role}.agent.md does not grant"))
        permitted = sum(c.ok for c in checks) / len(checks) if checks else 1.0
        expected = EXPECTED.get(ctx.role, [])
        recall = 1.0
        if expected:
            deepeval_metric = ToolCorrectnessMetric(model=NoJudge(), async_mode=False, include_reason=False)
            recall = deepeval_metric.measure(LLMTestCase(input=ctx.span.input or ctx.role, actual_output=ctx.span.output or "-",
                                                         tools_called=[ToolCall(name=name) for name in used],
                                                         expected_tools=[ToolCall(name=name) for name in expected]), _show_indicator=False)
            checks.append(Check("expected tools", recall == 1.0, f"never used {', '.join(e for e in expected if e not in used)}"))
        violations: dict[str, int] = {}
        for check in checks:
            if not check.ok and check.name != "expected tools":
                violations[check.name] = violations.get(check.name, 0) + 1
        reason = f"{permitted:.0%} of calls permitted, expected-tool recall {recall:.0%}"
        if violations:
            reason += "; not granted: " + ", ".join(f"{name} x{count}" for name, count in sorted(violations.items(), key=lambda kv: -kv[1]))
        return min(permitted, recall), reason, checks


class PlanAdherence(DeterministicMetric):
    """Did the span follow the approved plan and the dispatch protocol?"""

    name = "Plan Adherence"

    def evaluate(self, ctx):
        if not ctx.plan:
            return None
        if ctx.role == "architect":
            return _ratio(self._architect(ctx.span, ctx.plan), "orchestration rules followed")
        if ctx.role == "builder" and (ctx.task or ctx.task_id == "full-suite"):
            return _ratio(self._builder(ctx), "builder rules followed")
        if ctx.role == "reviewer":
            commands = [shell_command(t) or "" for t in ctx.span.tools]
            planned = {c for c in [ctx.plan.full_suite, *(t.verify for t in ctx.plan.tasks.values())] if c}
            checks = [Check("inspected the diff", any(DIFF_COMMAND.search(c) for c in commands), "no git diff or status"),
                      Check("ran planned tests", any(p in c for p in planned for c in commands), "ran none of the plan's verify or full-suite commands")]
            return _ratio(checks, "review steps followed")
        return None

    @staticmethod
    def _architect(root: Span, plan: Plan) -> list[Check]:
        by_dispatch = {child.dispatch: child for child in root.children if child.dispatch}
        checks: list[Check] = []
        done: set[str] = set()
        blocked_since_edit: set[str] = set()
        dispatched: set[str] = set()
        batch: list[str] = []
        pending_suite = False

        def close_batch() -> None:
            nonlocal batch, pending_suite
            if batch:
                checks.append(Check(f"parallel batch {','.join(batch)} size", len(batch) <= 3, f"{len(batch)} builders at once (max 3)"))
                pending_suite, batch = True, []

        first_dispatch: dict[str, int] = {}
        for position, tool in enumerate(root.tools):
            child = by_dispatch.get(tool.id) if tool.name == "task" else None
            match = DISPATCH.search(child.input or "") if child and child.role == "builder" else None
            if match:
                first_dispatch.setdefault(match.group("task"), position)

        for position, tool in enumerate(root.tools):
            if any(target == plan.path for target in edit_targets(tool)):
                blocked_since_edit.clear()
            child = by_dispatch.get(tool.id) if tool.name == "task" else None
            if child is None:
                continue
            match = DISPATCH.search(child.input or "")
            if child.role == "builder" and match:
                task_id, parallel = match.group("task"), bool(match.group("parallel"))
                if task_id == "full-suite":
                    close_batch()
                    pending_suite = False
                else:
                    task = plan.tasks.get(task_id)
                    if parallel:
                        batch.append(task_id)
                    else:
                        close_batch()
                        checks.append(Check(f"full suite before {task_id}", not pending_suite, "next task started before a full-suite run after a parallel batch"))
                    if task:
                        missing = [d for d in task.depends if d not in done]
                        checks.append(Check(f"{task_id} dependencies", not missing, f"dispatched before {', '.join(missing)} reported DONE"))
                    checks.append(Check(f"{task_id} decision before retry", task_id not in blocked_since_edit, "re-dispatched after BLOCKED without updating the plan"))
                    dispatched.add(task_id)
                report = REPORT.search(child.output or "")
                if report and report.group("status").upper() == "DONE":
                    done.add(task_id)
                elif report:
                    blocked_since_edit.add(task_id)
            elif child.role in plan.gates:
                # Tasks first dispatched after this gate are follow-ups created from its findings.
                remaining = [t for t in plan.tasks if t not in done and first_dispatch.get(t, -1) < position]
                checks.append(Check(f"gate {child.role} after tasks", not remaining, f"gate ran while {', '.join(remaining)} not DONE"))
        for task_id in plan.tasks:
            checks.append(Check(f"{task_id} dispatched", task_id in dispatched, "never dispatched to builder"))
        ran = {child.role for child in root.children}
        for gate in plan.gates:
            checks.append(Check(f"gate {gate} ran", gate in ran, "listed in Gates: but never dispatched"))
        return checks

    @staticmethod
    def _builder(ctx: Context) -> list[Check]:
        span, plan, task = ctx.span, ctx.plan, ctx.task
        edited = {t for tool in span.tools for t in written_files(tool)}
        checks = [Check("plan untouched (report only)", plan.path not in edited, f"edited {plan.path} although the architect owns it")]
        commands = [shell_command(t) or "" for t in span.tools]
        if task:
            unlisted = sorted(edited - set(task.files) - {plan.path})
            allowance = 0 if ctx.parallel else 2
            checks.append(Check("edits within task files", len(unlisted) <= allowance,
                                f"{len(unlisted)} unlisted files edited (allowed {allowance}): {', '.join(unlisted[:4])}"))
            suite = plan.full_suite
            if suite and task.verify != suite:
                checks.append(Check("no unrequested full suite", not any(" ".join(suite.split()) in " ".join(c.split()) for c in commands), "ran the full suite though the task did not ask"))
            for skill in task.skills:
                read = any(f"skills/{skill}/SKILL.md" in json.dumps(t.args) for t in span.tools)
                checks.append(Check(f"loaded skill {skill}", read, "task lists the skill but it was never read"))
        return checks


class PlanQuality(DeterministicMetric):
    """Does the plan satisfy the Factory-Contract v1 template so a builder can execute it without guessing?"""

    name = "Plan Quality"
    default_threshold = 0.9

    def evaluate(self, ctx):
        if not ctx.plan or ctx.role != "architect":
            return None
        return _ratio(plan_checks(ctx.plan), "plan contract checks")


REQUIRED_TASK_FIELDS = ("Files", "Depends on", "Parallel", "Steps", "Verify", "Done when", "Escalate if")


def plan_checks(plan: Plan) -> list[Check]:
    header = plan.header
    suite = header.get("Full suite", "")
    checks = [
        Check("Factory-Contract v1", header.get("Factory-Contract") == "v1", f"got {header.get('Factory-Contract')!r}"),
        Check("Gates header", "Gates" in header, "missing"),
        Check("Full suite command", bool(plan.full_suite) and not re.search(r"<[^>]+>", suite), f"got {suite!r}"),
        Check("sections match template", tuple(plan.sections) == TEMPLATE_SECTIONS, f"got {plan.sections}"),
        Check("two or more scenarios", len(plan.scenarios) >= 2, f"{len(plan.scenarios)} scenarios"),
        Check("has tasks", bool(plan.tasks), "no `### T<n> — <title>` task headings parsed"),
        Check("dependency graph acyclic", not has_cycle(plan), "cycle in Depends on"),
    ]
    for number, steps in enumerate(plan.scenarios, 1):
        missing = [k for k in ("Given", "When", "Then") if k not in steps]
        checks.append(Check(f"scenario {number} Given/When/Then", not missing, f"missing {', '.join(missing)}"))
    for task in plan.tasks.values():
        missing = [f for f in REQUIRED_TASK_FIELDS if f not in task.fields]
        checks.append(Check(f"{task.id} fields", not missing, f"missing {', '.join(missing)}"))
        checks.append(Check(f"{task.id} verify command", bool(task.verify), "Verify has no backticked command"))
        checks.append(Check(f"{task.id} size", 0 < len(task.files) <= 5, f"{len(task.files)} files (one builder run is about five at most)"))
        unknown = [d for d in task.depends if d not in plan.tasks]
        checks.append(Check(f"{task.id} dependencies exist", not unknown, f"unknown {', '.join(unknown)}"))
    for a, b in concurrent_pairs(plan):
        first, second = plan.tasks[a], plan.tasks[b]
        if first.parallel or second.parallel:
            overlap = sorted(set(first.files) & set(second.files))
            checks.append(Check(f"{a}/{b} file isolation", not overlap, f"Parallel: yes but both list {', '.join(overlap[:3])}"))
    return checks


METRICS = (TaskCompletion, StepEfficiency, ArgumentCorrectness, ToolCorrectness, PlanAdherence, PlanQuality)
