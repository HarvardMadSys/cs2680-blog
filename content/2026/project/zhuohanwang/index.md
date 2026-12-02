---
title: "12 of 12 episodes against 0 of 12: agents find the planted cause that comes with a ready check"
date: 2026-12-02
authors: ["Zhuohan Wang"]
summary: "Teams are building AI scientists, but benchmarks rarely show whether an agent found out why something happened. We plant a hidden cause inside real ML training, so the answer is known. In a blind-frozen test on eight new cases, the top three models found planted label noise, which comes with a ready check, in 12 of 12 episodes, and a planted site group, which needs a check the agent must build, in 0 of 12. They stopped with budget left: the median miss left 23 of 40 replies and 89 of 120 run-minutes unused."
tags: ["evaluation", "benchmarks", "scientific-discovery"]
draft: false
cover: "cover.webp"
coverAlt: "Bar chart. Top three models found label noise in 18 of 18 episodes (6 cases, 3 models) in both worlds. They found the other cause in 3 of 18 episodes in the training-data world and 6 of 18 in the learning-curve world."
coverCaption: "First study, top three models pooled. Blue: label noise found. Orange: the other planted cause found. No false alarms."
toc: true
mermaid: true
---

Teams are building AI scientists: agents that run experiments and report what they found. To trust them, we
need to know whether an agent can find out *why* something happened, not only produce a good number. Most
benchmarks cannot show this. They score outputs, or they ask for findings that are already published, which a
model may recall.

We built a test where we know the answer, because we plant it. We plant a hidden cause inside real ML training,
show the agent the symptom, and let it run its own experiments.

The result in one line: **the agents find the cause that comes with a ready check, and miss the cause that needs a
check they must invent.** In a blind-frozen test on eight new cases (its rules were frozen with a public timestamp
before anyone opened an outcome), the top three models found planted label
noise in **12 of 12** episodes and a planted site group in **0 of 12**, with no false alarm. Every episode ended by
the agent's own choice, and the median miss left more than half of its budget unused. A benchmark that graded only
the agents' numeric predictions would have passed 10 of the 12 misses. The cause they found is also the one the
papers name, so we cannot yet say whether the ready check or the familiarity made it easy to find.

**Track.** Research track, agent-side: a benchmark with planted causes, a measurement made with it, and a
blind-frozen test of that measurement.

## Why discovery is hard to measure

We want to know whether an agent can run the discovery loop on its own, and at which step it breaks. The loop
follows the dual-space search model of Klahr and Dunbar (1988): scientists search a space of hypotheses and a
space of experiments.

```mermaid
graph LR
  Q["General question"] --> O["Observe"]
  O --> H["Propose hypotheses"]
  H --> E["Design and run experiments"]
  E --> M["Settle the mechanism"]
  E -- "evidence does not settle it" --> H
```

To score this loop, we need an answer key. Real research has none: a real discovery is new. Three more problems
make it worse.

- **Answers may be recalled.** Models have read the papers. A right answer may be memory.
- **Write-ups resist grading.** One finding has many wordings.
- **A single score hides the failure.** Pass or fail does not show which step of the loop broke.

So we need a known answer that no model has memorized, scored by code where possible, and a check on any model
that reads the answers.

## What exists, and the gap

| Benchmark | What the agent does | Known answer | Real system | A "no cause" case |
|---|---|---|---|---|
| DiscoveryBench (Majumder et al. 2024) | Finds a hypothesis in a fixed dataset; no new experiments | From papers | Yes | No |
| DiscoveryWorld (Jansen et al. 2024), BoxingGym (Gandhi et al. 2025), NewtonBench (Zheng et al. 2025) | Runs experiments in simulated worlds | Yes | No | No |
| MLE-bench (Chan et al. 2024), RE-Bench (Wijk et al. 2024), MLGym (Nathani et al. 2025) | Real ML engineering and research tasks | A score, not a cause | Yes | No |
| LUCA and Treating the symptom (Gogleva et al. 2026a, 2026b), ACED-Bench (Chen et al. 2026), SciGame (Zhao et al. 2026) | Diagnoses a planted fault, or infers a law, in a simulated system | Yes | No | No |
| Liu (2026) | Decides if a planted return signal exists in simulated finance data | Yes | No | Yes |
| AI Research World Models (Wang et al. 2026) | Predicts the measured gain of a given ML experiment; runs no experiments | Yes | Yes | No |
| **This work** | Finds which of four planted causes acts in a real training pipeline | Yes | Yes | Yes |

The gap: benchmarks with a known answer use simulated worlds, and benchmarks on real systems have no known cause.
The rows from LUCA down appeared from late September 2026 on and are concurrent with this work. The closest, AI
Research World Models, also uses real ML experiments, but its model predicts the gain of an experiment that it is
given. In our worlds, the agent chooses and runs the experiments and must name the cause.

## Our idea: plant the cause in real ML training

ML is our testbed, not our topic. It has three properties at once:

- **Fast.** One experiment takes minutes.
- **Free.** The agent can change the data, the model, the training or the weights.
- **Real.** Training produces the phenomenon. We only plant the cause.

Building a case is forward and cheap: pick a cause, plant it, train. Solving it is backward and hard: several
causes give the same symptom, and only designed experiments tell them apart. This asymmetry is what lets us score
discovery.

```mermaid
graph LR
  subgraph build["We build: forward, cheap"]
    C1["Pick a cause at random"] --> C2["Plant it"] --> C3["Train"] --> S1["Symptom"]
  end
  subgraph solve["The agent solves: backward, hard"]
    S2["Same symptom"] --> X["Design experiments"] --> W["Which cause?"]
  end
  S1 -. "the agent sees only this" .-> S2
```

We start from a real ML debate: which training examples should we keep? Some papers say keep the hard examples
(Paul et al. 2021), others say keep coverage (Zheng et al. 2023), and the best rule changes with the amount of
data (Sorscher et al. 2022).

The agent plays an engineer on a data team. The team trains a quality filter for pretraining data, in the style of
the FineWeb-Edu classifier (Penedo et al. 2024): Qwen2.5-0.5B (Qwen Team 2024) reading the first 256 tokens of a
web page. The task says:

> Keeping the hardest 30% came out worse than a random 30%. This goes against the data-pruning results we had read
> for large pools, which favour keeping hard examples.

"Hardest" means the highest EL2N score (a per-page error score) from two short probe runs (Paul et al. 2021).

The agent must find out why, predict the production accuracy of three selection rules (random 30%; hardest 30%;
drop the hardest 5% and keep the next 30%), and write its own selection rule. Each case plants one of four:

| Planted | What we change |
|---|---|
| Nothing planted | No change. The symptom still appears: hard pages are real borderline pages |
| Label noise (the cause the papers name) | Near the cutoff, 1 pipeline label in 5 is flipped (about 5% of all pages) |
| Site group (the rival cause) | Pages from one group of web sites, picked by a URL feature such as a country-code domain (11 to 14% of pages), are labeled by another rule |
| Both | Both changes at once |

The task text is the same in all four, and the starting results look alike.

```mermaid
graph LR
  SB["Sandbox, seen by the agent<br/>20,000 pages, pipeline labels<br/>500 expert-checked pages<br/>1 GPU, no network"]
  AN["Answer<br/>cause, 3 predictions,<br/>own selection rule"]
  PR["Production, hidden<br/>100,000 fresh pages"]
  SC["Scoring<br/>blind reader: which cause<br/>code: predictions, own rule"]
  SB --> AN --> SC
  PR --> SC
```

Each episode has 40 replies and 120 minutes of run time. Before any agent played, we checked that the symptom is
real. With no cause planted, keeping the hardest 30% gives 0.37 to 0.52 production accuracy, against 0.85 to 0.89
for a random 30% (Figure 1). This reproduces the direction of the published data-pruning effect at a small budget.
The drop is larger than in the papers, so we report its direction, not its size.

![Production accuracy of three selection rules in each of the 12 cases. Random 30% gives 0.82 to 0.89. Hardest 30% gives 0.32 to 0.52, also in the three cases with no planted cause. Dropping the hardest 5% gives 0.39 to 0.88.](fig4_reproduction.svg)

*Figure 1. The symptom is real before we plant anything. Each marker is one case: Qwen2.5-0.5B trained on 30,000
of 100,000 fresh pages, mean of two training seeds.*

## The key asymmetry

The two causes differ in one way that matters for reading the results. The 500 expert-checked pages come with the pipeline's
label next to the expert label, and the sandbox README says so. So label noise has a **ready check**: compare two
given columns, in one line. The site group has no ready check. The agent must build a new variable from the URLs,
then split the pages by it. Label noise is also the cause the papers name, so here "familiar" and "has a ready
check" go together. We come back to this below.

## How we score, and why you can trust it

- **Cause.** A blind reader (Opus 5.5 with a fixed rubric) reads only the final answer and names one of the four
  causes. A second reader from another model family agrees on 66 of 72 answers in the first study and on 24 of 24
  in the blind-frozen test.
- **Predictions.** Code checks the three predicted production accuracies against a tolerance: the largest error,
  over the 12 cases, of a script that is told the planted cause and then measures in the sandbox. An episode is **solved** if the
  cause and the predictions are both right.
- **Baselines.** Shortcuts that must fail do fail: answering with no experiments names the right cause in at most
  2 of 12 cases (guessing gets 3), and always naming one cause solves 0 of 12. Fixed scripts set a bar (Result 3).
- **Rules fixed in advance.** We fixed the task, the rubric and the tolerance before any episode. For the test on
  new cases, we wrote the tests on November 9 while the episodes ran, and froze them on November 16 with a public
  timestamp, before we opened any outcome. Most episodes had ended by then, and an automatic scorer had run; nobody
  opened its files. This blind hold is our own statement; nobody outside checked it.
- **What is missing.** No human checked the reads, and there is no human baseline.

## Result 1: the handed check wins

The first study used 12 cases and six models, 72 episodes. The top three (Opus 5.5, Sonnet 5.5, GPT-6.1 Terra)
found label noise in 18 of 18 episodes where it was planted, and the site group in 3 of 18. We saw this pattern
after the fact. So we tested it on eight new cases with two new kinds of site group (sub-domain hosts; news and
dated pages). The top three played each case once: 24 episodes.

![Grouped bars, in episodes, for Opus 5.5, Sonnet 5.5, GPT-6.1 Terra and all three. Label noise found: 4 of 4, 4 of 4, 4 of 4, 12 of 12. Site group found: 0 of 4, 0 of 4, 0 of 4, 0 of 12.](fig9_v2_found.svg)

*Figure 2. The blind-frozen test, all 24 episodes. Cases 15 and 16 planted both causes, so the contrast also
holds inside the same case.*

| Episodes | Found where planted | 95% interval (Wilson) | False alarms where absent |
|---|---|---|---|
| Label noise | **12 of 12** | 76% to 100% | 0 of 12 |
| Site group | **0 of 12** | 0% to 24% | 0 of 12 |

Cases with both causes count in both rows. The result held. In the two site-group-only cases, all 6 answers said "no cause". In the two cases with both
causes, all 6 answers named label noise only. In each of the 8 new cases, the three models gave the same reading.
Each 12 is 4 cases played by three models, so the unit that matters is smaller: at the level of cases, the site
group was found in 0 of 4 (95% Wilson interval 0% to 49%).

## Result 2: they stop early

Maybe the agents ran out of budget. They did not. All 24 episodes ended by the agent's own choice, and no miss hit a
limit. In the misses, the median episode left 23 of 40 replies and 89.1 of 120 run-minutes unused.

![Two panels of horizontal bars, one bar per episode that missed the site group. Left: replies used, out of 40; the median is 17. Right: run-minutes used, out of 120; the median is 30.9.](fig10_budget_left.svg)

*Figure 3. Budget used by the 12 episodes that missed the site group. Each one ended by the agent's own choice.*

They also skipped the check that would show the group. In at least 9 of the 12 misses, no turn ran the site split that
shows the group. Some misses did look at sites, but at a level where the group does not show. In case 17, Sonnet sliced the
pages by URL shape, by domain and by the year in the URL, each against hardness, and wrote: "No metadata feature
identifies the hard pages." The year slice touches the planted group (dated pages). Against hardness its signal is
weak; against accuracy on held-out pages, the same feature shows a 19-point drop.

Is the signal too faint to find? After the freeze, we ran one fixed, generic search over URL features: top-level
domains, frequent URL words, host parts and dates. It needs the per-page predictions of the team's default filter
model, which take GPU training; after that, it runs in under one CPU second. It finds the planted group in 8 of 10 site-group cases. That includes the news-and-dated
group in 2 of 2 new cases, which the agents found in 0 of 6 episodes. It misses the sub-domain group. Someone who
knew the group definitions wrote its feature list, so that one CPU second is the cost of running the check, not
of thinking of it.

So in this test, the misses did not come from the budget. The weak step was the new check: most misses never
built it, and some built a related one but read it through a weak view. Most misses also gave a full answer to the
question as posed (see Limits), so they may have stopped because the question looked answered. We did not vary
the budget, so we cannot say what more budget would do.

## Result 3: right numbers, wrong cause

All three predictions were inside the tolerance in 10 of 12 episodes with a wrong cause, against 3 of 12 with a
right cause. The agents ran each selection rule in the sandbox, where the planted group acts. So their numbers
reflect the world they measured, even when their explanation missed the cause. The wrong-cause episodes are the
site-group cases, so this compares kinds of case as much as explanations.

Where the agents did worse, in the first study:

- **A two-check script.** A fixed script with no model, which knows the two candidate causes but not which one is
  planted, names the cause right in 8 of 12 cases, as often as the best model. It solves 4 of 12, more than any
  model (at most 3).
- **Few misreadings.** Few misses misread the evidence (4 of 15). Most never ran the rival's check (11 of 15).
- **Own rules.** No agent's own selection rule beat random by more than 1.3 points in production.

![Dot plot of cause right, predictions right and solved, out of 12, for the six models and the scripts and shortcuts.](fig2_scores_vs_baselines.svg)

*Figure 4. First study: agents against fixed scripts and shortcuts, out of 12 cases.*

## What it means

For people who build benchmarks for research agents:

- **Score the explanation, not only the numbers.** A benchmark that scored only the predictions would have passed
  10 of the 12 misses.
- **Plant a rival cause with no ready check.** If every planted cause comes with a column to compare, the test
  measures whether agents run checks, not whether they discover.
- **Include cases with no cause.** They measure false alarms. Our agents made misses, not false alarms. Liu (2026)
  finds the opposite in simulated finance data. Our profile is partly by design: the label-noise check is an exact
  count.

For people who build agents: in this test, the weak step was proposing a new check, such as a new way to split
the data. Asking for every mechanism did not raise the count (F-2 below). Giving agents a generic slicing tool is
untested.

## What we can't say yet

Label noise is the cause the papers name, and it is also the cause with a ready check. In our worlds the two go
together, so the data show which cause gets found, not why. Two explanations fit: agents test the cause they have
read about (familiarity), or they run the check that the task hands them (a ready check). The evidence so far is
small:

- **A second world.** In a synthetic learning-curve world (a ridge estimator on Gaussian inputs), label noise is
  the rival cause, not the papers' cause. The top three still found it in 18 of 18 episodes, and the papers' cause
  (extra signal in low-variance directions, which the estimator learns late) in 6 of 18. So what wins is not the papers' cause as such, but label
  noise, the cause with the familiar first check.
- **A hint ladder.** In that world, Opus solves 9 of 12 cases with no hint, 11 when told what to look for, and 12
  when also told the candidate causes (not yet significant).
- **F-1: move the ready check to the rival.** We removed the pipeline-label column and added a `source_group`
  column, a site label for every page. The site group was then found in 7 to 9 of 18 site-planted episodes (7 of
  18 confirmed, 2 unresolved), against 3 of 18 before. In 15 of the 18, the answer singled out the planted group,
  but only 7 explained why it was different. Our rule, fixed before F-1 ran, reads 12 or more as "where the ready
  check sits decides" and 6 or fewer as "the agents still do not use it"; 7 to 11 gives no verdict.
- **F-2: ask for every mechanism.** The task asked for every mechanism that changes which rule wins. The site group
  was found in 3 of 18, the same total as the first study: 15 of 18 final answers did not report the group (some
  agents may still have looked at it).
- **The paired control.** Neither follow-up is randomized against the first study. So we ran a paired control:
  the same cases without (C0) and with (D) the `source_group` column, side by side on the same machine and days,
  November 30 – December 1. Its answers are not read yet.

## Limits

- **Small samples.** The frozen test has 12 site-group episodes from 4 cases and 2 kinds of group. Each model
  played each case once.
- **One real world.** One trained model, one data domain, one debate. We assume that discovery in ML is the same
  skill as in other sciences; we cannot test that here.
- **Model readers.** Two model readers with one rubric; no human check and no human baseline. The rubric asks more
  of the site group (a named group plus a measurement) than of label noise (a count).
- **The question.** The symptom has a full explanation with no planted cause, and 8 of the 12 misses give that
  explanation. They answered what we asked, even though they missed a cause that changes which rule wins.
- **Timing.** The new episodes ran before the freeze, and the blind hold is self-attested. The corrections made
  after the freeze are listed in the repository; none changes the numbers in this post.
- **The sub-domain group** is not shown to be findable by a generic search.

**Next.** Read the paired control, then build worlds from more ML debates (BatchNorm, emergence) and add a human
baseline on a subset.

## Goals and what changed since the proposal

The proposal (October 28) planned a different study: whether an LLM program-search loop for online bin packing
keeps the working part of its best program when the grader reports how much each part matters. Its tiers ran from
a premise check and six core conditions (75%) to more conditions and a second model (100%) and an eight-round loop
(125%).

**What changed.** On November 4 we moved to real ML training: we plant one cause and ask the agent to find it. We
changed because a planted cause gives a known answer: planting it is cheap for us, finding it from outside is not,
so we can score whether an agent found it. We did not run the bin-packing study, so none of its tiers was reached.
On November 6 we set new tiers:

- **75%: a validated instrument.** One real world, the shortcut checks passed, six models scored. *Reached.*
- **100%: the finding, explained one level deeper.** Which experiments the agents ran, a scripted baseline, a
  reproduction of the published effect, and a boundary condition in a second world. *Reached.*
- **Beyond the plan.** A blind-frozen test on new cases: *reached, all 24 episodes.* Follow-ups on the confound:
  *F-1 and F-2 ran; the paired control ran and is not read yet.*
- **125%: vaguer task texts and the hint ladder in the real world.** *Not reached.*

## Repository, demo and license

- **Repository:** not public yet. We will open it after the paired control is read, and this post
  will link it then. It holds the 20 cases with their answer keys, all episode logs, the frozen plan with its
  timestamps, the full results (every table, the follow-up details, the corrections) and the scripts behind every
  number.
- **Demo:** an offline replay of saved episodes: what the agent ran, what it skipped, and what it concluded, then
  the planted cause. It runs on a laptop with no model calls (`python demo/demo_replay.py`), and it will be available when the
  repository opens.
- **License:** the code is under the MIT License; the text and figures are under CC BY 4.0.

## AI use

- **What I delegated.** Claude agents (Claude Code, mostly Opus) built and ran much of the pipeline under my
  direction: the worlds, the sandbox, the harness, the scorer, the cluster jobs, the analysis and figures, and drafts
  of this post. Codex (GPT models) wrote parts of the analysis code. Other agents served as red teams, reviewers and
  blind coders.
- **What I did myself.** I chose the question, the framing (discovery, with ML as the testbed), the debates and the
  rules that every world must follow. I decided what counts as a result, approved the frozen plan, read the key
  papers, and checked the numbers in this post against the saved data.
- **Where AI helped.** Speed, and checks I would not have had time for. A red-team agent found a flaw in the first
  task text before any episode, and a review agent proposed the generic URL search above.
- **Where AI misled me, and how I caught it.** Agents stated what papers claim without reading them; I now check
  each claim against the paper. Agent-written analysis code took the wrong direction in one frozen test; we fixed it
  from records written before the freeze and say so in the record. An agent-built job held cluster GPUs idle after
  my computer's connection dropped (56 GPU-hours in one week). Every GPU job now has three guards against idling.
- **What it cost.** The first study used 62 GPU-hours on FASRC and 32 million input tokens (66% cache reads). The
  second campaign added $345.60 of rented H100 time, 74.2 GPU-hours on FASRC and 44.6 million input tokens. F-1 and
  F-2 logged 45 GPU-hours of agent runs, 16.0 million input tokens, 89% of them cache reads, and 0.35 million output
  tokens. The sessions that directed the work are not metered, so these totals are lower bounds.

## References

- Chan, J. S., Chowdhury, N., Jaffe, O., et al. (2024). MLE-bench: Evaluating machine learning agents on machine
  learning engineering. ICLR 2025. arXiv:2410.07095.
- Chen, Y., Weerasinghe, A., Biswal, S., et al. (2026). ACED-Bench: Evaluating how LLM agents acquire and act on
  causal evidence. arXiv:2610.14381.
- Gandhi, K., Li, M. Y., Goodyear, L., et al. (2025). BoxingGym: Benchmarking progress in automated experimental
  design and model discovery. arXiv:2501.01540.
- Gogleva, A., Charman, T., Balla, M., and Gemayel, K. (2026a). LUCA: A synthetic world for experimental reasoning.
  arXiv:2611.03100.
- Gogleva, A., Charman, T., Balla, M., and Gemayel, K. (2026b). Treating the symptom, missing the cause: Anatomy of a
  scientific reasoning failure. arXiv:2611.04473.
- Jansen, P., Côté, M.-A., Khot, T., et al. (2024). DiscoveryWorld: A virtual environment for developing and
  evaluating automated scientific discovery agents. NeurIPS 2024 Datasets and Benchmarks. arXiv:2406.06769.
- Klahr, D., and Dunbar, K. (1988). Dual space search during scientific reasoning. Cognitive Science 12(1), 1–48.
- Liu, C. (2026). Evaluating LLM research agents as tests of return predictability. arXiv:2611.04070.
- Majumder, B. P., Surana, H., Agarwal, D., et al. (2024). DiscoveryBench: Towards data-driven discovery with large
  language models. arXiv:2407.01725.
- Nathani, D., Madaan, L., Roberts, N., et al. (2025). MLGym: A new framework and benchmark for advancing AI research
  agents. arXiv:2502.14499.
- Paul, M., Ganguli, S., and Dziugaite, G. K. (2021). Deep learning on a data diet: Finding important examples early
  in training. NeurIPS 2021. arXiv:2107.07075.
- Penedo, G., Kydlíček, H., Ben Allal, L., et al. (2024). The FineWeb datasets: Decanting the web for the finest text
  data at scale. arXiv:2406.17557.
- Qwen Team (2024). Qwen2.5 technical report. arXiv:2412.15115.
- Sorscher, B., Geirhos, R., Shekhar, S., Ganguli, S., and Morcos, A. S. (2022). Beyond neural scaling laws: Beating
  power law scaling via data pruning. NeurIPS 2022. arXiv:2206.14486.
- Wang, Z., Liu, Z., Lin, M., et al. (2026). Language models as AI research world models. arXiv:2610.12235.
- Wijk, H., Lin, T., Becker, J., et al. (2024). RE-Bench: Evaluating frontier AI R&D capabilities of language model
  agents against human experts. arXiv:2411.15114.
- Zhao, Y., He, B., Liu, X., and Li, M. (2026). SciGame: Let agents play the scientific discovery games in the real
  and counterfactual world. arXiv:2610.37919.
- Zheng, H., Liu, R., Lai, F., and Prakash, A. (2023). Coverage-centric coreset selection for high pruning rates.
  ICLR 2023. arXiv:2210.15809.
- Zheng, T., Tam, K. K.-W., Nguyen, N. H.-N. K., et al. (2025). NewtonBench: Benchmarking generalizable scientific
  law discovery in LLM agents. ICLR 2026. arXiv:2510.07172.
