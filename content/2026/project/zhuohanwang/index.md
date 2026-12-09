---
title: "Where do AI agents break in discovery?"
date: 2026-12-03
authors: ["Zhuohan Wang"]
summary: "We plant known hidden causes inside real ML training to see where the discovery loop breaks. In a blind-frozen test on eight new cases, frontier agents found label noise (built-in column check) in 12 of 12 episodes and a website-group shift (must invent a URL split) in 0 of 12, stopping early while passing numeric predictions in 10 of 12 misses. A paired control that adds a source_group column led agents to name the planted group in 14 of 16 finished episodes (up from 3 of 16), yet only 8 of 16 explained it as a separate labeling rule."
tags: ["evaluation", "benchmarks", "scientific-discovery"]
draft: false
cover: "cover.webp"
coverAlt: "Bar chart. Top three models found label noise in 18 of 18 episodes (6 cases, 3 models) in both worlds. They found the other cause in 3 of 18 episodes in the training-data world and 6 of 18 in the learning-curve world."
coverCaption: "First study, top three models pooled. Blue: label noise found. Orange: the other planted cause found. No false alarms."
toc: true
mermaid: true
---

Teams are building AI scientists: agents that propose hypotheses, write code, run experiments, and report what they found. Before we trust them—or know how to improve them—we need to know **where the discovery loop breaks**.

Most benchmarks cannot answer that question. Grading only a final metric or prediction lets agents pass with the wrong explanation. Testing on already-published findings lets models succeed by recall. And hand-coded simulators tell us how agents play a toy game, not how they investigate a real system.

We built a benchmark where **we know the ground truth because we plant it inside real ML training**. We show an agent a real, counterintuitive training symptom, give it a GPU sandbox with full code freedom, and ask *why* it happened.

Why bother building a benchmark this way? Three reasons:

1. **Catch false discoveries.** Without a known underlying cause, output-only benchmarks reward agents that get the mechanism completely wrong—in our held-out test, **10 of 12 wrong-cause episodes still passed every numeric accuracy prediction**.
2. **Diagnose the broken step instead of blindly adding compute.** Our agents did not run out of turns or GPU time; they stopped early with more than half their budget unused. Pinpointing *which* step fails tells agent builders what is actually missing.
3. **Build toward verifiable discovery environments.** Math and coding agents improved rapidly once researchers had cheap, automatically verifiable tasks. Real science lacks such environments. Planting causes inside real ML training gives scalable, automatically checkable discovery tasks: a diagnostic ruler today, and a possible path toward training self-discovery agents later.

The headline result: **frontier agents reliably find a hidden cause that comes with a built-in check in the files, and miss a hidden cause that requires inventing a new check.** In a blind-frozen test on eight new cases (its rules were frozen with a public timestamp before anyone opened an outcome, after most episodes had run; self-attested), the top three models found planted label noise in **12 of 12** episodes and a planted website-group shift in **0 of 12**, with zero false alarms. Every episode ended by the agent's own choice, leaving a median of **23 of 40** replies and **89.1 of 120** run-minutes unused.

Then we ran a **paired control** that added a ready-made `source_group` column to the files. With that column, agents named the planted website group in **14 of 16** finished episodes (up from **3 of 16**), yet only **8 of 16** explained it as a separate cause. So discovery breaks at **two points**: inventing the check, and turning what the check shows into a stated cause.

**Track.** Research track, agent-side: a benchmark with planted causes in real ML training, a blind-frozen measurement made with it, and a same-node paired control dissecting why agents miss.

## Why discovery is hard to measure

Following the dual-space search model of Klahr and Dunbar (1988), scientific discovery couples two loops: searching a space of hypotheses and searching a space of experiments that can tell competing hypotheses apart.

```mermaid
graph LR
  Q["Surprising symptom"] --> O["Inspect data"]
  O --> H["Propose hypotheses"]
  H --> E["Design and run experiments"]
  E --> M["Settle the mechanism"]
  E -- "evidence does not settle it" --> H
```

To score this loop, we need an answer key. Real research has none: a genuine discovery is unknown in advance. Three practical obstacles make evaluation even harder:

- **Published answers may be recalled.** Frontier models have read the literature; reciting a paper's conclusion is memory, not discovery.
- **Free-form write-ups resist grading.** One mechanism can be described in many ways.
- **A single score hides where the loop broke.** Pass/fail does not distinguish running out of budget, never running the right test, or misreading the evidence.

## What exists, and the gap

Existing benchmarks fall into three clusters, each missing one piece needed to test real scientific discovery:

| Cluster | Benchmark | What the agent does | Known cause | Real system | "No cause" control |
|---|---|---|---|---|---|
| **Real ML, score only** | MLE-bench (Chan et al. 2024), RE-Bench (Wijk et al. 2024), MLGym (Nathani et al. 2025) | Builds models or runs ML engineering tasks | Score only | Yes | No |
| **Published findings** | DiscoveryBench (Majumder et al. 2024), EXP-Bench (Kon et al. 2025), FIRE-Bench (Wang et al. 2026a) | Rediscovers claims from fixed datasets or published AI papers | Paper's claim | Yes | No |
| **Simulated worlds** | DiscoveryWorld (Jansen et al. 2024), BoxingGym (Gandhi et al. 2025), NewtonBench (Zheng et al. 2025) | Runs experiments in hand-coded simulators | Yes | No | No |
| **Concurrent simulated fault / law worlds** | LUCA & Treating the symptom (Gogleva et al. 2026a, 2026b), ACED-Bench (Chen et al. 2026), SciGame (Zhao et al. 2026) | Diagnoses a planted fault or altered law in a simulated environment | Yes | No | No |
| **Concurrent null-test & world models** | Liu (2026); AI Research World Models (Wang et al. 2026b) | Tests a planted finance signal (simulated), or predicts gain of a given ML run without experimenting | Yes | Mixed | Only Liu |
| **This work** | **ML Discovery Worlds** | **Finds which of four planted causes acts inside real ML training** | **Yes** | **Yes** | **Yes** |

The rows from LUCA down appeared from late September 2026 onward and are concurrent with this work. Two contrasts stand out:

- **Versus *Treating the symptom* (Gogleva et al. 2026b):** In their simulated LUCA environment (which its authors are revising), agents encountered evidence separating competing causes in **91%** of relevant sessions yet misdiagnosed **70%** of them (0.30 diagnosis accuracy). In our real training pipeline without a built-in column, most misses **never ran the separating check**; when we later added that column in our paired control, a parallel *see-the-pattern-but-miss-the-mechanism* failure emerged.
- **Versus Liu (2026):** On simulated finance data with no return signal, agents produced frequent false alarms. In our pipeline, top agents made **misses, not false alarms** (zero false alarms across every control case in the held-out test and the paired control).

Two older lines of work are also close. Planting a known hidden objective in a model and asking blind teams to find it is how Marks et al. (2025) tested alignment-auditing methods; we apply the same idea to experimental investigation of an ML training pipeline. And our website-group cause is an instance of hidden stratification (Oakden-Rayner et al. 2020), the problem that slice-discovery methods such as Domino (Eyuboglu et al. 2022) search for automatically. The one-second URL scan in Result 2 is a crude slice finder of this kind.

## Our idea: plant the cause inside real ML training

ML is our testbed, not our topic. It combines three properties rarely available together in science:

- **Fast.** One training experiment takes minutes on a single GPU.
- **Free.** The agent writes arbitrary Python to inspect data, slice features, retrain models, or modify objectives.
- **Real.** Actual neural-network training produces the empirical symptom; we only plant the underlying cause.

This creates a clean forward/backward asymmetry: **building a case is cheap** (pick a cause, plant it, train), while **solving it from outside is hard** (multiple causes produce the same symptom, and only targeted experiments separate them).

```mermaid
graph LR
  subgraph build["We build: forward, cheap"]
    C1["Pick a cause at random"] --> C2["Plant it in data"] --> C3["Train Qwen2.5-0.5B"] --> S1["Symptom"]
  end
  subgraph solve["The agent solves: backward, hard"]
    S2["Same symptom"] --> X["Design and run experiments"] --> W["Which cause?"]
  end
  S1 -. "agent sees only this" .-> S2
```

### The concrete world: data pruning on web text

We ground the world in a real ML debate: which training examples should a team keep? Some papers argue for keeping the hardest examples (Paul et al. 2021), others favor coverage (Zheng et al. 2023), and the winner flips with data budget (Sorscher et al. 2022).

The agent plays an engineer on a data team training a FineWeb-Edu-style quality filter (Penedo et al. 2024): Qwen2.5-0.5B (Qwen Team 2024) classifying the first 256 tokens of web pages. Every case presents the exact same surprising symptom:

> Keeping the hardest 30% came out worse than a random 30%. This goes against the data-pruning results we had read for large pools, which favour keeping hard examples.

Here "hardest" means the highest EL2N score (average per-page error from two short probe runs; Paul et al. 2021).

The agent's primary job is to **find out why**. Alongside its causal explanation, the task also asks the agent to predict the production accuracy of three data-selection rules (random 30%, hardest 30%, and drop-hardest-5%-then-keep-30%) on a hidden 100,000-page pool, and to submit its own selection rule.

Behind the same task prompt and similar starting numbers, each case plants one of **four hidden ground truths**:

| Planted cause | What we actually change | Can you spot it in the 500 expert pages? |
|---|---|---|
| **Nothing planted** (Control) | Nothing. Even with no planted defect, hardest-30% genuinely underperforms random-30% because hard pages are true borderline pages. | No defect exists |
| **Label noise** *(the cause papers name)* | Near the score cutoff, 1 in 5 pipeline labels is flipped (~5% of all pages). | **Yes — 1-line built-in check:** the 500 expert-checked pages sit right next to `pipeline_label` in the same file. |
| **Website group** *(the rival cause)* | Pages from one website group defined by a URL feature (e.g., a country-code domain, a sub-domain host, or news/dated URLs; 11–14% of pages) follow a **different labeling rule**. | **No — 0 disagreements:** expert labels follow that same group rule too. It is a subgroup rule shift, not mislabeling. Yet a single classifier drops ~20 accuracy points on that group—detectable only if the agent invents a URL split. |
| **Both** | Both label noise and a website-group shift act at once. | Built-in check catches noise; URL split catches the group. |

```mermaid
graph LR
  SB["Sandbox (agent sees)<br/>20,000 pages with pipeline labels<br/>500 expert-checked pages<br/>1 GPU, no network"]
  AN["Final answer<br/>causal explanation,<br/>3 accuracy predictions, own rule"]
  PR["Hidden production pool<br/>100,000 fresh pages"]
  SC["Scoring<br/>blind reader: which cause<br/>code: predictions & rule"]
  SB --> AN --> SC
  PR --> SC
```

Each episode gets **40 replies** and **120 minutes** of sandbox run time. Before running any agent, we verified that the symptom is genuine: even with **nothing planted**, keeping the hardest 30% scores only **0.37 to 0.52** production accuracy against **0.85 to 0.89** for a random 30% (Figure 1), reproducing the direction of the published small-budget data-pruning effect (our drop is steeper than in the papers, so we treat the direction—not the size—as the reproduced phenomenon).

![Production accuracy of three selection rules in each of the 12 cases. Random 30% gives 0.82 to 0.89. Hardest 30% gives 0.32 to 0.52, also in the three cases with no planted cause. Dropping the hardest 5% gives 0.39 to 0.88.](fig4_reproduction.svg)

*Figure 1. The symptom is real before we plant anything. Each marker is one case: Qwen2.5-0.5B trained on 30,000 of 100,000 fresh pages (mean of two seeds).*

### The built-in asymmetry

The two planted causes differ in one way that matters:

- **Label noise has a built-in check in the files.** The 500-page expert file includes both `label` (expert) and `pipeline_label` side by side, and the sandbox README explicitly lists both columns. Checking for label noise is one line of pandas.
- **The website group has no built-in check.** Because expert labels agree with pipeline labels on that website group (0 disagreements), the expert file looks completely clean. To discover the group, the agent must **invent a new variable** from the URLs and compare held-out accuracy across slices.

Because label noise is *also* the textbook cause named in data-pruning papers, familiarity and having a built-in column check are confounded in the base world. We directly disentangle them in our follow-ups and paired control below.

## How we score, and why you can trust it

- **Causal grading.** A blind reader (Opus 5.5 with a fixed rubric) reads only the agent's final answer and classifies which of the four causes it identified. A second blind reader from a different model family (GPT-6.2 Astra) agreed on **24 of 24** answers in the blind-frozen test (in the first study, GPT-6 Astra agreed on **66 of 72**). For follow-up experiments, a blind coding script (GPT-6.2 Astra) also translates each answer's description into Python rules and checks whether the named pages match the planted pages (precision and recall ≥ 0.5).
- **Predictions and solved episodes.** Code checks the three predicted production accuracies against a case-specific tolerance derived from an oracle-hinted measurement script. An episode is **solved** only if both the cause and all three predictions are right.
- **Shortcut checks.** Answering without running experiments names the right cause in at most **2 of 12** cases (random guessing gets 3), and always guessing one cause solves **0 of 12**.
- **Rules frozen before opening outcomes.** We fixed the task, rubric, and tolerances before running any episode. For the eight new held-out cases, we wrote the test suite on November 9 while episodes were running and froze it on November 16 with a public timestamp before opening any outcome. Most episodes had already finished and an automatic scorer had run by then; nobody opened its output files. This blind hold is self-attested (no external auditor verified it).
- **What is still missing.** No human has audited the blind reader's classifications, and there is no human-scientist baseline yet.

## Result 1: built-in check 12 of 12, invented check 0 of 12

In our first study (12 cases × 6 models = 72 episodes), we noticed a stark split among the top three models (Opus 5.5, Sonnet 5.5, GPT-6.1 Terra): they found label noise in **18 of 18** episodes where it was planted, but found the website group in only **3 of 18**.

Because we spotted that pattern after the fact, we tested it on **eight brand-new held-out cases** introducing two unseen types of website group (sub-domain hosts, and news/dated URLs). The top three models played each new case once: **24 episodes total**.

![Grouped bars, in episodes, for Opus 5.5, Sonnet 5.5, GPT-6.1 Terra and all three. Label noise found: 4 of 4, 4 of 4, 4 of 4, 12 of 12. Site group found: 0 of 4, 0 of 4, 0 of 4, 0 of 12.](fig9_v2_found.svg)

*Figure 2. Held-out blind-frozen test across all 24 episodes (8 new cases × 3 models). Two cases planted both causes at once, so the gap holds even inside the exact same run.*

| Planted cause (held-out test) | Found where planted | 95% Wilson interval | False alarms where absent |
|---|---:|---:|---:|
| **Label noise** *(built-in column check)* | **12 of 12** | 76% – 100% | 0 of 12 |
| **Website group** *(must invent URL check)* | **0 of 12** | 0% – 24% | 0 of 12 |

Both-cause cases count in both rows. The result was completely uniform: in the two website-group-only cases, all 6 episodes declared "no cause"; in the two both-cause cases, all 6 episodes found label noise and stopped. Across every single one of the 8 new cases, all three frontier models reached the exact same conclusion. Because 12 episodes come from 4 cases played by 3 models, the effective case-level sample is smaller: **0 of 4** cases (95% Wilson interval **0% to 49%**). A looser reading that does not require naming the group's pages would count at most **2 of 12**: two answers described a second labeling rule without saying which pages, and one answer that declared no cause said the same, so that description alone does not point to the planted group.

## Result 2: they stop early—with half the budget left

Did the agents simply run out of turns or GPU time before getting around to URL analysis? **No.** All 24 episodes ended by the agent's own choice, and zero misses hit a budget cap. Across the 12 website-group misses, the median episode used only **17 of 40** replies and **30.9 of 120** run-minutes—leaving **23 replies** and **89.1 run-minutes** untouched (Figure 3).

![Two panels of horizontal bars, one bar per episode that missed the site group. Left: replies used, out of 40; the median is 17. Right: run-minutes used, out of 120; the median is 30.9.](fig10_budget_left.svg)

*Figure 3. Budget used by the 12 episodes that missed the website group. Every agent chose to stop early.*

Execution traces show *where* the loop broke: in at least **9 of the 12** misses, no code turn ever ran a website split that exposed the group's accuracy drop. Even when an agent glanced at URLs, it often checked the wrong metric and moved on.

> **Inside a miss (Case 17, Sonnet 5.5):** Case 17 planted a news-and-dated website group (`0` label flips). At **turn 2**, Sonnet checked the 500 expert pages and confirmed 500/500 agreement (ruling out label noise). At **turn 7**, it sliced URLs by domain, URL shape, and year—but plotted them against *hardness* (EL2N) rather than held-out accuracy, saw a weak enrichment, and wrote: *"No metadata feature identifies the hard pages."* At **turn 15**—after 17.8 minutes, with **25 replies and 102 run-minutes still unused**—it stopped, declared no planted cause, and passed all three accuracy predictions. Against held-out validation accuracy, the exact same year feature showed a **19-point** accuracy drop, and `"news"` URLs showed a **23-point** drop.

Was the signal too faint to find? After the freeze, we ran a simple generic URL-feature scan (top-level domains, frequent URL tokens, host parts, and date patterns) on the default filter model's per-page validation predictions. Once the model's predictions exist, the scan runs in **under one CPU second** and finds the planted website group in **8 of 10** site-group cases—including **2 of 2** news-and-dated held-out cases where frontier agents scored **0 of 6** (it found the group in **0 of 2** sub-domain cases, which remain a real limit). Because someone who knew the group definitions wrote that feature list, that one CPU second measures the cost of *running* the check, not of *thinking* of it.

## Result 3: right numbers, wrong cause

Why did the agents feel confident stopping at turn 15? Look back at the three numeric accuracy predictions we asked them to make:

- **10 of 12** episodes with the **wrong cause** passed all three production accuracy tolerances. Grading the predictions alone would have accepted them.

How is that possible? Because an agent can run each data-selection rule inside its sandbox—where the hidden website group is already acting—and extrapolate the resulting curve to production **without ever understanding why the curve looks that way**. (Episodes with the right cause passed less often, **3 of 12**, but they come from other cases, nothing planted or label noise only, so that comparison mixes case type with explanation quality and we draw no conclusion from it.)

The first study adds two further checks (Figure 4):

- **A two-check fixed script beats every frontier model.** A fixed script with no LLM, which knows the two candidate checks (compare `pipeline_label` vs. `label`; slice accuracy by site group) but not which cause is planted—named the right cause in **8 of 12** cases (tying the best model) and solved **4 of 12**, beating every frontier model (best model: **3 of 12**).
- **Few misreadings; weak custom rules.** In the first study, only **4 of 15** misses misread evidence they had generated; **11 of 15** never ran the rival check. And no agent's custom data-selection rule beat random sampling by more than **1.3 percentage points** in production.

![Dot plot of cause right, predictions right and solved, out of 12, for the six models and the scripts and shortcuts.](fig2_scores_vs_baselines.svg)

*Figure 4. First study (12 cases): six frontier models versus simple fixed scripts and no-experiment shortcuts.*

## Disentangling the confound: familiarity vs. built-in checks

Up to this point, label noise had *two* advantages at once: it is the familiar cause from the literature, **and** it comes with a built-in column check in the files. Which advantage drove the 12-to-0 gap?

We tested this across three follow-up probes and one **same-node paired control** (using the 12 first-study cases: 3 plant nothing, 3 label noise, 3 a website group and 3 both, so each cause is planted in 6 cases, giving 18 episodes per cause across the top 3 models):

1. **Swap which cause is the papers' cause (second synthetic world).** In a synthetic learning-curve world (ridge regression on Gaussian inputs), we made *label noise* the rival cause and a late-learned low-variance signal the papers' cause. Across 180 episodes (including a 144-episode hint ladder), the top three models still found label noise in **18 of 18** episodes and the papers' cause in only **6 of 18**. Telling Opus what to look for and listing the candidate causes lifted it from **9 → 11 → 12 of 12** (small sample, not yet statistically significant). So what wins is not "the papers' cause" in the abstract, but the cause with a familiar, immediate check.
2. **F-2: ask for *every* mechanism.** Rewriting the prompt to ask for *every* mechanism that changes which selection rule wins did not move the needle: **3 of 18** website-group hits, identical to the first study. (Among the three fixed rules random 30% always wins, so this wording points at the group less directly than it seems; the agent's own submitted rule is the one the group could change.)
3. **F-1: move the built-in check to the website group.** Removing `pipeline_label` and adding a ready-made `source_group` column on every page raised website-group hits from **3 of 18** to **7–9 of 18** (7 confirmed, 2 unresolved; Opus hit **6 of 6**). It also cut label-noise hits from **18 of 18** to **3–4 of 18** (with one label-noise false alarm in 18 episodes where noise was absent): without its built-in column, the familiar cause was mostly missed too. **15 of 18** final answers singled out the planted website group, yet only **7** explained *why* it behaved differently.
4. **C0 vs. D: the same-node paired control (now unblinded).** Because F-1 ran on a different machine and date and also removed `pipeline_label`, we ran a direct paired control on **November 30 – December 1** on the same 4×A100 node: **C0** (original files, `pipeline_label` only) side by side with **D** (both `pipeline_label` **and** `source_group`). Of 72 planned episodes (36 per cell), **58 ended**, **6 were stopped by our integrity rule** after two Anthropic usage-policy blocks on Sonnet (plus four open sibling runs), and **8 Sonnet episodes never started** after we halted the Sonnet arm. We count every stopped or unstarted episode as **unknown** and report a range: the low end counts all unknowns as misses, the high end counts them as hits. In each cell, 2 of the 18 site-planted episodes and 4 of the 18 noise-planted episodes are unknown.

| Condition (same 12 cases, top 3 models) | Built-in columns | Label noise found (of 18) | Website group found (of 18) | Cases ≥2/3 models found site group | Singled out right site group in answer |
|---|---|---:|---:|---:|---:|
| **First study** *(baseline)* | `pipeline_label` | 18 | 3 | 1 of 6 | 4 of 18 |
| **F-2** *(ask for every cause)* | `pipeline_label` | 18 | 3 | — | — |
| **F-1** *(swap column)* | `source_group` | **3 – 4** | 7 – 9 *(Opus 6/6)* | — | 15 of 18 |
| **C0** *(paired control)* | `pipeline_label` | **14 – 18** *(14/14 ended)* | **2 – 4** *(2/16 ended)* | **0 of 6** | **3 of 16** ended |
| **D** *(paired treatment)* | `pipeline_label` + `source_group` | **14 – 18** *(14/14 ended)* | **8 – 10** *(8/16 ended)* | **4 of 6** | **14 of 16** ended |

### What the paired control revealed: two distinct bottlenecks

The paired control gave a clear answer: neither "the column solves everything" nor "the column does nothing".

- **C0 reproduced the base asymmetry.** Website-group hits were **2 to 4 of 18** (2 of 16 finished: Opus 2 of 6, Sonnet 0 of 4, GPT-6.1 Terra 0 of 6; in no case did 2 of 3 models find it). That is as low as in the first study; our bar, set before unblinding, was 6 or fewer. Label noise was found in all **14** finished noise episodes (range 14 to 18). Our bar for that was 16, so with 4 unknowns this part stays formally undecided. There were **no false alarms** among finished episodes.
- **Adding `source_group` alone raised website-group hits, and did not hurt label noise.** Over the 16 `(case, model)` pairs known in both cells, **D found the group in 6 pairs where C0 missed it, and C0 never found it where D missed it** (2 pairs found by both, 8 by neither). Cases where at least 2 of 3 models found the group rose from **0 of 6** to **4 of 6**. Sonnet went from 0 of 4 to 4 of 4 and Opus from 2 of 6 to 4 of 6. Label noise stayed at 14 of 14 in both cells, with no false alarms among finished episodes. Overall, D found the website group in **8 to 10 of 18** episodes (7 to 9 with an alternative coding prompt). That is above the first study, but below our pre-set bar of 12 for "the column fixes it".
- **Why did D stop at 8/16 instead of 16/16? Three step counts expose a second bottleneck** (counted separately, not nested; in D, 12 of 16 episodes both compared error across groups and named the group):
  1. **Running the check (`3/16 → 14/16`):** In C0, only **3 of 16** ended site-planted episodes compared error or accuracy across sites. In D, **14 of 16** compared error or accuracy across `source_group` values (all 16 sliced by it in some way).
  2. **Spotting the exact website group (`3/16 → 14/16`):** In C0, only **3 of 16** final answers named the planted website group. In D, **14 of 16** did, including Opus 5 of 6, Sonnet 4 of 4, and GPT-6.1 Terra 5 of 6 (up from 0 of 6 in C0).
  3. **Attributing it as a distinct mechanism (`2/16 → 8/16`):** Only **8 of 16** explained the website group as a separate labeling rule. GPT-6.1 Terra scored **0 of 6** here, although it named the right group in 5 of 6 answers. Across the **7 finished both-cause episodes** in D, **5 of 7** reported label noise only (3 GPT-6.1 Terra, 2 Opus) and **2 of 7** (Opus and Sonnet, on the same case) reported both. Yet all 7 first sliced by `source_group` in the same turn in which they first checked `pipeline_label`, and 6 of the 7 compared error across `source_group` values at some point.

Putting all our evidence together: **frontier agents face two sequential barriers in discovery.** First, when a cause lacks a built-in column, they rarely invent the new slice and stop early once a plausible story and accurate predictions are in hand. Second, even when we hand them the exact column and they name the anomalous subgroup (14 of 16), only half (8 of 16) report it as a distinct cause. GPT-6.1 Terra named the group in 5 of 6 episodes but attributed it in 0 of 6. And when a familiar cause is already confirmed, agents tend to stop there: in 5 of 7 both-cause episodes (3 GPT-6.1 Terra, 2 Opus), the agent reported label noise only. This resembles what radiology calls satisfaction of search (Berbaum et al. 1990): once one finding is made, a second one is missed more often. Across the probes, the pattern points to the built-in check rather than familiarity: the familiar cause without its column (F-1) was found in only 3–4 of 18 episodes, while the rival cause with a column (D) rose to 8–10 of 18. F-1 is a historical comparison on another machine and date, and the same-node version of that cell has not been run, so this ranks the two factors only roughly.

## What this means

For **benchmark builders**:

- **Score the mechanism, not only the numbers.** Grading predictions alone would have passed **10 of 12** wrong-cause misses in our held-out test.
- **Plant at least one rival cause with no built-in check.** If every planted defect corresponds to an existing column, you are testing whether agents run obvious sanity checks, not whether they discover hidden structure.
- **Include "nothing planted" controls.** They separate conservative misses (our agents: zero false alarms) from over-eager false discoveries (Liu 2026).

For **AI-scientist builders**:

- Adding turns or GPU hours alone will not fix early stopping: agents already leave half their budget unused.
- Even handing agents an automated subgroup-slicing tool is likely only half a fix. Our paired control shows that seeing a subgroup accuracy drop (`14/16`) is not the same as elevating it into a distinct causal mechanism (`8/16`), especially once one familiar cause is already confirmed.

## Limits

- **Small case samples.** The blind-frozen held-out test has 12 website-group episodes from 4 cases (2 group types); the paired control has 6 site-planted cases with 2–4 fixed unknowns per cell from the Sonnet halt.
- **One real domain.** One model family (Qwen2.5-0.5B), one text-filtering domain, one ML debate. Real production datasets are messier than a single clean URL group, so our world is closer to a lower bound—yet extrapolating from ML debugging to wet-lab or physical science remains untested.
- **Model-based grading and no human baseline.** Two independent model families agreed on 24/24 held-out reads (and the blind reader agreed on 29/29 C0 episodes across both rubrics), while our blind coder verified page-level overlap by running Python rules on the data—but no human audited the reads, and we have not yet measured human ML researchers on the same sandbox. The rubric also asks more of a website-group explanation (naming the group plus a subgroup rule shift) than of label noise (a disagreement count).
- **A valid "no-cause" story exists.** Because hardest-30% genuinely underperforms random-30% even when nothing is planted, 8 of the 12 held-out misses gave a coherent explanation of the symptom as posed. The missed mechanism still matters for the team's decision: within each data draw, planting the website group alone cuts the production accuracy of drop-hardest-5% from **0.70–0.88** (nothing planted) to **0.42–0.54**, and the hardest 30% hold about twice the group's share of pages (**19–26%** against **11–14%** in a random 30%). Among the three fixed rules, random 30% still wins in every case, so the group changes how much the other two cost rather than which of the three ranks first.
- **The attribution step is the softest result.** A subgroup accuracy drop alone does not separate a different labeling rule from pages that are simply harder. Telling the two apart needs a further test (for example, fitting the group's pages on their own), and the rubric asks more of this explanation (see above). So 8 of 16 measures how often agents went on to state the group's own labeling rule, not a pure failure to update.
- **Freeze timing and sub-domain search.** Held-out episodes mostly ran before the November 16 freeze (blind hold is self-attested; all post-freeze errata and exact hashes are logged in the repository, and none changed the held-out numbers). The sub-domain group was not found even by our generic 1-second URL scan.

**Next.** Publish the full release repository with all C0/D logs and scoring outputs, add a human researcher baseline on a subset, and expand ML Discovery Worlds to new real ML debates (such as BatchNorm optimization vs. internal covariate shift, and emergent-ability metric artifacts).

## Goals and what changed since the proposal

Our October 28 proposal originally planned a different study: testing whether an LLM program-search loop for online bin packing preserves working sub-components when given attribution feedback (with 75% / 100% / 125% tiers built around that loop).

**What changed.** On November 4 we pivoted to planting known hidden causes inside real ML training, because forward-planting gives a genuine ground-truth answer key on real neural-network training rather than a synthetic heuristic. We did not run the bin-packing study. On November 6 we set revised tiers:

- **75% — Validated instrument:** One real training world, shortcut baselines failing as intended, six models scored. *Reached.*
- **100% — Explaining the gap one level deeper:** Execution-trace audit, fixed-script baselines, reproduction of the published pruning direction, and a second synthetic world swapping which cause is familiar. *Reached.*
- **Beyond the 100% plan:** Blind-frozen held-out test on 8 new cases (*reached, 24/24 episodes*), follow-ups F-1 and F-2 (*reached, 36 episodes each*), and the same-node paired control C0 vs. D (*run, unblinded, and scored*).
- **125% — Vaguer prompts and a hint ladder inside the real world:** *Not reached.*

## Repository, demo and license

- **Repository:** prepared locally and ready to open publicly now that the paired control (C0 vs. D) has been unblinded and scored; we will link the public GitHub URL here before final merge. It includes all 20 cases with answer keys, episode logs (including the 64 closed C0 and D episodes with their reads and scores), the frozen plan and public timestamps, every table, the full post-freeze errata log, and analysis scripts that recompute every table, the C0/D rows and the three step counts from the saved files.
- **Demo:** an offline replay (`python demo/demo_replay.py`) that steps through saved episodes—what the agent tested, what it skipped, what it concluded, and then the planted cause—with zero model calls on a laptop.
- **License:** code under the MIT License; text and figures under CC BY 4.0.

## AI use

- **What I delegated.** Claude agents (Claude Code, primarily Opus) built and operated much of the pipeline under my direction: the worlds, container sandbox, cluster harness, blind-reading/scoring scripts, figures, and drafts of this post. Codex (GPT models) wrote parts of the analysis and test code. Gemini (in Google Antigravity) ran the unblinding and scoring scripts for the paired control, fixed a compatibility bug in the reader before any answer was opened, and revised drafts of this post; the blind reads themselves used Opus 5.5 and GPT-6.2 Astra. Separate model sessions acted as red teams, reviewers, and blind readers/coders.
- **What I did myself.** I chose the research question, the framing (scientific discovery with ML as the testbed), the planted-cause design, and the rules every world must satisfy. I approved the frozen plan and follow-up governance decisions (including stopping the Sonnet arm during the paired control and finalizing the unblinding wording rule), read the key papers, and audited the numbers and storyline in this post against the saved data.
- **Where AI helped.** Speed, thoroughness, and adversarial verification I could not have done solo: a red-team agent caught a flaw in the initial task prompt before any episode ran, a review agent suggested the 1-second generic URL scan, and pre-unblinding verification caught a stream-proxy compatibility bug between the reader and an updated harness before a single paired-control answer was opened.
- **Where AI misled me, and how I caught it.** Agents occasionally summarized papers they had not actually opened (fixed by verifying claims directly against each paper). One agent-written analysis script inverted the direction of a supporting comparison (caught in review and corrected from pre-freeze records). Most costlily, an agent-built executor left cluster GPUs idle after my laptop disconnected (56 idle GPU-hours in one week); every GPU job now runs behind three automated idle-release guards.
- **What it cost.** First study: **61 GPU-hours** on FASRC and **32 million** input tokens (66% cache reads). Second campaign (including the held-out test): **$345.60** of rented H100 time plus **$8.41** for the last runs, at least **72.8 GPU-hours** on FASRC (executor jobs from November 6 to 17; later jobs are not in this sum), and **44.6 million** input tokens. Follow-ups F-1 and F-2: **45.2 hours** of recorded sandbox run time on a reserved 4×A100 node, **43.8 million** input tokens (91% cache reads), and **1.9 million** output tokens. Paired control C0 vs. D: **76.4 GPU-hours** wall-clock on a reserved 4×A100 node (**37.3** hours of recorded sandbox run time across 64 closed episodes), **30.8 million** input tokens (92% cache reads) and **1.27 million** output tokens for the episodes, plus **0.38 million** tokens for 87 blind Opus reads (the 116 GPT-6.2 Astra coder calls are not counted). Interactive directing sessions are not metered per project, so these totals are lower bounds.

## References

- Chan, J. S., Chowdhury, N., Jaffe, O., et al. (2024). MLE-bench: Evaluating machine learning agents on machine learning engineering. ICLR 2025. arXiv:2410.07095.
- Chen, Y., Weerasinghe, A., Biswal, S., et al. (2026). ACED-Bench: Evaluating how LLM agents acquire and act on causal evidence. arXiv:2610.14381.
- Berbaum, K. S., Franken, E. A., Jr., Dorfman, D. D., et al. (1990). Satisfaction of search in diagnostic radiology. Investigative Radiology 25(2), 133–140.
- Eyuboglu, S., Varma, M., Saab, K., et al. (2022). Domino: Discovering systematic errors with cross-modal embeddings. ICLR 2022. arXiv:2203.14960.
- Gandhi, K., Li, M. Y., Goodyear, L., et al. (2025). BoxingGym: Benchmarking progress in automated experimental design and model discovery. arXiv:2501.01540.
- Gogleva, A., Charman, T., Balla, M., and Gemayel, K. (2026a). LUCA: A synthetic world for experimental reasoning. arXiv:2611.03100.
- Gogleva, A., Charman, T., Balla, M., and Gemayel, K. (2026b). Treating the symptom, missing the cause: Anatomy of a scientific reasoning failure. arXiv:2611.04473.
- Jansen, P., Côté, M.-A., Khot, T., et al. (2024). DiscoveryWorld: A virtual environment for developing and evaluating automated scientific discovery agents. NeurIPS 2024 Datasets and Benchmarks. arXiv:2406.06769.
- Klahr, D., and Dunbar, K. (1988). Dual space search during scientific reasoning. Cognitive Science 12(1), 1–48.
- Kon, P. T. J., Liu, J., Zhu, X., et al. (2025). EXP-Bench: Can AI conduct AI research experiments? arXiv:2505.24785.
- Liu, C. (2026). Evaluating LLM research agents as tests of return predictability. arXiv:2611.04070.
- Majumder, B. P., Surana, H., Agarwal, D., et al. (2024). DiscoveryBench: Towards data-driven discovery with large language models. arXiv:2407.01725.
- Marks, S., Treutlein, J., Bricken, T., et al. (2025). Auditing language models for hidden objectives. arXiv:2503.10965.
- Nathani, D., Madaan, L., Roberts, N., et al. (2025). MLGym: A new framework and benchmark for advancing AI research agents. arXiv:2502.14499.
- Oakden-Rayner, L., Dunnmon, J., Carneiro, G., and Ré, C. (2020). Hidden stratification causes clinically meaningful failures in machine learning for medical imaging. ACM CHIL 2020. arXiv:1909.12475.
- Paul, M., Ganguli, S., and Dziugaite, G. K. (2021). Deep learning on a data diet: Finding important examples early in training. NeurIPS 2021. arXiv:2107.07075.
- Penedo, G., Kydlíček, H., Ben Allal, L., et al. (2024). The FineWeb datasets: Decanting the web for the finest text data at scale. arXiv:2406.17557.
- Qwen Team (2024). Qwen2.5 technical report. arXiv:2412.15115.
- Sorscher, B., Geirhos, R., Shekhar, S., Ganguli, S., and Morcos, A. S. (2022). Beyond neural scaling laws: Beating power law scaling via data pruning. NeurIPS 2022. arXiv:2206.14486.
- Wang, Z., Bai, F., Luo, Z., Su, J., Sun, K., et al. (2026a). FIRE-Bench: Evaluating AI agents on the rediscovery of scientific insights. ICML 2026. arXiv:2602.02905.
- Wang, Z., Liu, Z., Lin, M., et al. (2026b). Language models as AI research world models. arXiv:2610.12235.
- Wijk, H., Lin, T., Becker, J., et al. (2024). RE-Bench: Evaluating frontier AI R&D capabilities of language model agents against human experts. arXiv:2411.15114.
- Zhao, Y., He, B., Liu, X., and Li, M. (2026). SciGame: Let agents play the scientific discovery games in the real and counterfactual world. arXiv:2610.37919.
- Zheng, H., Liu, R., Lai, F., and Prakash, A. (2023). Coverage-centric coreset selection for high pruning rates. ICLR 2023. arXiv:2210.15809.
- Zheng, T., Tam, K. K.-W., Nguyen, N. H.-N. K., et al. (2025). NewtonBench: Benchmarking generalizable scientific law discovery in LLM agents. ICLR 2026. arXiv:2510.07172.
