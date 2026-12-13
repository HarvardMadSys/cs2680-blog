---
title: "Judge, send back, or think harder? Testing decision models inside a coding agent"
date: 2026-12-05
authors: ["Felix Wang"]
summary: "I put two decision models, Jev and OpenAI Decisions, at two points in a coding agent's loop: when it says it's done, and before each coding-model call. At submission, a blind \"keep working\" was the only gain that replicated, and during coding no low/high thinking switch, by a rule or a decision model, beat fixed medium thinking."
tags: ["agent-harness", "verification", "evaluation", "reasoning"]
draft: false
toc: true
cover: "fig_design.svg"
coverInBody: true
---

Coding agents make two calls on their own all the time: how hard to think before each step, and when they're done.
Both are easy to get wrong. In my runs of mini-SWE-agent with GPT-5.4 mini on SWE-bench Verified, about a third of
first submissions were wrong, and thinking hard at every step costs time and money.

Two "decision model" APIs now sell this kind of call. TypeSafe's Jev and OpenAI's Decisions API take a question and
some evidence and return a probability, fast and cheap. So I asked: if you put one inside a coding agent, does the
agent get better, faster or cheaper? I tested two decision points:
- **At submission.** When the agent says it's done, should the harness accept, let a decision model judge, run one
  more check first, or send the work back?
- **During coding.** Before each coding-model call, should a rule or a decision model pick low or high thinking,
  instead of one fixed level?

**Short answer: no decision-model policy I tested solved more tasks than the best simple alternative.** A few beat
weaker baselines on observed solve rate, but by margins within noise, and they cost more. At submission, the only
gain that held up was a blind "not complete, keep working" message, a published trick that needs no model. During
coding, fixed medium thinking solved the most tasks, and no switch was clearly cheaper or faster than it. My proposal ended
with "If a simple rule works just as well, that is worth finding out." That turned out to be most of the story.

This is a research-track, agent-side project.

<!--more-->

## What already exists, and the gap

**At submission.** The closest work is *Rethinking Verification in Agent Harnesses* (Zhang et al., 2026). It tests
submit-time gates and critics, and finds that just rejecting the agent's first completion gains about 5 points on
SWE-bench. That comes from about 29 tasks with no confidence intervals, so it was the first thing to reproduce.

Other close work:
- **ECLoop** blocks submission until rule-checked evidence conditions hold, but never judges the patch or runs a
  check.
- **Done, But Still Working** studies early stopping with a fresh judge, mostly on replayed runs of open models.
- **JevCoder** uses Jev to guide repairs and auto-submit after a passing check, but never chooses the check.
- **Fast Models, Slow Evidence** (Li, 2026) evaluates System-1 decision models in agent harnesses. It's why I count
  overhead and test on held-out tasks.
- **JevAgentHarness** (Zhu et al., 2026) hands routine agent choices to a decision model. In mini-SWE-agent on 100
  SWE-bench Verified tasks, its submit guard solved 74 against 75 for the plain agent, at higher cost (exploratory,
  one run each). With a cheaper agent model, Jev rejected 52 of 85 wrong attempts to finish, but only 4 of those
  episodes then succeeded: the same repair problem I hit.

**During coding.**
- **JevAgentHarness** also ran almost my Jev switch: before each mini-SWE-agent step, Jev is asked whether the step
  needs careful reasoning, and the step runs at high or low thinking (Gemini 3.8 Flash, threshold 0.5). On 100
  SWE-bench Verified tasks, one run each, it solved 75 against 70 for always-high (95% CI −1.7 to +12.5 points), at
  7% lower cost and 18% less time, sending 22% of calls to low. It had no fixed-medium or rule baseline.
- **Effort routers** pick one model's effort per turn. TAB (Jali et al., 2026) and ARES (Yang et al., 2026) train
  small routers that save up to 20% and 52.7% of tokens on tool-use, terminal, web and research tasks with little or
  no accuracy loss. In *Measure Then Revise* (Sah et al., 2026), evolved routers on τ-bench reach about what uniform
  medium effort does: the result closest to mine, but not on coding.
- **Per task instead of per step,** Sun et al. (2026) start at the lowest effort and escalate once after a verified
  failure, matching fixed top effort; SWE-Router (Son et al., 2026) restarts a SWE-bench run with a stronger model
  when a trained scorer reads trouble in its first turns.

The during-coding experiment was designed before this literature check, so it wasn't planned as a replication. In
effect it retests JevAgentHarness's switch on another model, with the two baselines it lacked. Here Jev rarely chose
low, and the gain over always-high didn't show up.

**The gap.** At submission, none of these holds the decision point and judge fixed while changing only the
evidence, compares a rule with a model for picking the check, compares Jev and OpenAI Decisions in the same
coding-agent runs, or splits a null into evidence, decision and repair on identical saved states. During coding,
what's new is narrower: in the papers I found, no per-step switch on SWE-bench was tested against fixed medium
thinking and a rule, frozen on dev and judged on fresh tasks with paired task-level statistics.

## How it was set up

The agent is the unmodified mini-SWE-agent 2.4.6 with GPT-5.4 mini. Jev and OpenAI Decisions (`gpt-6-luna`) return
probabilities instead of text. For yes/no calls at both decision points the threshold was 0.5, fixed before any run.

![Flow diagram: a SWE-bench task runs mini-SWE-agent to its first submission, the state is saved, and each policy (A, R, B, C, D in v1; K, E2, RK, FR and ablations in v2) resumes from that state](fig_design.svg "Figure 1. The submission experiments: every policy resumes from the same saved state.")

**At submission: one shared start, many endings.** Each task runs to its first submission, and everything that can
affect the rest of the run is saved, container included (`docker commit`). Every policy resumes from that state, so
differences come from the policy, not earlier luck. All 357 branches of the first experiment restored
byte-identically.

The policies:
- **A** accepts (the unmodified agent). **R** rejects once with the paper's message: "this task is NOT complete.
  Keep working; do not finish yet."
- **B**: a decision model judges the evidence the agent already shows. **C**: a rule picks one check (related tests,
  the agent's repro script, or static checks), then the same judge decides. **D**: the decision model picks the check.
- **K** reproduces the paper's task-first critic, which runs its own probes and sends feedback if it objects.
  Variants: K0 (generic message), E2 (verified failures only), RK (reject once plus critic feedback), FR (fresh
  restart) and R2 (reject twice).

**During coding: whole runs.** Each run goes from issue to final patch; only the thinking level
(`reasoning_effort`) of each coding-model call changes. L, M and H fix it at low, medium or high. The rule switch
(RS) goes high on the first call and after a failed command or a Python run, low otherwise. The Jev and OpenAI
Decisions switches (JS, OS) ask before each call whether the next step needs careful reasoning.

The repo and figures call the two submission experiments v1 and v2, the side screens v3 and v4, and the
during-coding experiment v5.

| Set | Tasks × runs | Used for |
|---|---|---|
| v1 held-out | 20 × 2 | First submission experiment |
| eval2 | 20 × 2 | Second submission experiment, new tasks |
| fresh5 + fresh5b | 80 × 1 | During-coding experiment, new tasks |
| Dev: v1 dev, dev2, dev5 | 5 × 2, 10 × 2, 55 × 1 | Screening only. dev5 reuses v1 dev, v1 held-out, dev2 and eval2. |

- Baselines: the unmodified agent (A, or a fixed thinking level), and the published methods reproduced here, R
  and K.
- Task lists were fixed by seed, and settings frozen before each held-out set ran.
- A separate process grades every final patch with the SWE-bench harness; no policy sees reference patches or
  hidden tests.
- Tasks are the statistical units: paired sign-flip tests (exact up to 20 tasks, Monte Carlo above) with Holm
  correction, and 95% task-level bootstrap intervals.
- Metrics: resolve rate, and API cost and runtime per run. Spending caps were enforced in code.

## Q1: At submission, does a decision model's judgment help?

The proposal expected one extra check to recover some wrong submissions, beyond what a simple rule does. It didn't.
In the first frozen experiment (v1: 20 held-out tasks × 2 runs), no judged policy beat the unmodified agent by more than
noise, and letting the decision model pick the check was no better than a fixed rule.

| Policy | With Jev | With OpenAI Decisions |
|---|---|---|
| B, judge the evidence | 0.700 | 0.675 |
| C, rule picks a check, then judge | 0.650 | 0.675 |
| D, model picks the check, then judge | 0.675 | 0.650 |

For comparison, the two policies that use no decision model: A (accept) solved 0.650 and R (reject once) **0.725**.

D − C was +0.025 with Jev and −0.025 with OpenAI Decisions, both with p = 1.0. The best judge, Jev on the evidence,
was +0.05 over A (2 tasks up, none down, p = 0.5). Reject-once did best, at about twice A's cost per run (15 cents
against 7). The judged policies cost 11 to 14 cents and ran about as long as reject-once.

## Q2: Why not? Evidence and repair, not the decision

![Stacked bars, one per v1 policy, splitting the 14 wrong first submissions into: submitted with no check, submitted after a check saw no failure, submitted despite a failing check, returned but not fixed, and returned and fixed](fig_v1_diagnosis.svg "Figure 2. What happened to the 14 wrong first submissions under each v1 policy.")

The saved states split the null into three parts: did evidence expose the wrong patch, did the decision model
react, and could the agent fix the patch when sent back?

- **Evidence was the biggest gap.** 14 of the 40 first submissions were wrong. The checks flagged 2 of them, and
  also flagged 6 of the 26 correct ones. Existing tests passed on 11 of the 14 wrong patches, and the agent's own
  repro script passed on all 14.
- **The decision was the smallest loss.** Jev's P(ready) fell 0.26 on a failing test and rose 0.14 on a pass.
  OpenAI Decisions rose on passes but ignored failures.
- **Repair mostly failed.** A wrong patch sent back was fixed 0–29% of the time, depending on the policy, and most
  returns carried no actionable failure. Only 3 of the 14 were fixed by any policy.

If the check doesn't see the bug and the agent can't fix it when told, a better judge has little to get right.

## Q3: Does better evidence or better feedback help?

So the second experiment changed evidence and repair. The main new arm was the reproduced critic, which goes looking
for problems itself instead of reading what the agent already ran.

On the 10 dev2 tasks it looked good, objecting to 4 of 10 wrong first submissions and 1 of 10 correct ones. On one
scikit-learn issue its probe showed that `fit(X, y, copy_X=False)` still didn't override the estimator's setting,
and its feedback led to a correct fix (a blind "keep working" fixed that task too).

Then everything was frozen and run on 20 fresh tasks × 2 runs (eval2):

| Policy | Resolve rate | Cost per run |
|---|---|---|
| A, unmodified | 0.675 | $0.062 |
| R, reject once (published) | **0.750** | $0.140 |
| R2, reject twice | 0.700 | $0.205 |
| K, critic with its feedback (published) | 0.700 | $0.117 |
| RK, reject once, critic feedback if it objects | 0.675 | $0.180 |
| K0, E2, FR | 0.675 each | $0.117–0.128 |

None of the three pre-registered contrasts was significant: K − A = +0.025 (95% CI [0, +0.075], p = 1.0),
RK − R = −0.075 (p = 0.25), FR − R = −0.075 (p = 0.5).

- **The critic's selectivity didn't replicate.** On fresh tasks it objected to 1 of 13 wrong first submissions and
  4 of 27 correct ones, with demands the issue never made: colons in URL passwords, uint64 edge cases, field-name
  aliases.
- **"Verified" failures fired only on correct patches** (5 of 27). A failing model-written probe isn't a
  counterexample unless you know what it was meant to show. One asserted `0` on purpose to see pytest's report
  format.
- **Acting on that feedback did the harm.** RK and R2 each broke 2 correct patches. The fresh restart fixed nothing,
  while continuing in context (R) fixed 3.

**Next to the paper.** *Rethinking Verification* reports that independent critics gained 3.9 to 6.6 points on
SWE-bench Verified at 1.00 to 1.04 times baseline cost. K copies its task-first design with the agent's changes as
context, the +6.6 row, which averages seven coding models whose gains ranged from 0 to +17.2 points. Here K gained
2.5 points at about 1.9 times the unmodified agent's cost (11.7 cents against 6.2). That's a smaller gain at a much
higher cost, but it isn't evidence against the paper: K's interval, 0 to +7.5 points, is consistent with both no gain
and the paper's gain, and K was adapted to this setup in ways that matter:
- **The critic was the coder's own model.** The paper used one separate, low-cost model as the critic for all seven
  coders. Here GPT-5.4 mini reviewed its own work, and each review cost about 5 cents, 0.8 times a whole unmodified
  run. That is most of the cost gap.
- **A different harness and review setup.** K reviewed mini-SWE-agent's first submission once, in a throwaway clone
  of the patch rather than the live sandbox, with a 40-step cap.
- **A smaller sample.** One coding model on 20 tasks × 2 runs, against seven coders on about 29 tasks × 3 trials.

## The one thing that replicated: "keep working"

![Dot plot of resolve-rate differences from the unmodified agent with 95% intervals: reject-once on v1 held-out, dev2, eval2 and pooled, all above zero, then the best informed policies, closer to zero](fig_r_replication.svg "Figure 3. Reject-once minus the unmodified agent on v1 held-out, dev2, eval2 and pooled, next to the best informed policies, with 95% task-level bootstrap intervals.")

A blind "keep working" beat the unmodified agent on every task set with room to gain: +0.075 on v1 held-out, +0.10
on the 10 dev2 tasks, and +0.075 on eval2. (On the 5-task v1 dev set both solved everything.)

- **Pooled after the fact** over the two held-out sets (40 tasks): +0.075, 95% CI [+0.025, +0.150], 5 tasks up and
  none down (sign-flip p = 0.06). No single per-set test of R was significant.
- **Cost:** about 2.2× the unmodified agent, roughly +$0.08 and +57 s per run.
- **It matches the paper** (+5.3 points) in direction and size, in a different harness and model.

So the closest published result reproduced, and nothing built on top of it beat it. The likely reason: on a second
look the agent re-checks its work in its own context, without being pushed toward an outside requirement that may be
wrong. A fresh restart throws that context away, and critic feedback sometimes pushes the wrong way.

## Q4: During coding, should a decision model choose how hard to think?

The last experiment, on its own $100 budget, moved the decision into the loop: before each coding-model call, a
router picks low or high thinking. The hope: a decision model spots the steps that need careful reasoning, so the
agent keeps high thinking's accuracy at lower cost and runtime.

**Dev screen first (for choices, not claims).** On dev5's 55 reused tasks, one run each, the rule switch looked best:
it tied the Jev switch at 0.691 solved, against 0.673 for fixed high, at two thirds of high's cost. All three
switches were frozen and went forward.

**Held-out: 80 fresh tasks, one run each, 480 runs (v5).**

| Policy | Solved | Cost per run | Runtime per run | High-thinking share of a run's calls (mean) |
|---|---|---|---|---|
| L, fixed low | 0.600 | $0.037 | 41 s | 0% |
| M, fixed medium | **0.738** | $0.074 | 70 s | (all medium) |
| H, fixed high | 0.725 | $0.113 | 102 s | 100% |
| RS, rule switch | 0.662 | $0.074 | 62 s | 50% |
| JS, Jev switch | 0.688 | $0.124 | 104 s | 87% |
| OS, OpenAI Decisions switch | 0.637 | $0.071 | 61 s | 44% |

![Three panels for the six thinking-level policies: solve rate on held-out and dev, mean API cost per run, and mean runtime per run; fixed medium has the highest held-out solve rate](fig_v5_effort.svg "Figure 4. During coding: solve rate on the 80 held-out tasks (filled) and the 55-task dev screen (ring), with mean cost and runtime per held-out run. Fixed medium is in black.")

- **Fixed medium solved the most: 59 of 80.** Fixed high solved 58 at 1.53× the cost and 1.46× the runtime. The
  H − M interval, [−0.075, +0.050], is too wide to call them equal or different.
- **No switch solved more tasks than fixed medium.** Some ran faster on average, but those runtime differences were uncertain.
  The switches solved 4 (Jev), 6 (rule) and 8 (OpenAI Decisions) fewer
  tasks, mostly mid-difficulty ones. Only the last gap's interval excludes zero, in a secondary, unadjusted
  comparison. The rule and OpenAI Decisions switches cost what medium did and ran about 0.9× as long, with runtime
  intervals that include 1.
- **Jev's switch solved 2 more tasks than the rule's** (55 against 53; 6 up, 4 down), within noise (95% CI
  [−0.050, +0.100], unadjusted p = 0.76), at 1.68× the cost and 1.67× the runtime. Jev said "think carefully" on
  about 90% of all steps, so its switch acted like fixed high: 3 fewer tasks than high, at 1.10× its cost. The
  OpenAI Decisions switch solved 2 fewer than the rule at about the same cost and runtime.
- **No switch met a criterion fixed before the run.** Over the rule, a decision model needed a win with an interval
  clear of zero and no loss beyond a set margin; Jev's switch had no such win and lost on cost and runtime.
- **The dev lead didn't carry over:** the rule switch went from 0.018 ahead of fixed high to 0.062 behind.
- **The decision calls weren't the problem:** about $0.001 and 1.2–2.3 s per run, with no errors in 2,687 calls.

This is about these switches, not decision models during coding in general. Only low/high switching was tested, with
one question and one threshold, and with one run per task, effects of a few points either way can't be ruled out.

## Side experiments that didn't go anywhere

Each had a stop rule written down before it ran. Details are in the
[report](https://github.com/FelixYifeiWang/cs2680-final-project/blob/main/REPORT.md).

- **Selecting patches.** A perfect picker between the first and revised patch, or between two independent attempts,
  would only have tied reject-once on dev. No headroom, so neither was built.
- **A stronger reviewer or coder** (gpt-5.4, 3.33× the price). As the critic it caught more wrong submissions (6 of
  10, against 4) and broke nothing, but every gpt-5.4 arm only tied reject-once on the 10 dev tasks, at 1.5 to 2.1
  times its cost.
- **The same judgment, faster?** Decision models answered narrow questions like "did this command run a test?"
  4–12× faster than gpt-5.4 mini per call, but equal quality wasn't established, and this agent never makes such
  calls, so no run got faster.
- **More in-loop decisions.** On dev, showing more of a truncated output didn't help, whoever decided. Environment
  failures and stalls were too rare, or not linked to failure, to test live.

## What it adds up to

At both decision points, a simple fixed policy solved the most tasks: reject-once, and medium thinking.
Decision-model wins over weaker baselines, like Jev judging over plain accept or Jev's switch over the rule, were
within noise and cost more. At submission, the limit was evidence and repair, not the judgment. Decision models were
fast, cheap and reliable to call, but for this agent, in these setups, that didn't turn into better runs.

## Limitations and threats to validity

- **Small samples.** 20 tasks per submission set only detects large effects, so those nulls are weak evidence. The
  during-coding set had 80 tasks but one run each, so its intervals are still about ±0.06 to ±0.10. The pooled
  reject-once estimate is post hoc.
- **One model family, one scaffold.** The critic was the same model as the coder, while the paper used a separate
  model. gpt-5.4 was only screened on 10 dev tasks, and repair by it wasn't tested.
- **Uncalibrated threshold.** At submission, 0.5 couldn't be calibrated, because every dev checkpoint was correct.
- **Heuristics and labels.** Spotting edits, tests and repros in trajectories is heuristic, and SWE-bench's hidden
  tests accept some incorrect patches (Wang, Pradel and Liu, ICSE 2026).
- **Unpinned alias.** OpenAI Decisions' `gpt-6-luna` has no dated snapshot; it was logged and never changed.
- **Unfitted thresholds during coding.** The switches used 0.5, not a threshold fitted on trajectories.
  JevAgentHarness found fitting matters for tool choices, though its own thinking-level switch also used 0.5.
- **Failure modes seen:** critic scope creep, model-written probes that fail on purpose or on setup errors, and
  over-revision of correct patches.

## Goals, and what changed since the proposal

**What changed.** The proposal planned to build on my Assignment 4 agent with a self-hosted Qwen model, reproduce
JevCoder, and study truncated or stale test evidence. I moved to the public mini-SWE-agent with GPT-5.4 mini to make the comparisons easier to control and to let anyone reproduce the baseline. JevCoder fires before the agent's own submission and was tuned on its evaluation
tasks, so the gates from *Rethinking Verification* became the reproduced baseline instead. The truncation study
became evidence and check selection, with a second decision provider. After the first null came the diagnosis, a
second frozen experiment, the side screens, and the during-coding experiment.

**Goal reached.** The 100% goal was to complete 420 evaluation runs, explain where the policies differ including
negative results, and release scripts and raw measurements. In the redesigned setting that's reached: 640 evaluation
runs on 40 held-out tasks, a component diagnosis, and released scripts and data, plus 480 held-out runs on 80 fresh
tasks for the during-coding question. The 125% goal (100 held-out tasks or a second repair model) wasn't: the 80
fresh tasks answer a different question, and no second repair model was tested.

## Repository and demo

- **Repository:** [github.com/FelixYifeiWang/cs2680-final-project](https://github.com/FelixYifeiWang/cs2680-final-project),
  with pinned versions, raw ledgers, analysis and figure scripts. Its README separates reproducing every number from
  saved data from rerunning the paid experiments, and the
  [report](https://github.com/FelixYifeiWang/cs2680-final-project/blob/main/REPORT.md) has every table.
- **Demo:** a two-minute animated walkthrough of both decision points and their results. GitHub shows
  `demo/walkthrough.html` only as source, so clone the repository and open that file in a browser; it runs offline.
  The recording is [walkthrough.mp4](https://github.com/FelixYifeiWang/cs2680-final-project/blob/main/demo/walkthrough.mp4).

## Reflections

One thing I learned is that making a decision faster is different from making the whole agent better. I expected a specialized decision model to help the coding agent know when to stop or when to think harder. But in our tests, the simpler alternatives were hard to beat. That was disappointing, but it also made the comparison more useful.

The black-box part matters too. We can measure what Jev and OpenAI Decisions return, how long they take, and what they cost. We don’t know enough about their internal architecture or training to explain why one behaves differently from the other. So I can say what worked in our setup, but I can’t say that one model’s training method is better, or that decision models generally don’t work.

Looking back, I should have checked the closest research earlier, especially before the thinking-level experiments. Next time, I’d start with one narrow decision where the agent clearly wastes time, then test whether replacing it actually helps the full run.

## AI use

I chose the research question and guided how the project developed. I decided which directions to keep exploring, reviewed the comparisons and conclusions, and directed how the results should be presented. I also pushed the project beyond submission-time judgments to decisions during coding, including thinking-level selection.

I used Claude Code for implementation, running experiments, analysis, figures, and drafting. It helped me test more ideas than I could have implemented alone.

AI also needed checking. An earlier draft overlooked closely related research and described some results too broadly. Later review caught these issues, and the claims were narrowed. Checking the saved results also corrected a runtime figure and clarified two different ways of averaging the high-thinking rate. This reminded me that a polished explanation can still be wrong.

The experiments cost about $145 in model API calls, excluding cloud compute and the AI subscriptions used for development.

## References

- Zhang, Zhu, Lin, Cardie, Ding and Zhou. *Rethinking Verification in Agent Harnesses.* arXiv:2610.34577, 2026.
- *ECLoop.* arXiv:2607.28815, 2026.
- *Done, But Still Working.* arXiv:2611.22901, 2026.
- J. Zhang, Y. Zhang and Y. Huang. *JevCoder: When Does Decision Delegation Pay Off in Code Repair?*
  arXiv:2610.19596, 2026.
- J. Li. *Fast Models, Slow Evidence: A Paired and Self-Audited Evaluation of System-1 Decision Models for LLM Agent
  Harnesses.* arXiv:2610.02267, 2026.
- Zhu, Feng, Han, Wang, Yang, Tang, You and Ji. *JevAgentHarness: Benchmarking, Deploying and Training Decision
  Models That Share Control with LLMs.* arXiv:2610.21412, 2026.
- Yang, Hou, Wei, Bao and Chang. *ARES: Adaptive Reasoning Effort Selection for Efficient LLM Agents.*
  arXiv:2603.07915, 2026.
- Jali, Nayak and Joshi. *Not All Turns Are Equally Hard: Adaptive Thinking Budgets For Efficient Multi-Turn
  Reasoning in Agents.* arXiv:2604.05164, 2026.
- Sah, Sah, Jain, Sah and Pradhan. *Measure Then Revise: Budgeted Compute Routers From a Harness Self-Improvement
  Loop.* arXiv:2611.39968, 2026.
- Sun, Kwon, Hasan, Zhu, Zhou and Bianchi. *What Effort Level Should I Choose? On the Economics of Reasoning Effort
  in LLM Agents.* arXiv:2610.34491, 2026.
- Son, Yoon, Tang, Wang, Wolf and Bogunovic. *SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks.*
  Deep Learning for Code Workshop, ICML 2026, arXiv:2607.00053.
- Wang, Pradel and Liu. *Are "Solved Issues" in SWE-bench Really Solved Correctly?* ICSE 2026, arXiv:2503.15223.
- Jimenez et al. *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?* ICLR 2024.
