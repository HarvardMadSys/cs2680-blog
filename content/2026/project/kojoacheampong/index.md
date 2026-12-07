---
title: "What Should an Agent Remember? Structured Project State vs. Summaries on NL2Repo-Bench"
date: 2026-12-08
authors: ["Kojo Acheampong"]
summary: "Under a 64k-token budget, compacting the history in place of stopping added about 9–10 points of tests passed on NL2Repo-Bench, but a structured project state did no better than a plain free-text summary."
tags: ["Context-Management", "Agent-Design", "Benchmarks"]
draft: true
toc: true
# cover: "cover.webp"
---

DRAFT — written for Kojo to rewrite in his own words. Every number comes from `results/` through
`analysis/summarize.py`, `analysis/probes.py`, `analysis/boundary.py` and `docs/FACTS.md`. Delete this
paragraph before publishing.

When a coding agent builds a whole project from a spec, the conversation outgrows any context window long
before the project is done. Something has to be thrown away. This post tests one answer to *what should
survive*: a small, structured project state (the spec's requirements with a status each, the design
decisions, the open work, and facts the harness measures itself) instead of a free-text summary or plain
truncation.

<!--more-->

## The problem

NL2Repo-Bench gives an agent a natural-language specification (`start.md`) and an empty folder, and grades
the repository it builds with the original project's hidden test suite. The specs are long (the 17 tasks
I use run from 4.0k to 16.0k tokens), and the agent works for hundreds of turns. In the paper's runs, Qwen3-235B
passed 13.8–17.9% of tests on average, and the authors call out two failure patterns: stopping early, and
not tracking what is left to do. Across nine models, use of the task-tracking tool correlated with score
(r = 0.71). That is a comparison between models, not evidence that tracking causes the higher scores.

That made me ask a narrower question than "which agent is best": **under a fixed per-call context budget,
does keeping an explicit project state help more than the usual ways of shrinking the context?** If the
agent loses track of requirements when old turns are dropped, a state that carries them forward should
help, and it should help most on tasks whose context fills fastest.

**The gap.** Most published comparisons of context strategies come from issue-fixing benchmarks. The
best known, [The Complexity Trap](https://arxiv.org/abs/2508.21433), found that masking old tool outputs
matches LLM summaries at about half the cost on SWE-bench Verified, where tool outputs fill most of each
turn. On ProgramBench, which also builds programs from scratch, [Salle et al.](https://arxiv.org/abs/2610.31778)
found scores roughly flat across compaction strategies, but summaries silently dropped rules stated only in
the conversation. NL2Repo's own harness configures no condenser (more on its truncation setting below). I
found no controlled test of a requirements-preserving state against truncation and a generic summary on
repository generation from a spec, so the experiment asks whether a structured state beats both when
everything else is held fixed.

## What I built

![The four arms differ only in what is sent once the budget is reached](context_trace.svg)

All four configurations are the same agent: [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)
(bash only, linear history) with the same prompt, tools, model and limits. The prompt is NL2Repo's own
instruction plus the full `start.md`, so the spec is part of every request in every arm. Before each model
call, the harness counts the request with the model's own tokenizer and chat template. Below 48k tokens (a 64k budget minus a 16k reply allowance) all four arms run exactly the same
code: given the same history they send byte-identical requests (an offline test checks this), and real
runs differ only because sampling is random. They differ only in what happens at the trigger:

| Arm | At 48k input tokens |
|---|---|
| **B1 unmodified** | The run ends, as it would on a 64k-context model. The workspace is graded as it is. |
| **B2 truncate** | Drop the oldest turns until the request is at half the trigger. This follows OpenHands' conversation-window truncation: keep the system prompt and task plus the most recent turns. OpenHands keeps about half of the events; B2 cuts by tokens. |
| **A generic summary** | One extra call: "summarize the work so far so you can continue from it." Keep the summary and the newest ~12k tokens of turns. |
| **T project state** | Same trigger, same kept turns and the same one extra call, but the call updates a fixed JSON schema instead of writing prose. |

The project state has two kinds of fields. The model maintains **requirements** (each distinct module,
class, function or behaviour that `start.md` asks for, with status todo / partial / done / verified and a
short piece of evidence), **decisions**, and **open work**. The harness maintains, without the model,
the **files** in the workspace with their line counts and the **last pytest result** found in the
transcript. On a calibration run, the first update pulled 20 requirements out of the cherry spec, e.g.
"R16 [todo]: write cache using zlib compression — Bug: zlib.compress doesn't take compresslevel".

The design choice that matters for the comparison: **T and A follow the same code path until the first compaction
and cost the same one extra call per compaction, with the same 4,096-token output cap.** Any difference between
them comes from *what* survives, not from more compute.

**Model and serving.** I served Qwen3.6-35B-A3B (NVFP4) myself with SGLang on one RTX PRO 4500 (32 GB),
reusing my Assignment 4/5 setup, and ran the agents on an EC2 box. My token counter reads exactly 11 tokens
below the server's prompt count on every call (0.04–0.1%), so the trigger is where I say it is.

## How I evaluated it

- **Tasks.** NL2Repo-Bench at a pinned commit, official grader unchanged. I filtered the 104 tasks by fixed
  rules (image ≤ 1 GB, spec ≤ 80 KB, no documented grader bugs, an explicit pytest path), shuffled each
  difficulty tier with seed 2680, and took the first tasks that passed a **grader check**: an empty
  submission must score ≤ 10%, and the upstream release, where it exists on PyPI, should score near 100%.
  That check threw out autorccar (an empty folder scores 46%) and two tasks whose images ship the real
  package in site-packages (the agent could have copied it). I ended with 3 calibration tasks and **14
  held-out tasks: 8 Easy, 4 Medium, 2 Hard**.
- **Sandbox.** Each run gets the task's own grading image with `/workspace` emptied (right Python, deps
  installed, hidden tests gone) and **no network**. One NL2Repo reproduction found a task going from 52 to
  203 passed tests when the agent could reach the internet.
- **Limits.** 150 agent steps, 60 minutes, 180 s per command, the same in every arm.
- **Protocol.** 14 tasks × 4 arms × 3 runs = 168 runs in a seeded random order, 16 at a time on one GPU, so
  every arm saw the same server load. I froze the protocol in a commit 10 seconds before the first held-out
  run started, after a 12-run calibration on separate tasks. Only infrastructure failures could be rerun.
- **Metric.** The official score: tests passed / tests declared, averaged over runs and then over tasks.
  I compare arms as paired per-task differences with a 95% bootstrap confidence interval over tasks.
- **Boundary.** B1 vs T on six of the tasks with a 128k budget (96k trigger), 3 runs each.

## Results

The short version: **giving the agent any way to keep going past the budget helps, but the structure of
what it keeps did not matter.** Over 168 runs:

| | B1 unmodified | B2 truncate | A summary | T state |
|---|---|---|---|---|
| Mean tests passed (over 14 tasks) | 38.7% | 43.4% | **49.0%** | 47.3% |
| Runs that pass every test | 1/42 | 3/42 | 4/42 | 4/42 |
| Runs that hit the 48k trigger | 90% | 93% | 93% | 90% |
| Steps per run | 32 | 115 | 110 | 111 |
| Compactions per run | — | 3.5 | 3.1 | 3.3 |
| Wall time per run | 17 min | 47 min | 46 min | 47 min |

![Per-task pass rate by arm](pass_by_task.svg)

![Paired differences with 95% bootstrap confidence intervals over the 14 tasks](paired_diffs.svg)

Paired by task (each task's mean over its three runs), with 95% bootstrap confidence intervals:

- **T vs B1: +8.5 points [+1.5, +15.6]**, T ahead on 10 of 14 tasks. The project state clearly beats
  stopping at the budget. This was the primary hypothesis, and it holds.
- **T vs A: −1.7 points [−6.8, +2.5]**, 7 wins and 5 losses. The structured state did **not** beat a
  generic summary; if anything it was slightly worse. This is the comparison that tests the mechanism,
  and the hypothesis that structure helps beyond summarizing is not supported.
- **T vs B2: +3.8 points [−2.1, +9.7]**, 8 wins and 4 losses. Ahead of plain truncation on average, but the
  interval includes zero, so I can't claim it.
- **A vs B1: +10.3 points [+5.0, +16.3]** — the largest and clearest effect in the study is simply
  summarizing instead of stopping.

The tiers tell the same story. On the 8 Easy tasks, A averaged 74.5% and T 70.7%; on the 4 Medium tasks,
T 20.7% and A 19.2%; on the 2 Hard tasks both were at about 6.5%. One Medium task, typing_extensions,
scored 0 in every run of every arm, so it adds nothing to any comparison.

Some tasks swing wildly from run to run. python-slugify went from 0% to over 70% between runs of the
same arm (T: 48.4% ± 34.3; B2: 23.2% ± 32.8), which is why I average three runs per task and compare by
task rather than by run.

### Was the mechanism exercised?

Yes. 90–93% of runs reached the 48k trigger, and the compacting arms compacted three to four times per
run. B1 hit the trigger at step 34 on average, so without compaction the agent gets under a quarter of the
150-step budget. About half of the B2, A and T runs ended at a cap rather than by submitting: 11–14 hit
the step limit and 7–9 the 60-minute limit (the GPU was shared by 16 runs at once). The arms hit the caps
at the same rate, but it means most runs were still working when they stopped.

### Context pressure

![Effect by context pressure: tasks split by how fast B1 filled its context](pressure.svg)

I pre-registered a split of the tasks by how fast the unmodified agent filled its context (B1's step at
the trigger: 15 steps for xlrd and voluptuous, over 100 for decouple and coverage_shield, whose agents
usually finished first). The predicted pattern shows up for T vs B1: +10.0 points on the faster-filling
half vs +7.1 on the slower half. But the intervals overlap almost entirely ([+0.0, +20.3] vs
[−2.7, +16.6]), so this is a direction, not a finding. T vs A was +0.3 on the high-pressure half and −3.8
on the low half: even where context filled fastest, structure only caught up with the summary.

### What it cost

![Input tokens and wall time per run](cost.svg)

The compacting arms used about 4.4× the input tokens of B1 (3.6–3.7M vs 0.85M per run), almost all of it
from running ~110 steps instead of ~32. T and A cost the same in total, but **T's compaction call is more
expensive**: 1,319 output tokens and 40 seconds per compaction against A's 563 tokens and 23 seconds,
because it rewrites the whole JSON state each time. That is 133 s of each T run spent compacting vs 72 s
for A.

### One level deeper

I logged what the agent did after each compaction:

| per run | B2 truncate | A summary | T state |
|---|---|---|---|
| rewrites of files that already existed, per 100 steps after the first compaction | 20.1 | 15.5 | 17.6 |
| pytest runs | 3.1 | 2.3 | 3.8 |
| re-reads of `start.md` per 100 steps after the first compaction | 0.05 | 0.02 | 0.14 |
| compactions followed by fewer passing tests | 3% | 5% | 4% |

Truncation leads to the most rewriting of files the agent had already written (it forgets they exist).
Both summaries reduce that, but the state, which lists every file with its line count, did not reduce it
more than the free-text summary. The agent almost never re-reads the spec in any arm because the spec is
in every request, which hints at why the requirements checklist added little: the information it carries
forward was never lost in the first place. The one thing T measurably changed was testing: its agents ran
pytest 65% more often than A's, perhaps because the state shows "last test run" prominently.

### Why didn't structure help?

My best explanations, from the logs:

1. **The spec never leaves the prompt.** I kept `start.md` in every request in every arm, so the
   requirements the state tracks are always visible anyway. The proposal's premise, that requirements get
   lost, doesn't apply when the spec is pinned.
2. **The free-text summary keeps procedure.** When the summary call worked, A's summaries are the model's
   own prose (median 262 words); 92% of them mention tests and 41% mention failures. T's schema forces short
   entries (≤ 20–25 words) with a status label, which leaves less room for how things were run and what
   broke. This is a plausible reason, not one I tested. (The call often did not work; see "A's summary call
   often returned no summary" under Limitations.)
3. **The measured fields were thin.** The agent ran pytest only 2–4 times per run, so at 62% of T's
   compactions (87 of 140) there was no test result yet for the harness to record.

### Follow-up (exploratory): does T need the summary too?

Explanation 2 suggests T lost the narrative that a summary keeps. So after the main study I added an arm,
**TS**, that gets both at every compaction: A's summary call and T's state call, sent in parallel from the
same context, with the summary placed before the state. Everything else is unchanged. I wrote down the
predictions before running it (`docs/PREREG_TS.md`) and re-ran A and T in the same session as controls, so
all three arms share the same server and load: 14 tasks × 3 arms × 3 runs = 126 runs (one rerun under the
infrastructure rule, when a finished workspace failed to copy out). It was decided after seeing the main
results, so treat it as exploratory.

| same session | A summary | T state | TS state + summary |
|---|---|---|---|
| mean tests passed | 46.8% | 47.7% | 46.2% |
| output tokens per compaction | 617 | 1,280 | 1,936 |
| seconds per compaction | 26 | 41 | 49 |

TS did not beat the summary alone, **TS − A = −0.6 points [−9.8, +9.8]**, and adding the summary to the
state did not help the state either, **TS − T = −1.5 [−6.3, +2.9]**. The rerun also reproduced the main
study's null: T − A came out at +0.9 [−5.7, +10.6] this time, against −1.7 before, and A and T each scored
within 2.2 points of their main-study means. So explanation 2 gets no support: putting the narrative back
changed nothing measurable, which leaves the pinned spec (explanation 1) as the likelier reason. The
intervals are wide, though; with 14 tasks, an effect of a few points either way would not show up. And I
found afterwards that TS's summary call returned a command instead of a summary at 58% of its compactions
(see Limitations), so TS often had no narrative to add. That makes it a weaker test of explanation 2 than
I meant it to be.

### Follow-up 2 (exploratory): drop the code, not the history

Counting what fills the context explains why neither summary nor state could do much. At the 48k trigger,
the agent's own file writes (the code inside its heredoc commands) are 54% of the request, and about half of
those copies are stale because the file was rewritten later; tool outputs are only 8%. So I tried an arm that
removes exactly that block. At the trigger, **E** replaces the body of every heredoc file write older than
the newest ~12k tokens with one line, `[omitted by the harness to save context: N lines written to PATH; the
file is on disk, read it for its current contents]`, and keeps the rest of the history word for word. If
that brings the request under 36k, there is no summary call; otherwise A's summary follows. (Stripping old
write bodies is not new: CliffCompaction does it in mini-swe-agent too.) Predictions were written down first
(`docs/PREREG_E.md`), with A re-run in the same session: 14 tasks × 2 arms × 3 runs = 84 runs, no reruns.

| same session | A summary | E stub old writes |
|---|---|---|
| mean tests passed | 46.4% | 40.5% |
| summary calls per run | 2.83 | 2.02 |
| seconds in summary calls per run | 67 | 39 |
| first summary (median step) | 31 | 56 |

The mechanism worked as predicted: each elision freed about 12k tokens, 40% of triggers needed no model call,
and E made 0.81 fewer summary calls per run [0.50, 1.14]. The pass rate did not follow: **E − A = −6.0 points
[−14.2, +1.9]**, inconclusive but leaning the wrong way.

The likely reason is a failure mode I had predicted would not happen. In 13 of the 42 E runs the agent
re-issued one of its old commands as it now appeared, a heredoc whose body was the placeholder line, and so
overwrote a project file with one line of text (18 times in all; a 14th run did the same to three scratch
scripts). Most of those files were rewritten within a few steps; three never were. Splitting the runs after
the fact, the E runs that never copied the placeholder scored
47.8% against A's 49.8% on the same tasks, and the ones that did scored 25.8% against 39.7%. That split is
correlational (a run that is already going badly may be likelier to copy), but it says where the loss is. A
placeholder that sits where the code used to be looks like code to copy. A safer version would replace the
whole command with a shell comment, so a copy does nothing, or point to an interface map that the harness
rebuilds from the files on disk.

## Boundary condition (128k budget)

To see whether the project state matters less when the model simply has more room, I reran B1 and T on six
of the tasks (2 per tier) with the budget doubled to 128k (trigger at 96k), three runs each.

| 6 boundary tasks | B1 @64k | T @64k | B1 @128k | T @128k |
|---|---|---|---|---|
| mean tests passed | 12.6% | 26.9% | 20.7% | 31.4% |
| steps per run | 25 | 118 | 76 | 120 |
| compactions per run | — | 3.9 | — | 1.2 |

The gap between T and B1 shrank from **+14.3 points [+4.5, +24.8]** at 64k to **+10.7 [+1.9, +19.6]** at
128k, a change of −3.6 points [−12.1, +1.9]. That is the direction I predicted (more room, less to gain from
compaction), but the interval includes zero, and most of it comes from one task (jsonlines: +32 → +9).
The unmodified agent is the one that benefits from the bigger budget: it gets 76 steps instead of 25 before
it stops.

One deviation from the plan: I ran the 128k phase 8 runs at a time instead of 16, because each 128k
context needs about twice the GPU cache. The lighter load made T's model calls faster at 128k (17 s vs
30 s per call) and no 128k run hit the time limit, which favours T at 128k. That pushes the measured
change toward zero, so the real shrinkage is, if anything, larger than −3.6.

## Limitations

- **A's summary call often returned no summary.** I found this after every run was done, while adding TS to
  the demo. The summary request said "reply with the summary only; do not call any tool," but in 49 of A's
  130 summary calls in the main study (38%, in 26 of the 39 runs that compacted) the model kept working
  instead and wrote its next bash command. The server passed that text back as the reply, the harness only
  checked that the reply was not empty, and the command went into the request where the summary belonged,
  replacing the previous summary. TS's summary call did this 58% of the time. T's state call did not: its
  reply must parse as JSON, and all 140 parsed on the first try. So the defect works against A, not T, and
  cannot be why T failed to beat A; T − A compares T with A as it actually ran. T − B1 is unaffected. A fix
  for a next version is to treat a reply that contains a tool call as a failed summary, retry, and keep the
  previous summary (`docs/summary_quality.md`, `analysis/summary_quality.py`).
- **One model, one scaffold, 14 tasks.** A 14-task bootstrap only detects large effects; a confidence
  interval that spans zero is inconclusive, not evidence of no effect. T − A could reliably detect (80%
  power) only a difference of about 7 points or more, so it cannot tell a small benefit of structure from
  none, though its upper bound does rule out structure adding more than about 2.5 points. Nearly all of the
  variance in T − A is run-to-run randomness (the same arm on the same task varies by several points), so
  more runs per task would be the cheapest way to narrow it; T − B1 varies mostly because tasks differ, which
  only more tasks would fix (`docs/power.md`).
- **The step and time caps** end many runs before the agent is done, and long runs hit the 60-minute limit
  more often when the GPU is busy. The caps are equal across arms and the order is shuffled, but they shape
  what "longer working memory" can buy.
- **B1 is weak by construction.** Ending at the trigger is what an unmodified harness does on a 64k model,
  but it also means B1 gets far fewer steps. B2 and A are the fair comparisons for the mechanism.
- **Grader quirks.** The official grader overlays the agent's files on the image and deletes packaging files
  but not `*.egg-info`; in calibration one plac run lost every test to a `pkg_resources.VersionConflict`.
  A submission whose tests hang scores 0 (the official grader has no timeout at all).
- **Install failures don't zero a run.** The grading image puts `/workspace` on `PYTHONPATH`, so 17 of
  the 22 runs whose `pip install` failed still scored 61–100%.
- **The generic summary prompt is one of many.** A different summarizer could change A's result. OpenHands
  ships a structured condenser whose fields are close to T's, but I found no published evaluation of it.
- **T replaces the summary rather than adding to it.** T's compaction call returns only the JSON state
  (requirements, decisions, open work), and the harness adds the file list and the last test result. Nothing
  in it records what was tried or what is half-done, which A's free-text summary can. So T ≈ A could mean
  the structure helped about as much as losing that narrative hurt. I tested an arm with both afterwards
  (exploratory, see "Follow-up" above), and it did no better.
- **E's result is about one placeholder design.** E's placeholder sat inside the agent's own command, and in 13
  of 42 E runs the agent copied it over project files. That tests this placeholder, not eliding old writes in general.

## What I would try next

The post hoc analyses point at three next steps, in the order I would run them.

1. **Fix the summary call, then rerun A against T with more runs per task.** The defect handicapped A,
   and T − A's spread is almost all run-to-run randomness. Nine runs per task instead of three would narrow
   its interval from about 9 points wide to about 6 (`docs/power.md`). That is the cheapest way to tell a
   small benefit of structure from none.
2. **Unpin the spec.** Explanation 1 says the state adds little because the spec is in every request. The
   direct test is to drop the spec from the request after the first compaction, in both A and T, so the
   only reminder of the requirements is what each arm carried forward (the agent could still read
   `start.md` from disk). If structure matters anywhere in this setup, it should matter there.
3. **A copy-proof E.** Replace the whole stale write command with a shell comment, so a copied stub does
   nothing. That would separate E's mechanism, which worked (0.81 fewer summary calls per run), from the
   placeholder copying that probably cost it its pass rate.

I also checked two graph-based ideas offline, on the logs I already had, and decided not to run them:

- **An interface map built from the code on disk**: each file's classes, function signatures and imports,
  about 2.4k tokens at the median, rebuilt at every compaction. In E's logs (`docs/reread_e.md`) a stub
  rarely sent the agent back: 52 reads of stub-hidden files across 42 runs, while most reads of hidden files
  (155 of 207) came after a summary had already dropped the turns. Reads that only looked up an interface
  came to about 2k tokens per run in total, less than one copy of the map, so the map could not pay for
  itself here. The mistake it would prevent is the blind rewrite: rewriting a file the agent could not see
  dropped at least one public name (a function, class or constant) 27–36% of the time, against 9% when the
  file was in view.
- **Dropping by dependency**: when stubbing is not enough, keep only the old steps the recent work depends on
  (those that share file paths or identifiers with it) and drop the rest before falling back to a summary.
  Before spending GPU time I replayed it over the 126 logged histories, with a bar fixed in advance: summary
  calls per run had to fall to half of E's. It reached 1.42 against E's 2.18 (the bar was 1.09), and even
  dropping every old step reached only 1.29 (`docs/replay_ed.md`). When stubbing cannot get the request
  under the threshold, the system prompt and spec are 27% of it and the newest turns another 26%, and no
  rule for choosing among old steps can remove those.

## Goals and what changed since the proposal

- **Model:** the proposal used Qwen3-Coder-Next. At 4-bit it is ~45–48 GB, which does not fit one 32 GB GPU,
  and on my laptop a cold 48k prompt takes 2–2.5 minutes. I switched to Qwen3.6-35B-A3B, which I could
  already serve and whose model card reports higher SWE-bench and Terminal-Bench scores.
- **Second baseline:** the proposal planned to reproduce NL2Repo's own context policy inside the same
  scaffold. Its released config pins OpenHands 0.56 with `condenser = "noop"` and
  `enable_history_truncation = true`, but in that version an overflow only emits a condensation request,
  which the no-op condenser ignores, so nothing is actually truncated (from reading the 0.56 source; I did
  not run it). B2 therefore follows OpenHands' conversation-window truncation instead, still inside the
  same scaffold, so the comparison stays controlled.
- **Tasks:** 14 held-out tasks (8/4/2) plus 3 calibration, instead of 12 + 6.
- **Goals:** 75% (working harness with calibration results) reached Dec 1. **100% reached Dec 2**: the full
  held-out matrix (14 tasks × 4 arms × 3 runs) with both baselines and the ablation, plus the 128k boundary,
  with no infrastructure failures. The 125% goal (a 256k condition) was not attempted.

## Links

- Code, raw results (every run's `result.json`, per-call logs and full trajectories) and the scripts that make
  every figure: <https://github.com/Mascerade/structured-memory-coding-agents>
- Demo: <https://mascerade.github.io/structured-memory-coding-agents/demo/replay.html> (also `demo/replay.html` in the repository, which works offline). It replays one task's A,
  T and TS runs side by side, step by step, with what each kept after every compaction, and flags each
  summary call that returned a command instead of a summary.

## AI use

TODO(Kojo): write this in your own words. The facts (what was delegated, what you decided, where Claude
Code misled or slipped and how each was caught, and the cost) are collected in the project repo's
`docs/AI_USE_NOTES.md`.
