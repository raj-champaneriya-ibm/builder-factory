# Project map

Keep this file under 60 lines. Copilot loads it with every request, so prefer concise, repository-specific facts.

## What this repo is
<one line describing the product or library>

## Layout
- `<source path>/` — <purpose>
- `<test path>/` — <purpose>
- `docs/plans/` — implementation plans (see Agent workflow)

## Commands
- Install: `<install command>`
- Test one file: `<single-file test command> <path>`
- All tests: `<full-suite command>`
- Acceptance (BDD) tests: `<acceptance command, or state none>`
- Lint and format: `<lint and format command>`

## Conventions
- <framework, runtime, and primary patterns>
- <error handling convention>
- <naming convention>

## Known pitfalls
- <repository-specific mistake agents should avoid>

## Agent workflow
Changes follow a plan in `docs/plans/`. The architect plans and decides; the builder implements one task at a time and escalates instead of guessing. Plan format: `docs/plans/_TEMPLATE.plan.md`.
