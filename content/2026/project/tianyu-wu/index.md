---
title: "What decides acceptance in speculative decoding?"
date: 2026-12-12
authors: ["Tianyu Wu"]
summary: "I logged the target and draft distributions at every draft position of Qwen3.8-27B's built-in MTP head across 10 scenarios, 4 temperatures, 3 draft lengths and 3 verifiers. Matching the draft temperature to the target matters most, verifiers differ only on flat tokens, logged p and q predict tokens per step within 0.024, and block verification accepts up to 3.9% more tokens without decoding any faster."
tags: ["speculative-decoding", "inference", "serving", "evaluation"]
toc: true
math: true
cover: "cover.webp"
coverAlt: "Title card: What decides acceptance in speculative decoding? A row of five draft tokens, the first three accepted and the fourth rejected, with the headline numbers 1.5–3.5x faster decoding and flat-token acceptance rising from 0.09 to 0.62."
draft: false
---

Speculative decoding has a simple speed model. A cheap draft proposes $k$ tokens from its
distribution $q$, the target model checks all of them in one forward pass under its own
distribution $p$, and every accepted token is a token the target did not have to generate on its
own. The speed-up follows $\tau$, the number of tokens the target accepts per verify step
(accepted drafts plus the one bonus token, so at most $k+1$).

What decides $\tau$ is less clear. For this project I measured it directly on Qwen3.8-27B with its
built-in multi-token prediction (MTP) draft head, and asked four questions:

1. How should the draft temperature $T_d$ track the target temperature $T_t$?
2. Are rejections concentrated at flat tokens or at sharp ones?
3. When do rejection sampling and block verification beat a plain target-only check?
4. Can logged $p$ and $q$ predict $\tau$, and its spread, before deployment?

<!--more-->

## The problem and the gap

Speculative decoding as introduced by Leviathan et al. accepts a draft token with probability
$\min(1, p(x)/q(x))$ and keeps the target's output distribution unchanged. Block verification
(Sun et al.) tests the whole draft jointly instead of token by token, and accepts at least as many
tokens. Li et al. give a closed form that predicts $\tau$ from the average acceptance rate at each
draft position.

These results describe *how much* gets accepted on average. In practice the knobs I had to set
when serving a model with an MTP head were different: what temperature to sample the draft at,
which verifier to run, and how long a draft to propose for a given workload. Answering those
needs a finer view: which tokens get rejected, at which draft position, under which verifier,
and whether a theoretical acceptance gain turns into wall-clock speed on a current model.

## Design

The study compares three verifiers on identical model weights and workloads:

| Verifier | Draft token | Accept $x_i$ when | Acceptance rate $\alpha_i$ |
| --- | --- | --- | --- |
| Target-only (TO) | $\arg\max q$ | $u \le p(x)$ | $p(\arg\max q)$ |
| Rejection sampling (RS) | $x \sim q$ | $u \le p(x)/q(x)$ | $\sum \min(p, q)$ |
| Block verification | $x \sim q$ | joint test over the block | $\ge$ RS |

Here $u \sim U[0,1]$. Block verification keeps the longest accepted prefix of the jointly tested
draft. All three keep task accuracy equal to decoding without speculation.

The key piece of instrumentation is logging the full target distribution $p$ and draft
distribution $q$ at **every draft position of every verify step**. That gives three things the
end-to-end speed number cannot:

- **Target entropy** $H(p)$ in bits at each generated token (0 means one certain token, 1 means
  two equally likely tokens).
- A **flat / medium / sharp** label for each position: the target's top-1 probability is below
  0.5, between 0.5 and 0.9, or at least 0.9.
- **Conditional acceptance** $\alpha_i$: acceptance at draft position $i$, given that positions
  $1 \dots i-1$ were accepted.

## Evaluation method

- **Model:** Qwen3.8-27B with its built-in MTP draft head.
- **Workload:** 10 test sets in 5 categories: code (HumanEval, LiveCodeBench), math (GSM8K,
  MATH-500, AIME), knowledge (MMLU, C-Eval), QA (FinanceQA, SimpleQA) and chat (MT-Bench).
- **Sweep:** target and draft temperatures $T_t, T_d \in \\{0.3, 0.6, 1.0, 1.2\\}$, draft lengths
  $k \in \\{2, 3, 5\\}$, and the three verifiers. The temperature-mismatch grid uses $k=2$ with RS.
  The $k=2$ runs with matched temperatures are repeated over 4 seeds to measure run-to-run noise.
- **Baselines:** decoding without speculation, and target-only verification as the simplest
  speculative baseline.
- **Metrics:** $\tau$, $\alpha_i$ per draft position, decode speed in tokens per second, and task
  accuracy on the scorable test sets (30 to 80 problems each) to confirm that speculation does not
  change answers.
- **Scale:** about 13.6 million logged verify steps in total.

## Results

### 1. Low-entropy scenarios accept the most drafts

![Per-scenario target entropy, tokens per step at k = 2 and k = 5 for each verifier, and speed-up over no speculation](scenarios.svg "$T_t = T_d = 1$. Target entropy is the entropy of p at each generated token. Speed-up is RS against no speculation.")

Code and math are low-entropy. 90% of HumanEval tokens are below 0.1 bits, and at $k=5$
HumanEval reaches $\tau = 5.45$ out of a possible 6. Knowledge, QA and chat are higher-entropy:
only 34% of SimpleQA tokens are below 0.1 bits, which caps $\tau$ at 3.28 of 6.

The workload also decides whether a longer draft is worth it. Going from $k=2$ to $k=5$ lifts
HumanEval from 2.3x to 3.5x over no speculation, but SimpleQA only from 1.9x to 2.0x.

### 2. Always match draft and target temperature

![Heatmap of mean tokens per step over 10 scenarios for every pair of draft and target temperature, and the drop in tokens per step against the matched draft temperature at T_t = 1](temperature.svg "RS, $k = 2$. Left: mean $\tau$ over 10 scenarios, matched cells framed. Right: change in $\tau$ against the matched draft at $T_t = 1$, one line per scenario; the band is ±0.02 run noise.")

Matched temperature wins every row: no other $T_d$ beats $T_d = T_t$ by more than 0.03 in
$\tau$, which is within run noise. The two directions of mismatch are not symmetric.

- **A draft that is too cold hurts most.** At $T_t = 1.2$ and $T_d = 0.3$, mean $\tau$ drops from
  2.56 to 2.14, and SimpleQA drops from 2.22 to 1.37.
- **A draft that is too hot costs little.** At $T_t = 0.3$ and $T_d = 1.2$, $\tau$ only falls from
  2.68 to 2.57.

The losses from mismatch come almost entirely from flat tokens.

### 3. Verifiers differ only on flat tokens

![Conditional acceptance at draft positions 1 to 5 for sharp, medium and flat tokens under the three verifiers](buckets.svg "$k = 5$, $T_d = T_t$, all 10 scenarios and 4 temperatures. $\alpha_i$ is the acceptance at position i given positions 1 to i−1 were accepted.")

On sharp tokens all three verifiers accept 0.88 to 0.95 at every draft position, so the choice of
verifier barely matters there. On flat tokens it matters a lot: target-only accepts only 0.09 at
position 1, while RS and block verification accept 0.62, a 6.9x difference. Deeper into the
draft, block verification holds up better: at position 5 it keeps 0.55, while RS drops to 0.45.

### 4. Entropy cuts acceptance at every draft position

![Conditional acceptance against target entropy at draft positions 1 to 5 for the three verifiers](entropy.svg "$T_t = T_d = 1$, all 10 scenarios, $k = 5$. Tokens above 4 bits (0.7%) are left out.")

Acceptance falls with target entropy at every position. At 3 to 4 bits, target-only accepts 0.10
to 0.19, and RS and block verification 0.27 to 0.51. Position matters on top of entropy: at 1 to
1.5 bits, RS accepts 0.68 at position 1 but 0.48 at position 5.

The curve is the same across workloads. Each scenario's $\alpha_1$ lies within 0.08 of the
all-scenario curve, so entropy, not the benchmark's name, is what sets acceptance.

### 5. Logged p and q predict τ within 0.024

![Predicted minus measured tokens per step for the exact chain and the closed form, for each verifier at k = 2, 3 and 5](predict.svg "One point per scenario and $T_t$. Closed form: Li et al.'s formula from the average $\alpha_i$. Exact chain: expected $\tau$ of each logged step.")

Computing the expected $\tau$ of each logged step from $p$ and $q$ (the exact chain) predicts
measured $\tau$ within 0.024 in every setting. Li et al.'s closed form, which uses only the
average $\alpha_i$, stays within 0.03 for target-only and RS, but under-predicts block
verification by up to 0.23 at $k=5$, because block verification's joint test is not a
position-by-position test.

The same logs explain the step-to-step spread in acceptance: the tokens themselves account for
72% to 85% of the variance, and sampling randomness for only 15% to 28%.

### 6. Block verification: +3.9% accepted, same speed

![Extra accepted draft tokens of block verification over RS on identical drafts, per scenario, for k = 2, 3 and 5](block_gain.svg "Extra accepted draft tokens, block verification against RS on identical drafts.")

This is where the theoretically stronger method did not pay off. On identical drafts, block
verification accepts up to 3.9% more tokens than RS at $k=5$ (on SimpleQA), but decode speed
differs by less than 0.5%:

| Decode speed (tok/s) | No speculation | TO | RS | Block |
| --- | ---: | ---: | ---: | ---: |
| $k=2$ | 36.1 | 70.8 | 73.4 | 73.3 |
| $k=3$ | 36.1 | 82.0 | 85.3 | 85.7 |
| $k=5$ (fastest) | 36.1 | 89.1 | 93.5 | 93.2 |

Mean across all 10 scenarios, $T_t > 0$, matched $T_d = T_t$. The extra cost of the joint verify
step eats the gain in accepted tokens. Target-only also does as well as RS on code and math at low
$T_t$, where most tokens are low-entropy.

Across all 10 scenarios at $T_t \le 1$ and with 2 to 5 draft tokens, speculative decoding was
1.5x to 3.5x faster than decoding without speculation.

## What this means for serving

1. **Always set $T_d = T_t$.** A draft temperature below the target's hurts most, and flat tokens
   fail first.
2. **Use RS for high-entropy workloads** such as chat, open QA, and $T_t \ge 1$. For code and math
   at low $T_t$, target-only does as well.
3. **Use long drafts ($k=5$).** It gave the fastest decoding in every scenario at $T_t \le 1$.
4. **Block verification is not worth it yet.** Its extra verify cost eats its gain of at most
   3.9% in accepted tokens.
5. **Tune offline first.** Logged $p$ and $q$ predict $\tau$ within 0.024, so $k$, $T_d$ and the
   verifier can be chosen before deployment.

## Limitations and threats to validity

- **One model, one draft.** Every result is for Qwen3.8-27B with its own MTP head. A separately
  trained draft model, or a different target, could have a different relation between entropy and
  acceptance.
- **Speed depends on the implementation.** The block verification result is about the cost of the
  joint verify step in the setup I measured. A cheaper implementation, or a different batch size
  and hardware balance, could let its 3.9% acceptance gain show up as speed.
- **Accuracy is checked at limited resolution.** Accuracy was compared on the scorable test sets
  with 30 to 80 problems each, which can show that speculation does not visibly change answers,
  but cannot rule out very small differences.
- **Thresholds are my own.** The flat and sharp cut-offs (top-1 probability below 0.5, at least
  0.9) are a choice; other cut-offs would move tokens between buckets, though the entropy curves
  in section 4 do not depend on them.
- **The tail is excluded from the entropy plot.** Tokens above 4 bits (0.7% of tokens) are left
  out of section 4.

## Proposal goal and what changed

The project reached the 125% goal in my proposal.

The proposal set out to study how a mixture-of-experts (MoE) model affects speculative decoding.
I did not study the effect of activated parameters, because it is hard to measure in isolation.
Instead I measured the factors that more directly decide acceptance: the entropy of each
scenario, the draft length $k$, and the sampling temperature and verification method.

## Poster and links

The full poster, as presented at the poster session on December 7, is below
([PDF, 24 x 36 in](poster.pdf)). The code repository is not public.

![The project poster: What Decides Acceptance in Speculative Decoding?](poster.webp "The poster presented at the CS 2680 poster session.")

## References

- Y. Leviathan, M. Kalman, Y. Matias. *Fast Inference from Transformers via Speculative
  Decoding.* ICML 2023.
- Z. Sun, U. Mendlovic, Y. Leviathan, et al. *Block Verification Accelerates Speculative
  Decoding.* arXiv:2403.10444.
- Y. Li, H. Jiang, et al. *Breaking Entropy Bounds: Accelerating RL Training via MTP with
  Rejection Sampling.* arXiv:2606.12370.

## AI use

I used Claude to generate the cover image of this post and to turn the text of my poster into the
draft of this post, which I then reviewed. The research question, experiment design, experiments,
analysis, figures and poster are my own work.
