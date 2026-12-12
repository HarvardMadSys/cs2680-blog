---
title: "Controlled Propagation for Decentralized Multi-Agent Exploration"
date: 2026-12-08
authors: ["Lynnix Zou"]
summary: "Can a team of identical agents discover more than independent parallel search without predefined task decomposition? I test selective agent-to-agent propagation on scientific discovery and GPU kernel optimization, and examine how useful discoveries spread without forcing the entire team to converge."
tags: ["multi-agent", "agents", "evaluation", "gpu-kernels"]
toc: true
draft: false
---

# More communication is not always better

Imagine eight AI agents working on the same GPU optimization problem. One discovers a mathematical algorithm that reduces the number of multiplications. Another discovers a hardware instruction that makes matrix multiplication faster. A third combines the two approaches, and a fourth improves the combined implementation.

None of these agents was assigned a particular subtask. They started with the same problem and found their own directions. Their cooperation emerged during the search.

This project asks how to make that kind of cooperation happen reliably, without losing the diversity that makes parallel exploration valuable in the first place.

**My hypothesis is that controlling the propagation of findings, rather than maximizing communication, can help homogeneous agents outperform independent parallel search on open-ended tasks.** The idea is to deliver a finding to one agent at a time and give the recipient an opportunity to examine or extend it before the next result spreads further.

The preliminary results are encouraging. On the SciGym experiments, the communicating team reaches an actual score of **0.627**, compared with **0.537** for a shared-log TTC team and **0.492** for independent agents. On four selected KernelBench tasks, selective communication also outperforms independent best-of-four search and broadcast communication in the reported runs, although independent runs repeated later in the same window as the team runs narrowed that lead (Section 9). These are small-scale results, not yet a statistically established benchmark-wide advantage.

## 1. The problem: exploration under uncertain verification

Multi-agent systems often work by decomposing a problem into subtasks. This is a reasonable approach when the structure of the problem is known. It is less natural for open-ended scientific discovery or optimization, where the search space is large, many attempts fail, and it is difficult to predict which direction will eventually pay off.

A group of identical agents can search independently, but they cannot benefit from each other's discoveries. A communicating team can share progress, but communication introduces a different problem: **premature convergence**.

Consider a search landscape with two promising regions. If several agents explore independently, they may reach different parts of the landscape. If they all follow the current highest-scoring solution, they may converge on a local optimum and stop exploring a region that would have led to a better result. This problem is especially important when intermediate feedback is noisy or incomplete. A result that looks best now may be wrong, or it may be correct but offer little room for further improvement.

![Two conceptual search landscapes: independent agents explore separate regions, whereas agents following the current best cluster around a lower peak and leave the higher peak unexplored.](search-landscape.svg)

*Figure 1. Conceptual illustration of premature convergence. The axes show schematic search direction and solution quality; these are not empirical measurements.*

The closest published work is Park et al.'s [Scaling Discovery through Test-Time Communication (TTC)](https://arxiv.org/abs/2609.21032). TTC shows that communicating agents without predefined roles can outperform independent attempts when they have enough compute and can verify progress. It also reports a boundary condition: on Terminal-Bench 2.0, communication improved over a single attempt but did not outperform independent pass@2. The authors identify limited access to useful verification signals as a possible explanation.

Another related system is [Agensh](https://arxiv.org/abs/2609.26781), a decentralized multi-agent harness that supports self-organized task claiming, information sharing, and integration. My project focuses on a different question: how to control the spread of intermediate findings when agents are exploring the same open-ended problem, without relying on an explicit decomposition of the work.

The gap I want to investigate is whether a communication mechanism can preserve diverse search trajectories while still allowing cumulative progress, particularly when a high current score is an imperfect predictor of future discoveries. TTC already demonstrates cooperation without predefined roles; the novelty I am investigating is the **selective propagation policy**, not the absence of predefined roles itself.

A falsifiable prediction is that, at comparable resource budgets, selective propagation should produce better final solutions than independent search or team-wide sharing while preserving more distinct useful discoveries than broadcast communication. If repeated, matched-budget experiments show no improvement, or if the selective team consistently discovers less and produces worse answers, the hypothesis is not supported.

## 2. System design: one inbox per agent

The main change is in the communication mechanism. The intended comparison holds the underlying agents, tools, and compute budget fixed and changes how findings move between agents.

In a shared-log team, a finding is written into a common location that all agents can read. This makes information available immediately to the entire team. Prompt-level rules can encourage agents to avoid blindly copying the leader, but the communication structure itself does not limit the audience.

In my system, each agent has its own inbox. A finding is delivered to a single recipient. If the recipient examines it and produces a new useful result, that result can subsequently reach another agent. Other agents can continue their own exploration in the meantime.

![Shared-log communication sends one finding to three agents. Controlled propagation sends it to one recipient, which may extend it and produce a new finding for the next recipient.](communication.svg)

*Figure 2. Shared-log communication versus selective agent-to-agent propagation. Arrows show the direction of information flow, not a measured network topology. The fourth agent in the selective setting continues exploring independently in this example.*

I call this controlled propagation. It has two intended effects. First, propagation takes time, so agents do not all abandon their existing directions immediately. Second, it can serve as a filter: useful findings may be more likely to be adopted and extended than misleading ones. If that difference persists over several stages, useful findings may spread farther.

Neither effect is guaranteed. An agent can adopt a misleading finding, and an important result can also fail to reach the right recipient. The purpose of the routing policy is to manage this tradeoff.

### Communication policy

The system currently uses four main rules:

1. **When to deliver:** A recipient receives a teammate's findings only when it is stuck, meaning its previous session produced no improvement. An agent that is making progress is not interrupted.
2. **Who sends:** A stuck agent receives notes from the highest-scoring available teammate. Each sender serves one recipient at a time rather than broadcasting to everyone.
3. **What to transfer:** When the score gap is large and at least 45 minutes of the run have passed, the system can transfer the full solution file. Otherwise, it sends notes describing the approach rather than the entire code.
4. **When to pause full-solution transfers:** When most of the team is already close to the best score, the system stops transferring full solutions. Notes can still flow. This is intended to prevent the team from collapsing onto one design.

The distinction between transferring a full solution and sharing a note is important. A full solution lets a recipient start from an existing implementation. A note lets the recipient decide how to incorporate the idea into its own implementation, potentially preserving useful differences.

The inbox also separates message delivery from the agent's reasoning stream. Instead of inserting every teammate's message directly into the output, the agent can inspect its inbox, or receive relevant information at a session boundary. This reduces the risk that an incoming message interrupts ongoing reasoning.

The routing algorithm is still evolving. The current policy is a set of heuristics, not an optimal scheduling algorithm. The design objectives are to distribute information, protect individual exploration time, and preserve diverse search trajectories.

## 3. Evaluation: how do we measure cooperation?

I evaluate the system on two kinds of open-ended workload. The goal is to observe both final performance and the process through which a team reaches its answer.

### SciGym: reconstructing a hidden biological reaction network

[SciGym](https://arxiv.org/abs/2507.02083) is a simulated systems-biology laboratory. An agent interacts with a biological system whose reaction network is only partially known. It can change experimental conditions, observe concentration trajectories, and use the resulting data to propose missing reactions. The task is to reconstruct the underlying reaction network.

This is useful for studying exploration because multiple hypotheses may fit the observations available at a particular stage. More experiments may be needed to distinguish them. The best-scoring intermediate model does not necessarily provide the best direction for discovering the rest of the network.

I report two main quantities for the four-agent comparisons:

- **Actual score:** the reported reaction-reconstruction score of the final answer. Higher is better.
- **Team ceiling:** the score of a hypothetical model containing the union of the correct reactions present in the four agents' final models, with all incorrect reactions removed. This is an oracle diagnostic, not a solution the agents actually produced. It estimates how much useful knowledge the team collectively discovered.

I also report the score contributions attributed to correct findings from teammates, the loss attributed to correct findings that were not merged, and the loss attributed to incorrect findings from teammates. These diagnostics help distinguish exploration from integration. They should not be treated as an exhaustive additive decomposition of the final score or of the gap to the ceiling.

### KernelBench: writing faster GPU computations

[KernelBench](https://proceedings.mlr.press/v267/ouyang25a.html) asks whether AI agents can write more efficient GPU implementations. Each problem provides a PyTorch reference implementation. The agent writes a faster version that must produce numerically equivalent results under the benchmark's correctness checks.

The score is speedup, a dimensionless ratio expressed in multiples of reference execution speed:

**Speedup = reference execution time / optimized execution time.**

A speedup of 5× means the optimized implementation runs in one fifth of the reference execution time. Unlike a purely binary coding task, this workload allows incremental improvements through algorithm changes, memory-access optimizations, and better use of GPU instructions.

The reported workload includes four KernelBench problems: `conv3dasym` (level 1, problem 66: standard 3D convolution with asymmetric input and kernel), `convt2ddil` (level 1, problem 75: strided, grouped, padded and dilated 2D transposed convolution), `convgnmean` (level 2, problem 27: Conv3d, HardSwish, GroupNorm, Mean) and `convbn` (level 2, problem 73: Conv2d, BatchNorm, scaling). The method-comparison table covers three of them, while the team-size and communication comparisons cover all four. One eight-agent `conv3dasym` run is examined in detail.

### Baselines

The primary baselines are independent parallel search and a broadcast or shared-log team. The independent agents use the same harness, prompts and per-agent budget as the team arms, but no messages are delivered; the team result is the best of the N agents (best@4 for four agents). These settings test whether communication helps beyond simply having more attempts and whether selective propagation improves on broad information sharing.

On SciGym, the TTC baseline is the anti-herding protocol from the original TTC repository, unchanged, run in my environment with my model, budget and task text. It is therefore my reproduction of TTC, not the paper's numbers; it differs from the paper's setup in the model and the per-agent budget.

On KernelBench, my team arms start every session fresh from a notes record, while TTC assumes one continuous session per agent with a shared log. Running TTC unchanged would change the session structure as well as the sharing rule, so the main comparison uses a broadcast arm instead: it keeps my session structure and delivers every teammate note, with its file, at the start of each session. It differs from controlled propagation only in who receives what. The method-comparison table (Table 2) also includes the original TTC protocol and Agensh, both run in my environment rather than copied from the original papers.

### Protocol

**KernelBench.** Each run uses one NVIDIA H200, which the four agents share through a check server; a GPU lock runs one check at a time, and compilation runs on the CPU. The software stack is PyTorch 2.9.1 with CUDA 12.8 and Triton 3.5.1 in a Singularity container. A run has 90 minutes of wall-clock time, with no limit on the number of checks and a 120-second GPU timeout per check. A candidate counts only if it passes KernelBench's correctness check (five input sets, `torch.allclose` with atol = rtol = 1e-4), robustness checks (scaled and negated inputs, identically perturbed parameters in both models) and a static check for shortcuts such as reduced precision, `torch.compile` or falling back to PyTorch; a candidate that fails any of them scores 0. Because `convt2ddil` produces an output that is partly zero by construction, its answers are also re-graded with free GPU memory filled with NaN, which catches kernels that leave part of the output unwritten. Timing uses CUDA events: 3 warm-up calls, then 100 timed calls with the first discarded and the L2 cache flushed before each call, on the same inputs for the candidate and the PyTorch eager reference. An agent's score is its best correct check during the run, and a team's score is the best agent's. Final answers are re-graded on an H200 with three fresh seeds, and the median is reported.

**SciGym.** The experiments use five hidden reaction networks. Each agent has a budget of 10 experiments and 60 minutes, and each arm is run three times on each network, 15 games per arm. The score is an F1 over the reactions missing from the partial model (precision = found / predicted, recall = found / true), where a reaction is identified by its sets of reactants and products and a reversible true reaction matches in either direction. This differs from the paper's exact reaction-recovery F1 only in that reversible-reaction rule. Only each agent's last submission is graded, and the team score is the best agent's.

The evaluation includes four-agent comparisons, scaling from one to four and eight agents, a configuration ablation, and a qualitative analysis of message-delivery traces. Every team and baseline agent is GitHub Copilot CLI 1.0.54 running Claude Haiku 5.5. The detailed eight-agent trace is a 90-minute run. On KernelBench, most reported numbers come from one run per setting, so there are no confidence intervals or reliable estimates of between-run variance yet.

The reported measurements are therefore exploratory. In particular, the team-size curves show what happened as more agents were used; they do not by themselves establish a compute-normalized scaling advantage.

## 4. A real run: two different optimizations become one solution

Before looking at aggregate scores, it is helpful to trace a single successful collaboration. In this run, eight Claude Haiku 5.5 agents work on the same `conv3dasym` GPU optimization task for 90 minutes. Four of the eight agents are shown in the following plot.

![Run trace showing the best speedup achieved by four agents over 90 minutes. Agent 2 reaches 5.50 times speedup at minute 32, agent 6 reaches 5.07 at minute 49, agent 8 combines their discoveries and reaches 8.06 at minute 62.9, and agent 7 reaches 8.29 at minute 75.9 and finishes around 8.30.](real-run.webp)

*Figure 3. Trace of the eight-agent `conv3dasym` run. The x-axis is elapsed time (minutes); the y-axis is each agent's best speedup (×). Solid score segments mark the highest of the four displayed agents; dashed segments mark the others. Solid transfer arrows indicate full-file pulls, and dashed arrows indicate note deliveries. The arrow annotations identify the sender and content independently of color. Forty deliveries occurred in total: eight full-file pulls and 32 note deliveries. The four shown transfers contributed to the submitted answer.*

At around minute 32, agent 2 reaches a speedup of 5.50× using WGMMA, a warpgroup-level matrix multiply-accumulate instruction supported by specialized GPU hardware. It improves how efficiently the GPU carries out matrix multiplication.

Meanwhile, agent 6 explores a different direction: the Winograd convolution algorithm. Winograd transforms the convolution so that fewer multiplications are needed. Agent 6 reaches 5.07× at approximately minute 49.

These optimizations operate at different levels. Winograd reduces the number of multiplications; WGMMA improves the efficiency of the remaining matrix operations. They are complementary rather than mutually exclusive, although combining them successfully still requires engineering work.

Agent 8 receives agent 2's implementation and agent 6's Winograd notes. It combines the two ideas and reaches 8.06× at minute 62.9. Agent 7 later receives agent 8's implementation, fixes a race condition, and incorporates agent 6's note about shared-memory bank conflicts. At minute 75.9, agent 7 reaches 8.29×, finishing around 8.30×.

| Agent | Milestone | Elapsed time (min) | Speedup (×) |
| --- | --- | ---: | ---: |
| a2 | WGMMA implementation | 32 | 5.50 |
| a6 | Winograd on Tensor Cores | 49 | 5.07 |
| a8 | Combines Winograd and WGMMA | 62.9 | 8.06 |
| a7 | Race fix and teammate note | 75.9 | 8.29 |
| a7 | Final own-best score | End of run | 8.30 |

The important part is that no agent was assigned a particular optimization technique. The useful division of effort emerged from the agents' own exploration. Communication let them combine discoveries that originated on separate trajectories.

This trace provides a concrete example of composition. It does not, by itself, establish that controlled propagation caused the performance advantage or that a broadcast team could not have discovered the same combination.

## 5. Results on SciGym: separating discovery from integration

| Method | Actual score | Team ceiling | Gain: correct teammate findings | Loss: not merged | Loss: incorrect teammate findings |
| --- | ---: | ---: | ---: | ---: | ---: |
| Controlled propagation | **0.627** | **0.751** | +0.094 | 0.037 | −0.017 |
| TTC team | 0.537 | 0.639 | **+0.235** | **0.031** | −0.052 |
| Independent | 0.492 | 0.698 | 0 | 0.080 | **0** |

*Table 1. SciGym results and team diagnostics for the four-agent teams. Each cell is the mean of three runs. The scores and contributions are dimensionless. The two loss columns use different sign conventions: unmerged loss is a positive magnitude; incorrect-teammate loss is a negative contribution.*

Three observations stand out.

First, the TTC team has the lowest team ceiling, 0.639. One explanation suggested by the observed trajectories is that agents leave their own directions to follow the current best solution, reducing the number of distinct correct reactions discovered. This is consistent with the herding hypothesis, although the ceiling alone does not establish why the difference occurred.

Second, independent agents have a higher team ceiling, 0.698, but their actual score is only 0.492. Their separate searches produce useful discoveries that cannot be combined through communication. The oracle gap illustrates how much potential remains unrealized.

Third, controlled propagation has both the highest actual score, 0.627, and the highest team ceiling, 0.751. Relative to TTC, its actual score is about 16.8% higher; relative to independent search, it is about 27.4% higher. These percentages describe the reported scores, not estimated population effects.

### Where controlled propagation does worse

The diagnostic columns reveal an important tradeoff. TTC gains more from correct teammate findings (+0.235 versus +0.094), and its reported loss from findings not merged is slightly smaller (0.031 versus 0.037). Independent agents also have no loss attributed to incorrect teammate findings, whereas controlled propagation still has a loss of −0.017.

So selective communication is not better on every component of collaboration. It appears to trade some integration opportunities for more independent exploration and less exposure to incorrect shared findings. This is precisely the tradeoff the design is intended to manage.

The ceiling is also a post-hoc oracle construct. It measures the union of correct reactions in final agent models, not every idea ever explored, and it is not evidence that the team could have merged those reactions automatically during the run.

## 6. Results on KernelBench: scaling and communication

The first comparison covers three GPU tasks and four agent-system settings.

| Method | `conv3dasym` | `convt2ddil` | `convbn` |
| --- | ---: | ---: | ---: |
| ReAct | 3.68 | 12.45 | 3.31 |
| TTC | 4.39 | 12.28 | 3.25 |
| Agensh | 3.52 | 12.21 | 3.20 |
| Controlled propagation | **5.57** | **19.79** | **5.12** |

*Table 2. Reported KernelBench speedup (× relative to the reference implementation). Higher is better. The ReAct row is the independent best@4 baseline of Figure 5.*

Controlled propagation produces the highest reported speedup on these three tasks. However, the workload is a selected subset of KernelBench, and the results do not establish superiority over these methods on the full benchmark.

### Does performance improve with more agents?

![Line chart of speedup versus number of agents. All four task lines increase from one to four to eight agents.](scaling.svg)

*Figure 4. Team size versus speedup. Each line represents one selected KernelBench task. Line patterns and marker shapes distinguish the tasks in grayscale. These are reported point measurements, not means with error bars.*

| Task | 1 agent | 4 agents | 8 agents |
| --- | ---: | ---: | ---: |
| `conv3dasym` | 3.67 | 5.57 | 8.31 |
| `convt2ddil` | 13.10 | 19.79 | 21.27 |
| `convbn` | 3.67 | 5.12 | 6.32 |
| `convgnmean` | 13.68 | 16.42 | 19.83 |

*Table 3. Values behind Figure 4, in speedup (×).* 

All four tasks improve from one to four agents and again from four to eight. The magnitude of the improvement varies considerably. For example, `conv3dasym` rises from 3.67× to 8.31×, whereas `convt2ddil` starts from a much stronger single-agent result and reaches 21.27×. These observations motivate studying how communication benefits depend on task structure and available optimization opportunities.

The 8.31× team-size measurement for `conv3dasym` and the approximately 8.30× end point in Figure 3 are recorded separately, and I do not assume they are the same measurement.

### Is the benefit just independent parallel search?

![Grouped bar chart comparing independent best-of-four, broadcast, and controlled propagation on four KernelBench tasks. The controlled-propagation bar is highest for each task.](communication-results.svg)

*Figure 5. Four-agent communication comparison. The y-axis is speedup (×); bar fill patterns identify the three communication settings independently of color.*

Controlled propagation achieves the highest reported speedup on all four tasks in this comparison. In two cases, broadcast actually performs worse than independent search: `convbn` and `convgnmean`. On `convgnmean`, broadcast falls from the independent result of 15.68× to 11.57×. This illustrates why the mere presence of a communication channel is not sufficient to ensure an improvement.

The controlled-propagation advantage is also not uniform: the margin over independent best@4 is relatively small on `convgnmean` (16.42× versus 15.68×). More trials are needed to determine which apparent differences persist at matched budgets.

## 7. Ablation: what should agents share, and when?

I also compare configurations that vary task decomposition, retention or sharing of failed attempts, and how teammate posts enter an agent's context.

![Bar chart of four reported convbn configurations. Task decomposition scores 5.12, failure sharing 5.88, directly printing teammate posts 6.23, and no decomposition, no blanket failure sharing, inbox scores 6.94.](ablation.svg)

*Figure 6. Reported configuration ablation on `convbn`. The y-axis is speedup (×). The numbered configurations are described below; the hatched bar marks the best reported configuration. The comparison is not a full factorial experiment.*

| Configuration as reported | Speedup (×) |
| --- | ---: |
| Task decomposition | 5.12 |
| Share failures | 5.88 |
| Print teammate posts directly in the output | 6.23 |
| No decomposition / no blanket failure sharing / inbox | **6.94** |

*Table 4. Values behind Figure 6.*

The best reported configuration does not explicitly decompose the problem, does not retain and share every failure, and uses the inbox. Compared with the 5.12× decomposition configuration, it reaches 6.94×. The configurations differ in design choices, so I cannot attribute that entire improvement to any one of them.

Three lessons motivated the current design.

**Do not force task decomposition too early.** On an open-ended problem, it is often unclear how to split the search space before any progress has been made. Letting agents discover their own directions can expose opportunities that a predefined task assignment would miss.

**Do not retain every failed attempt.** Most failures are small changes that did not improve the score. A long stream of negative results can add context overhead and make promising exploration look unproductive. In the current policy, the failure history keeps only the five newest entries. I distinguish this bounded history from selectively sharing failed attempts at genuinely new designs, discussed below.

**Do not interrupt reasoning unnecessarily.** Printing teammates' posts directly in the output stream can interrupt an agent while it is following its own reasoning. An inbox lets the agent inspect messages deliberately, or receive them at session boundaries. I suspect this is one reason the inbox helps, but the current ablation does not isolate interruption as the sole causal factor.

## 8. Why can a communicating team beat independent agents without task decomposition?

If every agent starts with the same problem, and we do not explicitly divide the work, why can communication still make the team stronger than independent search?

I have observed two mechanisms in the run traces, and I am testing a third.

### Mechanism 1: composition

Two agents discover useful parts of a solution that do not conflict. A recipient combines the parts into a solution that neither agent produced alone. The Winograd and WGMMA example illustrates this mechanism: one approach changes the algorithm, and the other changes how the computation executes on the GPU.

### Mechanism 2: redirecting exploration toward promising directions

One agent finds a clearly better design while another agent is stuck on a less productive path. The stuck agent switches to the promising design and continues improving it.

This lets the team allocate exploration effort in response to discoveries rather than deciding in advance which directions deserve resources. Because a sender serves one recipient at a time, the rest of the team does not need to switch immediately. The intended balance is to exploit good discoveries without eliminating independent exploration.

### Mechanism 3: retrying a teammate's failed design

The third mechanism is a hypothesis that my traces have not confirmed yet. An agent may discover a new design but fail to make its first implementation competitive. In an independent setting, that idea might be abandoned permanently.

In recent experiments, I also deliver notes about selected failed new designs. The one case I traced in detail did not confirm the mechanism: an agent's first Winograd implementation was 27% slower than its own tuned solution, a teammate retried the design from the note and failed again (1.98 against its own 4.08), and the original author later fixed the design itself.

Why might a recipient succeed where the original author gave up, even though the agents use the same model?

**The recipient is in a different search state.** The original author compares its first implementation of the new design against an already tuned solution. If the new implementation is slower and other directions remain available, the author may decide not to spend more time on it.

The recipient, by contrast, is stuck. Its previous session produced no improvement, and it has no better direction to pursue. The teammate's design may be the most promising option available. The note can also contain implementation details that reduce the cost of trying the idea, and the recipient may have a different existing implementation that provides a better starting point.

Thus, an idea that is not worth pursuing for one agent at a particular moment may be worth pursuing for another. Homogeneous agents do not necessarily have homogeneous search states.

There is an important condition: the recipient must be able to incorporate the new design into its own approach. In cases where recipients could not do so, the design was not rebuilt. A failed note alone is not enough.

This observation also resolves an apparent tension in the ablation. Keeping and sharing *all* failures is different from sharing a small number of failed attempts at genuinely new designs, with enough information to reconstruct them. The first can flood the team with unhelpful history; the second can create opportunities to revisit promising ideas. I do not yet have a controlled measurement showing that selective failed-design sharing improves average team performance.

## 9. Limitations and threats to validity

This project is preliminary. Several limitations matter for interpreting the results.

- **Small sample sizes.** Most KernelBench settings have one reported run, so stochastic agent behavior and run-to-run variation could explain some observed differences. The figures do not report error bars because no verified repeated-trial distribution is available. The SciGym arms have 15 games each.
- **Baselines from a different window.** Table 2 and Figure 5 compare against one early independent run per task. Independent runs that I repeated later, in the same window as the team runs, scored above those early runs on `conv3dasym` and `convt2ddil`, and on the repeated tasks most of the team's lead went away. Those comparisons therefore overstate the advantage over independent search.
- **Selected workloads.** The KernelBench evaluation covers a small set of kernel tasks, not the whole benchmark. The SciGym result likewise should not be interpreted as a benchmark-wide claim without documenting its task set and aggregation.
- **Resource matching.** Team size changes total available agent effort unless the budget is explicitly controlled. GPU contention, token budgets, wall-clock limits, and the cost of reading messages can affect comparisons. The scaling results do not establish that using eight agents is more cost-efficient than using one.
- **Bundled design changes.** The ablation does not isolate each routing rule or establish interaction effects between decomposition, failure sharing, and inbox delivery. A matched, factorial evaluation would provide stronger causal evidence.
- **Proxy measurements.** A high team ceiling is consistent with useful exploration diversity but is not a direct measure of the number of distinct search directions. Current score similarity can also occur when different implementations reach comparable performance, so the pause heuristic may suppress communication unnecessarily.
- **Routing failure modes.** Restricting the audience can delay useful discoveries or prevent them from reaching a compatible recipient. Prioritizing the highest-scoring sender can also hide promising ideas from lower-scoring agents. The stuck-only policy may miss opportunities to combine useful ideas while a recipient is still making progress.
- **Selected traces and failed designs.** The Winograd/WGMMA example illustrates composition, and the one traced failed-design case did not confirm the third mechanism. Neither is a representative sample of all transfers, and their causal contribution and frequency need further analysis.
- **Correctness and verification.** Kernel speedup is meaningful only when the implementation remains correct under sufficiently strong tests and the timing protocol is comparable. SciGym's retrospective oracle cannot be used as an agent-accessible verifier. The two domains differ substantially in the quality of their feedback, and this project has not yet established how the effect changes as verification quality varies.

The next experiment I would prioritize is a repeated, matched-budget comparison among independent search, broadcast, and controlled propagation, across a fixed workload. I would separately vary the propagation fan-out, the stuck-only trigger, and the failed-design policy. In addition to final score, I would measure token and wall-clock cost, message adoption, the diversity of search trajectories, and the fraction of final solutions attributable to distinct agents' discoveries.

That would test whether the proposed mechanisms explain the observed performance differences, rather than merely accompanying them.

## 10. Project goals and what changed

The project has produced a working controlled-propagation team, preliminary comparisons on SciGym and KernelBench, a team-ceiling diagnostic for SciGym, a team-size study, a configuration ablation, and a detailed run trace. The investigation has also expanded from sharing successful findings to the more recent question of when a failed new design can be useful to another agent.

**Proposal milestone:** I reached the 100% goal of my proposal.

## 11. Demo and repository

There is no public demo, and the code repository is not public.

## 12. AI use disclosure

I used ChatGPT to help turn my research notes into this English blog post, to organize the evaluation and limitations, and to draw figures. I supplied the project ideas, the measurements, the original run figure, and the observations about failure sharing and the recipient's search state. The aggregate charts in this post were rendered from my measured values rather than from invented numbers.

One concrete failure was in figure generation: AI-generated figure layouts kept a chart that I had asked to remove, and image-based revisions did not reliably preserve the experimental plots. I noticed this by inspecting the output and comparing it with my own figures, and asked for corrections. In the end I switched to vector plots rendered programmatically from the measurements instead of image-generated plots, which cost several extra revision rounds. The run trace in Figure 3 is the original image from the run.

For implementation and experiments I used Claude Code (Claude Opus, Sonnet and Fable) in several VS Code sessions with separate roles. A builder session wrote and tested the KernelBench check server and evaluator, the fresh-session harness and routing code, the SLURM launchers, the re-grading tool and an offline replay simulator; another session ported the harness to SciGym; analysis subagents wrote the scripts behind every reported number and read agent trajectories. I chose the research question, the benchmarks and tasks, and the mechanism (fresh sessions with notes, delivery only to stuck agents, the routing rule and the failure-note variants), approved every sentence shown to the agents, decided which runs to launch and the budget, and questioned conclusions before accepting them. The AI made mistakes that cost re-grading and reruns. Its automated check missed `convt2ddil` answers that left half of the output unwritten and passed only because that memory happened to be zero; an analysis agent found them by reading the kernels, which led to the NaN re-grade. It staged an older independent run as a newer baseline, which I caught because the per-agent scores matched the old run to two decimals. An analysis claimed a stable team lead from one early independent run per task, which mostly disappeared when I repeated the baselines in the same window. It also produced an early example of a teammate turning a failed design into the best answer, which a later trace of the transcripts showed to be wrong. Finally, the Copilot CLI that runs the agents updated itself mid-project and turned on extended thinking; the builder found this from version strings in the trace logs, and I pinned version 1.0.54 and labelled the affected runs. The agents themselves (Copilot CLI with Claude Haiku 5.5) are the system under study, not an assistant.

## Conclusion

Effective multi-agent exploration is not necessarily about sharing as much information as possible. It is about controlling how information propagates through the team.

The preliminary experiments suggest that selective communication can preserve exploration diversity while still allowing useful discoveries to spread. Agents can combine complementary ideas and redirect effort toward promising directions; whether they can usefully revisit designs that others abandoned is still open. None of these forms of cooperation inherently requires predefined task decomposition.

The broader idea is that agents with identical capabilities can still occupy different search states. Communication makes those differences useful to the team. The challenge is to preserve enough independence for new discoveries to emerge while enabling those discoveries to be integrated.

## References

- Park et al., [Scaling Discovery through Test-Time Communication](https://arxiv.org/abs/2609.21032), 2026.
- [Agensh: Scaling Organizational Intelligence to 1,024 Agents](https://arxiv.org/abs/2609.26781), 2026.
- Ouyang et al., [KernelBench: Can LLMs Write Efficient GPU Kernels?](https://proceedings.mlr.press/v267/ouyang25a.html), ICML 2025.
- Duan et al., [Measuring Scientific Capabilities of Language Models with a Systems Biology Dry Lab](https://arxiv.org/abs/2507.02083), 2025.
- NVIDIA, [Parallel Thread Execution ISA: Warpgroup-level matrix multiply-accumulate instructions](https://docs.nvidia.com/cuda/parallel-thread-execution/).
