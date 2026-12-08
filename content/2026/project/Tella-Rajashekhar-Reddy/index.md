---
title: "Same Model, Different Endpoint: When Should Long-Running Agents Switch?"
date: 2026-12-08
authors: ["Tella Rajashekhar Reddy"]
summary: "Mid-session endpoint switching preserves coding-agent accuracy within 5 points in both directions, but pays off only in long sessions where prices move; there, TollGate cuts spend by 8.2% overall (17.3% on the four models with the most room)."
tags: ["routing", "caching", "agents", "inference-cost"]
draft: false
toc: true
---

Open-weight models are served by many providers whose prices shift over time, suggesting that coding agents could cut inference bills by switching endpoints mid-session. However, because agents resend their full history on every call, moving to a new endpoint loses the prompt cache and triggers a one-time re-read penalty (the toll). On SWE-bench Verified with Qwen3.6-35B-A3B, held-out experiments show that mid-session switching preserves accuracy within 5 percentage points in both directions, yet saves almost nothing (0.21%) in short, 4-minute sessions where prices rarely move and run-length noise dwarfs the toll. Replaying 539 real long-horizon sessions (8 hours to 7 days) against 7 weeks of OpenRouter price histories reveals a different picture: hindsight-optimal switching saves up to 31%, while naive per-call switching increases DeepSeek costs by 62% due to repeated cache tolls. To navigate this tradeoff online, I introduce **TollGate**, a cache-aware router that sizes its look-ahead window to the session's pace, tracks persistent price gaps, and waits for natural cold calls when payback is unlikely. On held-out developers and test weeks across 7 models, TollGate lowers spend by 8.2% compared to keeping the cheapest starting endpoint (17.3% on the four models with the most room to save) while averaging 1.7 moves per replayed session, closing 31.9% of the gap between a cache-aware greedy baseline and the hindsight optimum.

<!--more-->

This post walks through the full arc: the accuracy and short-session study I first proposed, why short tasks save nothing, the long-session setting where switching pays off, and the design and evaluation of TollGate.

## The question

An open-weight model is sold by many providers at once. An **endpoint** is one provider's deployment of the model, with its own price, precision and serving setup. On OpenRouter, 30 endpoints of DeepSeek-v4.1-flash were listed throughout one week in October 2026. Their prices move. In that week, the cheapest of the 30 changed 13 times, and on average over the week the most expensive endpoint cost 5× the cheapest (Figure 1).

![A step chart over one week. The cheapest endpoint moves between baidu, deepinfra, morph and open-inference 13 times. Baidu is cheapest 49% of the time, deepinfra 30%, morph 14%, open-inference 7%, and the other 26 endpoints never.](prices.svg)

*Figure 1. Which of the 30 DeepSeek-v4.1-flash endpoints listed all week on OpenRouter was cheapest at each 5-minute poll (October 23 to 30, 2026). The right column shows the share of the week each endpoint was cheapest. Prices come from the course's OpenRouter price tracker, combined into one rate using a typical coding-agent share of input, cached input and output tokens (measured from the under-8-hour sessions in Part 2's dataset).*

So why not move an agent to whichever endpoint is cheapest right now? Because of the prompt cache. An agent sends its whole history again on every call. Providers keep the last prompt for a while and bill the repeated part at a discount (for Qwen3.6-35B-A3B, for example, 0.025 USD per million cached tokens instead of 0.10 uncached). In the long sessions I replay in Part 2, 96% of input tokens are cached. A move to another endpoint loses that cache, so the first call there pays full price for the whole history. I call that one-time extra cost the **toll**:

$$\text{toll} = \text{cached tokens} \times (\text{full input price} - \text{cached input price})$$


A move pays off only if the savings from the cheaper price, summed over the remaining calls, beat the toll.

### Why it matters now

Agent sessions are getting longer. Anthropic reports that the longest Claude Code turns (99.9th percentile) grew from under 25 to over 45 minutes in about three months [12]. Cursor reports that agents in its preview commonly ran for more than a day [13]. In this class, the number of agent turns lasting 30 minutes or more grew from 41 in assignment 1 to 182 in assignment 2 and 514 in assignment 3 [14]. Longer sessions cross more price changes, giving more chances to save, but they also carry bigger caches that raise the toll.

### Closest work and the gap

- **Auto Exacto** ranks OpenRouter providers by tool-call reliability, speed and benchmark results [1]. It does not account for the cache a session builds.
- **FACET** certifies task-specific provider quality before moving traffic to a cheaper endpoint [2].
- **Session-Aware Agentic Routing (SAAR)** accounts for session continuity, cache loss and expected remaining turns [3]. Its report uses synthetic traces, live serving checks and a small task evaluation with simulated tool outputs.
- **Whose Turn Is It?** studies stateful spreadsheet agents and analyzes when a switch breaks even [4].

**Gap, as proposed:** No published work tests whether a mid-session handoff between endpoints of the same model keeps a real coding agent's accuracy, or whether predicted savings hold up once the switch changes what the agent does next.

**Gap, as found along the way:** No published work measures when switching pays off in real long sessions under real price histories, or how close it comes to the best switching possible in hindsight.

## Part 1: Is a switch safe, and does it save money?

### Setup

- **Model and agent:** Qwen3.6-35B-A3B [5] served with vLLM [6] on two A100 GPUs, driven by mini-swe-agent 2.4.6 [7] with a 100-step limit. I test on SWE-bench Verified tasks [8, 9], scored by the official harness.
- **Endpoints:** three precisions of the same model run on those GPUs: BF16, FP8 and NVFP4. Using real OpenRouter listings for this model (USD per million input / cached input / output tokens), I priced NVFP4 at 0.05 / 0.025 / 0.70 and BF16 at 0.10 / 0.025 / 0.90 (from Parasail's FP8 listing, since no provider lists BF16).
- **Admission test:** Before the main study, each endpoint ran 150 fresh tasks 5 times (2,250 sessions). An endpoint qualifies if the result rules out more than a 5-point accuracy drop compared to BF16 (one-sided 97.5% lower bound above −5 points).

| | BF16 | FP8 | NVFP4 |
|---|---|---|---|
| Resolved rate (147 tasks) | 63.4% | 62.7% | 65.1% |
| Gap to BF16 (points) | | −0.75 | +1.68 |
| One-sided 97.5% lower bound | | −4.05 | −1.63 |
| Qualifies | reference | yes | yes |

Each endpoint is fine on its own. The question is what happens when a session moves between them.

### Design

I ran three experiments:

1. **What does losing the cache cost?** I saved agent runs halfway (creating forks), then finished each fork three ways: stay on the same endpoint with its cache intact (warm), stay on the same endpoint with its cache cleared (cold), or switch to the other endpoint (also cold). Each branch ran twice.
2. **Can the cost of a switch be predicted?** Before the held-out runs, I froze a predictor that estimates the cost of finishing a session on the other endpoint, toll included. I scored it once on 12 held-out forks (72 continuations).
3. **Do full-session switches keep accuracy and save money?** I compared four policies on held-out tasks:
   - **always BF16**, the full-precision reference (baseline 1);
   - **SAAR**, the published router, reproduced with its released code (vllm-sr v0.3.0) in front of both endpoints (baseline 2). With its default settings, price had no effect, so I used the cost weight from the repository's example configuration;
   - **always NVFP4**, the best fixed endpoint on development data;
   - **switch33**, which starts on NVFP4 and is forced to move to BF16 at call 34, so that every session tests a switch.

**Metrics.** Resolved rate (the share of tasks whose patch passes the official tests) and cost per solved task (total spend across all attempts divided by the number solved). For the predictor: mean absolute error and how often it gets the direction (whether switching is cheaper or more expensive than staying) wrong.

**Protocol.** Settings, seeds, prices and the analysis were frozen before each run. Every session started with an empty cache (using its own cache salt so runs could not share a cache). Policies ran in rotated blocks. Confidence intervals come from a bootstrap over tasks (10,000 resamples). After every phase, an independent check verified the results, such as rebuilding the numbers from the raw files.

**Hypotheses.** H1: switching keeps the resolved rate no more than 5 points below always BF16. H2: switching lowers cost per solved task compared to the best fixed endpoint.

### Results

**H1 holds: a switch costs less than 5 points of accuracy.** On 40 tasks, the result was inconclusive (−1.7 points, 95% interval −10.0 to +6.7). So I added 80 more tasks and then 3 more runs per task, adjusting the confidence bar to account for checking the data three times. The final check covers 120 held-out tasks × 6 runs × 2 policies = 1,440 sessions:

| policy | solved | cost per solved task |
|---|---|---|
| always BF16 | 388 of 720 (53.9%) | 9.90¢ |
| switch33 | 398 of 720 (55.3%) | 9.39¢ |

The gap is +1.4 points (95% interval −1.9 to +4.7). Adjusted for three checks, the one-sided 99.17% lower bound is −2.6, above −5, so H1 holds. Still, a small drop (around 2 points) is not ruled out.

**Switching the other way (BF16 to NVFP4) also holds up.** In a follow-up test under a frozen protocol (the same 120 held-out tasks × 3 runs × 2 policies = 720 sessions), moving from BF16 to NVFP4 at call 34 solved 55.3% vs. 53.1% for always BF16 (+2.2 points; one-sided 98.75% lower bound −3.3, above −5) at 0.93 of the bill (95% interval 0.90 to 0.97). The agent behaved normally right after the move, with no extra format errors or repeated commands. The cost saving is small because 9 of every 10 input tokens here are cached (which costs the same on both endpoints), and the move rebuilds the cache once.

**H2 is not supported: switching did not lower cost per solved task.** On the first 40 tasks × 3 runs:

| policy | solved of 120 | cost per solved task (95% interval) |
|---|---|---|
| always BF16 | 72 | 8.33¢ (6.41 to 11.23) |
| always NVFP4 | 75 | 7.32¢ (5.57 to 9.98) |
| SAAR | 67 | 7.93¢ (6.03 to 10.90) |
| switch33 | 70 | 8.38¢ (6.38 to 11.46) |

SAAR never switched. It sent all 8,253 of its calls to NVFP4 (in my check runs, its tool-loop continuity rule locked every call after the first to the starting endpoint). So the H2 test ends up comparing NVFP4 with itself: SAAR's cost per solved task is 1.08× always NVFP4 (95% interval 0.92 to 1.28), and the difference in solved tasks is consistent with chance. With fixed prices and one endpoint always cheaper, the best plan is simply to start and stay on that endpoint.

**The switch cost cannot be predicted for a single session.** On held-out forks, the frozen predictor's mean absolute error was 0.0064 USD (95% interval 0.0041 to 0.0089), and it got the direction (cheaper vs. more expensive) wrong 20 times in 48 (42%). Under one of the two price schedules I scored, simply predicting "switching costs the same as staying" beat the predictor (0.00639 USD vs. 0.00664 USD). The cause is run-to-run noise: runs from the same saved fork still differ in length by several calls, and that length difference explains 86% of the error. Meanwhile, the cache toll itself is tiny (about one call's worth: 0.0013 USD per session, or 2.6% of switch33's spend), so it gets buried under that noise.

**On real prices, switching these sessions saves almost nothing.** I replayed the saved sessions against the real price history of this model. SWE-bench sessions last a median of about 4 minutes, too short to see a price change. (For comparison, in an earlier replay on another model's prices, the cheapest endpoint stayed cheapest for a median of 25 minutes.) The cheapest endpoint changed during only 1.3% of sessions, and cache-aware switching saved 0.21% compared to picking at the start (even with perfect hindsight, the best possible saving was 0.26%).

**Lesson of Part 1:** a switch is safe, but in short sessions it barely saves anything. The choice that matters is the endpoint you start on. That pushed me to ask where switching could matter: long sessions.

## Part 2: Where the money is: long sessions with moving prices

### Workload and method

- **Sessions:** 539 real Claude Code and Codex sessions lasting 8 hours to 7 days (median 23 hours, median 212 calls) from the public TraceLab dataset [11], with each call's timestamp and token counts.
- **Prices:** the course's OpenRouter price tracker [10], polled every 5 minutes, over 7 weeks (October 2 to November 20, 2026) across several models. For each week, I kept only the endpoints listed for the entire week.
- **Replay:** I kept each session's calls as recorded, started it at every hour of the week (so sessions crossed different price movements), and billed each call on the endpoint a policy picked. Staying billed the repeated prefix at the cached price; moving billed it at the full input price of the new endpoint.

Because this is a billing replay, it cannot show whether a different endpoint would change what the agent does. Part 1 provides the evidence that switching between endpoints of the same model does not hurt accuracy.

### Result

![Grouped bars by session length. The best possible saving from switching is about 0% for 4-minute SWE-bench sessions (Qwen3.8-27B prices). For DeepSeek-v4.1-flash it is 12% for 9-hour, 22% for 1-day and 31% for 5-day sessions. For the median of four other models it is 2%, 3% and 4%.](session-length.svg)

*Figure 2. Best possible saving from switching (best switching in hindsight compared to the best single endpoint in hindsight), by session length. Each length group is labeled by its median. The 4-minute point uses my SWE-bench sessions under real prices for another model (Qwen3.8-27B). "4 other models" are glm-5.3, gpt-oss-120b, kimi-k3 and glm-5.2.*

- **Longer sessions leave more room.** The potential saving grows from about 0% in 4-minute SWE-bench sessions (Qwen3.8-27B prices) to 31% in 5-day sessions on DeepSeek-v4.1-flash. For the other models it is smaller (median 2% to 4%).
- **Naive switching loses money.** Moving before every call to whichever endpoint looks cheapest if the cache were already warm (ignoring the toll) costs 62% more than the best fixed endpoint in hindsight for DeepSeek (median week). It flips between an endpoint with cheap cached reads and one with cheap new input: 77% to 98% of its moves go straight back, and each move pays the toll.
- **Never moving also loses.** Picking whichever endpoint is cheapest at the start and keeping it costs 2% to 27% more than the best fixed endpoint in hindsight (median week, by model), because prices shift later.

So there is real money in the middle, between "never move" and "move on every price change". That is the router's job.

## Part 3: TollGate

TollGate is an online router: at each call, it decides whether to stay on the current endpoint or move. It may use only what is known at that moment: current and past prices, this session's own past calls (times, token counts, cache hits), and the current call's input size. It may not use future prices, future calls or the current call's output length.

![Three endpoint lanes over time. A dark path, cheapest every call, moves 5 times and pays a cache toll at each move, shown as red dollar marks. A green line, TollGate, stays on endpoint A and moves once, at a cold call when the cache has already expired, so it pays no extra toll.](tollgate.svg)

*Figure 3. An illustrative session (not measured). Moving to the cheapest endpoint at every price change pays a toll each time. TollGate moves once, at a cold call, when there is no cache left to lose.*

**At every call, TollGate:**

1. **Looks ahead R calls:** at least the calls of the next 2 hours at the session's current pace.
2. **Scores each other endpoint:** gain = saving over R calls − toll + ½ × saving the endpoint has already shown since it became cheaper. The last term is evidence that a price gap lasts; it resets after a move.
3. **Moves** to the best endpoint if its gain is above zero,
4. **unless** a cold call (one where under half the prompt would be cached, for example after a long pause) is expected before the toll pays back. Then it waits and moves at that cold call instead.

For the first call, TollGate picks the endpoint that is cheapest for the average token mix of the dataset's short sessions (under 8 hours). As the session runs, it updates that token mix and the expected time to the next cold call from the session's own history, starting from those averages and a prior of one cold call in 50.

The break-even test itself is not new [4]. What I add is setting the look-ahead window from the session's own pace, the evidence term, the wait-for-a-cold-call rule, and above all the evaluation on real long sessions and real prices. In the code, TollGate is the class `Payback2` in `scripts/router_pol_payback.py`.

## Evaluating TollGate

**Policies compared** (all replayed on the same sessions and prices):

- **P1, cheapest at start, kept:** what a user does today. This is the default baseline, and all savings are measured against it.
- **P3, cheapest every call:** moves to the cheapest endpoint before every call, ignoring the cache.
- **P4, cache-aware greedy:** my earlier rule from Part 1's replay. It moves only when the saving it predicts over the session's expected remaining calls (a cautious 25th-percentile estimate) covers the toll. It is my strongest baseline. (SAAR is a live router and is not part of this replay; in Part 1, it never switched.)
- **DP, best switching in hindsight:** an upper bound, not a usable policy, because it knows every future price and call.

**Split.** Sessions are split by developer (a hash of TraceLab's user pseudonym): 20 developers for design, 22 held out (344 sessions). Weeks are split too: design weeks October 2 to 29, test weeks October 30 to November 19 (for the two Qwen models, the only test week is November 10 to 17). I never touched a test developer or a test week during design. TollGate's settings were frozen (recorded by file hash) before running once on the test split.

**Pre-set bar.** Across all 7 models pooled, TollGate had to close at least 30% of the gap between P4 and DP, and on every single model its bill had to stay within 0.5% of the best baseline (P1, P3 or P4).

### Held-out results

Percentage saved against P1 (cheapest at start, kept) across test developers and test weeks (higher is better; negative means more expensive than P1):

| model | P3 | P4 | TollGate | DP (bound) |
|---|---|---|---|---|
| deepseek-v4.1-flash | −35.0% | 33.6% | **36.2%** | 39.6% |
| Qwen3.6-35B-A3B | 26.1% | 26.2% | **26.3%** | 26.3% |
| Qwen3.8-27B | 10.2% | 21.5% | **22.4%** | 24.0% |
| glm-5.3 | 12.1% | 13.5% | **14.1%** | 14.8% |
| kimi-k3 | 3.1% | 4.3% | **4.3%** | 4.4% |
| glm-5.2 | −1.0% | 0.5% | **2.3%** | 8.9% |
| gpt-oss-120b | −10.7% | −0.1% | **1.7%** | 3.9% |
| **pooled, all 7 models** | 3.9% | 7.7% | **8.2%** | 9.3% |
| pooled, the first 4 models (chosen after the results) | 8.9% | 16.5% | **17.3%** | 18.2% |

- **TollGate passes the bar, narrowly.** It saves 8.2% overall and closes 31.9% of the P4-to-DP gap across all 7 models (the bar was 30%), and no model's bill exceeds the 0.5% limit. However, the 95% interval over the 22 held-out developers is 23% to 48%, so the pass rests on the point estimate.
- **Read 8.2% as the unbiased result, not 17.3%.** The headline 17.3% covers only the 4 models with the most room to save against P1. Because I chose that 4-model view after seeing the results, 8.2% across all 7 models is the unbiased figure.
- **P4 is close, but TollGate's edge is real.** My simpler rule P4 already gets 7.7% of the 8.2%. TollGate's extra 0.53 points has a 95% interval of 0.34 to 1.00 (from a bootstrap over the 22 held-out developers; it covers developer variation, not price weeks), and TollGate beats P4 for 21 of 22 developers. The edge sits on models whose prices move (DeepSeek +2.6 points, glm-5.2 +1.8, gpt-oss +1.7) and is near zero on kimi-k3 and Qwen3.6.
- **Most of the saving comes from escaping a bad first choice.** Compared to the best single endpoint chosen in hindsight, TollGate saves 1.4% and perfect switching saves 2.6% (pooled over all 7 models). Switching wins big mainly when the single best endpoint is not knowable at the start.
- **It moves rarely.** TollGate makes 1.7 moves per replayed session (meaning one session started at a given hour) across all 7 models, compared to 28.9 for P3 and 2.2 for P4.

### Real-time test

The replay above uses recorded prices. I also ran TollGate in real time for 46 hours (November 26 to 28) on 24 test sessions × 7 models, routing from live price snapshots that can be minutes old (a live billing test, with no real money spent).

- **Live snapshots barely changed decisions.** Choices made from live snapshots came within 0.07% in cost of choices re-run on recorded prices.
- **Pooled cost passed the check, with two small per-model misses.** Across all 7 models pooled, TollGate billed 0.03% below the best baseline (P1, P3 or P4). On two individual models, glm-5.2 and Qwen3.6, it billed 0.57% and 0.62% above the best baseline (slightly over the 0.5% per-model limit used offline).
- **Overall savings were small, skewed by one odd listing.** TollGate saved 1.7% against P1 (P4: 1.6%, DP: 5.7%), closing only 2.4% of the P4-to-DP gap. Most of the potential saving in that window came from a single glm-5.2 listing whose cache-read price was 19× its input price (likely a listing error). With that price capped, TollGate closed 11.1% of the P4-to-DP gap (90% interval −4% to 23%), close to the 14.6% predicted by its offline results for this model mix.

## Conclusion

Taken together, these three parts give a simple answer to when an agent should switch endpoints. First, mid-session switching is safe for accuracy (both switch directions held up on held-out coding tasks), but it is pointless on short tasks because sessions finish before prices move enough to repay the cache toll. Switching pays off only in long sessions that cross real price changes, and only when the router accounts for the cache it loses. By sizing its look-ahead window to the session's pace and waiting for cold calls when possible, TollGate saves 8.2% overall compared to keeping the cheapest starting endpoint (17.3% on the four models with the most room to save) while averaging just 1.7 moves per replayed session.

## Limitations and threats to validity

- **Accuracy is measured only on local GPUs.** Both switch directions passed on held-out tasks (both tested in Part 1), but for one model, one serving stack and a change of precision only. Moving between real providers also changes the serving software and hardware, which I did not test. The long-session results in Parts 2 and 3 are billing replays that assume the endpoints are interchangeable.
- **List prices and assumed cache behavior.** The replays use listed prices and a simplified cache rule (staying reads the repeated prefix at the cached price, moving loses it). I did not observe real provider bills or live cache behavior.
- **One dataset, few heavy users.** The long-session replay uses 42 developers from one public dataset, and a few heavy users carry most of the bill. In the held-out router test, a single developer accounts for 46% of the bill, so the 22 developers carry roughly the statistical weight of 4 equal ones, making the confidence intervals in "Evaluating TollGate" likely too narrow. Every reported saving holds only for this mix of developers.

## Goals: what I reached and what changed

- **75% goal (reached):** a reproducible setup for branching saved agent workspaces, fixed-endpoint baselines and paired continuation measurements.
- **100% goal (reached):** held-out switching accuracy (H1 holds), held-out cost (H2 not supported), a reproduced SAAR comparison, and predicted-against-actual cost for the frozen predictor.
- **125% goal (reached):** the proposal asked for a correction to the switching-cost model if the study found a repeatable prediction error. However, there was no repeatable bias to fix: the error's direction flipped between development and held-out forks, driven by run-length noise, so I stopped a correction attempt before its held-out test (one candidate was inconclusive on development forks). Instead, I built and tested TollGate, a router for the long-session setting where switching actually pays off.

**What changed since the proposal.** The proposal studied short SWE-bench sessions at fixed prices. Finding that switching is safe but saves almost nothing there shifted the project to long real sessions under real price histories and a new online router (TollGate).

## Code and data

- Repository: [Link](https://github.com/mr-rajashekhar/CS_2680/tree/main/same-model-different-endpoint/)
- Hardware and software: two NVIDIA A100 GPUs, vLLM, mini-swe-agent 2.4.6, SWE-bench harness 5.0.2.

## AI use

- **Tools.** Claude Code, OpenAI Codex, Gemini Antigravity.
- **What I did myself.** I chose the question and claims, designed the experiments, wrote the proposal and experiment scripts, and set the protocol and pass bars before each test.
- **What was delegated.** I delegated run monitoring to Claude Code, then checked the outputs and ran an independent checker after each phase.
- **Where it helped.** Independent checks caught real bugs before they affected results: two analysis errors in the first endpoint comparison, a policy taking its first choice from another policy in the price replay, and a false claim that a price had never changed when it had changed four times.
- **Where it misled.**
  - A summary billing replay (from omitted harness experiments) was 5% to 7% too favorable, caught by an independent checker before reading held-out developers.
  - It briefly presented "averaging several stay runs lowers prediction error" as evidence for a better predictor (which is mathematically guaranteed and proves nothing), before catching and dropping the claim itself 13 minutes later.
- **What it cost.**
  - **AI usage:** about 9.8M output tokens and 1.1B cached input tokens in Claude Code (subagents included).
  - **API & GPUs:** zero paid API calls (every model ran on the lab's two A100 GPUs, with prices from the course tracker [10]). Accuracy tests took 97 A100-hours, plus about 32 hours for additional harness runs omitted from this post.

## References

1. OpenRouter. Auto Exacto: automatic tool-calling provider optimization. https://openrouter.ai/docs/guides/routing/auto-exacto
2. L. He et al. You Cannot Pick a Provider From the Price List: Market-Aware Routing for Open-Weight LLM Inference. arXiv:2609.37902, 2026.
3. X. Liu et al. Session-Aware Agentic Routing: Continuity-Aware Model Selection for Long-Horizon LLM Agents. https://vllm-project.github.io/2026/06/02/session-aware-agentic-routing.html, 2026. Code: https://github.com/vllm-project/semantic-router
4. A. Parashar et al. Whose Turn Is It? Context-Guided Model Routing for Stateful Agents. arXiv:2610.19292, 2026.
5. Qwen Team. Qwen3.6-35B-A3B. https://huggingface.co/Qwen/Qwen3.6-35B-A3B
6. W. Kwon et al. Efficient Memory Management for Large Language Model Serving with PagedAttention. SOSP 2023. https://github.com/vllm-project/vllm
7. SWE-agent team. mini-swe-agent. https://github.com/SWE-agent/mini-swe-agent
8. C. E. Jimenez et al. SWE-bench: Can Language Models Resolve Real-World GitHub Issues? ICLR 2024. https://www.swebench.com
9. OpenAI. Introducing SWE-bench Verified. https://openai.com/index/introducing-swe-bench-verified/
10. CS 2680. OpenRouter provider price history. https://openrouter-price.agentic-system.org
11. TraceLab v0.0.2. https://github.com/uw-syfi/TraceLab (CC BY 4.0)
12. Anthropic. Measuring AI agent autonomy in practice. https://www.anthropic.com/research/measuring-agent-autonomy, 2026.
13. Cursor. Expanding our long-running agents research preview. https://cursor.com/blog/long-running-agents, 2026.
14. CS 2680. Feedback for your assignments (lecture slides, slide 45). https://cs2680.com/slides/feedback_assignment.pdf
