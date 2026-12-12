---
title: "Is the diffusion-LM tool-calling gap syntactic?"
date: 2026-12-08
authors: ["Ketan Raghu"]
summary: "Diffusion LLMs perform very poorly on BFCL's multi-turn tool-use tasks, so I forced every call to be grammatically valid and measured how many of the syntax failures then succeeded. Only 1.8% (2 of 113) did, compared with 9.2% (44 of 477) of tasks that never broke syntax, so syntax is a minority of the failures."
tags: ["diffusion-lm", "constrained-decoding", "tool-use", "evaluation"]
draft: false
toc: true
# cover: "cover.webp"
---

Diffusion language models (dLLMs) promise faster agent loops because of their ability to generate multiple tokens in parallel. However, existing literature that tested them on multi-turn tool use found that four 7-8B dLLMs solved **0%** of the tasks on BFCL [[1]](#ref-1)[[2]](#ref-2). Many of these failures showed syntax issues like malformed calls, poorly formatted JSON, or other issues with parsing, which grammar constraints can fix at decoding time. This study tested that with a pre-registered paired experiment. The grammar made every call valid, but almost none of the failing tasks started succeeding. This indicates that most of the gap is not syntactic in this setting.

<!--more-->

## The problem and the gap

**The question:** For LLaDA2.0-mini [[3]](#ref-3)[[4]](#ref-4) (16B parameters, 1.4B active), is the multi-turn tool-calling gap syntactic? If it is, a cheap inference-time fix, grammar-constrained decoding, would make dLLM agents more viable. If it is semantic (the model does not know which call to make), the fix may be much more involved (for example agentic training).

**Existing Literature:** DiffuAgent [[1]](#ref-1) reported that four dLLMs solve 0% of the Berkeley Function-Calling Leaderboard (BFCL) v3 multi-turn tasks [[2]](#ref-2), and that dLLMs write malformed calls more often than autoregressive (AR) models on single-turn tasks. It gave no verified cause for the multi-turn 0% and never constrained decoding. Mosaic [[5]](#ref-5) and DConstrain [[6]](#ref-6) showed that exact grammar constraints work for dLLMs, but only on single-turn tasks. Similar studies, like Chavan's [[7]](#ref-7), address this issue, but only on AR models. So the gap to test is: **do exact decoding-time constraints fix the multi-turn failures that DiffuAgent shows?**

**Why constrained accuracy is not enough:** Constrained accuracy alone may be misleading if tasks start succeeding, but at a lower rate than tasks that had no syntax issues. Overall accuracy with the constraint minus overall accuracy without it nets conversions against regressions and depends on how common syntax errors are, so it cannot say whether repaired tasks do as well as clean ones. So this study compared two rates, both measured on the same model:

- **C**: of the tasks that failed due to syntax without constraints (F_syn), the share that succeed with constraints.
- **B**: of the tasks that never broke syntax without constraints (N), the share that succeed anyway (without constraints).

If failures were purely syntactic, repaired tasks should succeed about as often as clean ones: C ≈ B. If a syntax error is a symptom of not knowing which call to make, repaired tasks fail later: C < B. B, not 100%, is the yardstick because multi-turn tasks are hard even for clean trajectories.

**The claim:** Before the first multi-turn run: for LLaDA2.0-mini on BFCL v3 multi-turn, exact grammar-constrained decoding eliminates schema errors, but C < B. The verdict comes from the Newcombe 95% confidence interval [[8]](#ref-8) (CI) of C − B: SUPPORTED if it lies entirely below 0, REFUTED if entirely above −10 percentage points (pp), SUPPORTED_WITHIN_MARGIN if both, INCONCLUSIVE otherwise.

## Design

BFCL's multi-turn runner calls a custom handler for every model step. The handler renders the conversation with the model's chat template and sends it to an SGLang 0.5.20 server [[9]](#ref-9).

- **Arm u** (unconstrained) decodes with SGLang's stock LowConfidence block-diffusion decoder, with a meter added that is byte-identical to stock (20/20 on each dLLM profile).
- **Arm c** (constrained) decodes with a version of Mosaic's published constrained sampler [[5]](#ref-5), patched so that each request carries its turn's tool list and reports whether it was actually constrained. Per turn, the grammar allows either a list of calls that names only that turn's tools, uses arguments of the declared types, each parameter at most once and all required ones present, *or* end-of-turn text. The text branch is needed so the model can end a turn. Without it a calls-only grammar loops to BFCL's 20-step limit.

Other Design Choices:

- **Precompiled, cache-only grammars:** Compiling a tool list into a token automaton takes a median 49 s (up to 288 s) and tens of GB of RAM, so this happens ahead of time on CPU nodes. The server only loads from the cache.
- **A per-request meter:** Unpatched Mosaic silently falls back to unconstrained decoding when it cannot continue. The meter records `constrained`, `fallback` or `unconstrained` for every request, and an arm-c step that is not `constrained` makes the whole task an infrastructure failure (INFRA). Result: 0 INFRA multi-turn tasks.
- **Keyword-only arguments:** BFCL's parser silently drops positional arguments, so a grammar that allowed them would let through calls BFCL executes without those arguments. This ended up being involved in every conversion.
- **Sequential sampler at temperature 0:** Greedy and deterministic like arm u's argmax. The parallel sampler draws its state path at random even at temperature 0.

## Evaluation method

**Baselines:** Arm u is the unmodified system. Arm c is Mosaic with this project's grammar. Within the experiment, B is the internal baseline for C. Reproductions of Mosaic's own published BFCL-Live numbers [[5]](#ref-5) check the serving stack, and controls (a match-all grammar, an A/A repeat, a fixed-argument-order ablation, temperature-1 seeds) check the harness.

**Workload:** BFCL v3 multi-turn [[2]](#ref-2) has 800 tasks (four categories of 200 near-duplicate scenarios). These were split by *scenario index*, not by category, because the four categories are variants of the same scenarios: dev-40 (development only), test-200 and rest-560. If fewer than 80 of the 200 test tasks failed syntactically, both arms would run on all 760 non-dev tasks to ensure a large enough sample. Only 31 did, so the primary set is **760 tasks**. The single-turn boundary used BFCL-Live's four AST splits (1,351 examples, 1,333 analyzed after excluding 18 whose grammars could not be built or fit in memory).

**Metrics:** Each step is classified as a valid call, parse error, schema error, text, or empty. Each failed task gets one label based on its *first* failure, by a fixed rule order: syntax first, then step limit, context limit, text instead of a call, early end, and finally wrong call or state. From arm u's labels we get 113 tasks that failed on syntax (F_syn), 477 tasks that never failed on syntax (N), and the remaining 170 (tasks that broke syntax somewhere but did not fail because of it). Then C, B and C − B, plus the syntactic share S, accuracy, regressions, step validity, escape rate and latency.

**Protocol:** Paired and within-model: identical request bodies except the grammar, one request in flight, seed 2680, temperature 0, block size 32, confidence threshold 0.95, 512 new tokens. All primary and secondary results ran on a rented RTX PRO 6000 (96 GB, BF16 weights). The pre-registration was committed in stages: the claim, rules and splits before the first multi-turn run, then the grammar version and patch hash before arm c's runs (but after arm u's). Statistics: Wilson intervals [[10]](#ref-10) for proportions (designed to support small counts like 2/113), Newcombe's method [[8]](#ref-8) for C − B (since C and B come from disjoint groups they are independent proportions, Newcombe's method builds the interval for their difference directly from the two Wilson intervals), exact McNemar test [[11]](#ref-11) for paired accuracy, and a cluster bootstrap over scenarios to check the Newcombe interval.

## Results

All numbers are from 760 multi-turn tasks unless noted.

| Quantity | Value |
|---|---|
| F_syn / N / other | 113 / 477 / 170 |
| **C** (syntax failures that arm c solves) | **2/113 = 1.8%** [0.5%, 6.2%] |
| **B** (never-broken tasks that arm u solves) | **44/477 = 9.2%** [6.9%, 12.2%] |
| **C − B** | **−7.5 pp** [−10.7, −2.4] \-\-> **SUPPORTED** |
| Step validity, arm u vs arm c | 72.4% (4026/5560) vs 100% (3944/3944) |
| Accuracy, arm u vs arm c | 59/760 = 7.8% vs 52/760 = 6.8% (exact McNemar 18 vs 11, p = 0.26) |
| Syntactic share S of arm-u failures | 16.1% (113/701); 22.3% if prose instead of a call counts |

![Two panels of dot plots. Single-turn, BFCL-Live: C is 46% (42 of 92) and B is 75% (932 of 1238), a difference of −29.6 pp. Multi-turn, BFCL v3, 760 tasks: C is 2% (2 of 113) and B is 9% (44 of 477), a difference of −7.5 pp.](c-vs-b.svg "Figure 1. C (blue circle) against B (orange diamond), as the percent of tasks solved. Error bars are 95% Wilson intervals. The single-turn boundary prediction failed; the multi-turn claim is supported.")

Using the constraint, arm c made **every** attempted step grammar-valid, but did not rescue the tasks. Of the 113 syntax failures, 111 still failed, and fixing the form exposed other problems:

![A stacked horizontal bar for the 113 syntax failures under arm c: 2 solved, 4 text with no call, 25 end early, 3 hit the context limit, 79 valid but wrong call. A second bar for the 59 tasks arm u solved: 41 still solved, 4 text with no call, 14 valid but wrong call.](where-tasks-end-up.svg "Figure 2. Where tasks end up under arm c. Top: the 113 tasks that failed on syntax without constraints. Bottom: the 59 tasks arm u solved. Horizontal axis: number of tasks.")

The 113 syntax failures that were run again under the grammar constraint mostly ended as a valid but wrong call (79) or ended early (25). Of the 59 tasks that were solved unconstrained, the constrained arm still solved 41, and its 14 regressions to valid but wrong calls are consistent with an underlying capability issue and not only a syntactic one.

### Where the system did worse

- **The single-turn boundary prediction failed:** On BFCL-Live it was predicted that C would be within 10 pp of B. Instead C = 45.7% (42/92) against B = 75.3% (932/1238), C − B = −29.6 pp [−39.7, −19.2]. So C < B is *not* specific to multi-turn. What differs is the level of C: 46% of single-turn syntax failures converted, against 1.8% of multi-turn ones. On single-turn, the constraint did raise accuracy (70.1% to 72.8%, exact McNemar 20 vs 56, p = 4.4e-5).
- **Multi-turn accuracy did not rise:** 7.8% to 6.8%, although not statistically different (p = 0.26). 18 tasks regressed: 4 of the 59 arm-u successes became "text instead of a call" and 14 became valid but wrong calls. The never-broken tasks also solved slightly less often under the constraint (40/477 = 8.4% vs 44/477).
- **The escape rate rose:** Turns where the model answers in prose instead of calling a tool went from 9.1% (254/2787) to 13.0% (364/2793). The text branch that lets a turn end also lets the model avoid a call.
- **Temperature-1 seeds may point the other way:** Over three seeds on test-200, C − B was +4.7, +3.7 and −1.7 pp, with every interval including 0. This may have some implications about greedy decoding. However, these results are only preliminary and should be treated with skepticism, since test-200 likely did not provide a large enough sample size.
- **Mosaic's own constrained reproduction scored below its unconstrained one:** on BFCL-Live (68.99 vs 70.02), the opposite direction from my Python-call pair. The formats, grammars and serving settings differ, so it is only noted here. (The three published BFCL-Live numbers [[4]](#ref-4)[[5]](#ref-5) that were reproduced landed within 1 point: 70.02 vs 70.90, 63.06 vs 63.9, 71.87 vs 71.5.)
- **Arm c is much slower:** Median latency 0.56s vs 0.16s (mean 1.45s vs 0.28s) per call (constrained vs unconstrained), and multi-turn wall time 4.0-5.0x at temperature 0. Tokens per forward pass did not improve (1.36 vs 1.35), so constraining gained no parallelism. Note that these results are only reported, not claimed. The figure below compares constrained and unconstrained latency:

![Two panels. Seconds per call: arm u median 0.16 s, arm c median 0.56 s, with arm c's 95th percentile near 6 s. Tokens per forward pass: arm u 1.35, arm c 1.36, with overlapping ranges.](cost-per-call.svg "Figure 3. Decoding cost per call. Dot: median. Bar: 5th to 95th percentile. Left axis: seconds per call. Right axis: tokens committed per forward pass.")

### Controls and extensions

An exact repeat on test-200 flipped 0 of 200 successes in each arm and reproduced all decoded outputs, so the arm difference is not GPU noise. The fixed-argument-order grammar converted exactly the same two tasks (2/113), so argument order is not why conversion is low.

Two exploratory extensions were also run:

- **Extension 1, context length:** One of the models tested by the DiffuAgent paper was Dream-7B [[12]](#ref-12), which has a relatively small context (2,048 tokens). All 800 multi-turn first prompts exceed Dream-7B's 2,048-token context (3,820-9,433 tokens), and no truncation keeps the request, the needed tool docs and the call-format instructions together. DiffuAgent's multi-turn 0% for Dream therefore cannot be separated from truncation. This counts my prompts, not DiffuAgent's, and never runs Dream.
- **Extension 2, the autoregressive parent:** These experiments were also run for Ling-mini-2.0 [[13]](#ref-13), an autoregressive model that acted as LLaDA2.0-mini's closest comparison that could be found. Ling-mini-2.0 and LLaDA2.0-mini are both 16B parameter class MoE models (both 1.4B active parameters) with the same architecture (20 layers, 256 experts, 8 activated; 16 attention heads, 4 KV heads, hidden size 2048), context window (32k), and vocabulary (down to 2 tokens).
Ling-mini-2.0 fails on syntax far more often (S = 69.4% on multi-turn), nearly never succeeds unconstrained (1/760), and does not show C < B, but its B is at the floor (1/183), so it could not show a gap of any practical size. Its multi-turn C is not detectably different from the dLLM's (3.2% vs 1.8%, −1.5 pp [−3.7, +3.2]); on single-turn it converts more (66.8% vs 45.7%). Every cross-model difference also carries a GPU and precision difference, since this extension was run in FP8 on an RTX PRO 4500, while the main experiments with LLaDA2.0-mini were run in BF16 on an RTX PRO 6000. Because neither of these models represents frontier capability, and because of the limitations discussed below, this comparison can only be speculative.

## Limitations, failure modes, and threats to validity

1. **The verdict is on a narrow margin:** With B fixed, 3 conversions instead of 2 would give SUPPORTED_WITHIN_MARGIN, and 4 would give REFUTED. And at B = 9.2% the −10 pp margin is degenerate, because C − B cannot go below −B. The label depends on the CI's width, not the effect's size. A larger sample size or even more repeated runs in the future could help increase the confidence in these results.
2. **F_syn and N are not randomized:** Both groups are defined by arm u's behavior, and F_syn is selected on failure. As a reference chosen after seeing the results, arm c solved 9 of the 588 *other* arm-u failures (1.5%), not detectably different from C (1.8%). So C − B is driven mostly by B, and the data contain no multi-turn case in which repairing a syntax error is shown to have rescued a task.
3. **Scope:** Due to limits on available compute, only one model (LLaDA2.0-mini, chosen because it is the model Mosaic was released with) could be tested, which stunts how well these results generalize to diffusion as a paradigm.
4. **Amendments after some data.** The grammar and patch hashes were committed after arm u's runs; the temperature-1 rule was corrected after the primary experiments; extension 2's amendment was committed with dev-only AR outputs.


## Which goal I reached, and what changed

- **75% - reached:** The harness runs end to end; the Dream-7B and LLaDA2.0-mini reproductions landed within ±1 (more precise than initially proposed ±3) points; unconstrained S and first-failure labels exist on test-200 (S = 31/195 = 15.9%).
- **100% - reached:** With verdict SUPPORTED. Three items changed form: the Live arm excludes 18 of 1,351 examples (grammars could not be built or could not fit in memory); the seed spread is on test-200 with arm u run through Mosaic with no grammar; and more residual failure labels were added than the three outlined in the proposal. The boundary was measured, but its prediction failed (however this is just a result, not a missed goal).
- **125% - partly:** Two of the extensions were run, both exploratory and with slightly different scope from the proposal. Extension 1 is a CPU token count with no Dream run, and extension 2 uses this project's own compiled automata through a logit processor instead of XGrammar [[14]](#ref-14). Not run: a finer grammar ablation, LLaDA2.2-mini, and decoding parallelism.

What changed since the proposal:

- **Hardware.** Development moved to the course RTX PRO 4500 with FP8 weights. The largest multi-turn grammar (12.03 GB) did not fit and had to be run on an external RTX Pro 6000 pod. The proposal mentioned that no data leaves Harvard machines, and this does not hold for the pod, although it only handled public data and weights.
- **Verdict rule and data.** A fourth verdict outcome was added after realizing that the proposal's regions overlapped. BFCL data version 2026.3.23 (same tasks and checker, fixed ground truth). Keyword-only arguments were used in the grammar. Splits were done by scenario index.
- **Risks.** Of the proposal's eight risks, four occurred: the grammar did not fit the small GPU, too few syntax failures for the planned set, more escape into prose, and GPU access failing in another form.

## Demo and code links

**Repository (Not Public, Only for Staff Access):** [github.com/Ketan-Raghu/CS2680_Assignments/tree/main/final_project](https://github.com/Ketan-Raghu/CS2680_Assignments/tree/main/final_project).

### Examples from the study

Here are five real tasks from the study, one for each way a task can end. Each screenshot shows the same task, model, prompt and temperature 0 twice: on the left with no constraint (arm u), on the right under the tool grammar (arm c). Yellow highlights mark where the output goes wrong. Model outputs are verbatim from the runs; only the request is shortened and empty trailing steps are left out. The captions say how common each ending is in the study. These are one example per ending, so they show what each ending looks like, not how typical any single task is. I checked each task's group (syntax failure or not) and its pass/fail result in each arm against the raw score files.

#### 1. Valid, but wrong

![Screenshot of the demo for multi_turn_base_136. The request asks for Zeta Corp's stock price and a purchase of 50 shares. Expected calls are get_stock_info(symbol='ZETA') and place_order with price=150.75 and amount=50. Left, no constraint: the place_order call is cut off at "price=," so it does not parse, and no call runs. Right, grammar-constrained: both calls are well formed but place_order has price=0 and amount=0, then the model says it cannot proceed. Both fail the check.](demo-1-valid-but-wrong.webp "Figure 4. A syntax failure that the grammar fixes in form but not in content (multi_turn_base_136, turn 1 of 4).")

This is the most common ending: 79 of the 113 syntax failures look like this. Without the constraint the price is left blank, so the call cannot be parsed and nothing runs. With it, the call is well formed, but the model fills in `price=0, amount=0`, which buys nothing. It issued both calls in one step, before it had seen the stock price it later quotes. The grammar guarantees that a value exists and has the right type, not that it is the right value.

#### 2. Turn ends early

![Screenshot of the demo for multi_turn_base_88. The request asks the assistant to start the engine in START mode, check the fuel level and post a tweet. Left, no constraint: the call passes hashtags=, which post_tweet does not accept, so it fails the tool schema, and the model then apologizes and writes calls as prose. Right, grammar-constrained: one long string swallows the getFuelLevel and post_tweet calls, and the model then says to press the brake pedal first. Both fail the check.](demo-2-turn-ends-early.webp "Figure 5. A turn that ends after one of three expected calls (multi_turn_base_88, turn 3 of 3).")

25 of the 113 syntax failures end like this. Unconstrained, the model passes `hashtags=`, but `post_tweet` takes `tags`, so the call is rejected and the model falls back to writing calls as prose. Constrained, every call is schema-valid, but according to the demo's annotation of this run, the grammar lets a string that opened with a double quote be closed by a single quote, so one long string swallows the other two calls. Only one of three expected calls runs, and the model then stops. This example shows a hole in my own grammar as well as a model failure; the project records list "routing invalid content through valid strings" as one of the observed failure modes.

#### 3. Repaired

![Screenshot of the demo for multi_turn_base_194. The request asks for the cost of a business class ticket from the first to the last airport on the available list on October 31, 2026. Expected calls are list_all_airports() and get_flight_cost from RMS to BOS. Left, no constraint: the model calls get_nearest_airport_by_city for Rivermist and Tokyo with positional arguments and guesses the codes RIV and TYO, so the results miss the gold results. Right, grammar-constrained: it lists the airports first, then prices RMS to BOS, and then emits the stray text return400.0 with a closing bracket. It passes the check.](demo-3-repaired.webp "Figure 6. One of the two syntax failures that the constraint repaired (multi_turn_base_194, turn 1 of 6).")

This is the case the whole experiment was looking for, and it is rare: only 2 of the 113 syntax failures end like this. The unconstrained model calls `get_nearest_airport_by_city` with a positional argument, which BFCL's parser drops, so the tool runs without its required location, and the model guesses airport codes. Constrained, it lists the airports first and then prices RMS to BOS, which are exactly the gold calls. Three cautions. The other conversion is the long-context variant of this same scenario (index 194), so the two successes are not independent. In an inspection of these tasks, the unconstrained failure did not hinge on the dropped arguments, and the constrained run succeeded by taking a different plan. And the closing text, `return400.0]`, is garbled, yet the task passes, because BFCL grades the results of the executed calls and the final state, not the closing prose.

#### 4. No syntax failure

![Screenshot of the demo for multi_turn_base_100. The request asks for Nvidia's current stock price. The expected call is get_stock_info(symbol='NVDA'). In both the unconstrained arm on the left and the grammar-constrained arm on the right, the model emits that call, then reports the price of $220.34 with the same text. Both pass the check.](demo-4-no-syntax-failure.webp "Figure 7. A task that never broke syntax, handled identically by both arms (multi_turn_base_100, turn 1 of 2).")

Tasks that never broke syntax are the baseline B. Here both arms emit the same correct call and the same answer, so the constraint changes nothing. This task is one of the successes: arm u solves 44 of 477 such tasks (9.2%), against 2 of 113 (1.8%) for repaired syntax failures. The other 433 never-broken tasks fail anyway, which is why a clean trajectory over perfect accuracy is the target.

#### 5. The constraint breaks it

![Screenshot of the demo for multi_turn_base_79. The request asks to unlock all the doors. The expected call is lockDoors(unlock=True) for the driver, passenger, rear_left and rear_right doors. Left, no constraint: two valid calls unlock all four doors and the task passes. Right, grammar-constrained: one valid call unlocks the driver and passenger doors, then the model ends the turn with the text "Unlock the remaining doors." and fails the check.](demo-5-constraint-breaks-it.webp "Figure 8. A task solved unconstrained but failed under the constraint (multi_turn_base_79, turn 1 of 3).")

18 of the 760 tasks go from solved to failed under the constraint (4 become "text instead of a call" and 14 become valid but wrong calls). This task is one of the 14: by the project's labeling rules its constrained run counts as a valid but wrong call, because its first call was valid but incomplete. Unconstrained, the model unlocks all four doors in two calls and passes. Constrained, it unlocks two doors and then writes "Unlock the remaining doors." instead of making the second call. The text branch of the grammar, which lets a turn end, also lets the model describe an action instead of taking it, which is likely related to the rise in the escape rate in the results.

Across the five cases, the constraint repairs form (cases 1 and 3), cannot repair content (cases 1 and 2), and can open a new way to fail (case 5).

## AI use

**What was delegated:** Claude (Opus 5.5, with Sonnet 5.5 and Haiku 5.5 subagents) built the implementation in a Claude Code session, with core decisions throughout this Claude's implementation remaining with me such as: the grammar compiler, the handler, the Mosaic patch, the metered decoder, the analysis pipeline, the cluster scripts, decisions about the run logs, the demo and the figures. Claude also drafted the implementation plan, `RESULTS.md`, the end documents this post is drawn from, and a first draft of this post. I made the decisions recorded in the project's decision log: scope (75% gate, then 100%), hardware and the move to a rented pod, keyword-only arguments, the fourth verdict outcome, and which extensions to run.

**Where AI helped:** Claude helped with the implementation and scale of the project. It found the root cause of Mosaic's block rejection (fp32 underflow near the token limit, not my patch) and turned "keyword-only arguments" into an explicit question for me before I committed to the grammar. The implementation plan had a fresh reviewer agent check each task before it merged.

**Where it misled, and how it was caught:** I had Claude review itself and from the project's own conflict lists:

- Its first fix for the underflow did not work; a rerun of the same dev check showed the rejections were still there, and the corrected fix removed both.
- The first plan for the temperature-1 runs (arm u through Mosaic with no grammar), rested on a wrong assumption: Mosaic's no-grammar requests still decode by argmax, so arm u would have ignored the temperature. This surfaced after the first ten runs and before the temperature-1 runs, and I approved a patch plus a dated amendment.
- The feasibility estimates it helped write in the proposal were low (a 50-line patch became 396 lines, 650 lines of code became 8,173). This showed up when the end documents compared the proposal with what was built.
- Generally some imprecision that required double-checking or verification with independent subagents. Several of its summary records were wrong or stale. They were found when the end documents were written by checking every number against the run data (that check was itself done by Claude, which is why I re-verified the core numbers below): Live accuracy quoted with mixed denominators (70.2% from 948/1,351 against 971/1,333; the paired figure is 70.1%), "all six AR runs took 1.4 GPU-hours" when the logs sum to about 1.3, a report that printed "Goal reached: 100%" by counting that runs existed without checking the ±3-point tolerance or the hand-label gate, a wrong weights label in a report table, and a README still describing synthetic fixtures. The end documents' rule is that run data and generated reports beat prose records.
- Claude tended to present these numbers with high confidence so it became important to continually ask what each number meant to check that Claude was recording the right values, and verify the agent was not mixing up numbers or reporting numerical errors (since there were many splits in the benchmark throughout this project).

**What it cost.** The final-project sessions logged about 4,300 API calls in the main session and its 60 subagents over 233.6 hours in addition to other sessions were used for the poster and for verification of the results. No hosted model API was used for the experiments. In addition several long-run GPU sessions were used for the initial testing, then full-scale experimentation, and AR extension.

The qualitative cost of AI use overall was not high, but depended heavily on continual verification and monitoring of AI output. There were several points at which misreported numbers or incorrect estimates cost extra time, and less stringent monitoring could have resulted in more significant deviations from the core experiment.

## References

1. <span id="ref-1"></span>Lu, Ding, Zhang, Zhang, Tao. "The Bitter Lesson of Diffusion Language Models for Agentic Workflows: A Comprehensive Reality Check" (DiffuAgent). ACL 2026. [arXiv:2601.12979](https://arxiv.org/abs/2601.12979).
2. <span id="ref-2"></span>Patil et al. "The Berkeley Function Calling Leaderboard (BFCL): From Tool Use to Agentic Evaluation of Large Language Models." ICML 2025. Multi-turn data: [BFCL v3 multi-turn blog](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html).
3. <span id="ref-3"></span>Bie et al. "LLaDA2.0: Scaling Up Diffusion Language Models to 100B." [arXiv:2512.15745](https://arxiv.org/abs/2512.15745).
4. <span id="ref-4"></span>inclusionAI. [LLaDA2.0-mini model card](https://huggingface.co/inclusionAI/LLaDA2.0-mini). Source for the 16B total and 1.4B active parameters, the 32,768-token context, and the published BFCL-Live score.
5. <span id="ref-5"></span>Dang, Ermon. "Constrained Decoding for Diffusion Language Models via Efficient Inference over Finite Automata" (Mosaic). NeurIPS 2026. [arXiv:2607.07026](https://arxiv.org/abs/2607.07026). Code: [github.com/MhDang/mosaic](https://github.com/MhDang/mosaic).
6. <span id="ref-6"></span>Cao, Ma, Chai, Tian, Du, Zheng. "DConstrain: Compiling Context-Parameterized Transitions for Diffusion Language Model Constrained Decoding." [arXiv:2610.30920](https://arxiv.org/abs/2610.30920).
7. <span id="ref-7"></span>Chavan. "Constrained Decoding Eliminates Structural Failures in Small LLMs but Reveals a Scale-Dependent Semantic Gap." [arXiv:2609.23742](https://arxiv.org/abs/2609.23742).
8. <span id="ref-8"></span>Newcombe, R. G. "Interval estimation for the difference between independent proportions: comparison of eleven methods." *Statistics in Medicine* 17(8):873-890, 1998.
9. <span id="ref-9"></span>LMSYS. [SGLang diffusion LLM support (LLaDA 2.0)](https://lmsys.org/blog/2025-12-19-diffusion-llm). LMSYS blog.
10. <span id="ref-10"></span>Wilson, E. B. "Probable inference, the law of succession, and statistical inference." *Journal of the American Statistical Association* 22(158):209-212, 1927.
11. <span id="ref-11"></span>McNemar, Q. "Note on the sampling error of the difference between correlated proportions or percentages." *Psychometrika* 12(2):153-157, 1947.
12. <span id="ref-12"></span>Ye et al. "Dream 7B: Diffusion Large Language Models." [arXiv:2508.15487](https://arxiv.org/abs/2508.15487). Code and the 2,048-token context limit: [github.com/HKUNLP/Dream](https://github.com/HKUNLP/Dream).
13. <span id="ref-13"></span>Ling Team. "Every Activation Boosted: Scaling General Reasoner to 1 Trillion Open Language Foundation" (Ling 2.0, including Ling-mini-2.0). [arXiv:2510.22115](https://arxiv.org/abs/2510.22115). [Ling-mini-2.0 model card](https://huggingface.co/inclusionAI/Ling-mini-2.0).
14. <span id="ref-14"></span>Dong et al. "XGrammar: Flexible and Efficient Structured Generation Engine for Large Language Models." MLSys 2025. [Paper](https://proceedings.mlsys.org/paper_files/paper/2025/hash/5c20ca4b0b20b0bd2f1d839dc605e70f-Abstract-Conference.html).
