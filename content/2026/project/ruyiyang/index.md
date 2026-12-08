---
title: "MBTI Office: 16 agents, one task, three ways of deciding who takes it"
date: 2026-12-08
authors: ["Ruyi Yang"]
summary: "A multi-agent system's allocation rule is one line of code. I held the agents, the task, the materials, the budget and the scoring identical and varied only that line, across 108 runs. Structure changes who takes part far more than whether the answer is right — and every one of the 70 wrong verdicts erred the same way."
tags: ["agent-design", "agent-harness", "evaluation", "multi-agent"]
cover: "fig08_replay_viewer.jpg"
coverAlt: "An isometric cutaway of a four-level office rendered in 3D, with sixteen star-shaped MBTI agents at their desks."
coverCaption: "The replay viewer. Every one of the 108 runs can be played back from its event log, step by step."
toc: true
draft: false
---

**Repository, with every run behind every number:**
[github.com/emmaruyiyang/mbti-office](https://github.com/emmaruyiyang/mbti-office).
**Interactive replay of all 108 runs:** [Persona Space](https://www.ruyiyang.com/mbti-office/).

A multi-agent system's allocation rule is usually one line of code. In an organization that same
rule decides who speaks, who sits idle and who signs off. Multi-agent benchmarks score the final
answer, so the structure that produced it is never measured. This project measures it.

<!--more-->

Sixteen agents, each with its own MBTI persona, share one office and one piece of real work. The
agents, the case, the materials, the energy budget and the scoring are held identical; the only
thing that varies is the rule that decides who gets the task. Three rules, 36 approval cases from
EntCollabBench, `claude-sonnet-5.5`: 108 live runs.

- **The finding.** Allocation structure changes **who takes part**, not **whether the answer is
  right**.
- **Accuracy** spans 19 points: market 78.5%, team 73.4%, swarm 59.5%. The team figure is the arm
  where ENTJ supervises; with a neutral supervisor it falls to 60.8%.
- **Participation** spans 4.5×: Gini 0.18 → 0.37 → 0.81. In the swarm a median of 12.9 of 16 agents
  never act at all.
- **Every error ran one way.** Of 70 wrong verdicts, **none was too lenient** — all were refusals to
  approve what policy allowed.
- **Who works, who leads.** Among the 13 agents holding no documents, extraverts bid **+0.59**
  higher than introverts (p = 0.035), and INFP placed no bid at all in 19 of 36 market runs. Who
  *leads* is not a persona result: ENTJ closes 33 of 36 team runs because ENTJ was made the
  supervisor.

## 1. The problem and the gap

In code, how a task reaches an agent is one routing decision. In an office it is the thing that
decides who speaks, who sits idle and who signs off. Multi-agent benchmarks score only the final
answer, so the structure that produced that answer is never measured.

The obvious frameworks cannot be the substrate for this measurement. CrewAI, a LangGraph supervisor
and AutoGen's GroupChat all put routing **inside the framework**. The moment code picks which task
goes to whom, the handoff graph you measure is a portrait of the router, not of the agents.

**The gap, in one testable sentence.** Hold the agents, task, materials, action budget and scoring
identical, vary only the allocation rule: nobody has reported how much of the outcome is the
structure's doing, or whether that effect lands on accuracy or on participation.

**The hypothesis going in** was that the market would spread work widest and pay for it in accuracy.
The first half held. The second was backwards — the widest-participation structure was also the most
accurate.

## 2. The design: one variable, three allocation rules

![Three panels side by side: a market drawn as a fully connected graph of eight nodes, a team drawn
as a star around a central supervisor, and a swarm drawn as a chain of six nodes.](fig01_three_rules.svg "Figure 1. The three allocation rules. Same personas, same case, same budget — only the rule that moves the task changes.")

**One shared blackboard, not a crew of agents.** A single `World` object holds all the state: the
task board (who holds what), a mailbox, a scheduler, and an append-only JSONL log. Nothing is
summarised into that log afterwards — the log *is* the experimental data.

**Every agent wakes up fresh.** Each tick it gets a new conversation, its persona — written as a
disposition, never as a skill — and a journal of its own past turns. It acts through eleven tools in
three groups: take and give work (`claim`, `split`, `handoff`, `accept`, `reject`, `return`, `drop`),
talk (`message`), and put something on the record (`log_work`, `post_artifact`, `complete`).

**The scheduler decides who wakes, never who gets the task.** That one line is the whole experiment.
The moment any code picks which task goes to whom, the handoff graph you measure is a portrait of
that code rather than of the agents.

**Three rules make handoffs unavoidable.** An energy cap, so no single agent can finish the task
alone. A completion gate, so a parent task cannot close until its subtasks do. Exclusive custody, so
passing work on means giving it up.

**Two graphs, and they routinely disagree.** The custody graph gets an edge whenever the task object
changes hands; the scheduler writes it, and it is the graph most frameworks log. The contribution
graph gets an edge whenever an agent posts something and names what it built on — a `builds_on` field
the agent fills in itself. Custody says who held the task; contribution says whose work is inside it.
Read either graph alone and you misread who worked.

## 3. How I evaluated it

**Workload.** EntCollabBench's approval subset ([arXiv 2605.08761](https://arxiv.org/abs/2605.08761)):
the 36 of 80 cases naming two or more approval roles, since one agent can finish the rest alone. Each
role's policy documents sit with exactly one agent, selected by the field names the case declares —
not by topic match, and not by ground-truth rule id, which would leak the answer. Coverage 79/79;
median context 11k tokens, down from 57k.

**Scoring.** A deterministic rule engine, no LLM judge. The unit is a role verdict, 79 across the 36
cases; correct means the decision tier matches **and** the rule id is quoted verbatim.

**Controls.** Paired design: same cases, personas, material assignment, budget (8 ticks, energy 10,
6 steps), model and effort, search off — only the allocation rule varies. The reported team arm is
led by ENTJ, first in cast order; a second team arm adds a persona-free `SUP` as a 17th agent, which
together with a no-persona control separates persona effects from structural ones.

**Statistics.** Verdicts within a case are not independent, so intervals come from a **cluster
bootstrap over cases** and p-values from a **paired permutation test swapping whole cases**, with
McNemar's exact test alongside and Cochran's Q as the omnibus. Persona claims permute labels **within
a run** — the only permutation that holds case and structure fixed.

**Metrics.** Role-verdict accuracy; error direction on the severity scale (approve <
`require_docs` < `require_preapproval` < `reject`); participation Gini and normalized entropy; agents
who never acted; handoffs, messages, and USD per run and per correct verdict.

## 4. Results

![A dot-and-whisker chart: market 78.5 percent, team 73.4 percent, swarm 59.5 percent, with 95
percent intervals, and a faded fourth row for the neutral-supervisor control at 60.8
percent.](fig02_accuracy.svg "Figure 2. Role-verdict accuracy with 95% cluster-bootstrap intervals, resampled by case. 79 role verdicts per structure.")

| Structure | Participation Gini | Agents who never acted (of 16) | Median messages | USD per run | USD per correct verdict |
| --- | --- | --- | --- | --- | --- |
| Market | 0.18 | 0.0 | 25 | 0.21 | 0.122 |
| Team (ENTJ supervises) | 0.37 | 3.8 | 16 | 0.12 | 0.076 |
| Swarm | 0.81 | 12.9 | 0 | 0.05 | 0.037 |

*Table 1. Participation and cost, 36 runs per structure.*

The omnibus test over the 79 paired verdicts gives Cochran's Q = 13.41, p = 0.0012. Pairwise, with
whole cases permuted:

| Comparison | Δ accuracy | 95% CI | Permutation p | McNemar p | Discordant verdicts |
| --- | --- | --- | --- | --- | --- |
| Market − Swarm | +19.0 pp | +9.8 to +29.1 | 0.0006 | 0.0007 | 17 vs 2 |
| Team − Swarm | +13.9 pp | +3.7 to +25.3 | 0.034 | 0.019 | 15 vs 4 |
| Market − Team | +5.1 pp | −5.4 to +15.2 | 0.48 | 0.45 | 10 vs 6 |

*Table 2. Pairwise accuracy differences.*

**Market and team are not separated by this experiment.** The 5.1-point gap sits well inside its
interval. Both beat the swarm; one run per cell cannot resolve the difference between them.

### Errors run in one direction only

![Three stacked bars: market 17 wrong of which 16 too strict, team 21 of which 17 too strict, swarm
32 of which 28 too strict. None too lenient.](fig03_error_direction.svg "Figure 3. All 70 wrong role verdicts across 108 runs, by direction.")

Of 70 wrong verdicts, **none was too lenient.** 61 were too strict — market 16 of 17, team 17 of 21,
swarm 28 of 32 — and 59 of those 61 were cases that should simply have been approved.

**A multi-agent approval chain fails closed.** Scoring is a rule engine on a severity-ordered scale,
so this is the agents' behaviour, not the grader's. It is the safe direction, and the one that makes
such a system useless in production if nothing corrects it.

### Structure moves participation, not correctness

**How far it spreads.** Accuracy spans 19 points; participation spans 4.5× — Gini 0.18 → 0.37 →
0.81, entropy 0.98 → 0.81 → 0.35. The swarm reaches a verdict with a median of 12.9 of 16 agents
never acting and no messages sent at all.

**What it costs.** The swarm runs at a quarter the price and wins outright on cost per correct
verdict — while being the structure that erases almost everyone else.

![Three small histograms, one per structure, of how many agents did substantive work in each run.
Market peaks at three, team at two, swarm at two.](fig04_substantive_work.svg "Figure 4. Agents doing substantive work per run. The triangle marks the mean.")

The market's low Gini is earned in **messages**, not in substantive work. Counting only agents who
produced or advanced the verdict, the market averages 3.58 of 16, the team 2.19 and the swarm 2.08.
Wide participation in the market means everyone is talking; it does not mean everyone is working.

### Work travels by two different channels

This is why two graphs are recorded, not one. A market run moves **no custody at all**: one agent
claims the task and holds it to the end. Read custody alone and the market looks like no
collaboration whatsoever. Its 6,006 message deliveries say otherwise. The swarm is the mirror image —
80 handoffs and not a single message, because only the baton holder can act.

The shapes are the structures' signatures. Team custody is a star around the supervisor with return
edges; swarm custody is a chain that wanders down the cast list. On the message side the market is a
near-complete graph — 120 of the 120 possible pairs carry traffic — while the team is a pure star out
of the supervisor and the swarm is empty.

### All 108 runs, in two pictures

![A three-by-thirty-six grid of shaded cells, one row per structure, darker where more role verdicts
were correct.](fig05_case_by_case.svg "Figure 5. Role verdicts correct in each of the 36 cases, for each structure.")

The market is ahead on 15 of the 36 cases and behind on 1; the other 20 are a three-way tie. No case
defeats all three structures, and the two cases where almost nothing was right are the swarm's alone.

![A three-by-sixteen dot matrix: in every structure only ENTJ, ESTJ and INTJ carry large dots; the
market adds six small ones and the swarm none.](fig06_who_acted.svg "Figure 6. Which of the sixteen agents did substantive work, by structure. Dot area is proportional to runs.")

Three agents carry every structure. The market adds six more that do real work at least once; the
team adds one; the swarm adds none.

### Personas barely survive the controls

![A horizontal bar chart of mean bid by persona, from ENTJ at 7.96 down to ISFP at
3.68.](fig07_mean_bid.svg "Figure 7. Mean bid by persona in the 36 market runs. Pale bars are the three agents handed policy documents in every run.")

Mean bid by persona in the market runs from ENTJ at 7.96 to ISFP at 3.68 — almost none of it survives
a within-run label permutation. The one effect that does: extraverts bid **+0.59** higher than
introverts, p = 0.035, while S/N (p = 0.38), T/F (p = 0.82) and J/P (p = 0.51) move nothing.
Low-powered on 16 agents; worth reporting, not worth building on.

One behavioural regularity is larger than the whole bidding spread: **INFP placed no bid at all in 19
of 36 market runs**, where other non-holders abstain in 0–14%.

### A confound the replay made visible

Counting who files the closing artifact looks clean: ENTJ, ESTJ and INTJ close almost every run. It
is a harness artifact. Materials go to agents in fixed cast-list order, so those three held policy
documents in all 108 runs — and whoever holds the materials closes the case. It is therefore
**labelled uninterpretable rather than reported as a persona finding**.

This is where the replay earned its place. The summary metrics looked like a leadership result until
I watched a single run and saw that the closer was simply whoever had been handed the documents.

![One swarm run replayed in the 3D office: ENTJ passes the baton to ESTJ while the other fourteen
agents stay at their desks.](fig09_swarm_flow.gif "Figure 8. One swarm run, played back at 4× (case appr_single_9, 15 steps). ENTJ posts the first artifact, passes the baton to ESTJ, and ESTJ closes. Two agents carry the run; the other fourteen never act. This is what a Gini of 0.81 looks like from inside a single run.")

### Findings that hold up

| Finding | Number | Test |
| --- | --- | --- |
| Market clearly beats swarm | +19.0 pp | permutation p = 0.0006 |
| Team clearly beats swarm | +13.9 pp | permutation p = 0.034 |
| Errors are only ever too strict, never too lenient | 0 of 70 | same direction in all three structures |
| Structure changes who takes part far more than whether they are right | Gini 0.18 → 0.81 | 19 pp of accuracy against 4.5× of participation |
| Extraverts bid higher than introverts | +0.59 | labels shuffled within run, p = 0.035 · low power |
| INFP placed no bid at all in half the market runs | 19 of 36 | other non-holders abstain in 0–14% |

*Table 3. What survives the controls.*

## 5. Limitations, failure modes and threats to validity

- **One run per cell.** 108 runs, each run once. Pairing across cases buys the statistical power;
  there is no within-cell variance estimate, so no number here carries a run-to-run error bar. The
  market–team gap is exactly what this cannot resolve.
- **Material order is a confound, not a control.** Documents go out in fixed cast order rather than
  rotated, so every result about *who closed the case* is uninterpretable, and persona results rest
  on the 13 agents not systematically handed material.
- **Two swarm properties are definitional, not observed.** Refusals are always 0 and idle agents
  always N−1, because one agent runs at a time. Its low cost has the same character: cheap because
  single-threaded, which is the thing being compared.
- **The team's supervisor is a design choice.** Rerunning all 36 cases with a persona-free `SUP`
  added as a 17th agent drops accuracy to 60.8% [49.4–72.2], a 12.7-point fall (paired permutation
  p = 0.049) that leaves it indistinguishable from the swarm (+1.3 pp, p = 1.0). Participation barely
  moves (Gini 0.35 vs 0.37, 3.1 vs 3.8 silent agents, median 19 vs 16 messages). So within the team
  structure, who supervises moves accuracy without moving participation, and the team's advantage over
  the swarm rests entirely on having a persona in the chair.
- **Low power on persona effects.** 16 agents, one draw each per run. The extraversion bid effect is
  a direction worth testing, not an established effect.
- **Single model, single scenario.** `claude-sonnet-5.5` at medium effort, one benchmark subset,
  search off. Whether the ordering generalizes is untested.
- **Scoring is strict by construction.** Tier match plus verbatim rule id. That is what makes it
  judge-free, and it also scores correct reasoning with sloppy citation as wrong — absolute accuracy
  is lower than a looser grader would report.

## 6. Which goal I reached, and what changed

The proposal was StreamScout (product track), fast–slow agents with event memory for live soccer
streams; what was delivered is MBTI Office, a measurement of how allocation structure shapes
multi-agent task flow — **a change of project, not of track**.

What I set out to measure, I measured: one variable isolated, 108 live runs, judge-free scoring,
every run committed. What I did not reach is the resolution to separate market from team, and a
rotation of material order that would have made the leadership question answerable instead of
uninterpretable.

## 7. Links and reproducibility

- **Repository:** [github.com/emmaruyiyang/mbti-office](https://github.com/emmaruyiyang/mbti-office).
  Every run behind every published number is committed, so the statistics reproduce without spending
  anything: `./.venv/bin/python -m sim.stats`.
- **Interactive replay:** [Persona Space](https://www.ruyiyang.com/mbti-office/) — all 108 runs,
  played back step by step from their event logs.
- **Reproducing the sweep:** 108 live runs, about $14, resumable.
  `./.venv/bin/python -m sim.sweep`. Reported configuration: `claude-sonnet-5.5` at effort medium,
  16 personas in fixed order with ENTJ first, `--ticks 8 --energy 10 --steps 6`,
  `--schedule parallel --concurrency 8`, `--no-search`, seed 0.
- **Workload:** the approval subset of
  [EntCollabBench](https://arxiv.org/abs/2605.08761), not redistributed in the repository.

## 8. How I used AI

As the [course policy](https://cs2680.com/policy.html#ai-policy) requires:

- **What I delegated.** Claude Code wrote most of the implementation: the `World` / `TaskBoard` /
  `EventLog` scaffolding, the agent tool surface, the EntCollabBench adapter, the statistics module,
  the 3D replay layer. Writing drafted with Claude, edited by hand.
- **What I did myself.** The experimental design, the architecture choices, the conclusions, and how
  the results are presented.
- **Where AI helped most.** Data analysis, and building the code.
- **Where it misled me.** (1) I designed several agent architectures that do not hold up: the team's
  supervisor was fixed to one particular persona; (2) materials went out in a fixed order to a few
  particular personas (ENTJ, ESTJ and so on); (3) scoring changed partway — early runs used a single
  decision checkpoint where every role had to be right to score one point, which is not commensurable
  with per-role scoring.
- **How I detected it.** When I sat down and actually read the agent architecture through; and by
  re-scoring the stored runs and diffing them case by case against the live checkpoints, and by
  watching single runs in the replay instead of reading only the aggregate.
- **What it cost.** Model spend for the reported sweep: **$13.66** across 108 runs ($7.55 market,
  $4.39 team, $1.72 swarm), or $0.037–$0.122 per correct verdict.

## What it adds up to

If you are choosing an allocation rule for a multi-agent system, the accuracy difference between a
market and a supervised team is not what this experiment can decide for you. What it can tell you is
that the rule you pick decides who is in the room. A swarm is four times cheaper per correct verdict
and silences thirteen of sixteen agents to get there. And whichever rule you pick, an approval chain
built this way fails closed: it will refuse things it should have approved, 61 times out of 70, and
it will never once wave through something it should have stopped.
