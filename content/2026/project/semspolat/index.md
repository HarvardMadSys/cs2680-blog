---
title: "Prove or refute? I gave half of a prover's budget to disproving"
date: 2026-12-08
authors: ["Sems Polat"]
summary: "I tested what happens when a theorem prover spends half of its budget trying to disprove the statement. It settled 80% of the statements instead of 37% at the same token budget, and one of my own predictions turned out to be wrong."
tags: ["evaluation", "agent-design", "benchmarking", "theorem-proving"]
draft: false
---

For my final project I wanted to see what happens when a theorem prover spends part of its budget trying to disprove the statement it was given. I tested this on Lean statements that could be true or false. When the prover only tried to prove, it settled 37.0% of them. When it split its attempts half and half between proving and disproving, it settled 79.8%, with the same model and the same number of output tokens.

<!--more-->

## Why I picked this

I did math olympiads through high school, so I've been following this year's AI math results pretty closely. In September OpenAI announced that about 10,000 agents had resolved the Navier-Stokes problem, and the answer was a disproof. In their write-up they say that some groups of agents got versions of the problem that would lead to a proof and other groups got versions that would lead to a disproof. They don't report how this compares with searching in one direction only.

That choice is what I wanted to measure, because every system that works on a statement it doesn't know is true has to make it. Provers are mostly tested on true statements, so they spend everything on proving. In practice autoformalized statements are often wrong and conjectures are often false.

The closest work I found was DeepSeek-Prover (Xin et al., 2024), which proved each statement and its negation in parallel, but only to filter out bad training data. There is also Li et al. (2026), who train models to write formal counterexamples in Lean 4 but test only on false statements. So I couldn't find a result that compares proving alone with a split at the same budget on a mix of true and false statements, or a fixed split with an adaptive one. That was the gap I went after.

## What I built

The worker is DeepSeek-Prover-V2 7B. I served it with vLLM on the course cluster, one RTX PRO 4500 (32 GB) per server, using the official prompt without chain of thought and temperature 1.0. To refute a statement I ask the same model to prove its negation, so both directions use the same model.

Lean 4 is the only judge. My harness writes the theorem header and the model only writes the proof body. An attempt counts only if Lean gives no error and no `sorry` within 60 seconds, uses only the three standard axioms and passes a denylist. To test the judge I let the model argue the wrong side 13,952 times, meaning it tried to prove a false statement or refute a true one, and Lean accepted none of them.

For the data I started from the 215 miniF2F-test theorems whose released proof passes my judge. A benchmark only has true statements, so I had to make the false ones myself. I took a true theorem, deleted one hypothesis, and kept the result only if Lean accepted a counterexample for it. From 677 of these I got 142 certified false statements. Keeping one per theorem gave me 109 true/false pairs, and I used 37 of them for tuning and held out 72.

Generating and checking proofs was the expensive part, so I did it once. For every statement I recorded 64 proof attempts and 64 disproof attempts with their Lean verdicts, which is 43,264 attempts in total. After that a policy is just a rule for which direction the next attempt goes, and I can replay any policy on the recorded attempts without a GPU.

## How I evaluated it

I had two baselines. The first is prove-only, which is the prover as it is. The second is the fixed 1:1 split from Xin et al., run in my own setup. Against these I tested a Thompson bandit that learns from pass or fail, and a split that is steered by a cheap test. In that one, before the model spends any tokens, Lean's random tester tries small values in the statement.

The metric is the share of statements settled with a Lean-verified answer inside a token budget. A budget of 16 means 16 times the average attempt length, which comes to 5,853 output tokens per statement. I replayed each policy over 1,000 random orderings and used 95% paired bootstrap intervals over theorems. Anything I tuned, I tuned on the 37 tuning pairs. I also wrote my hypotheses into the repository before scoring the held-out pairs.

Two checks made me trust the setup more. My pipeline gets 50.7% pass@1 on miniF2F-test, and the published number for this model is 55.5%, with my judge being stricter. I also ran two of the policies live with fresh attempts on the 144 held-out statements and got 79.9% and 80.6%, where replay had said 79.8% and 81.6%.

## Results

![Three bars: prove-only settles 37.0% of statements, the fixed 1:1 split 79.8%, and the split steered by a random test 81.6%](results.svg)

*Share of statements settled on 72 held-out pairs, half of them false, at a budget of 16 attempts.*

| Policy | Settled, 50% true | Settled, 90% true | Tokens in the wrong direction |
| --- | ---: | ---: | ---: |
| Prove-only | 37.0% | 66.7% | 2,927 |
| Fixed 1:1 split | 79.8% | 73.8% | 799 |
| Thompson bandit | 79.7% | 73.6% | 859 |
| Split steered by a random test | 81.6% | 74.9% | 584 |
| Truth known in advance | 83.2% | 75.9% | 0 |

The fixed split gains 42.7 points over prove-only (95% interval 39.5 to 45.6). The last row is a policy that already knows which statements are false. It gets 83.2%, so the steered split at 81.6% is about as good as any rule could be with this model. Prove-only also wastes 2,927 tokens per statement in the wrong direction, against 799 for the fixed split.

![Two curves against the number of attempts: refuting false statements rises from 63.8% at one attempt to 94.1% at sixteen, proving true statements from 64.2% to 74.6%](saturation.svg)

*Share of statements settled within k attempts, by direction.*

This curve is the reason. With one attempt both directions succeed about 64% of the time. With more attempts they separate. Proving goes from 64.2% to 74.6% between 1 and 16 attempts, and refuting goes from 63.8% to 94.1%. So the later proof attempts add very little, and moving them to refutation costs almost nothing. I think part of this is that a disproof only needs one counterexample and every attempt tries different values. The other part is my dataset, because I only kept false statements that have a small counterexample.

![Two lines against the share of true statements: the fixed split stays between 80% and 72%, prove-only rises from 37% and crosses it at 98%](base-rate.svg)

*Share settled at a budget of 16 as the share of true statements changes.*

This is the one I got wrong. In my proposal I predicted that prove-only would win when 90% of the statements are true. It lost by 7.1 points (5.5 to 8.4). Prove-only only catches up above 98.0% true (96.2 to 99.4), and since my false statements are easy, that number is an upper bound.

The bandit didn't help at all. Its difference from the fixed split is 0.0 points (-0.1 to +0.1). My guess is that 16 attempts with only pass or fail as feedback is too little to learn from. The cheap test did help. It added 1.9 points at a budget of 16 (0.3 to 3.8) and 11.7 points at a budget of 2 (7.1 to 16.5). When the tester finds a counterexample that Lean certifies, the statement is settled with zero model tokens, and most of the gain comes from there.

After this I had time for an extension, so I tried four more moves on the 215 true theorems, which took another 28,640 attempts. I reworded the theorem in equivalent ways, gave the model a similar solved theorem as a hint, let it solve an easier version first, and showed it its own failed attempt with Lean's error.

![Six rows with 95% intervals: rewrites +0.1, similar hint -0.5, random hint +0.5, weaker relative -1.0, special case -11.5, error feedback -8.8](moves.svg)

*Gain of each move over sampling again with the same tokens, in points of theorems solved.*

None of them beat sampling again. Showing the model its own failed attempt made it worse by 8.8 points. When I looked at why, I saw that for this prover a theorem is basically either easy or impossible. It solves 102 of the 215 theorems in at least 90% of attempts and 49 in none of 32. All four moves together spent 4,208 more attempts on those 49 and solved 6.

## What I'd be careful about

This is one 7B single-shot model on competition-level problems, so a stronger model or an agent that plans and calls Lean could behave differently. My false statements are easy by construction, which means the gain from splitting is probably smaller on harder ones. Replay assumes that attempts are independent. That's true for this model, but it wouldn't be for an agent that learns during a run. The random test couldn't run on 87 of the 144 held-out statements. About 3 points of the gap to the published pass@1 are still unexplained. Also, of the ten hypotheses I fixed in advance, five failed.

Claude helped me throughout this project with the code, the generation and checking jobs on the cluster, and some parts of this post.

## Compared with my proposal

I reached my 100% goal, which was the harness, the verified dataset, both baselines at both base rates, the adaptive policy with its ablation, and the boundary test.

Some things changed on the way. I had planned to reproduce Li et al.'s baseline number on their benchmark and I didn't do it. I reproduced DeepSeek-Prover-V2's published miniF2F number instead. The bandit with near-success rewards from my proposal became two separate policies, a plain bandit and the split steered by the random test, and only the second one helped. The dataset ended up bigger than planned, with 109 pairs instead of 60. I used RTX PRO 4500 GPUs instead of an RTX PRO 6000. Generation took about one hour on three GPUs, but checking took 49.7 worker-hours of Lean on CPU nodes, which was much more than I expected. I did one live run of two policies on all 144 held-out statements instead of three runs on 20. I didn't do my 125% goal (a third worker, a larger dataset or a shared board) and did the four-move extension instead.

## Code and demo

The code, the data, the recorded verdicts and the scripts for every figure are at [github.com/sems-polat/prove-or-refute-dev](https://github.com/sems-polat/prove-or-refute-dev). The analysis and the figures can be recomputed from the recorded verdicts in about five minutes, without a GPU or Lean.

There is also a terminal demo that replays recorded runs:

```
./demo mutate mathd_numbertheory_5
./demo race F:mathd_numbertheory_5:b1 --policy P0 --budget 8 --seed 38
./demo race F:mathd_numbertheory_5:b1 --policy P5 --budget 8 --seed 38
```

The first command shows a true theorem and its false twin. The second runs prove-only on the false twin and ends unresolved. The third runs the split on the same statement with the same budget, and it ends with a disproof that Lean accepted.
