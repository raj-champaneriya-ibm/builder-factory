# Project map

Builder Factory packages a four-agent plan/scout/build/review workflow as an Agent Plugins 1.0 plugin.

## Layout
- `com.github.copilot/` — distributable agents, rules, and hooks
- `skills/` — factory initialization, configuration, doctor, and templates
- `scripts/` — Node-based scope guard and plugin support scripts
- `examples/rajc-article-factory/` — repository-local gates, skills, and article hook example
- `tests/` — Node standard-library contract and acceptance tests
- `evals/` — DeepEval agent metrics, trace fixtures, and baselines (Python)
- `docs/adr/` — architecture decisions
- `docs/plans/` — versioned plans and the plan template

## Commands
- Install: no install step; use Node built-in modules only
- Test one file: `node --test tests/<name>.test.mjs`
- All tests: `node --test tests/*.test.mjs`
- Acceptance (BDD) tests: `node --test tests/rajc-article-overlay.test.mjs`
- Agent evals: `cd evals && uv venv -p 3.11 .venv && VIRTUAL_ENV=$PWD/.venv uv pip install -e ".[dev]" && .venv/bin/python -m pytest -q`
- Eval gate: `evals/.venv/bin/python -m builder_factory_evals compare --trace <trace.json> --baseline <baseline.json>` (see `evals/README.md`)
- Lint and format: no separate command; run the relevant Node test file

## Conventions
- Keep JavaScript as ESM and use only Node built-in modules unless a plan names a dependency. The Python project in `evals/` is the only place DeepEval is allowed.
- Use `node:test` and `node:assert/strict`; tests run from the repository root.
- Agent and skill frontmatter uses lowercase role and skill names.
- Project instructions stay under 60 lines and commands must match the repository tooling.

## Known pitfalls
- Do not recreate `.github/agents/`; packaged agents live only in `com.github.copilot/agents/`.
- Keep `.github/instructions/plans.instructions.md` synchronized with the packaged rule for Copilot CLI parity.
- Local repository overrides belong outside `com.github.copilot/` and `skills/`.

## Agent workflow
Changes follow `docs/plans/`. The architect plans and decides; the builder implements one task and escalates instead of guessing. Plan format: `docs/plans/_TEMPLATE.plan.md`.
