---
title: "Can an LLM agent beat a battery-trading optimizer?"
date: 2026-12-08
authors: ["Samuel Chung"]
summary: "I let LLM agents trade a 100 MW battery on real ERCOT prices against the standard forecast-plus-LP optimizer. None reliably beat it. The best agent tied it by trusting the optimizer as a tool; the frontier model overrode it, earned less, and cost 35× more. Hindsight reviews made agents worse."
tags: ["agent-design", "evaluation", "tool-use", "cost"]
draft: false
toc: true
mermaid: true
---

Grid batteries in Texas make money the simple way: charge when power is cheap, sell when it is expensive. Every day a battery bids into the day-ahead market for each hour of tomorrow, then trades again in real time. Today that job is done by an optimizer, a price forecast fed into a linear program. LLM agents are now being proposed as automated operators, so I asked a narrow question: given the same data and the same market, can an LLM agent earn more than that optimizer?

The short answer is no, not reliably. I built GridBid, a market simulator and agent harness on historical ERCOT prices, and ran about 7,900 agent decisions across three models and five tool levels. The best agent, a cheap model with the optimizer as a tool, tied the optimizer in normal weeks (89 vs 91% of a perfect-foresight benchmark). The frontier model overrode the optimizer in 99% of hours and earned less at about 35× the cost. Giving agents weekly hindsight reviews and a notebook made them worse. And when I removed the LLM and asked how much room there is above the optimizer at all, the answer was plenty with hindsight, but almost none from any public signal I could find.

The code, raw results and every figure script are at [github.com/samchung920/gridbid](https://github.com/samchung920/gridbid).

## 1. Problem and gap

A merchant battery in ERCOT faces two decisions every day. At 10:00 the day before, it offers to charge or discharge in each hour of tomorrow; that day-ahead award is binding and paid at the day-ahead price. Then, on the operating day itself, the battery physically charges and discharges every 15 minutes, and any difference from the day-ahead award settles at the real-time price.

The standard way to make these decisions is forecast-then-optimize: forecast prices, solve a linear program for the most profitable schedule, bid it, and repeat the next day with fresh data. This is known as a rolling-horizon LP.

The closest existing work, which I surveyed in [`docs/related_work.md`](https://github.com/samchung920/gridbid/blob/main/docs/related_work.md), either has no LLMs or does not compare them against that optimizer on real market rules:

| Work | What it does | What it leaves open |
|---|---|---|
| [esrpy](https://github.com/tonyelhabr/esrpy) | ERCOT real-time battery backtest with a 5-minute LP | No LLMs, no day-ahead market, one week |
| [AlphaSearch](https://github.com/AgenticsFintekColumbia/agentics-energy-alphasearch) (KDD 2026) | LLM agent picks a forecaster and controller | No public profit comparison across models or agent designs |
| [LangGraph battery agent](https://github.com/Gokul123-git/Battery-Storage-Dispatch-and-Price-Arbitrage-Agent) | LLM sets parameters and calls an LP | Synthetic prices, one model, no market rules |
| [Tool-augmented energy agents](https://arxiv.org/abs/2606.26346) | 243 one-shot energy analytics tasks, 7 models | Q&A, not sequential operation; no optimizer baseline |
| [Generative agents for dispatch](https://arxiv.org/abs/2603.08477) | LLM runs a home battery vs a DP optimum | Synthetic two-price market, one model, no cost reporting |

Put in one testable sentence, the gap is this: no open tool runs different LLM agents (models × agent designs) on the same historical ERCOT prices under the same market rules and reports the profit each captures against the standard optimizer and a perfect-foresight bound, together with what the LLM calls cost.

As a sanity check on magnitudes, esrpy reports its optimizer at 58% of perfect foresight for Oct 1–7, 2025 at one ERCOT node, and GridBid's real-time-only optimizer reaches 56% on the same week at the HB_WEST hub.

## 2. Design

### The market simulator

GridBid replays ERCOT's public day-ahead (hourly) and real-time (15-minute) settlement point prices for 2024–2025 at the HB_WEST hub. The battery is 100 MW / 200 MWh (two hours), 93% efficient each way, with a $10/MWh wear cost. The simulator clears day-ahead bids against the real day-ahead price and real-time bid curves against the real 15-minute price. The battery is treated as a price taker, so its bids never move historical prices. The simulator also enforces the battery's power, energy and efficiency limits, so no operator can cheat physics, and it settles both markets the way ERCOT's two-settlement system does. Operators only see prices through an as-of view keyed on each price's publish time, so nothing from the future can leak in.

### The optimizer (the baseline to beat)

The rolling optimizer forecasts prices from recent history. For the day-ahead bid it uses same-hour averages of the last 7 days, and for the real-time bid it uses tomorrow's published day-ahead prices. It then solves a linear program over 15-minute slots, choosing charge, discharge and stored energy to maximize sales minus purchases minus wear, subject to power, storage, efficiency and an end-of-day reserve. SciPy's HiGHS solver handles this in a fraction of a second. The math is exact; only the forecast is a guess. When I tuned its settings on 2024, the best fixed setting turned out to be its own default.

### The agent harness

```mermaid
flowchart LR
  C["① Context<br/>7 days of prices, own profit vs perfect foresight,<br/>last result. Real dates hidden."] --> A["② Agent loop<br/>LLM ⇄ tools, ≤ 8 turns.<br/>Bad JSON or bids bounced back with the error."]
  A --> S["③ Market simulator<br/>clears bids at real ERCOT prices,<br/>enforces battery physics"]
  S --> F["④ Feedback<br/>daily profit and errors"]
  F --> C
```

*The agent harness: each simulated day loops through context, the agent's tool calls, market clearing and feedback.*

Every decision runs through the same loop, and a few design choices mattered. Dates are masked ("Day 12" instead of "2025-01-15"), so a model cannot recall from its training data what prices did on a famous day. The agent replies with structured JSON actions, and malformed replies or physically impossible bids are sent back with the error. About 3% of replies were malformed, but after retries only 0.09% of decisions fell back to doing nothing.

To control cost, the harness keeps a stable prompt prefix so the router's prompt cache hits. In the end 63% of prompt tokens were served from cache, which made the runs 39% cheaper ($105 instead of $173). It also caps concurrent calls, retries with backoff, and enforces a hard spend cap in the client. Finally, the project has 57 tests, including leakage tests that scramble every price after a cutoff and check that no prompt, tool output or decision before the cutoff changes, plus a test that a deliberately cheating operator gets caught.

### The tool ladder

Agents are given tools in levels, and each level adds exactly one capability so that the value of each step can be measured:

| Level | Tools |
|---|---|
| L0 | None: prices in the prompt, write the bids |
| L1 | + price lookup, price statistics, and a bid checker that replays bids on the last 7 days |
| L2 | + a probabilistic price forecast (low / middle / high per hour) |
| L3 | + `run_optimizer`: the same LP the baseline uses, with its recent track record |
| L4 | + `backtest`: test strategies and parameters on the last 7 days, submit a strategy |

## 3. Evaluation method

The course asks product-track projects for two baselines: the strongest existing system and the current by-hand workflow. The strongest existing system here is the rolling optimizer described above, which is the standard industry approach. Alongside it I report a frontier model given the same data in plain chat with no tools (the "just ask a frontier model" baseline), a simple threshold rule, a no-LLM backtest selector that serves as the control for L4, and two perfect-foresight oracles as upper bounds.

A by-hand baseline does not really apply to this problem. No one operating a grid battery today writes its bidding schedule by hand. A day of real-time bidding is 96 fifteen-minute intervals plus 24 day-ahead hours, submitted every day, and in practice it is produced by optimization software, with human traders supervising and adjusting it. The realistic "current workflow" is therefore the optimizer itself, which is already the first baseline. The closest human analogue, a trader deciding whether to accept or adjust the optimizer's plan, is exactly what the L3 and L4 agents do. I did not time a hand-made schedule, because it would be a weak baseline that no real operator uses.

The workload is 8 test weeks in 2025, the 7 days from the second Monday of January, February, April, May, July, August, October and November, for 56 days in total. These were fixed before any test run, and all prompt and tool development used 6 weeks of 2024. Two of the test weeks, January and May, contain extreme real-time price spikes; on 2025-01-15 real-time prices reached $2,259/MWh while the day-ahead maximum was $78. I therefore report "normal weeks" (6) and "all weeks" (8) separately, though this split was chosen after seeing the results.

The metric is net profit as a percentage of a perfect-foresight real-time trader on the same days, which is the most the battery could earn by physically charging cheap and discharging expensive. Operators can also trade day-ahead, so scores can exceed 100. I deliberately did not use a perfect trader in both markets as the yardstick. That trader earns about twice as much (1.9–2.5× every week), mostly by knowing the day-ahead/real-time price gap in advance, which is a bet on unpredictable spreads rather than battery skill. Since every operator is divided by the same number each week, the choice does not change who beats whom within a week; against the two-market trader, the optimizer would simply score about 41 instead of 91.

I tested three models: `gpt-6-luna` and `claude-haiku-5.5` as cheap models and `gpt-6.2-sol` as the frontier model. Each configuration ran 3 times on the test weeks (the frontier model at L0–L2 ran once), for 432 runs in the main set including baselines. Comparisons are paired by week with 90% bootstrap intervals, and the designs for the learning studies were written down before any run.

## 4. Results

### Nothing reliably beat the optimizer

![Profit of each operator as % of perfect-foresight real-time profit, normal weeks and all weeks](8_scoreboard.svg)

*Profit as % of the perfect-foresight real-time trader. Solid: 6 normal weeks. Hatched: all 8 weeks. Dashed line: the optimizer in normal weeks.*

| Operator | Normal weeks | All 8 weeks |
|---|---|---|
| Rolling optimizer (no LLM) | 91 | 69 |
| L3 · luna (cheap model + optimizer tool) | 89 | 74 |
| L3 · haiku | 80 | 66 |
| L3 · sol (frontier) | 77 | 58 |
| L0 · luna (no tools) | 72 | 50 |
| Frontier model in plain chat (sol) | 59 | 58 |
| Threshold rule | 36 | 29 |

The best agent tied the optimizer in normal weeks: it was 2.4 points behind, with a 90% interval of −6.7 to +1.9, and won 3 of the 6 weeks. Over all 8 weeks it came out ahead (74 vs 69), but only because it lost less in the two spike weeks, where repeats of the same configuration swung by up to 64 points. That is not a reliable win. In the January spike week the optimizer itself lost $154k: it sold power day-ahead, real-time prices spiked, and it had to cover the sale at the spike price.

### Tools help, and the optimizer tool helps most

![Profit by tool level L0 to L4 for each model](2_tool_ladder.svg)

*Normal weeks. Whiskers: range over repeats.*

For the cheap model, adding the optimizer tool at L3 was worth 16 points over no tools, and it was better in all 6 normal weeks. Adding the backtest tool at L4 on top of that made the same model worse by 12.6 points, and it was better in none of the 6 weeks. The backtester rewards strategies that worked last week, which is the same trap the frontier model fell into below.

### The biggest model didn't trust the optimizer

![Share of decisions that submitted the optimizer's plan, profit and API cost per model at L3](7_trust.svg)

*At L3, per model: share of decisions that submitted the optimizer's plan (%), profit (% of the perfect-foresight real-time trader, normal weeks) and API cost (cents per simulated day).*

All three models had the same optimizer tool at L3. The cheap models submitted its plan in about 40% of decisions and submitted other bids in the rest. The frontier model submitted it in 0% of decisions. A typical frontier-model day went like this: forecast, run the optimizer, test its own bids against last week's prices about five times, then submit its own bids. It rewrote the optimizer's bids in 99% of hours, earned less (77 vs 89), and cost 15.1¢ per simulated day against 0.4¢ for the cheap model. My reading is that it over-trusted its own tests on last week's prices, which rarely repeat, but I did not test why it behaves this way.

![API cost per simulated day vs profit for each model and tool level](4_cost_vs_profit.svg)

*API cost per simulated day (cents; the frontier panel uses a log scale) against profit (% of the perfect-foresight real-time trader, normal weeks) for each model and tool level. Spending more did not buy more profit.*

### Learning from hindsight made agents worse

If agents lose because they misjudge prices, maybe they can learn from their mistakes. I tested this twice with L2 agents, which have no optimizer, so any gain would be the agent's own. The first test was a burn-in: one practice week, followed by a review showing the agent its own profit, the perfect-foresight profit, and the hours in which the perfect schedule charged and discharged. The agent writes lessons from this review, and they go into every prompt of the scored week.

A single practice week cannot show whether agents improve over time, so the second test was a 12-week learning curve, one continuous run from Feb 3 to Apr 27, 2025. Every Monday the agent reviews the past week in the same way and rewrites a 250-word notebook that goes into every later prompt. The control arm is the same agent without reviews.

![Profit without and with hindsight reviews, in the burn-in and the 12-week experiment](11_learning.svg)

*Gray: no reviews. Color: with reviews. Dots: repeats.*

| Experiment | gpt-6-luna | gpt-6.2-sol |
|---|---|---|
| Burn-in, control → with review (6 weeks) | 78 → 65 (−12.4; 90% CI −17.2 to −7.2) | 78 → 70 (−8.0; 90% CI −13.3 to −2.1) |
| 12 weeks, control vs notebook (weeks 2–12) | 51 vs 45 | 63 vs 59 |
| Week 1 gap (no review yet; should be ~0) | +2.1 | −2.1 |

Reviews hurt in both designs, for both models. In the 12-week run the gap did not shrink as notes accumulated, and late weeks were no better than early ones, so there is no sign of learning. The notebooks show why. They turned cautious, with lessons such as *"preserve room and stored energy for forecast peaks"*. Seeing the perfect schedule after the fact taught the agent to hold energy back for peaks that often did not come.

### Is there room above the optimizer at all?

Before spending more on agents, I removed the LLM and asked how much profit is left above the optimizer, and whether any public information could predict it.

![Achieved profit vs hindsight upper bounds above the optimizer](6_headroom.svg)

*Hatched bars use the real prices to choose settings, so they are upper bounds, not strategies.*

Room exists, but only with hindsight. Choosing the optimizer's settings each day with hindsight reaches 104 in normal weeks, and a perfect price forecast reaches 115. The best fixed setting tuned on 2024, however, is the optimizer's own default, so there is no free gain to be had.

Weather forecasts did not find that room. Using archived forecasts as they were issued 48 hours ahead, a regression with weather made day-ahead price levels 12% more accurate, but it ranked the hours of a day no better (rank correlation 0.72 vs 0.73), and the ranking is what decides when to charge. ERCOT's public grid alerts did not find it either. Of 41 price-spike days at the hub in 2024–2025, only 2 were preceded by a public alert; the spikes are mostly local events, such as West Texas transmission congestion. The details are in [`docs/part2_beating_the_optimizer.md`](https://github.com/samchung920/gridbid/blob/main/docs/part2_beating_the_optimizer.md).

### Where the agent's time and money go

| Quantity | Value |
|---|---|
| Agent decisions | ~7,900 (19k LLM calls, 11k tool calls) |
| Prompt tokens served from cache | 63% → runs 39% cheaper ($105 vs $173) |
| Malformed replies | 3%, all but 0.09% of decisions recovered by bounce-back |
| Cost per simulated day at L3 | 0.4¢ (luna), 0.5¢ (haiku), 15.1¢ (sol) |
| Total API spend, all reported runs | $106.68 |

For scale, perfect foresight earns about $4,000 per day for this battery, so API cost is under 0.01% of profit for every configuration. Cost is not why the frontier model is a bad choice here; its decisions are.

## 5. Limitations and threats to validity

The test set is small: 8 weeks at one hub, covering energy trading only. It leaves out ancillary services, which are a large share of real ERCOT battery revenue. The split between normal and spike weeks was chosen after seeing the results, which is why all-week numbers are always reported next to normal-week numbers. Each configuration has only 3 repeats (1 for the frontier model at L0–L2), and spike-week results swing widely between repeats.

I tested only one frontier model, so I cannot say whether other frontier models also override their tools, or why sol does. The headroom conclusion is limited by the forecasters I tried, which were recent averages and a ridge regression with weather; a commercial forecaster or nodal congestion data might capture some of the room that hindsight reveals. The 100% mark is a perfect real-time-only trader (see §3), and against a perfect two-market trader every score roughly halves. The simulator also assumes the battery is a price taker, while a real 100 MW battery can move prices slightly. Finally, there is no by-hand baseline, for the reasons given in §3.

## 6. Goals: what I reached and what changed

I reached the 75% goal from the proposal, a simulator with baselines and one LLM operator. The 100% goal was mostly reached. The tool ladder ran on three models, covering L0–L3 as planned plus an extra L4 level, with repeats, three battery sizes for the baselines, the ablations along the ladder, a live paper-trading loop, and the leaderboard and figures. One thing changed along the way: instead of full-year LLM runs, I ran 8 sampled test weeks with 3 repeats each, because repeats on fewer weeks measure run-to-run variance, which turned out to be large. The live paper-trading loop works, but it ran only briefly and with the conventional baselines, so I don't report it as a result.

I did not reach the 125% goal, which called for hourly-update agents, a multi-agent operator, ancillary services and a replay viewer. Instead, I added work that was not in the proposal: the trust analysis, both learning experiments, and the headroom, weather and grid-alert analysis.

The proposal also claimed that an agent with the optimizer tool would earn at least 90% of the optimizer's profit. That held for the cheap model (89 vs 91 points, about 97% of the optimizer) but not for the frontier model (77, about 85%).

## 7. Links

The repository is at [github.com/samchung920/gridbid](https://github.com/samchung920/gridbid). Its README maps each figure to its script and raw data, and every figure can be rebuilt without an API key. There is no public demo.

## 8. AI use

I used Claude Code throughout the project. I delegated to it the scaffolding of the repository, the simulator, LP, baselines and agent harness, all built to my specifications, along with the experiment runners and analysis scripts, the figures, the poster layout, and a first draft of this post. I chose the problem, the track and the scope myself. I scoped the assumptions for the battery physics and the market design (two settlements, price taker, 15-minute real-time clearing) and set the leakage requirements. I approved every API budget, chose to run the two additional learning experiments to see whether agents would show learning behavior, and interpreted the experiment results.

The main benefit was speed. A complete simulator, harness and test suite existed within the first day, which left time for the two follow-up studies.

The AI also misled me in several places. Its first learning experiment ran for only one week, which could not test what I wanted to know, whether agents learn over a longer period; I caught this and had it set up the 12-week notebook-memory experiment instead. It paraphrased an agent's notebook on the poster as if quoting it, which I caught on review and replaced with the exact words. A README draft gave the wrong API cost for an experiment ($2 instead of $16), which I caught by checking every cost against the spend log. A hand-compiled data file sat in a gitignored folder, so a fresh clone could not reproduce part of the analysis; rerunning every figure script in a fresh clone exposed it. Its first figures were also unreadable in grayscale, which I found by rendering them in grayscale.

All reported runs used $106.68 of course API credit. The full log is in [`AI_USE_LOG.md`](https://github.com/samchung920/gridbid/blob/main/AI_USE_LOG.md).

## Takeaways

The clearest lesson is to give the LLM the optimizer rather than ask it to replace the optimizer: with the tool, a cheap model ties the optimizer for under 1¢ a day. A bigger model was not a better agent, because what mattered was deferring to the tool. Hindsight lessons backfired, making agents cautious in both the one-week and the 12-week test. And beating the optimizer seems to need new information rather than more reasoning. The natural next step is an LLM that supervises the optimizer and reads what it can't, such as outage and congestion reports.
