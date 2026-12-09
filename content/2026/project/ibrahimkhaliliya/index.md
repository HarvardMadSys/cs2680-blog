---
title: "What do we save by making fewer model calls?"
date: 2026-12-08
authors: ["Ibrahim Khaliliya"]
summary: "At eight concurrent runs, my recursive language model threw away 36% fewer calls on scripted programs with a budget on speculation. On a live classification task under the same load, it used every early answer and took longer with the budget."
tags: ["agent-design", "inference", "scheduling"]
draft: false
toc: true
---

In Assignment 4 I tried to save time by shortening the replies my model could generate. It ended up spending 29% *more* time generating. Whenever a reply got cut off, my harness threw it away and asked for it again. I've also spent a lot of time trying recursive language models in harnesses, and for my final project I wanted to ask a related question. What happens if the harness starts working on an answer before the model has even finished writing the code that asks for it? [My earlier post, “rethinking computing”](https://blog.cs2680.com/2026/assignment5/ibrahimkhaliliya/)

One of the programs I ran takes ten lines of text and asks a model for a short summary of each one. There's a `break` after the third line. With ordinary execution the model gets three requests. With speculation turned on it got ten, and seven answers went unused. Which run would you rather wait for? Across five runs of each, one at a time, the version that threw away seven answers took 0.90 seconds at the median. The version that did exactly the work the program asked for took 1.45.

## How can a loop make a call on an iteration it never reaches?

A recursive language model (RLM) can keep a long document in a Python variable. The main model writes code to inspect it, pick pieces out, and ask another model questions about them. Ordinarily the interpreter waits for the main model to finish writing, then runs the code. Alex Zhang's speculative programmatic tool calling (sPTC) takes advantage of that wait. As the code streams in, the runtime tries out the part it can already see. As soon as it can work out the arguments to a call, it can send the request. If the finished program asks for the same thing, the answer may already be waiting. [Recursive Language Models](https://arxiv.org/abs/2512.24601) · [Speculative Programmatic Tool Calling](https://alexzhang13.github.io/blog/2026/spec-ptc/)

![Ordinary execution made three calls and took 1.45 seconds. Eager speculation made ten, used the first three answers, and took 0.90 seconds.](early-break.svg "Figure 1. The loop stops after line three in both versions. Each box is one line of input. The times are medians from five runs per mode.")

Zhang reported speedups generally around 1–1.2× on long-context tasks with a 30B model and eight H100 GPUs. The ten-line loop comes from his test suite. I reproduced its call counts and those of a second loop that changes its inputs as it goes. My question was whether, on a single GPU shared by several tasks, I could keep enough of that head start while freeing the server from work whose answer nobody uses. My proposal put two numbers on it. At four and eight concurrent runs, I wanted 20% less wasted computation and a 15% reduction in p95 latency, the time by which 95% of runs finish. [Zhang's measurements](https://alexzhang13.github.io/blog/2026/spec-ptc/) · [Upstream benchmark programs](https://github.com/alexzhang13/spec-ptc/tree/9b78b7d/benchmark/suite)

## How far ahead should the harness run?

What first made input length interesting to me was a trial with stand-in model servers. Ten unused calls on a long input carried more prompt text than 188 unused calls on a shorter one. A wasted call might contain a sentence or a substantial piece of a document. Counting each as one request hides that difference.

I used the limits already in the runtime. Its default, which I'll call *eager*, allows up to 64 early launches per turn and 16 running at once. My version chooses a budget once, when it sees the task. Assuming a call takes about a tenth of the input, how many such calls would put roughly 120,000 characters at risk? That gives 15 launches per turn for a 76,803-character input and four for a 316,769-character input, with the rule bounded between four and 32. The ten calls in the opening example all fit under the cap of 15. My budget launched all ten and threw away the same seven answers.

The same budget limits how many early calls can run at once, up to 16. Both modes use the runtime’s 120,000-character allowance for calls in flight. A single oversized call can still run because the runtime charges at most 120,000 characters for any one call. If the program needs a call the launch budget held back, it can still make it in the ordinary way. Qwen3-8B translated the specified rule into a Python function once. The running system only has to evaluate that function. [Upstream implementation](https://github.com/alexzhang13/spec-ptc/blob/9b78b7d6ceeaf8afd1557c4e3a999ce653fc0e17/src/engine/speculation.py#L363-L374)

The first difficulty was finding waste to measure. In the pilot and its follow-up runs, just one of 458 early launches went unused, and a single run accounted for 322 launches. So I ran two kinds of experiments. In the first I could replay the same program with speculation on or off. In the second I let the model write the code and checked whether the same failures showed up.

## Fewer calls bought less time than I expected

For the controlled experiment I streamed 16 Python programs at a fixed pace. Seven came from the upstream sPTC and RLM projects. Some used every answer. Others broke out of a loop, changed a later call's input, or ended before a code block closed. Only the main model's text was scripted. Qwen3-8B still generated the answers to the calls on an 80 GB H100, using vLLM 0.34.0 and a 512-token reply limit. I ran each program five times in each mode with up to one, four, and eight runs in progress. The three modes were ordinary execution, eager speculation, and speculation with my budget.

I added counters to the runtime to follow each early call through a turn. Did the program use the answer? Did the call finish without anyone using it? Or was it still in the queue when the runtime dropped it? Only the second case counts as *unused* here. I checked request totals against the model server’s logs. The call counts and prompt lengths are exact. Output tokens are harder to assign. When two calls overlap, the client can attribute one call’s token usage to the other.

I timed how long the RLM took to return. Each p95 pools 16 programs across five repetitions, or 80 runs per mode and load. The percentages give the change from eager speculation to my budget over those same runs.

| Runs at once | 1 | 4 | 8 |
| --- | ---: | ---: | ---: |
| Ordinary p95 (seconds) | 24.2 | 24.0 | 26.2 |
| Eager p95 (seconds) | 25.1 | 33.6 | 40.4 |
| Budget p95 (seconds) | 25.2 | 33.4 | 38.0 |
| Unused calls | −38.9% | −36.5% | −35.9% |
| Unused prompt characters | −36.0% | −51.0% | −20.6% |
| Output tokens attributed to unused calls | −18.3% | −10.8% | −9.7% |

Since my rule uses input length, I wanted to know how much less text the server received in calls whose answers we threw away. At four concurrent runs that fell by 51.0%, and four of the five passes cleared my 20% target. At eight the aggregate saving was 20.6%, but only two passes cleared the target. In one pass the budget actually sent 129% more unused text than eager execution.

What surprised me was how little changed about the calls that got through. At eight concurrent runs, eager speculation discarded 958 of 1,385 completed early answers. My budget discarded 614 of 887. Both work out to 69.2%. I avoided 344 unused calls and gave up 154 useful head starts. Counting calls, I cleared the 20% waste target on every pass at both higher loads. Counting attributed output tokens, I never did. The best p95 improvement was 5.9%, well short of the 15% I had proposed. Ordinary execution gave the lowest p95 at every load on this mix of programs.

![At four and eight concurrent runs, unused calls fell by 30% to 41% in every repetition. Output tokens attributed to those calls ranged from a 5% increase to a 19% reduction.](waste-by-repetition.svg "Figure 2. Each dot compares eager and budgeted execution on one pass through the same 16 programs. The point left of zero is a pass where the runtime attributed more output tokens to unused calls under the budget.")

## Can input length tell me which calls to hold back?

Only two of the 16 scripts used the longest input. In the earlier experiment I presented on my poster, those two accounted for 96.8% of all the prompt text the budget saved. That experiment used three passes per speculative mode, one run at a time, and a longer reply limit of 4,096 tokens. Across all 16 scripts, unused prompt text fell 54.7% while total run time rose 24.8%. A few long, variable-length replies on those same two scripts drove most of the timing difference.

For the other 14 programs my rule was simply a cap of 15. What if I picked one number and kept it? In the final experiment, with the 512-token reply limit, I tried fixed caps of 15 and four. In three matched repetitions at eight concurrent runs, fixing it at four left only 90 calls unused, against 361 for my rule. It also left just 81 early answers that the program reused, against 167. Adding up the durations of those 48 individual runs gave 402.9 seconds with the fixed cap of four and 527.6 with my rule. Several runs overlapped, so the sums include time they spent running together.

I had selected the rule using these same 16 programs. To see what happened at an input length I hadn't used for tuning, I ran two familiar loops at 153,459 characters. My rule allowed seven calls there. Over five repetitions, unused calls fell from 27 to 24 for the loop that finished its block and from 20 to seven for the loop that left it open. Each loop had the same median runtime under eager and budgeted execution to the nearest tenth of a second, 24.0 seconds for the first and 2.0 for the second.

One of the scripts split 40 questions into ten groups and asked how many questions in each group were about a person. The reply cut off halfway through the line that adds up the counts. Python never executed the block, but the runtime still waited for all ten early calls to finish. With one run at a time the median went from 1.17 seconds with speculation off to 24.62 with it on. My budget allowed 15 launches on that input, so all ten got through and it still took 23.73 seconds. Input length tells the harness something about the cost of being wrong. It tells it very little about whether this particular block will run.

The cost of guessing wrong can go up again if the call starts another RLM. In an earlier experiment, I put four calls in a block that never closed and ran it once per mode at each of two depths. With speculation off, the program made zero calls at either depth. With eager speculation, the four direct model calls consumed 32,038 tokens, counting input and output together. When I let each call start a child RLM, the server had counted **at least 221,298 tokens** when the run reached its 240-second timeout. Two children were still running. In both eager runs the program used exactly zero answers.

## What happened when the model wrote the program?

For the live experiment the main model, RLM-Qwen3-8B, shared the H100 with the model answering its calls. I ran one question from OOLONG, a benchmark where the answer can depend on aggregating information across a long input. The question asked which category was most common in a collection of questions. The prompt told the model to split the questions into 16 chunks, classify them in a batch, then tally the labels. That instruction matters. For a loop that needs all 16 answers, getting a call started early is usually a good bet. [OOLONG](https://arxiv.org/abs/2511.02817)

Across 90 live runs, every call that eager or budgeted speculation launched early was used. With eight runs in flight, the median was 29.8 seconds for eager, 33.9 with speculation off, and 43.0 with my budget. All 16 eager runs returned an answer. Fifteen budgeted runs returned one. The sixteenth reached its iteration limit after 104 seconds and is excluded from that median.

![Live run times at concurrency eight. Medians among runs returning an answer were 33.9 seconds for ordinary execution, 29.8 for eager, and 43.0 for budgeted. An ordinary run returned at 105 seconds. A budgeted run reached its iteration limit at 104.](live-run-times.svg "Figure 3. Sixteen runs per mode on the same OOLONG question, in waves of eight. The cross marks the one run excluded from the medians.")

There was another problem with calling any of this a speedup. Although the experiment was designed to measure timing, I could also compare the recorded answers with the expected label, *abbreviation*. All 89 returned answers missed it. Across the live runs, 1,443 of 1,558 sub-call replies hit the 512-token limit. So 29.8 seconds tells me how quickly this configuration returned an answer on this task. I still don't have a time to a correct answer.

## Where that leaves the proposal

I reached the **75% baseline goal**. I ran the upstream system, reproduced the call counts for two published patterns, and measured time and unused work. Reproducing the published 30B end-to-end speedup remains open. I **partly reached the 100% goal**. The budget, both baselines, the concurrency sweep, and the fixed-cap comparisons all ran. The proposed study was broader, with about 40 OOLONG tasks, 30 synthetic programs, and a scheduler that could use the current load to decide what to launch. My scheduler sees only the input length, which also leaves the **125% goal** of adapting as load changes open.

I deliberately put broken programs in the controlled suite, and replaying the main model's code left the GPU free to serve its calls. The live prompt went to the other extreme and practically specified the program. I'd be careful using either result to predict what happens when a model chooses its own approach on a busy server. Five passes on one GPU also leave considerable uncertainty about the tail, and counting tokens gives me only a proxy for GPU time.

The change I'd most like to test next comes from that unfinished line of Python. Before the reply ends, the runtime has to guess whether the ten counts will be useful. Once it sees the reply end with the block still open, it knows the interpreter will skip the whole thing. The median time just to close that turn, including the wait for the speculative work to finish, was 23.45 seconds. How much of that time could we recover if we canceled the calls the moment we found that out?


## AI use

I'd spent a lot of time experimenting with RLMs in harnesses. I decided which experiments I wanted to run and how I wanted them run, and Claude Code helped me implement and run them. At one point Claude drew a conclusion about an experiment, so I asked whether we had seen the same result across multiple runs. It turned out the conclusion came from a single observation. Given how much the results varied between runs, I wanted to see what happened when we repeated the experiment before deciding whether the hypothesis held.
