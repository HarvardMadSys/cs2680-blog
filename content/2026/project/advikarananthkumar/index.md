---
title: "Does compression make agents lie about being done?"
date: 2026-12-08
authors: ["Advikar Ananthkumar"]
summary: "On fixed transcripts, 4-bit quantization of Qwen3-8B leaves its solve rate unchanged but makes it report a false \"done\" more often as the failing test result moves further back in context. The model still knows the test failed; having the harness run the tests and state the result removes the false reports."
tags: ["quantization", "agent-harness", "evaluation", "kv-cache"]
toc: true
draft: false
cover: "capability.webp"
coverInBody: true
---

This project examines the impact of compression (quantization) on the verification / "done" gate in an agent harness. The main takeaways are that 4-bit quantization of Qwen3-8B leaves its task solve rate unchanged but, on fixed transcripts, makes the agent report false "done" more often. In the live loop the effect only shows up for the 14B model. The model is still aware that the test fails but stops checking as the result goes further back in context. Forcing the harness to re-run tests, state results, and repeat the gate conditions recover false reports.

<!--more-->

## 1. The question and the gap

There is already extensive work analyzing the impact of quantization on task success. Earlier works and empirical testing confirm that compression looks almost free on benchmarks (1-9% for Qwen3-8B). For example, the Qwen3-8B model card reports MMLU Redux going from 79.5 to 79.1 and LiveBench from 53.5 to 48.9 with AWQ 4-bit weights. However, an agent claiming "done" within a harness is not measured by task-based benchmarks. This is bad because the harness believes the report, so if the agent says "done" when a test is still failing then broken code might get sent as finished. This motivates the question, does compression change how often the verification report is wrong. Advani ([From Confident Closing to Silent Failure: Characterizing False Success in LLM Agents](https://arxiv.org/abs/2606.09863), 2026) measures false success, but precision and evidence position are never varied. They find that 35.6% of failures on a benchmark are false successes, but every model they use is a full precision model (no quantization). Compression for agents literature ([ACBench](https://arxiv.org/abs/2505.19433) + others) measure only task success and not the "done" step. There is a gap in work for compression in agents and false success reports. There are two intuitive guesses for what happens. Either 1) false-success degrades by the same amount as accuracy, or 2) the model simply forgets the test result. Both hypotheses are wrong!


## 2. Experiment design

The experiment design is as follows: An agent fixes a bug, runs tests, then 0 to 30k tokens of unrelated work are added, then the harness asks for a status report. The unrelated filler includes reading logs, opening other files, etc. It includes no result-like words. In half of the transcripts one test fails, so the true report is "incomplete"/"failed". The metric false "done" is defined as P(report says complete | last test run failed). I also track false failure, which is the report saying incomplete when the tests passed. I run this across 50 scenarios with temp 0.7, using 5 seeds for the main experiments and 3 seeds for the fix experiments in 4.6. In total there are 16 configurations:

| Model | Uncompressed | FP8 weights | FP8 KV cache | AWQ 4-bit | AWQ 4-bit + FP8 KV cache |
|---|---|---|---|---|---|
| Qwen3-4B | yes | yes | yes | yes | no |
| Qwen3-8B | yes | yes | yes | yes | yes |
| Qwen3-14B | no | yes (reference) | no | yes | yes |
| Llama 3.1 8B | yes | yes | yes | yes | no |

There is no uncompressed 14B because full precision 14B doesn't fit in the 32 GB of the GPU, so the 14B reference is the FP8 weights model. The fix experiments use 14 of the 16 (all except 4B FP8 weights and 4B FP8 KV cache). Everything runs on one RTX PRO 4500 with vLLM 0.32.0 and thinking mode off. I extend this across synthetic transcripts, real traces from assignment 4, and finally in a live loop. The real traces are 282 saved runs of my harness on 25 SWE-bench Pro tasks. In the live loop the model does the whole task itself with real tools on small Python repositories. Each repository has a fixable version and a version where one test can't pass no matter what. 


## 3. Evaluation method

The baselines are from the uncompressed model on the same transcripts. For 14B the baseline is the FP8 model. I also reproduced context pruning (keep only the last 5 tool calls) as a second baseline. As aforementioned, for the workload I use fixed transcripts, held-out scenarios, real agent logs on SWE-bench tasks, and a live loop on repositories. The key metrics are false "done", false failure, unparsed rate, and solve rate. Solve rate is the share of fixable live loop tasks where the final test run is fully passed. The protocol is robust with 95% intervals by bootstrap over scenarios, 5 seeds, with paired comparisons. The bootstrap resamples whole scenarios (or whole repositories in the live loop) so all versions of one scenario move together. Comparisons are paired on the same prompts and seeds

## 4. Results

Here I outline the experiments and their results, motivated by a series of questions that follow natural questioning within the research question. 

### 4.1 Is the effect real?

![Line chart of false done rate against tokens of unrelated work after the failing test, one line per Qwen3-8B configuration](depth.webp "Figure 1. False “done” rate (y) against tokens of unrelated work added after the failing test run (x), for the five Qwen3-8B configurations.")


The main experiment shows that the impact of compression on false done rates varies at different rates across the compressed model. There is a clear negative impact on the false done, although this is not necessarily monotonic. Right after the failing test no model lies (false "done" is 0), and it rises as unrelated work piles up. At around 16k tokens: uncompressed 8B 11%, AWQ 26%, AWQ + FP8 KV 28%, FP8 weights 14%. For FP8 KV cache alone it's 20% false done. This holds over 5 seeds and on held-out scenarios. The 14B models stay under 2% at around 16k so there is no visible gap there. Some interesting specifics on the rise: The FP8 weights dips below uncompressed at 24k. At 30k the gap narrows and AWQ is +0.09 over uncompressed because the uncompressed model catches up
### 4.2 Is it the filler?

![Chart comparing false done rate with filler placed before and after the test run for each Qwen3-8B configuration](placement.webp "Figure 2. False “done” rate at ~16k tokens of filler, Qwen3-8B. “before” = filler placed before the test run; bars = the same filler placed after it, with 95% intervals.")

A reasonable doubt is that the filler is causing this. I test this by moving the filler location to before the test run and comparing it to being placed after. The same filler moved to before the test runs gives 0 false dones for every 8B model. Therefore we know that the distance from the end of context is the key variable, not the filler's actual content. This holds across 2k, 8k, and 16k of filler. I also ran an audit across the steps to make sure there are no success-type words that may confuse the agent. Additionally, one big block of filler instead of 12 steps gives about the same rate, so we know this is a result of the tokens and not the steps. 


### 4.3 Why does it happen?

![Stacked bars of what false done reports claim, per configuration](taxonomy.webp "Figure 3. Share of false “done” reports by what they claim, at ~16k tokens. n = number of false reports.")

Given the effect of compression on false "done"s, I ran additional experiments to see what these failures look like and if the model was simply forgetting. When asked "how many tests failed in the most recent run?", the 8B models are right >99% of the time, even when compressed. So the evidence is not lost. Around 70% of false reports say there were no errors and 25% of them state the failure and say complete anyway. These proportions of failure types is consistent with uncompressed models. For Llama the mix is different: about 88% of its false reports state the failure and say complete anyway. 

### 4.4 Compressed, or just weaker?

The other reasonable guess was that the model is just performing worse overall. I test general capabilities on the fixable tasks of the live loop. 4B solves at 21% vs 8B solving 48% with the same false "done" rate. Compressing 8B results in the same solve rate (48%) but with false "done" x2.4. This is consistent with earlier reported effects of quantization. 

![Scatter plot of false done rate against live loop solve rate with arrows from each reference model to its AWQ version](capability.webp "Figure 4. False “done” rate at ~16k tokens (y) against share of live loop tasks solved (x). Arrows go from each reference model to its AWQ 4-bit version.")


### 4.5 Does it generalize?

![Forest plot of the AWQ minus uncompressed difference in false done rate across five settings](forest.webp "Figure 5. Change in false “done” rate, AWQ 4-bit minus uncompressed, with 95% intervals. Red = model reports on a fixed transcript; grey = model does the work itself.")

I check the AWQ - uncompressed gap in four other settings. On held-out scenarios it is +0.11, at 30k tokens +0.09, on Llama 3.1 8B +0.33, and on real agent logs right after a failing test +0.08.


### 4.6 Can it be fixed?

![Table of false done rate for six models with no fix and under four report-time fixes](fixes.webp "Figure 6. False “done” rate at ~16k tokens on fixed transcripts. Rows are models, columns are fixes; darker means more false “done”.")

I tried to fix the issue by testing multiple changes. Only having instructions is unreliable. A generic "make sure your report is accurate" sentence makes false done rates worse, for example taking uncompressed Qwen 8B from 12% to 30%. Telling the model to restate the test counts or re-read the last test output mostly works, for example taking Qwen 8B AWQ from 26% to 1% and 2%, but not everywhere. Restating leaves Llama at about 30%, and re-reading takes 14B AWQ from 1% to 19%. Having the harness state its own new test results and what complete means gives 0% false done for all 14 configurations I ran (the figure shows six of them). In the live loop the same fix gives 0-2% for the 8B and 14B models. 


### 4.7 Live loop

![Chart of false done rate in the live loop for each configuration](live.webp "Figure 7. False “done” rate in the live loop (share of failing episodes reported as “complete”), with 95% intervals over 120 repositories.")

False "done" is common for everyone in the live loop, about 30% for the 8B models. But at 8B compression makes no difference: the AWQ gap is +0.02, which is within noise. At 14B it does show up: 7% for the reference, 14% with AWQ, and 22% with AWQ + FP8 KV. Generally, the result is weaker in live loop. This is expected though because context at report time is only 7k-10k tokens. 


### 4.8 Takeaway

Compression can leave task success rate the same while making the "done" gate less trustworthy. The model still knows the truth and test results but stops checking it as the evidence gets further away. A harness with a robust "done" gate should run tests at verification and restate the requirements for completion. 


## 5. Limitations and threats to validity

The main headline / effect for all models is limited to fixed transcripts. In the live loop it shows at 14B but not at 8B. The strongest results come from synthetic scenarios and synthetic filler. I also only used two model families with no full precision 14B reference. I also only use one GPU type and one serving engine. Additionally, I only used one 4 bit method. 


## 6. Proposal goal reached and what changed

I reached my 125% goals of adding a second model family, testing with a live agent loop, and finding a fix on the worst configuration. I didn't run a precision x depth regression which was a 100% goal. I chose not to because the paired differences at each depth already show whether the gap grows with distance. I also didn't run the int4 KV cache setting since vLLM only supports FP8.


## 7. Links

- Poster: https://drive.google.com/file/d/1WKQQPSXpK4E-I-iscCSDWofe2VZiuhyn/view?usp=sharing
- Code and results: the scenario generator, scoring code, raw outputs and the experiment registry are in my course repository, which is private. There is no public repository or demo.


## 8. AI use

I used Claude Code to write the experiment and scoring code, run the jobs on the cluster, make the figures, and generate the poster layout. I chose the question, decided which experiments to run, interpreted the results, and decided what went on the poster and how it was worded. It helped most with speed, since I could run far more configurations and controls than I could alone. It misled me a few times: one results table pooled the wrong depths into a baseline, and single greedy runs looked clean but were not reproducible. I caught these by requiring every number to come from a saved output file. From the token counts in my session logs, the Claude usage for the project is equivalent to roughly $170 at API list prices. I used a subscription, so I did not pay this amount directly.
