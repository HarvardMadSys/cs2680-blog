---
title: "What Actually Made My Agent Better"
date: 2026-12-06
authors: ["Yide Bian"]
summary: "From debugging its behavior to serving it on one 32 GB GPU: what actually determined the result across Assignments 2–5, beyond the number I happened to be looking at."
tags: ["agent-design", "serving", "caching", "evaluation", "terminal-bench"]
draft: false
toc: true
---

At one point in this project, my GPU was busy almost all the time, yet most of its work was unnecessary. Later, I made model calls about 23% faster, and the full run did not finish any sooner. Near the end, I increased the space available for cached conversations, then submitted an agent that never even opened twenty of its tasks.

Each forced me to check what actually determined the result, beyond the number I happened to be looking at.

Across Assignments 2–5, I built an agent harness: the program around a language model that gives it a task, runs its tools, returns the results, and decides when to stop. I used Claude throughout to implement changes and inspect records. The changes came out of going through the explanations together, often one question at a time: what had actually been deleted, where the cache entry had gone, and whether a faster call shortened the run. My work was to keep questioning the explanations, ask for measurements that could distinguish them, and decide what to test next. Several useful findings came from following a question beyond the first plausible answer.

The final stage ran Qwen3.6 and then Ornith-1.5, two models of the same 35-billion-parameter architecture, on one RTX PRO 4500 with 32 GB of memory. Both used a compressed, four-bit checkpoint so they could fit. My best Assignment 5 submission solved 45 of 89 Terminal-Bench tasks in 3 hours and 46 seconds. A faster configuration solved 41 in about 1 hour 51 minutes. Those results matter to me, but the path between them taught me more than either score.

## A successful tool call is not a successful task

My early failures were often surprisingly ordinary. An agent could find the function named in a task, implement that function, and still leave the actual behavior broken because it never connected the helper to its caller. It could also spend almost an entire attempt searching, or finish with a confident paragraph after an edit without running the tests.

In Assignment 2, I pushed toward “behavior first, interface second”: reproduce what the task says is wrong, fix that behavior, and then check that the requested names and interfaces exist. Some steps became code rather than suggestions. The harness could refuse an edit until the agent registered a failing check, or refuse to finish until it had tested after its last edit. In one of my own tasks, this caught a regression that an earlier run had left behind.

That was a concrete repair, but it was not proof of a better overall success rate. My seven full runs on the ten provided tasks scored 3, 4, 4, 3, 3, 6, and 3. Another run of the old version could also pass the example. I learned to separate “this failure path is now handled” from “this change makes the agent solve more tasks.”

Assignment 3 added a different constraint: paying for a stronger model. I normally let the cheaper model work first and reserved money for expert rescues. Toward the end, I asked whether a nearly solved task was the best place to spend that money. Across 68 rescues from 37 local runs, the expert succeeded 48% of the time when at most a quarter of the tests were failing, compared with 80% when more than three quarters were failing.

That looked like a routing rule until we broke down the tasks. One repository dominated many of the nearly finished attempts; another task, with only two tests, made the “mostly failing” group look especially rescuable. The percentage was partly a property of the test suite, not a reliable measure of distance from a solution. I kept a conservative budget reserve rather than turning that small table into a general policy.

Later, I would have to question some of the rules I had added here. A check can protect the agent from a mistake. It can also repeatedly demand that the agent repair something that is not wrong.

## My GPU was repeatedly reading the same conversation

Assignment 4 moved the model onto a GPU I controlled. I used SGLang, the serving program that receives model requests and schedules their GPU work. My starting run opened all 25 local tasks. Only seven model calls could be in flight at once, but all 25 tasks kept their own growing conversations. It solved nine tasks in 109.5 minutes.

To understand the problem, it helps to distinguish two parts of a model call. **Prefill** processes the input, including the conversation so far. **Decode** generates the answer one token at a time; a token is a small piece of text. An agent sends its previous conversation again with each new request. The server can avoid much of that repeated work through a **prefix cache**, which reuses computations when the beginning of the new input exactly matches an earlier one. The stored attention keys and values are usually called the **KV cache**.

Over the starting run, the server processed about 37.5 million uncached prompt tokens while generating only 1.2 million output tokens. The overall cache hit rate was 15.8%, falling to roughly 3–6% during much of the run. This was not mainly an agent spending too long running shell commands. It was a model repeatedly processing its own history.

I first tried changing how the model saved its internal state. Then I tried putting a second cache in CPU memory. Neither fixed the low hit rate. The useful step was adding a log for every call. It showed that each conversation initially reused its history, then eventually fell back to exactly the same 1,472-token opening shared by every task.

The live conversations were larger than the cache. Around minute ten they already contained roughly 620,000 tokens, compared with about 391,000 token slots on the GPU, and they kept growing. A task would wait while other tasks made progress; by the time it returned, its history had been evicted. This was cache thrashing: cycling through more data than the cache can retain.

Reducing the number of simultaneously active tasks to seven raised the cached share to 90.9%. That run solved 19 of 25 tasks, although other harness changes and randomness also affected the score. It actually took longer overall than the starting run, because tasks now waited to start. The cache measurement established the mechanism more clearly than the solve count or wall time.

![Share of prompt tokens served from the prefix cache in four selected configurations: 15.8% at baseline with 25 live tasks, 90.9% with 7 live tasks, 95.0% with stable history rendering, and 96.5% with stable history plus a host-memory cache.](cache_reuse.svg "Selected configurations reused more conversation history. These are not isolated comparisons.")

The CPU-cache experiment also required a correction to my own explanation. I initially treated the CPU and GPU capacities as if they simply added together. Reading the allocation and eviction code later showed that the CPU tier kept copies of GPU entries. Its budget was also split between KV history and **recurrent state**: a compact, continuously updated summary of past tokens used by some of this model’s layers. Both have to be retained to reuse a prefix. The first nominal 8 GB host cache added only about 21,000 unique KV-token slots beyond the GPU pool.

With fewer live conversations and a larger 12 GB CPU cache, the result was very different: 96.5% of prompt tokens were cached, and the local run solved 21 of 25 tasks in 48.1 minutes. This happened after the Assignment 4 leaderboard closed. It was a local improvement, not an improvement to my submitted leaderboard result.

## The conversation I stored was not necessarily the input the model saw

Capacity was not the only source of cache misses. I kept asking what happened to the model’s thinking: was it returned by the server, stored by my harness, sent back in the next call, and finally preserved when the server formatted the conversation? Those are four different questions.

The last step turned out to matter. A **chat template** converts the list of user, assistant, and tool messages into the exact input text. Qwen’s template could remove earlier thinking blocks when a new user message appeared. My harness inserted reminders as user messages. A small reminder could therefore change the beginning of a long history that I thought was unchanged.

In one run, 200 affected calls reprocessed 10.2 million tokens, accounting for 81% of all uncached prompt tokens. Even with thinking disabled, the presence or absence of empty thinking blocks could change the rendered history.

I tested preserving those blocks. In the first comparison, the cached share rose from 88.7% to 95.0%, and calls that lost nearly their whole prefix fell from 146 to 45. Average server time per call fell from 9.6 to 8.7 seconds. The solve count did not improve in that pair, so I would not present it as an accuracy gain.

I also tested keeping thinking enabled and returning the model’s reasoning as part of the next request. That run solved 20 tasks in 56.3 minutes, with 94.8% cached. Its reasoning share was much lower than in an earlier thinking-enabled run. Seeing its own earlier reasoning may have reduced repetition, but that explanation was not isolated by the experiment.

The follow-up went beyond watching the hit-rate graph. At my request, we compared successive inputs token by token. In one instrumented run, the previous prompt was an exact prefix of the next one in all 2,267 within-attempt pairs. That gave us a way to stop blaming formatting for every remaining miss and investigate eviction instead.

This changed how I thought about the harness. It was not just choosing tools and writing prompts. It was constructing the input that determined whether the serving system could reuse its previous work.

## Small GPU improvements needed their own kind of evidence

Once the largest cache problems were under control, I continued beyond the original Assignment 4 write-up. The starter tasks were becoming too easy to distinguish configurations, so I used a fixed, more difficult set of 25 public repository tasks for the follow-up. Its scores cannot be directly compared with scores on the original 25 tasks or the leaderboard’s separate 26 tasks.

One useful improvement came from matching GPU execution to the batches the agent actually produced. A **batch** is a group of model requests processed together. A **CUDA graph** records a sequence of GPU operations so it can be replayed efficiently. The default setup had graphs for batch sizes one, two, four, and eight. A batch of five, six, or seven used the graph for eight, with unused rows added.

Recording a graph for every size from one through eight reduced a five-request decode step from 15.9 to 13.7 milliseconds, and a six-request step from 16.6 to 14.5 milliseconds. Across repeated task runs, the graph configuration averaged 13.5 solves in four runs, versus about 12.3 in seven controls. I adopted it for the follow-up, but the measured step-time reduction is stronger evidence than attributing that entire score difference to graphs.

We also examined individual GPU functions, called **kernels**. Some matrix shapes were missing from a fast implementation’s supported list, and small batches could be padded into shapes that it handled efficiently. Another change adjusted the amount of work grouped into a recurrent-state update. Together, these changes reduced decode step time by about 6.5% at production batch sizes two through eight. They became the baseline for later local experiments, but were not included in the final Assignment 5 submission.

There were rejected paths too. A different implementation of one of the model’s internal operations became about 2.7% faster at the decode-step level after a scaling fix, but one variant produced occasional numerical errors far beyond the expected rounding difference. I did not treat speed as sufficient evidence to use it.

This work also exposed a limitation of checking correctness by asking for identical generated text. Even the unchanged server could produce different answers across restarts when instructed to always pick its highest-scoring next token. We therefore compared numerical differences against an unchanged-server control, rather than demanding token identity from a system that did not provide it in the first place.

## Faster model calls did not remove the slowest tasks

The most instructive rejected optimization was speculative decoding. Instead of generating every token with one expensive model step, a smaller draft component guesses several tokens and the full model checks them together. These checkpoints included a multi-token prediction head, or **MTP head**, that could supply the guesses.

My first attempt did not leave enough GPU memory for the cache. Later work made it fit by sharing duplicated model components and using a more memory-efficient way to handle recurrent states during verification. Even then, available KV capacity fell from about 681,000 to 445,000 tokens. I wanted a full-run test, because a faster decoder with a smaller cache might simply move the cost elsewhere.

On the harder local task set, I alternated speculation on, off, on, off:

| Setting | Tasks solved in two runs | Mean seconds per model call | Mean run time |
|---|---:|---:|---:|
| With speculative decoding | 10, 14 | 3.85 | 67.4 min |
| Without speculative decoding | 11, 12 | 5.0 | 66.0 min |

Calls were about 23% faster. The complete run was not. The last tasks to finish were spending substantial time in build and test commands. Those tasks formed the **critical path**: the chain of work that determined when the whole run could end. Making another part of the system faster did not necessarily shorten it. Two runs per side also did not establish an accuracy difference.

Some of the most useful engineering therefore happened outside the model server. A JavaScript test runner saw sixteen host CPUs inside a container limited to one CPU and 4 GB of memory. It started too many workers, ran out of memory, and could hang until the 900-second command limit. A fix that made it respect the container’s CPU allocation let one reproduced command finish 287 tests in 44.8 seconds. A separate broken-pipe fix changed a build command from a 120-second timeout to 3.3 seconds.

These were directly reproduced failures, not guesses that a slow command must be waiting for the network. The fixes were carried into Assignment 5. They did not establish a higher overall solve rate; their clear benefit was removing particular hangs.

Even late in the project, a high aggregate cache hit rate could conceal expensive exceptions. In one instrumented run, just 36 continuation calls—1.4% of them—accounted for 52% of all prefill computation. The evidence pointed toward loss of the model’s recurrent state while a task was running tools. That explanation remained partly indirect, and I did not finish a validated fix before wrapping up.

## Terminal tasks changed the scheduling problem

Assignment 5 added Terminal-Bench: 89 tasks involving system administration, data processing, software, and other work in containers. Success meant leaving the required final state in place. A service might need to remain running; a file might belong outside a repository; an installation might need to continue in the background.

My inherited agent was built around repository patches and intermediate grades. Simply copying it was not enough. It expected old task fields and grading methods, assumed that work happened in a repository, and retained resets for a second model attempt even though both model names now referred to the same local model. I first had to fix the contract: read the actual instruction, respect the task’s time limit, keep one continuing conversation, and leave its work intact.

The early runs then showed an allocation problem. In a roughly seventy-minute local run, failing tasks that stayed open beyond fifteen minutes consumed about 58% of the available task-processing time. All seventeen successful tasks finished within about fourteen minutes, while twenty-two tasks never opened. This motivated a short task cap while other tasks waited. It was a useful scheduling hypothesis from one truncated run, not evidence that no task could benefit from more time.

Concurrency also acquired a different meaning. I use a **lane** to mean one task being actively worked on. Fewer lanes had helped long repository conversations fit in the cache. But the fast Terminal-Bench configuration stopped opening tasks after minute 97. Reducing from ten lanes to eight could leave too little capacity to reach every task before that cutoff.

That happened. The eight-lane submission opened only 69 of 89 tasks and solved 34. Its success rate among opened tasks was about 49%, compared with about 46% for an earlier ten-lane run. Nevertheless, it solved fewer tasks overall because twenty were never attempted. Several changes accompanied the lane reduction, so this was not a clean lane-only experiment. The unopened-task count still made the scheduling failure unambiguous.

An engine microbenchmark had made eight lanes look attractive: more cache space, with nearly the same throughput at eight simultaneous requests. It had not represented the cost of waiting tasks under the full run’s opening deadline.

## A stronger model needed a different budget

Model choice created another budget problem. The switch from Qwen to Ornith kept the same broad model architecture and GPU. The local comparison was encouraging: 33 solves became 42, although the Ornith version also included the hang fixes. On the leaderboard, fast Ornith solved 41 tasks in about 111 minutes, compared with 34 in about 112 minutes for an earlier Qwen configuration. These comparisons suggest improvement, but do not isolate a pure model effect.

When the gain looked smaller than expected, I asked for a deeper investigation rather than accepting “the model is slow.” The logs gave a more specific answer:

| Local Terminal-Bench measurement | Qwen | Ornith |
|---|---:|---:|
| Generated tokens per second, per stream | 57.2 | 63.4 |
| Total generated tokens | 2.33 million | 3.15 million |
| Share of generated tokens used for reasoning | 51% | 77% |
| Replies cut off while still thinking | 39 | 77 |

Ornith was generating faster, but generating more. Calls cut off during thinking consumed about 184 task-minutes across the concurrent tasks without producing an action. Giving a model a fixed output limit was therefore also a time-allocation decision, and the same limit did not have the same effect on both models.

Allowing the accurate configuration more time produced my best result: 45 of 89 tasks in 3:00:46, plus 12 of the separate 26 repository tasks in 1:58:46. The faster Ornith configuration had finished Terminal-Bench in about 1:51 with 41 solves. Neither dominated the other on both time and tasks solved.

![Tasks solved out of 89 against end-to-end minutes for five Assignment 5 leaderboard runs: initial Qwen port 36, eight-task concurrency 34, fast Ornith 41 in about 111 minutes, longer budget 45, and its exact repeat 41.](assignment5_tradeoffs.svg "Assignment 5 results show the trade-off between run time and tasks solved. The dashed connection is an exact resubmission.")

I tested speculative decoding on Ornith as well. At eight simultaneous requests, aggregate decode throughput rose only from 515 to 553 tokens per second, about 8%, below the 15% adoption threshold set before the test. Replayed agent requests did not get faster. Another draft-model approach started successfully but left only about 121,000 KV-token slots. Neither went into the final submission.

Near the end, I also asked the opposite question: what if much of my harness was unnecessary? We tested a minimal version that removed completion gates, reminders, timestamps, and several other controls. On twelve selected local tasks run twice per evaluation, Qwen’s minimal version took about 37 minutes, compared with 53–62 minutes for the full version. It averaged eleven solves out of 24, compared with twelve across three runs of the full version. That was an interesting speed–quality trade-off, not identical performance.

The result did not transfer cleanly to Ornith. One minimal run solved 17 of 24 in 99.2 minutes, while the full version solved 19 in 105.6 minutes. One pair could not establish the value of every rule, but it did not justify replacing the validated submission at the last minute. A harness rule that appeared wasteful with one model could still matter with another.

## The record needed to preserve the corrections

Some of my clearest lessons came from withdrawing an explanation. The CPU cache had not disproved a capacity problem; I had misunderstood its allocation. Speculation had accelerated calls without shortening the run. Eight lanes were not a universally better concurrency setting. In another local run, an apparent collection of time-budget failures was largely a tunnel outage: the model endpoint had disappeared. I excluded that run as a normal model comparison.

I also had to be careful with good results. A heavily instrumented run solved seventeen tasks on the hard set, unusually far above neighboring runs of the same configuration. More logging did not give the model a new capability. I kept it as an observation to investigate, not a new baseline to advertise.

For the final Assignment 5 submission, I returned to the exact compressed package that had produced 45 Terminal-Bench solves and twelve repository solves. The repeat produced 41 and eleven. Two runs do not give a statistical bound on variation, but they are enough to make me cautious about calling a one-task difference an optimization.

The retained records now include the conversations, code versions, experiment notes, and exported run logs. Keeping them together lets me answer a more useful question than “which version scored highest?”: what changed, what did we actually measure, and which part of the explanation survived the next experiment? The unfinished work I would return to is similarly specific—retaining recurrent state across long tool calls, shortening the build-and-test tail, and testing harness controls separately for the model that will actually use them.

## AI use

I used Claude (Claude Code) throughout Assignments 2–5 to implement harness and serving changes, run experiments, and inspect logs and records, as described above. The figures were plotted with a script Claude wrote from my recorded measurements.
