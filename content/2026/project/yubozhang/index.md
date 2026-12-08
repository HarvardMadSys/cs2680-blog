---
title: "Three Guards That Help LLM Quant Trading Strategies Survive the Future"
date: 2026-12-08
authors: ["Yubo Zhang"]
summary: "An LLM agent that searches past stock data for trading rules can peek at the future and overfit, so its backtests promise far more than the following years deliver. Three guards (data dated to when it became public, hidden company names and dates, and counting every rule tried) raised what Claude Opus 5.5's rules earned in the five years after each backtest from a Sharpe ratio of +0.02 to +0.61, though about two thirds of what the backtest promised still disappeared."
tags: ["agents", "evaluation", "finance", "data-leakage"]
draft: false
toc: true
cover: "headline_main.webp"
coverAlt: "Bar chart. Claude Opus 5.5 with no guards: backtest Sharpe ratio +2.33, the five years after +0.02, so 1% of the backtest survived. With all three guards: backtest +1.88, the five years after +0.61, so 32% survived."
coverCaption: "Claude Opus 5.5 searching US stocks for trading rules. Light bars: the Sharpe ratio its backtest promised. Dark bars: what the same rules earned in the five years after, which the agent never saw. Mean of 12 runs (3 seeds × 4 periods, 2006–2025), market-neutral portfolio, after trading costs."
---

<style>
/* This post only. Hide the reading-time estimate, which also counts the tables and the collapsed details. */
.post-meta > time + span { display: none; }
/* On wider screens, a larger title whose first line runs the full width (the site balances heading lines). */
@media (min-width: 768px) {
  .post-header h1 { font-size: 42px; text-wrap: wrap; }
}
</style>

LLM agents are now asked to invent quant trading strategies (formulas that pick which stocks to buy
and sell), and their backtests look brilliant. But an agent that studies the past can see too much of it. Over 20 years of US stocks, I measured how much
of an LLM agent's backtest survives the years it never saw, and how much three simple guards win
back.

<!--more-->

## Why this matters

A **backtest** replays a trading rule on past data to see how it would have done. Almost every
trading idea is judged this way, and recent systems let an LLM write and backtest the rules itself.
R&D-Agent-Quant (Li et al. 2025) reports a 14.2% annual return on China's CSI 300 index, and
AlphaAgent (Tang et al. 2025) and Hubble (Shi et al. 2026) mine such rules on Chinese and US
stocks.

An LLM agent's backtest has two built-in problems.

- **Look-ahead bias: the agent can see the future.** The data can leak it. Company accounts are
  usually stored under the date of the quarter they describe, although investors only saw them
  weeks later, often in a corrected version, and a list of today's largest companies silently
  drops every firm that later went bust. The model can leak it too. An LLM has read the internet up
  to its training cutoff, so it already knows how 2008 and 2020 turned out, and which kinds of
  company did well afterwards. In my runs, Claude Opus 5.5 researched with data that ended in
  2005, saw no company names and no dates, and still backed its ideas with papers from 2013 and
  2016 (Novy-Marx 2013; Ball et al. 2016).
- **Overfitting: try enough rules and some look great by luck.** An agent can write hundreds of
  formulas in an afternoon. Keep the best-looking few, and you mostly keep the lucky ones.

Both problems make the backtest look better than the future will be. The damage shows up as the
gap between **in-sample** results (the years the agent searched) and **out-of-sample** results (the
years after, which it never saw). With nothing done about either problem, Claude Opus 5.5 found
rules whose backtest showed a Sharpe ratio of +2.33, a level few professional investors sustain.
In the five years that followed, the same rules earned +0.02: almost exactly nothing.

**What this project adds** is a controlled measurement of three guards, one for each way of
peeking, each switched on and off:

| Guard | What it does | Against |
|---|---|---|
| **G1: restore the timestamps** | Company accounts are dated to the day after they were announced, as first reported; the list of the 1,000 largest stocks is rebuilt every week, including firms that later died | look-ahead in the data |
| **G2: anonymise** | The agent sees `S0417` instead of a ticker, `y-3` instead of a year, and industry codes instead of names | look-ahead from the model's memory |
| **G3: count every trial** | Every formula tried is counted, and a rule is traded only if it still looks good after a correction for the number of tries; if none does, nothing is traded | overfitting |

**The result.** With all three guards on, the same agent's backtest promised less (+1.88) and kept
much more of it: +0.61 in the five years after, positive in 9 of the 12 periods. The overstatement,
backtest minus reality, fell from 2.31 to 1.27 Sharpe points. GPT-6.2 Astra and Gemini 4 Neon
behaved the same way (+0.57 and +0.59 after their backtests). Most of the gain comes from restoring
the timestamps: with G1 alone switched off, the backtest rose to +2.57 and the rules then earned
+0.05, almost as badly as with no guards at all. For Opus, switching off G2 or G3 alone made no
measurable difference to the gap. For GPT-6.2 Astra, Gemini 4 Neon and the course's expert model,
though, hiding names and dates (G2) did keep the backtest more honest: when they saw tickers and
years, 5 to 13 percentage points more of the backtest's Sharpe ratio disappeared afterwards, and
their rules earned no more.

**What it does not fix.** Even with every guard on, about two thirds of the backtest's Sharpe
ratio disappeared (a decay of 68%, against 99% without guards). No guarded run beat the S&P 500 in
the way I registered before the runs, and the edge is gone once trading costs reach 0.3% per trade.
What the model learned from later research papers is a leak that G2 cannot close and this
experiment cannot measure.

**Why it matters.** Anyone who uses an LLM to search for trading rules, or reads a paper that does,
should expect the backtest to overstate the future by a wide margin. Point-in-time data removes the
largest part of that overstatement and should be the default. Even then, a large haircut remains.

## A two-minute primer

- **Factor.** A formula that gives every stock a score from information available at the time,
  for example "book value divided by market value", which scores cheap stocks high. The agent's job
  is to write factors.
- **The two portfolios ("books").** The scores decide what to hold. The **market-neutral** book
  buys the top-scored 10% of stocks in each industry and sells short the bottom 10%, every week,
  hedged so that the market's ups and downs cancel out. It makes money only if the ranking is
  right, so it is the cleanest test of stock picking and the main measurement here. The
  **smart-beta** book simply buys the top-scored 20% each month; it is compared with holding the
  S&P 500 index (the SPY fund).
- **Sharpe ratio (SR).** Average yearly return divided by how much the return swings (its
  volatility): return per unit of risk. The S&P 500 itself had 0.62 over 2006-2025; above 1 is very
  good, and above 2 is rare. Every Sharpe ratio here is after trading costs.
- **In-sample (SR in) and out-of-sample (SR out).** In-sample means the years the agent searched:
  its backtest. Out-of-sample means the five years after, which the agent never saw.
- **Decay and drop.** Decay is the share of the in-sample Sharpe ratio that disappears out of
  sample, 1 − SR out / SR in: 0% means the backtest told the truth, 100% means nothing survived.
  The drop is the plain difference, SR in − SR out.
- **Walk-forward.** Research up to a cutoff year, freeze the rules, and trade them untouched for
  the next five years. Four cutoffs (2005, 2010, 2015 and 2020) cover 2006-2025.
- **bps.** Basis points, hundredths of a percent: 10 bps is 0.1% of the amount traded.
- **Seeds and 95% intervals.** A seed is one independent repetition (the LLM answers with some
  randomness). A 95% interval is the range in which the average would likely fall if the experiment
  were repeated; I get it by resampling seeds (a bootstrap).

## What was known, and the gap

Look-ahead from the model's memory has been measured for LLM agents that make buy and sell calls.
After a model's knowledge cutoff, their Sharpe ratios fall by 51-62% (Profit Mirage; Li et al.
2025), and GPT's return forecasts carry look-ahead bias (Glasserman & Lin 2024). For overfitting,
finance has long corrected for the number of rules tried: a new factor needs a t-statistic above 3
(Harvey, Liu & Zhu 2016), and the deflated Sharpe ratio (Bailey & López de Prado 2014) asks how good
the best of N useless rules would look by chance.

**The gap.** Leakage has been measured for agents that make buy and sell calls, not for agents that
write factor formulas, which is the style with the best reported results. No study separates the
ways of peeking or tests whether guarding against them closes the gap. And no factor-writing agent
has been tested over decades of US stocks with point-in-time accounting data, delisted firms and
trading costs. This experiment measures how much of a factor-writing agent's in-sample Sharpe ratio
survives 20 years of US stocks it never saw, with each guard switched on and off.

## The experiment

### The research desk

The agent is a small team. A **Director** (an LLM) reads the research log and picks the next idea
to try. A **technical analyst** (an LLM that works with prices and trading volumes) or a
**fundamental analyst** (an LLM that works with company accounts) writes five factors per step. A
**backtester** and a **risk critic**, both ordinary code, score and filter them. Each research
round has ten steps, so 50 factors, and the agent only ever sees the in-sample results of its own
factors.

Factors are written in a small formula language, for example
`cs_rank(book_equity / mcap) - ts_std(ret, 26)`: rank stocks by how cheap they are against their
book value, and subtract how much their price swung over the last 26 weeks. Every operator can only
look backwards in time, and a whitelist blocks everything else: no attributes, no indexing, no
imports. A unit test checks for every operator that replacing future data does not change a single
past value.

{{< collapse summary="Details: the risk critic, and how factors become portfolios" >}}
The risk critic rejects a factor that fills less than half of the top and bottom deciles on
average, has fewer than 104 weeks of long-short returns in the research window, or turns over more
than half of each side per week. Selected factors may not correlate above 0.7 with each other, and
at most five are kept. These rules are protocol v1.1, frozen on 2026-12-03 before any LLM call
(`config/protocol.yaml`).

The accepted factors are frozen, combined by a ridge regression, and traded as the two books of the
primer: **smart beta** (long the top fifth, monthly, 30% industry cap) and **market neutral** (long
the top tenth and short the bottom tenth within each industry, weekly, beta-hedged). Costs are
10 bps one-way plus 50 bps a year to borrow the shorts. A signal from Friday's close trades at
Monday's close.
{{< /collapse >}}

### The guards, switched on and off

| Guard | On | Off (what a careless setup does) |
|---|---|---|
| **G1** point-in-time data | fundamentals usable the day after the earnings announcement; first-reported EPS; the top-1,000 list rebuilt every week, including firms that later died | fundamentals at the fiscal period end; restated EPS; today's top-1,000 applied to all of history |
| **G2** anonymisation | stock IDs like `S0417`, years like `y-3`, industry codes like `ind05` | tickers, calendar dates, the coming trading window, industry names |
| **G3** trial accounting | every factor tried is counted; a factor passes only with deflated Sharpe ≥ 0.5 (N = all trials so far) and a positive net Sharpe; up to five pass, ranked by deflated Sharpe; if none passes, nothing is deployed | the five best raw in-sample Sharpe ratios are always deployed |

Out-of-sample results are always computed with point-in-time data, whatever the guards were
in-sample: that is what trading the frozen rules would really have earned.

### Walk-forward

Four rounds, each researching up to a cutoff and then trading blind for five years:
1997-2005 → 2006-10, → 2011-15, → 2016-20, → 2021-25. The universe is the 1,000 largest US
common stocks priced above <span>$</span>5, rebuilt weekly from CRSP (the standard academic
database of US stock prices), with the final returns of delisted firms.

## How it is measured

- **What is compared.** The guarded agent; **Baseline 1**, the same agent with all three guards
  off; each guard switched off alone; and **Baseline 2**, an R&D-Agent-Quant-style loop on the same
  data (see "What changed"). Two references need no LLM: a **random search** (the same desk with
  formulas drawn at random from the same operators, each formula's sign set by its in-sample
  information coefficient, as an LLM can negate a factor) and eight **textbook factors** with no
  search at all.
- **Repeats.** Fixed in the protocol: 5 seeds per main configuration, 3 per single-guard ablation
  and 10 for the random search, each seed running all four rounds; temperature 0.7; one course-API
  model for all main runs, its id recorded in every result file; an API cap of <span>$</span>8 per
  round.
- **Which model leads.** This post leads with Claude Opus 5.5. I decided this on 2026-12-06, after
  every result was known (`docs/DEVIATIONS.md`, row 16): the frontier models are what a
  practitioner would use, and the course's model tiers are not. Because the choice came after the
  results, the other two frontier models are reported beside it. Opus has the highest
  out-of-sample Sharpe of the three (+0.61, against +0.57 and +0.59), and no verdict depends on the
  choice.
- **Primary metric**, fixed before the runs: the decay of the market-neutral book. A
  configuration's decay is a ratio of means over its seeds and rounds,
  1 − ΣSR<sub>out</sub> / ΣSR<sub>in</sub>, because per-run ratios explode when SR<sub>in</sub> is
  near zero. The 95% intervals come from 10,000 bootstrap resamples of seeds, each seed carrying
  all four of its rounds. The primary series is the "forced" top five by deflated Sharpe, which
  exists in every run; what G3 actually deploys, and how often, is reported beside it. I also
  report the drop SR<sub>in</sub> − SR<sub>out</sub>, for a reason that turned out to matter
  (below).
- **Does it pay?** The 2006-2025 out-of-sample chain against the S&P 500 total return (SPY) and
  3-month T-bills, and Fama-French five-factor-plus-momentum alpha. A round in which G3 deploys
  nothing holds T-bills (market neutral) or SPY (smart beta).
- **Boundary tests.** The protocol prices the books at 0, 10 and 25 bps. Every frozen strategy is
  priced again at 0 to 30 bps one-way, in steps of 5, with the borrow fee unchanged, and is frozen
  again by the same rule on the top-500 universe at 10 bps. The agents do not search again, so the
  test asks where the alpha of what they froze dies (`scripts/boundary.py`; `docs/DEVIATIONS.md`,
  row 12).
- **Is the backtester honest?** Checked before any agent ran (`results/validation/`): my rebuild of
  the Fama-French factors matches the official series, and signals that are random, or that cheat
  on purpose, score what they should.

{{< collapse summary="Details: which models ran what, and the backtester checks" >}}
The main runs used the course API's `standard` tier for every LLM role and completed as planned.
That is 96 research rounds: 20 each for the guarded agent, Baseline 1 and the R&D loop, and 12 for
each single-guard ablation (`results/analysis/main/summary.md`). Six of them lost one step to API
errors (see "What did not work").

The course staff later granted a <span>$</span>200 budget and access to more models. A
confirmation subset therefore reruns the guarded agent, Baseline 1 and the G2 ablation, with
3 seeds × 4 rounds, on four stronger models: the course "expert" tier, Claude Opus 5.5, GPT-6.2
Astra and Gemini 4 Neon (`docs/DEVIATIONS.md`, row 11). All 144 of those rounds completed, and one
of them lost a step (see "What did not work"). The G1 and G3 ablations were then run for Opus as
well, 3 seeds × 4 rounds each, decided before they started (row 17): 24 rounds for
<span>$</span>23.09, none of which lost a step. Baseline 2, the R&D loop, ran with the standard
model only. The standard model's results are in "Five models, one desk" below.

The backtester checks: my rebuild of the Fama-French factors matches the official series
(correlations 0.97-0.99999); 200 random signals give a false-positive rate of 5.5% at |t| > 1.96;
a signal built from the day between decision and execution, which a same-close fill would earn,
has a Sharpe of −1.0 (only the short-term reversal that follows it); a signal that knows the
holding-period return shows a Sharpe of 18, so the timing is wired the way I think it is. A
future-read test cuts the data at three points and recomputes 36 factor expressions: no past value
changes.
{{< /collapse >}}

## Results

Every number in this section comes from `results/analysis/main/summary.md` (and the
`summary.json` beside it) unless another file is named. The model is Claude Opus 5.5 ("Opus")
unless stated otherwise. Baseline 2, the R&D loop, ran with the course `standard` model only and
is marked as such.

### 1. The guards shrink the gap, but most of the Sharpe ratio still disappears

**In short:** with the guards, the backtest overstates the future by much less, but two thirds of
it still disappears. **H1**, registered before the runs, predicted a decay of at most 35% with all
guards on, against at least 50% for both baselines.

The market-neutral book, forced top five of every run:

| Agent | runs | SR in | SR out | Decay [95% CI] | Drop [95% CI] | Rounds deployed |
|---|---|---|---|---|---|---|
| Opus, all guards | 12 | +1.88 | +0.61 | 68% [53%, 79%] | +1.27 [+0.79, +1.67] | 92% |
| Opus, no G1 (leaky data) | 12 | +2.57 | +0.05 | 98% [97%, 99%] | +2.52 [+2.45, +2.59] | 83% |
| Opus, no G2 (names and dates shown) | 12 | +1.72 | +0.57 | 67% [65%, 71%] | +1.15 [+1.12, +1.17] | 92% |
| Opus, no G3 (no trial accounting) | 12 | +1.63 | +0.39 | 76% [73%, 78%] | +1.24 [+1.10, +1.39] | 100% |
| Opus, no guards (Baseline 1) | 12 | +2.33 | +0.02 | 99% [96%, 105%] | +2.31 [+2.23, +2.43] | 100% |
| R&D loop (Baseline 2), standard model | 20 | +0.45 | −0.02 | 104% [66%, 146%] | +0.47 [+0.21, +0.71] | 100% |

![Dot plot. For each agent, a light dot marks the in-sample and a dark dot the out-of-sample Sharpe ratio of the market-neutral book: Opus with all guards +1.88 and +0.61; without G1 +2.57 and +0.05; without G2 +1.72 and +0.57; without G3 +1.63 and +0.39; with no guards +2.33 and +0.02; the R&D loop +0.45 and −0.02; random formulas +0.33 and −0.24; textbook factors +0.71 and +0.18.](decay_dumbbell_main.svg "Figure 1. The backtest (light dot) against the five years after (dark dot), market-neutral book, after costs. The bar under each dark dot is its 95% interval, and the right-hand column is the decay. Opus = Claude Opus 5.5.")

**H1 is not supported.** The registered rule has three parts, and the first one fails: Opus's
guarded decay of 68% [53%, 79%] is about twice the 35% bar. Its Baseline 1 decays by 99%, and the
two intervals are separated (difference +31% [+17%, +52%]). The R&D loop decays by 104%, but it
ran only with the standard model, and its interval, [66%, 146%], overlaps Opus's guarded one. The
standard model's own test gives the same verdict: guarded decay 80% [53%, 106%] against 119% for
its Baseline 1, and an R&D loop whose interval overlaps (difference +25% [−26%, +78%]).

What the guards do achieve is a smaller overstatement. With every guard off, Opus reports an
in-sample Sharpe of +2.33 and then earns +0.02 [−0.11, +0.10] for five years. With the guards on,
it reports +1.88 and earns +0.61 [+0.46, +0.70] out of sample, positive in 9 of the 12 rounds.
The drop shrinks from +2.31 to +1.27, a difference of +0.61 to +1.64 (95% interval). Unlike in the
random search below, the ratio and the drop agree here, because the guarded agent's
out-of-sample Sharpe stays positive. The R&D loop starts lower (+0.45 in-sample) and ends near
zero (−0.02).

The five-year windows differ a lot. Out of sample, every agent configuration of every model lost
money in round 3 (2016-20); Opus's guarded forced books went from +1.77 in-sample to −0.58. In
round 4 (2021-25), Opus's configurations with point-in-time data earned +0.82 to +0.88 out of
sample (guarded: +1.29 → +0.82), against +0.35 for Baseline 1 and +0.22 without G1.

### 2. Which guard matters: restoring the timestamps

**In short:** leaky data alone does almost all the damage. Each guard switched off alone, against
the guarded agent (bootstrap differences):

- **G1 off (leaky data)** raises the in-sample Sharpe from +1.88 to +2.57 and leaves almost
  nothing out of sample (+0.05 [+0.02, +0.09]). Decay rises by +30% [+21%, +45%], the drop by
  +0.85 to +1.80. G1 alone accounts for nearly everything that Baseline 1, with every guard off,
  does (+2.33 → +0.02). The standard model shows the same at a lower level: +0.97 → +0.20 with
  every guard, +1.92 → −0.43 without G1.
- **G2 off (tickers and dates shown)** changes nothing measurable for Opus: +1.72 → +0.57 against
  +1.88 → +0.61, a decay difference of −1% [−13%, +17%]. Seeing names and calendar years did not
  raise Opus's out-of-sample Sharpe, and it did not raise any other model's either. For three of
  the other four models it did raise the decay, by 5 to 13 points with intervals above zero (see
  "Five models, one desk" below): for them, anonymisation keeps the backtest more honest, even
  though it does not make the rules earn more.
- **G3 off (no trial accounting)** leaves the overstatement about the same: a decay difference of
  +8% [−1%, +25%] and a drop difference of −0.27 to +0.44. What G3 changes is whether anything
  trades, and for Opus it seldom says no. The deflated-Sharpe gate let a strategy through in 11 of
  the 12 rounds, and 8 of those 11 earned a positive out-of-sample Sharpe
  (`results/analysis/main/runs.csv`). For the standard model, whose factors are weaker in-sample,
  it opened in only 4 of 20 rounds, three of them positive. With leaky data the gate stayed open
  for Opus (10 of 12 rounds), as it did for random formulas (72% of rounds): trial accounting does
  not protect against a data peek.

### 3. The LLM finds something random formulas do not

Under the same three guards, Opus's forced books earn +0.61 [+0.46, +0.70] out of sample; the
random-formula search earns −0.24 [−0.34, −0.14]. The intervals are far apart, so the LLM finds
something that random formulas do not, and so do GPT-6.2 Astra and Gemini 4 Neon (+0.57 and
+0.59). The course's standard model also stays above the random search (+0.20 [−0.05, +0.44]),
but its own interval includes zero.

### 4. Does it make money?

**In short:** not enough to beat simply holding the market. **H2**, also registered before the
runs, asked for two things: the smart-beta book beats the S&P 500 on return and Sharpe, over
2006-2025 and in at least 3 of the 4 five-year windows (H2a), and the market-neutral book reaches a
Sharpe ratio of at least 2 and beats T-bills (H2b).

This is the 2006-2025 chain of what each configuration actually deployed. Over that period SPY
returned 10.8% a year and T-bills 1.6%:

| Agent | Smart beta a year | Active vs SPY [95% CI] | Seeds H2a | MN Sharpe [95% CI] | MN over T-bills a year | Seeds MN beats T-bills |
|---|---|---|---|---|---|---|
| Opus, all guards | 11.3% | +0.5% [+0.0%, +1.0%] | 0/3 | +0.45 [+0.30, +0.59] | +4.0% | 3/3 |
| Opus, no G1 | 10.6% | −0.2% [−0.9%, +0.2%] | 0/3 | −0.15 [−0.30, +0.01] | −0.8% | 1/3 |
| Opus, no G2 | 11.8% | +1.0% [+0.5%, +1.6%] | 0/3 | +0.39 [+0.23, +0.57] | +3.0% | 3/3 |
| Opus, no G3 | 11.3% | +0.5% [+0.3%, +0.6%] | 0/3 | +0.36 [+0.32, +0.38] | +3.7% | 3/3 |
| Opus, no guards (Baseline 1) | 9.7% | −1.1% [−1.5%, −0.6%] | 0/3 | −0.04 [−0.18, +0.06] | −0.3% | 1/3 |
| R&D loop (Baseline 2), standard model | 8.5% | −2.3% [−3.5%, −1.1%] | 0/5 | +0.01 [−0.12, +0.11] | −0.0% | 3/5 |

"MN" is the market-neutral book. "Seeds H2a" is the code's count, which tests return only
(`docs/DEVIATIONS.md`, row 15); the registered rule also asks for a higher Sharpe than SPY, so it
can only count fewer seeds.

![Line chart of what one dollar grows to in the smart-beta book from 2006 to 2025: Opus with all guards ends highest, a little above the S&P 500; Opus with no guards and the R&D loop end below it.](chain_sb_main.svg "Figure 2. What one dollar in the smart-beta book would have grown to, 2006-2025, against the S&P 500 (dashed). Each line chains the four five-year periods; the vertical lines mark the cutoffs.")

**H2 is not met.** No seed of any Opus configuration beat SPY in the registered way, and no
market-neutral book came near a Sharpe of 2. Opus's guarded smart-beta book returned 11.3% a year
against 10.8% for SPY, an active return of +0.5% [+0.0%, +1.0%]. But each of its three seeds was
ahead of SPY on return in only 2 of the 4 five-year windows, where H2a needs 3, and its Sharpe
ratio was lower than SPY's (0.54 to 0.59, against 0.62). Its market-neutral book beat T-bills in
all three seeds, by +4.0% a year, with a Sharpe of +0.45 [+0.30, +0.59]. Run as one desk, the
three seeds together have a market-neutral Sharpe of +0.49, and the Fama-French six-factor alpha
(the return left after the standard academic risk factors are removed) averages +2.8% a year
[+1.6%, +3.8%]. Among Opus's configurations, the best market-neutral result came with all three
guards on.

**Why the smart-beta book looks better than it is.** On the smart-beta book the registered ratio
looks kinder. Opus's guarded agent decays by 15% (+0.73 → +0.62) and its Baseline 1 by 60%
(+1.28 → +0.50), so this book alone would pass the 35% bar, but H1 was registered on the
market-neutral book. The information ratio against SPY measures the part of the return that is not
the market. It falls from +1.40 in-sample to +0.23 out of sample for the guarded agent, and from
+1.85 to 0.00 for Baseline 1. A long-only book of large US stocks earns roughly the market's Sharpe
whatever its factors are.

### 5. Trading costs and a smaller universe: the edge is gone by 30 bps

**In short:** for Opus's guarded agent, each extra 0.05% of cost per trade takes about 0.14 off the
Sharpe ratio, and at 0.3% nothing is left. The frozen strategies priced again
(`results/analysis/boundary/summary.md`).
Out-of-sample Sharpe of the market-neutral book, forced top five:

| | 0 bps | 5 bps | 10 bps (as run) | 15 bps | 20 bps | 25 bps | 30 bps | top 500 (at 10 bps) |
|---|---|---|---|---|---|---|---|---|
| Opus, all guards | +0.89 | +0.75 | +0.61 | +0.47 | +0.32 | +0.18 | +0.04 | +0.54 |
| Opus, no guards (Baseline 1) | +0.40 | +0.21 | +0.02 | −0.17 | −0.36 | −0.55 | −0.74 | −0.08 |
| GPT-6.2 Astra, all guards | +0.84 | +0.70 | +0.57 | +0.43 | +0.29 | +0.15 | +0.02 | +0.44 |
| Gemini 4 Neon, all guards | +0.87 | +0.73 | +0.59 | +0.44 | +0.30 | +0.16 | +0.02 | +0.41 |
| Standard model, all guards | +0.48 | +0.34 | +0.20 | +0.05 | −0.09 | −0.23 | −0.38 | +0.13 |
| R&D loop (Baseline 2), standard model | +0.36 | +0.17 | −0.02 | −0.21 | −0.40 | −0.59 | −0.78 | −0.29 |
| Random search, all guards | +0.19 | −0.03 | −0.24 | −0.46 | −0.67 | −0.89 | −1.10 | −0.55 |

![Line chart of out-of-sample Sharpe ratio against trading cost from 0 to 30 bps: Opus with all guards falls from +0.89 to +0.04, Opus with no guards from +0.40 to −0.74, the standard model from +0.48 to −0.38 and random formulas from +0.19 to −1.10. A side panel compares the top 1,000 with the top 500 stocks.](boundary_boundary.svg "Figure 3. The frozen strategies priced again at lower and higher trading costs (left) and on the 500 largest stocks (right). Bars are 95% intervals. The agents did not search again; only the cost or the universe changes.")

- **Costs.** Opus's guarded out-of-sample Sharpe falls steadily, from +0.89 with no trading cost
  to +0.32 at 20 bps and +0.04 [−0.09, +0.12] at 30 bps one-way, so its edge is gone by 30 bps.
  GPT-6.2 Astra and Gemini 4 Neon end at the same place (+0.02 each). Even at zero cost, Opus's
  decay is 59% [44%, 70%]: H1 fails without costs too. With the guards, the drop hardly depends on
  the cost (+1.28 at 0 bps, +1.27 at 10 and +1.26 at 30), because costs lower both Sharpe ratios
  alike. Without the guards it grows (+2.15, +2.31 and +2.64).
- **The registered ratio.** For Opus it separates the guarded agent from Baseline 1 at every cost
  (difference +42% [+33%, +58%] at 30 bps). For the standard model it breaks at 25 bps: there the
  guarded out-of-sample Sharpe is negative, and the decay difference to Baseline 1 is no longer
  separated (+31% [−32%, +65%]), though the drop still separates them (a difference of +1.50 to
  +2.21).
- **The R&D loop trades too much.** Before costs, its forced books earn +0.36 out of sample, and
  its deployed market-neutral book beats T-bills in all five seeds (+3.0% a year). At 25 bps even
  its in-sample Sharpe is negative (−0.05).
- **The top 500.** On the 500 largest stocks every agent is weaker in-sample. Opus's guarded agent
  keeps +0.54 [+0.39, +0.73] out of sample, with a drop of +0.80 (against +1.27 on the top 1,000);
  its Baseline 1 earns −0.08.
- **Random formulas, for scale.** With all guards, the random search earns +0.19 out of sample
  at zero cost and loses money in every other setting. Opus's guarded agent stays above it in all
  of them.
- **H2 stays out of reach.** At zero cost, Opus's guarded market-neutral book has a Sharpe of
  +0.67 [+0.47, +0.82], and none of its seeds comes near 2. Outside the registered setting, single
  Opus seeds pass the code's return-only H2a check: one of three at 0 bps, at 5 bps and on the top
  500. None of them also beats SPY's Sharpe (the closest: 0.61 against 0.62, at zero cost), and no
  Opus seed in any configuration or setting passes the registered rule. The other models follow in
  the next section.

### 6. Five models, one desk: the frontier models agree

Five models ran the same desk, with the same prompts, data and budget: the three frontier models
(Claude Opus 5.5, GPT-6.2 Astra, and Gemini 4 Neon at reasoning effort "low") and the course
API's `expert` and `standard` tiers. The standard tier ran every configuration, with 5 seeds (3 for
an ablation). The other four ran the guarded agent, Baseline 1 and the G2 ablation with 3 seeds ×
4 rounds, 144 research rounds and <span>$</span>113.08 of API calls, and Opus also ran the G1 and
G3 ablations. Each model is its own group in `results/analysis/main/summary.md`. The market-neutral
book, forced top five:

| Model | All guards: SR in → out | Decay [95% CI] | No G2: SR in → out | Decay | No guards: SR in → out | Decay |
|---|---|---|---|---|---|---|
| Claude Opus 5.5 | +1.88 → +0.61 | 68% [53%, 79%] | +1.72 → +0.57 | 67% | +2.33 → +0.02 | 99% |
| GPT-6.2 Astra | +1.71 → +0.57 | 67% [63%, 69%] | +1.85 → +0.42 | 78% | +2.98 → +0.12 | 96% |
| Gemini 4 Neon | +1.88 → +0.59 | 69% [65%, 74%] | +1.82 → +0.47 | 74% | +2.57 → +0.01 | 100% |
| course expert | +1.27 → +0.40 | 68% [57%, 73%] | +1.66 → +0.31 | 81% | +2.08 → −0.19 | 109% |
| course standard | +0.97 → +0.20 | 80% [53%, 106%] | +1.05 → +0.19 | 81% | +1.91 → −0.37 | 119% |

![Three panels of dot plots (all guards; names and dates shown; no guards) for five models. With all guards each model's out-of-sample Sharpe ratio is between +0.20 and +0.61; with no guards between −0.37 and +0.12.](models_main.svg "Figure 4. The same desk run by five models. Light dot: the backtest; dark dot: the five years after; the decay is printed beside each row.")

- **H1 fails for every model.** With all guards, the three frontier models decay by 67% to 69%,
  keeping 31% to 33% of their in-sample Sharpe; the expert tier decays by 68% and the standard tier
  by 80%. Against each model's own Baseline 1, the guards lower the decay by 29 to 41 points, and
  every one of those intervals lies above zero.
- **The frontier models agree; the course tiers find less.** With all guards on, the frontier
  models earn +0.57 to +0.61 out of sample, the expert tier +0.40 and the standard tier +0.20. Each
  of the four stronger models is positive in 75% of its rounds, the standard tier in 60%. The
  frontier models' intervals all lie above the standard tier's [−0.05, +0.44]; the expert tier's,
  [+0.36, +0.50], overlaps it. The stronger models' in-sample Sharpe is higher too (+1.27 to
  +1.88), so their absolute drop is larger: +0.87 to +1.30, against +0.78. Because their factors
  are stronger in-sample, the deflated-Sharpe gate deploys in 58% to 100% of their rounds, against
  20% for the standard tier.
- **Without guards, a better model writes a more convincing leaky backtest.** Baseline 1's
  in-sample Sharpe is +2.08 to +2.98 for the four stronger models, above the standard tier's
  +1.91, and out of sample it is −0.19 to +0.12.
- **Showing names and dates did not help.** If a model remembered which kinds of factor worked
  after each cutoff, showing it tickers, the calendar and the coming trading window should raise
  its out-of-sample Sharpe. It raised none: with G2 off the four stronger models earn +0.31 to
  +0.57, against +0.40 to +0.61 with all guards, and the standard tier +0.19 against +0.20. Decay
  rose by 13 points for the expert tier [+8%, +19%], 11 for GPT-6.2 Astra [+4%, +20%] and 5 for
  Gemini 4 Neon [+1%, +8%], and did not change measurably for Claude Opus 5.5 (−1% [−13%, +17%])
  or the standard tier (+2% [−27%, +29%]). With three seeds, a bootstrap interval is close to the
  range of the three seed means, so I read this as no sign that memory helped, not as proof that
  it cannot.
- **Does it pay?** Chained over 2006-2025, the guarded smart-beta books of the other four models
  returned 10.5% to 11.4% a year, against 10.8% for SPY, and none of their 14 seeds passed H2a.
  The market-neutral books of GPT-6.2 Astra, Gemini 4 Neon and the expert tier beat T-bills in all
  nine of their seeds, with Sharpe ratios of +0.33, +0.51 and +0.36. Two of the standard tier's
  five guarded seeds never passed the gate and held T-bills for all 20 years; the other three had
  market-neutral Sharpe ratios of −0.35 to +0.36. Its best market-neutral result came from
  switching G3 off: +2.1% a year over T-bills, Sharpe +0.22.
- **H2a under the registered rule.** The code's return-only check (`docs/DEVIATIONS.md`, row 15)
  passes one seed at the registered setting: a GPT-6.2 Astra seed with names and dates shown. Its
  smart-beta Sharpe is below SPY's (0.56 against 0.62), so under the registered rule no seed passes
  H2a at the registered setting. At the other costs and on the top 500, the return-only check
  passes seeds of every frontier model and of the standard tier. Only three LLM seeds also beat
  SPY's Sharpe, all with names and dates shown: one GPT-6.2 Astra and one Gemini 4 Neon seed at
  zero cost, and one GPT-6.2 Astra seed on the top 500. So does one random-formula seed with leaky
  data on the top 500, a reminder that a single seed can clear this bar by chance.
  No market-neutral book reaches a Sharpe of 2 in any setting.
- **Costs.** At 30 bps the frontier models keep +0.02 to +0.04; the expert tier loses money from
  25 bps on (−0.02), the standard tier from 20 bps on (−0.09). Without costs the four stronger
  models earn +0.68 to +0.89 and still decay by 56% to 60%; the standard tier earns +0.48 and decays
  by 61%. On the top 500 the stronger models keep +0.18 to +0.54, the standard tier +0.13
  (`results/analysis/boundary/summary.md`).
- **The bad window is bad for everyone.** With all guards, every model lost money in round 3
  (2016-20): −0.28 to −0.67 out of sample.

### 7. Which factors survive, and who wrote them

**In short:** about half of the factors Opus writes earn money on their own, and the ones built
from company accounts hold up best. Each candidate factor is also scored alone, as a weekly
long-short of the top and bottom tenth, net of costs. With all guards, Opus wrote 585 candidates.
Their mean Sharpe is +0.38 in-sample and +0.03 out of sample, and 52% are positive out of sample.
So about half of the factors Opus writes earn money after costs, and the desk's job is to find the
ones that hold up. The slope of out-of-sample on in-sample Sharpe is +0.34 with the guards and
+0.12 without them (580 candidates). The 27 factors that passed G3 and were deployed went from
+1.40 to +0.27 on their own, and the fundamental analyst wrote all of them.

Split by analyst, the fundamental analyst's factors hold up better in every configuration of every
model. This split replaces the analyst ablations (`docs/DEVIATIONS.md`, row 13). With all guards,
62% of the fundamental analyst's 413 factors are positive out of sample, against 30% of the
technical analyst's 172. In Baseline 1 the shares are 54% and 27%. The standard model writes weaker
factors: with all guards their mean out-of-sample Sharpe is −0.26, 31% are positive, and the shares
by analyst are 35% and 26%.

The same holds for the other models. On their own, 47% to 56% of the four stronger models' guarded
candidates earn a positive out-of-sample Sharpe (standard tier: 31%). By analyst, 58% to 65% of the
fundamental analysts' factors are positive, against 19% to 30% of the technical analysts'. With
point-in-time data, every factor that passed G3, for every model, came from the fundamental
analyst: 317 passes for the four stronger models (all guards and G2 off) and 7 for the standard
tier. Technical factors passed only with leaky data: 5 of the standard tier's 6 passes without G1,
and 1 of Opus's 31 (`results/analysis/main/factors.csv`).

![Six scatter plots, one per agent configuration, of every candidate factor's in-sample against out-of-sample Sharpe ratio, with the selected factors highlighted. With all guards the cloud tilts upward (slope +0.34); with no guards it is flatter (slope +0.12).](factor_scatter_main.svg "Figure 5. Every factor the agents wrote, scored on its own: in-sample (across) against out-of-sample (up) Sharpe ratio. Dark blue dots were selected for trading; a factor on the diagonal kept its backtest exactly.")

### 8. Two checks without an LLM

#### Textbook factors already show the data peek

Eight textbook factors go through the same backtester with no search at all: value, momentum,
earnings surprise, low volatility, gross profitability, investment, accruals and short-term
reversal. Each is a weekly long-short of the top and bottom tenth, net of costs
(`results/reference/classics.md`). Averaged over the four rounds:

- **Earnings surprise is the clearest case.** Its in-sample Sharpe is +0.23 with point-in-time
  data and +1.28 with leaky data (G1 off); out of sample it earns +0.24. Taken at the fiscal
  quarter end and from restated EPS, the surprise is "known" weeks before the market learns it
  at the announcement.
- **The peek does not always flatter.** Low volatility scores +0.04 in-sample with point-in-time
  data and −0.68 with leaky data. This is consistent with a survivor list: the 1,000 largest firms
  at the cutoff, applied to earlier years, keep the volatile firms that went on to win.
- **The composite** of the first seven factors (ridge, the agent's books): the market-neutral
  book goes from +0.71 in-sample to +0.18 out of sample with point-in-time data (decay 75%), and
  from +1.61 to −0.27 with leaky data (decay 117%).
- **Does it pay?** The point-in-time composite, chained over 2006-2025, has a market-neutral
  Sharpe of +0.09 (+1.2% a year over T-bills) and a smart-beta return of 9.9% a year, against
  10.8% for SPY (`results/analysis/random/summary.md`). Even textbook factors miss both H2 bars,
  which sets the scale for what an agent would have to beat.

![Dot plot for eight textbook factors: in-sample Sharpe ratio with point-in-time data (filled circle), with leaky data (hollow circle), and out of sample (diamond). Earnings surprise jumps from +0.23 to +1.28 with leaky data and earns +0.24 out of sample; low volatility falls from +0.04 to −0.68.](classics_leak.svg "Figure 6. Eight textbook factors with no search at all: what leaky data does to the backtest (filled against hollow circle), and what each earned afterwards (diamond).")

#### A random search: what the guards do when nothing intelligent is searching

Before spending API money, I ran the whole desk with the LLM replaced by a random formula
generator: the same operators, 50 random formulas per round, 10 seeds and 4 rounds, so 40
research rounds per configuration. It tests the pipeline and shows what each guard does when
nothing intelligent is searching. G2 has nothing to hide from a generator that reads no names,
so only G1 and G3 were switched off.

The market-neutral book, forced top five of every run (`results/analysis/random/summary.md`):

| Random search | SR in | SR out | Decay [95% CI] | Drop [95% CI] | Rounds deployed |
|---|---|---|---|---|---|
| all guards | +0.33 | −0.24 | 173% [143%, 208%] | +0.57 [+0.44, +0.69] | 2% |
| no G1 (leaky data) | +2.22 | −0.58 | 126% [122%, 131%] | +2.79 [+2.62, +2.98] | 72% |
| no G3 (no trial accounting) | +0.31 | −0.24 | 176% [151%, 201%] | +0.55 [+0.45, +0.63] | 100% |
| no guards (Baseline 1) | +2.17 | −0.55 | 126% [122%, 130%] | +2.72 [+2.56, +2.90] | 100% |

![Dot plot like Figure 1 for random formulas: with all guards +0.33 in-sample and −0.24 out of sample; without G1 +2.22 and −0.58; without G3 +0.31 and −0.24; with no guards +2.17 and −0.55; textbook factors +0.71 and +0.18.](decay_dumbbell_random.svg "Figure 7. The same desk with the LLM replaced by a random formula generator. Leaky data alone lifts the backtest of random formulas above a Sharpe ratio of 2.")

Four things stand out.

1. **Leaky data manufactures a star.** With fiscal-period dates, restated EPS and the survivor
   list, random formulas reach in-sample Sharpe ratios of +2.17 and +2.22. Out of sample, every
   configuration loses money. The whole in-sample gap between +0.33 and +2.22 is the data peek.
2. **G1 fixes the in-sample number; G3 decides what gets traded.** Switching off G3 alone leaves
   both Sharpe ratios where they were (decay difference +3% [−39%, +48%]). What G3 changes is
   whether anything trades. With all guards on, it let a single factor through in 40 rounds.
   With leaky data the same gate opened in 72% of rounds, because the leak inflates exactly the
   statistics that the deflated Sharpe ratio tests. Trial accounting does not protect against a
   data peek.
3. **The pre-registered decay ratio points the wrong way here.** Applied to the random control,
   the registered H1 rule says "not supported": the guarded decay of 173% is far above the 35% bar
   and above the unguarded 126%. The reason is arithmetic, not the guards. When out-of-sample
   Sharpe is negative, 1 − SR<sub>out</sub>/SR<sub>in</sub> = 1 + |SR<sub>out</sub>|/SR<sub>in</sub>
   grows as SR<sub>in</sub> shrinks, so a guard that makes the in-sample number honest raises the
   ratio. The absolute drop SR<sub>in</sub> − SR<sub>out</sub> measures the overstatement
   directly: +0.57 with the guards against +2.72 without, a difference of +1.93 to +2.40 (95%
   interval, `results/analysis/random/summary.json`). I keep the ratio as the registered primary
   metric and report the drop beside it (`docs/DEVIATIONS.md`, row 5). On the smart-beta book,
   where out-of-sample Sharpe stays positive, the ratio behaves: 4% decay with all guards, 69%
   without.
4. **Nothing pays, as it should not.** Over 2006-2025, no seed in any configuration met the
   registered smart-beta test (H2a: beat SPY on return and Sharpe, over the full period and in at
   least 3 of 4 windows): 0 of 10 each. Mean smart-beta returns were 8.3% to 10.7% a year, against
   10.8% for SPY. Market-neutral Sharpe ratios are −0.56 with no guards, −0.44 without G1 and
   −0.17 without G3. With all guards, the market-neutral book traded in a single round of a single
   seed (that seed's Sharpe: +0.06) and sat in T-bills otherwise. A pipeline that found alpha in
   random formulas would itself be the bug.

Per factor, of the 1,443 to 1,449 random candidates in each configuration, only 23% to 26% earn a
positive out-of-sample Sharpe. The slope of out-of-sample on in-sample Sharpe across candidates is
+0.65 with point-in-time data and +0.30 with leaky data: the leak makes in-sample rankings less
informative about the future.

![Four scatter plots of random candidate factors' in-sample against out-of-sample Sharpe ratio. With point-in-time data the slope is +0.65; with leaky data it is +0.30.](factor_scatter_random.svg "Figure 8. Every random formula scored on its own. With leaky data (no G1), a formula's backtest says less about its future.")

## What did not work, and threats to validity

- **The registered metric.** As shown above, 1 − SR<sub>out</sub>/SR<sub>in</sub> misbehaves
  when out-of-sample Sharpe is negative or in-sample Sharpe is near zero. Among the textbook
  factors, investment has an in-sample Sharpe of +0.03 and a decay of 550%. I report the ratio as
  registered and the drop beside it. The drop was added before any LLM run, not after seeing the
  agent's results (`docs/DEVIATIONS.md`, row 5).
- **The LLM runs.** The protocol named one course-API tier, `standard`, for the main runs; the API
  does not say which model is behind it. The first course key had expired, so the runs started
  only on 2026-12-04, with a new key (`docs/DEVIATIONS.md`, row 9). Six of the 96 standard-tier
  rounds lost one of their ten steps (five candidates) to HTTP 503 errors from the course API that
  outlasted about a minute of retries: three Baseline 1 rounds, two guarded rounds and one without
  G1. I decided to keep and report them rather than run them again before looking at their
  results, and the trials table in `summary.md` counts them. The later runs retry for about three
  minutes. In the 144 confirmation rounds one step was lost: the API answered a Claude Opus 5.5
  director call (G2 off, seed 1, round 4) with a response that held no reply, which the client did
  not retry. It is kept like the others. The 24 rounds of Opus's G1 and G3 ablations lost none.
  Three seeds per Opus configuration, and five for the standard tier's main configurations, is a
  small sample: Opus's guarded decay interval spans 53% to 79%, and with three seeds an interval
  is close to the range of the three seed means.
- **The lead model was chosen after the results.** This post leads with Claude Opus 5.5, a choice
  made on 2026-12-06 when every result was known (`docs/DEVIATIONS.md`, row 16). Of the three
  frontier models, Opus has the highest out-of-sample Sharpe (+0.61, against +0.57 and +0.59), so
  the headline numbers are the best of three. The three are close at every cost from 0 to 30 bps,
  the post reports all of them, and every verdict is the same for all five models, including the
  `standard` tier the protocol named.
- **Results depend on the window.** Every agent configuration of every model lost money out of
  sample in 2016-20, and Opus's guarded mean out-of-sample Sharpe per round ranges from −0.58 to
  +1.24.
- **A late data start.** The local WRDS store begins in 1996, with fundamentals from 2000, so
  round 1 researches 1997-2005 on mostly price data (`docs/DEVIATIONS.md`, row 1).
- **Baseline 2 is a re-implementation.** It is the R&D-Agent-Quant factor loop rebuilt in this
  harness, not the released code, and the original CSI 300 setup was not reproduced
  (`docs/DEVIATIONS.md`, rows 2 and 8). It also ran with the standard model only, so its
  comparison with Opus is not like for like.
- **Anonymisation cannot hide what the model learned from research papers.** IDs, relative years
  and industry codes hide names and dates, but a model might still recognise a firm from
  distinctive numbers, and it knows which ideas later research found to work. With data that ended
  in 2005 and no dates shown, the guarded Opus agent cited Novy-Marx (2013) on gross profitability
  in all three seeds, and Ball et al. (2016) on cash-based profitability in one; in round 3, with
  data to 2015, all three seeds cited Ball et al. (2016) (`runs/frontier/claude-opus-5.5/`,
  `guarded_s*_r1.json` and `guarded_s*_r3.json`). The G2 ablation measures only what the
  anonymisation removes; this leak is not measured.
- **One market, one search setting.** US top-1,000 stocks, 10 bps plus 50 bps a year to borrow.
  The boundary tests price what the agents froze at 0 to 30 bps and on the top 500, but the
  agents never searched under those settings, and the top 3,000 was not tested
  (`docs/DEVIATIONS.md`, row 12). An agent that knew the cost was 30 bps might have written
  slower factors.
- **Two ablations and one check were not run.** The proposal listed ablations without the
  fundamental analyst and without the technical analyst. The desk never got those
  configurations; the candidates of every run are split by the analyst who wrote them
  instead (`docs/DEVIATIONS.md`, row 13). The check before and after the model's training cutoff
  was not possible either: the course API names only the tier, not the model behind it, so its
  cutoff is unknown (row 14).
- **Bugs found before the reported runs.** These were turnover counted on empty weeks, an
  evaluation context shared across threads, a beta hedge that earned the total instead of the
  excess market return, and a wrong start date in the prompts that show dates. Every earlier output
  was deleted and re-run after each fix (`docs/DEVIATIONS.md`).
- **Small samples in places.** The guarded random search's market-neutral H2 number rests on the
  one seed that ever traded.

## Goals reached and what changed since the proposal

| Goal in the proposal | Status |
|---|---|
| 75%: Fama-French rebuild correlation ≥ 0.95 | Reached: 0.97 to 0.99999 (`results/validation/ff_rebuild.json`) |
| 75%: future-read and placebo tests pass | Reached (`results/validation/placebo.json`) |
| 75%: R&D-Agent-Quant reproduced in its original setup | Not reached: the loop was re-implemented on the US data instead (`docs/DEVIATIONS.md`, rows 2 and 8) |
| 75%: my agent and Baseline 1 measured in one round, 5 runs each | Reached, in all four rounds: 5 seeds × 4 rounds each with the standard tier, and 3 × 4 with each of the four stronger models |
| 75%: one order filled in the Alpaca paper account | Dropped on 2026-12-04 by my decision. No time was left before the deadlines, so the project is evaluated on historical data only. No order was placed (`docs/DEVIATIONS.md`, row 10) |
| 100%: all four rounds for every configuration and ablation; H1 with intervals; H2 | Done: 96 LLM research rounds with the standard tier, 144 on four stronger models and 24 for Claude Opus 5.5's G1 and G3 ablations, plus 40 per random-search configuration. H1 is not supported (Opus's guarded decay 68% [53%, 79%] against the 35% bar; 67% to 80% across all five models). H2 is not met (0 of 3 Opus seeds on either book; 0 of 17 guarded seeds across all five models) |
| 100%: boundary tests | Done for costs of 0 to 30 bps in steps of 5 and the top-500 universe, by pricing the frozen strategies again; the top 3,000 was not tested (`docs/DEVIATIONS.md`, row 12). Opus's guarded out-of-sample Sharpe is +0.89 at 0 bps, +0.61 at 10 bps, +0.04 at 30 bps and +0.54 on the top 500 |
| 125%: market-neutral Sharpe > 3; two weeks of live paper trading on a dashboard | Not reached. Averaged over seeds, the best 2006-2025 market-neutral Sharpe is +0.51 (Gemini 4 Neon, all guards); Opus's is +0.45, and the standard tier's best is +0.22 (the G3 ablation). Live paper trading was dropped along with the Alpaca order (`docs/DEVIATIONS.md`, row 10) |

**What changed.** Every change is logged with its reason in `docs/DEVIATIONS.md`:
- data from 1996 instead of 1986;
- Baseline 2 as a re-implementation, with no reproduction of R&D-Agent-Quant in its original setup;
- the v1.1 risk critic (decile-fill coverage and a 104-week history rule), adopted after the random
  search exposed a factor that passed the gate on five weeks of returns;
- book statistics that start at the first traded week;
- the drop reported beside the registered ratio;
- Compustat Snapshot instead of IBES for first-reported EPS;
- a new course API key after the first one expired, which delayed the LLM runs to 2026-12-04;
- a wider confirmation subset on four stronger models, after the course staff granted a
  <span>$</span>200 budget (row 11);
- no paper trading: the evaluation uses historical data only;
- boundary tests that price the frozen strategies again, at 0 to 30 bps, without a top-3,000
  universe (row 12);
- no analyst ablations, with the candidates split by analyst instead (row 13), and no check
  around the model's training cutoff (row 14);
- an H2a check in the code that tests return only, which can only count more seeds as passing
  (row 15);
- Claude Opus 5.5 as the lead model of this post and the poster, a choice made after the
  results, with the other models reported beside it (row 16);
- the G1 and G3 ablations added for Claude Opus 5.5 (row 17).

## Code and data

The code, the result files behind every number and figure, the run records and the poster are in
a private repository that the course staff can open:
[CS2680-HW, folder `final-project`](https://github.com/YuboZhang02/CS2680-HW/tree/main/final-project).
Its README explains how to install it, rebuild the data and reproduce each experiment, and records
the environment of the reported numbers. Every number in this post comes from files in `results/`,
written by the scripts in `scripts/` (the analyses by `scripts/analyze.py`); the figures come from
`scripts/make_figures.py`. The stock data (CRSP and Compustat, through WRDS) cannot be
redistributed; the repository has the code to rebuild the panel with your own WRDS access.

## AI use

**What I delegated.** I used Claude Code (Anthropic's coding agent, running Claude Opus 5.5)
throughout, in my own repository and under my direction. It wrote most of the code, ran the
backtests and the analyses, made the figures, and drafted the poster and this post. Its commits
carry a `Co-Authored-By` line.

**What I did myself.** I chose the question and the three guards, decided what to run and what to
drop (the decisions recorded in `docs/DEVIATIONS.md`, such as dropping paper trading and leading
with Claude Opus 5.5), questioned the results, and approved every outward step, including this
post's pull request.

**Where it helped.** It made the whole protocol possible in the time available: 264 LLM research
rounds on five models, 160 random-search rounds, the boundary re-pricing of every frozen strategy,
and a check of every number in the poster and this post against the results files.

**Where it misled me, and how it was caught.**
- The code it wrote for H2a compared returns only, while the registered rule also asks for a
  higher Sharpe ratio than the S&P 500. This was caught on 2026-12-05, when the poster's wording
  was checked against the registered protocol (`config/protocol.yaml`). The verdict is the same
  either way, and the code is kept as it ran (`docs/DEVIATIONS.md`, row 15).
- Four bugs in the code it wrote were caught before the reported runs: trading costs charged on
  weeks with no positions (a value factor showed a weekly turnover of 0.39 where 0.07 was right),
  parallel runs overwriting each other's data (some formulas were wrongly marked as errors), a
  hedge that earned the market's total return instead of its return above T-bills, and a prompt
  that gave the wrong start date for the trading window (found by a two-run pilot). Every result
  was deleted and run again after each fix.
- In drafts of this post it twice stated a finding more broadly than the data allow (which seeds
  pass the return-only smart-beta check); checking every sentence against the results files caught
  both.

**What it cost.** The research agent's model calls cost <span>$</span>137.06 on the course API
(`runs/ledger.jsonl`), plus <span>$</span>0.40 of test calls, within the <span>$</span>200 that
the course staff granted.

LLMs are also the object of study here: the research agent calls the course model API, and the
run traces keep every prompt and response.

Every number in this post was copied from the files that the scripts write in `results/`, or
counted from their tables (`factors.csv`, `runs.csv`), and checked against them; none was
estimated by hand.
