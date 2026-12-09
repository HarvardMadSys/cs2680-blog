---
title: "Missing Links: When an Agent Drops a Tool Result It Still Needs"
date: 2026-12-08
authors: ["Jeffrey Zhou"]
summary: "ContextRender keeps an old tool result once the agent has been seen copying a value from it; on my 96 held-out tasks that was worth about 50 points of task success when the copy was exact and nothing when the dependency left no text behind. Tracking what each tool call reads and writes recovered those cases on my tasks, but it did no better than a plain summary and showed no clear gain on AppWorld."
tags: ["context-management", "agent-memory", "benchmarking", "measurement"]
draft: false
toc: true
---

For my final project I tried out a recent method for deciding which old tool results an agent keeps in its prompt. I learned a lot about limitations to how agents currently manage token budgets.

<!--more-->

## 1. The Problem and the Gap

An agent that calls tools puts every tool result into its prompt. Once there have been around a dozen calls, the prompt gets too long and so something must be dropped. The danger is dropping a result that a later step will need. For my tasks, call 3 returns a one-time code, call 15 must send that code, and the history in between is 9,000 to 13,000 tokens against a budget of 6,000.

The closest existing system is ContextRender [1]. It scores each old result on three things: how recent it is, how similar it is to what the agent is currently doing, and whether the agent has already copied out a value from it. The third signal is the new idea. If a later call repeats an ID that first appeared in an earlier result, ContextRender draws a link between them and keeps the earlier result. In the paper this is competitive with full history on AppWorld [4] and on question-answering tasks, at a much lower inference cost.

The gap that I wanted to test is that this signal is backward-looking. It can only save a result after a copy has already happened, and only if the copy is an exact string. I could not find any published result that separates three cases on otherwise identical tasks: the value was copied exactly, the value was copied but reformatted, and the later step depends on what the earlier call did without sharing any text with it. I also wanted to know if recording what each tool call reads and writes would recover whatever the reuse signal misses.

I wrote down two hypotheses in the proposal before running anything. H1: at a fixed 6,000-token budget the reuse signal helps only where the trace already contains an exact copy, the gain is at least 5 points smaller for implicit dependencies, and there is no gain when the critical step is the first use. H2: for implicit dependencies, a selector that tracks tool reads and writes beats ContextRender at the same budget.

## 2. What I Built

**The tasks.** There are 8 domains with 4 workflow templates each, so 32 templates. Every template has one list of 10 to 18 steps, and comes in four versions that differ in exactly one intermediate step:

| Version | The intermediate step | Is there a string linking it to the earlier result? |
| --- | --- | --- |
| Explicit | passes the ID from the earlier result, unchanged | yes |
| Transformed | passes the same ID reformatted (`RSV-2IG8RR` becomes `rsv2ig8rr`) | no |
| Implicit | takes no value, but reads state the earlier call wrote | no |
| Control | unrelated; the critical step is the first use | no |

In one warehouse template, call 3 is `reserve_stock`, which returns a reservation ID and a release code. The release code appears nowhere else: the database keeps only its hash and calling `reserve_stock` again errors without showing it. Call 15 is `release_shipment` which needs that code and is identical in all four versions. In between are large lookups, steps that copy a field into a note, and an unrelated write. Success is assertions on the final database or file state so there's no LLM judge. 8 templates were for development and 24 were held out giving 96 held-out tasks (72 with a dependency and 24 controls).

**The policies.** Each policy sees the same history and picks which earlier results to show. Unshown results are replaced with a one-line marker and the agent's own text and calls are always kept.

| Policy | What it keeps |
| --- | --- |
| Full history | everything (no budget) |
| Sliding window | the newest results that fit |
| ContextRender | recency + reuse + relevance, as published, with the published weights |
| ContextRender without reuse | the same with the reuse weight set to 0 |
| Causal GC | my extension, below |
| Causal GC without reuse | Causal GC using only the read/write log |

ContextRender is my implementation of the paper, not code from its authors. I note how it differs in section 7.

**Causal GC** is my own design. For every tool call the sandbox records which records it read and which ones it changed. This record is stored outside the prompt so it costs no tokens. Before each step the selector sorts old results into groups using this record and fills the prompt from the first group down:

1. The latest change to a record that some not-yet-called tool still needs to act on, plus whatever that change was based on. These are kept first because the acknowledgment of a change often contains something you can't get again.
2. Failed calls and calls to tools that declare no effects.
3. Changes that were overwritten or that no remaining tool touches.
4. Lookups, which can be repeated.

Within each group it ranks by ContextRender's score. The difference from ContextRender is when protection begins. ContextRender protects a result once it has been reused. Causal GC protects it starting when the change is made, for as long as something might still depend on it. Here is what each policy keeps right before call 15 of the implicit warehouse task (history is 10,958 tokens, budget 6,000):

```
call  tool                      tokens   window CR no-reuse      CR GC no-reuse      GC
   2  get_order                    932        -           -       -           -    kept
   3  reserve_stock                955        -           -       -        kept    kept  <- needed
   6  get_inbound_shipment         861        -           -    kept           -       -
   9  get_dock                     994     kept        kept    kept           -       -
  13  get_inbound_shipment        1025     kept        kept    kept        kept    kept
  14  get_carrier                 1042     kept        kept    kept        kept    kept
      needed result in context?            LOST        LOST    LOST          OK      OK
```

(CR is ContextRender and GC is Causal GC. I removed 8 rows to keep it short.)

## 3. How I Evaluated It

**Baselines.** Full history, sliding window, ContextRender, and ContextRender with reuse off. I also ran one secondary baseline, an ACON-style [3] LLM summary of the older history.

**Workload.** The 96 held-out tasks from above. I built a separate 8-template stress suite after the main run, which I describe in section 6. I also ran a scripted check and a small live run on AppWorld, both described in section 5.

**Models.** Claude Haiku 5.5 with thinking off, and Gemma 4 26B on a rented GPU. On the last day I added a small slice on a stronger model, Claude Sonnet 5.5: ContextRender and Causal GC on the explicit and implicit versions, one repetition, so 96 runs.

**Metrics.** (1) Scripted retention: replay the reference trajectory and ask each policy whether the needed result would be in the prompt at the critical step. This uses no model calls. (2) Live task success: the agent runs the task end to end under each policy and I check the final state. (3) The difference between ContextRender with and without reuse, per version. (4) Input tokens and dollars per successful task.

**Protocol.** I iterated on prompts and on one Causal GC fix using only the 8 development templates. Then the task generator, tool contracts, weights, prompts and analysis script were frozen before the first held-out run. Each held-out task ran 3 times per policy, which is 1,728 runs per model and 72 per bar. Confidence intervals are 95% bootstrap intervals over the 24 templates. If an interval includes 0 I call the result inconclusive.

## 4. Results

Both hypotheses held on every measure.

| | Scripted retention | Live success, Haiku 5.5 | Live success, Gemma 4 26B |
| --- | --- | --- | --- |
| H1: reuse signal helps on explicit links | +54 [33, 75] | +49 [32, 65] | +57 [40, 72] |
| H1: that gain minus the gain on implicit links | 54 [33, 75] | 49 [32, 65] | 51 [33, 68] |
| H1: gain on first use (control) | 0 [0, 0] | -1 [-4, 0] | +4 [0, 8] |
| H2: Causal GC minus ContextRender on implicit links | +100 [100, 100] | +94 [89, 99] | +68 [54, 81] |

Numbers are percentage points with 95% intervals. The reuse signal is worth about 50 points where the agent visibly copied the value and nothing where it did not.

![Grouped bar chart of task success at a 6,000-token budget for six policies and four kinds of dependency, one panel per model. On Claude Haiku 5.5, ContextRender scores 49, 25, 1 and 0 percent on explicit, transformed, implicit and control tasks, Causal GC scores 100, 100, 96 and 100, full history scores 99 throughout, and sliding window scores 0. On Gemma 4 26B, ContextRender scores 60, 22, 6 and 4, Causal GC scores 62, 61, 74 and 67, and full history scores 62, 61, 72 and 69.](success-6k.svg "Figure 1. Task success at a 6,000-token history budget on the 96 held-out tasks, 72 runs per bar. Error bars are 95% confidence intervals from a bootstrap over the 24 task templates.")

On Haiku, ContextRender completes 49% of explicit tasks, 25% of transformed, 1% of implicit and 0% of controls. Causal GC is at 96 to 100% on all four, which matches full history (99%). Sliding window never completes a task. On Gemma the ceiling is lower because it often fumbles the note-copying steps, but the pattern is the same: ContextRender falls off across the versions and Causal GC stays level with full history.

Two things surprised me.

The transformed version was not zero in live runs, although the scripted trace gives the reuse signal nothing to match. The agent creates the evidence itself. Haiku wrote the original ID in its own reasoning in 82 to 90% of runs, which gives ContextRender an exact string to link.

On Gemma, a failed attempt can bring a result back. Gemma usually tries the critical call without the code. The error changes what the agent is talking about, the relevance score for the old result goes up, and ContextRender shows it again on the next step. Haiku mostly declines to call without the code, so it does not get this second chance.

**A stronger model didn't fix it.** I wanted to know if the failure was just a weak model losing track. On Claude Sonnet 5.5 the numbers are almost the same as on Haiku:

| Sonnet 5.5, 6,000-token budget | Explicit | Implicit |
| --- | --- | --- |
| ContextRender | 46 [25, 67] | 4 [0, 12] |
| Causal GC | 100 [100, 100] | 100 [100, 100] |

Task success in percent, 24 runs per cell, 95% intervals over templates. The gap between the two policies is 54 points [33, 75] on explicit tasks and 96 points [88, 100] on implicit ones. A better model cannot use a code that is not in its prompt. I did not run full history or the other policies on Sonnet, so this slice has no ceiling row.

On cost, selection saved less than I expected. On Haiku a full-history run used about 200,000 input tokens and a Causal GC run about 160,000, since the agent's own text and calls are always kept. Per successful task that is <span>$0.021</span> for full history, <span>$0.017</span> for Causal GC and <span>$0.092</span> for ContextRender, which pays for many runs that fail.

## 5. A Check on a Public Benchmark

My tasks are synthetic, so I checked the same question on AppWorld [4], first with a scripted analysis that doesn't need any model calls and then with a small live run. AppWorld ships a gold solution for each of its 147 train and dev tasks as a list of API calls. I replayed those calls against the real AppWorld apps to get each response and then, for every call, traced each argument value back to the earlier response it first appeared in. That gives 2,230 dependencies across 121 tasks. 462 of them (21%) are first uses, where no earlier call had taken anything from that response. For each one I asked each policy whether the source response would still be in the prompt. Gold responses are small, so the budget here is half, or a quarter, of the result tokens so far.

| Source response still in the prompt (%) | Sliding window | ContextRender without reuse | ContextRender | Causal GC (observed effects) |
| --- | --- | --- | --- | --- |
| Budget 50%: repeat use (1,768) | 13 [8, 19] | 60 [51, 69] | 72 [64, 79] | 72 [64, 79] |
| Budget 50%: first use (462) | 51 [36, 62] | 50 [36, 62] | 49 [35, 61] | 46 [31, 58] |
| Budget 50%: first use, 5 or more calls later (329) | 35 [23, 48] | 35 [25, 45] | 33 [24, 41] | 28 [20, 37] |
| Budget 25%: repeat use (1,768) | 7 [3, 11] | 48 [38, 58] | 64 [57, 71] | 63 [56, 70] |
| Budget 25%: first use (462) | 40 [24, 53] | 38 [23, 53] | 35 [21, 49] | 37 [22, 52] |
| Budget 25%: first use, 5 or more calls later (329) | 19 [11, 28] | 18 [12, 25] | 14 [9, 20] | 16 [11, 22] |

Intervals are 95%, from a bootstrap over AppWorld's 40 task templates. This tells me three things.

**The reuse signal works the way the paper says it does.** For repeat uses, which are 79% of the dependencies, it moves retention from 60% to 72% at the larger budget and from 48% to 64% at the smaller one. Most of that is login tokens, which every later call copies.

**I saw the same first-use gap on AppWorld.** For first uses the reuse signal does nothing (49% against 50%, and 35% against 38%), which is what H1 predicts. First uses that come 5 or more calls after their source are 15% of all dependencies, and no policy keeps more than about a third of them.

**My method didn't help here.** Causal GC built from observed reads and writes is level with ContextRender on every row. This is because of what the missing results are: 90% of first-use sources on AppWorld are lookups, and Causal GC drops lookups first on the theory that they can be fetched again. The write acknowledgements it protects are mostly logins, and ContextRender already keeps those, because every later call copies the login token and that is exactly the signal it uses. So AppWorld confirms the gap I set out to find and does not confirm my fix for it.

This is a scripted check on gold trajectories. The gold programs hold values in variables, so a dropped response would not always hurt a real AppWorld agent, and real agent trajectories are longer than gold ones. So I also ran a live agent.

**Live agent runs.** I ran Haiku 5.5 as a live agent on AppWorld's dev split: 57 tasks from 19 templates, one run per task and policy, 456 runs in all. The agent writes one block of Python per step, AppWorld runs it, and the policy decides which earlier outputs stay in the prompt. The agent's own code is always shown. Success is AppWorld's own check of the final database state.

| Policy | Budget 3,000: task success (%) | Minus ContextRender | Budget 1,500: task success (%) | Minus ContextRender | Steps per task at 1,500 |
| --- | --- | --- | --- | --- | --- |
| Full history (no budget) | 84 [74, 93] | +4 [-5, +14] | 84 [74, 93] | +9 [-5, +23] | 10.5 |
| Sliding window | 79 [63, 93] | -2 [-12, +9] | 72 [56, 84] | -4 [-19, +14] | 14.3 |
| ContextRender without reuse | 75 [60, 89] | -5 [-11, 0] | not run | not run | not run |
| ContextRender | 81 [68, 93] | | 75 [60, 89] | | 15.2 |
| Causal GC (observed effects) | 79 [63, 93] | -2 [-14, +12] | 82 [68, 93] | +7 [-7, +21] | 16.0 |

Intervals are 95%, from a bootstrap over the 19 templates. Every difference from ContextRender has an interval that includes zero, so **this run does not separate the policies.** With a 3,000 token budget the policies hide about a quarter of the outputs and all land within 6 points of each other. At 1,500 tokens they hide about 60%, ContextRender drops to 75% and Causal GC stays at 82%, which agrees in direction with my synthetic result, but 7 points with an interval of -7 to +21 is not evidence. What the tighter budget clearly does is make the agent work harder: about 15 steps per task instead of 10.5, because it goes back for what was hidden. That refetching is why trimming saved almost nothing here: the cost per solved task was about the same as with full history.

Two things limit this run. It is one repetition on 57 tasks, so the intervals are 25 to 30 points wide. And my agent keeps a Python session between steps, so a value it stored in a variable survives even when the output that printed it is hidden. That makes it less sensitive to dropped results than an agent that makes one tool call at a time, which is the setting my synthetic tasks use.

## 6. Where My Method Did Worse

**At half the budget my full method lost to a simpler version of itself.** At 3,000 tokens the version with the reuse signal added back completes far fewer tasks than the version that only uses the read/write log.

![Grouped bar chart of task success at a 3,000-token budget, one panel per model. On Claude Haiku 5.5, Causal GC without reuse scores 88, 92, 88 and 100 percent on explicit, transformed, implicit and control tasks, full Causal GC scores 71, 54, 29 and 12, and ContextRender scores 4, 4, 0 and 0. On Gemma 4 26B, Causal GC without reuse scores 75, 83, 96 and 83, full Causal GC scores 75, 62, 62 and 54, and ContextRender scores 12, 0, 0 and 0. Sliding window scores 0 everywhere.](success-3k.svg "Figure 2. Task success at a 3,000-token history budget, one repetition (24 runs per bar). The full Causal GC, which adds the reuse signal back, is worse than the version without it on both models.")

The cause is the part of the design that I thought was the clever part. Full Causal GC also follows copied strings backward, so a lookup whose ID fed an earlier change gets pulled into the protected group. With 6,000 tokens there is room for those. With 3,000 they crowd out the one result that the task needs. At 6,000 tokens the reuse signal adds nothing on top of the read/write log either. So the simpler variant is the one that I would keep.

**A plain summary did just as well.** The ACON-style summary completes 96 to 100% of tasks on Haiku, level with Causal GC. On Gemma it completes 79 to 88%, which beats every selection policy and full history (61 to 72%) while using the fewest input tokens (100,000 per run against 171,000). The needed value in my tasks is short and has a label, so a summary carries it. The proposal guessed that summaries "might lose important information like exact ids" and on these tasks that was wrong. This baseline ran once per model, so 24 runs per cell.

**I also tested reads that get overwritten.** After the main run I built 8 stress templates where the needed value sits in a *lookup* of a record that gets overwritten right after, so it can't be fetched again. The read/write-only Causal GC ranks that lookup as a stale read and drops it, so it fails almost every time. The variant that needs no tool contracts fails too. Full Causal GC keeps it (96 to 100%), but only by accident, because the lookup happens to echo an ID that the overwrite takes. I added a rule that protects the last read of a record before it gets overwritten, which gets 100% here at no cost on the main suite, but I wrote that rule after seeing the failure.

**On Gemma I saw no gain on explicit tasks.** ContextRender 60% and Causal GC 62% are the same within noise, and Causal GC never beats full history on either model. It matches it with about 20 to 30% fewer input tokens.

## 7. Limitations and Threats to Validity

The biggest limitation is that I wrote both the benchmark and the method. In the main suite, the needed result is always the acknowledgement of a change to live state, which is exactly what Causal GC protects first. The stress suite and AppWorld are the only tests of dependencies it wasn't designed around. The first version failed the stress suite, and on AppWorld the method showed no clear gain.

The tasks are also synthetic and come from one generator. The needed value is always short and labelled, the critical step is always 10-14 calls after the source, and the tool logs are clean. The only real-application evidence is the AppWorld work in section 5: a scripted check on gold trajectories, where my method showed no gain, and a one-repetition live run on 57 tasks which was too small to separate the policies. The tool contracts are perfect too, because they come from the same generator as the tasks. I only tested missing contracts in the scripted setting.

ContextRender here is my re-implementation. I used the published algorithm and weights but with a local embedding model and my own prompt layout. I did not reproduce the paper's own numbers. A few files also changed after the freeze, and none of the changes affects how the frozen policies behave.

On the numbers themselves, Haiku is at the ceiling with full history (99%) and 6,000 tokens leaves Causal GC room. The 3,000-token result shows how much of the 100% depends on that. The samples are small. There are 24 templates so intervals are wide (often ±15 points). The 3,000-token runs, the follow-up policies, the summary baseline and Sonnet slice are one repetition, and the Sonnet slice only covers two policies and two task versions. 15% of Gemma runs under the three failing policies ended in a cut-off reply with no tool call, and they are counted as failures. Finally, cost is priced without prompt caching. Selection reorders the prompt on every call, so with cache discounts full history would probably be the cheapest option here.

## 8. Goals Reached and What Changed Since the Proposal

I hit the **125%** goal via its "second model" branch.

- **75%:** the runner, logger, deterministic task generator, and a first comparison of full history, sliding window and ContextRender on the three dependency types.
- **100%:** all tasks, scripted retention for every policy, 3 live repetitions of the core policies on the held-out set, clustered intervals, the reuse-signal ablation, the first-use control, and cost and retention plots. The two-minute demo is a script that runs offline, not a recording.
- **125%:** a second model (Gemma 4 26B), and two variants that need no hand-written tool contracts. One of them, which protects every change that has not been overwritten using only the observed log, matches contract-based Causal GC at 6,000 tokens (96 to 100% on Haiku). For the other 125% option, AppWorld, I did the scripted check and the small live run in section 5.

A few things changed since the proposal. I planned to use the course model API with something like GPT 5.4 mini and no GPU. I used Claude Haiku 5.5 through the Anthropic API and rented a GPU on Modal for Gemma, and added the Sonnet 5.5 slice at the end.

The task count changed too. I originally counted 96 tasks with 72 held out. Making the first-use control its own version of every template gives 128, with 96 held out.

## 9. Demo and Repository

There is no hosted demo, and I am not making the repository public. The demo is a script that runs offline and prints which earlier results each policy keeps on an explicit, an implicit and a stress task. The table in section 2 is a shortened copy of its output. The repository also holds the task manifests, tool contracts, raw run logs and a script that lists every command behind the numbers here. Please reach out if you would like to see the codebase.

## AI use

As the [course policy](https://cs2680.com/policy.html#ai-policy) requires.

**What I delegated.** Claude Code was used for implementation, running experiments, and generating academic figures. Cost was covered through Harvard's premium Claude plan.

**What I did myself.** The question, the hypotheses, the task design, the evaluation plan and the goals all came from my proposal, which I wrote before any code was written. During the project I chose which follow-ups were worth the budget.

**Where it helped.** Scale and bookkeeping. 128 validated tasks, about 71,000 Claude calls along with 3,185 open-model runs, and a spend ledger with a hard cap is more than I could have put together on my own in five weeks.

**Where it misled me, and how I found out.** The headline chart showed my method at 100% on Haiku, and I asked why it looked so clean. The reason was that the benchmark only ever hides the kind of result my method protects first, that Haiku was already at its ceiling, and that 6,000 tokens was more than enough. That question is why I had the 3,000-token runs redone on Haiku.

## References

1. Kashmira, S., Dantanarayana, J. L., Tang, L., and Mars, J. (2026). [ContextRender: From Execution Dependencies to Agent Context](https://arxiv.org/abs/2609.37743). arXiv:2609.37743.
2. Wu, Y., Zhang, Y., Ghosh, S., et al. (2026). [ContextWeaver: Selective and Dependency-Structured Memory Construction for LLM Agents](https://arxiv.org/abs/2604.23069). arXiv:2604.23069.
3. Kang, M., Chen, W.-N., Han, D., et al. (2026). [ACON: Optimizing Context Compression for Long-horizon LLM Agents](https://proceedings.mlr.press/v306/kang26b.html). ICML.
4. Trivedi, H., Khot, T., Hartmann, M., et al. (2024). [AppWorld: A Controllable World of Apps and People for Benchmarking Interactive Coding Agents](https://aclanthology.org/2024.acl-long.850/). ACL.
