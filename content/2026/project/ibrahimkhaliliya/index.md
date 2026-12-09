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

I used the limits already in the runtime. Its default, which I'll call *eager*, allows up to 64 early launches per turn and 16 running at once. My version chooses a budget once, when it sees the task. Assuming a call takes about a tenth of the input, how many such calls would put roughly 120,000 characters at risk? That gives 15 launches per turn for a 76,803-character input and four for a 316,769-character input, with the rule bounded between four and 32. The same budget limits how many calls can run at once, up to 16. Both modes also allow at most 120,000 prompt characters in flight. If the program really does need a call the budget held back, it can still make it in the ordinary way. Qwen3-8B translated the specified rule into a Python function once. The running system only has to evaluate that function.

The first difficulty was finding waste to measure. In the pilot and its follow-up runs, just one of 458 early launches went unused, and a single run accounted for 322 launches. So I ran two kinds of experiments. In the first I could replay the same program with speculation on or off. In the second I let the model write the code and checked whether the same failures showed up.

## Fewer calls bought less time than I expected

For the controlled experiment I streamed 16 fixed Python programs at a fixed pace. Some used every answer. Others broke out of a loop, changed a later call's input, or ended before a code block closed. Only the main model's text was scripted. Qwen3-8B still generated the answers to the calls on an 80 GB H100, using vLLM 0.34.0 and a 512-token reply limit. I ran each program five times in each mode with up to one, four, and eight runs in progress. The three modes were ordinary execution, eager speculation, and speculation with my budget.

I counted a call as *unused* if it finished and the program never took its answer. I also counted its input and output tokens, because generating two words takes a different amount of work from generating all 512 tokens. For timing, I measured how long the RLM took to return with the scripted main model. Each p95 below pools 16 programs across five repetitions, or 80 runs. The last two columns show the change from eager to budget.

| Max concurrent runs | Ordinary p95 (s) | Eager p95 (s) | Budget p95 (s) | Unused calls | Output tokens from unused calls |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 24.2 | 25.1 | 25.2 | −38.9% | −18.3% |
| 4 | 24.0 | 33.6 | 33.4 | −36.5% | −10.8% |
| 8 | 26.2 | 40.4 | 38.0 | −35.9% | −9.7% |

At eight concurrent runs I could say that I'd taken 344 wasted calls out of the experiment, from 958 down to 614. I could also say that my budget had taken away 154 useful head starts. Eager execution produced 427 early answers that the programs went on to use. Under my budget that fell to 273. The 20% waste target held in every repetition at both higher loads if I counted calls. It held in none of them if I counted generated tokens. And even the better of my two p95 improvements, 5.9% at eight, fell well short of 15%. Turning speculation off altogether gave the lowest p95 at every load on this mix of programs.

![At four and eight concurrent runs, unused calls fell by 30% to 41% in every repetition. Tokens generated by unused calls ranged from a 5% increase to a 19% reduction.](waste-by-repetition.svg "Figure 2. Each dot compares eager and budgeted execution on one pass through the same 16 programs. Left of zero, the budget generated more unused output tokens.")

One of the scripts split 40 questions into ten groups and asked how many questions in each group were about a person. The reply cut off halfway through the line that adds up the counts. Python never executed the block, but the runtime still waited for all ten early calls to finish. With one run at a time the median went from 1.17 seconds with speculation off to 24.62 with it on. My budget allowed 15 launches on that input, so all ten got through and it still took 23.73 seconds. Input length tells the harness something about the cost of being wrong. It tells it very little about whether this particular block will run.

Fourteen of the 16 programs used the shorter input, so for most of the suite my rule was just a cap of 15. What if I picked one number and kept it? I tried fixed caps of 15 and four. In three matched repetitions at eight concurrent runs, fixing it at four left only 90 calls unused, against 361 for my rule. It also left just 81 early answers that the program reused, against 167. I had selected the rule using these same 16 programs. Running two familiar loops at a new input length exercised a third cap, seven, but it still leaves open which budget would work best for an unfamiliar program.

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
