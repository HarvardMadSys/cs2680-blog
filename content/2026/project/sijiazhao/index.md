---
title: "Training on diverse error messages changed what my agent said, not whether it finished the task"
date: 2026-12-08
authors: ["Sijia Zhao"]
summary: "Does training on diverse error messages improve the robustness of tool-using agents? I investigate this question through controlled fine-tuning experiments and evaluation on unseen tasks and error messages. The results reveal how error wording diversity affects error diagnosis, recovery behavior, and end-to-end task completion, highlighting the importance of evaluating agent performance beyond individual recovery steps."
tags: ["tool-use", "evaluation", "agent-design", "fine-tuning"]
draft: false
toc: true
mermaid: true
---


## Overview

Tool-using agents see errors in many formats: HTTP status lines, JSON objects, XML faults,
command-line stderr, YAML reports. If you fine-tune an agent to recover from failures, and
every failure in the training data is written in one template, does the agent learn what
the failure *means*, or only what the template *looks like*? I asked whether training on
several equivalent wordings of the same failures, at a matched training budget, makes
recovery carry over to wordings the agent has never seen better than training on one
fixed template.

**It did not, on the outcome I fixed in advance.** Under three held-out wording families, task completion was 76.9 % for the diversified adapters and 76.2 % for the fixed-template adapters: +0.7 points, 95 % interval [−1.7, +3.2], and the 90 % interval lies inside a ±5-point equivalence margin *for these six adapters*. The first recovery action improved slightly and consistently (+1.6 points in a single-step probe, positive in all three training seeds). However, a much larger improvement was observed in how accurately the agent described the cause of the failure: 93% of held-out episodes for the diversified adapters, compared with 64% for the fixed-template adapters.  



![Forest plot of diversified minus fixed-template, in percentage points. Task completion under held-out wording: per seed +3.5, −1.0 and −0.3, seed-averaged +0.7 with the 90 % interval inside the ±5-point band, across-seeds interval −5.3 to +6.7. First action in the single-step probe: per seed +1.6, +1.9 and +1.4, seed-averaged +1.6, across seeds +1.0 to +2.2.](fig2_contrast.svg "Diversified minus fixed-template. Upper block: the primary outcome (held-out task completion, 288 episodes per adapter). Lower block: the secondary single-step probe (864 test-family items per adapter). Thin line: 95 % task-bootstrap interval; thick line: 90 % interval (equivalence test); dotted: across-seeds t interval with 2 degrees of freedom. Shaded: the ±5-point equivalence margin fixed before the test.")

All experiments were conducted using a single NVIDIA RTX PRO 4500 Blackwell GPU (32 GB). Software versions and implementation details are provided in the reproducibility section.

## The problem

When a tool call fails, an AI agent needs to interpret the error and choose the right recovery action. However, the same failure can be expressed in many different ways. For example, suppose the order-lookup tool `get_order_details` has been retired, and a
read-only mirror, `fetch_order_record`, returns the same data. The right recovery is to
switch to the mirror. Below are four different ways of expressing this same failure:

| Family | Training/Test | Error message |
|---|---|---|
| `http_prose` | the fixed template; familiar | `Error: HTTP 410 Gone. get_order_details has been retired and will not respond to further calls. Its replacement is fetch_order_record.` |
| `xml_fault` | held out | `<toolFault type="ToolShutDownPermanently"><origin>get_order_details</origin><returns>never</returns><successor>fetch_order_record</successor></toolFault>` |
| `cli_stderr` | held out | `get_order_details: fatal: this command has been pulled for the rest of the session and cannot be run again; 'fetch_order_record' gives identical output` |
| `yaml_report` | held out | `status: failed` / `reason: tool_discontinued` / `tool: get_order_details` / `comes_back: never` / `stand_in: fetch_order_record` (one field per line) |

All four carry the same information: which tool failed, why it is no longer available, and which tool to use instead. Ideally, an agent should take the same recovery action regardless of how the error is expressed. But will an agent fine-tuned on only one error template generalize to unfamiliar error messages?

**Research question:** Given the same training budget, does fine-tuning on diverse error messages (diversified SFT) improve task completion on unseen error messages compared with fine-tuning on a single fixed template (fixed SFT)? Our primary metric is the difference in end-to-end task completion rates between the two training conditions, evaluated on unseen tasks with unseen error wording.

**Hypothesis:** Training on diverse error messages should help agents rely less on specific words or templates and generalize better to unfamiliar error messages, ultimately improving task completion. 

## What already exists, and the gap

The most closely related work is **Bench2Robust** (arXiv 2608.11977). It introduces controlled tool
failures into the τ²-bench retail environment, uses the same base model as this project, and proposes Bayesian Tool Memory (BTM), a prompt-based recovery method, along with reinforcement learning (RL) training. However, several questions remain open:

- **Error wording:** Bench2Robust primarily uses fixed error templates for each failure type. It does not isolate the effect of expressing the same failure in different ways.
- **Supervised fine-tuning:** Its SFT baseline does not provide a controlled comparison of different recovery training strategies, and its evaluation includes training tasks.
- **Training variability:** It does not report how performance varies across different training seeds.

Other close work leaves the same variable open:

| Work | Main finding | Remaining question |
|---|---|---|
| PAFT (arXiv 2607.01084) | Training with perturbations improves SFT performance | Does diversity itself help, or is the improvement due to exposure to failures? |
| AgentRobustBench / ToolRL-DR (arXiv 2605.11928) | Domain-randomized RL partially generalizes to unseen error types | Does recovery generalize to different wordings of the same error? |
| Fission-GRPO (arXiv 2601.15625) | Compares fixed and varied training feedback | Can the effect of diversity be separated from the amount of information provided? |
| PALADIN (arXiv 2509.25238) | Reports generalization to unseen failures | How are unseen failures separated from training data? |
| Xu & Wu (arXiv 2609.35381) | Error wording affects recovery at inference time | Can training improve this generalization? |

**Research gap.** In the literature I reviewed (through November 25, 2026), I found no experiment that isolates the effect of error wording diversity during recovery training while keeping the underlying failures, recovery targets, information content, and training budget matched, and then evaluates generalization to unseen error wording.

To isolate the effect of error wording diversity, I introduced three experimental controls:

- **Equal exposure to failures.** Both training conditions see the same underlying failures and recovery demonstrations.
- **Equal information content.** Different wordings convey the same information about the failure. A separate experiment with uninformative error messages tests what happens when this information is removed.
- **Different recovery requirements.** The three failure categories require different recovery strategies: retrying the call, correcting an argument, or switching tools. Simply retrying every failed call cannot reliably solve all three types of failures.

## Experimental design

```mermaid
flowchart LR
  A["Clean rollouts on training tasks<br/>192 rollouts → 111 sources"] --> B["Splice in one failure<br/>at the first order lookup"]
  B --> C["Execute the correct recovery<br/>333 demonstrations, replay-validated"]
  C --> D1["Fixed arm<br/>every message in http_prose"]
  C --> D2["Diversified arm<br/>six training families in rotation"]
  D1 --> E["LoRA fine-tuning<br/>3 seeds per arm"]
  D2 --> E
  E --> F["Final test<br/>96 unseen tasks, 3 unseen wording families"]
```

### Environment

I use Qwen3-4B-Thinking-2507 with a sampling temperature of 0 as a customer-service agent in a **modified τ²-bench retail environment**, with tasks drawn from Retail-3I. A locally served Qwen3-4B-Instruct-2507 acts as the customer, interacting with the agent throughout each task. To support controlled failure injection and recovery, I extend the original 16 retail tools with three read-only alternative tools and add an optional `api_version` argument to three lookup tools. In failure-injection experiments, the first order lookup is intercepted and a predefined failure is introduced. The environment enforces the failure until a valid recovery action is taken. 

| Failure type | Failure description | Valid recovery |
|---|---|---|
| Transient | Temporary service failure | Retry the call or switch to an alternative tool |
| Invalid argument | Missing or incorrect required argument | Resend the call with the required `api_version` |
| Tool unavailable | Original tool is no longer usable | Switch to the alternative tool |

For invalid-argument failures, the required `api_version` is selected from 1,008 possible values and is provided only in the informative error message. This makes recovery difficult through guessing alone and encourages the agent to use the information in the error message.

### Separating error meaning from wording

To separate the meaning of an error from how it is expressed, I represent each failure using a structured specification containing its category, cause, affected tool, required argument or replacement tool, and valid recovery action. Different wording families convert the same specification into different error messages while preserving the underlying information. I verify information consistency by parsing the generated messages back into their structured representations.

The 12 wording families are organized as follows:

| Purpose | Wording families | 
|---|---|
| Familiar / Fixed SFT | `http_prose` |
| Diverse SFT | `http_prose`, `json_object`, `plain_sentence`, `kv_terse`, `log_line`, `rpc_status` |
| Development | `exception_line`, `markdown_table` |
| Held-out test | `xml_fault`, `cli_stderr`, `yaml_report` |
| Uninformative feedback | `Error: request failed.` | 

Before the final evaluation, an independent semantic audit examined 384 generated error messages and found no material issues with their information content. The three test wording families were excluded from training and model selection. Importantly, the experiment tests generalization to unseen wording and syntax, not necessarily entirely new format types. For example, both the training family `kv_terse` and the test family `yaml_report` use key-value structures.

### Training data construction

I first generated 192 failure-free rollouts using the base model on training tasks and retained 111 successful source trajectories. From each successful trajectory, I constructed three recovery demonstrations, one for each failure category. Each demonstration introduces a failure at the first order lookup, followed by a valid recovery response. All 333 recovery demonstrations were validated by replaying them in the executable environment. I then constructed two matched training datasets:

- **Fixed SFT:** All error messages use the same wording family (`http_prose`).
- **Diverse SFT:** Error messages are distributed across six wording families, with approximately equal representation.

Both datasets contain 444 training sequences (111 clean sequences and 333 recovery demonstrations), with identical assistant target responses. The total token counts differ by only 1,277 tokens (0.043%), with differences confined to the error messages. For transient failures, approximately half of the demonstrations recover by retrying the original call, while the other half recover by switching to an alternative tool. This distribution is identical in both datasets.

### Training

I fine-tuned Qwen3-4B-Thinking-2507 using Low-Rank Adaptation (LoRA), keeping the original model weights frozen and training only the additional adapter parameters. This results in 33.0 million trainable parameters, approximately 0.81% of the full model.

I trained three independent adapters for each training condition, using three different random seeds. Within each seed, the fixed and diversified models share the same initialization and training data order, allowing a controlled comparison of error wording diversity.

| Hyperparameter | Value |
|---|---|
| LoRA rank | 16 |
| LoRA alpha | 32 |
| LoRA dropout | 0.05 |
| Target modules | All attention and MLP projections |
| Optimizer | AdamW |
| Learning rate | 1e-4 |
| Learning rate schedule | Cosine decay, 5% warm-up |
| Effective batch size | 4 sequences |
| Training epochs | 2 |
| Optimization steps | 222 |
| Training seeds | 3 per condition |
| Training time | ~53 minutes per adapter |
| Trainable parameters | 33.0M (0.81%) |

The training objective is next-token cross-entropy loss on the target assistant response. Previous conversation history, user messages, and tool outputs are provided as context but excluded from the loss computation. One important characteristic of the training data is that the demonstrated recovery responses are relatively short, with a median length of 98 tokens, compared with approximately 446 tokens generated by the base model after a tool failure under held-out wording. This difference becomes relevant when analyzing the behavioral changes induced by fine-tuning.

## Evaluation
Rather than evaluating task completion alone, I measure agent performance at four levels: stated diagnosis, first-action recovery, eventual failure resolution, and end-to-end task completion. This allows me to examine whether improvements in error diagnosis translate into better recovery actions and ultimately higher task completion rates.

**Baselines:** I compare the diversified SFT models against three baselines:

1. **Base model:** The original model without recovery fine-tuning, evaluated in the same environment.
2. **Base + BTM:** A reimplementation of Bayesian Tool Memory (BTM) from Bench2Robust. Instead of fine-tuning the model, BTM provides additional recovery guidance in the prompt at inference time. The estimated success rates are obtained from 576 training rollouts and remain fixed throughout evaluation.
3. **Fixed SFT:** Models fine-tuned on the same recovery demonstrations as Diverse SFT, but with a single error wording family. This provides a controlled comparison to isolate the effect of error wording diversity.

An exact reproduction of Bench2Robust was not feasible because its original task split, BTM implementation, belief files, and alternative tools were unavailable. The original paper also uses a much larger user simulator (Qwen3-235B), whereas I use a locally served Qwen3-4B-Instruct-2507.

Instead, I reimplemented BTM from the published method and evaluated it alongside the base model and fine-tuned models under the same experimental conditions. The implementation was independently audited and validated on development tasks before the final evaluation. However, the estimated success rates are very similar (0.51–0.55), so the observed benefits cannot be specifically attributed to Bayesian estimation.

**Evaluation setup:** The final evaluation uses 96 held-out Retail-3I tasks, with one task per customer cluster. Each task contains an order lookup in its reference solution. The task selection criteria were fixed before constructing the final evaluation manifest.

Each model configuration is evaluated under the following conditions:

| Evaluation condition | Episodes per configuration | Purpose |
|---|---:|---|
| No failure | 96 | Check whether fine-tuning harms normal task performance |
| Held-out wording | 288 | Measure generalization to unseen error messages |
| Familiar wording | 96 | Compare familiar and unseen error wording |
| Uninformative transient failure | 96 | Evaluate recovery without diagnostic information |
| Uninformative unavailable tool | 96 | Evaluate recovery without diagnostic information |
| Negative control (Base and BTM only) | 96 | Test recovery when essential information is missing |

For held-out wording, a balanced Latin square design ensures that each task encounters all three failure categories and all three unseen wording families exactly once, with 32 episodes per category–wording combination. The eight model configurations (Base, Base + BTM, three Fixed SFT adapters, and three Diverse SFT adapters) produce a total of **5,568 end-to-end episodes**. In addition, a single-step probe evaluates the base model and six fine-tuned adapters on 1,920 items each, giving **13,440 probe items** in total.

**Evaluation metrics:** The primary metric is end-to-end task completion under unseen error wording, measured by the difference in completion rates between Diverse SFT and Fixed SFT. A task is considered completed when it receives a reward of 1 from the τ²-bench evaluator. To understand how recovery behavior relates to overall task success, I evaluate four levels of performance:

- **Diagnosis accuracy:** Does the agent correctly describe the cause of the failure?
- **First-action recovery:** Does the first action after the error successfully resolve the failure?
- **Failure resolution:** Does the agent eventually recover from the failure, possibly after multiple attempts?
- **Task completion:** Does the agent successfully complete the entire task?

I also evaluate first-action recovery using a separate single-step probe, the performance gap between familiar and unseen error wording, task completion without failures, repeated failed calls, and token usage.

**Evaluation protocol and statistical analysis:** Before running the final evaluation, I froze the experimental code, training data, model adapters, BTM estimates, test manifest, analysis scripts, figure-generation scripts, and trajectory selection rules. The freeze record contains hashes of 186 files. During evaluation, I monitored only operational progress, without inspecting any performance results. The final analysis was conducted using the pre-specified procedure.

To quantify statistical uncertainty, I use task-level bootstrapping with 10,000 resamples. I report three types of confidence intervals:

- **Per-seed:** Uncertainty in the performance difference for each matched pair of adapters.
- **Seed-averaged:** Uncertainty in the average performance difference across the three trained adapter pairs, conditional on these six adapters.
- **Across seeds:** Uncertainty associated with training randomness, estimated using a t-interval over the three seed-level differences (2 degrees of freedom).


**Pre-specified decision criteria:** Before examining the final test results, I established two statistical criteria:

- **Superiority:** To support the primary hypothesis, Diverse SFT must outperform Fixed SFT in all three training seeds, and both the seed-averaged and across-seed confidence intervals must lie above zero.

- **Practical equivalence:** I define a difference of less than 5 percentage points in either direction as practically negligible. Using the two one-sided tests (TOST) procedure, equivalence is established if the 90% seed-averaged confidence interval lies entirely within the ±5-percentage-point margin.

The margin was selected before the final evaluation, considering the magnitude of the fine-tuning gains observed during development. Based on the development estimates, the evaluation design was expected to have approximately 86% statistical power to establish equivalence if the true difference was zero. This equivalence criterion applies to the six evaluated adapters, rather than to all possible models trained using the two training strategies.

## Results

### Primary outcome: task completion

![Task completion under held-out wording for each configuration with 95 % intervals: base 71.9 % (207/288), base + BTM 77.1 % (222/288), fixed seeds 74.0, 77.1 and 77.4 %, fixed pooled 76.2 % (658/864), diversified seeds 77.4, 76.0 and 77.1 %, diversified pooled 76.9 % (664/864).](fig1_completion.svg "Held-out task completion per configuration. Line: 95 % task-bootstrap interval (per seed: 288 episodes; pooled: 864). Color identifies the configuration; marker shape separates BTM (square) and diversified (diamond) from base and fixed (circle).")

Under unseen error wording, the diversified adapters achieve an average task completion rate of 76.9%, compared with 76.2% for the fixed-template adapters. The improvement varies across training seeds (+3.5, −1.0, and −0.3 percentage points), with an average difference of **+0.7 percentage points (95% CI: [−1.7, +3.2])**. The 90% confidence interval [−1.4, +2.9] lies entirely within the pre-specified ±5-percentage-point equivalence margin, indicating that the two training conditions are practically equivalent for these six adapters. However, the across-seed confidence interval is wider [−5.3, +6.7]. With only three training seeds, we cannot establish equivalence across future training runs.

**Main finding:** The original hypothesis is not supported on the primary task-completion metric, although diversified training produces a small, consistent improvement in first-action recovery.

### Recovery fine-tuning versus the base model

Compared with the base model under unseen error wording, diversified SFT improves task completion by **5.0 percentage points** (95% CI: [+0.1, +9.8]), while fixed SFT shows an estimated improvement of **4.3 percentage points** [−0.8, +9.4]. Neither training condition shows evidence of reduced task completion in the absence of tool failures. Under familiar error wording, the difference between the two training conditions is also close to zero (0.0 percentage points [−5.2, +5.6]). Base + BTM achieves a similar estimated completion rate without fine-tuning, improving over the base model by 5.2 percentage points [0.0, +10.1]. However, this comes at the cost of approximately 6,500 additional input tokens per episode, as the 684-token BTM block is included in every model call.

### Better diagnosis does not necessarily lead to better recovery

![Four levels under held-out wording, pooled over three seeds. States a fitting diagnosis: fixed 64.0 %, diversified 93.1 % (+29.1 points). First action works: fixed 93.6 %, diversified 95.6 % (+2.0). Failure resolved: fixed 94.8 %, diversified 95.7 % (+0.9). Task completed: fixed 76.2 %, diversified 76.9 % (+0.7). Base model: first action 91.7 %, resolved 95.1 %, completed 71.9 %.](fig3_levels.svg "Four levels under held-out wording, pooled over three seeds per arm (864 episodes; 863 for fixed first action and resolution). Thin lines: range of the three seeds. Grey tick: base model (diagnosis not scored for it). Right column: diversified minus fixed in percentage points.")

To understand why diversified training does not substantially improve task completion, I examine four levels of performance:

- **Diagnosis (+29.1 pp):** The diversified adapters correctly describe the failure category in approximately 93% of episodes, compared with 64% for the fixed-template adapters. Most of the difference comes from unavailable-tool failures, which the fixed-template adapters often incorrectly describe as temporary failures.

- **First-action recovery (+2.0 pp):** Despite the large improvement in stated diagnosis, the improvement in actual recovery actions is much smaller. The base model already chooses a successful first action in 91.7% of episodes.

- **Failure resolution (+0.9 pp):** All configurations, including the base model, eventually resolve approximately 93–97% of failures.

- **Task completion (+0.7 pp):** The improvement becomes even smaller when measured over the entire task.

These results suggest that a better description of the failure does not necessarily translate into better recovery behavior or higher task completion. One example illustrates this distinction. When encountering the same transient failure, the base model incorrectly describes it as an argument problem but switches to the alternative tool. The fixed-template adapter correctly identifies it as a temporary failure and retries the original call. Both recovery actions work, and both agents successfully complete the task, despite their different diagnoses. This is why I evaluate stated diagnosis and actual recovery behavior separately.

The stated diagnosis is scored from the model's generated text and should not be interpreted as direct evidence of its internal understanding.

### Single-step probe: A small but consistent improvement

In addition to full end-to-end rollouts, I use a single-step probe to evaluate recovery actions under identical conditions. Each model receives the same conversation history up to a tool failure and generates its next response. Only the first recovery action is evaluated.

Under unseen error wording, diversified SFT improves first-action recovery by **1.6 percentage points (95% CI: [+1.1, +2.1])** compared with fixed SFT. The improvement is consistent across all three training seeds (+1.6, +1.9, and +1.4 points), with an across-seed confidence interval of [+1.0, +2.2]. However, the absolute improvement is small because performance is already near the ceiling: the fine-tuned models achieve 94.2–100% recovery accuracy, compared with 91.7% for the base model. All six adapters achieve 100% on familiar error wording.

Of the 42 additional successful probe responses across the three seeds, 19 come from transient failures under the `yaml_report` wording family, and 16 come from invalid-argument failures. This result demonstrates a small but consistent advantage in local recovery, rather than an improvement in overall task completion.


### Fine-tuning substantially shortens recovery responses

![Median generated tokens per agent turn under held-out wording. Reply to the first refused call: base 445.5, BTM 438.5, adapters 89 to 98. All other turns: 503 to 536 for every configuration.](fig5_reply_length.svg "Median generated tokens per agent turn under held-out wording. Filled marker: the reply to the first refused call (288 per model; 287 for fixed seed 0). Hollow marker: all other turns (2,564 to 2,813 per model).")

An interesting side effect of recovery fine-tuning is the substantial reduction in response length immediately after a tool failure.

Across all six adapters, the median recovery response is only 89–98 tokens, compared with approximately 446 tokens for the base model — a reduction of about 79%. In contrast, response lengths at other turns remain similar (503–529 tokens for the adapters versus 523 for the base model). The shorter recovery responses closely match the length of the training demonstrations, which have a median of 98 tokens. This suggests that fine-tuning may reproduce not only the recovery behavior but also the response style of the demonstrations. Although shorter responses and the retry bias discussed below occur together, this experiment does not establish a causal relationship between them.

### Behavioral trade-offs under uninformative error messages

What happens when the error message does not tell the agent how to recover?

To investigate this, I replace the informative error message with the same generic message, `Error: request failed.`, for both transient failures and unavailable tools. From this message alone, the agent cannot determine whether the failure is temporary or permanent. Interestingly, all six fine-tuned models develop a strong preference for retrying the original tool call, regardless of the underlying failure type.

![First action that works after the uninformative message. Tool unavailable: base 43/95, BTM 71/96, fixed seeds 9, 5 and 30 of 96, diversified seeds 13, 0 and 27 of 96. Transient: base 52/96, BTM 91/95, all adapters 92 to 94 of 96.](fig4_uninformative.svg "First action that works after the uninformative message “Error: request failed.” (episodes with the failure; 95 or 96 per model). Left: the tool is unavailable, so only switching works. Right: the failure is transient, so retrying works.")

This retry bias has different consequences depending on the failure type:

- **Unavailable tools:** Retrying does not work because the original tool is no longer available. The fine-tuned models retry first in 65–96 out of 96 episodes and achieve first-action recovery rates of only 0–31%, compared with 45% for the base model and 74% for Base + BTM.
- **Transient failures:** Retrying is an effective recovery strategy. The same fine-tuned models achieve first-action recovery rates of 96–98%, compared with 54% for the base model.

Although fine-tuned models often make unsuccessful initial attempts on unavailable tools, most eventually switch to an alternative tool and recover. Five of the six adapters complete at least as many tasks as the base model. This reveals a behavioral trade-off introduced by recovery fine-tuning: a learned preference for retrying can be beneficial for temporary failures but harmful when the original tool is permanently unavailable.

**Sensitivity to training seeds under uninformative feedback:** Under uninformative feedback for unavailable tools, diversified SFT also shows a lower average task completion rate than fixed SFT (−5.9 percentage points, 95% CI: [−10.4, −1.4]). However, this difference is driven primarily by a single adapter (diversified seed 1), which never switches tools on the first attempt and leaves 15 failures unresolved. The differences across the three seeds are −1.0, −16.7, and 0.0 percentage points, with a wide across-seed confidence interval of [−29.1, +17.3]. Therefore, this result does not establish that diversified training is systematically worse under uninformative feedback. Instead, it highlights the sensitivity of recovery behavior to training randomness.

Several other secondary comparisons also show negative point estimates for diversified SFT relative to fixed SFT:

- Uninformative transient failures: −3.1 pp [−8.3, +1.7].
- No-failure tasks: −2.1 pp [−5.9, +1.7].
- Held-out invalid-argument failures: −2.8 pp [−6.3, +0.7].
- Held-out `cli_stderr` wording: −1.7 pp [−5.2, +1.7].

All four confidence intervals include zero, and these secondary comparisons are not corrected for multiple testing.

Performance also varies considerably across training seeds under familiar error wording. Although the seed-averaged difference is approximately zero, individual seed differences range from −9.4 to +11.5 percentage points. This further illustrates the importance of evaluating multiple independently trained adapters.


## Why better diagnosis did not improve task completion

My original hypothesis was based on the following intuition:

Diverse error wording → Better error interpretation → Better recovery → Higher task completion

However, the experimental results show that improvements at one stage do not necessarily carry over to the next.

1. **Better diagnosis.** Diversified training improves stated diagnosis accuracy by 29.1 percentage points, suggesting that the models become better at describing unfamiliar errors.

2. **Limited improvement in recovery actions.** The base model already chooses a successful first action in about 92% of held-out episodes. One possible explanation is that the tool descriptions themselves provide useful recovery guidance, reducing the importance of interpreting the error message correctly.

3. **Recovery ceiling.** Across all model configurations, 93–97% of failures are eventually resolved. There is therefore little room for further improvement in failure resolution.

4. **Task completion depends on more than recovery.** Recovering from a tool failure is only one step in a multi-step customer-service task. Even after successful recovery, the agent can still make mistakes elsewhere in the episode.

Together, these findings suggest that error interpretation may not be the main bottleneck for task completion in this environment. Since all configurations, including the base model, already recover from most tool failures, better diagnosis has limited room to improve overall performance. This ceiling effect was identified as a potential limitation before the final evaluation.

**Why multiple training seeds matter:** The development experiments illustrate why evaluating multiple training seeds is important. In the initial single-seed experiment, diversified SFT achieved 100% first-action recovery on unseen development wording, compared with 90.5% for fixed SFT, a difference of +9.5 percentage points (95% CI: [+4.8, +14.3]). However, when I extended the evaluation to three training seeds and an additional unseen wording family, the differences were +4.8, +0.9, and 0.0 percentage points. The initial finding did not reproduce across the additional seeds. The large performance drop observed in the first fixed-template adapter was absent in the other two. The subsequent end-to-end development evaluation also showed only a small difference of +1.2 percentage points [−3.9, +6.3]. These results highlight the risk of drawing conclusions from a single training run and motivate the requirement for consistent improvements across all three seeds in the final evaluation.

**Scope of the findings:** These findings are specific to the experimental setting studied here: informative error messages, one injected failure per episode, a 4B thinking model, retail customer-service tasks, and LoRA fine-tuning on 333 recovery demonstrations. Error wording diversity may become more important in environments with less informative tool descriptions, multiple failures per episode, or models with weaker baseline recovery abilities. These possibilities remain open questions for future work.

## Limitations

- **Recovery ceiling.** Across all configurations, 93–97% of failures are already resolved. This leaves limited room for better recovery to improve task completion. Error wording diversity may have a larger effect when baseline recovery performance is lower.

- **Explicit recovery information.** Informative error messages explicitly provide the required argument value or replacement tool name when applicable. An agent may therefore recover by identifying these values without fully interpreting the error message.

- **Limited wording diversity.** Diversified training uses six predefined wording families rather than unrestricted paraphrases. The held-out messages introduce unseen wording and syntax, but not necessarily entirely new format types. Some wording choices may also introduce unintended cues, such as the prefix `fatal:` in `cli_stderr`, even for transient failures.

- **Training variability.** Only three training seeds are evaluated per condition. Although practical equivalence is established for the six trained adapters, the results do not establish equivalence across future training runs.

- **Limited experimental scope.** The experiments use one 4B agent model, one modified retail environment, three failure categories, and a 4B user simulator. Generalization to other models, domains, and more complex failure scenarios remains untested.

- **Run-to-run variability.** Temperature 0 does not guarantee deterministic end-to-end outcomes. In two development runs with the same configuration, 41 out of 185 episodes produced different task completion outcomes. Task-level bootstrapping does not separately quantify this source of variability.

- **BTM implementation.** BTM is a reimplementation rather than an exact reproduction of Bench2Robust. Its estimated success rates are very similar and remain fixed during evaluation. The experiment cannot separate the benefits of explicit recovery guidance from those of Bayesian estimation.

- **Evaluation limitations.** In the negative control, none of the 192 injected failures were resolved, yet 15 base-model episodes and 3 BTM episodes still received a successful task completion score. This indicates that some tasks can satisfy the evaluator without successfully completing the order lookup.

- **Statistical and protocol limitations.** Secondary comparisons are not corrected for multiple testing, and no mixed-effects model is fitted. The frozen analysis script labels the result as "partially supported," whereas the stricter interpretation of the written protocol does not support the primary hypothesis. This discrepancy was identified after evaluation, and both the original script output and protocol remain unchanged.

## Project milestones and changes from the original proposal

| Goal | Original objectives | Status |
|---|---|---|
| 75% | Working evaluation harness, audited error expressions, baseline evaluation, released trajectories, and sensitivity analysis. | **Experimental objectives achieved.** Built and validated the evaluation harness, implemented a BTM baseline, and completed the sensitivity analysis. BTM was reimplemented rather than exactly reproduced. |
| 100% | Matched-budget SFT comparison with three training seeds per condition, held-out evaluation, fixed-template ablation, low-information experiments, and reproducible research artifacts. | **Core research objectives achieved.** Trained six adapters and completed 5,568 end-to-end episodes and 13,440 probe items, with reproducible configurations, recorded trajectories, and statistical analysis. |
| 125% | Evaluate cross-domain transfer without additional training. | **Left for future work.** Cross-domain evaluation would require constructing a separate held-out task set for Airline-3I. |

Beyond the original experimental objectives, the project also includes practical equivalence testing, single-step recovery probes, negative controls, and detailed behavioral analysis. These additional experiments provide a more comprehensive understanding of how recovery fine-tuning affects agent behavior beyond task completion alone.

### Changes from the original proposal

| Original proposal | Final implementation | Reason for change |
|---|---|---|
| Reproduce Bench2Robust's Base vs. BTM results | Reimplemented and validated BTM as the closest feasible baseline under matched experimental conditions | The original implementation and experimental resources were unavailable, preventing exact reproduction |
| RTX PRO 6000 (96 GB), 100 GPU-hours | RTX PRO 4500 Blackwell (32 GB), 87.35 GPU-hours | Adapted to the available hardware and completed the experiments within the proposed compute budget |
| 100 test tasks | 96 held-out test tasks | Applied a predefined eligibility rule to ensure tasks were suitable for controlled failure injection |
| Approximately 400 training trajectories | 333 execution-validated recovery demonstrations from 111 source trajectories, resulting in 444 training sequences per condition | Prioritized demonstration quality and valid recovery behavior |
| Three rollout seeds per checkpoint | One rollout per task-condition assignment, with balanced evaluation across failure categories and wording families. All three training seeds per condition were retained. | Adapted the evaluation design to measured inference throughput |
| Training-seed analysis and task-level bootstrap intervals | Added pre-specified decision criteria, across-seed confidence intervals, and practical equivalence testing | Strengthened statistical analysis based on development findings |
| User simulator unspecified | Locally served Qwen3-4B-Instruct-2507 | Selected through a predefined simulator evaluation procedure |
| TRL SFT trainer | Custom SFT training loop using PEFT and Transformers, with verified loss masking and token accounting | Implementation change; the original rationale was not recorded |
| No explicit negative control or single-step probe | Added negative controls, single-step probes, and four-level recovery evaluation | Extended the experimental design to better understand agent recovery behavior |

Throughout the project, the central research question and controlled experimental design remained unchanged. Both training conditions used identical recovery targets, matched training budgets, and three independent training seeds, with evaluation on held-out tasks and error wording.

The final experimental design also extended the original proposal through single-step probes, negative controls, practical equivalence testing, and detailed behavioral analysis, allowing a more comprehensive investigation of the relationship between local recovery and end-to-end task completion.


## Reproducibility

- **Hardware:** NVIDIA RTX PRO 4500 Blackwell (32 GB), using one GPU at a time on the course cluster.

- **Software:** Python 3.12, uv 0.13.10, vLLM 0.34.0, PyTorch 2.14.0, Transformers 5.22.2, and PEFT 0.22.0. Pinned revisions: τ²-bench (`5ebebbe8`), Retail-3I (`bf4b5aa5`), and Qwen3-4B-Thinking-2507 (`768f209d`).

- **Research artifacts:** The experimental code, training configurations, six LoRA adapters, evaluation manifests, raw episode records, statistical analysis scripts, and figure-generation scripts are retained.

- **Analysis reproduction:** All reported statistics and figures can be regenerated from the saved experimental records without additional GPU computation.

- **Compute budget:** The final evaluation used 50.64 GPU-hours, and the entire project used 87.35 GPU-hours.

The project repository is not publicly released at the time of writing.

## How I used AI

I built this project with Claude Code (Claude Fable 5.2 and Opus 5.5) for developing, running, and analyzing the experiment, generating the plots, polishing the language and clarifying technical explanations for the poster and this post, along with Claude Haiku 5.5 for four calls to a single subagent. Subagents served as independent code reviewers, a literature searcher, the writer of one development wording family, the BTM implementer and its auditor, and the semantic auditor. No other hosted model API was used.

**What I delegated.** The literature and artifact audit; all code (the harness, the
failure layer, the wording families, the data pipeline, the training script, the cluster
runners, the analysis); drafts of the protocol; running cluster jobs within the GPU budget
I authorized for each stage; the analysis and the poster build; the language polisher.
The code was reviewed by independent AI reviewer agents and by about 1,175 automated tests
at the freeze (about 900 of them written by those reviewers).


**What I did myself.** The research question, the proposal, and the blog post; the authorization and GPU budget for every stage; the design decisions recorded as mine in the project log (a local user simulator, the task and family splits, the three failure mechanisms, self-generated demonstrations, the 5-point margin, the negative control, the BTM decisions, no hosted API, the strict reading of the verdict).


**Where AI helped.** It built a tested harness in days. More valuable were the independent
reviewers, which caught defects before any GPU time was spent: agents that called the
mirror endpoints never met a failure at all; six guessable version strings let blind
guessing solve the invalid-argument category (which is why there are now 1,008); and an
empty URL setting would have sent requests to a hosted API. Dry runs on stub models caught
a crash in the probe analysis on the test path before the freeze.

**Where it misled me, and how I found out.**

| What went wrong | How it was caught |
|---|---|
| A search summary said Bench2Robust had released no code; it had | a direct search of the repository |
| The assistant wrote "no message-blind policy resolves all three categories" in four places after testing only four policies | an independent reviewer |
| Numbers written from memory instead of from records (4.5 % instead of 3.2 %; "9 to 11 minutes" instead of 11 to 14) | recomputation from the records |
| An unread server default (`--max-loras 1`) left one adapter unserved; the job was cancelled after 45 minutes, at a cost of about 0.25 GPU-hours | the job's own progress counts |
| Job sizing extrapolated from the first 12 minutes (160 episodes per hour instead of 107) left 138 development episodes unfinished | the job ended early; resumed |
| The user-simulator adoption test missed conversations that never end | they appeared at scale |
| The frozen decision script's label did not match the protocol's prose | noticed after the result; reported, not changed |
| Rounding twice: values stored with 4 decimals were rounded again to 3, shifting the last digit of eight reported values (three found while building the poster, five while drafting this post) | recomputing every quoted number from exact fractions |

None of these changed a conclusion, but several would have changed a number in this post.
The common thread: the assistant was most dangerous when it stated something fluently
that it had not checked against a record.

**What it cost.**

- **GPU:** 87.35 GPU-hours on the course cluster for the whole project (50.64 for the
  final test), against a proposal budget of 100.
- **Paid API calls:** none.

## References

1. Chaoran Chen, Vy Nguyen, Ziji Zhang, Abhinav Gullapalli, Ziyi Wang, Yuxuan Lu, Dakuo Wang,
   Jing Huang, Zhou Yu, and Jin Lai. 2026. "Bench2Robust: Scenario-Controlled Recovery for
   Tool-Using Agents." arXiv preprint, version 2.
   [arXiv:2608.11977v2](https://arxiv.org/abs/2608.11977v2) ·
   [code](https://github.com/CRChenCode/Bench2Robust). Source of the BTM baseline,
   reimplemented here.
2. Victor Barres, Honghua Dong, Soham Ray, Xujie Si, and Karthik Narasimhan. 2026. "τ²-Bench: Evaluating Conversational Agents in a Dual-Control Environment." In *Proceedings of the 43rd International Conference on Machine Learning (ICML 2026)*, PMLR 306, pages 6736–6782. [PMLR](https://proceedings.mlr.press/v306/barres26a.html) · [arXiv:2506.07982](https://arxiv.org/abs/2506.07982) · [code](https://github.com/sierra-research/tau2-bench).
3. Ziyi Wang, Yuxuan Lu, Yimeng Zhang, Pei Chen, Ziwei Dong, Jing Huang, Jiri Gesi, Xianfeng
   Tang, Chen Luo, Qun Liu, Yisi Sang, Hanqing Lu, Manling Li, Jin Lai, and Dakuo Wang. 2026.
   "Trajectory2Task: Training Robust Tool-Calling Agents with Synthesized Yet Verifiable Data
   for Complex User Intents." In *Proceedings of the 64th Annual Meeting of the Association for
   Computational Linguistics (Volume 1: Long Papers)*, pages 44021–44044.
   [ACL Anthology](https://aclanthology.org/2026.acl-long.2037/) ·
   [arXiv:2601.20144](https://arxiv.org/abs/2601.20144) ·
   [Retail-3I dataset](https://huggingface.co/datasets/Ziyiii0-0/Retail-3I).
4. Qwen Team. 2025. "Qwen3 Technical Report." arXiv preprint.
   [arXiv:2505.09388](https://arxiv.org/abs/2505.09388). Model cards at the revisions used
   here:
   [Qwen3-4B-Thinking-2507](https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507/blob/768f209d9ea81521153ed38c47d515654e938aea/README.md)
   (revision `768f209d`) and
   [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/README.md)
   (revision `cdbee75f`).
5. Edward J. Hu, Yelong Shen, Phillip Wallis, Zeyuan Allen-Zhu, Yuanzhi Li, Shean Wang, Lu
   Wang, and Weizhu Chen. 2022. "LoRA: Low-Rank Adaptation of Large Language Models." In
   *International Conference on Learning Representations (ICLR 2022)*.
   [OpenReview](https://openreview.net/forum?id=nZeVKeeFYf9) ·
   [arXiv:2106.09685](https://arxiv.org/abs/2106.09685).
6. Song-Lin Lv, Weiming Wu, Rui Zhu, Zi-Jian Cheng, and Lan-Zhe Guo. 2026. "Can Agents
   Generalize to the Open World? Unveiling the Fragility of Static Training in Tool Use." In
   *International Conference on Machine Learning (ICML 2026)*.
   [OpenReview](https://openreview.net/forum?id=G3hX5Fkrg7) ·
   [arXiv:2607.01084](https://arxiv.org/abs/2607.01084). Introduces PAFT
   (Perturbation-Augmented Fine-Tuning).
7. Xiaolin Zhou, Aojie Yuan, Zheng Luo, Zipeng Ling, Xixiao Pan, Yicheng Gao, Haiyue Zhang,
   Jiate Li, Shuli Jiang, Prince Zizhuang Wang, Zixuan Zhu, Jinbo Liu, Ryan A. Rossi, Hua Wei,
   and Xiyang Hu. 2026. "AgentRobustBench: A Sim-to-Real Benchmark and Domain-Randomized RL
   Recipe for Tool-Use Agents." In *Advances in Neural Information Processing Systems (NeurIPS
   2026), Evaluations and Datasets Track*.
   [OpenReview](https://openreview.net/forum?id=gsyvQACB3x) ·
   [arXiv:2605.11928](https://arxiv.org/abs/2605.11928). Introduces the ToolRL-DR training
   recipe.
8. Zhiwei Zhang, Fei Zhao, Rui Wang, Zezhong Wang, Bin Liang, Jiakang Wang, Yao Hu, Shaosheng
   Cao, and Kam-Fai Wong. 2026. "Robust Tool Use via Fission-GRPO: Learning to Recover from
   Execution Errors." In *Proceedings of the 64th Annual Meeting of the Association for
   Computational Linguistics (Volume 1: Long Papers)*, pages 40477–40491.
   [ACL Anthology](https://aclanthology.org/2026.acl-long.1880/) ·
   [arXiv:2601.15625](https://arxiv.org/abs/2601.15625).
9. Sri Vatsa Vuddanti, Aarav Shah, Satwik Kumar Chittiprolu, Tony Song, Sunishchal Dev, Kevin
   Zhu, and Maheep Chaudhary. 2025. "PALADIN: Self-Correcting Language Model Agents to Cure
   Tool-Failure Cases." arXiv preprint.
   [arXiv:2509.25238](https://arxiv.org/abs/2509.25238).
10. Xiaonan Xu and Wenjing Wu. 2026. "MCP Error Messages Written for Developers Hurt the Most
    Capable Agents Most." arXiv preprint.
    [arXiv:2609.35381](https://arxiv.org/abs/2609.35381).