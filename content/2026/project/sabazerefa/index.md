---
title: "Experiment-Driven Harness Improvement for Agentic Robotic Policies"
date: 2026-12-09
authors: ["Saba Zerefa"]
summary: "Every coding-agent-edited harness beat the frozen baseline on LIBERO-PRO, and the most common fix was checking task completion against the environment rather than the skill's report. Whether a structured diagnostic protocol beat free experimentation depended on the actor model, and its gains grew with editor effort."
tags: ["robotics", "agent-harness", "agent-design"]
draft: false
---

As is the case in many fields, robotics has been revolutionized by recent advancements in agentic AI, for foundation models are able to reason about environments and compose skills to execute complex tasks. In these cases, a foundation model agent serves as a policy which selects actions for the robot. Although this is a powerful framework capable of executing challenging long-horizon tasks, an agentic framework faces many challenges, as the robot can often execute actions without accomplishing the intent of the planner. For example, grippers can close on empty space and fail to grasp, or a placement can be away from the target. Whether the robot realizes and replans over such cases depends both on the reasoning ability of the agent, here a VLM,  and the quality of the harness that surrounds it. The harness can control the perceived and utilized observations, the skills implemented, the reported outcome, and the conditions of completion. This research project studies how to structure such harness improvement for fast, budget-efficient learning.

## 1. The Problem: Utilizing Failure Traces Effectively
Any particular failed episode can be the result of a myriad of explanations. The model may reason poorly over the instruction, select the wrong skill, receive low-quality observations, or trust a misleading success report. Even the skill implementation itself may be inadequate. An editor has to determine which reason is responsible for a change, and produce the repair that can address that shortcoming. Here, we use a strong coding editor, Claude Opus 5.5.

Experiences that result in failures come in the form of execution traces, which provide a detailed description of the run's behavior. The editor may also wish to "experiment," in which states are replayed, skills can be isolated, or counterfactual actions can be considered. I postulated whether allowing the agent to experiment would help in shortcoming attribution within failed episodes, by allowing for observation-based harness improvements. Particularly, I felt that it would improve performance for weaker coding editors, which may benefit from the structure. Hence my core question was, how can a coding agent leverage execution feedback and diagnostic experimentation to improve the harness of an agentic robotic policy?

The concept of improving robotic software with coding agents is established, with papers varying over optimization procedure for a harness, manner of utilizing feedback, and level of abstraction of the skills. RHO searches over robotic policy repositories and inspects environment feedback, even accommodating prompt optimization [1]. ASPIRE focuses on reusable skill discovery in a code-as-policy framework [2]. Recent controlled studies over agentic robotics also emphasize the difficulty of translating experience information into effective policy updates [3].

My core study focuses on this latter problem. Along the same route of this work, I focus on harness improvement over agentic policies, yet I differ by studying what mannerisms of environmental interaction and feedback mechanisms can accommodate such improvements. The structure of my experimentation is quite different as well: here, I vary the editor's access to additional evidence while fixing improvement infrastructure, starting harness and robot interface fixed within studies. 

## 2. Experimental Design: Two loops
The inner loop runs each robot episode. At each decision, the harness provides images and text to the fixed vision-language actor, which determines an "action" consisting of a skill and its arguments. This action is executed, and the harness collects and processes the evidence to pass again to the actor. Between episodes, the outer coding editor examines the efficacy of the harness and proposes a new harness to address shortcomings. 

The editable components of the harness are plentiful, including the system prompt, context construction for decisions, skill implementations, execution history, logic for termination, and lessons learned. The core actor is fixed, so the robotic policy changes as a result of this harness. For example, even if the agent executes a grasp, the harness can verify whether the object was actually lifted.

This project was executed in simulation, where a Franka Panda was used in LIBERO-PRO and native robosuite tasks. We utilize a frozen primitive interface that reveals perception information, gripper state, waiting, and bounded movements; the skills selected by the actor are higher level skills such as pick, place, and push, which are editable compositions of the primitives. Perception information includes RGB-D and scene vocabulary-segmentation.  

The configurations for the actor were Claude Opus 5.5 with low effort, and gpt-6-luna at low effort. The coding editor used was Claude Opus 5.5 at low, high, and max efforts. The starting harness was a first-pass agent implementation shared across start conditions, unknowing of observed failures. 

![Method](fig1.webp)

## 3. Evaluation Methodology
We compare across four core conditions: the frozen original harness, trace review, free lab (where editor can script runs, perform counterfactual analysis, and observe), and diagnostic protocol (free lab with forced experimental structure: hypothesis formulation and a conclusion developed before initiating a harness change). All of the conditions are relevant analyses for forms of the hypothesis. The frozen harness is the baseline, trace review is similar to prior work, and diagnostic protocol ablates scientific process-type reasoning from free lab. 

All conditions begin with the same harness, and up to three editing rounds. Each round is capped at 60 actor calls, 15000 simulator steps; editor sessions have ceilings of 60 minutes and $25 in effective Claude usage, drawn from calls from my account (this was high but necessary).

The primary outcome is benchmark task success on 80 LIBERO-PRO on a modified set: 30 tasks are different initial states of tasks used for development, 25 are differently phrased or object swapped instructions generated by third-party Claude, and 25 were novel tasks. Some further auxiliary metrics considered were resource usage, false completion, decisions per episode, and categorization of failures.

## 4. Results
All edited harnesses strictly improved over the frozen starting harness across all seeds. The weak Opus 5.5 low effort saw greater improvements than the gpt-6-luna actor, which is consistent with the common belief it is the superior model. The efficacy of the diagnostic protocol relative to the free lab is inconsistent, with improvements with the Opus actor but not in the Luna actor. 

![Main results](fig2.webp)

As consistent in virtually all assignments in this course, the most universal edit made to the harness was validating whether the agent concluded "done" correctly. In unevolved harnesses, the actor is susceptible to claims of completion that are solely dependent on skill execution and not environmental state, which is actually the downstream task success metric. Examples of such are illustrated in [this artifact](https://claude.ai/artifact/DyRNjydcBYpLtqiogCboTL#task8-init0). In an example in the following image, the harness evolves to learn that the pot must be placed in such a position that accommodates the later pot placement. The result of measuring the outcome and the resulting efficacy is shown in the following figure, demonstrating the significance of objective external  verification of task completion beyond skill validation.

![Example](fig3.webp)

Furthermore, we swept the effort of the Claude Opus 5.5 model and gauged efficacy, finding that the diagnostic protocol experienced the most relative improvement when increasing harness editor model power. Low-effort was not highly capable of improving over the baseline.

![Effort](fig4.webp)

With respect to timing and costs, trace reviews on average cost <span>$</span>13-14 and ran for 52-55 min, free lab from <span>$</span>10-16 and 45-60 min, and diagnostics <span>$</span>11-12 and 42-53 minutes. The diagnostics did ultimately allow for more time-efficient performance with minimal sacrifices in success quality.

## 5. Limitations
The clearest threat to validity is the number of runs. There are 3 runs for each of {types of actor model}x{experimental method for harness update}x{harness editor model}, all of which were trained subject to the budget and later tested on the 80 task set - holistically this is estimated to cost slightly over $1k in API credits from Claude harness edits alone (although I did only draw from my account usage, in which I almost constantly maxed out my 5-hour limit over many days). The results are noisy - this is consistent with my findings from my harnesses in prior course assignments as well, however it makes it challenging to make any universal claims regarding performance.

Another shortcoming is the lack of generalizability of the harness, even after adapting for environment specific minutiae. The ultimate high-performing harnesses did not perform well on robosuite, a different robotic benchmark. Since the SWEBench and TerminalBench harnesses commuted well in Assignment5, I thought a similar notion may hold in robotics, but this was not the case. Potentially the harness edits could be exploiting the tasks, but it is challenging to say. The majority of the shortcomings in the result/missed tasks were indeed the novel task generalization.

## 6. Proposal Goals
I achieved the 75% implementation, and most of the 100% and 125% goals. My proposal proposed different actors, simulation environments, and physical evaluation setups, but due to availability/access issues on these fronts, I changed the models accordingly.

The 75% goal was the baseline implementations, a harness capable of improving over the fixed baseline, and development of failure categorization in simulation. This was clearly achieved. The 100% goal was to ablate across evidence usage, experimentation techniques, and failure cases, and to do simple real-world navigation experiments on simple tasks. I did not do the real-world experiments. The 125% goal was to determine how authoring techniques were associated with strength of models, see which models benefit from which experimental probing methods, and to do more complex real-world experiments. I did not ultimately pursue the real-world experiments but completed the rest.

## 7. Publicly Available Components
[Here](https://claude.ai/artifact/DyRNjydcBYpLtqiogCboTL#task8-init0) is a very interesting Claude artifact detailing animations of training and results of harness improvements across various challenging LIBERO-PRO tasks. 

## 8. AI Use Policy
Beyond the use of AI in the project itself, I primarily used AI coding agents (Opus 5.5) for helping develop the software of the project, and for helping in making and integrating some diagrams, figures, and artifacts that I used in the poster and this draft. The ideas, problem formulation, algorithmic structure, experimental design, and writing are mine. AI occasionally misleads me by validating me with artificial and poorly designed false positives when I did not clearly give structure for supporting my claim (e.g. "implement x, and let me know if it works" gets response "passes with 100%" using some cherry-picked examples but "implement x and report benchmark performance across n seeds" will be less validating). This project was quite expensive. I saturated my 5-hour Claude limit at least 15 times, mostly due to harness editing within experiments, which my agent claims corresponded to effectively slightly over $1k in credits (drawn from my standard account, not from API).

Thank you to the teaching staff for a great semester!

[1] Elmaaroufi, Karim, et al. "RHO: Your Coding Agent is Secretly a Roboticist." arXiv preprint arXiv:2606.16458 (2026).

[2] Lu, Runyu, et al. "ASPIRE: Agentic/skills discovery for robotics." arXiv preprint arXiv:2607.00272 (2026).

[3] Chen, Kaiyuan, et al. "A controlled study of models, skills, feedback, and curriculum in agentic robotics." arXiv preprint arXiv:2611.09030 (2026).

