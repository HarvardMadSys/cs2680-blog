---
title: "Should the Search Strategy Pick the Model? Cost-aware EvoX"
date: 2026-12-08
authors: ["Lance Bae"]
summary: "We investigate if self-evolving harnesses for LLM-driven evolutionary search perform better when given a variety of model options for mutation operations."
tags: ["agent-design", "agent-harness", "evaluation", "optimization"]
draft: false
---

# Introduction

## LLM-driven Evolutionary Search

As LLMs become more and more capable in math and programming, new methods have emerged to use them to solve optimization problems. One such method is *LLM-driven evolutionary search*. First introduced by [FunSearch](https://www.nature.com/articles/s41586-023-06924-6), the method has many variants such as [AlphaEvolve](https://deepmind.google/discover/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/), [OpenEvolve](https://github.com/codelion/openevolve), and [AdaEvolve](https://arxiv.org/abs/2602.20133).

The main idea behind LLM-driven evolutionary search is to view a collection of candidate programs as a *population*, then surface certain programs as *parents* to an LLM in order to generate a child/*mutation*; you could imagine the prompt to the LLM being something like "We are trying to solve a problem $X$. Here are two potential candidates $A$ and $B$, create a new program that combines their ideas and performs better." The generated program is then potentially added to the population by some criteria. Note that this system can be considered a harness, as it is infrastructure built around an LLM API to achieve some goal.

## The Gap

As suggested by the number of different approaches to LLM-driven evolutionary search, there are many design choices that developers have to make when implementing their harnesses, such as the following:
- How is the population structured? Is it just one big collection, or are there sub-populations that are only allowed to mix every so often?
- How do we select the parent programs? Is it just one at a time? Two? Five? Do we select them uniformly, or give more weight to those with a higher optimization score?
- How do we prompt the LLM? Do we want it to create more diverse programs, or just focus on increasing our best score? Maybe we have different priorities at different phases?
- When do we accept new mutations into our population? And when do we evict old ones?

I thought that the right answers to these questions could very much vary depending on where the evolution process is at. For example, at the start, it might make sense to encourage diversity to create a variety of approaches; and once a promising idea has been found, it could make sense to encourage exploiting that direction. And so, I thought it would be interesting to design a self-evolving harness that could update its strategies as the evolutionary process progressed... only to find out that it had been done already: [EvoX](https://arxiv.org/abs/2602.23413).

However, investigating their implementation, I thought it was odd that EvoX used the same model for almost everything. I thought it could make sense to provide a variety of model tiers for mutation e.g., when you're prioritizing diversity, it could make sense to use cheaper models to save money since you just want a greater number of programs. Whereas when you're exploiting, you might want to use a more expensive and capable model to find nicher optimizations.

The main question I wanted to answer was **Does giving EvoX option to various model tiers with different prices and capabilities allow it to perform better under a fixed dollar budget?**

# The Experiment

## Design

I built on [SkyDiscover](https://github.com/skydiscover-ai/skydiscover)'s implementations of EvoX and AdaEvolve, adding a cost ledger that reads the token usage of every LLM generation and stops a run once it has spent its budget.

I then built my cost-aware version of EvoX, which made three additions:

1. All generated evolution strategies pick which model tier (small, medium, large) is used for each mutation.
2. Strategies are scored per-dollar; EvoX's original score for each strategy divides the improvement by $\sqrt{\text{iterations}}$, and substituted this with $\sqrt{\text{mutation dollars spent}}$.
3. The strategy-writer/harness-evolver is able to see the model tiers' prices and how much of the budget is left.

The LLMs I used for the mutations were as follows:

| Tier | Model | Input | Output | Role |
|---|---|---|---|---|
| small | `gpt-6.1-terra` | <span>$</span>1 | <span>$</span>5 | cheap mutations |
| medium | `gpt-6.1-sol` | <span>$</span>2 | <span>$</span>10 | lead model (writes strategies) and default mutation model |
| large | `gpt-6-astra` | <span>$</span>10 | <span>$</span>50 | expensive mutations |

As an example, here is a real cost-aware strategy that was written during our experiment:

```python
if (stalled and label == DIVERGE and affordable
        and large_unused and rng.random() < 0.5):
    self.next_tier = "large"     # astra
elif label == DIVERGE:
    self.next_tier = "medium"    # sol
else:
    self.next_tier = ("small" if rng.random() < 0.55
                      else "medium")
```

## Evaluation

### Policies

For evaluation, I compared four different policies/approaches:

1. Standard/fixed-tier EvoX: EvoX as published, with every mutation using sol. One of our baselines.
2. AdaEvolve: As published, similarly using sol for every mutation. Another one of our baselines.
3. Cost-aware EvoX: Our method.
4. Random-tier EvoX: EvoX, but each mutation draws its model tier at random; the proportions were drawn from a cost-aware EvoX run on a separate task. 25.5% terra, 69.3% sol, 5.1% astra, to be exact.

Each approach was given the same infrastructure and a <span>$</span>4 cap per run; the budget covers every LLM call made, whether it be mutations or strategy writing. Sol is the lead model for all of them.

Before running the experiments, I had two hypotheses:

- **H1:** cost-aware EvoX reaches a higher normalized best score at <span>$</span>4 than fixed-tier and random-tier EvoX.
- **H2:** the gain over random-tier EvoX is due to the intentionality behind the strategy writer's tier selection.

### Tasks

To test our approaches, I applied them to three tasks that have been used in the literature before:

- A **design task**, `first_autocorr_ineq` (an AlphaEvolve analysis problem), used only to check the strategy prompt and measure the random-tier mix.
- **Online bin packing** (FunSearch's setup): write an online policy to place items into bins, with the goal being to use as few bins as possible.
- **Transaction scheduling** (from the ADRS benchmarks): order database transactions that conflict on the keys they touch to minimize the makespan.

### Protocol and metrics

Our protocol was as follows:

- 24 runs were made in total: 2 tasks × 3 seeds × 4 policies, <span>$</span>4 each. Within a task and seed, every policy starts from the same program and the same RNG seeds.
- Our main metric was the best valid fitness score when the <span>$</span>4 budget was reached. The fitness was normalized per task so that 0 is the seed program and 1 is the best result any run reached on that task.
- Every run ran on its own RunPod pod so that generated programs did not have to compete for CPU power when being evaluated.

## Results

### Main result: no win

![Forest plot of cost-aware EvoX minus each comparator in normalized best fitness at $4, over 6 task-seed pairs. Against fixed-tier EvoX: −0.030 [−0.081, +0.016]. Against random-tier EvoX: +0.005 [−0.053, +0.056]. Against AdaEvolve: −0.049 [−0.127, +0.019]. Every interval includes 0.](forest_v1.svg "Cost-aware EvoX minus each comparator, normalized best fitness at the 4-dollar cap. Points are the mean of 6 paired differences (2 tasks × 3 seeds), bars the 95% bootstrap interval. Every interval includes 0.")

| Cost-aware EvoX minus... | Mean difference (6 pairs) | 95% CI | Reading |
|---|---|---|---|
| Fixed-tier EvoX | −0.030 | [−0.081, +0.016] | not supported |
| Random-tier EvoX | +0.005 | [−0.053, +0.056] | inconclusive |
| AdaEvolve | −0.049 | [−0.127, +0.019] | not supported |

From our results, we see that **H1 is not shown and H2 is inconclusive.** Cost-aware EvoX was slightly behind fixed-tier EvoX, and random tiers with the same mix did about as well. AdaEvolve, which uses only sol and doesn't evolve its strategy, reached the best result on both tasks.

Here are some more graphs:

![Normalized best-so-far fitness against dollars spent, for bin packing and transaction scheduling, mean of 3 seeds per policy. On bin packing cost-aware EvoX leads until about $1.5 and then falls behind the other three policies.](curves_v1.svg "Normalized best-so-far fitness against dollars spent (mean of 3 seeds). Cost-aware EvoX led early on bin packing, then fell behind.")

![Stacked bars of mutation dollars by tier in each $0.50 of run spend on bin packing, summed over 3 runs, for cost-aware EvoX (left) and random-tier EvoX (right). Cost-aware EvoX spends as much on astra as on sol from about $0.5 to $2.5; random-tier has a thin astra slice in every bin.](tiers_obp_v1.svg "Bin packing: mutation dollars by tier in each 50 cents of run spend, summed over 3 runs per policy. Cost-aware strategies spent heavily on astra mid-run. The difference with $1.50 is due to the money spent on the strategy writer.")

### Why it didn't win

Our results disappointingly did not signify our new method was much better. After some analysis, we see that:

- Writing strategies, especially for the bin packing task, is expensive. On this task, every EvoX variant spent 24–29% of its budget on the lead model writing new strategies (12–13 strategies per run); AdaEvolve's equivalent overhead was 10%. So less budget was left over for generating mutations i.e., the EvoX variants did not get as many iterations to improve.
- Astra was expensive and didn't really pay off. An astra call costed about much more than a sol call, and it rarely introduced improvements.

### A post-hoc second try (v2)

After seeing why this run didn't do as well, I made some fixes to see if we could get better results:

- The cost-aware prompt now shows:
    - The measured average cost-per-call of each tier in the current run.
    - How many calls of each tier the remaining budget could fit.
    - How much a strategy rewrite would cost.
    - A message saying that a larger model is not guaranteed to write better programs.
- The strategy can also set its own iteration length so that we can cap how often an expensive model is called.

Then, I ran a second grid of 36 runs: the same two tasks plus `second_autocorr_ineq` (another AlphaEvolve problem), 3 seeds, 4 policies, <span>$</span>4 each. I omit the third task here though for ease of comparison to the v1 results, as it did not produce noticeably different results.

![Forest plot of the v2 grid, same two tasks, 6 pairs: cost-aware minus fixed-tier −0.011 [−0.074, +0.049], minus random-tier −0.011 [−0.042, +0.023], minus AdaEvolve +0.025 [−0.061, +0.101].](forest_v2.svg "v2 grid, same two tasks, 6 pairs: still no win.")

We see similar results: H1 is not shown, H2 is not supported on the two v1 tasks, and the third task is inconclusive (wide intervals around 0). The v2 prompt did change behavior though, as seen in this chart:

![Grouped bars for cost-aware EvoX on bin packing, v1 vs v2: astra's share of mutation dollars fell from 32% to 0%, and strategy writing's share of all spend rose from 26% to 37%.](shift_v1v2.svg "Cost-aware EvoX on bin packing, v1 vs v2.")

The strategies dropped astra, likely because we said it would not necessarily yield better results. This meant that there was more budget freed up to write strategies!

# Conclusion

## Deviations from Proposal

I deviated quite a bit from my proposal:

- The lead model decides which model tier to use, but in my proposal I suggested that I could use a different (possibly trained network) controller.
- I used EvoX's labels for "exploring" vs "exploiting."
- I scaled down, as the project became much more expensive than I expected.
- The original task suite saturated too quickly, so I had to find new ones.

As for the goal level, I reached between the 75% and 100% levels, as I was able to create a structured and reproducible experiment but was unable to test it on as many policies and tasks as I had hoped.

## Closing Thoughts

While I thought that "the search strategy should decide which model to spend money on" was a very natural idea, my results do not seem to support it. I have two main ideas as to why:

- Our sample was quite small, as we tested only on 2-3 tasks. Additionally, the tasks were very heuristic-focused, rather than on explicit construction tasks that are very transparent on how they'll be graded.
- EvoX's stall threshold was not configured exactly for our tasks; it used an absolute score increase threshold to trigger strategy rewrites, which did not fit well perfectly.

If I were to continue this project, I would address these issues.

# AI Usage

I used Claude Code throughout this project to do most of the implementation; this blog post, however, was written almost entirely by myself, with some editing done by Claude.