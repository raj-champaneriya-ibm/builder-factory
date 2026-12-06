# Plan: Publish “Stateless Agents Beat Long Sessions”

Factory-Contract: v1
Status: done
Gates: editorial-gate, reviewer
Models: architect configured · scout configured · builder configured · reviewer configured
Created: 2026-12-06
Full suite: `node .github/factory/hooks/check-article.mjs content/blog/2026/12/stateless-agents-beat-long-sessions/index.md`

## 1. Goal
Publish a finished rajc.work article that helps CTOs choose short, stateless agent runs for bounded editorial and engineering work without losing review evidence.

## 2. Context map
- `style/voice.md` — four rajc.work voice rules.
- `.github/skills/unslop-voice/SKILL.md` — interview, drafting, and 28-rule cleanup workflow.
- `.github/agents/editorial-gate.agent.md` — article acceptance gate.
- `content/blog/2026/12/stateless-agents-beat-long-sessions/index.md` — completed Hugo post.

## 3. Constraints and non-goals
- Must: Open with a CTO-level business outcome and frame the tradeoff through cost, risk, and time.
- Must: Pass the article checker with no unresolved placeholders.
- Must not: Modify packaged Builder Factory agents or skills.
- Out of scope: Site deployment and promotion.

## 4. Acceptance criteria
```gherkin
Feature: Stateless agent editorial workflow

  Scenario: Publish a completed article
    Given the article plan and voice skill are loaded
    When builder writes the post and requests the configured gates
    Then the post has valid Hugo frontmatter, clean prose, and no unresolved placeholders

  Scenario: Reject a low-quality draft
    Given a draft contains a banned phrase or unresolved marker
    When the article checker runs
    Then it reports the exact line and rule violation
```

## 5. Interfaces and contracts
- Hugo post path: `content/blog/YYYY/MM/<slug>/index.md`.
- Required frontmatter: `title`, `date`, `draft`, `description`.
- Gate output follows the Builder Factory verdict contract and stays under 250 words.

## 6. Tasks
### T1 — Draft and validate the stateless-agent article
- Files: `content/blog/2026/12/stateless-agents-beat-long-sessions/index.md`
- Depends on: none
- Parallel: no
- Skills: unslop-voice
- Steps:
  1. Interview for the decision, audience, evidence, and business consequences.
  2. Draft and edit the Hugo post.
  3. Run the article check and pass `editorial-gate` plus `reviewer`.
- Verify: `node .github/factory/hooks/check-article.mjs content/blog/2026/12/stateless-agents-beat-long-sessions/index.md`
- Done when: The check exits 0 and both gates can render a contract verdict.
- Escalate if: The workflow needs a packaged file under `com.github.copilot/` or root `skills/`.
- [x] T1 done

## 7. Escalations
None.

## 8. Decision log
- D1: Prove extensibility only through repository-local instructions, skill, gate, and hook — keeps the packaged plugin unchanged.

## 9. Progress log
- T1 done — completed and validated the stateless-agent article — article check passed.
