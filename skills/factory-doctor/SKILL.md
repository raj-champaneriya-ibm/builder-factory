---
name: factory-doctor
description: Audit a consuming repository for Builder Factory project instructions and plan-agent contracts.
---

# Doctor the Factory setup

Audit the current repository without changing it. Report each check as PASS, FAIL, or WARN, with a concrete fix for every failure, and finish with Factory doctor: READY only when no check fails.

## Required checks

1. Read `.github/copilot-instructions.md`. Fail when it is missing or has 60 or more physical lines. Verify that its command map contains a concrete Test one file: command with a path placeholder or an unambiguous single-test-file invocation.
2. Read `docs/plans/_TEMPLATE.plan.md`. Fail when it is missing or its header does not contain Factory-Contract: v1. For open plans that declare Factory-Contract: v1, also fail if that declaration is malformed.
3. Parse the template Gates: header as a comma-separated list, trim whitespace, reject duplicate or empty names, and use reviewer when the header is absent for backwards compatibility.
4. Resolve each gate in order. The packaged architect, scout, builder, and reviewer roles satisfy resolution; any custom name must have `.github/agents/<name>.agent.md` in the consuming repository. Fail for every unresolved name.
5. Check that custom gate files contain YAML frontmatter and a prompt that describes the custom-gate verdict contract. Warn, rather than fail, when a gate file is not clearly local to the repository.

Keep the diagnosis concise. Do not repair files unless the user explicitly asks; after a pass, suggest running the documented single-file command for the changed area.
