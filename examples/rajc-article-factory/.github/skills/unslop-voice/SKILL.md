---
name: unslop-voice
description: Draft and edit rajc.work articles with executive openings, evidence-led prose, and strict Unslop cleanup.
---

# rajc.work unslop voice

Load this skill when a task names `Skills: unslop-voice`.

## Clarity flow

1. Interview before drafting. Confirm the reader, desired business outcome, decision, evidence, cost, risk, time horizon, and the one thing the reader should do next.
2. Turn missing evidence into `[TK: source or figure]`; do not invent a number.
3. Outline an executive opening, the supporting decision logic, one concrete operating example, and a concise closing action.
4. Draft in direct prose, then run the post validator and remove every issue rather than explaining around it.
5. Recheck titles, claims, links, dates, placeholders, and frontmatter before requesting the editorial gate.

## Voice requirements

- Open with the business outcome a CTO can act on.
- Explain consequences through cost, risk, and time.
- Give the article a CTO-level title that states a decision or useful tradeoff.
- Keep claims specific and mark unverified numbers with `[TK: ...]` until verified.

## 28 Unslop rules

1. Never use an em dash.
2. Never use an en dash.
3. Do not use `additionally`.
4. Do not use `crucial`.
5. Do not use `delve`.
6. Do not use `enhance`.
7. Do not use `foster`.
8. Do not use `landscape`.
9. Do not use `pivotal`.
10. Do not use `showcase`.
11. Do not use `testament`.
12. Do not use `underscore`.
13. Do not use `vibrant`.
14. Do not prefix a list item with bold text followed by a colon.
15. Do not call an abstraction a `substrate`.
16. Do not call an abstraction a `wedge`.
17. Do not call an abstraction a `vector`.
18. Do not call an abstraction a `nexus`.
19. Do not call an abstraction a `primitive`.
20. Do not call an abstraction a `harness`.
21. Do not call an abstraction a `surface` when you mean an interface or effect.
22. Do not call an abstraction `scaffolding`.
23. Do not call an abstraction a `paradigm`.
24. Do not call an abstraction a `ratchet`.
25. Do not call an abstraction a `north star`.
26. Do not call an abstraction a `flywheel`.
27. Resolve every `[TK:` marker before `draft: false`.
28. Prefer a named actor, observable action, and measured consequence over a decorative abstraction.

The article checker applies literal word and punctuation checks to body prose outside fenced code blocks. It also checks for straight quotes and the required Hugo frontmatter. The editorial gate handles rules that require judgment.

After editing, run `node .github/factory/hooks/check-article.mjs <path>` and report any remaining finding to the writer.
