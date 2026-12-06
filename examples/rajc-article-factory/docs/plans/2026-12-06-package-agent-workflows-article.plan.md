# Plan: Draft "Package the Agent Workflow, Keep Domain Judgment in the Repository"

Factory-Contract: v1
Status: done
Gates: editorial-gate, reviewer
Models: architect configured · scout configured · builder configured · reviewer configured
Created: 2026-12-06
Full suite: `node .github/factory/hooks/check-article.mjs content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md`

## 1. Goal

Draft a `rajc.work` article (`draft: true`) synthesizing the engineering lessons from packaging Builder Factory as an Agent Plugins 1.0 bundle and extending it with `rajc-article-factory`. Show CTOs and platform leads how central plugin distribution, layered automated and cross-provider quality checks, and local subject-matter expert judgment divide responsibility, using `[TK: ...]` markers for multi-team rollout metrics.

## 2. Context map

- `style/voice.md` — four `rajc.work` voice rules requiring an executive business-outcome opening, cost/risk/time framing, `[TK: ...]` placeholders, and CTO-level titles.
- `.github/skills/unslop-voice/SKILL.md` — Clarity interview-to-draft steps and 28 Unslop editing rules.
- `.github/agents/editorial-gate.agent.md` — editorial review gate returning `Verdict: SHIP` or `Verdict: FIX FIRST` in under 250 words.
- `.github/factory/hooks/check-article.mjs` — deterministic validator enforcing Hugo frontmatter, Unslop rules, and `[TK: ...]` gating on `draft: false`.
- `content/blog/2026/12/stateless-agents-beat-long-sessions/index.md` — existing published reference article in `examples/rajc-article-factory`.

## 3. Constraints and non-goals

- Must: Keep `draft: true` and mark unverified multi-team rollout figures with `[TK: ...]` while citing exact verified counts from the Builder Factory build (7 starter files, 4 agents, 5 profiles, 3 Spike 0 findings, 5 cross-provider review catches, 38 Node tests in under 1 second, 0 core plugin edits).
- Must: Open with an executive business outcome for CTOs and platform leads, frame tradeoffs through cost, risk, and time, and cover distribution, quality, and the three human judgment calls (plugin-vs-repository boundary, live runtime spike decisions, and encoding editorial taste into local gates).
- Must: Pass `node .github/factory/hooks/check-article.mjs` and satisfy all 28 Unslop rules.
- Must not: Edit any packaged file under `com.github.copilot/` or root `skills/`.
- Out of scope: Flipping `draft: false` before pilot rollout numbers replace `[TK: ...]` markers, or deploying `rajc.work`.

## 4. Acceptance criteria

```gherkin
Feature: Draft rajc.work post on agent distribution, quality, and human judgment

  Scenario: Draft article with TK placeholders passes deterministic validation
    Given the post has draft set to true and includes [TK: ...] placeholders for external rollout metrics
    When check-article.mjs runs against content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md
    Then the validator exits 0 with zero frontmatter or Unslop violations

  Scenario: Premature publish is blocked until TK evidence is resolved
    Given the post still contains [TK: ...] markers for multi-team telemetry
    When draft is changed to false without replacing those markers
    Then check-article.mjs exits non-zero citing every unresolved [TK: line

  Scenario: Editorial and review gates accept the draft
    Given the post is checked against style/voice.md, unslop-voice, and the plan scenarios
    When editorial-gate and reviewer evaluate the change
    Then both return Verdict: SHIP with zero high-severity findings and no edits to com.github.copilot/ or skills/
```

## 5. Interfaces and contracts

- Hugo post path: `content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md`.
- Required frontmatter keys: `title`, `date` (`2026-12-06`), `draft` (`true`), `description`.
- Gate verdict format: at most 8 findings formatted as `[high|medium|low] path:line - problem - fix in one line`, ending with `Verdict: SHIP` or `Verdict: FIX FIRST` under 250 words.

## 6. Tasks

### T1 — Draft and validate the distribution, quality, and SME judgment post
- Files: `content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md`, `../../tests/rajc-article-overlay.test.mjs`
- Depends on: none
- Parallel: no
- Skills: unslop-voice
- Steps:
  1. Confirm reader, business outcome, SME judgment thesis, and `draft: true` `[TK: ...]` policy from the Clarity interview.
  2. Write `content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md` covering distribution via Agent Plugins 1.0, layered script plus cross-provider quality gates, the three subject-matter expert decisions, and a two-step pre-rollout action for CTOs.
  3. Add acceptance coverage in `tests/rajc-article-overlay.test.mjs` verifying that the new `draft: true` post passes `check-article.mjs` and fails if flipped to `draft: false` with `[TK: ...]` markers unresolved.
  4. Run `check-article.mjs`, full repository tests, `editorial-gate`, and `reviewer`.
- Verify: `node .github/factory/hooks/check-article.mjs content/blog/2026/12/package-agent-workflows-keep-judgment-local/index.md`
- Done when: `check-article.mjs` and `node --test tests/*.test.mjs` exit 0 and both gates return `Verdict: SHIP`.
- Escalate if: Any claim requires editing packaged files in `com.github.copilot/` or `skills/`.
- [x] T1 done

## 7. Escalations

None.

## 8. Decision log

- D1: Keep `draft: true` with explicit `[TK: ...]` placeholders for multi-team adoption and credit metrics while grounding internal build claims in verified repository counts — preserves `rajc.work` evidence discipline before external rollout completes — shapes T1.

## 9. Progress log

- T1 done — drafted `package-agent-workflows-keep-judgment-local/index.md` (`draft: true`) with `[TK: ...]` rollout slots and added publish-guard test coverage — `check-article.mjs` and `node --test tests/*.test.mjs` passed (39/39).
