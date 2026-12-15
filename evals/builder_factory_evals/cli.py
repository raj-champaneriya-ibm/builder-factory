"""Command line: import traces, record a baseline, and gate regressions."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .judge import configured_judge
from .roles import load_role_tools
from .suite import baseline_document, compare, score, table
from .trace import Run, load_copilot_session, load_recorder

REPO_ROOT = Path(__file__).resolve().parents[2]


def _attach_plan(run: Run, repo_root: Path, plan: str | None) -> None:
    run.plan = plan or run.plan
    if run.plan and (repo_root / run.plan).is_file():
        run.plan_text = (repo_root / run.plan).read_text(encoding="utf-8")


def _evaluate(args) -> tuple[Run, dict, str]:
    run = Run.load(Path(args.trace))
    if args.plan:
        _attach_plan(run, Path(args.repo_root), args.plan)
    granted = load_role_tools(Path(args.repo_root) / "com.github.copilot" / "agents")
    label, judge = configured_judge(args.judge)
    rows = score(run, granted, judge)
    return run, baseline_document(run, rows, label, str(args.trace), granted), label


def cmd_import_session(args) -> int:
    run = load_copilot_session(Path(args.events), Path(args.repo_root), start=args.start, name=args.name)
    _attach_plan(run, Path(args.repo_root), args.plan)
    run.save(Path(args.out))
    print(f"wrote {args.out}: {len(list(run.root.walk())) - 1} subagent spans, plan {run.plan or 'none'}")
    return 0


def cmd_import_recorder(args) -> int:
    run = load_recorder(Path(args.jsonl), name=args.name, repo_root=Path(args.repo_root))
    _attach_plan(run, Path(args.repo_root), args.plan)
    run.save(Path(args.out))
    print(f"wrote {args.out}: {len(run.root.children)} spans")
    return 0


def cmd_baseline(args) -> int:
    _run, document, label = _evaluate(args)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"judge: {label}\n")
    for layer in document["summary"]:
        print(table(document["summary"], layer) + "\n")
    print(f"wrote {out}")
    return 0


def cmd_compare(args) -> int:
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    _run, current, _label = _evaluate(args)
    code, messages = compare(baseline, current, args.tolerance)
    for message in messages:
        print(message)
    print({0: "PASS", 1: "REGRESSION", 2: "SKIPPED (not a pass)"}[code])
    if args.report:
        Path(args.report).write_text(json.dumps(current, indent=1) + "\n", encoding="utf-8")
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="builder_factory_evals", description=__doc__)
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("import-session", help="normalize a Copilot host events.jsonl into a trace fixture")
    p.add_argument("events")
    p.add_argument("--out", required=True)
    p.add_argument("--start", help="regex for the user message that starts the run (default: 'execute ... .plan.md')")
    p.add_argument("--plan", help="plan path relative to the repository root (default: from the start message)")
    p.add_argument("--name")
    p.set_defaults(func=cmd_import_session)

    p = sub.add_parser("import-recorder", help="normalize scripts/record-trace.mjs JSONL into a trace fixture")
    p.add_argument("jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--plan")
    p.add_argument("--name")
    p.set_defaults(func=cmd_import_recorder)

    for name, func, text in (("baseline", cmd_baseline, "score a trace and write a baseline"), ("compare", cmd_compare, "score a trace and compare with a baseline")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--trace", required=True)
        p.add_argument("--plan", help="override the plan recorded in the trace")
        p.add_argument("--judge", help="none, azure, ollama, or openai (default: BF_EVAL_JUDGE or none)")
        if name == "baseline":
            p.add_argument("--out", required=True)
        else:
            p.add_argument("--baseline", required=True)
            p.add_argument("--tolerance", type=float, default=0.05)
            p.add_argument("--report", help="write the current scores to this file")
        p.set_defaults(func=func)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
