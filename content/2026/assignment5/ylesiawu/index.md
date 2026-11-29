---
title: "What I Learned from Building and Evaluating a Coding Agent"
date: 2026-11-24
authors: ["Ylesia Wu"]
summary: "Over the course of Assignments 2 through 5, I learned how to budget a coding agent, when to spend extra compute, how many tasks to run at once, how to tell whether a change helped, how to check the agent's work before trusting that it's done, and how to choose the run cap from finish times."
tags: ["agent-design", "evaluation", "caching", "llm-serving", "time-budgets"]
draft: false
# cover: "cover.webp"   # optional: a figure to show on the listing
---

Over the course of Assignments 2 through 5, I learned how to budget a coding agent, when to spend extra compute, how many tasks to run at once, how to tell whether a change helped, how to check the agent's work before trusting that it's done, and how to choose the run cap from finish times.

<!--more-->

## 1. Managing the agent’s budget

**Observation with tomlkit #505.** In Assignment 2, I ran the agent on tomlkit #505, one of the tasks it could not initially solve. The agent hit the 100-iteration cap after reverting the whole file nine times. It did not run any tests and left an empty patch.

**What I tried.** To try to address this issue, I added a progress reminder at the 86th iteration, a reply cap of 16k tokens, and a request deadline of 300 seconds. These changes were applied at once in a bundle. After applying these bundled changes, the agent finished the task at the 95th iteration and passed both the target tests and all 286 regression tests. 

**Additional insight.** In Assignment 4, about two-thirds of the turns in the leaderboard runs I examined went to tasks that ended unsolved. In v32, I tried stopping a task after at least 25 minutes if two consecutive gradings showed the same number of failing tests. In my local run, the rule stopped only one task early. The other tasks with two equal failure counts only got their second result when they reached the time cap. On the leaderboard, the run still took 1 hour 35 minutes, the same as the seven runs without the rule (1 hour 31 to 36 minutes), because the rule did not stop the tasks that ended last.

## 2. When to call the Expert model

**Late repair.** In Assignment 3, one run of v14 (agent with one-time Expert model repair attempt) solved 11/26 of the leaderboard tasks and cost about <span>$5.60</span> in total, including an estimated spending of <span>$3.40</span> on the extra Expert model usage. Despite the additional cost, none of the ten previously never solved tasks were solved in that run. 

**Upfront diagnosis.** Starting with v20, Expert investigated the task and made plans restricted to no-edit mode, while Standard was then handed over the investigation results and the plans and made the actual edits. The v20 run solved two previously never solved tasks, but failed to solve six tasks that earlier versions sometimes solved.

**One mistake.** When first implementing Expert diagnosis, the diagnosis turns counted toward the turn cap for mandatory first grading submission, which means the Expert could use up 25 of the 60 turns before the first submission, leaving Standard with fewer turns to make actual edits. To correct this mistake, I moved the diagnosis phase outside the 60-turn budget for first submission while still keeping it inside the 150-turn total turn cap. The revised version solved 18/26 of the leaderboard tasks in its best run. 

## 3. Concurrency, cache pressure, and turns per task

**Concurrency and cache hit.** In Assignment 4, since total run time was a measurement of interest, I initially allowed all 25 tasks to open at the same time. On the basic server, the result was a cache hit rate of 11%, suggesting that there was a lot of eviction and inefficient use of cache resources. Later, going from 25 to 16 open tasks raised cache hit rate from 11% to 50% and dropped median reply time from 72 to 19 seconds. The number of solves increased from 9/25 to 13/25, while the full run took about six minutes longer.

**What I tried next.**

![Assignment 4 local runs on the 25 provided tasks with one server setup (longest-prefix scheduling and a 4 GB host cache), changing only how many tasks were open at once. 12 open: 16 solved, 110.6 min, 5.9 s median reply, 91% cache hits. 16 open: 20 solved, 99.4 min, 8.5 s, 80%. 20 open: 17 solved, 104.1 min, 13.3 s, 66%. All 25 open: 11 solved, 85.8 min, 16 s, 60%.](concurrency.svg "Figure 1. Assignment 4 local runs comparing four concurrency settings with longest-prefix scheduling and a 4 GB host cache.")

With longest-prefix scheduling and a 4 GB host cache, I compared 12, 16, 20, and 25 open tasks. As shown in the figure, having 12 tasks open gave the fastest median replies at 5.9 seconds and the highest cache hit rate at 91%. With 16 tasks open, the agent solved 20 out of 25 tasks, the most among the four settings I tested. Having 25 open finished the full run fastest at 85.8 minutes but with the lowest solve count at 11/25. 

**Additional attempt on higher concurrency.** With 13 tasks open in a local run, the server was processing 5.2 model requests on average. Thus, I thought it might be able to handle more tasks at once. With 26 open on the leaderboard, the run finished in 54 minutes instead of 93, but solves dropped from 10/26 to 4/26. The range of turns per task fell from 30–155 to 10–65, while the server handled roughly 20 aggregate turns per minute at both settings. 

**What I learned.** In the later local runs and on the leaderboard, opening all tasks at once shortened the full run, but the agent solved fewer tasks. Lower concurrency improved cache reuse and reply latency in the local runs. In the later leaderboard comparison, opening more tasks spread roughly the same aggregate turn rate across more tasks, leaving each task with fewer turns. It was important to look at turns per task and number of solves besides reply time and whole-run time.

## 4. What different evaluations tell you

**What I tested.** In Assignment 4, I wanted to see whether changes to the serving engine would help the agent solve more tasks. I had three ways to evaluate the changes: a benchmark that sent a fixed workload to the server, a local full agent run on the 25 provided tasks, and a leaderboard run on a separate set of 26 tasks. I switched to longest-prefix scheduling and added a 4 GB host cache. Longest-prefix scheduling prioritized requests that could reuse more of their cached context. The host cache gave evicted GPU cache entries a place to go in CPU memory so they could be reloaded later.

**What happened.**

| Evaluation | Metric | Before | With longest-prefix scheduling and a 4 GB host cache |
|---|---|---:|---:|
| Fixed-workload benchmark | Completion time | 884 s | 294 s |
| Local agent run | Tasks solved | 13/25 | 20/25 |
| Leaderboard run | Tasks solved | 6/26 | 6/26 |

As shown in the table, the benchmark finished faster and the agent solved more tasks locally. On the leaderboard, the number of solves stayed the same.

**Variation across runs.** In Assignment 3, the same v21 agent scored 11 to 18 out of 26 over seven completed leaderboard runs, with 15 solves in five of them. This example shows how much variation the same agent could have in its task solving results.

**What I learned.** The benchmark could show that the server handled that workload faster. The local run could show what happened when the whole agent used the faster server on one task set. The leaderboard comparison gave me another task set and another observed result. Repeated runs helped me see the noise in measurements for the same agent.

## 5. Checking the work before accepting finish

**What I checked before grading.** In Assignment 4, 9 of 28 wrong patches failed to build, so I added a build gate before most grading attempts in v14. The gate blocked 6 of 7 non-building patches, let through all 4 patches that built but were wrong, and passed all 11 reference patches. On the leaderboard, the agent solved 7/26 before adding the build gate, then solved 9/26 in both v14 runs. 

**What I checked before accepting finish.** In Assignment 5, grading happened after the task ended. I added a review at the agent’s first finish to check what it had done to verify its work. In a smoke run of three Assignment 4 tasks with the Assignment 5 agent, the review found that the agent had no check script on two tasks when it first said it was done. The agent also edited existing tests on all three tasks. This made me look at what the agent had tested, and whether it had rerun its checks after its last edit, before accepting finish.

## 6. Choosing the run budget from finish times

**What I saw in the first run.** In Assignment 5, v1 solved 29/89 of the benchmark tasks in 2 hours 16 minutes. It was one solve fewer than the Accurate baseline requirement  and 16 minutes over the Fast baseline’s time limit. 

![Assignment 5, version 1 on Terminal-Bench: each of 89 tasks plotted at the minute it ended, measured from that task's own start. 29 tasks were solved, 27 of them within 15 minutes and the last at 30 minutes. The 60 unsolved tasks pile up at their own time limits (15, 20 and 30 minutes) and at the agent's 45-minute cap, where 7 tasks ended, none solved.](finish-times.svg "Figure 2. Terminal-Bench task finish times in the v1 run. Each dot is one task, measured from its own start.")

As shown in the figure, measured from each task’s own start, 27 of 29 solves came within 15 minutes, and all 29 came within 30 minutes. None of the seven tasks that reached the 45-minute task cap was solved.

**How I chose the new budget.** I replayed v1’s observed task durations in 2,000 shuffled orders. With a modeled 115-minute whole-run stop, the median was still 29 solves. The replay suggested that I could stop the run earlier and still have enough solves for the Fast baseline. I then set the run budget to 115 minutes and started winding down five minutes before the limit.

**What happened next.** v2 on the leaderboard finished in 1 hour 51 minutes and solved 34/89, meeting the Fast baseline. What made the timing analysis useful was that it gave me a way to choose the shorter budget before I ran v2.

## AI use

I used Claude Code and Codex to help me with building and evaluating my agent, gathering and confirming evidence for this blog post, generating the two supporting figures in this blog post, and helping me iterate with my draft, which includes fact-checking, format fixing, wording edits, and suggesting tags to use.
