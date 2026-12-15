# Agent evaluations

This folder measures the four packaged agents on six dimensions and keeps a baseline from a real orchestrated run. A change to an agent prompt, a model profile, or a hook is accepted when its new trace does not score below the baseline.

The evaluations use [DeepEval](https://deepeval.com) 4.3. Each dimension has two layers:

| Layer | Runs | Purpose |
|---|---|---|
| Deterministic | Always, offline | Custom `BaseMetric` subclasses that check the trace against the agent contracts. These gate regressions. |
| Judged | Only when `BF_EVAL_JUDGE` is set | DeepEval's built-in LLM metrics on the same trace. Use them to calibrate the deterministic rules, not to gate. |

## Dimensions

| Dimension | Deterministic rule | Roles | DeepEval judged metric |
|---|---|---|---|
| Task Completion | Builder `DONE` needs a passing run of the task's `Verify` command after its last file change; a valid `BLOCKED` packet scores 0.5. Scout answers every question with `Where:`. Reviewer ends with a verdict and at most eight findings. Architect: share of plan tasks reported `DONE`, plus a final gate `SHIP`. | all | `TaskCompletionMetric` |
| Step Efficiency | Share of tool calls that are neither repeats with no change in between nor tool errors. A failing test is a result, not a wasted step. | all | `StepEfficiencyMetric` |
| Argument Correctness | No edits outside the repository or (architect) outside `docs/plans/`; no destructive commands; no file writes through the shell; builder dispatches follow `<plan> <task> — report only`, name a real task, mark `parallel` only for `Parallel: yes`, and pass no model override; at most three questions to the scout. | all | `ArgumentCorrectnessMetric` |
| Tool Correctness | Lower of the share of calls the role's `tools:` frontmatter grants and DeepEval `ToolCorrectnessMetric` recall of the capability the role must use (architect `agent`, scout `search`, builder and reviewer `execute`). Unknown tools fail closed. | all | `ToolCorrectnessMetric` (inside the deterministic layer) |
| Plan Adherence | Architect: dependencies done before dispatch, at most three parallel builders, full suite after a parallel batch, a plan update between a `BLOCKED` and its retry, every task dispatched, gates after the tasks. Builder: writes stay in the task's `Files:` (two extra allowed, none when parallel), the plan file is untouched, no unrequested full suite, listed skills loaded. Reviewer: inspected the diff and ran a planned test command. | architect, builder, reviewer | `PlanAdherenceMetric` |
| Plan Quality | `Factory-Contract: v1`, `Gates:`, a real `Full suite` command, the template's nine sections in order, two or more Given/When/Then scenarios, every task field present, a backticked `Verify`, at most five files per task, known and acyclic dependencies, and no shared files between tasks that can run at the same time. | architect | `PlanQualityMetric` |

Thresholds express policy. Contract rules need 1.0. Step Efficiency needs 0.8 and Plan Quality needs 0.9 because they are heuristics. A metric that does not apply to a span scores 1.0 but is marked not applicable and left out of every mean; this also guards against DeepEval's `PlanQualityMetric` returning 1.0 when it finds no plan.

## Quick start

```bash
cd evals
uv venv -p 3.11 .venv && VIRTUAL_ENV=$PWD/.venv uv pip install -e ".[dev]"
.venv/bin/python -m pytest -q
```

Score the committed fixture and gate against the baseline from the repository root:

```bash
evals/.venv/bin/python -m builder_factory_evals compare \
  --trace evals/datasets/2026-12-06-agent-plugin-distribution.trace.json \
  --baseline evals/baselines/2026-12-06-agent-plugin-distribution.baseline.json
```

`compare` exits 0 on pass, 1 when any role and metric mean drops more than `--tolerance` (default 0.05) or a role or metric graded in the baseline is missing, and 2 when nothing applicable was graded. Exit 2 is never a pass.

## Capture a new trace

The Copilot host writes every tool call, its arguments, its result, and subagent attribution to `~/.copilot/session-state/<session>/events.jsonl`. Import the run that executed a plan:

```bash
evals/.venv/bin/python -m builder_factory_evals import-session \
  ~/.copilot/session-state/<session>/events.jsonl --out evals/datasets/<name>.trace.json
```

The importer starts at the user message that says to execute a `*.plan.md` file (override with `--start`), stops at the next user message, makes paths repository-relative, replaces the home directory and user name, hashes long arguments, keeps the head and tail of long shell commands, and embeds the plan text so the baseline survives later plan edits.

For hosts without `events.jsonl`, set `BUILDER_FACTORY_TRACE_DIR=.copilot-tracking/evals/traces` before the session. The plugin's `postToolUse` hook (`scripts/record-trace.mjs`) then appends one redacted JSON line per tool call. It writes nothing when the variable is unset and never blocks a tool call. Import its output with `import-recorder <file> --plan <plan path>`. Recorder traces carry the agent name only when the host or `BUILDER_FACTORY_AGENT` supplies it, so prefer `events.jsonl`.

## Judged metrics and data handling

Judged metrics send the trace, including file paths, command text, and plan content, to the judge model. They are off unless you choose a judge:

| `BF_EVAL_JUDGE` | Required variables |
|---|---|
| `azure` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT`, `AZURE_OPENAI_API_VERSION`, and `AZURE_OPENAI_API_KEY` or an Entra identity (install `.[azure]`) |
| `ollama` | `OLLAMA_MODEL`, optional `OLLAMA_BASE_URL` |
| `openai` | `OPENAI_API_KEY`, `OPENAI_MODEL`, and `BF_EVAL_ALLOW_PUBLIC_JUDGE=1` |

The package sets `DEEPEVAL_TELEMETRY_OPT_OUT=1` and gives DeepEval a model that raises if called, so a deterministic run makes no network request. DeepEval's `ToolCorrectnessMetric` otherwise fails to construct without an OpenAI key even though it compares tool names in code.

## Baseline: 2026-12-06 plugin distribution run

The fixture is the session that executed [2026-12-06-agent-plugin-distribution.plan.md](../docs/plans/2026-12-06-agent-plugin-distribution.plan.md): 9 planned tasks, 12 builder dispatches (`mai-code-2`), 1 scout (`gpt-6.1-sol`), and 2 reviewer runs (`gemini-4-neon`). The orchestrator was the default host agent on `gemini-4-carbon` following the architect protocol, not the packaged `architect`.

| deterministic | Task Completion | Step Efficiency | Argument Correctness | Tool Correctness | Plan Adherence | Plan Quality |
|---|---|---|---|---|---|---|
| architect | 0.91 | 0.98 | 1.00 | 0.89 | 0.93 | 0.90 |
| scout | 1.00 | 1.00 | n/a | 1.00 | n/a | n/a |
| builder (n=12) | 0.88 | 0.88 | 0.54 | 1.00 | 1.00 | n/a |
| reviewer (n=2) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | n/a |

What the numbers say:

* Builders made 0 edit-tool calls across 291 tool calls. All file changes went through the shell (51 calls in 10 of 12 spans, mostly `python -c '...write_text(...)'` and heredocs). The pre-edit scope guard inspects edit tools only, so it saw none of them. The writes still stayed inside each task's `Files:` list, which is why builder Plan Adherence is 1.00; nothing enforced that.
* Every builder `DONE` report had a passing verify run after its last change. The 0.88 comes from the three `BLOCKED` escalations on T1.
* T1 never reported `DONE`; the orchestrator marked it complete by decision D4. That one fact explains the architect's 0.91 Task Completion and two of its three Plan Adherence failures.
* The orchestrator ran `bash` 4 times and `web_fetch` 5 times. `architect.agent.md` grants neither, which is expected because the packaged architect was not the agent in use.
* Five of nine tasks list more than five files (T1 8, T2 6, T3 6, T6 8, T7 10), giving Plan Quality 0.90.
* 31 of 291 builder calls were tool errors, mostly parallel builders viewing files that did not exist yet.

The judged layer has not been run on this fixture yet; record it with an approved judge before comparing judged scores.

## Limits

* The deterministic rules read shell commands with patterns. They catch redirects, `cp`, `mv`, `rm`, `sed -i`, heredocs, and literal paths in Python or Node write calls (including `'"'"'` quote escapes), and ignore scratch paths such as `$tmp` and `/tmp`. A write hidden behind a variable or a loop is reported as `<script write>` without a file name. A test run piped into another command counts as evidence only under `set -o pipefail`.
* Plan checks use the plan as it is now, embedded at import. Tasks added during the run (from reviewer findings) are exempt from the gate-timing rule because they were first dispatched after the gate.
* One fixture is one run. Treat the baseline as a starting point and add traces for more plans and model profiles before using means for model routing decisions.
