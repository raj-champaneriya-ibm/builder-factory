"""Normalized agent traces and loaders for Copilot host event logs and the recorder hook."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

MAX_ARG = 400
COMMAND_HEAD = 1200
COMMAND_TAIL = 600
TOOL_TAIL = 300
MAX_REPORT = 4000
EXIT_CODE = re.compile(r"(?:exited|completed) with exit code (-?\d+)")
EXECUTE_PLAN = re.compile(r"\bexecute\b.*?([\w./-]+\.plan\.md)", re.IGNORECASE | re.DOTALL)
ROLE_PREFIX = re.compile(r"^[^:]+:")


@dataclass
class ToolUse:
    id: str
    name: str
    args: dict[str, Any]
    ok: bool | None = None
    exit_code: int | None = None
    output: str = ""

    @property
    def failed(self) -> bool:
        """The tool itself failed; a command exiting non-zero is a result, not a tool failure."""
        return self.ok is False


@dataclass
class Span:
    id: str
    role: str
    name: str
    input: str = ""
    output: str = ""
    model: str | None = None
    dispatch: str | None = None
    tools: list[ToolUse] = field(default_factory=list)
    children: list[Span] = field(default_factory=list)

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Span:
        return cls(
            **{k: v for k, v in data.items() if k not in ("tools", "children")},
            tools=[ToolUse(**tool) for tool in data.get("tools", [])],
            children=[cls.from_dict(child) for child in data.get("children", [])],
        )


@dataclass
class Run:
    name: str
    plan: str | None
    root: Span
    source: str = ""
    plan_text: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"schema": "builder-factory-evals/trace@1", **asdict(self)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Run:
        return cls(name=data["name"], plan=data.get("plan"), root=Span.from_dict(data["root"]), source=data.get("source", ""),
                   plan_text=data.get("plan_text"))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Run:
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


def role_of(name: str) -> str:
    return ROLE_PREFIX.sub("", (name or "").strip()).lower() or "unknown"


class _Scrubber:
    """Make traces portable and safe to commit: repository-relative paths, no home directory, bounded strings."""

    def __init__(self, repo_root: Path | None) -> None:
        self.prefixes = [f"{repo_root.resolve()}/"] if repo_root else []
        self.home = str(Path.home())
        name = re.escape(Path.home().name)
        # Only path segments and `ls -l` owner columns; a bare-word replace would turn a user named `node` into `user --test`.
        self.user = re.compile(rf"(?<=/Users/){name}\b|(?<=/home/){name}\b|(?<=\s){name}(?=\s+\S+\s+\d+\s)")

    def text(self, value: str, limit: int | None = None, tail: bool = False) -> str:
        for prefix in self.prefixes:
            value = value.replace(prefix, "")
        value = self.user.sub("user", value.replace(self.home, "~"))
        if limit is not None and len(value) > limit:
            value = value[-limit:] if tail else value[:limit]
        return value

    def args(self, value: Any, key: str = "") -> Any:
        if isinstance(value, str):
            value = self.text(value)
            if len(value) <= MAX_ARG:
                return value
            digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
            if key == "command" and len(value) > COMMAND_HEAD + COMMAND_TAIL:
                # Keep the write redirections at the start and the chained test run at the end; drop file bodies.
                return f"{value[:COMMAND_HEAD]}\n…[{len(value)} chars, sha256 {digest[:16]}]…\n{value[-COMMAND_TAIL:]}"
            if key == "command":
                return value
            return {"redacted": True, "length": len(value), "sha256": digest}
        if isinstance(value, list):
            return [self.args(item, key) for item in value]
        if isinstance(value, dict):
            return {name: self.args(item, name) for name, item in value.items()}
        return value


def _result_text(data: dict[str, Any]) -> str:
    result = data.get("result")
    if isinstance(result, dict):
        return str(result.get("content") or result.get("detailedContent") or "")
    return "" if result is None else str(result)


def _exit_code(text: str) -> int | None:
    found = EXIT_CODE.findall(text)
    return int(found[-1]) if found else None


def load_copilot_session(events_path: Path, repo_root: Path | None = None, start: str | None = None, name: str | None = None) -> Run:
    """Build a Run from a Copilot host ``events.jsonl``.

    The root span is the main agent from the user message that asked to execute a plan (or ``start``)
    until the next user message; each dispatched subagent becomes a child span.
    """
    events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    scrub = _Scrubber(repo_root)
    main_messages = [i for i, e in enumerate(events) if e["type"] == "user.message" and "agentId" not in e]
    pattern = re.compile(start, re.IGNORECASE) if start else EXECUTE_PLAN
    begin = next((i for i in main_messages if pattern.search(events[i]["data"].get("content", ""))), None)
    if begin is None:
        raise ValueError(f"no user message matching {pattern.pattern!r} in {events_path}")
    end = next((i for i in main_messages if i > begin), len(events))
    window = events[begin:end]
    request = scrub.text(events[begin]["data"].get("content", ""))
    plan_match = EXECUTE_PLAN.search(request)

    completions = {e["data"]["toolCallId"]: e["data"] for e in window if e["type"] == "tool.execution_complete"}
    root = Span(id="root", role="architect", name="main", input=scrub.text(request, MAX_REPORT))
    spans: dict[str, Span] = {}
    dispatch_span: dict[str, Span] = {}
    prompts: dict[str, str] = {}

    for event in window:
        kind, data = event["type"], event["data"]
        if kind == "subagent.started":
            span = Span(id=event["agentId"], role=role_of(data.get("agentDisplayName") or data.get("agentName", "")),
                        name=data.get("agentDisplayName") or data.get("agentName", ""), model=data.get("model"),
                        dispatch=data.get("toolCallId"))
            spans[event["agentId"]] = span
            dispatch_span[data.get("toolCallId", "")] = span
            root.children.append(span)
        elif kind == "tool.execution_start":
            owner = spans.get(event.get("agentId"), root) if "agentId" in event else root
            done = completions.get(data["toolCallId"], {})
            text = _result_text(done)
            owner.tools.append(ToolUse(
                id=data["toolCallId"], name=data["toolName"], args=scrub.args(data.get("arguments") or {}),
                ok=done.get("success"), exit_code=_exit_code(text), output=scrub.text(text, TOOL_TAIL, tail=True),
            ))
            if owner is root and root.model is None:
                root.model = data.get("model")
            if data["toolName"] == "task":
                prompts[data["toolCallId"]] = str((data.get("arguments") or {}).get("prompt", ""))
        elif kind == "assistant.message" and "agentId" not in event and data.get("content"):
            root.output = scrub.text(data["content"], MAX_REPORT)

    for call_id, span in dispatch_span.items():
        span.input = scrub.text(prompts.get(call_id, ""), MAX_REPORT)
        span.output = scrub.text(_result_text(completions.get(call_id, {})), MAX_REPORT)
    return Run(name=name or events_path.parent.name, plan=plan_match.group(1) if plan_match else None, root=root, source="copilot-events")


def load_recorder(jsonl_path: Path, plan: str | None = None, name: str | None = None, repo_root: Path | None = None) -> Run:
    """Build a Run from ``scripts/record-trace.mjs`` output. Consecutive calls by the same agent form one span."""
    scrub = _Scrubber(repo_root)
    root = Span(id="root", role="architect", name="main")
    current: Span | None = None
    for number, line in enumerate(jsonl_path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        record = json.loads(line)
        result = record.get("result") or {}
        tail = scrub.text(result.get("tail") or "", TOOL_TAIL, tail=True)
        tool = ToolUse(id=f"r{number}", name=record["tool"], args=scrub.args(record.get("args") or {}),
                       ok=None if result.get("type") is None else result["type"] == "success",
                       exit_code=_exit_code(tail), output=tail)
        role = role_of(record.get("agent") or "")
        if role in ("unknown", "architect"):
            root.tools.append(tool)
            current = None
            continue
        if current is None or current.role != role:
            current = Span(id=f"{role}-{len(root.children) + 1}", role=role, name=role)
            root.children.append(current)
        current.tools.append(tool)
    return Run(name=name or jsonl_path.stem, plan=plan, root=root, source="recorder")
