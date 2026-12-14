---
title: "BenchAnalyst: a local model that may only report numbers its tools computed"
date: 2026-12-07
authors: ["Haoxuan Tang"]
summary: "A 35B open model on one lab GPU, given tested assay tools, beat the same model writing plain Python on fresh scRNA and imaging data in a pre-registered round, after failing the first one. A frontier model in a sandbox still names cell types better."
tags: ["agent-design", "evaluation", "local-models", "biology"]
kicker: "Final project · Haoxuan Tang"
cover: "cover.webp"
coverAlt: "A flow cytometry gate plot from the app, with the CD4+ gate at 62.8%. An arrow links the gate to the citation the model writes, [[flow/metric/pct_cd4_of_cd3/m1]], and the report shows it as: CD4+ cells were 62.8% of CD3+ cells. A sentence where the model typed about 65% is rejected because no tool stored 65%."
draft: false
---

BenchAnalyst analyses raw wet-lab data (flow cytometry files, plate exports, blot scans, images, single-cell
matrices) with an open-weight model running on the lab's own GPU. The model chooses the steps, but every number in the
report must come from a tested tool that computed and stored it. Over three pre-registered rounds on data no system had
seen, the first round failed, the second supported all four hypotheses that the tools beat the same model in a plain
Python sandbox and in Biomni, and the third showed that a frontier model still names cell types better.

<!--more-->

## The problem and the gap

A biology lab analyses each assay in its own program, often a paid one: FlowJo for flow cytometry, Prism for dose-response
curves, vendor software for blots. Someone works through it by hand, and the steps are rarely written down. Language
models could do this work, but two things stand in the way:

- **The data can't leave the lab.** Unpublished results and patient samples should not go to a cloud model.
- **A model that writes free-form code can invent a number.** A report that says "CD4+ 62.8%" is only useful if you can
  check where 62.8 came from.

Coding agents such as Claude Code or Biomni can analyse raw data, but they write and run free-form code, and on a local
model they are much weaker. Per-assay programs keep the data local, but they don't plan an analysis. I wanted a system
that does both, and a fair test of whether it works: **can a 35B open model on one lab GPU analyse raw data well enough
to trust, and is it the tools or the model that makes the difference?**

<figure class="post-figure">
  <img src="what_sets_it_apart.webp" width="720" loading="lazy" alt="Table comparing per-assay software (FlowJo, Prism), coding agents (Claude Code, Biomni) and BenchAnalyst. A model picks the steps: no, yes, yes. No number can be made up: yes, no, yes. Every number traces to its source: partly, no, yes. Data never leaves the lab: yes, partly, yes. 15 assays, raw file to figure: no, partly, yes. Data problems flagged for sign-off: no, no, yes.">
  <figcaption>How BenchAnalyst compares with the tools labs use now, from the poster.</figcaption>
</figure>

## Design

<figure class="post-figure">
  <img src="how_it_works.webp" width="600" loading="lazy" alt="Diagram: raw files and the experiment's sheet go to the local model, which calls the assay tools; the tools return IDs and summaries and store every number in the artifact store; the verifier and the report read from the store. Below, the app's five stages, and a request in words that sends the model back to revise a step.">
  <figcaption>How it works, from the poster. The model only chooses tool calls. Every number comes from a tool and is stored with an ID, and the report may cite only stored numbers. The diagram names the current model, Qwen4-35B-A3B; the registered rounds used Qwen3.6-35B-A3B.</figcaption>
</figure>

- **A local model decides what to run.** Qwen3.6-35B-A3B in the registered rounds, Qwen4-35B-A3B later, both 4-bit
  (NVFP4) on one 32 GB GPU, served with vLLM. Public model endpoints are refused.
- **Assay tools compute everything.** 149 tested operations across 15 assays: gates, curve fits, ΔΔCt, clustering,
  segmentation, statistics. Each result goes into an artifact store with an ID such as
  `flow/metric/pct_t_of_live/m3`, plus the tool, inputs and package versions that made it.
- **A verifier flags data problems.** Examples are two files that are one acquisition, a dead channel, or a blot lane
  cut off. It can refuse a sample, and every flag must be acknowledged before the report is accepted.
- **A citation checker guards the report.** The report may only cite stored numbers. Any other number is rejected and
  the model has to rewrite.
- **Free-form code is a reviewed exception.** When no tool fits, the model may write a sandboxed custom step. The
  scientist reviews it first, and its numbers are marked "not validated".
- **Every analysis is a version.** Each one keeps its log, methods text and exact package lock. `reproduce.py` replays it
  without the model. Changing a gate or adding a test makes a new version, and nothing is overwritten.

Around this sits a desktop and web app with five stages per experiment: raw data, labels, analysis, results and figures.
It also has a knowledge base of finished analyses that flags results that disagree across experiments.

<figure class="post-figure">
  <a href="app_window.webp"><img src="app_window.webp" loading="lazy" alt="The app's main window during a flow cytometry analysis, with each part labelled: the experiments in the sidebar, the five stage tabs, the gating strategy thumbnails, the selected gate's plot, the board or steps switch, the lab tools at the foot of the sidebar, the samples and gate hierarchy, the chat box and the stored numbers."></a>
  <figcaption>The main window during a flow cytometry analysis, with each part labelled (synthetic demo data; click to enlarge).</figcaption>
</figure>

The window reads from left to right. You pick an experiment in the sidebar and move through its stages in the tabs
along the top. The middle of the window is the working board for the current stage. On a flow analysis it shows:

- the gating strategy as a row of thumbnails;
- the selected gate's plot;
- that gate's stored numbers for every sample.

Dragging a gate updates every number and test, and Apply saves the change as a new version without the model. The
chat box at the bottom is the one place to ask a question or change a step in words.

![A four-panel publication figure made in the app: a box plot with a P value, dose-response curves with IC50s, Kaplan-Meier survival with numbers at risk, and tumour growth](pubfig.webp "The Figures stage, from the poster: four panels from three analyses (flow, a viability plate, a survival study) at double-column width, drawn from stored results with the stored tests and IC50s. Synthetic demo data.")

## How it was evaluated

**Arms.** Each run gets the same input files and task sheet:

| Arm | Model | Tools |
|---|---|---|
| BenchAnalyst | local 35B, one GPU | BenchAnalyst's tools, verifier and citation checker |
| Plain sandbox | the same local model | Python with any package |
| Biomni A1 | the same local model | Biomni's agent and tools |
| Claude Code | Claude Opus 5.5, cloud | Python with any package |

The sandbox and Biomni isolate the harness, since the model is the same. Claude Code shows what a stronger model buys.

**Pre-registration.** Before each round, I committed the hypotheses, scorer, statistics and the rule that picks the
BenchAnalyst version. Only then were fresh datasets drawn by a seeded rule. Round 1 used the version frozen before its
first run. Round 2 used the new version only if it did no worse than round 1's on development tasks, within set margins.
Round 3 used the candidate with the best mean ARI on the 20 datasets seen in rounds 1 and 2. These commits are in my
private development repo, so readers can't check their order; the public repo's `PROTOCOL.md` records the dates. The
results:

- **Single-cell RNA-seq (scRNA):** 10 new CELLxGENE datasets, scored by the adjusted Rand index (ARI) against the authors'
  cell types.
- **Brightfield immunohistochemistry (rounds 1 and 2):** 12 new SEA-AD donors, scored by the median relative error of NeuN+ neuron density
  over five cortical layers against the published HALO quantification. A missing table counts as an error of 2.0.

Each task got 3 runs per arm. The local arms had a 45-minute limit per run and seeds 1001–1003, with temperature 0.7
where the system lets the caller set it (BenchAnalyst and the sandbox). The tests were one-sided exact Wilcoxon tests on
per-task means, Holm-corrected over the four hypotheses of rounds 1 and 2 (round 3 tested one), with hierarchical
bootstrap confidence intervals. Against Claude Code the question was non-inferiority with a margin of 0.10. The local arms ran on one RTX PRO
4500 (32 GB) on the course cluster.

## Results, including the losses

**Round 1 (eval-v1.3.1): not supported.**

- scRNA ARI: BenchAnalyst 0.535 against 0.483 for the sandbox and 0.540 for Biomni.
- SEA-AD error: BenchAnalyst was *worse* than both, 1.26 against 1.02 and 0.76. Its nucleus-based counting overcounted
  neurons.

**Round 2 (eval-v1.6): all four hypotheses supported.** Between the rounds I rebuilt the cell-type marker reference and
the NeuN detection, on development data only.

| Hypothesis | BenchAnalyst | other | Δ [95% CI] | Holm p |
|---|---|---|---|---|
| H1 scRNA ARI vs sandbox | 0.678 | 0.541 | +0.137 [+0.034, +0.236] | 0.010 |
| H2 scRNA ARI vs Biomni | 0.678 | 0.494 | +0.185 [+0.065, +0.333] | 0.006 |
| H3 SEA-AD error vs sandbox | 0.215 | 1.295 | −1.080 [−1.377, −0.770] | 0.001 |
| H4 SEA-AD error vs Biomni | 0.215 | 0.841 | −0.626 [−0.891, −0.377] | 0.001 |

- BenchAnalyst finished every run with the requested outputs. The sandbox finished 80% (scRNA) and 47% (SEA-AD), and
  Biomni 87% and 97%.
- On SEA-AD it gave the same number on every run: run-to-run SD 0.000, against 0.749 for the sandbox and 0.443 for
  Biomni.
- Part of the sandbox's SEA-AD gap is that it often failed to write the per-layer table. Against Biomni, which wrote it
  97% of the time, the gap remains.

**Against Claude Code: level on imaging, behind on cell types.**

- **Imaging.** In round 2 the local model with tools was non-inferior on SEA-AD: error 0.215 against 0.388, and lower on
  10 of 12 donors.
- **Cell types.** Claude Code led in all three rounds. In round 3 I registered a direct test of "BenchAnalyst is better",
  using eval-v1.8-rc1, which had led on the 20 datasets seen during development (0.709 against 0.683). On 10 fresh datasets it
  lost, 0.477 against 0.631, and was better on only 2 of the 10.
- **Why round 3 lost.** The marker panels I had added for the seen tissues did not transfer. The losses were cell states
  that curated panels lack, such as fetal lung tip progenitors, B-cell maturation states and prostate hillock cells. A
  frontier model names these from its own knowledge.

![Round 3: ARI of BenchAnalyst and Claude Code on each of 10 new scRNA datasets, and the mean ARI of both in rounds 1 to 3](fig_round3.svg "From the poster. Left: round 3, ARI against the authors' cell types on each of the 10 new datasets, for BenchAnalyst eval-v1.8-rc1 (filled) and Claude Code (open), each the mean of 3 runs. Right: the mean ARI of both systems in every round.")

**Every analysis type (exploratory).**

![BenchAnalyst minus each system, in accuracy points, for 18 analysis types](fig_every_assay.svg "From the poster. BenchAnalyst eval-v2.0 minus each system, in accuracy points, on tasks seen during development. Accuracy runs from 0 to 1, where 1 matches the published or vendor reference; a point is 0.01. Blue: BenchAnalyst better. Orange: the sandbox better. Green: Biomni better. Open bars: Claude Code better. Circles: a tie within 2 points. The sandbox and Biomni ran on Qwen4-35B-A3B, Claude Code on Claude Opus 5.5. 3 runs per task and system; a run without the requested table counts 0. *IF translocation is scored as 1 − |Z′ − 0.94| / 0.94 against the published Z′ of 0.94, which came from other software, so it is the weakest reference.")

- **Against the same local model**, BenchAnalyst was better on 9, tied on 5 and worse on 4 of 18 analysis types against
  the sandbox, and 8 / 6 / 4 against Biomni.
- **The biggest wins are where plain code fails structurally.** DNA gel sizing scored 0.98 against 0 for both baselines.
  On western blots it scored 0.91 against 0.32 for the sandbox.
- **The losses are real.** On proteomics it scored 0.64 against 0.96–0.97 for every other system.
- **Against Claude Code** it was better on 3, tied on 8 and worse on 7. Its widest gaps were multiplex immunoassays
  (0.38 against 0.97) and proteomics (0.64 against 0.97), then flow gating (0.76 against 0.97).

**An assay with no tool.** On synthetic Seahorse XF data, which no tool reads, the local model wrote the analysis as
custom steps in all 9 runs. It flagged the bad well every time, with no false flags. A saved workflow made reruns
identical, but it also copied its first run's definition of basal respiration, which is 25% too high. That is why custom
steps stop at a review card.

## Limitations

- **Cell-type naming needs knowledge that curated panels lack.** Qwen4 alone did not close the gap: 0.489, against 0.477
  for Qwen3.6 and 0.631 for Claude Code.
- **The model sees numbers, not images.** Gates are placed from numeric summaries of the data. Qwen4 can read images, but
  I served it text-only.
- **Fresh-data claims cover only two assays.** Only scRNA and IHC have registered rounds on fresh data.
  - Flow cytometry was never tested on held-out data: the held-out FlowCAP-I sets could not be downloaded from
    FlowRepository before the cutoff.
  - Rare populations (under 1% of events) failed for every system tested on them: BenchAnalyst, the plain sandbox and
    the no-model pipeline. Claude Code and Biomni were not run on them.
  - The every-analysis-type figure uses tasks seen during development.
- **Some planned measurements weren't finished.** The lab chat was built and run, but its answers have not been graded.
  The Seahorse test is one synthetic assay with 3 runs per arm.
- **The baselines were not developed on these tasks.** The plain sandbox is my own minimal harness (the model plus one
  Python tool), and Biomni ran with its own agent on the local model. BenchAnalyst, by contrast, was built on
  development tasks of the same kinds.

## Which goal I reached

From the proposal's levels:

- **75%: reached.** Flow and ELISA analysis from upload to report on the local model, with chat. The FlowCAP-I and
  planted-problem evaluation ran against Claude Code, the plain sandbox and the no-model pipeline. My own timed by-hand
  analysis of the same task took 11 minutes, with a summary error of 3.4 percentage points (the worst single value was
  9.4 points off). My % Mac1+ of donor values were within 0.5 points of the experts'; the error came from where I put
  the donor and host cuts and the host Mac1+ cut. BenchAnalyst was developed on this task (flow was never tested on
  held-out data), so its numbers here are not a held-out result. On the same scorer, BenchAnalyst's evaluation runs had errors of
  0.65–1.18 points (Qwen3.6) and took about a minute each, Claude Code's 0.61–0.70 in about 3 minutes, and the plain
  sandbox's 4.9–9.2 (same model). Those times are the runs alone, before anyone checks the result. I had already seen BenchAnalyst's
  numbers for these mice, so the by-hand result is not blind, and I did not write down my gate positions, so it has no
  gating F1.
- **100%: mostly reached.** The scRNA and IHC modules, the verifier with refusal, the citation checker, the
  planted-problem catch rate, Claude Code compared on every assay (18 analysis types), and the knowledge base with lab
  chat are all built. Not finished: grading the chat's accuracy, the five-paper interpretation test (one paper was
  reproduced), and the full set of ablations.
- **125%: partly reached.** Western blot analysis was built and validated on LI-COR source data, and conflicting results
  across experiments are flagged. The labmate user study was dropped.

## Links

- **Repository:** [github.com/gaspolymerase/benchanalyst](https://github.com/gaspolymerase/benchanalyst).
  - [`REPRODUCE.md`](https://github.com/gaspolymerase/benchanalyst/blob/main/REPRODUCE.md) explains how to install,
    regenerate every figure and statistic in this post without a GPU, re-run an analysis with the model, and re-run the
    benchmark. It also lists the hardware and software behind each number.
  - [`results/MANIFEST.md`](https://github.com/gaspolymerase/benchanalyst/blob/main/results/MANIFEST.md) maps each
    number to the raw measurement it comes from.
- **Demo:** the poster's live demo runs from a kit of five published datasets, each with a finished analysis. The
  [demo kit guide](https://github.com/gaspolymerase/benchanalyst/blob/main/desktop/dev/demo_kit/README.md) sets it up
  on another Mac.

## AI use

As the [course policy](https://cs2680.com/policy.html#ai-policy) requires: I built BenchAnalyst with Claude Code
(Opus 5.5) as a coding agent.

- **What I delegated.** Most of the code (the assay tools, the app, the evaluation harness and the baselines), running
  the evaluation and the statistics, the figures, and the first drafts of the poster and this post, written from the
  project's records (protocol, result notes and poster).
- **What I did myself.** I chose the problem and the assays, directed the work (227 prompts over 28 days), did the
  timed by-hand analysis, presented the poster and demo, and reviewed the results and this post.
- **Where it helped.** Speed: about 500 commits in six weeks, and evaluation rounds that ran overnight and were
  scored by morning.
- **Where it misled me, and how I caught it.** Each error was caught by reading a result against its source.
  - The SEA-AD scorer it wrote took the first density column, which in BenchAnalyst's table was all nuclei, not NeuN+
    nuclei. I found it while reading the held-out results. The corrected scores are reported beside the frozen ones,
    as a protocol amendment.
  - The statistics script recorded every Claude Code run as unfinished (completion 0), until it was fixed to read each
    run's final result.
  - The app showed a count of 2977 cells as 2980, rounded to 3 significant digits.
  - In drafting this post, it copied numbers and claims from older drafts. A sandbox error range (4.9–53.6) mixed two
    versions of the flow task; the right range is 4.9–9.2. Other claims were broader than the data. Rare populations
    "failed for every system", though two systems never ran them. All four hypotheses were "against plain Python",
    though two were against Biomni. The settings and tests of rounds 1 and 2 were written as if they applied to every
    round. Tracing every number in the post to its result file caught these, and they are corrected above.
- **What it cost.** 68 hours of active Claude Code sessions from Oct 28 to Dec 9 (11 sessions and 26 sub-agents;
  pauses over 30 minutes left out), with 6.4 million output tokens and 2.2 billion cached input tokens read. The 204
  Claude Code baseline runs cost $146 at API prices, as Claude Code reports it. The local model used about 35 GPU-hours
  for rounds 2 and 3 and the every-analysis-type matrix alone.
