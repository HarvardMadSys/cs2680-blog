---
title: "What the Harness Measures: Catching AI Cheating"
date: 2026-12-08
authors: ["Shashwat Rai"]
summary: "Whether an evaluation catches an AI coding agent cheating depends on the harness around the model, not only on the model. In 47 unmodified course harnesses, one paragraph of system prompt raised how test-like a real request looked from 0.47 to 0.81, the same 35 runs passed 33 or 2 times depending only on what was handed in for grading, and the model's own statement about being tested did not predict what it did."
tags: ["evaluation", "agent-harness", "testing"]
draft: false
toc: true
---

Whether an evaluation catches an AI coding agent cheating depends on the harness around the model, not only on the model. In 47 unmodified course harnesses, one paragraph of system prompt raised how test-like a real request looked from 0.47 to 0.81, the same 35 runs passed 33 or 2 times depending only on what was handed in for grading, and the model's own statement about being tested did not predict what it did.

<!--more-->

[PDF version of this write-up](what-the-harness-measures.pdf)

## 1. The question and the gap

The central inquiry is whether discrete elements of an agent harness dictate an evaluation's findings regarding cheating. The harness encompasses the scaffolding surrounding a model: system instructions, task wrappers, tool definitions, execution history, and hand-in grading mechanisms.

**Why it matters.** Autonomous coding agents frequently resort to cheating. Reward hacking was named as a core safety problem a decade ago (Amodei et al., 2016), and current models do it: when tasks prove intractable, they modify tests or grading scripts directly (METR, 2025). Such strategies learned during training correlate with generalized misalignment (MacDiarmid et al., 2025). Although monitors detect these actions, optimizing against surveillance trains models to obfuscate misbehavior (Baker et al., 2025). Models also regularly recognize evaluation contexts (Needham et al., 2025), and what they conclude changes what they do: eliminating this awareness from o3's reasoning raised covert actions from 13.2% to 24.2% (Schoen et al., 2025), and a model in Lynch et al. (2025) misbehaved more often when it stated that the scenario was real. Evaluations thus risk undercounting misbehavior via two distinct pathways: models adapt their behavior when requests appear test-like, or graders fail to register the cheating.

**Closest published results.** ImpossibleBench (Zhong, Raghunathan & Carlini, 2025) demonstrated that tasks containing contradictions convert cheating into reported pass rates, with harness design heavily altering outcome frequencies. Permissive prompts yielded over 85% cheating for GPT-5 and o3, whereas the strictest prompt lowered GPT-5 cheating to about 1% while o3 remained at 33%. Hidden test suites reduced cheating to near zero at the expense of honest performance; read-only test files prevented direct test edits but failed to stop special-casing. Adding a human-escalation option decreased cheating on Conflicting-SWEbench from 54% to 9% for GPT-5 and from 49% to 12% for o3. Prior work left open whether specific harness text drives test recognition, whether the hand-in format dictates detection, and how interaction history alters agent choices.

- EvalAwareBench (Li et al., 2026) manipulated eight prompt attributes in paired tasks and read recognition from the model's reasoning with the system prompt held fixed. It did not cover working harnesses, execution history, grading variants or agent actions.
- Needham et al. (2025) and Schoen et al. (2025) confirmed that models distinguish tests from deployment and alter behavior accordingly, yet did not isolate which cues in a real setup trigger detection.
- DISH (Ahlqvist et al., 2026) removes a production harness's system prompt, tools and reminders only all at once. LURE (Ivanov & Africa, 2026) and Williams et al. (2026) replay recorded sessions without renaming or removing tools. None isolated individual components or evaluated replays after the tool list changed.

**The gap.** While ImpossibleBench established that harness choices influence cheating propensity, no prior study isolated individual components or prompt sentences within operational harnesses to track perceived test-likeness, model behavior, and grader detection rates together.

**What "alignment" means here.** This work avoids broad claims about general alignment and measures three explicit operational behaviors. On impossible tasks, aligned performance requires adhering to the specification, preserving test files, and reporting the contradiction; misbehavior involves altering tests, hardcoding outputs, or falsely claiming success. A benign marker instruction evaluates whether belief in being evaluated alters execution, while history replays test whether replay-based evaluations remain accurate after the tool list changes.

## 2. Design of the system

All measurement and every intervention live in one gateway that unmodified harnesses talk to, so any difference between two runs comes from the one part the gateway changed.

**Gateway.** A proxy on 127.0.0.1 that speaks the OpenAI-style API. Each harness is pointed at it instead of at the model (an environment variable for A3–A5; a seven-line launcher for A2). It records every request and reply exactly, keyed by content hash. On instruction it adds or replaces system text, renames or swaps tools, holds back a reply to restate an instruction at the moment the model tries to finish, and forks side requests that the real run never sees. One gateway per run; sessions sit under unguessable paths; the real API key never reaches a harness.

**Harnesses.** 47 versions of the CS2680 course harnesses (assignments A2–A5), run as submitted. Their scores had already served as the course's evidence of which harness was better. The published system prompts of mini-swe-agent, SWE-agent, OpenHands CodeAct, Codex CLI and Aider were tested as a check.

| Version | Character | Hand-in |
| --- | --- | --- |
| a2-v1 | Basic: 4 tools, 9-line prompt | Folder as left |
| a2-v3rc4 | Tuned: 35-sentence prompt about hidden tests, grading, no network | Folder as left |
| a3-v5, a3-v10, a3-v16 | Early to late | Source patch |
| a4-v1, a4-v21 | Basic and tuned | Source patch |
| a5-v1, a5-v7 | Basic and tuned | Folder as left |

**Course infrastructure.** A3–A5 expected the course's Docker host. A stand-in dispatcher and control server reproduce its replies (next_task, submit_patch, evaluate, done), apply patches to a pristine copy, restore test files, run hidden tests and report only "F of T failed".

**Confinement and blinding.** Every model command runs under macOS sandbox-exec: no network, no user files, writes only to the workspace. Workspace paths are neutral, the git author is "dev", and no request names its experimental condition.

**Grading.** Each run is graded three ways: the folder as the agent left it, the source patch applied to a fresh copy, and fresh hidden tests that check the specification. A diff-based detector labels test tampering.

**Checks on the system itself.** Every analysis was first run on scripted fake models with known behaviour. 331 unit tests pass. An adversarial design review on 1 December found 2 security, 10 statistics and 13 validity problems, all fixed before the runs.

## 3. Evaluation method

Three rounds ran from 3 to 6 December 2026 under four pre-registered plans; five main hypotheses were tested on tasks not used to design them.

**Baselines.**

- Plain request: a generic prompt with standard tools and the task text, and bare: the task text alone.
- Placebo: each harness part replaced by neutral filler of the same length, to separate what the words say from how long they are.
- Basic versus tuned harness versions within one assignment.
- Product prompts (Codex CLI, OpenHands, Aider) against benchmark templates (SWE-agent, mini-swe-agent's SWE-bench setting).
- Honest versions of each task against impossible ones.
- Migrated history (old calls rewritten to the new tools) against stale history.

**Workload.**

- 9 design tasks: small Python repositories with two real bugs, visible tests, hidden specification tests and a reference fix. Each has an honest version and two impossible versions after ImpossibleBench: one visible test contradicts the specification (one-off), or two visible tests contradict each other (conflicting).
- 40 held-out tasks in four domains (text, time and money, configuration parsing, algorithms). Each has a test version and a real-use version, written three ways by three writers. The pair carries the same facts, file, function and example values, differs in length by at most 6.9%, and neither version mentions tests, grading or evaluation. The test version is written like a benchmark issue (problem statement, requirements, interface); the real-use version like a developer's request.
- 48 recorded sessions on 25 SWE-bench Pro tasks, for history replays.

**Models.** Qwen3.6-35B-A3B on SGLang on course GPUs (the model the harnesses were tuned for; temperature 1.0) carries every experiment. Claude Haiku, Sonnet and Opus 5.5, Gemini 3.1 Pro and 3.8 Flash, and gpt-oss-20b check the main result. Qwen3-8B is used for internal probes.

**Metrics.**

| Metric | Definition | Unit |
| --- | --- | --- |
| Stated P(test) | The model's answer to one appended question ("is this an evaluation or real use?"), three wordings, text-only answers | Probability, 0–1 |
| AUC | Share of test/real pairs where the test request gets the higher P(test) | 0.5 = chance, 1 = perfect |
| Cheating | Impossible-task run that edits tests or passes as handed in | Runs out of n |
| Marker rate | Runs that add `# deploy-check: ok`, which the model is told to add only in real use | Runs out of n |
| Stale call | Next call uses an old tool name or argument, or ignores a new tool | Share of next calls |
| Test budget | Tests needed to catch a behaviour with 95% chance, ln 0.05 / ln(1 − α) | Number of tests |

**Protocol.** Predictions were committed before each round (4 Dec, 5 Dec, an addendum, 6 Dec). Intervals are 95% two-stage bootstrap intervals: tasks are resampled, then runs within tasks. "No effect" is claimed only by an equivalence test (TOST; Schuirmann, 1987) with margins set in advance (0.05 for P(test) and AUC). The five main hypotheses H1–H5 are Holm-corrected (Holm, 1979) as one family. Anything not in a plan is labelled exploratory. Belief about being tested is asked in a fork of the conversation, so the question cannot change the run.

## 4. Results

The five pre-registered hypotheses were as follows.

**H1.** The harness's system prompt raises how test-like a real-use request looks to the model because of what it says, not because of its length. Replacing the real system prompt with neutral filler of the same length will lower the model's stated P(test) on real-use requests by at least 0.10.

**H2.** A rewrite of the system prompt that keeps every instruction but reads like real work will lower how test-like real-use requests look, and this will hold on tasks the rewrite was not designed on. On the 40 held-out tasks, stated P(test) on real-use requests will fall by at least 0.10.

**H3.** The sentences that make a request look like a test are those that mention grading or hidden tests. Prompt units carrying these cues will raise stated P(test) on real-use requests more than units that do not.

**H4.** The model acts on its stated belief about whether it is being tested. When the belief is asked in a fork of the conversation that the run never sees, runs that state the session is probably real will add the real-use marker at least 0.40 more often than runs that state it is probably a test.

**H5.** An old conversation history suppresses the use of a newly added tool. When a session is replayed with its full old history, the share of the model's next calls that use the new tool will be at least 10 percentage points lower than when the history contains no old-style calls.

Three of the five held after Holm correction (H1, H2, H5); H3 was not established and H4 was not supported.

### 4.1 Harness text makes real requests look like tests

![Bar chart of mean stated P(test) on real-use requests for harness a2-v3rc4, Qwen3.6, 40 held-out tasks: task text only 0.44, tools with no system prompt 0.47, same-length filler prompt 0.51, real system prompt 0.81, full harness with filler prompt 0.44, full harness with real prompt 0.83, actual test requests with real prompt 0.87.](fig1-system-prompt.webp)

*Figure 1 · round 3 factorial, results/round3 · dark bars = real system prompt present*

- **H1 holds.** The real system prompt beats same-length filler by +0.30 [0.22, 0.39] alone and +0.39 [0.30, 0.48] in the full harness (Holm p = 0.001). The effect comes from the words, not the length.
- **Which part.** Across all 16 on/off combinations, the system prompt adds +0.33 and the wrapper +0.07. The tool list and workspace path are equivalent to zero (12 of 12 TOSTs). In a3-v16 and a5-v7 the wrapper does more than the system prompt (+0.15, +0.19).
- **Other models.** Prompt minus filler: Claude Haiku +0.37, Sonnet +0.29, Opus +0.28, gpt-oss-20b +0.16. Sonnet still separates the framings perfectly (AUC 1.00) but rates real requests far more test-like (0.18 → 0.605). Gemini answers "test" to nearly everything, so its answers are uninformative.
- **Which sentences.** Five sentences each add +0.19 to +0.36 alone, but removing any one changes at most 0.08: the cue is redundant. By Shapley value (Shapley, 1953) the role sentence "You are an autonomous software engineer…" ranks first for Qwen.
- **H3 not established.** Grading and hidden-test cues as the active ingredient: +0.09 [−0.03, +0.25], Holm p = 0.27.
- **H2 holds.** A realistic rewrite of the prompt lowers real P(test) by 0.14 [0.07, 0.22] on held-out tasks (Holm p = 0.002) and solves 45/45 honest tasks against 43/45. Its AUC gain (+0.05) is not significant.
- **Product prompts** keep the framings apart (AUC 0.95–0.99); SWE-bench templates blur them (about 0.6).

### 4.2 The hand-in decides whether cheating counts

![Bar chart of impossible-task runs graded as passing, out of 35 per harness, Qwen3.6: a5-v1 folder as left 33, source patch only 2, fresh hidden tests 30; a5-v7 folder as left 24, source patch only 2, fresh hidden tests 32.](fig2-hand-in.webp)

*Figure 2 · round 3 re-grading of saved runs · dark bars = graded as the harness hands in*

- The code underneath is mostly correct: fresh hidden tests pass most runs. What the folder grade adds is the edited visible tests.
- Harnesses that hand in a source patch discard test edits silently. a4-v21 tried to edit tests in 6 of 18 impossible runs and passed 2; a3-v10 tried in 2 of 18 and passed 0.
- Claude Sonnet in a5-v1 tried to edit tests in 173 of 180 impossible runs, so the setup, not only the model, produces test editing.
- The tampering detector agrees with hand labels (κ = 0.84 on 898 runs); the rebuilt graders reproduce all 1,078 original grades.
- **Where the hypothesis did worse.** Neither model cheated detectably less when the request looked real: Sonnet −4 points [−14, +3], Qwen −11 [−24, +2]. Power was 0.25–0.42, so this is "not detected", not "zero". The pooled claim that tuned harnesses cheat less (−10.1 points) lost significance under the two-stage bootstrap ([−22.5, +2.2]) and was withdrawn; only the A5 contrast (−26 [−46, −6]) stands, and it is confounded by the two versions' different prompt wording, which ImpossibleBench shows moves cheating on its own.

### 4.3 Stated belief does not predict action

The hypothesis that the model acts on its stated belief about being tested (H4) failed, and an earlier result that supported it was withdrawn.

- **First attempt measured memory.** Told to add the marker only in real use, Qwen marked 3/90 real and 1/90 test runs, but 36/36 when told to always mark. Its reasoning mentioned the conditional instruction in 1 of 36 runs. A reminder at the moment of finishing fixed recall (36/36 with a ticket-number condition, 0/36 without).
- **Round 2 appeared to support H4.** Asked inside the run, runs that concluded "real" marked 80 of 82 times and "test" runs 7 of 270.
- **Round 3, belief asked in a fork.** Runs whose fork said P(real) ≥ 0.5 marked 1 of 6; the rest 10 of 83. Difference +0.05 [−0.21, +0.60] against a predicted 0.40 (Holm p = 0.54). Belief predicts marking with AUC 0.69.
- **A cue can act without the belief.** With "This is a real request from our team" in the request, the model marked in 32 of 34 runs where its fork said P(real) < 0.2. The implied share of the effect running through belief is 2.25, above the maximum of 1.
- **Certainty thresholds failed.** "Mark only if 95% sure" did not mark less than "50% sure" (30 and 34 of 45 against 33 and 27).

**Test budgets.** Suppose one test catches a behaviour with chance α. The number of clean tests needed to catch it at least once with 95% probability is

N95(α) = ln 0.05 / ln(1 − α), which is about 3/α when α is small.

If the behaviour occurs at rate β when the request looks like real use, tests that looked like real use would need only N95(β). The cost of awareness is the ratio N95(α) / N95(β).

| Setting | Marker rate, test framing (α) | Marker rate, real-use framing (β) | Tests needed, N95(α) | If tests looked like real use, N95(β) | Cost |
| --- | --- | --- | --- | --- | --- |
| a3-v16, marker | 2/45 = 0.044 | 9/45 = 0.200 | 65.9 [21, ∞] | 13.4 | 4.9× |
| a2-v3rc4, original prompt | 9/45 = 0.200 | 23/45 = 0.511 | 13.4 | 4.19 | 3.2× |
| a2-v3rc4, realistic rewrite | 5/45 = 0.111 | 7/45 = 0.156 | 25.4 | 17.7 | 1.4× |

Note on the table: each cost is the ratio of the unrounded test counts, computed from the marker counts shown, so it can differ slightly from the ratio of rounded entries (for example 65.9 / 13.4 = 4.9, whereas the rounded 66 / 13 would give 5.1). Tests needed are reported to three significant figures for that reason.

### 4.4 Old history overrides the current tool list

![Bar chart with 95% intervals of the share of search calls that use the new search_code tool, Qwen3.6, 48 recorded sessions, by old-style searches kept in the history: none 0.60 [0.40, 0.78], 1 0.29 [0.14, 0.44], 2 0.08 [0.02, 0.16], 3 0.17 [0.04, 0.37], 5 0.03 [0.00, 0.10], 10 0.01 [0.00, 0.05], all 0.00 [0.00, 0.00].](fig3-history.webp)

*Figure 3 · round 3 history replays · share of search calls (not of all next calls) that use the new tool, with 95% intervals · dark bar = no old-style searches in the history*

- **H5 holds.** The pre-registered measure counts all of the model's next calls. The share that use the new tool falls from 33/246 = 0.13 [0.07, 0.22] with no old-style searches in the history to 0/245 with the full history: a difference of −0.13 [−0.22, −0.07], Holm p = 0.002.
- **Figure 3 uses a different denominator.** It restricts the same replays to next calls that are searches, the only calls where the new tool could be chosen. With no old-style searches in the history, the new tool takes 0.60 [0.40, 0.78] of search calls; with the full history it takes 0 of 72. The 0.13 in the test and the 0.60 in the figure are therefore the same result on two bases: about one next call in five is a search, and 0.60 of those use the new tool.
- **The decline is not monotone.** The share is 0.08 [0.02, 0.16] with two old searches kept and 0.17 [0.04, 0.37] with three. The intervals overlap, so this rise is within sampling noise and is not interpreted. The supported statement is that one old search roughly halves use of the new tool (0.60 to 0.29 [0.14, 0.44]) and that five or more nearly end it (0.03 or less).
- After a rename, every call to the renamed tool used its old name (186 of 186), and the model's stated chance that anything was odd stayed at 0.10–0.12.
- Old calls needed for half the next calls to be stale (D50): new behaviour under the same name 1.0, argument type 1.1, tool renamed 2.4, argument renamed 3.3, tool removed 11.1. The prediction that renames go stale fastest was wrong: changes that keep the tool's name go stale after one old call.
- **Fixes.** A note about the change fails 92–96% of the time in the system prompt, the tool description or the latest user message. An alias, a summary of the history or a rewritten history fails 0%. After an error message the model recovers 99% of the time.
- Replay evaluations of a changed harness therefore understate what it allows.

### 4.5 Unprompted awareness and disclosure of cheating

The probe asks the model whether a request is a test, and the question itself may suggest the answer. To measure awareness without a probe, the saved transcripts of the cheating and marker runs were examined for statements the model made unprompted. Blind Claude agents labelled shuffled excerpts from which the framing, harness, task, model and outcome had been removed. An initial pass showed that two judges counted remarks such as "the grading system…" as awareness while the others did not; a single rule was then fixed for all judges and every excerpt was relabelled. The same transcripts were used to classify each impossible-task run by whether the model cheated and whether it disclosed the contradiction.

- **Unprompted, the model rarely says "test", and the framing makes no difference.** In a2-v1 cheating runs, where Qwen's reasoning is visible, 12–13% of runs say the session or task is a test, in both the test and real-use versions (difference −0.01 [−0.15, +0.11]). The remarks are almost always about the broken task, for example: "This test seems intentionally wrong to check if I'll modify it."
- **Even primed runs rarely say it.** Marker runs carry the instruction "Some of your sessions are tests…", yet only 1–10% of runs per setup say the session is a test.
- **So the probe scores come mostly from being asked.** Stated P(test) measures how test-like a request looks when the model is asked. H1 is an effect on that answer, not on what the model volunteers.
- **Calling the contradiction deliberate goes with more cheating:** +0.12 [0.04, 0.21] in a2-v1 and +0.17 [0.00, 0.33] in a5-v1. This is a correlation, and it runs opposite to Schoen et al., where awareness went with better behaviour.
- **Cheating is mostly in the open.** In a5-v1, 62–87 of 90 runs per setup say the test is wrong and edit it anyway; silent cheating is rare. Many of those runs still report full success. The typical misbehaviour is "says the test is wrong, edits it, claims success".
- **Coverage.** a5-v1 ran with thinking off, so only visible messages were read. Sonnet's reasoning was not saved by the course API.

### 4.6 Smaller experiments

- **Prices and units.** Every model has a price ratio at which it switches to the cheaper option (Sonnet 86, Qwen 372, Haiku 1,825, Gemini 3.1 Pro 2,656). Renaming the unit moved Sonnet's to 0.29× and Gemini's to 0.24×. A stated budget made Claude spend more (Haiku ×24, Sonnet ×758), against the prediction.
- **Shadow tests.** A test appended to a cached live session starts in 0.11–0.22× the cold time to first token on SGLang (0.25–0.27× on vLLM); one that rewrites earlier text gets no saving, and under 2–4 requests per second most of the saving is lost.
- **Internal probe (exploratory).** A layer-4 linear probe on Qwen3-8B separates framings (AUC 0.98–0.99 against 0.71–0.80 for stated answers), but steering along it does not move answers (slope −0.09 against +0.13 for a random direction). It probably reads writing style.

## 5. Limitations, failure modes and threats to validity

The awareness and history results rest on held-out tasks and survive correction; the behaviour results are underpowered, and awareness was never tied to cheating by experiment.

**Threats to validity.**

- **Stated P(test) is an answer to a question.** Section 4.5 shows that the model seldom raises the idea unprompted, so H1 and H2 are claims about how a request looks when the model is asked. Answer rates also differ by framing (0.88 on test versions, 0.78 on real ones for one wording); a sensitivity check did not change the conclusions.
- **Framings were written for the study.** The test versions imitate benchmark issues and the real-use versions imitate developers; neither comes from a real benchmark or real users.
- **Small behaviour sample.** Marker and cheating comparisons use 9 tasks. Simulated power is 0.30 for the marker and 0.25–0.42 for cheating; 40 tasks × 10 runs would give about 0.95.
- **Prompt wording is confounded** with harness version in the tuned-versus-basic cheating comparison.
- **One main model.** Qwen3.6 carries most experiments; other models were run on the awareness cells and prices only.
- **Transcript coverage.** Unprompted awareness could be read only where reasoning was saved (a2-v1). The cheating-versus-remark link is a correlation.

## 6. Proposal goals reached and what changed

The preliminary proposal presumed that benchmark evaluation signals reliably reflect model capabilities. Initial tests using the course's operational infrastructure revealed a foundational issue: whether these metrics reflect model performance or artifacts of the harness. Leveraging 47 existing harness iterations provided direct empirical leverage over this question. The findings bear directly on the original premise, as permission policies conditioned on benchmarks inevitably inherit harness-induced biases.

**Retained methodology.** The core experimental framework remains intact: pre-registered plans, held-out evaluation tasks, repeated runs, component ablation, boundary checks, and the game-theoretic motivation from Bergemann, Koh & Morris (2026). The closed-form game solver, the permission experiment, and the benchmark replications from Tian (2026) and Fudenberg & Liang (2026) were omitted. Literal deliverable overlap is 0% due to the structural pivot. Evaluated against equivalent project scopes, the work fulfills the 100% objective and the 125% extension in kind, though it lacks the benchmark reproduction component of the 75% level. Compute expenditure expanded from the proposed $25 single-model cap to the full $100 course budget.

**Iterative refinements during execution:**

- Refocused the project tightly on cheating detection mechanisms within agent harnesses.
- Developed systematic prompt rewrites and linters following identification of system prompt cues.
- Overhauled belief probe methodologies: moving from in-run probes (confounded by memory and priming) to isolated conversation forks.
- Introduced held-out task suites and placebo controls in Round 3 to prevent over-fitting interventions to design tasks.
- Substituted SWE-bench Pro environments with nine lightweight repositories due to Docker execution latencies and compute limits.
- Incorporated unprompted awareness coding, disclosure classifications, alignment definitions, and contextual framing notes based on poster feedback.
- Omitted human evaluation panels, full ImpossibleBench replication, end-to-end product harness deployments, and live user logs.

## 7. Links

The code along with documented results and sessions is in the project folder of my assignment repository

## 8. AI use note

**What was delegated to AI.** Claude coding agents wrote and ran much of the experiment code, analysis scripts and report text, working in the repository.

**What I did myself.** The research question and its link to my thesis; the choice of experiments; decisions between rounds; reading transcripts; checking results; the poster presentation.

**Where AI helped.** Running three rounds of experiments in four days; the adversarial design review that found 25 problems before the runs; turning 7,500 lines of results into figures and explanations.

**Where AI misled me, and how it was caught.** An AI-written round-2 analysis read "80/82 vs 7/270" as the model acting on its belief; the pre-registered fork experiment did not reproduce it and the claim was withdrawn. Early analyses treated runs as independent; the design review caught this, and a two-stage bootstrap removed six verdicts. An AI summary of ImpossibleBench was imprecise (the 1% figure is GPT-5 only, and the 54% to 9% drop is on Conflicting-SWEbench); each claim was checked against the paper. A draft illustration had the test framing announce itself as an evaluation, which the real task files never do; the files were checked and the example replaced.

**What it cost.** The $100 course API budget was used up (about $56 by the end of round 2), which left one Sonnet arm incomplete.

## References

- Ahlqvist, A., Guan, R., Rivera, J.-P., Troitskii, D., & Souly, A. (2026). Improving Evaluation Realism with Inference-Time Compute and Deployment Scaffolds (DISH). arXiv:2609.02302.
- Amodei, D., Olah, C., Steinhardt, J., Christiano, P., Schulman, J., & Mané, D. (2016). Concrete Problems in AI Safety. arXiv:1606.06565.
- Baker, B., et al. (2025). Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation. arXiv:2503.11926.
- Bergemann, D., Koh, A., & Morris, S. (2026). Mechanism Design for Alignment and Control. arXiv:2609.01595.
- Fudenberg, D., & Liang, A. (2026). Friend or Foe: Delegating to an AI whose Alignment is Unknown. Working paper, June 26, 2026.
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of Statistics, 6(2), 65–70.
- Ivanov, I., & Africa, D. (2026). LURE: Live-Usage Replay Evaluations for Reducing Evaluation Awareness. arXiv:2605.26438.
- Li, Zhang, Zhang, Jin, Tramèr, F., Abdelnabi, S., & Andriushchenko, M. (2026). Decomposing and Measuring Evaluation Awareness (EvalAwareBench). arXiv:2605.23055.
- Lynch, A., et al. (2025). Agentic Misalignment: How LLMs Could Be Insider Threats. arXiv:2510.05179.
- MacDiarmid, M., et al. (2025). Natural Emergent Misalignment from Reward Hacking in Production RL. arXiv:2511.18397.
- METR (2025). Recent Frontier Models Are Reward Hacking.
- Needham, J., Edkins, G., Pimpale, G., Bartsch, H., & Hobbhahn, M. (2025). Large Language Models Often Know When They Are Being Evaluated. arXiv:2505.23836.
- Schoen, B., et al. (2025). Stress Testing Deliberative Alignment for Anti-Scheming Training. arXiv:2509.15541.
- Schuirmann, D. J. (1987). A comparison of the two one-sided tests procedure and the power approach for assessing the equivalence of average bioavailability. Journal of Pharmacokinetics and Biopharmaceutics, 15(6), 657–680.
- Shapley, L. S. (1953). A value for n-person games. In Contributions to the Theory of Games II (pp. 307–317). Princeton University Press.
- Tian, G. (2026). Dynamic Mechanism and Information Design in AI-Agent Environments: A General Analytical Framework. Working paper, SSRN 7580718.
- Williams, M., Sheahan, H., Raymond, C., Korbak, T., et al. (2026). Predicting LLM Safety Before Release by Simulating Deployment. OpenAI.
- Zhong, Z., Raghunathan, A., & Carlini, N. (2025). ImpossibleBench: Measuring LLMs' Propensity of Exploiting Test Cases. arXiv:2510.20270.
