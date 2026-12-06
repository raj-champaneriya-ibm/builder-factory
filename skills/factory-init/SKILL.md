---
name: factory-init
description: Initialize a consuming repository with Builder Factory project instructions, plan rules, and a versioned plan template.
---

# Initialize Builder Factory

Use this skill once in the root of a repository that will use Builder Factory.

1. Inspect the package manifest, lockfiles, source layout, and existing test configuration. Identify the commands for installation, one test file, the full suite, acceptance tests, and linting or formatting. Inspect existing files before changing them and preserve repository-specific content.
2. Populate `.github/copilot-instructions.md` from `templates/copilot-instructions.md`. Replace every placeholder with facts from the repository and keep the completed file under 60 lines. Do not invent commands; omit a command entry only when the repository has no corresponding workflow.
3. Create `.github/instructions/` and copy `templates/plans.instructions.md` to `.github/instructions/plans.instructions.md`. The `.github/instructions/` location is required for Copilot CLI rule discovery.
4. Create `docs/plans/` and copy `templates/_TEMPLATE.plan.md` to `docs/plans/_TEMPLATE.plan.md`. Preserve its nine-section order, `Factory-Contract: v1`, default `Gates: reviewer`, and optional task `Skills:` field.
5. Optionally create `.github/copilot/settings.json` only when the repository owner supplies the marketplace and enabled-plugin configuration. Never overwrite existing marketplace, plugin, secret, or organization policy settings.
6. Report the files created or updated and the commands selected. Do not create source files or agent overrides as part of initialization.
