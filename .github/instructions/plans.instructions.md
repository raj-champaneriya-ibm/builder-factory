---
description: "Ownership and formatting rules for plan files in docs/plans/"
applyTo: "docs/plans/**"
---

Plan files are the contract between the architect (large model) and the builder (MAI Code 2).

- Keep the section order of `_TEMPLATE.plan.md`.
- In orchestrated mode the architect is the only writer: builders run with `report only` and never edit the plan.
- In manual relay mode the builder may only tick its own task, append one line to the Progress log and append packets to Escalations.
- The architect owns every other section and records each change of direction in the Decision log as `D<n> (resolves E<n>)`.
- A task is `Parallel: yes` only if its files overlap no other open task and it changes no interface another task uses.
- Keep entries short: progress one line, escalation under 250 words, decision under 150 words.
