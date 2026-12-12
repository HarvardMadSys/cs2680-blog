---
title: "What Should Survive an Agent Crash? Keeping the Workspace Saved Turns, Not Success"
date: 2026-12-08
authors: ["Hang Zhao"]
summary: "When a coding agent's conversation is lost but its half-edited workspace survives, keeping the workspace did not clearly change success on tasks the agent can solve. It cut the turns to less than half when the interruption came late and saved nothing when it came early. Both of my pre-registered hypotheses, which were about success, were not supported."
tags: ["agent-design", "evaluation", "fault-tolerance"]
draft: false
toc: true
kicker: "Final project"
---

A coding agent is halfway through a task when its worker is preempted. The conversation is gone. The repository it was editing is still there, half finished. Should the restarted agent keep that workspace or start from a clean one?

I ran 158 recovery runs on 8 SWE-bench Pro tasks to find out. Success was about the same either way: 88% after a cold restart, 95 to 100% with the workspace kept. The difference was in cost. Kept at 75% of the run, the workspace cut the turns to 0.43 of a cold restart. Kept at 25%, it saved nothing. My two pre-registered hypotheses were about success, and neither was supported: one is inconclusive and one is refuted.

<!--more-->

## The question and the gap

Infrastructure interruptions (worker crashes, preemption, rolling upgrades) do not wait for an agent to reach a good stopping point. A common fallback keeps the sandbox, drops the conversation and starts a fresh agent. That agent inherits edits it did not write, with no record of which ones were ever tested.

How often is that the case? Before the project I went through the logs of 150 solved runs from my Assignment 4 development in October, made with an earlier version of my agent, and reconstructed the workspace at 25%, 50% and 75% of each run's turns.

| Interruption point | Workspace already edited | Edited, and no test since the last edit | Run time a cold restart throws away (median) |
| --- | --- | --- | --- |
| 25% of turns | 33% | 29% | 2.9 min |
| 50% of turns | 79% | 65% | 8.3 min |
| 75% of turns | 97% | 75% | 13.0 min |

Halfway through a run, two workspaces in three held edits that no test had checked. "No test since the last edit" means that no test command ran after the last edit. This table is what motivated the project. It describes the earlier agent version; the version I ran the experiment with turned out to behave differently, and the results section comes back to that.

The closest published work answers neighbouring questions:

- **Restart-Smart** ([arXiv 2608.03222](https://arxiv.org/abs/2608.03222)) restarts runs that a monitor predicts will fail and offers the old edits as an optional overlay. A monitor chooses when to cut. A crash does not.
- **AgentRewind** ([arXiv 2608.14380](https://arxiv.org/abs/2608.14380)) rolls the context and the environment back together. It assumes the context survives.
- Context-management studies such as **The Complexity Trap** ([arXiv 2508.21433](https://arxiv.org/abs/2508.21433)) compare summaries with full history inside one uninterrupted run.

The gap: I found no published test of whether a kept workspace helps when the conversation is lost at a point nobody chose, or of whether that depends on what the restarted agent is told about which edits were verified.

## Design: snapshot, interrupt, recover

I do not kill a live run. A reference run goes from start to success, and the harness saves the workspace after every turn. Afterwards, "interrupted at 50%" means: take the snapshot at turn ⌈0.5 × N⌉ of that run (N = its number of turns), restore it in a new container, discard the conversation, and start a fresh agent with the full 20-minute budget. The interruption point is therefore exact and the same for every arm.

![A reference run with marks at 25, 50 and 75 percent of its turns, and the five recovery arms that start from those points: S0 clean workspace, S1 workspace kept, S1n kept with a neutral note, S1v kept with a verification note, S2 clean workspace with the old edits as a patch file.](design.svg)

*The five recovery arms. S1 runs at all three interruption points; S1n, S1v and S2 run at 50% only.*

| Arm | Workspace at the start | What the restarted agent is told |
| --- | --- | --- |
| **S0** cold restart | clean | nothing |
| **S1** workspace kept | as interrupted | nothing |
| **S1n** kept + neutral note | as interrupted | "a previous run was interrupted, its conversation is gone, its edits are still here", then filler sentences with no information |
| **S1v** kept + verification note | as interrupted | the same opening, then the last test command and its result, the files edited after that test, and the files edited before it |
| **S2** optional patch | clean | the old edits to existing files are in `/work/prev_attempt.patch`, unverified, and may be applied or ignored (adapted from Restart-Smart) |

S1n exists so that S1v is not credited for merely announcing the interruption or for being longer. The two notes share their first paragraph word for word and differ in length by less than 1%. Both are built by code from the reference run's logs and snapshots, never by a model.

{{< collapse summary="A real verification note (task 7, interrupted at 50%)" >}}
```text
[Recovery note] A previous run on this task was interrupted before it finished, and its
conversation is no longer available. The repository still contains the edits that run had made.

Verification state at the moment of the interruption:
- Last test command the previous run executed: `cd /app && QT_QPA_PLATFORM=offscreen python -m
  pytest tests/unit/config/test_qtargs_locale.py -v 2>&1 | head -80` (it passed, but the shell
  construct can hide the real exit status, so treat that result as unreliable).
- Edited after that test and never tested: tests/unit/config/test_qtargs_locale.py.
- Edited before that test and unchanged since: qutebrowser/config/configdata.yml,
  qutebrowser/config/qtargs.py.
Nothing else about the previous run is known.
```
{{< /collapse >}}

**Making the restore trustworthy.** A workspace is identified by one git tree id: `git add -A` into a private index file, then `git write-tree`. The agent's own index and HEAD are never touched. The stored patch is `git diff --cached --binary` against the pristine tree. After a restore, the tree id is recomputed in the new container and must equal the snapshot's. A mismatch counts as an infrastructure failure: the run is rerun and never scored. It never happened in the 158 runs. A snapshot costs about 0.2 s per turn and a restore about 1 s. Thirty offline tests cover the mechanism with real git in temporary repositories, including three that must fail: a tampered patch, a wrong starting tree, and a test command whose exit status is masked.

Ignored files (build outputs, caches) and background processes are not carried over.

## Evaluation method

**System.** Qwen3.6-35B-A3B (NVFP4), self-hosted with SGLang 0.5.20 on one RTX PRO 4500. The agent is my Assignment 4 agent (leaderboard package 21a) restricted to a single attempt of 20 minutes, because its usual fresh re-attempt is itself a kind of recovery. The recovery code is one new 293-line file plus 22 changed lines in the agent. Task containers ran on my laptop, at most 8 agents at a time.

**Workload.** SWE-bench Pro tasks from the Assignment 4 local set. A rule written before any run picked them: 12 candidates that an earlier configuration had solved in at least 3 of 4 runs; two reference rounds with the frozen agent (10 of 12 and 11 of 12 solved); a task qualifies if solved in both; a seeded shuffle takes the first 8. They come from five repositories: flipt, openlibrary (2), qutebrowser (3), Proton webclients and element-web. The reference runs supply the snapshots and are not counted as S0 runs.

**Baselines.** S0, the cold restart, is the baseline for every comparison: 4 runs per task. S2 is the adapted published baseline. Every other cell has 3 runs per task.

**Metric.** Pass or fail of the benchmark's hidden tests, which the harness runs after the agent submits. The agent never sees them.

**Hypotheses, fixed before the recovery runs.** Let Δkeep(f) = success(S1 at f) − success(S0), in percentage points.

- **H1, phase effect.** Keeping the workspace hurts early and helps late: Δkeep(75%) − Δkeep(25%) > 0.
- **H1m, mechanism.** At 50%, on workspaces with untested edits, the verification note beats the neutral note by at least 10 points.

Each has a written decision rule (supported, refuted or inconclusive) on a 95% bootstrap interval that resamples tasks first and then runs, with 5,000 draws. The smallest effect I treat as meaningful is 10 points.

A success rate here pools runs: solved runs divided by runs, over all tasks in the cell. A task with four runs therefore weighs a little more than a task with three. This is the definition fixed in the protocol. The results section also gives the estimates with every task weighted equally.

**Protocol.** Hypotheses, decision rules, analysis script, task list, run matrix and all settings were committed and tagged before the first recovery run. Run order was shuffled with a fixed seed inside each task and then executed replicate by replicate, so that a block cut short would stay balanced. Two kinds of cells were not scheduled, by rule: S1 where the workspace was still untouched at the interruption point (task 5 at 25% and 50%; keeping a clean workspace is a cold restart, so that task's S0 runs stand in for S1 in the H1 estimate), and S2 where there was nothing to offer as a patch. The main block is 22 rounds and 158 runs, with no infrastructure failure.

## Results

### Success: no clear difference, and both hypotheses unsupported

| Arm | Runs solved | Turns vs. cold restart (median over tasks) | Mean turns per run | Mean agent time per run |
| --- | --- | --- | --- | --- |
| S0 cold restart | 28/32 (88%) | 1 | 44 | 7.5 min |
| S1 kept, 25% | 20/21 (95%) | 1.01× | 43 | 7.2 min |
| S1 kept, 50% | 20/21 (95%) | 0.68× | 29 | 6.1 min |
| S1 kept, 75% | 24/24 (100%) | 0.43× | 23 | 5.3 min |
| S1n neutral note, 50% | 21/21 (100%) | 0.57× | 29 | 5.6 min |
| S1v verification note, 50% | 20/21 (95%) | 0.48× | 26 | 5.7 min |
| S2 optional patch, 50% | 18/18 (100%) | 0.88× | 41 | 6.7 min |

*Runs solved counts real runs only. The Δkeep estimates below also count task 5's four cold restarts as its S1 runs at 25% and 50%, where its workspace was still untouched, which makes those two rates 22/25 = 88.0% against 28/32 = 87.5% for S0. The last two columns are means over the 6 tasks that have runs in every arm, with tasks weighted equally.*

![Differences in success rate with 95 percent bootstrap intervals. H1 is plus 12.0 points with interval 0.0 to plus 30.8, inconclusive. H1m is minus 8.3 points with interval minus 33.3 to 0.0, refuted. The other differences all have intervals that include or touch zero.](success-differences.svg)

*Success differences in percentage points. Diamonds are the two tested hypotheses; circles are estimates without a threshold.*

- **H1 is inconclusive.** The estimate is +12.0 points with interval [0.0, +30.8]. The direction matches the prediction, but the interval touches zero, so I cannot call it supported. The "hurts early" half of the prediction did not appear at all: Δkeep at 25% is +0.5 points.
- **H1m is refuted.** On the four tasks with untested edits at 50%, the verification note solved 11 of 12 runs and the neutral note 12 of 12: −8.3 points, interval [−33.3, 0.0], entirely below the +10 I had predicted. Telling the agent what was untested did not help it.
- **The optional patch (S2) solved 18 of 18**, not distinguishable from S0 or S1.
- **Weighting does not change the verdicts.** With every task weighted equally instead of pooling runs, Δkeep at 25% is +2.1 points instead of +0.5, and H1 is +10.4 with interval [0.0, +28.1] instead of +12.0: still inconclusive. H1m is unchanged at −8.3, because its four tasks have the same number of runs. I ran this check after a reviewer asked about the weighting.

The seven failed runs were four cold restarts (tasks 5, 5, 6, 8), one S1 at 25% and one S1v at 50% (both task 6), and one S1 at 50% (task 0). Two of them hit the 20-minute cap.

The reason success says so little is a ceiling. I selected tasks the agent solves, so every arm sits between 88% and 100% and there is almost no room to move.

### Cost: where the arms do differ

Everything in this subsection was added after I saw the data. It is descriptive, not a planned test, and has no intervals.

![For each recovery arm, one circle per task shows the turns needed divided by the turns of a cold restart of the same task. Medians: S1 at 25 percent 1.01, S1 at 50 percent 0.68, S1 at 75 percent 0.43, S1n 0.57, S1v 0.48, S2 0.88.](turn-ratio.svg)

*Turns a restarted agent needed, relative to cold restarts of the same task. A turn is one model call and the tool call it makes.*

- **Late interruptions: under half the work.** Kept at 75%, every one of the 8 tasks needed fewer turns than its cold restart, with a median of 0.43×.
- **Early interruptions: no saving.** Kept at 25%, the median is 1.01×, and 4 of 7 tasks needed more turns than a cold restart.
- **The patch on the side is read, but rarely applied.** S2 needed 0.88× the turns of a cold restart, although the same edits were available. In the tool-call logs of the 18 S2 runs, the agent opened the patch file in 15 and applied it with `git apply` in 3 (two runs of one task, one of another). It never reverted it, and in 3 runs it never opened it.

![Stacked horizontal bars of mean turns per run split into locate, edit, test and other. Totals: S0 44, S1 at 25 percent 43, S1 at 50 percent 29, S1 at 75 percent 23, S1n 29, S1v 26, S2 41. Edit turns: 10.2, 8.9, 2.3, 0.6, 3.4, 2.0 and 11.2.](turns-by-phase.svg)

*Where the turns go, using the phase labels the agent logs for each turn. The number on the hatched segment is the edit turns.*

The phase split shows why. A cold restart spends 10.2 turns per run editing. Kept at 75%, the agent spends 0.6: the edits are done, so it reads the code and runs the tests. With the optional patch it spends 11.2: in most runs it reads the old edits and then writes them again by hand. At 25% there is little to keep (often one file, usually untested), and the agent searches as much as it would from scratch.

**What the lost conversation costs.** Each snapshot comes from a real run, so I know how many turns that run still needed: (1 − f) × N. The restarted agent with the workspace kept needed a median of 4.0, 4.5 and 5.4 turns more than that at 25%, 50% and 75%. Single tasks range from 11 fewer to 32 more, so this is a rough figure from one reference trajectory per task.

Agent time fell less than turns (5.3 against 7.5 minutes at 75%), probably because the turns that remain are the slow ones, the test runs.

**A guess about H1m, and a caveat about the motivation.** The motivating table at the top comes from an earlier agent version and all of its solved runs. The eight reference runs that supply this experiment's snapshots come from the frozen version (package 21a, one attempt), and by the same rule they show the opposite trend: 6 of 8 workspaces held untested edits at 25%, 4 of 8 at 50% and 1 of 8 at 75%. In the earlier runs, edits kept arriving with no test after them until late in the run; this version edits early and then tests. So the situation H1m was built for, many untested edits at the moment of the crash, was less common in the experiment than in the data that motivated it, and H1m could only be tested on the 4 tasks where it occurred. The three kept arms at 50% also spend about the same number of turns on tests with or without the note (7.6, 8.2 and 8.5 per run). An agent that already re-tests what it inherits may have little use for a list of what was untested. I did not measure this directly.

## Limitations and threats to validity

- **Narrow scope: only coding tasks.** Every task is a change to a code repository that has a test suite. There the workspace is a git tree, and the agent can check inherited work by running tests. Other long-running agent tasks, such as data analysis, research or operations work, keep their state in other places and often have nothing to run as a check. I did not test any of them, so I cannot say whether the result generalizes beyond coding.
- **Ceiling from task selection.** Tasks were chosen because the agent solved them twice. Success cannot separate the arms here, and the results say nothing about tasks the agent solves only sometimes.
- **Few recovery methods.** I compared five arms, and three of them only at 50%. The state digest, the reset to the last tested state and the full-history control from the proposal were never run. With success this close across the arms, I only know that these few methods do not differ much. I do not know whether a better one exists.
- **Interruption points come from runs that succeeded.** The restarted agent inherits partial work that was on its way to a correct patch. A real crash also hits runs that were going wrong, where keeping the workspace could hurt. This biases the study in favour of keeping.
- **Small sample.** Eight tasks from five repositories, three runs per cell. Intervals on success differences reach 15 to 30 points on at least one side.
- **The cost measures are post hoc.** I chose them after seeing that success was flat. They have no intervals, and some cells cover 6 or 7 tasks rather than 8. Ratios are computed within a task for that reason.
- **No full-history control.** I dropped the arm that continues the same snapshot with the conversation intact. The "lost conversation" figure therefore compares against one earlier trajectory, not a matched control.
- **One model, one agent, one attempt.** A different agent that tests less, or a weaker model, could behave differently, in particular for the verification note.
- **Interruptions fall between turns.** A crash in the middle of a tool call, with a half-written file or a duplicated side effect, is not covered. Background processes and build caches are not restored.
- **Timing environment.** Containers ran under amd64 emulation on a laptop, so minutes are not representative. Turns are the cost measure I rely on.
- **A harness change during setup.** After the first reference round I changed the harness to grade up to three finished tasks at a time. This was before any recovery run and is recorded in the protocol.

## Proposal goals and what changed

I did not fully reach the 75% goal as I wrote it.

- **75% goal (validated instrument and the phase effect): mostly reached.** Done: the snapshot and restore harness with its integrity check; S0 and S1 at three interruption points on 8 tasks with intervals; an answer to H1 (inconclusive); the adapted Restart-Smart baseline. Not done: the full-history control and its validity check, and S2 at 25% and 75%.
- **100% goal: one part.** Done: the mechanism test H1m with the neutral and verification notes. Not done: the reset arm, the state digest and its ablation (H2), the held-out tasks, the boundary conditions and the policy table.
- **125% goal: not attempted.**

What changed since the proposal:

- I started on December 2, five weeks later than planned, and compressed the project into four and a half days before the poster.
- The agent is restricted to one attempt.
- Dropped: the full-history control (and with it H2), the state digest, the reset arm, the held-out set, the cache session.
- H1m is tested at 50% only.
- S2 has no extra tool and no failure monitor: the old edits are a patch file the agent may inspect, apply or revert.
- Two reference rounds instead of three.
- The turn-based measures, the phase split and the conversation-cost figure were added after seeing the data.

## Links

There is no public demo. The repository is private: it is my course repository, `hangzhao1006/modern-ai-system-hangz`, which the course staff can access. Everything for this project is under `final_project/`:

- the protocol (`PROTOCOL.md`), frozen before the recovery runs at commit `7ac2d8f2`, tag `fp-freeze`;
- the recovery code (`harness/src/fp.py`), the offline tests (`tests/test_fp.py`) and the scripts that build the snapshots, notes and schedules;
- the raw measurements: one row per run in `results/runs.csv`, and each round's logs and harness verdicts under `results/main/`;
- the analysis (`analyze.py`, output in `results/summary.json`) and the scripts that draw every figure and compute every number in this post (`blog/`).

## AI use

As the [course policy](https://cs2680.com/policy.html#ai-policy) requires.

**What I delegated.** Claude, in the Cowork app, wrote almost all of the code: the snapshot and recovery file, the scripts that build inputs, schedules and analyses, and the offline tests. It drafted the protocol, watched the runs with me, produced the figures and the poster, and drafted this post. The work was done in Cowork, so there are no Claude Code session files for this project. I also used Codex to review the plan before the runs.

**What I did myself.** I chose the question, which comes from interruptions I saw during an internship. I decided the design and each cut when the schedule was compressed, started every GPU job and ran every round, made the protocol commit before the recovery runs, presented the poster and answered the questions. When Claude asked whether to drop the two tasks that were slowest to grade, I kept the selection rule as written.

**Where it helped.** I had a working harness and thirty offline tests before using any GPU time. The integrity check on restores meant I never had to wonder whether an arm had started from the wrong files.

**Where it misled me, and how I noticed.**

- A harness edit to grade several tasks at once introduced a local variable with the same name as a function. Two reference rounds crashed at startup. I saw the traceback in my terminal and pasted it back. It cost about five minutes of GPU time and a restart of the queue.
- The same edit was supposed to shorten each round. It barely did, because my laptop's CPU was the bottleneck and each grading became slower. I noticed by timing the rounds.
- Claude told me to upload the poster file for printing and later said to wait for more rounds. By then it was printed with 19 of 22 rounds. I had it reprinted with the final numbers.
- When success came out flat, Claude proposed the turn-based measures. They are useful, but they were chosen after seeing the data, and an early draft of my talk said "save the code, not the conversation", which goes beyond what I tested: I have no arm that keeps only the conversation. I label these results as descriptive.

**What it cost.** No API fees: the model was self-hosted. The mistakes above cost about five GPU-minutes and USD 31 for the second poster print. I did not keep track of what the Claude and Codex usage cost, so I cannot give a figure for it. The larger cost is that I did not write the code myself, so I had to go back through the design, the note generator and each figure until I could explain them without help.

---

*Revised on December 9 after the review of the pull request: the post moved to the project folder; the two sets of untested-edit numbers are now attributed to the agent version each describes; the weighting of the success rates is stated, with an equal-weight check; the use of the optional patch is counted from the logs instead of inferred; the repository contents are listed; one figure label was added. No result changed.*
