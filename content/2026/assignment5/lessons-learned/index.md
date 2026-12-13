---
title: "What 63 Students Learned Building, Racing and Serving Coding Agents"
date: 2026-12-13
authors: ["cs2680-staff"]
summary: "A summary of the 63 Assignment 5 posts. The system around the model decided scores more than the model or the prompt: measure noise first, size concurrency to the KV cache, give the agent facts and hard checks, and stop doomed work early."
tags: ["agent-design", "evaluation", "serving", "caching", "testing"]
draft: false
toc: true
cover: "cover.webp"
coverAlt: "Sixty-three small post cards, threaded into a notebook that shows cache hit rates rising and six icons for the lessons: noise, testing the tests, GPU memory, speed versus time, a simple checked loop, and a compass."
coverCaption: "Sixty-three posts, six lessons. Illustration drawn for this post."
---

## Overview

Across 63 Assignment 5 posts, CS2680 students reached the same conclusion from many directions: **the system around the model decided their scores more than the model or the prompt did.** The gains came from measuring noise, keeping conversations inside the KV cache, giving the agent facts and hard checks, and stopping doomed work early.

Assignment 5 asked each student to write about what they learned across Assignments 2–5. In those assignments they built a coding agent (A2), raced it on a cost-limited API leaderboard (A3), served an open-weight model on one GPU and tuned agent and engine together (A4), and ran the full stack on SWE-style tasks and the 89-task Terminal-Bench 2.0 (A5).

Six lessons recur across the posts:

1. **One run is one sample.** The same submission often moved by 3–7 solved tasks between gradings, so a one- or two-task gain meant little until it repeated. 42 of 63 posts discuss noise or variance.
2. **Local tests and microbenchmarks flattered.** Practice sets saturated, synthetic serving benchmarks missed the agent's prefix reuse, and graders themselves had bugs.
3. **Size concurrency to the cache, not the GPU.** About 20 students independently found that opening fewer tasks at once raised prefix-cache hit rates from 2–61% to 81–98%, and solved more.
4. **A faster call is not a faster run.** Speculative decoding (MTP) and lower time-to-first-token often made whole runs slower by taking KV memory or concurrency.
5. **Simple harnesses, facts and hard checks beat elaborate designs and advice.** Multi-agent planners, same-model reviewers and extra prompt rules rarely helped; rules enforced in code and feedback from real tests did.
6. **The human sets the direction.** Claude Code built and ran most experiments, but unsteered loops tuned small settings, approved their own work and missed bigger changes.

Each section below gives the evidence, with links to the posts it comes from. Numbers are the students' own; most are single runs, which is itself the first lesson.

## Measurement: one run is one sample

The most common lesson was that a single leaderboard run could not tell a better agent from a lucky one. Students who measured their own spread first wasted fewer submissions.

### Identical submissions scored differently

| Student | Same code, repeated | Detail |
| --- | --- | --- |
| [Advikar Ananthkumar](/2026/assignment5/advikarananthkumar/) | 27, 32, 37, 33, 28 of 89 | Five A5 runs of one harness |
| [Zoe Jingyi Liu](/2026/assignment5/zoejingyiliu/) | 10, 7, 7, 8, 9 of 26 | One A4 configuration |
| [Chuqing Qiao](/2026/assignment5/chuqingqiao/) | 17, 15, 13 of 26 | A3; in A5, totals of 32/34/32 hid about 16 tasks flipping |
| [Sebastian Attlan](/2026/assignment5/sebastianattlan/) | 38 and 37 of 89 | Graded twice, with 13 tasks differing |
| [Haoxuan Tang](/2026/assignment5/haoxuantang/) | 21 of 26 tasks flipped | Across nine A3 runs |
| [Jiayi Cora Guo](/2026/assignment5/jiayicoraguo/) | 12 then 6 of 26 | Same A4 zip; an estimated 200 runs needed to detect a half-task gain |
| [Zhuohan Wang](/2026/assignment5/zhuohanwang/) | +2.25 became −0.43 | An A4 gain after 8 runs, re-measured after 54 |

**Measure the spread before judging a change.** [Elias Trapp](/2026/assignment5/eliastrapp/), [Advikar Ananthkumar](/2026/assignment5/advikarananthkumar/) and [Eric Sun](/2026/assignment5/ericsun/) each now run the baseline several times first. [Zhuohan Wang](/2026/assignment5/zhuohanwang/) adds two habits: write a numeric prediction before each run, and pair controls in the same hour so cluster slowdowns don't look like regressions.

**Compare which tasks solved, not only the total.** Two identical A4 runs in [Plumbing, Memory, and the Clock](/2026/assignment5/plumbing-memory-clock/) solved 14 and 15 tasks, with only 11 in common. [Yubo Zhang](/2026/assignment5/yubozhang/) found two scores of 13 with three different solves.

### Local tests flattered

Practice sets were small, reused and easier than the hidden tasks, so local tuning overfit.

- [Nathan Ouyang](/2026/assignment5/nathanouyang/): one version scored 17/25 locally and 2/26 on the leaderboard.
- [Alexander Aghili](/2026/assignment5/alexander-aghili/): 19/25 locally became 8/26; the A5 easy subset scored 13/15 while the hard one scored 3/16.
- [Jeffrey Zhou](/2026/assignment5/jeffreyzhou/): local scores rose from 13/25 to 24/25, but that version did worse on hidden tasks.
- [Jacqueline Pan](/2026/assignment5/jacquelinepan/): context compression won locally, then scored 26 of 89 against 33 before. Pan now keeps held-out tasks for the final check only.
- [Noa Schwartz](/2026/assignment5/noaschwartz/) and [Plumbing, Memory, and the Clock](/2026/assignment5/plumbing-memory-clock/): local tasks differed in shape (CPU limits, turns needed), so they ranked settings wrongly.

### Test the grader and the metric too

- [Sijia Zhao](/2026/assignment5/sijiazhao/): regrading the same A4 patches turned 0/25 into 11/25. The post's conclusion: "evaluation infrastructure is itself a component that needs testing".
- [Sems Polat](/2026/assignment5/semspolat/): every test "failed" in 0 s because macOS lacks `timeout`.
- [Ebenezer Tseh](/2026/assignment5/ebenezer-tseh/): SGLang's cache-hit gauge read 99.87% because it covers only the latest batch; the whole-run figure was 30.8%.
- [Zhuohan Wang](/2026/assignment5/zhuohanwang/): container fixes alone took a run from 5/49 to 36/89, with no agent change.

## Harness: facts, hard checks and knowing when to stop

The harnesses that scored well were usually simpler than the ones their authors first built. What moved scores was giving the model missing facts, enforcing rules in code, checking results against something outside the model, and cutting off work that was unlikely to finish.

### Simple beat elaborate

- [Jeffrey Zhou](/2026/assignment5/jeffreyzhou/): a 4,700-line A3 harness solved 0/5; a \~900-line rewrite solved 3/5, later 4/5.
- [Djordje Ivanovic](/2026/assignment5/djordjeivanovic/): replacing scouts and an expert planner with one conversation per task went from 12/25 to 22/25 locally.
- [Michelle Si](/2026/assignment5/michelle-si/): single-agent A4 runs solved 4–15 in 42–85 min; multi-agent runs solved 0–8 in 91–234 min.
- [Jack Fan](/2026/assignment5/jackfan/): two multi-agent protocols solved 1/5 and 0/5 against 4/5 for one agent.
- [Lance Bae](/2026/assignment5/lancebae/) and [Linus Habetha](/2026/assignment5/linushabetha/) both ranked first in A3 with stripped-down harnesses.

### Give facts, not advice

**Much of what looked like weak reasoning was missing context.** Adding the task's Requirements and Interface sections roughly doubled A2 scores for [Chuqing Qiao](/2026/assignment5/chuqingqiao/) (2 to 6 of 10), [Hang Zhao](/2026/assignment5/hangzhao/) and [Kojo Acheampong](/2026/assignment5/kojoacheampong/) (3 to 6), and [Dylan Tellado](/2026/assignment5/dylan-tellado/) (2 to 7). Dylan's rule: "before adding advice to a prompt, check whether the agent is missing a fact, and give it the fact."

Generic instructions rarely changed behavior. [Jack Fan](/2026/assignment5/jackfan/)'s small model followed an injected "write a new test" rule 0 of 35 times. [Tianyu Wu](/2026/assignment5/tianyu-wu/) found that an appended skill changed the model's next action 0 of 3 times, while a short computed note naming the exact field changed it 3 of 3. [Sebastian Attlan](/2026/assignment5/sebastianattlan/)'s plausible install rule dropped A5 from 38 to 28 solves.

**Put rules in code, not in the prompt.** [Eric Sun](/2026/assignment5/ericsun/): "A rule that lives in a prompt is a suggestion, and a rule that lives in code is a rule." [Nathan Ouyang](/2026/assignment5/nathanouyang/) saw a search rule followed in 0–7% of cases in the prompt; moved into the bash tool, searches fell from 56–59 s to 4–5 s.

### "Done" is a claim

Agents often declared success on wrong fixes, and checks by the same model rarely caught it.

- [Ibrahim Khaliliya](/2026/assignment5/ibrahimkhaliliya/): the model's own tests passed on 35 of 37 incorrect patches.
- [Yubo Zhang](/2026/assignment5/yubozhang/): a same-model reviewer passed 30 of 31 patches, 9 of them unsolved.
- [Linus Habetha](/2026/assignment5/linushabetha/): agent reviewers approved 44 of 44 changes; a later sweep found 60 problems.
- [Chong Zhao](/2026/assignment5/chong-zhao/): agent-written tests flagged correct solutions 70% of the time.
- [William Wu](/2026/assignment5/willyamwu/) and [Jeffrey Zhou](/2026/assignment5/jeffreyzhou/): checks exited 0 without running any tests.

What worked was a signal from outside the model: grader or test feedback ([Denny Cao](/2026/assignment5/dennycao/): fresh graded retries converted 7 of 11), the hidden suite's failing count ([Jack Fan](/2026/assignment5/jackfan/): 1/3 to 3/3), a build gate ([Ylesia Wu](/2026/assignment5/ylesiawu/): blocked 6 of 7 non-building patches), or the diff handed back at `done` ([Tianle Zhou](/2026/assignment5/tianlezhou/): 0/3 to 3/3).

### Retry fresh, and stop early

**Start a failed task over rather than repairing it in the same conversation.** [Nathan Ouyang](/2026/assignment5/nathanouyang/): same-chat retries converted 4 of 46, fresh starts 14 of 40. [Xiangcheng Zhang](/2026/assignment5/xiangchengzhang/): 27 of 37 self-repairs gave the same result. [Ibrahim Khaliliya](/2026/assignment5/ibrahimkhaliliya/)'s resampling solved 13, 13 and 12 against a previous best of 9.

**Set time limits from when solved tasks finish.** [Chuqing Qiao](/2026/assignment5/chuqingqiao/) saw no A5 task solved after 1,385 s. [Vihaan Gupta](/2026/assignment5/vihaan-gupta/) found 30 of 34 solves finished within 11 minutes, and [Shashwat Rai](/2026/assignment5/shashwatrai/) cut a Terminal-Bench run from 80 to 31 min while keeping 28 of 31 solves. [Zhuohan Wang](/2026/assignment5/zhuohanwang/): "A surprising share of my A4 and A5 score came simply from cutting off doomed tasks early."

### Many "model failures" were harness bugs

- Output lost on the way to the grader: plain `git diff` dropped deleted files ([Ebenezer Tseh](/2026/assignment5/ebenezer-tseh/), [Ibrahim Khaliliya](/2026/assignment5/ibrahimkhaliliya/)).
- The task never reached the model: [Aisha Ahmed](/2026/assignment5/aishaahmed/)'s first A5 upload scored 3/89 because prompts had "(none)" blocks; fixed, 34/89.
- Wrong facts about the environment: [Eric Sun](/2026/assignment5/ericsun/)'s network check wrongly reported no internet in 20 of 89 tasks.
- Settings inherited from the last assignment: dollar caps from A3 stopped 15 of 25 A4 tasks early for [Sijia Zhao](/2026/assignment5/sijiazhao/); [Avon Yang](/2026/assignment5/avonyang/)'s <span>$8</span> cap ended the baseline run at 38.8 of 240 minutes; [Holden Schermer](/2026/assignment5/holden-schermer/)'s eight-cent budget gave 0/8 on a self-served model that cost nothing.
- Replies cut off mid-reasoning were read as the end of the run ([Holden Schermer](/2026/assignment5/holden-schermer/): cutoffs in 22 of 66 traces).

## Serving: memory, not compute, set the limit

Serving an agent on one GPU taught the course's clearest systems lesson. An agent resends its whole conversation every turn, so its traffic is long, prefix-heavy and mostly prefill. With every task open at once, the conversations outgrew the KV cache, evicted each other, and the server recomputed history it had already seen. [Yide Bian](/2026/assignment5/yidebian/): "It was a model repeatedly processing its own history."

### Size concurrency to the cache, not the GPU

About 20 students found the same fix independently: open fewer tasks at once, or admit new work only when its context fits. Hit rates climbed to 81–98%, model calls got several times faster, and scores rose.

![Dot chart: for 20 students, prefix-cache hit rate with every task open (2–61%) and with fewer tasks open (81–98%)](cache-hit-rates.svg)

*Hit rates as reported in 20 students' posts; ranges plotted at their midpoint.*

Each student used a different model, GPU and task count, so read each gap on its own rather than across rows.

- [Isaya Rukamya](/2026/assignment5/isayarukamya/): 26 to 5 workers cut median time to first token from 83.3 s to 0.94 s.
- [Eric Sun](/2026/assignment5/ericsun/): at most 12 open tasks took the leaderboard from 2 to 10 of 26. "The fix was not in the server at all."
- [Chuqing Qiao](/2026/assignment5/chuqingqiao/): 8 open instead of 25 cut the median call from 35.5 to 4.3 s and took the run from 10 to 19 solved.
- [Tella Rajashekhar Reddy](/2026/assignment5/tella-rajashekhar-reddy/): "memory sets a cliff, and compute sets the ceiling."

The limit moved with the model. On the hybrid models, recurrent (Mamba) state slots ran out before KV tokens did ([Xiangcheng Zhang](/2026/assignment5/xiangchengzhang/), [Noa Schwartz](/2026/assignment5/noaschwartz/), [Ruyi Yang](/2026/assignment5/ruyiyang/)), and [Yubo Zhang](/2026/assignment5/yubozhang/) found that fixing one bottleneck exposed the next. Host-memory (hierarchical) caching was the other common fix: [Haldun Balim](/2026/assignment5/haldunbalim/) went from 14% to 85% hits and from 1 to 8 of 26.

Fewer open tasks is not always faster overall. [William Wu](/2026/assignment5/willyamwu/)'s median call fell from 21.1 s to 2.4 s, but the run grew from 41.8 to 49.3 min; [Ylesia Wu](/2026/assignment5/ylesiawu/) found that opening all 26 finished in 54 instead of 93 min but solved 4 instead of 10. Students had to pick the point that served their scoring rule.

### A faster call is not a faster run

Multi-token prediction (MTP) speculative decoding sped up single requests in nearly every post that tried it, and often slowed the whole run, because its draft state took KV memory and cut concurrency.

| Student | Single-request gain | Whole-workload result |
| --- | --- | --- |
| [Isaya Rukamya](/2026/assignment5/isayarukamya/) | Inter-token latency 12.6 to 4.6 ms | KV \~391k to 152k tokens; throughput −24.5% |
| [Haoxuan Tang](/2026/assignment5/haoxuantang/) | 160 to 268 tok/s | 5% slower with 10 tasks open |
| [Tianle Zhou](/2026/assignment5/tianlezhou/) | 147 to 249 tok/s | Terminal-Bench 28/89 to 21/89 |
| [Aisha Ahmed](/2026/assignment5/aishaahmed/) | \~87% draft acceptance | Mean request 2.5 to 11.7 s |
| [Yide Bian](/2026/assignment5/yidebian/) | Calls \~23% faster | Run 67.4 min with MTP vs 66.0 without |
| [Elias Trapp](/2026/assignment5/eliastrapp/) | 50% faster alone | \~0.6x at 12 concurrent |

The same held for other local wins: [Holden Schermer](/2026/assignment5/holden-schermer/)'s mixed prefill cut time to first token from 25.6 to 18.3 s but made the batch slower, and [Hang Zhao](/2026/assignment5/hangzhao/)'s server benchmark showed 414 tok/s against 187 tok/s over a whole agent run. A few students made speculation pay by tuning it to their workload ([Lixuan Wei](/2026/assignment5/lixuanwei/) cut Terminal-Bench wall time by nearly a fifth; [Tianyu Wu](/2026/assignment5/tianyu-wu/) shows its gain shrinking from +37% at one request to +2% at six).

### Benchmark the real workload, and design agent and engine together

**Replay real agent calls.** Standard serving benchmarks missed the prefix reuse that makes agent traffic different ([Bintang Dwi Marthen](/2026/assignment5/bintangdwimarthen/): 7.9% cached in the benchmark vs 54.4% on real tasks). [Sebastian Attlan](/2026/assignment5/sebastianattlan/) would have "saved myself several leaderboard submissions" with an agent-shaped benchmark from day one.

**The agent decides what the engine can reuse.** A chat template that dropped earlier thinking broke prefix reuse ([Yide Bian](/2026/assignment5/yidebian/): 10.2M tokens reprocessed), and so did rewriting earlier messages ([Lynnix Zou](/2026/assignment5/lynnixzou/)) or compressing context ([Tianle Zhou](/2026/assignment5/tianlezhou/)). Going the other way, [Tianyu Wu](/2026/assignment5/tianyu-wu/) had the agent tell the engine when a task finished so its cache was evicted first, and [Tianle Zhou](/2026/assignment5/tianlezhou/) scheduled requests so new agents did not evict waiting ones (1,253 s to 365 s).

## Models, tokens and cost

Students found that the right model was the one their harness and hardware could use well, and that spending more on a stronger model or longer reasoning often bought nothing.

### Talk to the model the way it was trained

Several "weak model" results turned out to be format mismatches.

- [Zhuohan Wang](/2026/assignment5/zhuohanwang/): a model nearly dropped went from 19–22 to 48 of 85 once the harness matched its action format. The clue came from reading one transcript in which every task ended with `no_tool_calls`.
- [Tianyu Wu](/2026/assignment5/tianyu-wu/): one checkpoint scored 5–8 of 24 in a custom harness and 22 of 24 in the harness it was trained with.
- [Nathan Ouyang](/2026/assignment5/nathanouyang/) and [Chuqing Qiao](/2026/assignment5/chuqingqiao/): keeping Qwen's earlier thinking in the conversation cut truncated replies and model time.
- [Liuyixin Shao](/2026/assignment5/liuyixinshao/) and [Eric Gong](/2026/assignment5/ericgong/): naming tools the way the model expects removed malformed tool calls.

### A stronger model is not automatically a better agent

On one GPU with a time limit, a stronger dense model could lose to a faster one. [Lynnix Zou](/2026/assignment5/lynnixzou/) measured Qwen3.8's KV footprint at 32 vs 10 KiB per token and 2.5–4x fewer tokens per second. [Isaya Rukamya](/2026/assignment5/isayarukamya/) found it solved 8 more Terminal-Bench tasks but 2 fewer SWE tasks. [Davin Jeong](/2026/assignment5/davinjeong/): "limiting the intelligence of a model often solved more tasks, not less." Others found the opposite once serving was fast: [Haoxuan Tang](/2026/assignment5/haoxuantang/)'s model switch added 15 tasks, more than any harness change, and [Tianyu Wu](/2026/assignment5/tianyu-wu/) went from 31 to 72 of 89 after switching to a stronger checkpoint and the harness format it was trained with. [Eric Sun](/2026/assignment5/ericsun/) states the limit: "a harness cannot make the model more capable than it is."

### Where the tokens and dollars went

**A small tail of long replies dominated.** [Alexander Aghili](/2026/assignment5/alexander-aghili/): 4.5% of calls made 44.5% of output tokens. [Kojo Acheampong](/2026/assignment5/kojoacheampong/): 2.3% of calls made 39% of output. [Hang Zhao](/2026/assignment5/hangzhao/) and [Yiwen Zhou](/2026/assignment5/yiwenzhou/) saw capped replies take 27% and 44% of model time. Capping too hard backfired, though: Aghili's 512-token cap raised time per solve from 14.1 to 20.7 min.

**Thinking competes with turns.** [Advikar Ananthkumar](/2026/assignment5/advikarananthkumar/): "thinking tokens directly compete with the number of turns an agent can take." [Xiangcheng Zhang](/2026/assignment5/xiangchengzhang/)'s timed-out tasks wrote 2.6 times as many tokens per turn as the rest. [Sebastian Attlan](/2026/assignment5/sebastianattlan/) turned reasoning off in A3 and solved more, faster: "Tokens are free, but time isn't."

**Use the expensive model selectively, if at all.** In the A3 API assignment, the Expert model took most of the spend: 87.8% for [Ebenezer Tseh](/2026/assignment5/ebenezer-tseh/), 94% in [Plumbing, Memory, and the Clock](/2026/assignment5/plumbing-memory-clock/). [Gil Harari](/2026/assignment5/gilharari/) solved more with Expert only as a rescue (4 calls, <span>$0.28</span>) than everywhere (116 calls, <span>$7.13</span>). Expert review cost [William Wu](/2026/assignment5/willyamwu/) <span>$2.63</span>–<span>$3.38</span> per run for the same 11/26 as <span>$1.75</span> without it.

**Keep the conversation append-only.** Rewriting earlier messages invalidated cached prefixes; fixing it cut [Lynnix Zou](/2026/assignment5/lynnixzou/)'s cost per solve from <span>$0.33</span> to <span>$0.23</span> while solves rose. [Kojo Acheampong](/2026/assignment5/kojoacheampong/) had 98.7% of tokens cached and an 86% cost reduction.

## Working with coding agents

Most students built and ran their experiments through Claude Code, often with subagents or overnight loops. Their posts agree that the agent was a strong research assistant and a poor research director.

**Unsteered loops polish parameters.** [Linus Habetha](/2026/assignment5/linushabetha/)'s autonomous A5 loop made 12 uploads, all settings changes, and stalled at 27–34 on Terminal-Bench; once told to think bigger, it reached 37, then 41. [Nathan Ouyang](/2026/assignment5/nathanouyang/) watched ten versions tweak the same retry logic. [Ketan Raghu](/2026/assignment5/ketan/)'s A4 subagents spent about 5.4M output tokens on strategies that all hit the same concurrency bottleneck. [Lixuan Wei](/2026/assignment5/lixuanwei/) fixed this by sampling broadly first: 216 ideas logged, 144 tested, 68 adopted.

**The agent finishes tasks but does not question them.** [Jiayi Cora Guo](/2026/assignment5/jiayicoraguo/): the three moves that changed results all came from Guo's own questions. [Denny Cao](/2026/assignment5/dennycao/)'s A3 40-call cap, which solved 0 of 26, was Claude's suggestion. [Yubo Zhang](/2026/assignment5/yubozhang/): "Giving Claude a detailed plan does not make the plan correct." [Felix Wang](/2026/assignment5/felixwang/) calls the split between the agent's autonomy and the human's "taste" the biggest takeaway.

**Demand evidence that a change ran.** [Noa Schwartz](/2026/assignment5/noaschwartz/)'s automated driver credited a "16/25" patch to a class the model never used. [Sam Gallaudet](/2026/assignment5/samgallaudet/) now decides up front what evidence would be convincing, "instead of letting Claude propose how to measure its own work." A run in [Plumbing, Memory, and the Clock](/2026/assignment5/plumbing-memory-clock/) labeled "thinking off" had quietly bundled other config changes.

**One change at a time, with a log.** Bundled changes cost [Liuyixin Shao](/2026/assignment5/liuyixinshao/) (12 to 3 of 26), [Sam Gallaudet](/2026/assignment5/samgallaudet/) (13 to 8) and [Maher Harp](/2026/assignment5/maherharp/) (fifteen changes, 9 of 26), with no way to find the cause. [Haoxuan Tang](/2026/assignment5/haoxuantang/) shows the other side: an untested A4 bundle fell from 9 to 1, while an A5 bundle of individually tested changes rose from 42 to 50. [Michelle Si](/2026/assignment5/michelle-si/): "One lever at a time! One lever at a time! One lever at a time!" Change logs, a HISTORY.md and short sessions with a CLAUDE.md helped [Sam Gallaudet](/2026/assignment5/samgallaudet/), [Lance Bae](/2026/assignment5/lancebae/) and [Lynnix Zou](/2026/assignment5/lynnixzou/) keep track.

**Long-running loops need alarms.** [Linus Habetha](/2026/assignment5/linushabetha/)'s tunnel was down for 119 hours without notice, a chat "auto-approve" left [Jiayi Cora Guo](/2026/assignment5/jiayicoraguo/)'s run idle for 8.5 hours, and a sleeping laptop cost [Advikar Ananthkumar](/2026/assignment5/advikarananthkumar/) the last two A5 gradings.

## Advice for anyone working on agents

Asked what they would do differently, students converged on a short list. Most items are about measuring before building.

1. **Run the baseline two or three times before changing anything**, and record which tasks passed, not only the total ([Chuqing Qiao](/2026/assignment5/chuqingqiao/), [Eric Sun](/2026/assignment5/ericsun/), [Sebastian Attlan](/2026/assignment5/sebastianattlan/)).
2. **Write down what a change should do before running it**, and change one thing per submission ([Zhuohan Wang](/2026/assignment5/zhuohanwang/), [Advikar Ananthkumar](/2026/assignment5/advikarananthkumar/), [Plumbing, Memory, and the Clock](/2026/assignment5/plumbing-memory-clock/)).
3. **Build local tests that look like the leaderboard**, and keep held-out tasks you never tune on ([Jacqueline Pan](/2026/assignment5/jacquelinepan/), [Sijia Zhao](/2026/assignment5/sijiazhao/)).
4. **Benchmark the server by replaying your own agent's calls** at real context sizes and session counts ([Sebastian Attlan](/2026/assignment5/sebastianattlan/), [Tella Rajashekhar Reddy](/2026/assignment5/tella-rajashekhar-reddy/)).
5. **Find out what runs out first**: time, cache, budget or turns ([Eric Sun](/2026/assignment5/ericsun/), [Lixuan Wei](/2026/assignment5/lixuanwei/), [Sijia Zhao](/2026/assignment5/sijiazhao/)).
6. **Re-derive every inherited limit** when the model, hardware or benchmark changes ([Chuqing Qiao](/2026/assignment5/chuqingqiao/), [Dylan Tellado](/2026/assignment5/dylan-tellado/), [Holden Schermer](/2026/assignment5/holden-schermer/)).
7. **Record why every run stopped, and read the transcripts** before adding machinery ([Holden Schermer](/2026/assignment5/holden-schermer/), [Sam Chung](/2026/assignment5/samchung/)).
8. **Start with the simplest harness** and add a component only for a failure you have seen ([Jeffrey Zhou](/2026/assignment5/jeffreyzhou/), [Nathan Shiham Alam](/2026/assignment5/nathanalam/), [Elias Trapp](/2026/assignment5/eliastrapp/)).
9. **Own the direction; let Claude Code do the work.** Ask it for testable predictions and raw evidence, and set alerts for long loops ([Yubo Zhang](/2026/assignment5/yubozhang/), [Linus Habetha](/2026/assignment5/linushabetha/), [Sam Gallaudet](/2026/assignment5/samgallaudet/)).
10. **Start early, and keep submitting to the end.** Earlier starts buy more graded experiments ([Ketan Raghu](/2026/assignment5/ketan/)); [Zhuohan Wang](/2026/assignment5/zhuohanwang/) held rank 1 in A3, stopped submitting two days before the close, and finished at rank 23.

## References

All 63 Assignment 5 posts, by author. Each link opens the post on the CS2680 blog.

| Author | Post |
| --- | --- |
| Advikar Ananthkumar | [Practical takeaways from constructing performant harnesses](/2026/assignment5/advikarananthkumar/) |
| Aisha Ahmed | [Notes Between Runs](/2026/assignment5/aishaahmed/) |
| Alexander Aghili | [Wrangling an Agent to Solve Benchmark Tasks](/2026/assignment5/alexander-aghili/) |
| Avon Yang | [Why I Tried Running 12 Tasks at Once](/2026/assignment5/avonyang/) |
| Bintang Dwi Marthen | [Managing Large Language Monkeys](/2026/assignment5/bintangdwimarthen/) |
| Chong Zhao | [Finding a sweet spot between capability and speed](/2026/assignment5/chong-zhao/) |
| Chuqing Qiao | [Design for the constraint: lessons from building, racing and serving a coding agent](/2026/assignment5/chuqingqiao/) |
| Davin Jeong | [Lessons if I revisited Assignments 2 - 5](/2026/assignment5/davinjeong/) |
| Denny Cao | [Lessons From CS2680](/2026/assignment5/dennycao/) |
| Djordje Ivanovic | [Simpler Is Always Better](/2026/assignment5/djordjeivanovic/) |
| Dylan Tellado | [Facts, Not Advice: What I Learned Building Agents in Assignments 2–5](/2026/assignment5/dylan-tellado/) |
| Ebenezer Tseh | [What I Learned by Measuring the System Around a Coding Agent](/2026/assignment5/ebenezer-tseh/) |
| Elias Trapp | [Learning what actually works: Lessons from A2-A5](/2026/assignment5/eliastrapp/) |
| Eric Gong | [Learnings from Iterative Harness and Engine Optimizations](/2026/assignment5/ericgong/) |
| Eric Sun | [Measure before changing the harness](/2026/assignment5/ericsun/) |
| Felix Wang | [From Runnable to Knowing What’s Effective](/2026/assignment5/felixwang/) |
| Gil Harari | [Handpicking Optimizations to Balance Accuracy and Speed](/2026/assignment5/gilharari/) |
| Haldun Balim | [One GPU, one coding agent, and a lot of leaderboard runs](/2026/assignment5/haldunbalim/) |
| Hang Zhao | [A Smaller Agent and an Optimization I Left Out](/2026/assignment5/hangzhao/) |
| Haoxuan Tang | [Lessons from Assignments 2-5: Working with AI Efficiently](/2026/assignment5/haoxuantang/) |
| Holden Schermer | [Why did my agent hand in an empty patch?](/2026/assignment5/holden-schermer/) |
| Ibrahim Khaliliya | [rethinking computing](/2026/assignment5/ibrahimkhaliliya/) |
| Isaya Charles Rukamya | [My AI-gentic Systems Takeaways](/2026/assignment5/isayarukamya/) |
| Jack Fan | [The intricacies of harness and inference server engineering for small models](/2026/assignment5/jackfan/) |
| Jacqueline Pan | [Plan first, protect the KV cache, test twice: what I learned in Assignments 2-5](/2026/assignment5/jacquelinepan/) |
| Jeffrey Zhou | [Thinking from First Principles](/2026/assignment5/jeffreyzhou/) |
| Jiayi Cora Guo | [I spent more time finding out if the Agent got better than making it better](/2026/assignment5/jiayicoraguo/) |
| Justin Liu | [What I Learned from Building a Coding Agent](/2026/assignment5/justinliu/) |
| Ketan Raghu | [Agents are People Too](/2026/assignment5/ketan/) |
| Kojo Acheampong | [The Journey of a Thousand Miles Begins with a Single Step: Learning Harness Design](/2026/assignment5/kojoacheampong/) |
| Lance Bae | [What I've Learned from COMPSCI 2680](/2026/assignment5/lancebae/) |
| Linus Habetha | [Automated Loops Aren't All You Need](/2026/assignment5/linushabetha/) |
| Liuyixin Shao | [My Journey of Learning to Build Better Coding Agents](/2026/assignment5/liuyixinshao/) |
| Lixuan Wei | [What Four Assignments Taught Me About Experimenting on an Agent System](/2026/assignment5/lixuanwei/) |
| Lynnix Zou | [89 Tasks, One GPU: From Agent Engineering to Systems Engineering](/2026/assignment5/lynnixzou/) |
| Maher Harp | [Lessons Learned from Assignments 2 through 5](/2026/assignment5/maherharp/) |
| Michelle Si | [Claude Code & Me](/2026/assignment5/michelle-si/) |
| Nathan Ouyang | [Forty harness versions: Assignments 2–5](/2026/assignment5/nathanouyang/) |
| Nathan Shiham Alam | [KISS - Keep it simple, stupid!](/2026/assignment5/nathanalam/) |
| Noa Schwartz | [So you think you're good at agentic systems? Noa's reflections](/2026/assignment5/noaschwartz/) |
| Ritesh Kanchi | [A balancing act of constraints: lessons learned from the course](/2026/assignment5/riteshkanchi/) |
| Ruyi Yang | [From Assignment 2 to 5: what I learned about optimizing an agent](/2026/assignment5/ruyiyang/) |
| Saba Zerefa | [Lessons in Harness Engineering](/2026/assignment5/sabazerefa/) |
| Sam Chung | [Harness Maxxing](/2026/assignment5/samchung/) |
| Sam Gallaudet | [Trial and Error in CS2680](/2026/assignment5/samgallaudet/) |
| Saul Richardson | [Designing the harness around the model and the task](/2026/assignment5/saulrichardson/) |
| Sebastian Attlan | [Agents Are a Systems Problem, Not Just a Model Problem](/2026/assignment5/sebastianattlan/) |
| Sems Polat | [What I learned building one agent across five assignments](/2026/assignment5/semspolat/) |
| Shashwat Rai | [Five lessons from building, serving and stopping an agent](/2026/assignment5/shashwatrai/) |
| Sijia Zhao | [Lessons from Building and Optimizing Coding Agents](/2026/assignment5/sijiazhao/) |
| Tella Rajashekhar Reddy | [Is the harness the bottleneck for AI agents today?](/2026/assignment5/tella-rajashekhar-reddy/) |
| Tianle Zhou | [How to decide whether a change actually helped my coding agent?](/2026/assignment5/tianlezhou/) |
| Tianyu Wu | [From agent loop to GPU kernels: six lessons from building a coding agent](/2026/assignment5/tianyu-wu/) |
| Vihaan Gupta | [Working Backwards: Starting from the end goal to optimise AI agents](/2026/assignment5/vihaan-gupta/) |
| William Wu | [My Learnings from the past several assignments](/2026/assignment5/willyamwu/) |
| Xiangcheng Zhang | [Counterfactuals about Serving a LLM Agent](/2026/assignment5/xiangchengzhang/) |
| Yide Bian | [What Actually Made My Agent Better](/2026/assignment5/yidebian/) |
| Yiwen Zhou | [Lessons from Building and Optimizing AI Agents](/2026/assignment5/yiwenzhou/) |
| Ylesia Wu | [What I Learned from Building and Evaluating a Coding Agent](/2026/assignment5/ylesiawu/) |
| Yubo Zhang | [Lessons I Learned from CS2680 Assignments](/2026/assignment5/yubozhang/) |
| Zhuohan Wang | [Notes on Building, Optimizing, and Serving Coding Agents](/2026/assignment5/zhuohanwang/) |
| Zoe Jingyi Liu | [Building Better Agents by Questioning What Better Means](/2026/assignment5/zoejingyiliu/) |
| A student from the CS2680 class | [Plumbing, Memory, and the Clock: Lessons from Four Agent Assignments](/2026/assignment5/plumbing-memory-clock/) |
