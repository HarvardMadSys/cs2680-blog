---
title: "MBTI Office: 16 agents, who takes the task?"
date: 2026-12-08
authors: ["Ruyi Yang"]
summary: "Allocation structure changes who takes part, not whether the answer is right. 36 EntCollabBench approval cases × 3 allocation rules = 108 runs, with the agents, the task, the materials, the budget and the scoring held identical."
tags: ["agent-design", "agent-harness", "evaluation", "multi-agent"]
toc: true
draft: false
---

{{< hero.inline >}}
<figure class="post-cover">
  <video autoplay loop muted playsinline preload="metadata"
         style="width:100%;height:auto"
         poster="{{ (.Page.Resources.GetMatch "fig08_replay_viewer.jpg").RelPermalink }}"
         src="{{ (.Page.Resources.GetMatch "fig09_swarm_flow.mp4").RelPermalink }}"
         aria-label="Swarm replay of case appr_single_9: the baton passes from ENTJ to ESTJ while the other fourteen agents stay at their desks">
  </video>
  <figcaption>Swarm replay of case <code>appr_single_9</code>: the baton passes from ENTJ to ESTJ
  while the other fourteen agents stay at their desks.</figcaption>
</figure>
{{< /hero.inline >}}

- **Setup.** 36 EntCollabBench approval cases × 3 allocation rules = 108 runs, `claude-sonnet-5.5`,
  deterministic rule-engine scoring, no LLM judge.
- **Accuracy, participation and error direction.**
  - Accuracy spans 19 points: market 78.5%, team 73.4%, swarm 59.5% (the team figure is the arm
    where ENTJ supervises; with a neutral supervisor it falls to 60.8%).
  - Participation spans 4.5×: Gini 0.18 → 0.37 → 0.81; in the swarm a median of 12.9 of the 16
    agents never act.
  - Of 70 wrong verdicts, 0 were too lenient — every one was a refusal to approve what policy
    allowed.
- **The research question: who works, who leads.**
  - Allocation structure changes who takes part, not whether the answer is right.
  - Among the 13 agents holding no documents, extraverts bid +0.59 higher than introverts
    (p = 0.035) and INFP placed no bid at all in 19 of 36 market runs; S/N, T/F and J/P move nothing.

<!--more-->

Repository: [github.com/emmaruyiyang/mbti-office](https://github.com/emmaruyiyang/mbti-office)

Interactive replay of all 108 runs: [Persona Space dashboard](https://www.ruyiyang.com/mbti-office/)

## The problem

- **What this simulates.**
  - A working office where the coworkers are not interchangeable: sixteen agents, each with its own
    MBTI persona, given one piece of real work. Who ends up doing it, and who ends up organizing it?
  - Then the same office is run again under a different agent architecture, to watch the allocation
    move.
- **Why it is worth measuring.**
  - In code, how a task reaches an agent is one routing decision. In an office it is the thing that
    decides who speaks, who sits idle and who signs off.
  - Multi-agent benchmarks score only the final answer, so the structure that produced it is never
    measured.
  - CrewAI, a LangGraph supervisor and AutoGen's GroupChat all put routing inside the framework — so
    the handoff graph you measure is a portrait of the router, not of the agents.
- **The gap in one testable sentence, and the hypothesis going in.**
  - Hold the agents, task, materials, action budget and scoring identical, vary only the allocation
    rule: nobody has reported how much of the outcome is the structure's doing, or whether that
    effect lands on accuracy or on participation.
  - The hypothesis going in was that the market would spread work widest and pay for it in accuracy.
    The first half held; the second was backwards — the widest-participation structure was also the
    most accurate.

## The system

![Three panels side by side: a market where nobody owns the task and the highest bid wins, a team
where one supervisor splits and names, and a swarm where the holder alone decides who is
next.](fig01_three_rules.png "Figure 1 · the three allocation rules · same personas, same case, only the rule changes")

- **One shared blackboard, not a crew of agents.**
  - A single `World` object holds all the state: the task board (who holds what), a mailbox, a
    scheduler, and an append-only JSONL log. Nothing is summarised into that log afterwards — the log
    is the experimental data.
- **Every agent wakes up fresh.**
  - Each tick it gets a new conversation, its persona — written as a disposition, never as a skill —
    and a journal of its own past turns. It acts through eleven tools in three groups: take and give
    work (`claim`, `split`, `handoff`, `accept`, `reject`, `return`, `drop`), talk (`message`), and
    put something on the record (`log_work`, `post_artifact`, `complete`).
- **The scheduler decides who wakes, never who gets the task.**
  - That one line is the whole experiment: the moment any code picks which task goes to whom, the
    handoff graph you measure is a portrait of that code rather than of the agents. Three rules then
    make handoffs unavoidable: an energy cap, so no single agent can finish the task alone; a
    completion gate, so a parent task cannot close until its subtasks do; exclusive custody, so
    passing work on means giving it up.
- **Two graphs, and they routinely disagree.**
  - The custody graph gets an edge whenever the task object changes hands; the scheduler writes it,
    and it is the graph most frameworks log. The contribution graph gets an edge whenever an agent
    posts something and names what it built on — a `builds_on` field the agent fills in itself.
    Custody says who held the task; contribution says whose work is inside it. Read either graph
    alone and you misread who worked.

## How it is evaluated

- **Workload.** EntCollabBench's approval subset ([arXiv 2605.08761](https://arxiv.org/abs/2605.08761)):
  the 36 cases naming two or more approval roles. Each role's policy documents go to exactly one
  agent, by the field names the case declares — not by topic, and not by the ground-truth rule id.
- **Scoring.** A deterministic rule engine, no LLM judge. The unit is a role verdict, 79 in all;
  correct means the decision tier matches and the rule id is quoted verbatim.
- **Controls and statistics.** Cases, personas, materials, budget and model are all identical; only
  the allocation rule varies. Intervals come from a bootstrap clustered by case, p-values from
  permuting whole cases, and persona claims from permuting labels within a single run.
- **Metrics.** Accuracy, error direction, participation Gini and entropy, agents that never acted,
  handoffs and messages, USD cost.

## Results

Accuracy, participation and cost, over 36 cases per structure (79 role verdicts each). Intervals are
95% cluster bootstrap, resampled by case.

![A dot-and-whisker chart: market 78.5 percent, team 73.4 percent, swarm 59.5 percent, each with a
95 percent interval; the market and team intervals overlap.](fig02_accuracy.png "Figure 2 · role-verdict accuracy with 95% CIs · sim.stats, 79 verdicts per structure")

| Structure | Participation Gini | Agents who never acted (of 16) | Median messages | USD per run | USD per correct verdict |
| --- | --- | --- | --- | --- | --- |
| Market | 0.18 | 0.0 | 25 | 0.21 | 0.122 |
| Team (ENTJ supervises) | 0.37 | 3.8 | 16 | 0.12 | 0.076 |
| Swarm | 0.81 | 12.9 | 0 | 0.05 | 0.037 |

The omnibus test over the 79 paired verdicts gives Cochran's Q = 13.41, p = 0.0012. Pairwise, with
whole cases permuted:

| Comparison | Δ accuracy | 95% CI | Permutation p | McNemar p | Discordant verdicts |
| --- | --- | --- | --- | --- | --- |
| Market − Swarm | +19.0 pp | +9.8 to +29.1 | 0.0006 | 0.0007 | 17 vs 2 |
| Team − Swarm | +13.9 pp | +3.7 to +25.3 | 0.034 | 0.019 | 15 vs 4 |
| Market − Team | +5.1 pp | −5.4 to +15.2 | 0.48 | 0.45 | 10 vs 6 |

- **Market and team are not separated by this experiment.** The 5.1-point gap sits well inside its
  interval. Both beat the swarm; one run per cell cannot resolve the difference between them.

### Errors run in one direction only

- **Of 70 wrong verdicts, none was too lenient.** 61 were too strict — market 16 of 17, team 17 of
  21, swarm 28 of 32 — and 59 of those 61 were cases that should simply have been approved.
- **A multi-agent approval chain fails closed.** Scoring is a rule engine on a severity-ordered
  scale, so this is the agents' behaviour, not the grader's — the safe direction, and the one that
  makes such a system useless in production if nothing corrects it.

![Three stacked bars: market 17 wrong of which 16 too strict, team 21 of which 17 too strict, swarm
32 of which 28 too strict. None too lenient.](fig03_error_direction.png "Figure 3 · sim.stats · 70 wrong role verdicts across 108 runs")

### Structure moves participation, not correctness

- **How far it spreads.** Accuracy spans 19 points; participation spans 4.5× — Gini 0.18 → 0.37 →
  0.81, entropy 0.98 → 0.81 → 0.35. The swarm reaches a verdict with a median of 12.9 of 16 agents
  never acting and no messages sent at all.
- **What it costs.** The swarm runs at a quarter the price and wins outright on cost per correct
  verdict — while being the structure that erases almost everyone else.

![Three small histograms, one per structure, of how many agents did substantive work in each run.
Market peaks at three, team at two, swarm at two.](fig04_substantive_work.png "Figure 4 · agents doing substantive work per run · runs/handoff/data.json, 36 runs per structure")

**Participation is not the same as working.** The market's low Gini is earned in messages: counting
only agents who produced or advanced the verdict, the market averages 3.58 of 16, the team 2.19 and
the swarm 2.08.

### Work travels by two different channels

This is why two graphs are recorded, not one. A market run moves no custody at all: one agent claims
the task and holds it to the end. Read custody alone and the market looks like no collaboration at
all. Its 6,006 message deliveries say otherwise. The swarm is the mirror image — 80 handoffs and not
a single message, because only the baton holder can act.

![Six circular graphs: the custody row shows the market empty, the team a small fan out of ENTJ and
the swarm a dense tangle; the message row shows the market nearly complete, the team a star and the
swarm empty.](fig05_graphs.png "Figure 5 · runs/handoff/data.json · custody and message graphs, 36 runs per structure")

The shapes are the structures' signatures. Team custody is a star around the supervisor with return
edges; swarm custody is a chain that wanders down the cast list. On the message side the market is a
near-complete graph — 120 of the 120 possible pairs carry traffic — while the team is a pure star out
of `SUP` and the swarm is empty.

![A horizontal bar chart of mean bid by persona, from ENTJ at 7.96 down to ISFP at
3.68.](fig06_mean_bid.png "Figure 6 · mean bid by persona · sim.persona_stats, 36 market runs")

![Three stacked bars showing which persona filed the closing artifact: INTJ then ENTJ in the market,
ENTJ in the team, ESTJ in the swarm.](fig07_final_author.png "Figure 7 · who files the closing artifact · runs/handoff/data.json, 108 runs")

![An isometric cutaway of a four-level office rendered in 3D, with sixteen star-shaped MBTI agents at
their desks.](fig08_replay_viewer.jpg "Figure 8 · the replay viewer. Every one of the 108 runs can be played back from its event log, step by step, with the agent's own message text at each step. This is where the cast-order confound became visible: the summary metrics looked like a leadership result until you watched a single run and saw that the closer was simply whoever had been handed the documents.")

### All 108 runs, in two pictures

![A three-by-thirty-six grid of shaded cells, one row per structure, darker where more role verdicts
were correct.](fig10_case_by_case.png "Figure 10 · runs/handoff/data.json · role verdicts correct in each of the 36 cases")

The market is ahead on 15 of the 36 cases and behind on 1; the other 20 are a three-way tie. No case
defeats all three structures, and the two cases where almost nothing was right are the swarm's alone.

![A three-by-sixteen dot matrix: in every structure only ENTJ, ESTJ and INTJ carry large dots; the
market adds six small ones and the swarm none.](fig11_who_acted.png "Figure 11 · runs/handoff/data.json · who did substantive work, all 16 agents")

Three agents carry every structure. The market adds six more that do real work at least once; the
team adds one; the swarm adds none.

### Findings that hold up

| Finding | Number | Test |
| --- | --- | --- |
| Market clearly beats swarm | +19.0 pp | permutation p = 0.0006 |
| Team clearly beats swarm | +13.9 pp | permutation p = 0.034 |
| Errors are only ever too strict, never too lenient | 0 of 70 | same direction in all three structures |
| Structure changes who takes part far more than whether they are right | Gini 0.18 → 0.81 | 19 pp of accuracy against 4.5× of participation |
| Extraverts bid higher than introverts | +0.59 | labels shuffled within run, p = 0.035 · low power |
| INFP placed no bid at all in half the market runs | 19 of 36 | other non-holders abstain in 0–14% |

## Limitations

- **One run per cell.** 108 runs, each run once. Pairing across cases buys the statistical power;
  there is no within-cell variance estimate, so no number here carries a run-to-run error bar. The
  market–team gap is exactly what this cannot resolve.
- **Material order is a confound, not a control.** Documents go out in fixed cast order rather than
  rotated, so every result about who closed the case is uninterpretable, and persona results rest on
  the 13 agents not systematically handed material.
- **Two swarm properties are definitional, not observed.** Refusals are always 0 and idle agents
  always N−1, because one agent runs at a time. Its low cost has the same character: cheap because
  single-threaded, which is the thing being compared.
- **The team's supervisor is a design choice.** The reported arm is led by ENTJ, the first name in
  cast order. Rerunning all 36 cases with a persona-free `SUP` added as a 17th agent drops accuracy
  to 60.8% [49.4–72.2%], a 12.7-point fall (paired permutation p = 0.049) that leaves it
  indistinguishable from the swarm (+1.3 pp, p = 1.0). Participation barely moves. So who supervises
  moves accuracy without moving participation, and the team numbers are conditional on that choice.
- **Power, scope and scoring conventions.** 16 agents, one draw each per run, so the extraversion bid
  effect is a direction worth testing rather than an established effect. Single model, single
  scenario: `claude-sonnet-5.5` at medium effort, one benchmark subset, search off — whether the
  ordering generalizes is untested. Scoring is strict by construction, a tier match plus a verbatim
  rule id: that is what makes it judge-free, and it also scores correct reasoning with sloppy
  citation as wrong, so absolute accuracy is lower than a looser grader would report.

## What changed since the proposal

The proposal was StreamScout (product track), fast–slow agents with event memory for live soccer
streams; what was delivered is MBTI Office, a measurement of how allocation structure shapes
multi-agent task flow — **a change of project**.

## Links and reproducibility

- Repository: [github.com/emmaruyiyang/mbti-office](https://github.com/emmaruyiyang/mbti-office)
- Interactive replay: [Persona Space dashboard](https://www.ruyiyang.com/mbti-office/) — all 108
  runs, played back step by step from their event logs.

## AI use note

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
