"""Parser for ``Factory-Contract: v1`` plan files (see docs/plans/_TEMPLATE.plan.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TEMPLATE_SECTIONS = (
    "Goal",
    "Context map",
    "Constraints and non-goals",
    "Acceptance criteria",
    "Interfaces and contracts",
    "Tasks",
    "Escalations",
    "Decision log",
    "Progress log",
)
TASK_HEADING = re.compile(r"^### (T\d+)\s*[—–-]\s*(.+)$")
SECTION_HEADING = re.compile(r"^## (?:\d+\.\s*)?(.+?)\s*$")
FIELD = re.compile(r"^- ([A-Z][\w ]*?):\s*(.*)$")
BACKTICKS = re.compile(r"`([^`]+)`")
TASK_ID = re.compile(r"\bT\d+\b")
PLACEHOLDER = re.compile(r"<[^>]+>")


@dataclass
class Task:
    id: str
    title: str
    files: list[str] = field(default_factory=list)
    depends: list[str] = field(default_factory=list)
    parallel: bool = False
    skills: list[str] = field(default_factory=list)
    steps: int = 0
    verify: str | None = None
    fields: set[str] = field(default_factory=set)
    done: bool = False


@dataclass
class Plan:
    path: str
    text: str
    header: dict[str, str]
    sections: list[str]
    scenarios: list[list[str]]
    tasks: dict[str, Task]

    @property
    def full_suite(self) -> str | None:
        found = BACKTICKS.findall(self.header.get("Full suite", ""))
        return found[0] if found else None

    @property
    def gates(self) -> list[str]:
        raw = self.header.get("Gates", "reviewer")
        return [gate.strip().lower() for gate in raw.split(",") if gate.strip()] or ["reviewer"]


def parse_plan(text: str, path: str = "") -> Plan:
    header: dict[str, str] = {}
    sections: list[str] = []
    scenarios: list[list[str]] = []
    tasks: dict[str, Task] = {}
    task: Task | None = None
    in_steps = False
    fence: str | None = None

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            fence = (stripped[3:].strip() or "code") if fence is None else None
            continue
        if fence == "gherkin":
            if stripped.startswith("Scenario"):
                scenarios.append([])
            elif scenarios and stripped.split(" ", 1)[0] in ("Given", "When", "Then", "And", "But"):
                scenarios[-1].append(stripped.split(" ", 1)[0])
            continue
        if fence:
            continue
        if not sections and not line.startswith("#"):
            match = re.match(r"^([A-Z][\w -]*?):\s*(.+)$", stripped)
            if match:
                header[match.group(1)] = match.group(2)
        if section := SECTION_HEADING.match(line):
            sections.append(section.group(1))
            task = None
            continue
        if heading := TASK_HEADING.match(line):
            task = tasks.setdefault(heading.group(1), Task(id=heading.group(1), title=heading.group(2)))
            in_steps = False
            continue
        if task is None:
            continue
        if re.match(rf"^- \[[xX ]\] {task.id} done", stripped):
            task.done = stripped[3] in "xX"
            continue
        if fld := FIELD.match(stripped):
            name, value = fld.group(1), fld.group(2)
            task.fields.add(name)
            in_steps = name == "Steps"
            if name == "Files":
                task.files = BACKTICKS.findall(value)
            elif name == "Depends on":
                task.depends = TASK_ID.findall(value)
            elif name == "Parallel":
                task.parallel = value.strip().lower().startswith("yes")
            elif name == "Skills":
                task.skills = [s.strip() for s in value.split(",") if s.strip() and not PLACEHOLDER.search(s)]
            elif name == "Verify":
                found = BACKTICKS.findall(value)
                task.verify = found[0] if found else None
        elif in_steps and re.match(r"^\d+\.\s", stripped):
            task.steps += 1
    return Plan(path=path, text=text, header=header, sections=sections, scenarios=scenarios, tasks=tasks)


def concurrent_pairs(plan: Plan) -> list[tuple[str, str]]:
    """Task pairs with no dependency path between them, so they could run at the same time."""
    ancestors: dict[str, set[str]] = {}

    def up(task_id: str, seen: frozenset[str] = frozenset()) -> set[str]:
        if task_id in ancestors:
            return ancestors[task_id]
        found: set[str] = set()
        for dep in plan.tasks.get(task_id, Task(task_id, "")).depends:
            if dep not in seen:
                found |= {dep} | up(dep, seen | {task_id})
        ancestors[task_id] = found
        return found

    ids = sorted(plan.tasks, key=lambda t: int(t[1:]))
    return [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:] if a not in up(b) and b not in up(a)]


def has_cycle(plan: Plan) -> bool:
    state: dict[str, int] = {}

    def visit(task_id: str) -> bool:
        if state.get(task_id) == 1:
            return True
        if state.get(task_id) == 2:
            return False
        state[task_id] = 1
        if any(visit(dep) for dep in plan.tasks.get(task_id, Task(task_id, "")).depends if dep in plan.tasks):
            return True
        state[task_id] = 2
        return False

    return any(visit(task_id) for task_id in plan.tasks)
