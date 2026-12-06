# Plan: <feature name>

Factory-Contract: v1
Status: draft | approved | in progress | done
Gates: reviewer
Models: architect <configured model> · scout <configured model> · builder <configured model> · reviewer <configured model>
Created: <yyyy-mm-dd>
Full suite: `<command from .github/copilot-instructions.md>`

## 1. Goal
<Two or three lines: the outcome and why it matters.>

## 2. Context map
<Up to 15 lines from scout: `path` — role. Existing tests worth reusing.>

## 3. Constraints and non-goals
- Must: <...>
- Must not: <...>
- Out of scope: <...>

## 4. Acceptance criteria
```gherkin
Feature: <name>

  Scenario: <happy path>
    Given <context>
    When <action>
    Then <observable result>

  Scenario: <edge case or failure>
    Given <context>
    When <action>
    Then <observable result>
```

## 5. Interfaces and contracts
<Signatures, schemas, endpoints and config keys the builder must implement exactly, or must not change.>

## 6. Tasks
<!-- Parallel: yes only if the task's files overlap no other open task and it changes no interface another task uses -->

### T1 — <title>
- Files: `<path>`, `<test path>`
- Depends on: none
- Parallel: no
- Skills: <comma-separated skill names, or omit when none>
- Steps:
  1. <step>
  2. <step>
- Verify: `<command that runs only the relevant tests>`
- Done when: <scenario names pass, or another observable result>
- Escalate if: <task-specific risks beyond the builder's standard triggers>
- [ ] T1 done

### T2 — <title>
- Files:
- Depends on: T1
- Parallel: no
- Skills: <comma-separated skill names, or omit when none>
- Steps:
- Verify:
- Done when:
- Escalate if:
- [ ] T2 done

## 7. Escalations
<!-- Orchestrated mode: the architect copies packets here. Manual relay: the builder appends them. ### E<n> — T<k> — <title> -->

## 8. Decision log
<!-- Architect appends: D<n> (resolves E<n>): decision — why — tasks changed -->

## 9. Progress log
<!-- One line per finished task: written by the architect in orchestrated mode, by the builder in manual relay -->

