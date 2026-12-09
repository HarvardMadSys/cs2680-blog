---
title: "Lowering KV precision instead of preempting requests"
date: 2026-12-08
authors: ["Tianle Zhou"]
summary: "When the KV cache fills up, vLLM preempts running requests. Molt drops the low-order bits of their KV cache in place instead, so they keep decoding. Averaged over five models and three workloads on one RTX PRO 6000, it misses the latency SLO for 10.4% of requests, against 22.8% for FP8 KV."
tags: ["serving", "kv-cache", "quantization", "scheduling"]
draft: false
toc: true
---

An LLM serving engine keeps the key and value vectors of every running request in GPU memory.
This KV cache grows by one entry per layer for every token a request generates.
A reasoning request can generate thousands of tokens, and the engine cannot know how many when it admits the request.
When the memory pool for the KV cache runs out in the middle of a batch, today's engines stop some running requests to take their memory back.
This post describes Molt, a serving system that takes the memory back by lowering the precision of the KV cache of running requests while they keep decoding.

<!--more-->

## The problem

vLLM stores the KV cache in fixed-size blocks and handles a full pool by preempting requests.
It frees the blocks of a running request and recomputes its KV cache later, or it copies the cache to host memory and copies it back later.
Either way the request produces no tokens until its cache is restored.
On an RTX PRO 6000 serving Qwen3-8B, recomputing the cache of a 1K-token request stalls it for 98 ms.
For a 32K-token request the stall is 2.8 s, about 60 decode steps.
Offloading to host memory keeps the stall near 145 ms at every length, but it does not stop preemption under load.
When Qwen3-8B serves the Azure code trace at three times its base rate on an H200, offloading makes the engine preempt 28 times as often as recomputation.
Each affected request is preempted 113 times on average.

![Two panels. Left, the extra delay of a reclaimed request against its context length for recompute, offload, copy re-quantization and demotion. Right, the free memory each method must allocate before it can reclaim.](reclaim-cost.svg "Cost of taking back the KV memory of one running request on Qwen3-8B, while 128 other requests keep decoding. (a) Extra delay of the reclaimed request. (b) Free KV memory the reclaim must allocate first. Demotion is Molt's method, described below.")

The memory these bursts need is modest.
We took the 73 busiest hours of the BurstGPT trace and gave each request a reasoning-length output.
KV demand exceeded the pool in 165 episodes, and 99% of them needed at most twice the pool.
An engine therefore needs a way to take memory back from running requests within one decode step, without stopping them and without changing their answers.

## The closest existing work and the gap

Several published systems make the KV cache smaller, but none of them does what the problem above asks for.

- **Fixed lower precision.** vLLM can store KV in FP8 or INT8. TurboQuant, KVTuner and Kitty go further, down to 4 or 2 bits for some values. In all of them the precision is chosen before the run and stays fixed.
- **Eviction.** R-KV keeps at most 1,024 tokens of each reasoning request and drops the rest. Later tokens can no longer attend to the dropped context, which can change the answer.
- **Runtime adaptation of weights.** MorphServe swaps whole layers to quantized weights as pressure rises and turns the freed weight memory into KV blocks.
- **Runtime adaptation of KV.** ElasticKV is the closest work. When blocks run short, it lets a request keep decoding from an 8-bit truncation of its FP16 KV, and it frees memory by copying blocks. By its own measurements it does not beat a static FP8 cache in latency or throughput.
- **Nested codes.** QuantSpec drafts tokens from the upper 4 bits of an 8-bit KV cache and verifies them with all 8 bits. Lynx starts decoding from the upper bits while the lower bits are still in transit. Both keep every bit in GPU memory and use the low-precision view only to lower latency.

Engines also record their decode step once as a CUDA graph, a fixed sequence of GPU kernel launches that they replay at every step.
The graph and its attention kernel are specialized to one KV datatype.
In our measurements, restarting the engine or recapturing its CUDA graphs took 27 to 30 seconds.
We know of no serving system that lowers the KV precision of running requests in place, across several precisions, without copying the cache and without recapturing the engine's CUDA graphs.

## Why a fixed KV datatype is not enough

A fixed KV datatype cannot serve bursty load well, because it runs into one of two limits.
A high-precision cache such as BF16 or FP8 keeps each decode step fast, but it fills the memory first and forces preemption during bursts.
We call this the KV memory limit.
A low-precision cache holds more requests, but the batch then grows until each decode step takes longer than the budget for the time per output token (TPOT).
Requests then miss their latency service-level objective (SLO) even though memory is free.
We call this the KV compute limit.
For example, a fixed format with 4-bit keys and 2-bit values (K4V2) serves about as many requests within the SLO as fixed INT4, even though it stores fewer bits per value.

An admission gate cannot avoid this limit, because the engine does not know at admission how long a request will grow.
If the gate admits requests by the current step time, the running requests later grow and push the step time past the budget.
If it leaves room for that growth, it holds back requests that the GPU could have served.

![Concurrent requests within the SLO against KV bits per value, with the bits falling from 16 to 4. The KV memory limit rises as the bits fall, the KV compute limit is flat, and the two meet at a ridge point marked by a star. BF16 and FP8 sit on the memory side, fixed INT4 and K4V2 on the compute side.](dilemma.svg "Peak number of concurrent requests within the SLO for Qwen3-8B on one RTX PRO 6000 at fixed KV datatypes. BF16 and FP8 run under Azure code arrivals, fixed INT4 and K4V2 under BurstGPT arrivals. The KV memory limit is the number of requests whose KV fits in the pool. The KV compute limit is the number that one decode step can serve within the 100 ms TPOT bound. The star marks the ridge point where the two limits meet, at about 6.4 bits per value.")

The engine serves the most requests at the ridge point where the two limits meet.
For Qwen3-8B on the RTX PRO 6000 this point lies at about 6.4 bits per value, between FP8 and INT4.
The point moves to fewer bits as the running requests grow longer, and it differs from one GPU or model to another.
A fixed datatype therefore sits on one side of it most of the time.
Our hypothesis was that an engine that changes the KV precision of running requests at run time can stay near the ridge point.
It should then meet the SLO for more requests than FP8 while keeping its output closer to that of BF16 KV.

## Design

Molt is a plugin for vLLM 0.26.
It treats the KV datatype of a request as something the engine can change while the request runs.
We call a step down in precision a demotion.
Molt has three precision levels, or rungs, namely INT8, INT4 and K4V2.

![The life cycle of a request in vLLM on the left, and the parts Molt adds on the right, including the nested format, the drop-ordered layout, the mixed-precision kernel, the pressure controller and deferred verification.](overview.svg "How Molt fits into a vLLM engine. The engine steps stay the same. Molt changes how KV is written, stored and read, and adds a controller that decides when to demote.")

**A nested format.**
Molt quantizes the KV cache in pages of 32 tokens.
Each value is quantized once, into an 8-bit integer code.
The four high-order bits of that code already form a valid 4-bit code.
For values, the two highest bits also form a valid 2-bit code.
A demotion therefore keeps a prefix of the stored bits, for example 1011 from 10110110, and never re-quantizes.
The deepest rung, K4V2, keeps 4-bit keys and 2-bit values, which averages 3 bits per element.

**A layout that frees whole blocks.**
vLLM reuses memory only in whole blocks.
If kept bits and dropped bits share a block, dropping bits frees nothing until the kept bits are copied elsewhere.
Molt splits each code into three bit planes, the groups of bits that are dropped together, and stores each plane in its own blocks.
When a demotion empties a block, the block goes straight back to vLLM's free pool, in 0.15 ms at the median for Qwen3-8B.

**One kernel for mixed precisions.**
After a demotion, the pages of one batch hold different precisions.
Molt reads all of them with one decode attention kernel.
A small table of descriptors tells the kernel which bit planes each page still has.
A demotion only edits these tables, so the captured CUDA graph stays valid and is never recaptured.
On an H200, the kernel takes 14 to 27% less time to read INT4 and K4V2 pages than FlashAttention-3 takes for FP8 pages.
It stays within 10% of FlashAttention-3 on INT8 pages.

**A pressure controller.**
Molt keeps vLLM's scheduler and adds three hooks.
When a running request fails to allocate a block, the memory hook demotes other running requests until the shortfall is covered.
If even all of them together cannot cover it, Molt demotes none of them and lets vLLM preempt as usual.
When the average decode step exceeds 60 ms, the latency hook demotes requests before the pool runs out.
Once decoding is fast again, it writes new KV pages at higher precision, one rung at a time.
An admission gate keeps new requests waiting while the average decode step is above 95 ms.
The order in which layers are demoted comes from an offline profile of how much each layer's quantization changes the model's output.

**Deferred verification.**
About 1% of the tokens of a demoted Qwen3-8B request differ from those the INT8 cache would produce.
A token cannot be taken back once the server has sent it, because every later token depends on it.
Some deployments need the exact output, for example for reproducible evaluation.
For them, a variant we call Molt-acc-pref holds the tokens decoded at lower precision instead of sending them.
When it first writes a page, it also keeps a copy of the low-order bit planes in host memory.
When load falls, it copies them back and re-checks the held tokens at INT8 in a normal decode step.
It accepts the tokens up to the first mismatch, replaces the mismatched token with the INT8 result, and decodes on from there.
The same check works for sampled requests, because Molt makes the sampling noise of each token depend only on the request's seed and the token's position.

![Two lanes of tokens. The INT4 lane decodes sum, is, 41. The INT8 verify lane decodes sum, is, 42. The tokens after 41 are dropped, and restored bit planes come back from CPU DRAM through a GPU verify buffer.](deferred-verification.svg "Deferred verification. Tokens decoded at INT4 are held until a verify step re-runs them at INT8 with the dropped bits restored from host memory. The first mismatch (41) is replaced by the INT8 token (42), and the tokens built on it are dropped.")

**A host tier for agents.**
Agent sessions reuse long context across turns through vLLM's prefix cache, which keeps the KV of earlier prompts for later requests that share them.
When the prefix cache evicts a page, Molt can copy it to host memory at its current, usually demoted, precision, so it moves fewer bytes than plain offloading.

## How we evaluated it

**Hardware and software.**
Most runs use one NVIDIA RTX PRO 6000 Blackwell Max-Q with 96 GB of memory.
We repeat the main runs on an H100 and an H200.
Every system runs on vLLM 0.26.0 with PyTorch 2.11 and CUDA 13.0, on one GPU per run.

**Models.**
Qwen3-8B with FP8 weights is the main model.
We also run Qwen3-4B, DeepSeek-R1-Distill-Llama-8B, Qwen1.5-1.8B and Ouro-1.4B.
Qwen1.5-1.8B uses multi-head attention.
Ouro-1.4B is a looped model that keeps a separate KV cache for each pass through its layers, so it stores four times the KV per token of Qwen1.5-1.8B.

**Workloads.**
Two workloads replay the arrival times of production traces, the Azure LLM inference trace for code and BurstGPT.
Both traces predate reasoning models, so we keep their arrival times and send prompts from the MLPerf DeepSeek-R1 benchmark at those times.
Each model writes its own reasoning output with greedy decoding, up to 8,192 tokens for Qwen3-8B and 4,096 tokens for the others.
Qwen1.5-1.8B is not a reasoning model, so it serves LongWriter prompts with their reference output lengths instead.
Each trace runs as a staircase of three 1,000-second steps.
The steps start at the rate where stock FP8 begins to preempt and rise to 1.2 times that rate.
We score the requests that arrive after the first 300 seconds of each step.
The third workload replays one week of recorded agent sessions from FreeInference.
Each session sends its next turn only after the previous response returns and the recorded tool time has passed, so later turns reuse earlier context.

**Baselines.**
All systems get the same KV memory in bytes.
Stock vLLM runs with BF16, FP8, INT8 and TurboQuant KV.
On the agentic workload it also runs FP8 with vLLM's CPU offloading and 64 GiB of host memory, the same amount that Molt's host tier uses.
We ported MorphServe, KVTuner, Kitty and R-KV to vLLM 0.26.0 following each paper's description.

**Metrics.**
A request meets the SLO if its time to first token (TTFT) is at most 2 s and its mean TPOT is at most 100 ms.
Requests that the admission gate holds back count as misses if their first token comes after 2 s.
The 100 ms bound is the MLPerf server limit for Llama-3.1-8B, a model of the same size as ours.
Our main quality metric is the KL divergence between each system's next-token distribution and that of BF16 KV.
We prefer it to task accuracy, because compressed models can keep their accuracy while many individual answers flip between right and wrong (Dutta et al., NeurIPS 2024).
We compute it over 35,568 positions of four long reasoning traces, feeding the same tokens to every system.
For Molt and MorphServe, whose precision changes during a run, we weight the KL of each precision state by the share of KV the run held in that state.
We also measure exact-match accuracy on the 404 MLPerf DeepSeek-R1 items.

## Results

**Fewer SLO violations than FP8 in every combination.**
Across the 15 combinations of five models and three workloads on the RTX PRO 6000, Molt misses the SLO for fewer requests than FP8 in all 15.
Its KL divergence to BF16 KV is also lower than that of FP8 in all 15.
On average Molt misses the SLO for 10.4% of requests, against 22.8% for FP8 and 93.8% for BF16.
On Qwen3-8B with Azure code at the two lower load steps, it misses the SLO for 7.5% of requests, against 29% for FP8 and 33% for MorphServe.
On the agentic workload it misses the SLO for 1% of Qwen3-8B requests, against 27% for FP8 that offloads to the same amount of host memory.
In all 20 combinations we measured on the three GPUs, no compared system has both fewer SLO violations and a lower KL divergence than Molt.

![Six panels of KL divergence against the share of requests that miss the SLO, for Qwen3-8B, Qwen1.5-1.8B and Ouro-1.4B on Azure code and the agentic workload.](rtx-grid.svg "SLO violation against output quality on one RTX PRO 6000. Lower left is better. The black line is the Pareto frontier, and the dashed grey line is the run-to-run KL of BF16 itself. An asterisk marks a run with engine stalls. Six of the 15 combinations are shown. For Qwen3-8B on Azure code the highest load step is left out, because no system meets the SLO for 90% of requests there.")

**Rising load.**
We ran Qwen3-8B on both traces through five load steps between 1.15 and 1.38 requests per second.
Averaged over the steps and both traces, Molt meets the SLO for 2.0 times as many requests as FP8 and up to 11 times as many as BF16 and INT8 KV.
It never preempts a request, while FP8 preempts more than a thousand times per step from the second step on.
At 1.27 requests per second FP8 meets the SLO for no request, while Molt still meets it for 91% of requests on Azure code.

![Two panels of SLO attainment against request rate for Azure code and BurstGPT.](load-steps.svg "SLO attainment of Qwen3-8B on one RTX PRO 6000 as load rises in five 1,000-second steps, with the backlog of each step carried into the next. Rates are given as a percentage of 1.27 requests per second.")

**Other GPUs.**
On an H100, Molt has fewer SLO violations than FP8 in all ten combinations of model and trace.
For Qwen3-8B, it misses the SLO for 2% of requests against 40% on Azure code, and 0% against 22% on BurstGPT.
On an H200 serving Qwen3-8B on the agentic workload, Molt without its host tier meets the SLO for 99% of requests, against 49% for FP8 with offloading and 42% for FP8.

**Task accuracy.**
On the 404 MLPerf items, held at one format and without load, no rung of Molt, down to K4V2, is distinguishable from BF16 on any of the four reasoning models.
Every paired 95% confidence interval against BF16 contains zero, and the intervals are about 3 to 5 points wide on each side.
We also scored the requests that both Molt and FP8 completed in six pairs of loaded serving runs and paired them by request.
The exact-match accuracy of Molt is within −1.4 to +0.3 points of FP8 in all six pairs, and five of the six confidence intervals contain zero.
Demoted requests change their final answer about as often as switching from FP8 to INT8 KV does.
For scale, two runs of FP8 already disagree on 11 to 17% of answers because of batching.

**Why demotion wins.**
A demotion stalls the demoted request by less than 1 ms at every context length, because the request keeps decoding on the bits that remain.
Re-quantizing a request by copying is also fast, at 1.3 to 7.6 ms, but it must allocate the new blocks before it can free the old ones.
To free 1.2 GB from a 32K-token request, the copy first needs 1.5 GB of free memory, which the pool lacks exactly when it needs to reclaim.
A demotion frees the same 1.2 GB in place in about 4 ms.

**Exact outputs under bursts.**
We built a bursty load from the Azure code trace.
It repeats three cycles of a 6-minute burst at 1.39 requests per second and an 18-minute light phase at 0.57 requests per second.
Molt-acc-pref meets the SLO for 99.6% of requests while every output stays identical to that of the INT8 engine.
Exact serving with BF16 or INT8 KV collapses after the first burst, because both fill their pools and can only preempt.
We also tested exactness directly with vLLM's batch-invariant kernels and demotions injected at random steps.
All 300 test requests produced outputs bit-identical to the uninterrupted INT8 engine, with greedy decoding and with sampling at temperatures 0.6 and 1.0.

![Three stacked panels over time. Arrivals per minute with bursts and light phases, preemptions per minute, and the share of requests that meet the SLO for Molt-acc-pref, FP8, BF16 and INT8.](dv-bursts.svg "Molt-acc-pref under bursts that the GPU can absorb (Qwen3-8B, one RTX PRO 6000). (a) Arrivals per minute. (b) Preemptions per minute. (c) Share of requests that meet the SLO.")

**Ablations.**
We changed one component at a time on Qwen3-8B.
With demotion turned off, Molt at its INT8 base meets the SLO for 17.9% of requests on Azure code.
FP8 meets it for 30.5%, and full Molt for 57.7%.
Without demotion, Molt's decode steps are 15 to 21% longer than FP8's at the same batch size, so its gate holds requests back and they miss the TTFT bound.
Adding Molt's admission gate to FP8 does not stop FP8's preemptions either, because the gate cannot know how long an admitted request will grow.
The gain therefore comes from changing the KV datatype at run time, not from the engine or the gate.
For the latency hook, we capped the pool at 70% of its size and ran the middle load step.
Turning on the hook cuts preemptions from 483 to 199 and raises SLO attainment from 65% to 89%.
On the agentic workload the host tier adds 8 to 12 points of SLO attainment.
The demotion order matters for quality too.
At 9, 18 and 27 layers demoted from INT4 to K4V2, the profiled order adds 37 to 79% less KL divergence on top of the INT4 cache than random orders.

**Looser and tighter SLOs.**
We re-scored the Qwen3-8B runs with both latency bounds scaled together.
Even at twice our bounds, no other system meets the SLO for as many requests as Molt does at our bounds.

## Where Molt does worse

- **Fixed 4-bit KV sometimes meets the SLO more often.** In 3 of the 15 combinations, TurboQuant's 4-bit format misses the SLO for slightly fewer requests than Molt. For example, on Qwen1.5-1.8B with Azure code it misses the SLO for 1.9% of requests, against 3.7% for Molt. Its KL divergence in those runs is 5 to more than 300 times that of Molt. On the agentic workload the same format misses the SLO for 29 to 65% of the requests of Qwen1.5-1.8B and Ouro-1.4B.
- **Molt helps little when FP8 rarely preempts.** On Qwen1.5-1.8B with Azure code the pool is large enough, and Molt and FP8 miss the SLO for 3.7% and 4.2% of requests.
- **FP8 with offloading can come close on agent sessions.** For Qwen1.5-1.8B on the agentic workload on the RTX PRO 6000, FP8 with offloading nearly matches Molt. On the H200 it misses the SLO for 11.6% of these requests, against 0.2% for Molt.
- **Molt does not rescue sustained overload.** At the highest load step, 1.38 requests per second, no system meets the SLO for 90% of requests, Molt included. Its deepest rung stores about 1.9 times as many tokens as FP8, so demand beyond that ends in vLLM's preemption again.
- **Tighter SLOs shrink Molt's lead on the traces.** When both bounds are tightened by 10 to 20%, Molt's attainment on Azure code and BurstGPT drops. Its gate is fixed at 95 ms and does not move with the SLO. It never falls below the other systems, and on the agentic workload it meets the SLO for 91% of requests at half of our bounds.
- **Deferred verification needs light phases.** Under sustained pressure there is no idle compute to verify with, and default Molt is the better choice.

## Limitations and threats to validity

- **Repeated trials.** The five-step load staircase and the first ablation block come from one seed. Some Qwen3-8B trace runs average two seeds, and the small-model trace runs are one replay each. We report 95% Wilson intervals on attainment, but not run-to-run spread for every cell.
- **Ported baselines.** MorphServe, KVTuner, Kitty and R-KV are our ports to vLLM 0.26.0, written from each paper's description. They are not the authors' code, and we did not tune them for speed.
- **Fixed-format ablation rows.** In our runs, the prefix cache shared only pages that kept all their INT8 bits. The fixed INT4 and K4V2 rows therefore got no prefix-cache hits. They show the quality cost of a fixed format but do not isolate the benefit of changing precision at run time.
- **Pool sizes.** For the four smaller models we sized the KV pool from the demand of stock FP8, to create real memory pressure, rather than using each card's natural pool.
- **Scope.** Every run uses one GPU, and the largest model has 8B parameters. We measured quality on reasoning tasks and not on long-context retrieval.
- **Timing noise.** Two cards of the same type can serve the same load differently, and running two cells at once on one host slows both. We ran timing-sensitive cells one at a time and compared systems on the same physical card.

## Goals and what changed since the proposal

My proposal on October 28 was a different project in the same research track.
It proposed a vLLM scheduler for voice agents that would use the slack between decoding and audio playback to speculate replies during the user's pauses.
The 75% goal was a validated harness and load sweeps of four baselines.
The 100% goal was a slack-gated scheduler with hypotheses H1 to H3 tested.
The 125% goal was a co-design with speculative decoding on an H100.

Right after the proposal I moved all of my time to the KV memory problem described in this post, which I was already working on in the MadSys group.
I did not build the voice-agent harness or scheduler, so none of the proposal's three goals was reached.

Measured against the same three levels for the new project, the work reached the 100% level and part of the 125% level.

- **75%.** A serving harness on production traces and agent sessions, with measurements of where stock vLLM starts to preempt and what each way of reclaiming memory costs. Done.
- **100%.** Molt against stock vLLM and four ported systems on five models and three workloads, with ablations, a sensitivity study and the ridge-point hypothesis tested. Done.
- **125%.** Other hardware and a co-design. The H100 and H200 runs, the host tier and the deferred verification exactness test are done. A full H100 throughput matrix is not.

## Code and data

The code and the measurements are in [this repository](https://github.com/dale1213/molt-cs2680).
The paper is under submission, so the repository is private for now. The course staff have access.
It contains the Molt plugin for vLLM 0.26.0, the serving driver and scorer, and, for each figure in this post, the measurements behind it and the script that draws it.
There is no public demo.

## AI use

I used Claude Code throughout the project, both as a single assistant and as several agents working in parallel under one coordinating session.
I delegated to it most of the implementation work, including the attention kernel, the ports of the four baselines, the experiment scripts, the figure scripts and first drafts of paper text.
Claude also drafted this post from the paper, and I edited it.
I chose the research direction and the story, decided the design, chose which experiments to run and which baselines to compare against, and rewrote the text.

It misled me in several places.
It once compared runs from two different GPUs as if they were the same.
It also missed at first that two runs sharing one host slow each other down.
It wrote claims that were stronger than the data.
For example, it wrote that Molt beats every system, although TurboQuant's 4-bit format has fewer SLO violations in three combinations.
It also reported a 14-fold gain over a BF16 baseline whose SLO attainment was close to zero.
I caught these by re-scoring the raw records, by running simulated reviewer panels and by checking every number against its source.

Claude Code ran on an Enterprise plan, so I have no dollar figure for this project.
Between October 28 and December 8, the session logs on my main machine record about 94,000 model calls, 110 million output tokens and 32 billion cached input tokens. Sessions on other machines are not counted.
The experiments used about 321 GPU-hours on Harvard's FASRC Cannon cluster.
Of these, 218 were on H200, 44 on A100, 41 on H100 and 17 on RTX PRO 6000 GPUs.
A collaborator ran about 100 more H100-hours on another cluster.
The main RTX PRO 6000 results ran on our lab's own servers, and I did not keep a complete record of their GPU hours there.
The logs that remain show at least 45 GPU-hours.
