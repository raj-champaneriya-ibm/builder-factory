# rajc.work Article Factory

## Repository map
- `content/blog/YYYY/MM/<slug>/index.md` — Hugo post source; one directory per article.
- `style/voice.md` — seed voice and editorial constraints for rajc.work.
- `docs/plans/` — article plans using `Factory-Contract: v1`.
- `.github/skills/unslop-voice/SKILL.md` — interview, drafting, and editing guidance.
- `.github/agents/editorial-gate.agent.md` — article-specific acceptance gate.
- `.github/factory/hooks/check-article.mjs` — deterministic post validator and local pre-tool hook.

## Commands
- Check one post: `node .github/factory/hooks/check-article.mjs <path>`

## Conventions
- Begin with an executive-level business outcome, then explain evidence in terms of cost, risk, and time.
- Use CTO-level article titles that state a decision or useful tradeoff.
- Mark every unverified number with `[TK: ...]` while drafting; resolve each marker before setting `draft: false`.
- Keep prose concrete and direct. Avoid em dashes, en dashes, banned vocabulary, bold-colon list prefixes, and abstract metaphor nouns.
- Hugo frontmatter requires `title`, `date`, `draft`, and `description`.
- Draft through `.github/skills/unslop-voice/SKILL.md` when a plan names `Skills: unslop-voice`.
- Include `editorial-gate` in `Gates:` for published-post acceptance.

## Known pitfalls
- A completed article may not retain unresolved `[TK:` markers.
- `.github/factory/hooks.json` lists `check-article.mjs` as a local hook. The scope guard runs it through Node without requiring executable permissions.
