---
title: "ReleaseQA: An AI Agent for Regression Testing Web-App Releases"
date: 2026-12-08
authors: ["Yiwen Zhou"]
summary: "An AI agent that runs a team's test document on a new web-app release and on the previous release, and reports only regressions that an independent agent confirms. It found the same 3 of 16 known regressions as Claude Code, with 84% fewer items to review and 32% lower model cost."
tags: ["testing", "agent-design", "evaluation", "benchmarking"]
draft: false
toc: true
---

Before a web-app release ships, QA engineers check two things: that new and changed features work as intended, and that nothing
that used to work is now broken. Much of this is still done by hand, by re-running the team's test document on the release
candidate. ReleaseQA is an AI agent for this check. It runs the test document on the new release and the previous release side by
side, and reports only the regressions that a second, independent agent confirms. On three real open-source release pairs, ReleaseQA found the same 3 of 16 known regressions as Claude Code given the same document.
It gave a reviewer 84% fewer items to check, at 32% lower model cost.

<!--more-->

## The problem

QA teams keep a test document of user-level cases, each with steps and expected results. For example: "Share a file by email with
a colleague. Expected: the colleague receives an email." Before every release, an engineer re-runs these cases on the release
candidate and marks each expected result pass or fail. This work is manual and slow. It is repeated for every release, often in
each environment (staging, production), and in each region when regions are deployed differently.

I measured three common ways to automate this on real app releases. All three fall short.

- **Scripted tests.** Playwright Test Agents generate a test suite once, then use an LLM to repair it when it fails. The suite
  failed spuriously on 11 of 56 tests on builds that had not changed. On 12 of 16 cases with a regression (most of them injected for
  the test), the repair step turned the failing test green, mostly by skipping it.
- **Screenshot comparison.** On Moodle releases, comparing a screenshot of every step with the previous release found 4 of the 8
  regressions that are visible on screen. It also flagged 62 screenshots per test case, and 91% of them were noise.
- **A general agent with a browser.** Claude Code with Playwright MCP follows a test document accurately. It got 41 of 41
  functional checks right, with 0 false alarms in 477 checks. But expected results rarely check what a release breaks. On Moodle's
  own QA cases it reported 0 of 18 shipped regressions, even on pages it walked through.

**Closest research systems.** WebTestPilot (FSE'26), WebTestBench (2026) and CATTest (EMNLP'26) evaluate agents that test one
version of an app against its specification. They use injected bugs or bugs in AI-generated apps, and none of them compares two
releases.

**The gap.** None of the tools I could run both follows a team's test document on two releases and compares them. None reports
only independently verified regressions, with evidence. The research benchmarks use single versions, so I built a benchmark of
real regressions shipped between releases.

## Design

![ReleaseQA architecture. Inputs (test document, reference and candidate release URLs, release notes, personas and mailboxes, files) feed an Execute stage: one Opus 5.5 agent loops through Plan (prerequisite map), Act (paired browsers on both releases), Observe (instruments) and Adapt (exploration and recovery), writing to an evidence ledger. Candidates go to a Verify stage, a fresh Sonnet 5.5 agent on fresh deployments, and then to a Report of verified regressions. A resource controller bounds cost and time; the agents run in an isolated workspace.](architecture.webp)
*Figure 1. ReleaseQA's architecture.*

- **Executor.** One Claude Opus 5.5 agent runs the whole document on both releases, in paired browser tabs, in a loop. It *plans*
  by reading the release notes for risky areas and mapping the setup each case needs, so that dependent cases run in a workable
  order. It *acts* by performing each case's steps on both releases. It *observes* with functional checks, screenshots, and a
  structure and style comparison of the two releases. It *adapts* by spending 10–15% of its effort exploring risky areas and by
  working around blocked cases.
- **Evidence ledger.** A result counts as checked only with a written observation and a real screenshot. A case blocked by missing
  setup never counts as checked.
- **Verifier.** A fresh Claude Sonnet 5.5 agent, which never sees the executor's reasoning, rebuilds each candidate on new
  deployments of both releases. It decides whether the candidate is a regression, an intended change, or not reproducible. Only
  confirmed regressions are reported.
- **Resource controller.** Each release pair gets a fixed budget (<span>$</span>35 and 120 minutes). Part of it is held back for
  verification.

## Evaluation method

**Benchmark.** Three release pairs of real open-source apps, run from their upstream Docker images:

| App | Previous → new release | Test cases | Known regressions |
|---|---|---|---|
| Odoo (business suite) | 18.0 → 19.0 | 34 | 10 |
| Nextcloud (file sharing) | 29.0.7 → 30.0.0 | 14 | 3 |
| Metabase (analytics) | v0.55.11 → v0.56.1 | 26 | 3 |

- **Test documents.** Each app's documented workflows for the new release, one case per workflow, built from the vendor's end-user
  documentation. I added cases in the same style, some informed by the known regressions, and mixed in control cases. Neither
  system saw the ground truth.
- **Known regressions.** Defects from the vendor's issue tracker that are present on the new release and absent on the previous
  one, in 3 of 3 fresh deployments of each. The list is not exhaustive. Other defects a system reports are checked separately
  (scoring step 4).
- **How hard each regression is to reach.** Seven are on a workflow the document walks through. Six are reachable in the UI but
  not in the document. Three show up only when you compare releases or leave the usual path.

**Baseline.** Claude Code (Opus 5.5) with the same test document, both deployments, three browser sessions and its default tools.
Its budget was <span>$</span>50 per pair.

**Metrics.** Known regressions found (of 16, with Wilson 95% intervals); items a reviewer must check, and how many of them are real
defects; model cost; and test cases started.

**Scoring.** The same pipeline for both systems:

1. A frozen Sonnet judge matches each reported item to the known regressions.
2. A separate Claude Code review session checks every credit against the evidence. It also re-checks unmatched items against the
   regressions not yet found.
3. An independent Opus coder re-labels a 60-item sample, and agrees on all 60.
4. Every unmatched item that looks like a defect is reproduced side by side on fresh deployments by an agent probe that does not
   know which system reported it. A second probe confirms it, and the release notes are checked to see whether the change was
   intended. Only items confirmed twice and not intended count as real new defects.

**Setup.** One run per system per pair. All runs used the same AWS EC2 m7g.4xlarge host (Ubuntu 24.04) and Claude Code CLI 2.1.335.
Cost is the API-equivalent cost the CLI reports.

## Results

![Four panels comparing ReleaseQA and the Claude Code baseline. Known regressions found: 3 of 16 for both (95% CI 7–43%). Items a reviewer must check: ReleaseQA 16 (7 match a known regression, 9 other confirmed defects); Claude Code 99 (5 match a known regression, 35 other confirmed defects, 48 noise, intended or pre-existing, 11 unverified). Model cost for 3 release pairs: ReleaseQA 45.79 USD, Claude Code 67.16 USD. Test cases started: ReleaseQA 56 of 74 (50 completed), Claude Code 74 of 74.](results.svg)
*Figure 2. Results on the three release pairs. Claude Code bars are hatched.*

**Same detection.** Both systems found the same three regressions: Odoo's customer-portal preview lost its "Back to edit mode"
link; Nextcloud's share by email sends no email; and a Metabase required filter's default value can't be re-selected.

**Where ReleaseQA is better.**

- **Much less to review, and less noise.** ReleaseQA reported 16 items to Claude Code's 99, and all 16 are real defects of the new
  release. Seven are reports of the 3 known regressions, and the other 9 describe defects outside the known list, each confirmed
  twice. Of Claude Code's 99 items, 40 are real defects, 5 of them reports of the known regressions. The other 59 are noise,
  intended changes, defects already in the previous release, or items that could not be verified.
- **Lower cost.** ReleaseQA cost <span>$</span>45.79 for the three pairs, 32% less than Claude Code's <span>$</span>67.16. It was
  cheaper on Odoo and Metabase.

**Where ReleaseQA is worse.**

- **Lower coverage.** ReleaseQA started 56 of 74 cases; Claude Code started all 74. On Odoo, ReleaseQA reached its time limit with
  12 of 34 cases never started, including the two that check website regressions.
- **Fewer defects outside the known list.** Claude Code reported more items about real defects outside the known list (35 against
  9), among six times as many items in total.

**Both systems miss most regressions.** Neither system found 13 of the 16. Both found 3 of the 7 regressions on documented
workflows, and neither found any of the 9 that need going beyond the document. For most of ReleaseQA's misses, the agent never
reached the state that triggers the regression, or never started the case. Examples of unreached states are a deleted metric still
used in a question, and a shift-click range selection. Only once did it look at the right result and judge it a pass.

### What I learned building it

These numbers come from development runs, not from the benchmark above.

- **Reaching the right state matters more than perception.** In an early version, the agent never reached the triggering state
  for 11 of 22 missed regressions; only 7 misses were perception failures (4 not noticed, 3 misread). Of the perception fixes I
  tested, screenshots worked: the model caught 4 of 4 visual-only regressions that agents reading only page text missed. Automated
  menu sweeps recovered 0 of 12 misses, and targeted keyboard probes added only one regression each. I kept the screenshot and
  comparison instruments, and moved the main effort to reaching states: setup planning and recovery around blocked cases.
- **The judge varied more than the agent.** Three identical agent runs missed the same 12 of 14 regressions, with only one found
  intermittently. Six re-scorings of one run by the same LLM judge credited between 5 and 7 regressions, and development gains of
  2–3 regressions per round disappeared on held-out release pairs. So I scored with repeated passes, reviewed every judge credit,
  and kept a change only if it held up on held-out pairs.
- **Record-and-replay did not make repeated runs cheap.** My early design recorded an agent run once and replayed it as a script.
  On held-out pairs, only 39 of 72 recorded programs replayed correctly. Falling back to the agent was 95–100% of the cost, so a run
  cost 0.37–0.76× an agent run, against a 0.30× target, and it found 0 of 10 regressions. I dropped replay for one agent session per
  release pair.
- **Fixed parallel lanes starved coverage.** A later build split the document into 8 fixed lanes at <span>$</span>10 per pair. It
  completed 23 of 74 cases and found 0 of 16 on this benchmark. Lanes stopped after 18–22 of their 26 minutes with budget unused,
  6 of 15 blocked cases lacked setup that another lane owned, and telling lanes to pace themselves made it worse. I replaced the
  lanes with one executor for the whole document and a pooled budget. The model and the budget also changed, so the lanes alone do
  not explain the gain.
- **Verify each candidate before reporting it.** Merging findings before verification erased a real defect. An independent
  verifier cut false items on three held-out pairs from 63 to 39; detection was unchanged, and one pair got worse. ReleaseQA now
  verifies each candidate separately, never counts a blocked case as checked, and reports only confirmed symptoms.

## Limitations

- **Small numbers, single runs.** 16 known regressions in 3 apps, and one run per system per pair. The intervals are wide, and I
  did not measure the final system's run-to-run variance.
- **Verified by models, not people.** Models and agent sessions did the judging, the review and the defect confirmation. One of
  ReleaseQA's new defects, Odoo's merged "On Hand" button, could be an undocumented redesign.
- **Benchmark construction.** Some added test cases were informed by the known regressions, which makes the documented regressions
  easier to reach than they might be in a team's own document. In the other direction, 9 of the 16 regressions lie outside the
  documents. The mix of easy and hard regressions is a design choice, not a measured industry distribution.
- **Only regressions are scored.** ReleaseQA runs the cases for new features, but every known defect in the benchmark is a
  regression. There are no known defects in new features, so how well it catches a new feature that does not work is not measured.

## Which goal I reached and what changed

**What changed since the proposal.**

- **Scope.** The proposal targeted finding defects in any single running web app from its feature list, evaluated on WebTestBench.
  In Week 1 I narrowed it to regression testing of web-app releases from an existing test document. Strong agents were already
  accurate on single-version functional checks; the open problem was regressions across releases.
- **Benchmark.** Instead of WebTestBench, I built a benchmark of real releases with shipped regressions reproduced from vendor
  issue trackers.
- **Architecture.** The architecture went from record-and-replay, to fixed parallel lanes, to the final whole-document executor with
  an independent verifier.

**Goal reached.** The goals below are the proposal's, adapted to the narrower scope.

- **75%, met:** a benchmark with verified ground truth, the baselines measured on it (including a timed manual run), and an
  end-to-end prototype on the development apps.
- **100%, partly met:** the system was frozen and evaluated against the baselines on real release pairs. Precision and cost met
  their claims, but detection only matched the strongest baseline instead of beating it. Three trials per system, needed for the
  consistency claim, and the full ablations were not done.
- **125%, not reached:** re-checking a claimed fix of a reported regression, and turning each confirmed regression into a
  rerunnable test.

## Links

The code repository is private.

## AI use

- **What I delegated.** Claude Code (Opus 5.5) wrote nearly all of the code: the agents, the test harness, the benchmark
  extensions and the scorer. It also ran the experiments and the evaluations.
- **What I did myself.** I chose the project direction and each change to it, such as narrowing to release regression testing and
  replacing the architecture. I proposed optimization directions. I reviewed Claude Code's design and optimization plans, found
  problems in them and asked for changes. I approved every freeze and every held-out run.
- **Where AI helped.** Speed. It found candidate apps and their regressions, built the benchmark, and ran many optimization
  iterations far faster than I could by hand.
- **Where it misled me, and how I caught it.** The first architecture Claude Code designed (record once, then replay without a
  model) was flawed for this task. Recorded programs broke on new releases, and falling back to the agent erased the savings. I
  spent almost a week optimizing it, and the development numbers looked like progress. The held-out evaluation exposed the
  problem: it found 0 of 10 regressions and missed the cost target. I then had Claude Code build a fundamentally different design
  instead of optimizing further.
- **What it cost.** The wrong direction cost almost a week of the five-week project, plus the <span>$</span>149
  (API-equivalent) held-out evaluation of that design. All Claude use ran on subscription seats, with no paid API key.
