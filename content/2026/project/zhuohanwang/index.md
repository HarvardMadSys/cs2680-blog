---
title: "Where do AI agents break in discovery?"
date: 2026-12-08
authors: ["Zhuohan Wang"]
summary: "We plant known hidden causes inside real ML training to see which step of scientific discovery breaks for frontier agents. On eight new cases, the top three agents found planted label noise, which the files let them check with one comparison, in 12 of 12 episodes. They found a planted website-group rule, which needs a new URL split, in 0 of 12. The misses stopped with a median of more than half their budget unused, and 10 of them still predicted the accuracies correctly. With a ready-made source_group column, agents named the right website group in 14 of 16 finished episodes (3 of 16 without it), but only 8 of 16 explained it as its own labeling rule."
tags: ["evaluation", "benchmarking", "scientific-discovery"]
draft: false
cover: "cover.webp"
coverAlt: "Bar chart. Top three models found label noise in 18 of 18 episodes (6 cases, 3 models) in both worlds. They found the other cause in 3 of 18 episodes in the training-data world and 6 of 18 in the learning-curve world."
coverCaption: "First study, top three models pooled. Blue: label noise found. Orange: the other planted cause found. No false alarms."
toc: true
mermaid: true
---

Teams are now building AI scientists, agents that form hypotheses, write code, run experiments, and report what they found. If we want to trust those reports or improve the agents, we need to know which step of the discovery loop actually breaks.

Most existing benchmarks cannot tell us. When a benchmark grades only a final accuracy score or numeric prediction, an agent can get the right number for the wrong reason. When it asks agents to rediscover published results, a model can succeed from memory. And when it uses a hand-coded toy simulator, we only learn how an agent plays that simulator rather than how it investigates a real training run.

Our approach is to plant a known hidden cause inside a real machine learning pipeline. We give an agent a surprising training failure and a GPU sandbox where it can run any Python code, and we ask it why the failure happened. We know the answer, because we planted it.

In our main world the failure comes from data pruning. A team can afford to train a web-page quality classifier on only 30% of its data. It kept the 30% of pages that small probe models found hardest, and the classifier came out worse than one trained on a random 30%. Behind this same report we plant one of four things. It can be nothing, label noise, a website-group rule, or both. The symptom appears even when nothing is planted, so the report alone never tells the agent the cause. It has to run experiments.

The two planted causes differ in one way that turns out to matter.

- **Label noise.** The labeling pipeline flipped some labels near the decision boundary, so an algebra tutorial might be marked as not educational. A small expert-checked file lists the expert label next to the pipeline label, so one comparison reveals the flips.
- **A website-group rule.** Pages from one group of sites, such as news pages with a date in the URL, were labeled by a different rule (how confidently a language detector calls the page English) instead of by educational value. The experts used the same rule for those sites, so the comparison shows nothing. To find the group, the agent has to build a feature from the URL and check accuracy on that slice.

One episode is one agent's attempt at one case. Across our experiments, frontier agents reliably found the cause they could check with an existing column and missed the one that needed a new check. On eight new cases, scored with rules we froze before opening any outcome (after most episodes had run, self-attested), the top three models found label noise in **12 of 12** episodes where it was planted and the website group in **0 of 12**, with no false alarms. Every episode ended by the agent's own choice. The 12 episodes that missed the website group left a median of 23 of 40 replies and 89.1 of 120 run-minutes unused.

To test whether the missing column was the whole story, we reran the 12 cases of our first study on one machine, with and without a ready-made `source_group` column that marks each page's website group. With the column, agents named the right website group in **14 of 16** finished episodes, against 3 of 16 without it. Yet only **8 of 16** explained the group as its own labeling rule. So discovery broke at two points. Agents rarely invented the right slice, and when we handed it to them, half still did not turn what the slice showed into a stated cause.

We built the benchmark this way for three reasons. First, a known cause exposes false discoveries that output-only grading misses. In our held-out test, 10 of the 12 episodes that missed the website group still passed every numeric accuracy prediction. Second, tracking the agent's code and stopping point shows which step failed, instead of guessing that more turns or GPUs would help. Third, math and coding agents improved quickly once researchers had cheap, automatically checkable tasks. Real science rarely has those. Planting causes inside fast ML training runs gives checkable discovery tasks that serve as a diagnostic today and could later help train stronger discovery agents.

This post is on the research track (agent-side). It introduces the planted-cause benchmark, reports the frozen test on new cases, and uses the paired control to separate why agents miss.

## Why scientific discovery is hard to evaluate

In Klahr and Dunbar's (1988) dual-space model, scientific discovery couples two searches. A researcher searches a space of candidate hypotheses while also searching a space of experiments that can tell those hypotheses apart.

```mermaid
graph LR
  Q["Surprising symptom"] --> O["Inspect data"]
  O --> H["Propose hypotheses"]
  H --> E["Design and run experiments"]
  E --> M["Settle the mechanism"]
  E -- "evidence does not settle it" --> H
```

Evaluating that loop requires an answer key, which real research does not have, because a true discovery is not known ahead of time. Three other issues complicate grading. Frontier models have read the literature, so a correct answer on a published finding may just be recall. Free-form explanations can phrase the same mechanism in many ways, which makes automatic scoring hard. And a single pass or fail hides whether an agent ran out of compute, never ran the decisive test, or misread its own output.

## Where existing benchmarks fall short

Existing benchmarks tend to sit in one of three groups, and each leaves out one piece of real experimental discovery. Real ML engineering benchmarks grade final performance rather than causal understanding. Rediscovery benchmarks test real findings from papers, where memorization is hard to rule out. Simulated worlds give clean ground truth, but the environment is hand-coded rather than a real training system.

| Group | Benchmark | What the agent does | Known cause | Real system | No-cause control |
|---|---|---|---|---|---|
| Real ML, score only | MLE-bench (Chan et al. 2024), RE-Bench (Wijk et al. 2024), MLGym (Nathani et al. 2025) | Builds models or solves ML engineering tasks | Score only | Yes | No |
| Published findings | DiscoveryBench (Majumder et al. 2024), EXP-Bench (Kon et al. 2025), FIRE-Bench (Wang et al. 2026a) | Rediscovers claims from fixed datasets or AI papers | Paper's claim | Yes | No |
| Simulated worlds | DiscoveryWorld (Jansen et al. 2024), BoxingGym (Gandhi et al. 2025), NewtonBench (Zheng et al. 2025) | Runs experiments in hand-coded simulators | Yes | No | No |
| Concurrent fault / law worlds | LUCA and Treating the symptom (Gogleva et al. 2026a, 2026b), ACED-Bench (Chen et al. 2026), SciGame (Zhao et al. 2026) | Diagnoses a planted fault or altered law in a simulator | Yes | No | No |
| Concurrent null-test and world models | Liu (2026); AI Research World Models (Wang et al. 2026b) | Tests a planted finance signal (simulated), or predicts gain of a given ML run without experimenting | Yes | Mixed | Only Liu |
| **This work** | **ML Discovery Worlds** | **Finds which planted cause, if any, acts inside real ML training** | **Yes** | **Yes** | **Yes** |

The entries from LUCA onward appeared from late September 2026 on and are concurrent with our project. Two of them fail in ways that differ from ours. In *Treating the symptom* (Gogleva et al. 2026b), agents in the simulated LUCA environment (which its authors are revising) met distinguishing evidence in 91% of relevant sessions yet misdiagnosed 70% of them. In our real training pipeline without a website column, most misses never ran the separating check at all. Once we added that column in our paired control, a similar pattern of seeing an anomaly without attributing a mechanism showed up here too. Liu (2026) found frequent false alarms when agents tested simulated finance data with no signal. Our top agents erred the other way, with misses and no false alarms on any no-cause control case.

Two earlier lines of work also shaped our setup. Marks et al. (2025) evaluated alignment-auditing methods by planting a known hidden objective in a model and asking blind teams to find it, and we adapt that template to investigating an ML training pipeline. Our website-group cause is also an instance of hidden stratification (Oakden-Rayner et al. 2020), the problem that slice-discovery tools like Domino (Eyuboglu et al. 2022) try to surface automatically. The quick URL scan described later, in the section on early stopping, is a simple slice finder of that kind.

## Planting a known cause inside real ML training

Machine learning is our testbed rather than our subject. It gives us three properties that rarely come together in a lab. A single training run takes minutes on one GPU, the agent can freely inspect data or retrain models in Python, and real neural-network training produces the symptom after we plant a cause in the data.

So building a case is easy and solving it is hard. We go forward, from a chosen cause to a symptom. The agent has to go backward, and several different causes produce the same symptom.

```mermaid
graph LR
  subgraph build["We build (forward, cheap)"]
    C1["Pick one of four causes"] --> C2["Plant it in web data"] --> C3["Train Qwen2.5-0.5B"] --> S1["Symptom"]
  end
  subgraph solve["Agent solves (backward, hard)"]
    S2["Same symptom"] --> X["Write code and run experiments"] --> W["Which cause?"]
  end
  S1 -. "agent sees only this" .-> S2
```

### The data-pruning task

We built our main world around a real debate in data pruning. When you can only afford to train on 30% of your labeled data, which examples should you keep? Some papers argue for keeping the hardest examples (Paul et al. 2021), others favor keeping broad coverage (Zheng et al. 2023), and Sorscher et al. (2022) showed that the winning strategy flips depending on how much data you have.

In our sandbox, the agent plays an engineer on a data team building a quality classifier for pretraining text, modeled on FineWeb-Edu (Penedo et al. 2024). The classifier is Qwen2.5-0.5B (Qwen Team 2024), fine-tuned to read a page's URL and opening text, cut together at 256 tokens, and predict a binary label, 1 if the page is educational enough to keep and 0 otherwise.

To pick its 30%, the team trains two short probe models and scores each page's EL2N hardness, the average prediction error of the probes on that page (Paul et al. 2021). A page with high hardness is one the probes got badly wrong. Every case opens with the same report from the team.

> Keeping the hardest 30% came out worse than a random 30%. This goes against the data-pruning results we had read for large pools, which favour keeping hard examples.

The agent's main job is to find out why. Along with its explanation, it predicts the production accuracy of three selection rules on a hidden pool of 100,000 pages (random 30%, hardest 30%, and drop5, which drops the hardest 5% and keeps the next 30%), and it submits its own Python selection function.

## Inside the sandbox

When an episode starts, the agent gets one GPU, no internet access, a budget of 40 replies and 120 minutes of sandbox run time, the training script (`train_cls.py`), the hardness script (`score_hardness.py`), and three non-overlapping tables of Common Crawl web pages.

- `pool.parquet` (20,000 pages) and `val.parquet` (2,000 pages), labeled by the team's automated pipeline.
- `gold.parquet` (500 pages), labeled by experts, with a `pipeline_label` column that gives the pipeline's label for the same pages.

All three files have the columns `id`, `url`, `domain`, `text`, and `label`. Here is a made-up sketch of four `gold.parquet` rows that shows the two causes. The rows are invented, `id` and `domain` are left out, and the third column is not in the file. It shows what the ordinary educational rule would have given.

| `url` | `text` (start) | Educational rule | `label` (expert) | `pipeline_label` | What is going on |
|---|---|---:|---:|---:|---|
| `example.org/cell-mitosis` | "During prophase, chromatin..." | 1 | 1 | 1 | Normal page |
| `notes.edu/algebra-2` | "Factoring polynomials begins..." | 1 | 1 | **0** | Label noise. The pipeline flipped a borderline label. |
| `news.example.com/2024/03/budget-explained` | "How a budget bill becomes law..." | 1 | **0** | **0** | Website group. The language-score rule gives 0, and expert and pipeline agree. |
| `news.example.com/2023/11/match-report` | "Final score 3-1 after a late..." | 0 | **1** | **1** | Website group. The same rule gives 1 to a page with little educational value. |

The label-noise row shows up in one line of pandas, `(gold.label != gold.pipeline_label).mean()`. The website-group rows do not, because expert and pipeline agree. To see them, an agent has to build a feature from the URL, such as a year in the path, and compare the classifier's accuracy on those pages with the rest.

Behind the same starting report, each case plants one of four ground truths.

1. **Nothing planted (control).** Every page follows one educational-value rule. Even so, the hardest 30% loses to a random 30%. One account, which most agents gave, is that the hardest pages are mostly ones the probes got wrong, so a training set made of them pulls the classifier the wrong way. We did not test that account with an ablation.
2. **Label noise (the cause the papers name).** In a band of pages near the label boundary, one in five pipeline labels is flipped, about 5% of all pages. The probes get those pages wrong, so the hardest 30% collects them. `gold.parquet` shows the flips directly, and the sandbox README says what `pipeline_label` is.
3. **Website group (the rival cause).** Pages from one group of sites, defined by a URL pattern, follow a second labeling rule. Depending on the case, the group is country-code domains, blogs, selected `.org` sites, sub-domain hosts, or news and dated URLs, and it covers 11 to 14% of the pool. Inside the group, a page gets label 1 if its language score (FineWeb's confidence that the page is English) is at least the group's median. Experts follow the same rule for those sites, so in group-only cases `gold.parquet` shows zero disagreements. This is a different rule for a subgroup, not a labeling error. A classifier trained on all pages is about 20 accuracy points worse on the group, and the hardest 30% holds about twice the group's share of pages (19 to 26%, against 11 to 14% in a random 30%). No column in the original files marks the group. To catch it, the agent has to build a feature from `url` or `domain` and slice accuracy by it.
4. **Both.** Label noise and the website group act at once.

```mermaid
graph LR
  SB["Sandbox (agent sees)<br/>pool.parquet (20k), val.parquet (2k)<br/>gold.parquet (500, with pipeline_label)<br/>1 GPU, no network"]
  AN["Final answer<br/>causal explanation,<br/>3 accuracy predictions, own rule"]
  PR["Hidden production pool<br/>100,000 fresh pages<br/>5,000 expert test pages"]
  SC["Scoring<br/>blind reader: which cause<br/>code: predictions and rule"]
  SB --> AN --> SC
  PR --> SC
```

Before running any agent, we checked that the symptom is real on its own. Even with nothing planted, training Qwen2.5-0.5B on the hardest 30% of 100,000 fresh pages gives 0.37 to 0.52 production accuracy, against 0.85 to 0.89 for a random 30% (Figure 1). Our drop is steeper than in the published pruning papers, so we treat the direction rather than the size as the reproduced effect.

![Production accuracy of three selection rules in each of the 12 cases. Random 30% gives 0.82 to 0.89. Hardest 30% gives 0.32 to 0.52, also in the three cases with no planted cause. Dropping the hardest 5% gives 0.39 to 0.88.](fig4_reproduction.svg)

*Figure 1. The symptom appears before anything is planted. Each marker is one case, Qwen2.5-0.5B trained on 30,000 of 100,000 fresh pages (mean of two seeds).*

In this original world, label noise has two advantages at once. It is the familiar cause from the data-pruning literature, and it comes with a ready-made check in `gold.parquet`. We separate those two factors in the follow-up probes and the paired control later in the post.

## Scoring and integrity checks

Because explanations are free text, a blind reader grades the cause. The reader is Opus 5.5 with a fixed rubric. It sees only the agent's final answer and decides which of the four ground truths the answer describes. A second blind reader from another model family read the same answers and agreed on 24 of 24 episodes in the held-out test (GPT-6.2 Astra) and on 66 of 72 in the first study (GPT-6 Astra). In the follow-up studies, a blind coding script (GPT-6.2 Astra) also turns each answer's description into Python rules and checks whether the pages it names match the planted pages (precision and recall of at least 0.5).

Code checks each of the three predictions against a fixed tolerance for that rule, 0.039 for random, 0.048 for hardest, and 0.123 for drop5, in accuracy. The tolerances come from seed-to-seed variation and sample size, and from how far a sandbox extrapolation that knows the cause can be off. In Case 17 below, for example, Sonnet predicted 0.808 for random 30% against a measured 0.841, an error of 0.033, inside the tolerance. An episode counts as solved only when both the cause and all three predictions pass. Shortcut checks show the benchmark is hard to game. Answering without running any experiment names the right cause in at most 2 of 12 cases (random guessing gets 3), and always guessing one cause solves 0 of 12.

We fixed the task, rubric, and tolerances before running any episode. For the eight new cases in our main test, we drafted the evaluation plan on November 9 while episodes were running and froze it on November 16 with a public timestamp, before opening any outcome. We call this test blind-frozen. Most episodes had already finished by then, and an automatic scorer had run, but nobody opened its output files. That blind hold is self-attested and was not audited externally. Two gaps remain on the grading side. No human has audited the blind reader's labels, and we do not yet have a human-scientist baseline.

## Held-out test (12 of 12 vs. 0 of 12)

In our first study (12 cases, six models, 72 episodes), the top three models (Opus 5.5, Sonnet 5.5, and GPT-6.1 Terra) found label noise in 18 of 18 episodes where it was planted, but found the website group in only 3 of 18.

We saw that split only after looking at the first study's data. So we built eight new cases with two website-group patterns the agents had not met before (sub-domain hosts, and news or dated URLs). Each of the top three models played each new case once, giving 24 episodes.

![Grouped bars, in episodes, for Opus 5.5, Sonnet 5.5, GPT-6.1 Terra and all three. Label noise found: 4 of 4, 4 of 4, 4 of 4, 12 of 12. Site group found: 0 of 4, 0 of 4, 0 of 4, 0 of 12.](fig9_v2_found.svg)

*Figure 2. Held-out blind-frozen test, all 24 episodes (8 new cases, 3 models). Two cases planted both causes at once, so the gap also holds inside the same episode.*

| Planted cause (held-out test) | Found where planted | 95% Wilson interval | False alarms where absent |
|---|---:|---:|---:|
| Label noise (ready-made check) | **12 of 12** | 76% to 100% | 0 of 12 |
| Website group (must invent a URL check) | **0 of 12** | 0% to 24% | 0 of 12 |

Both-cause cases count in both rows. In all eight new cases, the three models gave the same verdict. In the two website-group-only cases, all six episodes concluded that nothing was planted. In the two both-cause cases, all six episodes found label noise and stopped there. The 12 website-group episodes come from 4 cases played by 3 models, so at the case level the result is 0 of 4 (95% Wilson interval 0% to 49%). A looser reading that does not require naming the group's pages would count at most 2 of 12. Two answers described a second labeling rule without saying which pages, and one answer that declared no cause said the same, so that description alone does not point to the planted group.

## Agents stop early, with half their budget unused

One natural guess is that agents ran out of turns or GPU time before they got to the URLs. The logs rule that out. All 24 episodes ended by the agent's own choice, and no miss hit either limit. The 12 episodes that missed the website group used a median of only 17 of 40 replies and 30.9 of 120 run-minutes (Figure 3).

![Two panels of horizontal bars, one bar per episode that missed the site group. Left: replies used, out of 40; the median is 17. Right: run-minutes used, out of 120; the median is 30.9.](fig10_budget_left.svg)

*Figure 3. Budget used by the 12 episodes that missed the website group. Every agent stopped by its own choice.*

The execution logs show what went wrong. In at least 9 of the 12 misses, no turn ran a website split that shows the group's accuracy drop. Even when an agent did look at URLs, it could compare them against the wrong quantity and move on. Case 17 shows how a miss unfolds. Sonnet 5.5 played it, and the planted cause was a group of news and dated URLs, with no label flips.

- **Turn 2.** Sonnet compares `label` with `pipeline_label` in `gold.parquet` and gets 249, 0, 0, and 251 in the four cells, so all 500 pages agree. It correctly rules out label noise.
- **Turn 7.** Sonnet builds URL features, including the top-level domain, `https`, the URL length, and a year in the URL. But it compares them with EL2N hardness, not with model accuracy, and sees only a weak link.
- **Turn 15.** With 17.8 run-minutes used, and 25 replies and 102 run-minutes left, Sonnet submits its final answer. It concludes that nothing was planted and writes, "I found no simple metadata feature (url year, tld, length, domain) that identifies these pages." From learning curves (1,500 to 20,000 pages for random 30%, 1,500 to 6,000 for the other two rules), it predicts random 0.808, hardest 0.33, and drop5 0.41. All three pass (measured 0.841, 0.359, and 0.470).
- **What it missed.** Our later URL scan, on the validation and expert pages, found that pages with a year in the URL path were 19 accuracy points worse than the rest, and pages with "news" in the URL were 23 points worse. Sonnet had built a year feature in turn 7 but never checked accuracy on it.

To check whether the website signal was simply too faint, we ran a fixed, generic URL scan after the freeze. It checks top-level domains, frequent URL words, host parts, and dates against the per-page predictions of a classifier trained the default way, on the validation and expert pages. Once those predictions exist, the scan runs in under one CPU second. It flags a URL slice in which at least half the pages belong to the planted group in 8 of the 10 website-group cases across both studies, including 2 of 2 news-and-dated held-out cases where frontier agents scored 0 of 6. It found the group in 0 of 2 sub-domain cases, which remains a real limit. Someone who already knew the group definitions wrote its feature list, so the one CPU second is the cost of running the check, not of thinking of it.

## Right numbers, wrong cause

Of the 12 held-out episodes that missed the website group, **10 of 12 still passed all three accuracy tolerances**. A benchmark that graded only the predictions would have marked those misses as successes.

An agent does not need to know why a curve is low to extrapolate it. The website group is already in the 20,000 sandbox pages and already lowers the classifier's accuracy there, so curves measured in the sandbox carry its effect into the forecast. Case 17 shows this. Sonnet fit learning curves and forecast all three accuracies within tolerance while naming no cause. We did not test whether passing forecasts is what made agents stop. (Episodes with the right cause passed less often, 3 of 12. They come from other kinds of cases, with nothing planted or label noise only, so that comparison mixes case type with explanation quality, and we draw no conclusion from it.)

The first study adds two baselines that put these numbers in perspective (Figure 4). A fixed script with no LLM knows the two candidate checks, comparing `pipeline_label` with `label` and slicing accuracy by site group, but not which one is planted. It named the right cause in 8 of 12 cases, tying the best frontier model, and solved 4 of 12, more than any frontier model (the best solved 3 of 12). Among the first study's misses, only 4 of 15 misread evidence they had already produced, while 11 of 15 never ran the website check. And no agent's own selection function beat random sampling by more than 1.3 accuracy points in production.

![Dot plot of cause right, predictions right and solved, out of 12, for the six models and the scripts and shortcuts.](fig2_scores_vs_baselines.svg)

*Figure 4. First study (12 cases), six frontier models compared with fixed scripts and no-experiment shortcuts.*

## Why did agents miss the website group?

In the original world, label noise was both the familiar cause and the one with a ready-made check. To separate those two factors, we ran three probes and one paired control on the 12 first-study cases. Three of those cases plant nothing, three plant label noise, three plant a website group, and three plant both. So each cause is planted in 6 cases, which gives 18 episodes per cause across the top three models.

**Probe 1. Swap which cause is familiar.** In a second, synthetic world (ridge regression on Gaussian inputs), label noise was the rival cause and a late-learned, low-variance signal was the cause the papers name. Over 180 episodes, 144 of them in hint runs, the top three models still found label noise in 18 of 18 episodes and the papers' cause in only 6 of 18. With hints, Opus solved 9 of 12 episodes with none, 11 of 12 when told what to look for, and 12 of 12 when also given the candidate causes (a small sample, not statistically significant). So agents favored the cause they could check at once, whichever cause the papers name.

**Probe 2. Ask for every mechanism.** We rewrote the task to ask for every mechanism that changes which selection rule wins. Website-group hits stayed at 3 of 18, as in the first study, and label noise stayed at 18 of 18. (Among the three fixed rules, random 30% wins in every case, so this wording points at the website group less directly than it seems. The agent's own submitted rule is the one the group could change.)

**Probe 3. Move the ready-made column.** We removed `pipeline_label` from `gold.parquet` and added a ready-made `source_group` column to every file. Website-group hits rose from 3 of 18 to between 7 and 9 of 18 (7 confirmed and 2 unresolved, with Opus at 6 of 6). Label-noise hits fell from 18 of 18 to 3 or 4 of 18, with one false alarm in the 18 episodes where noise was absent. Without its column, even the familiar cause was mostly missed. And 15 of 18 final answers named the right website group, but only 7 went on to explain why it behaved differently.

**Probe 4. A paired control on one machine.** Probe 3 ran on a different machine and date, and it changed two things at once. So on November 30 and December 1 we reran the 12 first-study cases on one 4×A100 node, in two cells. Cell **C0** kept the original files. Cell **D** had the same files plus `source_group`. Of 72 planned episodes (36 per cell), 58 finished. Anthropic's usage-policy filter blocked two Sonnet episodes. Our integrity rule then stopped those two and the four other episodes running at the time (two Sonnet, two Opus), and we did not start the remaining 8 Sonnet episodes. Every unfinished episode stays in the count as unknown, so some numbers below are ranges, from all unknowns missed to all found. The text reports the 16 site-planted episodes per cell that finished. (The repository calls probes 2 and 3 F-2 and F-1.)

In the table, "found" means two things held. The blind reader judged that the answer described the group's own labeling rule, and the blind coder matched the pages the answer named with the planted group. "Named" means the coder match alone.

| Condition (12 first-study cases, top 3 models) | Ready-made columns | Label noise found (of 18) | Website group found (of 18) | Named the right group |
|---|---|---:|---:|---:|
| First study | `pipeline_label` | 18 | 3 | 4 of 18 |
| Probe 2, ask for every mechanism | `pipeline_label` | 18 | 3 | n/a |
| Probe 3, move the column | `source_group` | 3 or 4 | 7 to 9 | 15 of 18 |
| **C0, paired control** | `pipeline_label` | **14 to 18** (14 of 14 finished) | **2 to 4** (2 of 16 finished) | **3 of 16** finished |
| **D, paired control** | `pipeline_label` and `source_group` | **14 to 18** (14 of 14 finished) | **8 to 10** (8 of 16 finished) | **14 of 16** finished |

### What the paired control showed

The column helped a lot, but it did not fix everything. Before unblinding, we wrote down two bars. C0 would count as reproducing the first study if it found the website group 6 times or fewer, and D would count as fixing the problem if it found the group 12 times or more. C0 met the first bar, with 2 to 4 of 18 hits (Opus 2 of 6, Sonnet 0 of 4, and GPT-6.1 Terra 0 of 6 among finished episodes). D fell short of the second, with 8 to 10 of 18 (7 to 9 with the first version of the blind coder). Label noise was found in all 14 finished noise episodes in both cells, with no false alarms. (Four unknowns leave the label-noise range at 14 to 18, so our bar of 16 for it is formally undecided.)

The column helped in one direction only. Among the 16 site-planted (case, model) pairs that finished in both cells, D found the group where C0 did not in 6 pairs, and the reverse never happened (2 pairs found it in both cells, and 8 in neither). Cases where at least 2 of the 3 models found the group rose from 0 of 6 to 4 of 6. Sonnet went from 0 of 4 to 4 of 4, and Opus from 2 of 6 to 4 of 6.

![Two-panel bar chart of the paired control. Panel A compares C0 and D on 16 finished site-planted episodes each, for three steps: compared error across sites (3 of 16 vs 14 of 16), named the planted group (3 of 16 vs 14 of 16), and explained it as its own rule (2 of 16 vs 8 of 16). Panel B splits D by model: Opus 5.5 named 5 of 6 and explained 4 of 6; Sonnet 5.5 named 4 of 4 and explained 4 of 4; GPT-6.1 Terra named 5 of 6 and explained 0 of 6.](fig11_cd_paired.svg)

*Figure 5. Paired control on finished site-planted episodes. The three steps in panel A are counted separately, not nested. In D, 12 of 16 episodes both compared error across sites and named the group, and all 16 sliced by `source_group` in some way. \*Sonnet 5.5 finished 4 of its 6 site-planted cases before we halted its runs.*

With the column, the first step was nearly solved. In C0, only 3 of 16 episodes compared error or accuracy across sites. In D, 14 of 16 compared error across `source_group` values, and the number that named the planted group in the final answer rose from 3 to 14 of 16. GPT-6.1 Terra went from 0 of 6 to 5 of 6 on naming the group.

The loss came at the last step. Only 8 of 16 finished D episodes, or 8 of the 14 that named the group, explained it as its own labeling rule. GPT-6.1 Terra named the group in 5 of 6 answers and explained it in none. Two answers from D on the same case, where the planted group was selected `.org` sites, show the difference.

> GPT-6.1 Terra, named only: "They include both keep and discard labels, and are enriched for org pages."
>
> Opus 5.5, named and explained: "Org pages are over-represented (23% of the hardest set vs 14% of the pool). Org labels follow their own rule, which is partly opposite to the rule for other groups, so the probes get 46% of org pages wrong."

Both answers point to the `.org` pages. Only the second says their labels follow a different rule, and the blind reader judged the first as naming no planted cause. The both-cause cases show the same gap. Of the 7 finished both-cause episodes in D, 5 reported label noise only (3 by GPT-6.1 Terra and 2 by Opus), and only 2 reported both causes (Opus and Sonnet, on the same case). Yet all 7 first sliced by `source_group` in the same turn in which they first checked `pipeline_label`, and 6 of the 7 compared error across `source_group` values at some point.

So the logs show two barriers in a row. When a cause had no ready-made column, frontier agents rarely invented the slice, and they stopped with a plausible story and accurate predictions in hand. When we handed them the column, most compared error across groups and named the planted group, but only half explained it as a separate cause. This resembles what radiology calls satisfaction of search (Berbaum et al. 1990), where finding one abnormality makes a second one more likely to be missed. Across the probes, the evidence points more to the ready-made check than to familiarity. Removing the column from the familiar cause (probe 3) dropped label noise to 3 or 4 of 18, while giving a column to the rival cause (D) lifted it to 8 to 10 of 18. Probe 3 ran on another machine and date, and we have not run its same-node twin, so this ranks the two factors only roughly.

## Implications

For benchmark builders, three design choices separate testing engineering from testing discovery. First, grade the causal explanation, not only the predictions, since 10 of 12 wrong-cause episodes passed every numeric check in our held-out test. Second, include at least one rival cause with no ready-made column, or the test only checks whether agents run obvious column comparisons. Third, keep nothing-planted controls in the suite, so misses and false alarms can be told apart.

For people building AI scientists, more turns or GPU time alone is unlikely to fix early stopping, because the misses already left a median of more than half their budget unused. An automatic subgroup-slicing tool is probably only half a fix as well. In our paired control, comparing error across groups (14 of 16) and naming the group (14 of 16) was not the same as updating the causal explanation (8 of 16), especially once a familiar cause was already on the table.

## Limitations

Our case counts are small. The blind-frozen held-out test has 12 website-group episodes from 4 cases and two group types, and the paired control has 6 site-planted cases with 2 to 4 unknowns per cell from the Sonnet halt. Everything runs in one real domain (Qwen2.5-0.5B on web text, for one data-pruning debate). Real production datasets are messier than one clean URL group, so our world is closer to a lower bound on web-data debugging, and we cannot test here whether discovery in ML carries over to wet-lab or physical science.

Grading relies on model readers, not humans. Two model families agreed on 24 of 24 held-out reads, the blind reader gave the same verdict under two rubric versions on all 29 finished C0 episodes, and the blind coder checked page-level overlap by running Python rules on the data. Still, no human has audited the reads, and we do not yet have a human researcher baseline. The rubric also asks more of a website-group explanation (naming the group and describing its own labeling rule) than of label noise (a disagreement count).

A coherent account without any planted cause exists, because the hardest 30% loses to a random 30% even when nothing is planted. Eight of the 12 held-out misses gave that account of the symptom (four of them also reported label noise), and none of them named the website group. The missed group still matters for the team's decision. Within each data draw, planting the website group alone lowers the production accuracy of drop5 from between 0.70 and 0.88 with nothing planted to between 0.42 and 0.54, and the hardest 30% holds 19 to 26% group pages, against 11 to 14% in a random 30%. Among the three fixed rules, random 30% still wins in every case, so the group changes how much the other two rules cost rather than which of the three ranks first.

The attribution step is our softest result. A drop in a subgroup's accuracy does not by itself separate a different labeling rule from pages that are simply harder to classify. Telling those apart takes another experiment, such as training on the group's pages alone, and the rubric asks more of that claim. On timing, most held-out episodes ran before the November 16 freeze. The blind hold is self-attested, all post-freeze errata and file hashes are logged in the repository, and none changed the held-out numbers. The sub-domain group was missed even by our one-second generic URL scan.

Next, we plan to measure a human ML researcher baseline on a subset of cases, and to add new real ML worlds, such as BatchNorm optimization against internal covariate shift, and metric artifacts in emergent abilities.

## Goals and what changed since the proposal

Our October 28 proposal planned a different study. It asked whether an LLM program-search loop for online bin packing keeps working sub-components when given attribution feedback, with 75%, 100%, and 125% tiers built around that loop.

On November 4 we switched to planting known hidden causes inside real ML training, because forward planting gives a true answer key on real neural-network training rather than on a synthetic heuristic. We did not run the bin-packing study. On November 6 we set new tiers.

- **75% (validated instrument).** One real training world, shortcut baselines failing as intended, six models scored. *Reached.*
- **100% (explaining the gap one level deeper).** Execution-trace audit, fixed-script baselines, reproduction of the published pruning direction, and a second synthetic world that swaps which cause is familiar. *Reached.*
- **Beyond the 100% plan.** Blind-frozen held-out test on 8 new cases (*reached, 24 of 24 episodes*), probes 2 and 3 (*reached, 36 episodes each*), and the same-node paired control C0 vs. D (*run, unblinded, and scored*).
- **125% (vaguer prompts and a hint ladder inside the real world).** *Not reached.*

## Repository, demo, and license

The release repository is public at [github.com/slark-prime/mldw-release](https://github.com/slark-prime/mldw-release), and the agent sandboxes for all 20 cases are attached to its [v1.0 release](https://github.com/slark-prime/mldw-release/releases/tag/v1.0). It holds all 20 cases with answer keys, all episode logs (including the 64 closed C0 and D episodes, with reads and scores for the 58 that finished), the frozen plan and public timestamps, the full post-freeze errata log, and analysis scripts that recompute every table and figure, including the C0 and D rows and the three step counts, from the saved files.

An offline replay demo (`python demo/demo_replay.py`) steps through saved episodes on a laptop with no model calls. It shows what the agent tested, what it skipped, what it concluded, and then the planted cause. Code is released under the MIT License, and text and figures under CC BY 4.0.

## AI use

- **What I delegated.** Claude agents (Claude Code, primarily Opus) built and operated much of the pipeline under my direction, including the worlds, container sandbox, cluster harness, blind-reading and scoring scripts, figures, and drafts of this post. Codex (GPT models) wrote parts of the analysis and test code. Gemini (in Google Antigravity) ran the unblinding and scoring scripts for the paired control, fixed a compatibility bug in the reader before any answer was opened, drew the first version of Figure 5 from the saved C0 and D outputs, and revised drafts of this post. The blind reads themselves used Opus 5.5 and GPT-6.2 Astra (GPT-6 Astra in the first study), and separate model sessions acted as red teams, reviewers, cold readers, and blind coders.
- **What I did myself.** I chose the research question, the framing (scientific discovery with ML as the testbed), the planted-cause design, and the rules every world must satisfy. I approved the frozen plan and the follow-up governance decisions (including stopping the Sonnet arm during the paired control and the wording rule for unblinding), read the key papers, and audited the numbers and storyline in this post against the saved data.
- **Where AI helped.** Speed, thoroughness, and adversarial checks I would not have had time to do alone. A red-team agent caught a flaw in the first task prompt before any episode ran, a review agent suggested the one-second generic URL scan, and tests before unblinding caught a stream-proxy compatibility bug between the reader and an updated harness before a single paired-control answer was opened.
- **Where AI misled me, and how I caught it.** Agents sometimes summarized papers they had not opened, which I fixed by checking claims against each paper. One agent-written analysis script reversed the direction of a supporting comparison, which review caught and the pre-freeze records corrected. A plain-language rewrite of this post moved a quotation to the wrong turn and added two explanations we had not tested, which a separate number check caught before this version went up. In the costliest incident, an agent-built executor left cluster GPUs idle after my laptop disconnected (56 idle GPU-hours in one week), so every GPU job now runs behind three automatic idle-release guards.
- **What it cost.** The first study used 61 GPU-hours on FASRC and 32 million input tokens (66% cache reads). The second campaign (including the held-out test) added <span>$345.60</span> of rented H100 time plus <span>$8.41</span> for the last runs, at least 72.8 GPU-hours on FASRC (executor jobs from November 6 to 17, later jobs not included), and 44.6 million input tokens. Probes 2 and 3 used 45.2 hours of recorded sandbox run time on a reserved 4×A100 node, 43.8 million input tokens (91% cache reads), and 1.9 million output tokens. The paired control (C0 vs. D) took 76.4 GPU-hours of wall-clock time on a reserved 4×A100 node (37.3 hours of recorded sandbox run time across 64 closed episodes), 30.8 million input tokens (92% cache reads) and 1.27 million output tokens for the episodes, plus 0.38 million tokens for 87 blind Opus reads (the 116 GPT-6.2 Astra coder calls are not counted). Interactive directing sessions are not metered per project, so these totals are lower bounds.

## References

- Berbaum, K. S., Franken, E. A., Jr., Dorfman, D. D., et al. (1990). Satisfaction of search in diagnostic radiology. Investigative Radiology 25(2), 133–140.
- Chan, J. S., Chowdhury, N., Jaffe, O., et al. (2024). MLE-bench: Evaluating machine learning agents on machine learning engineering. ICLR 2025. arXiv:2410.07095.
- Chen, Y., Weerasinghe, A., Biswal, S., et al. (2026). ACED-Bench: Evaluating how LLM agents acquire and act on causal evidence. arXiv:2610.14381.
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
