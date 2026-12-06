# Builder factory

Builder factory is a four-agent workflow for GitHub Copilot in VS Code and Copilot CLI. It separates planning, codebase search, task execution, and review across four models matched to the error cost of each step. Agents coordinate through a structured plan file in `docs/plans/` rather than conversation history.

## Why four models

Running an entire coding session on Claude Opus 5.5 bills $4.00 per million input tokens and $20.00 per million output tokens across routine file reads, edits, and test runs. Switching a 200,000-token build chat to Claude Opus 5.5 for one question invalidates the prompt cache and re-bills the full thread.

Routing every worker step to the cheapest model fails in the other direction. Lightweight models miss callers during codebase search and fail twice on multi-file test runs, which triggers extra architect turns that cost more than the builder tokens saved. Builder factory keeps planning on Claude Opus 5.5, assigns search, implementation, and review to mid-cost models from separate providers, and passes a 20-token file path between agents.

## Agent roles and pricing

| Agent     | File                                | Model           | Effort   | Input / Cached / Output per million tokens | Responsibility                                                            |
| --------- | ----------------------------------- | --------------- | -------- | ------------------------------------------ | ------------------------------------------------------------------------- |
| Architect | `.github/agents/architect.agent.md` | Claude Opus 5.5 | `high`   | $4.00 / $0.20 / $20.00                     | Writes the plan file, dispatches tasks, and resolves escalations          |
| Scout     | `.github/agents/scout.agent.md`     | GPT-6.1 Sol     | `low`    | $2.00 / $0.10 / $10.00                     | Maps files, entry points, and test commands in under 200 words per prompt |
| Builder   | `.github/agents/builder.agent.md`   | MAI Code 2      | `high`   | $0.50 / $0.025 / $2.50                     | Implements one task, runs its verify command, and escalates on 8 triggers |
| Reviewer  | `.github/agents/reviewer.agent.md`  | Gemini 4 Neon   | `medium` | $3.00 / $0.15 / $15.00                     | Checks staged, unstaged, and untracked changes against Gherkin scenarios  |

* The architect sets `disable-model-invocation: true`, so worker agents cannot invoke Claude Opus 5.5 as a subagent.
* The scout and builder set `model-policy: required`, which blocks fallback to another model in VS Code chat and Copilot CLI.
* The four roles use Anthropic, OpenAI, Microsoft, and Google models so the reviewer does not share model-specific failure patterns with the architect, scout, or builder.
* Token prices match GitHub Copilot billing rates as of December 2026, where one AI credit equals $0.01 and MAI Code 2 reflects promotional pricing through May 17, 2027.

## Repository layout

```text
.github/
  copilot-instructions.md          Project map and test commands, kept under 60 lines
  agents/
    architect.agent.md             Plans work, dispatches tasks, and logs decisions
    scout.agent.md                 Answers read-only codebase questions with file and line citations
    builder.agent.md               Executes one task from docs/plans/ and runs its verify command
    reviewer.agent.md              Checks worktree changes and runs acceptance tests
  instructions/
    plans.instructions.md          Write-ownership rules scoped to docs/plans/**
docs/
  plans/
    _TEMPLATE.plan.md              Nine-section contract shared across agents
```

## Install

1. Copy `.github/` and `docs/` into your repository root. If `.github/copilot-instructions.md` already exists, append the `Agent workflow` section to that file.
2. Fill in `Layout` and `Commands` in `.github/copilot-instructions.md`. Include one command that runs a single test file and one command that runs the full test suite.
3. Verify the `model` identifiers in `.github/agents/*.agent.md`. Trigger completions in VS Code or run `/model` in Copilot CLI, and remove any entry your editor flags.
4. On Copilot Business or Copilot Enterprise, ask an administrator to enable Claude Opus 5.5, GPT-6.1 Sol, MAI Code 2, and Gemini 4 Neon in the organization model policy.
5. Set `"chat.subagents.showCreditUsage": true` in VS Code settings to display the AI credits spent by each subagent call.

## Orchestrated mode

Select `architect` in the agent picker and send:

```text
Plan: <goal>. Ask scout for anything you need to know about the code. Write the plan file, then stop for my review.
```

Review and edit the generated plan file in `docs/plans/`, then send:

```text
Plan approved. Execute docs/plans/<file>.plan.md with builder.
```

In orchestrated mode, the architect is the single writer of the plan file. The architect dispatches each builder call with `report only`, records completed tasks in the progress log, writes escalations and decisions, and calls `reviewer` after all tasks pass.

## Manual relay mode

Manual relay mode keeps Claude Opus 5.5 out of the build session.

1. Open a new chat with `architect`, generate the plan file, and close the chat after you approve the plan file.
2. Open a new chat with `builder` and send `Implement T1 from docs/plans/<file>.plan.md.` Start a fresh `builder` chat for each subsequent task. Without `report only`, the builder marks its task checkbox complete and appends one line to the progress log.
3. If the builder stops with a `BLOCKED` escalation packet, open a new `architect` chat and send `Resolve E1 in docs/plans/<file>.plan.md.` Close that chat after the architect logs the decision, then open a fresh `builder` chat to run the updated task.

## Parallel execution

* Subagents in one session share one working directory. Create separate Git worktrees when you run independent streams at the same time.
* Mark a task `Parallel: yes` only when its listed files overlap no other open task and it modifies no shared interface.
* The architect dispatches at most three builders per parallel batch, forbids edits outside each task's listed files, and runs the `full-suite` verification step before it starts the next batch.
* Parallel batches reduce wall-clock duration rather than token consumption because each subagent populates its own context window.

## Copilot CLI

```bash
# Start an interactive planning session
copilot --agent architect

# Set a per-response soft cap in an interactive session, minimum 30 AI credits
/limits set max-ai-credits 300

# Execute one task with -p and a 50-credit session cap
copilot --agent builder --max-ai-credits 50 -p "Implement T1 from docs/plans/<file>.plan.md"

# Inspect context tokens, compact history, or review cost history
/context
/compact
/chronicle cost-tips
```

## Validate against Copilot Fusion before rollout

Measure whether Builder factory lowers cost per accepted task against Copilot Fusion High on your codebase before you roll it out to a team.

* Replay 20 to 30 merged pull requests that include tests. Reset each checkout to the parent commit and pass the original issue description to Builder factory and Copilot Fusion High.
* Run Builder factory in orchestrated mode and run Copilot Fusion High in the default agent with no plan file.
* Include failed attempts and retries in total AI credits spent, then divide by accepted tasks to calculate cost per accepted task.
* Adopt Builder factory for task sizes where cost per accepted task is at least 25 percent lower than Copilot Fusion High, acceptance is within 5 percentage points, and high-severity review findings do not rise.

## Operating rules

* Never switch an active build chat to Claude Opus 5.5. Send an escalation packet under 250 words to a fresh `architect` chat instead.
* Run one task per `builder` invocation and open a new chat for each phase.
* Compact or restart an `architect` chat after an idle break longer than one hour so an expired prompt cache does not re-bill the full thread.
* Keep `.github/copilot-instructions.md` under 60 lines and leave MCP servers disabled unless a task requires external tools.

## License

See [LICENSE](./LICENSE) for the MIT License terms.
