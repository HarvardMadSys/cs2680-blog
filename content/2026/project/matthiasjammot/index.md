---
title: "Forkpoint: Where Did the Failing Run Fork Off?"
date: 2026-12-08
authors: ["Matthias Jammot"]
summary: "I built a tool that compares a failing agent run with a passing one to find the step where it went wrong. It did as well as Claude Opus 5.5 at no model cost, but a trivial guess, always the last three steps, beat both, 7 of 12 pairs against 4 and 3."
tags: ["evaluation", "observability", "agent-design", "testing"]
draft: false
cover: "cover.webp"
coverAlt: "Illustration of two agent runs as the strands of a DNA double helix. Shared actions join the strands like base pairs until the fork point, where the passing and the failing run separate. Below, two DNA sequences and two agent runs are aligned in the same way, with matches, a gap, and mismatches."
coverCaption: "An agent run is a sequence of actions, much like DNA is a sequence of bases. Forkpoint aligns two runs the way biologists align two sequences, then looks for where they split. Illustration, not real data."
---

The same coding agent can solve a task in one run and fail it in the next. Forkpoint is a command-line tool that lines up the two runs and names the three steps where the failing one most likely went wrong. I expected the right step to be among those three for at least 70% of pairs, 15 points above Claude Opus 5.5. On 12 held-out pairs it was there for 33%, against 25% for Opus, a difference of one pair, and it needs no model calls while Opus costs about <span>$</span>1.30 per pair. On the file that caused the failure, which the tests can check, both got 5 of 7. The 70% didn't happen, and always answering "the last three steps" got 7 of 12 (58%), more than any method. This post explains why, and part of the answer is in how I placed the labels.

<!--more-->

## The pass rate doesn't say where a run went wrong

In Assignment 3, my four complete local runs solved between 2 and 4 of the same five tasks, and not always the same ones. To find out why a run failed, I opened its trace next to one that passed, compared the patches, and looked for the point where they split. The failing runs I test on below have 15 to 114 tool calls, with a median of 73, so that's a lot of reading.

Existing tools help with the reading but not with the search. According to their documentation, [LangSmith](https://changelog.langchain.com/announcements/ann_FBOm2j6Nxl4Rv) shows two traces side by side, [Langfuse](https://langfuse.com/docs/evaluation/experiments/compare-experiments) compares experiments item by item, and [Docent](https://docs.transluce.org/) searches and summarizes transcripts with a language model. I planned to run all three on my own traces and didn't get to it. In research, [Who&When](https://arxiv.org/abs/2505.00212) finds that models are poor at locating the decisive error in a failed run, especially in long logs, and the best model in [TRAIL](https://arxiv.org/abs/2505.08638) reaches about 11% joint accuracy. Both use the failing trace alone.

So the question was whether a passing run of the same task is the missing signal. [Delta debugging](https://doi.org/10.1109/32.988498) does this for programs, by narrowing the difference between an input that works and one that doesn't.

## Line up the two runs, then rank where they split

Forkpoint is plain Python with no dependencies. It reduces each tool call to a tool, a target, a category, and an outcome, so `go test ./lib/benchmark` becomes a test command on that package that succeeded or failed. That turns a run into a sequence, like a strand of DNA with actions instead of bases. Forkpoint aligns the two sequences with [Needleman-Wunsch](https://doi.org/10.1016/0022-2836(70)90057-4), an algorithm written in 1970 to compare proteins and also used for DNA. It pairs up the steps that match and leaves gaps where one run did something the other didn't.

Four signals propose candidate steps: edits to files where the final patches differ, the same action with a different outcome, long stretches with no counterpart, and events like running out of turns or exploring again after a hand-off. Each signal has a weight, and the top three steps are reported with a one-line reason. Figure 1 shows the idea, and Figure 2 shows part of the real output.

![Diagram of how Forkpoint works. A passing and a failing run are aligned step by step, the divergences are scored, and the top 3 steps are reported. Below, the two runs side by side: early steps match, then the same go test command passes in one and fails in the other, followed by steps with no counterpart.](how_it_works.webp "Figure 1. How Forkpoint works, on a made-up pair.")

![Two columns of tool calls, the passing run on the left and the failing run on the right. Step 24 of the failing run is marked as candidate 1 because steps 24 to 33 have no counterpart.](example_output.webp "Figure 2. Forkpoint's side-by-side view for one held-out pair. Candidate 1, step 24, creates linear.go and starts a ten-step stretch with no counterpart in the passing run. I labelled step 43, which candidate 3 (step 44) found, but the file swap shows that linear.go caused the failure.")

## Two ground truths, one of them not mine

I tuned the weights on 17 pairs from my Assignment 3 runs (7 failing runs) and fixed them. Then I tested on 12 random pairs from Assignment 4, one per task, where the agent ran on a different model, a self-hosted Qwen3.6-35B-A3B.

The first ground truth is my own label. For each failing run I marked the earliest step after which it doesn't recover and which explains the different outcome. I did this by hand, with a 10-minute limit that I overran once, and without seeing any tool or model output. An answer within two steps of the label counts as correct.

The second doesn't depend on my judgment. For every file where the two patches differ, I put the passing version into the failing patch and ran the hidden tests again. If they pass, that file caused the failure. One file was enough in 7 of the 12 pairs.

The baselines are diagnosis by hand, which I timed before seeing any Forkpoint output, and Claude with the same patches, test results, and labelling rules I had. Opus 5.5 got the failing run alone, both runs, or a condensed input with only the windows where Forkpoint sees the runs diverge. Fable 5.2 and Haiku 5.5 got the last two. Each setup ran three times per held-out pair, and I report the first run unless noted. I also swapped the alignment for a plain line diff to see if it matters.

## Level with Opus, at no model cost

In Figure 3, all methods are within two pairs of each other. Forkpoint finds the step in 4 of 12 pairs and Opus with both traces in 3, or 31% averaged over its three runs. A plain line diff finds it as often as the alignment does, and Forkpoint's first answer alone is right in only 1 of 12, the same as Opus's. The guess of always answering the last three steps, which I added after seeing the labels, gets 7 of 12.

![Bar chart of top-3 step accuracy on 12 held-out pairs with 95% intervals and cost per pair. Always answering the last three steps is at 58%, both Forkpoint variants are at 33% for 0 dollars, and the Claude models are between 17% and 25% for 0.003 to 1.34 dollars. All intervals overlap.](top3_by_method.svg "Figure 3. How often the labelled step is among the three answers, 12 held-out pairs. Condensed means the model saw only Forkpoint's windows. The light grey bar is Forkpoint before tuning, and the dark grey bar is the last-three guess, added after the results.")

The passing run didn't help Opus either. It found 3 of 12 steps with the failing run alone and 3 of 12 with both, and on the Assignment 3 pairs it did slightly worse with both (18% vs 24%, one run each). That is the most direct test of my starting idea, and on these pairs it doesn't support it.

Figure 4 asks for the causal file instead, on the 7 pairs that have one. Forkpoint names it in 5 of 7, the same as Opus and Fable, the line diff in 4, and Haiku on the condensed input in 6. Every method does better here than on the step, partly because it is an easier question. In 4 of these 7 pairs the patches differ in only one file, so any answer that names a changed file gets them right. On the other 3, Forkpoint and every Claude model named the causal file in 2 and the line diff in 1. Two of those 3 pairs differ in only two or three files, though, so just listing the differing files would also get at least 2 of 3. The top 3 can't show that any method beats the trivial answer here. The first answer does a little better. Every method except the line diff names the causal file first in 2 of the 3 pairs, where picking a differing file at random would get about 1, but 3 pairs is very few.

![Bar chart of how often the causal file is in the top 3, on 7 pairs with 95% intervals. Haiku 5.5 on the condensed input is at 86%, the line diff at 57%, and every other method including Forkpoint at 71%.](file_top3.svg "Figure 4. How often the file that caused the failure is among the three answers, 7 held-out pairs. Same methods and colors as Figure 3.")

The gap also says something about my labels. On these 7 pairs, Forkpoint missed my label 4 times but still named the causal file in 3 of them, and Opus with both runs missed it 5 times and named the file in all 5. Figure 2 is one case. I labelled step 43, where the failing run rewrites benchmark.go, but the swap points to linear.go, which it created at step 24, Forkpoint's first candidate. When a run drifts over many steps, picking the single step where it went wrong is a judgment call, and another person could have picked a different one. I checked this after seeing the results. The noise isn't neutral either. My rules put an out-of-budget failure at the last step, which favors methods that guess late, like the last-three guess, over Forkpoint, which ranks edits to a file that only one patch touches above running out of budget. So the labels may favor some methods over others, and the file swap is the fairer comparison.

What did work is using Forkpoint to shrink the input. The windows cut the prompt about nine times, and Haiku on the windows found as many steps as Opus on both full traces, for <span>$</span>0.003 instead of <span>$</span>1.30. The shorter prompt alone takes Opus from <span>$</span>1.30 to <span>$</span>0.14 per pair, about nine times cheaper, and the switch to Haiku does the rest, from <span>$</span>0.14 to <span>$</span>0.003. Opus on the windows found 2 of 12.

## By hand was already fast

My proposal estimated twenty minutes to diagnose a pair by hand. The median was 4.1 minutes on the 7 Assignment 3 runs and 1.8 minutes on the 12 held-out ones, so there was much less time to save than I thought.

I then timed myself on 12 other pairs from the same held-out draw, after all the labelling and different from every labelled pair, four by hand, four with Opus's answer, and four with Forkpoint's output, in random order. My proposal expected Forkpoint to be three times faster than by hand. Neither aid clearly saved time. The median was 63 seconds by hand, 59 with Opus, and 75 with Forkpoint.

By then I knew that most labels sit near the end of a run, and 10 of my 12 answers were in the last five steps, so that habit may have mattered more than the aid. This is also one person with four pairs per condition, and it measures time, not whether the answer was right. I didn't score the timed answers or use them as labels.

## Most labels sit at the end of the run

After the main test I labelled 12 new pairs, not the ones I timed, for a reason I get to below. In 13 of the 24 failing runs, the label is in the last five steps.

I labelled 9 of the 24 runs as out of budget. Those agents ran out of turns or time instead of making one bad move, and my rules put that failure at the last step unless a single detour used up the budget. Another 8 ended with an incomplete fix, which is labelled at the last edit and so tends to be late too. That's why "the last three steps" gets 13 of 24, while Forkpoint and Opus with both runs get 7 each. I only added that guess as a baseline after seeing the labels.

Forkpoint was looking elsewhere. It ranks edits to a file that only one patch touches above running out of budget, and it drops the budget signal when the passing run also hit its limit, which happened in 7 of the 12 held-out pairs. The two runs also have less in common than I assumed, and they don't fork as cleanly as the helix at the top. In the median failing run, only 47% of the steps had a counterpart, and when half the run is unmatched, the first difference is a weak clue.

The tuning had warned me. The weights got 53% on the pairs they were fitted to, but 35% when I left out one failing run at a time, which is close to the 33% I measured.

## The fix only worked on the pairs I picked it on

With the held-out results in front of me, the repair looked obvious. I kept the budget signal in all cases and added up the scores when several signals point to the same step. On the same 12 pairs, that raised the top-3 rate from 33% to 58%.

But I had chosen the change by looking at those pairs, so I labelled 12 new ones before running it on them. There, the old and new versions both got 3 of 12, and the line diff and Opus with both runs got 4 of 12. Without the new pairs, 58% would have looked like a real improvement. The results in this post are for the original version.

## Limitations

I built the tool and wrote all the labels, so I couldn't measure agreement with a second person, and as Figure 2 shows, some labels are probably wrong. The labelling guide was also written with the same AI assistant that wrote the ranking rules, so the two may share assumptions. I corrected the label of my first Assignment 3 run after seeing that Forkpoint had missed it, which affects the tuning but not the held-out labels.

With 12 pairs, only very large differences would show. The 12 extra pairs are less clean, since I had already seen the main results, and half were chosen because the agent stopped on its own. I drew 21, excluded 2 with an empty failing trace, and ran out of time for the other 7.

All runs come from my own harness on SWE-bench Pro, the traces don't include the model's text, and all the model baselines are from Anthropic. The costs are list prices without cache discounts, so they are upper bounds.

## What changed since the proposal

I reached the 75% goal, a working tool with labels, timings, and the Opus baseline on the Assignment 3 pairs. The 100% goal added the side-by-side view, a labelled held-out set, the accuracy comparison, the ablations, and a timed three-way comparison. That is done too, except that the timed comparison uses Opus instead of the best trace tool. I didn't reach the 125% goal (model-written explanations, support for Claude Code logs, and a study with other students).

The held-out pairs come from Assignment 4 instead of new Assignment 3 runs, because those were already graded and a different model is a harder test. I added the file swap, the Fable and Haiku baselines, the windows, and the 12 extra pairs. I dropped the second labeller and the hands-on test of the trace tools. The proposal planned five weeks, but I did most of the work between November 30 and December 8, and the small sample is a result of that.

## Closing

If I started again, I would test the question before building the tool. Labelling ten runs and scoring "the last three steps" takes less than an hour, and it would have shown me that the decisive step is a poor target for agents that often run out of budget. The causal file looks like a better one, since running the tests can verify it, but it needs pairs whose patches differ in many files.

I would keep the windows. They cost nothing to produce and let a small model read two long traces for a fraction of a cent.

Overall, the simplest baseline taught me the most, and I should have run it first.

## Code and data

Everything is at [github.com/MattJmt/forkpoint](https://github.com/MattJmt/forkpoint), including the traces, labels, model answers, and the rules of the evaluation with every change to them (`docs/protocol.md`). `bash scripts/reproduce.sh` rebuilds the tables and figures without calling a model, and `results/environment.txt` lists the hardware and software. There is no hosted demo, but this writes the page in Figure 2 from a fresh clone:

```bash
python3 -m forkpoint diff a4-t4-r1_thinkretry-vs-s2_nothink16 --html out.html
```

## AI use

I used Claude Code to build Forkpoint and to test my ideas. It wrote nearly all of the code, the labelling guide, and the evaluation protocol. I collected the agent runs, labelled all 31 failing runs by hand, did the timed sessions, and decided what to test and what to drop.

It saved a lot of time and caught a flaw in my plan, where I would have labelled some pairs after seeing Forkpoint's answer. It also made mistakes. The scoring script once skipped every model answer, which showed when it reported results for 0 of 17 pairs. It also explained two odd pairs as random test outcomes, until grading the original patches again showed that one run had been saved without its patches, and I replaced those pairs before labelling them.

The model baselines would have cost about <span>$</span>258 at list price, and building the project used about 1 million output tokens. Both ran on my Claude subscription.
