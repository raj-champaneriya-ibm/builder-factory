---
title: "Package the Agent Workflow, Keep Domain Judgment in the Repository"
date: 2026-12-06
draft: true
description: "Why centralizing agent mechanics in a plugin while keeping quality gates and domain taste in each repository cuts maintenance cost without hiding human decisions."
---

CTOs who roll out AI agent workflows by copying `.github/` folders across repositories pay an immediate maintenance tax. Teams edit model identifiers and prompt rules in their own repositories to unblock daily work, so upstream fixes stall behind manual merges across `[TK: number of repositories in organization rollout]` repositories. Packaging the shared orchestration loop as a versioned plugin while keeping project maps, domain skills, and acceptance gates inside each consuming repository cuts upkeep time and keeps local standards intact.

We tested that split by converting Builder Factory into an Agent Plugins 1.0 package and adapting it to `rajc-article-factory` for `rajc.work` articles without editing a single packaged plugin file. The build clarified three operating lines for platform leaders. Central plugins lower distribution cost, paired script and cross-vendor checks catch defects early, and subject-matter experts still own the boundary, runtime, and quality decisions that automation cannot infer. Across `[TK: number of pilot deliverables]`, platform teams can compare `[TK: AI credits per accepted task versus single-model baseline]` before expanding adoption.

## Separate the shared package from repository state

Builder Factory began as seven Markdown files that developers copied into `.github/` and `docs/plans/`. That layout mixed two update speeds. Four agent definitions and the plan ownership rule belonged to the shared workflow engine, while the 60-line project map and the plan template belonged to each consuming repository.

Moving the four agents, the plan rule, three onboarding skills, and a scope-guard script into an Agent Plugins 1.0 package reduced installation to one command in Visual Studio Code and GitHub Copilot CLI. Private enterprise organizations gained an auditable rollout path through `marketplace.json`. Security teams mirror the repository into a private GitHub organization and pin a 40-character commit hash in `.github/copilot/settings.json`. That workflow cuts setup time to `[TK: median setup minutes per repository]` minutes per consuming repository.

Central distribution also broke when agent files assumed every organization allowed the same four AI vendors. When an enterprise administrator disabled Microsoft or Google models, a strict single-provider rule stopped execution before task one. Stripping model names out of prompt prose and setting ordered multi-provider fallback arrays let each role run on the next approved vendor, while five named profiles in `/factory-configure` preserved explicit cost caps.

## Layer deterministic scripts with cross-provider review

Polite prompt rules did not stop out-of-scope edits on their own. A Node script attached to `preToolUse` now blocks the `architect` role when it tries to edit files outside `docs/plans/**` and blocks parallel `builder` runs when they touch unlisted paths. When a consuming repository places executable scripts in `.github/factory/hooks/`, that same guard runs them before an edit writes to disk.

In `rajc-article-factory`, `check-article.mjs` validates Hugo frontmatter, rejects dashes and curly quotes, blocks 23 banned AI and metaphor terms, and permits `[TK: ...]` placeholders only while `draft` remains `true`. Running 39 Node standard-library tests in under one second catches mechanical drift at zero token cost.

Deterministic scripts still miss semantic bugs. Running the `reviewer` role on Gemini 4 Neon after `builder` tasks ran on MAI Code 2 caught five runtime defects that passed initial task tests:

* Repository hooks ran on read-only tool calls and blocked agents when they inspected an invalid draft.
* GitHub Copilot CLI passed `toolArgs` as a JSON string rather than an object, which skipped path checks.
* Plugin-qualified agent names such as `builder-factory:architect` bypassed exact role comparisons.
* Reading disk state before an edit rejected changes that fixed an existing draft violation.
* JavaScript string replacement mangled dollar amounts such as `$250` during edit previews.

Combining a sub-second validator with a reviewer on a separate model provider caught both prose violations and protocol bugs for `[TK: median reviewer AI credits per plan]` AI credits per plan.

## Keep three decisions with subject-matter experts

Automation handled task dispatch, mechanical style checks, and cross-model bug hunting, yet three decisions required human judgment at every stage.

### Draw the line between the shared plugin and the consuming repository

Models reorganize files on request, yet they do not know which rules hold across every team in a company and which rules belong to one domain. Put domain rules inside the shared plugin and teams fork the package within `[TK: weeks until first team fork in copied setups]` weeks. Put too little inside the plugin and every team rebuilds task orchestration and scope enforcement by hand. Choosing four extension points required architectural judgment. Consuming repositories declare ordered `Gates` in the plan header, attach task-level `Skills`, add local `.github/instructions/` files, and drop executable checks into `.github/factory/hooks/`.

### Adjudicate undocumented client behavior with a live spike

Published documentation described Agent Plugins 1.0 as a portable layout across Visual Studio Code and GitHub Copilot CLI. A ten-minute Spike 0 against the live CLI exposed three undocumented constraints. Running `copilot plugin install .` failed while `./` succeeded. Leaving `.github/agents/` in the workspace duplicated the packaged plugin agents. The CLI also ignored `com.github.copilot/rules/plans.instructions.md`. A human engineer chose the compatibility trade-off. We kept the packaged rule for Visual Studio Code, taught `/factory-init` to copy an identical file to `.github/instructions/plans.instructions.md` for GitHub Copilot CLI, and enforced byte parity in tests.

### Encode domain taste and evidence standards into local gates

In `rajc-article-factory`, a script can ban filler words and a general model can verify Markdown syntax. Neither tool knows whether an opening paragraph states a business outcome a CTO will fund, or whether a benchmark number comes from a controlled replay versus a vendor blog post. Writing `style/voice.md`, `unslop-voice`, and `editorial-gate.agent.md` depended on an editor who knew the reader, required `[TK: ...]` tags wherever hard numbers were still unmeasured, and defined the bar for `Verdict: SHIP`.

## Run two checks before organization rollout

Before publishing an internal agent plugin to other engineering teams, run two tests that expose hidden coupling before rollout. First, execute a live installation spike in both Visual Studio Code and GitHub Copilot CLI with an isolated configuration directory, and convert every surprise into an automated test. Second, adapt the plugin to one non-code workflow such as technical writing or compliance review by adding files inside the consuming repository alone.

If that second workflow forces an edit inside your core plugin directory, your extension boundary is incomplete. Fix the contract first, measure cost per accepted task across `[TK: 20 to 30 replayed pull requests]` tasks against your default single-agent baseline, and scale rollout only where human judgment stays explicit in the repository.
