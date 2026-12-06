# Project map

Keep this file under about 60 lines. Copilot adds it to most requests, so every line costs tokens.

## What this repo is
<one line>

## Layout
- `src/` — <purpose>
- `tests/` — <purpose>
- `docs/plans/` — implementation plans (see Agent workflow)

## Commands
- Install: `<command>`
- Test one file: `<command> <path>`
- All tests: `<command>`
- Acceptance (BDD) tests: `<command>`
- Lint and format: `<command>`

## Conventions
- <framework and main patterns>
- <error handling>
- <naming>

## Known pitfalls
- <something agents tend to get wrong in this repo>

## Agent workflow
Changes follow a plan in `docs/plans/`. The architect plans and decides; the builder implements one task at a time and escalates instead of guessing. Plan format: `docs/plans/_TEMPLATE.plan.md`.
