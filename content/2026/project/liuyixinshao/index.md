---
title: "For Go-To-Market Tasks, Does an Agent Harness Still Help When the Model Thinks?"
date: 2026-12-06
authors: ["Liuyixin Shao"]
summary: "I designed an agent harness using Claude Sonnet 5.5 for the Sales and Marketing tasks in AutomationBench and compared it with AutomationBench's own runner and Claude Code. With reasoning_effort = none, my harness performed significantly better than the runner; with reasoning_effort = high, the two were almost tied on the final test set."
tags: ["agent-harness", "agent-design", "evaluation", "benchmarking", "reasoning"]
draft: false
toc: true
cover: "harness-architecture.svg"
coverInBody: true
---

My final project focused on Go-to-Market (GTM) tasks in AutomationBench. I designed an agent harness using Claude Sonnet 5.5 for the Sales and Marketing tasks and compared it with AutomationBench's own runner and Claude Code.

The result showed that with `reasoning_effort = none`, my harness performed significantly better than the runner. Ablation showed that the most useful parts of the harness were Read and Record. Check and Re-check also helped, but at a higher cost. While with `reasoning_effort = high`, the harness and the runner were almost tied on the final test set.

<!--more-->

## 1. Problem and Research Questions

### What is a Go-To-Market task?

In a company, GTM stands for go-to-market. Gartner defines a GTM strategy as "a plan that details how an organization can engage with customers."<sup><a href="#ref-1">[1]</a></sup> In this project, GTM tasks refer to daily tasks in a company's Sales, Marketing, or Customer Success teams.

The difficulty of GTM tasks lies in the fact that important information can be scattered across emails, Slack messages, meeting notes, spreadsheets, etc. Rules, updated notes, or exceptions can also be stored anywhere within these places.

Human employees are familiar with their customer and company processes, so they already know how to solve the tasks. Agents, however, lack this background. They have to find these details themselves, as missing even a small detail could cause serious mistakes for the company and the entire task to fail.

### AutomationBench

I use AutomationBench<sup><a href="#ref-2">[2]</a></sup> to test my agent's performance. AutomationBench has 600 public tasks, divided into six domains: Sales, Marketing, Operations, Support, Finance, and HR. Here, I mainly use Sales and Marketing because they are closest to the GTM workflow. Each task provides the agent with a natural language request and a simulated company work environment. The agent needs to find the information in more than 10 business applications and complete the task. Unlike in developing a coding agent, AutomationBench does not provide feedback while the agent is working, and the agent needs to determine task completion itself. The benchmark only checks the final state of applications.

### The gap relative to the closest existing system and my research questions

My baseline was the AutomationBench runner. It's basically a ReAct-style tool-calling loop. My second baseline was Claude Code, a more mature commercial agent. Neither of them is designed around the GTM workflows, policies, and internal knowledge of a specific business unit. Thus, my initial question was simple: with the model remaining unchanged, could a better harness enable the agent to complete more GTM tasks?

Based on this question, I started developing this project on November 14th. Before December 1st, I cannot control `reasoning_effort` for the Claude Sonnet 5.5 model through the course API, so I could only develop the harness according to the default behavior at the time.

Around December 1st, I discovered that this setting was controllable and after that I can directly compare:

- Claude Sonnet 5.5 with `reasoning_effort = none`
- Claude Sonnet 5.5 with `reasoning_effort = high`

I've also seen some recent research on agent harnesses and test-time reasoning. Some studies have found that weaker models benefit more from harnesses (Qian et al., 2026)<sup><a href="#ref-3">[3]</a></sup>. Others have found that even with strong models, additional inference-time control can still improve agent performance (Dahal et al., 2026)<sup><a href="#ref-4">[4]</a></sup>. AutomationBench's own results also demonstrate the importance of reasoning effort, as on the competition tasks, Claude Sonnet 5.5's overall strict pass rate improved from 18.3% with low effort to 44.7% with max effort.<sup><a href="#ref-5">[5]</a></sup> So I added a second research question: when reasoning changes from none to high, how does the performance of runners and harnesses change?

## 2. Harness Design

### Human baseline

Before designing the harness, I completed four AutomationBench tasks myself without using AI, which took a total of 138 minutes. A key takeaway was that I spent 57% to 93% of my time reading the environment, finding rules, and documenting the tasks that needed to be completed before making any initial modifications to any of the applications.

| Domain | Task | By hand | Harness | Runner |
|---|---|---|---|---|
| Sales | Historical win/loss recap | 45 min, pass | 70 s, pass | 34 s, fail |
| Sales | Campaign router | 44 min, fail | 98 s, fail | 48 s, fail |
| Marketing | Conversion tracking | 32 min, pass | 55 s, pass | 45 s, pass |
| Marketing | Social audit | 18 min, fail | 55 s, pass | 31 s, fail |

<figure class="post-figure"><figcaption>Table 1. The four tasks I did by hand, each also run once by the harness and once by the runner with thinking on. By hand: active working time. Harness and runner: wall-clock time.</figcaption></figure>

When manually solving problems, I also found that the benchmark itself has some issues.

The Campaign router task has 14 checks. Two of them cannot pass for anyone because the grader uses the Slack channel name for lookup, but the simulator stores the channel ID. I passed the other 12 checks.

The Social audit task required me to round to two decimal places, so I entered 8.50%, but the grader expected 8.5%. As a result, my manual run failed this check, while the harness passed because it kept the original 8.5% in the sheet.

### Harness Architecture

![Diagram of one harness run: Request, then the four added steps Read, Record, Check and Re-check, then the final state. A loop over Record and Check is labeled "the model calls tools, turn after turn"; an arrow from Re-check back to Record is labeled "fixes, up to 2 rounds".](harness-architecture.svg "Figure 1. One run of the harness. The light red boxes are the four steps the harness adds to the runner's loop. Record and Check repeat on every turn while the model calls tools, and Re-check can send the run back for fixes, at most twice.")

The Runner itself is a ReAct-style tool-calling loop. My harness built on top of Runner retains the same model, tools, and basic loop, and adds four steps based on my experience solving human baselines.

#### ① Read

Important policies or exceptions in a GTM task can appear in many different places. A rule might be in an email, an updated version might be in Slack, a restriction might appear in meeting notes, etc. Therefore, before turn 1, Read will first put the entire workspace into the context, so that the model has the opportunity to see information that the request did not directly mention from the beginning.

#### ② Record

The model may find an important rule early on but forget it later in the workflow. Record allows the model to write task requirements, rules, and plans into a tracker. This tracker continues to display information in each turn. Requirements, rules, and checklist items must quote their sources.

#### ③ Check

Check primarily examines whether an action is appropriate before actually modifying the application. Each write action is tested against the tracker with fixed checks, and then reviewed by a second call of the same model. If the check fails, the action is returned to the agent.

#### ④ Re-check

Re-check primarily examines the final state after the task has ended. Once the model deems the task complete, or if no final check has happened by step 42, the harness rereads the workspace and uses two additional calls of the same model to review the final state. If they find any problems, these problems will be returned to the agent, with a maximum of two rounds of revisions allowed.

## 3. Evaluation

Because the course provided me with a $200 API budget, I ended up randomly selecting 66 AutomationBench tasks, including 33 Sales and 33 Marketing. 4 were used for the human baseline, and the remaining 62 were divided into development, validation, and final test sets.

The main experiment has four conditions:

| System | Thinking off | Thinking on |
|---|---|---|
| Runner | `reasoning_effort = none` | `reasoning_effort = high` |
| Harness | `reasoning_effort = none` | `reasoning_effort = high` |

<figure class="post-figure"><figcaption>Table 2. The four main conditions. The model is Claude Sonnet 5.5 in every cell.</figcaption></figure>

In addition, I also use Claude Code with Claude Sonnet 5.5 (`reasoning_effort = high`) as a baseline.

For the harness, I first developed it using 22 tasks that could be repeatedly opened and rerun. Then, on 10 tasks I never opened, I used only the scores to choose one of two candidate versions. After making the selection, I froze the harness. I then used 10 new unopened tasks for confirmation. I treat these 20 unopened tasks together as the validation set. (Since 10 of the 20 validation tasks are used to select between two candidate harness versions, the validation results may be overly optimistic about the harness.)

![Diagram of the evaluation workflow in four stages: Develop on 22 tasks I opened, then Select on 10 tasks, Freeze, Confirm on 10 tasks, and Test on 20 tasks, all on tasks I never opened. Select and Confirm together form the validation set of 20 tasks.](evaluation-workflow.svg "Figure 2. How the harness was developed and evaluated. Only the 22 development tasks were ever opened. The harness was frozen after one of two versions was selected on 10 unopened tasks, then confirmed on 10 more and tested on 20 new ones.")

The most important metric is the strict task completion rate. A run is considered solved only when all final-state checks pass.

Another metric is the average share of checks passed. Some runs might miss just one check, and the failure could be due to a grader issue or a format mismatch (I've seen this in the human baseline). Therefore, adding this metric helps to show the performance of the harness from a more detailed perspective.

I also reported wall-clock time and API cost, but they were not the main focus of this project.

For the final evaluation, the runner, harness, and Claude Code were each run twice on all 20 test tasks to reduce run-to-run randomness, with no access to the grader or expected final state.

## 4. Results

The main results are shown below.

| System | Thinking | Validation<br>Solved | Validation<br>Avg. Checks<br>Passed | Test<br>Solved | Test<br>Avg. Checks<br>Passed | Time<br>/ Run | Cost<br>/ Run |
|---|---|---|---|---|---|---|---|
| Runner | off | 35% | 74% | 17.5% | 59% | 30 s | $0.21 |
| Harness | off | 60% | 92% | 55% | 86% | 53 s | $0.55 |
| Runner | on | 35% | 77% | 45% | 82% | 42 s | $0.34 |
| Harness | on | 72.5% | 95% | 47.5% | 88% | 90 s | $0.66 |
| Claude Code | on | 40% | 79% | 37.5% | 79% | 31 s | $0.20 |

<figure class="post-figure"><figcaption>Table 3. Main results, 40 runs per cell (20 tasks, 2 runs each). Solved: the strict task completion rate, the share of runs in which every check passes. Avg. Checks Passed: the average share of checks passed per run. Time and cost: mean per run over both task sets, wall-clock time and list prices.</figcaption></figure>

The table below shows the difference in strict task completion between the harness and the runner. The numbers in parentheses are paired 95% bootstrap intervals.

| Thinking | Validation: Harness − Runner | Test: Harness − Runner |
|---|---|---|
| Off | +25 pp (+2.5 to +47.5) | +37.5 pp (+17.5 to +60) |
| On | +37.5 pp (+20 to +57.5) | +2.5 pp (−12.5 to +17.5) |

<figure class="post-figure"><figcaption>Table 4. Harness minus runner in the strict task completion rate, in percentage points (pp). Intervals are paired 95% bootstrap intervals over the 20 tasks of each set, with each task's 2 runs averaged first.</figcaption></figure>

When thinking is off (`reasoning_effort = none`), the harness has a large effect. On the final test set, the strict task completion rate increases from 17.5% for the runner to 55% for the harness, a difference of 37.5 percentage points.

With thinking on (`reasoning_effort = high`), my harness does not have a significant advantage on the final test set. The runner reaches a 45% strict task completion rate on the test set while the harness reaches 47.5%, only 2.5 percentage points higher. The paired 95% bootstrap interval is −12.5 to +17.5 percentage points.

My harness also passes more checks than the runner in both reasoning settings. With thinking off, the harness passes 86% of the checks on the test set, compared with 59% for the runner. I did not include Claude Code in this comparison because it does not provide a completely thought-free setting that is directly comparable to harness with `reasoning_effort = none`. With thinking on, the harness passes 88% of the checks, compared with 82% for the runner, and 79% for Claude Code.

The trade-off is time and cost. The full harness takes longer and costs more than the runner in both reasoning settings.

## 5. Ablation

I also want to know which part of my harness is actually helpful. So I randomly selected 10 out of 20 test tasks in advance: 5 Sales and 5 Marketing, and performed ablation. Below, the results were also coming from 2 runs to reduce randomness.

| System | Read | Record | Check | Re-check | Thinking off<br>Solved | Thinking off<br>Cost | Thinking on<br>Solved | Thinking on<br>Cost |
|---|:-:|:-:|:-:|:-:|---|---|---|---|
| Runner | – | – | – | – | 25% | $0.23 | 50% | $0.38 |
| Harness | ✓ | ✓ | – | – | 65% | $0.22 | 60% | $0.29 |
| Harness | ✓ | ✓ | ✓ | ✓ | 80% | $0.47 | 65% | $0.61 |

<figure class="post-figure"><figcaption>Table 5. Ablation on 10 of the 20 test tasks, 20 runs per cell (10 tasks, 2 runs each). The middle row is the harness with Check and Re-check turned off. Solved: the strict task completion rate. Cost: mean per run at list prices.</figcaption></figure>

Without thinking, simply adding Read and Record increases the strict task completion rate from 25% to 65%, while the full harness reaches 80%. With thinking on, the same pattern appears, but the differences are smaller. The runner reaches 50%, Read and Record reaches 60%, and the full harness reaches 65%.

Therefore, the ablation suggests that most of the harness improvement comes from Read and Record. Check and Re-check may provide some additional improvement, but their contribution appears to be much smaller.

## 6. Conclusion

To answer the question in the title, yes, the harness still helps. However, its additional benefit becomes smaller as the model's reasoning becomes stronger. With thinking off (`reasoning_effort = none`), the harness performs much better than the runner. With thinking on (`reasoning_effort = high`), the runner becomes much stronger, and the two perform almost the same on the final test set.

The ablation experiments show that most of the harness improvement comes from Read and Record. Adding Check and Re-check provides some additional help, but the improvement is smaller and comes with higher cost.

Thus, for this type of GTM task, I think the most important role of the harness is not to make the model "think more," but to help it find the right information and remember it later in the workflow.

## 7. Failure Analysis

Because this project focuses on comparing different agent systems using the same large language model (Claude Sonnet 5.5), I did not introduce other models as reviewers in the Check and Re-check steps. Trajectory analysis showed one clear weakness of the same-model reviewer. In six runs, the reviewer flagged a state that was actually correct. The running agent then made unnecessary changes based on this feedback, changing the correct state to an incorrect state. I also discovered a second type of failure. In some runs, errors did exist in the task state, but the reviewer failed to detect them and allowed the agent to continue running.

One explanation is self-preference bias. Pombal et al. (2026)<sup><a href="#ref-6">[6]</a></sup> found that when a model evaluates its own output, it is more than 50% more likely to incorrectly mark a failed requirement as satisfied than when evaluating another model's output. This is one limitation of my harness.

## 8. Limitations

This project has three main limitations:

- The reviewer uses the same model, which makes the checks less reliable.
- The gap between validation and test may come from random task selection and selection bias. The validation results may be optimistic for the harness.
- Read now puts the entire workspace into the context, which is difficult to scale in a real company.

The last point, and this is what I most want to change next, is that real companies likely have a large number of emails, CRM records, documents, and spreadsheets. A more reasonable approach in the future would be to first find the truly relevant information, rather than reading the entire workspace.

## 9. Proposal Goals and What Changed

In the proposal, I set three goals: 75%, 100%, and 125%.

- The 75% goal was to create a working and reproducible GTM harness and complete baseline and frozen evaluation. I achieved that goal.
- The 100% goal was to achieve a strict task completion score for the harness that exceeds both the same-model AutomationBench baseline and Claude Code. By the proposal's original definition, I achieved this goal on the final test set with thinking on. The harness scored 47.5%, compared with 45% for the runner and 37.5% for Claude Code. However, the difference between the harness and the runner was only 2.5 percentage points, so the advantage over the runner was much smaller than I originally expected.
- The 125% goal was to go beyond the main project. If I reached the 100% goal ahead of schedule and received additional API budget (or had enough budget remaining for more tests), I planned to develop a new harness mechanism and test whether it could outperform the AutomationBench benchmark results of the same model by at least 10 percentage points. However, by the end of the project I had already spent $182.58. (Since I ran each main configuration twice before drawing conclusions, continuing this goal would require more API calls). Thus I didn't achieve this goal.

However, my project later expanded in another direction. After reasoning effort became controllable, I added a comparison between `reasoning_effort = none` and `reasoning_effort = high`, and tested both the runner and the harness under both settings. This change eventually led to the project's key conclusion.

## 10. Repository, Demo, and AI Use

### Repository

<https://github.com/LShao-projects/CS2680/tree/main/final_project> (currently private, accessible only to CS2680 staff)

### AI Use

I was responsible for the proposal, research question, harness design, experiment design, result checking, and final analysis. Claude Code primarily helped me write the implementation, debug the code, organize experiment results, generate figures, and revise wording.

One thing I learned from this course is that the skills and rules must be clearly defined before you can get a coding agent to work. I did this before most of the implementation work, so Claude Code usually executes my instructions very well. But it led me astray early in the framework design process. It wasn't initially designed based on the workflow I used in the human baseline. So I explicitly adjusted the design back to the workflow for Read, Record, Check, and Re-check.

For this blog post, I developed all the ideas and wrote the content myself. I used a translator and Grammarly to help improve my English grammar and wording. The figures and tables used in the blog were generated or formatted with help from Claude Code based on my poster and experiment results. I also used Claude Code to help with the formatting and layout of the blog post.

The course provided a <span>$</span>200 API budget, and I spent <span>$</span>182.58 in total. Claude Code used my existing subscription, so it was not included in this API cost.

## References

1. <span id="ref-1"></span>Gartner. [Go-To-Market Strategy Framework](https://www.gartner.com/en/sales/trends/go-to-market-strategy-framework). Gartner, 2026.
2. <span id="ref-2"></span>Zapier. [AutomationBench: AI Agent Benchmarks](https://zapier.com/benchmarks). 2026.
3. <span id="ref-3"></span>Cheng Qian et al. [AI4AI at Test-Time: Strong-to-Weak Capability Transfer via Harnesses](https://arxiv.org/abs/2608.12307). arXiv:2608.12307, 2026.
4. <span id="ref-4"></span>Paras Dahal et al. [Thinking Before Thinking: Scaling Agentic Inference Through Meta-Reasoning](https://arxiv.org/abs/2609.38147). arXiv:2609.38147, 2026.
5. <span id="ref-5"></span>Zapier. [Claude Sonnet 5.5 AutomationBench Results: 44.7%](https://zapier.com/benchmarks/claude-sonnet5_5-report). 2026.
6. <span id="ref-6"></span>José Pombal, Ricardo Rei, and André F. T. Martins. [Self-Preference Bias in Rubric-Based Evaluation of Large Language Models](https://arxiv.org/abs/2604.06996). arXiv:2604.06996, 2026.
