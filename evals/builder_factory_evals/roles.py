"""Role contracts derived from the packaged agent files plus host tool-name mapping."""

from __future__ import annotations

import re
from pathlib import Path

ROLES = ("architect", "scout", "builder", "reviewer")

# Host tool names grouped into the capability names used in agent frontmatter `tools:`.
CAPABILITY = {
    "read": {"view", "read", "read_file", "readfile", "list_dir", "problems"},
    "search": {"glob", "grep", "rg", "search", "semantic_search", "file_search", "lexical_code_search"},
    "edit": {"edit", "create", "apply_patch", "write", "write_file", "str_replace", "insert_edit_into_file", "inserteditintofile"},
    "execute": {"bash", "powershell", "shell", "run_in_terminal", "read_bash", "write_bash", "stop_bash", "list_bash", "runtests"},
    "agent": {"task", "read_agent", "write_agent", "list_agents", "runsubagent"},
    "todo": {"sql", "todo", "manage_todo_list", "update_todo"},
    "web": {"web_fetch", "fetch", "fetch_webpage"},
}
# Host conversation tools that no frontmatter grants or denies.
NEUTRAL = {"report_intent", "ask_user", "add_artifact_or_reference", "store_memory", "vote_memory", "skill", "tool_search_tool", "task_complete"}

# Each role must use at least these capabilities to do its job (DeepEval ToolCorrectness expected_tools).
EXPECTED = {
    "architect": ["agent"],
    "scout": ["search"],
    "builder": ["execute"],
    "reviewer": ["execute"],
}

TOOLS_LINE = re.compile(r"^tools:\s*\[(.*)\]\s*$", re.MULTILINE)


def capability_of(tool: str) -> str | None:
    name = tool.lower()
    if name in NEUTRAL:
        return "neutral"
    return next((cap for cap, names in CAPABILITY.items() if name in names), None)


def load_role_tools(agents_dir: Path) -> dict[str, set[str]]:
    """Read `tools:` from com.github.copilot/agents/<role>.agent.md."""
    granted: dict[str, set[str]] = {}
    for path in sorted(agents_dir.glob("*.agent.md")):
        match = TOOLS_LINE.search(path.read_text(encoding="utf-8"))
        if match:
            granted[path.name.removesuffix(".agent.md")] = {t.strip().strip("'\"") for t in match.group(1).split(",") if t.strip()}
    return granted
