---
title: "ReplayGuard: catching browser replays that fail silently"
date: 2026-12-08
authors: ["Ylesia Wu"]
summary: "Replayed browser workflows often report success on a wrong result after the page changes. ReplayGuard checks before and after every write. In my tests no wrong result was reported as a success, at the cost of more stopped runs."
tags: ["browser-automation", "evaluation", "testing"]
draft: false
toc: true
kicker: "Final project"
---

## What goes wrong with replays

Take a routine browser task: move Alex's open, high-priority tickets into the Upcoming sprint and report their IDs. On the original 36-ticket dashboard, a model-generated script moved all three tickets that needed an update. Later, the list grew to 150 tickets, and the dashboard showed five per page. The same script moved the five matches on the first filtered page, returned their IDs, and reported success. Five more tickets still needed to move. They were all on the next page. Every ID in the script's report was accurate. A user reading it had no indication that half the job was unfinished.

![Two panels for the task of moving Alex's open high-priority tickets to Upcoming. Left, the original list: one page with three matching tickets, all moved; the script reported success and 3 of 3 were moved. Right, the replay after the list grew from 36 to 150 tickets at 5 per page: the five tickets on filtered page 1 were moved, the five on filtered page 2 were never opened and not moved; the script reported success and 5 of 10 were moved.](failure-example.svg "Figure 1. The generated script on the move task. D0 is my label for the unchanged page, and D5 for the change where the list grows and is split into pages. The script reported success both times.")

Getting this task done once is not the hard part. In my pilot, Browser Use, Skyvern, Stagehand and a model-written script could each do it on the unchanged dashboard. The hard part is running it again after the page changes. A replay that crashes is not the main problem since it fails loudly. The more concerning case is a replay that runs to the end, changes the wrong tickets or only some of them, and reports success. Browser Use's replay did that in 78 of 126 runs on this task.

The tools' own checks do not close the gap: Browser Use's replay summary passed 160 of 171 wrong replays as successes. ReplayGuard is built to prevent this. In my tests, no guarded replay reported success on a wrong result. The rest of this post shows how it works and how well that holds.

## How ReplayGuard works

ReplayGuard is given the task as a short rule instead of a sentence. `key` names the column that identifies a ticket, `where` and `whereNot` say which tickets the task is about, and `set` says what should change. I wrote the rules by hand for the main experiments. A model can also write them, with limits I come back to below.

Example rule:

```json
{
  "url": "http://127.0.0.1:8765/",
  "key": "id",
  "where": { "assignee": "Alex", "priority": "high", "status": "open" },
  "whereNot": { "sprint": "Upcoming" },
  "set": { "sprint": "Upcoming" }
}
```

The guard then reads the ticket table itself, in a browser page of its own, following every page of the list, and works out which tickets the rule selects. If the page says there are more rows than it read, it stops instead of guessing. The guard makes no model calls; it is ordinary code comparing what should change with what does.

Before the replay's write reaches the site, the guard holds it to check the selected rows against the intended ones. If the two don't match, the write is blocked and nothing changes. In the opening example, a selection with only 5 of the 10 expected tickets is stopped at this point. After a write goes through, the guard reads the table again and checks that exactly the intended tickets changed, in the intended way. This catches cases where the right tickets were selected but the result is still wrong, for example when the server drops an update.

![Diagram. A tool (a recorded script, a tool's replay, or a live agent) clicks in a browser started by ReplayGuard and proposes a write. The guard reads the table on every page. Both feed the pre-write check, which asks whether the write matches the rule. If it fails, the run stops with nothing changed. If it passes, the write is sent to the site, the guard reads the table again, and the post-write check asks whether only the right rows changed. If it fails, a failure is reported; success is reported only if both checks pass.](design.svg "Figure 2. Where ReplayGuard sits. The tool works in a browser the guard started, and the guard checks before the write and again after it.")

A run ends in one of three ways: stopped with nothing changed, failure reported after a write, or success. Success is reported only if both checks pass, and the report lists the IDs the guard saw change, not what the script printed.

The same two checks work around three kinds of tool: a recorded script, another tool's replay (Browser Use and Stagehand, which connect to a browser the guard has started), and a live agent working from the task text. When the guard stops a run before anything changes, it can also hand the task to a fresh agent and check that agent's result the same way.

## How I tested it

I used two sites that show the same kind of ticket table: a synthetic dashboard and Django's admin interface. There were two tasks: move matching tickets into the Upcoming sprint, and close matching tickets. Each task had two variants (Alex's high-priority tickets and Jordan's medium-priority ones).

Every workflow was recorded on the unchanged page and kept only if it was correct there. It was then replayed under 21 conditions: one with nothing changed, 3 that change the data, 6 that change the layout, 8 that make the list long (page buttons, load on scroll, a "Load more" button), and 3 that change behavior, such as a server that drops an update. 13 of the 21 have an equivalent in Django admin.

These are the approaches I compared:

| Approach | What it is |
|---|---|
| By hand | Me doing each case in the browser, timed |
| Browser Use replay | A saved successful run, replayed (Browser Use 0.13.14) |
| Stagehand replay | Stagehand's cached replay of a recorded run, with its built-in step repair (Stagehand 3.0.8) |
| Generated script | A Playwright script a model wrote in one shot from the task and the page's HTML |
| Fresh agent | Browser Use doing the task from scratch every time |
| Browser Use's own checks | Its replay summary (a model looking at the final screenshot) and its judge on a fresh agent's run |
| Model check | A model call after the script runs, asking whether the task was done |
| Other approach + ReplayGuard | The script, a replay, or a live agent, with ReplayGuard wrapped around it |

After every run, the full ticket data is compared with what it should be and the run is labeled with one of four outcomes: correct, stopped with nothing changed, reported failure after a write, or reported success with a wrong result. The last one is the main thing I measure. I also recorded time and model cost per run.

Each condition was run 3 times per workflow: 126 runs for most approaches on each dashboard task, and 78 on Django, where only 13 of the conditions apply. By hand, I did each case once. Scripts and the guard are deterministic, so their three runs always gave the same outcome. I kept all three in the counts so that every approach has the same totals, but for those setups each case is one independent result, not three. To check that the result does not depend on one script, I also ran 16 independently generated scripts.

I wrote the conditions in rounds. Four were used while building the guard; the rest were written before the guard had been run on them, and I changed the guard after each round. I then froze the guard, and every guard number in the results comes from that final version. Everything ran locally on one Mac, with models reached through the course API.

## What I found

### No wrong result reported as success

On the dashboard move task, every approach without the guard reported success on wrong results. Browser Use's replay did it in 78 of 126 runs, Stagehand's in 81 of 120, the generated script in 42 of 126, and a fresh agent in 26 of 126. Even by hand, I mistyped an ID in 2 of 42 cases. With ReplayGuard, the count was 0.

![Stacked horizontal bars of run outcomes on the dashboard move task. Reported success with a wrong result: by hand 2 of 42 runs, Browser Use replay 78 of 126, Stagehand replay 81 of 120, generated script 42 of 126, fresh agent 26 of 126, script with ReplayGuard 0 of 126, script with ReplayGuard and fallback 0 of 126. Script with ReplayGuard: 66 correct, 54 stopped with nothing changed, 6 reported failure after a write. With fallback: 97 correct, 12 stopped, 17 reported failure after a write.](outcomes-blog.svg "Figure 3. Outcomes on the dashboard move task across 21 conditions. Numbers in the bars are run counts.")

The guard's count was also 0 on the close task and on Django admin. Across the five main guarded setups (the script with and without the fallback, both replay tools, and a live agent), 0 of 1,548 runs reported success on a wrong result. Those runs cover 544 distinct cases, where a case is one setup on one workflow under one condition. For the script with the guard, the 330 runs are 110 cases run three times with the same outcome each time.

![Three panels of stacked bars: dashboard move task, dashboard close task, and Django admin. Reported success with a wrong result, in that order: Browser Use replay 78, 78 and 57 runs; generated script 42, 33 and 18; fresh agent 26, 13 and 16; script with ReplayGuard 0 in all three. Script with ReplayGuard was correct in 66, 75 and 48 runs and stopped with nothing changed in 54, 45 and 24.](outcomes-all.svg "Figure 4. Outcomes on both dashboard tasks (126 runs per row) and on Django admin (78 runs per row).")

### Stopped runs

The guard does not make a script more correct. Across both tasks and both sites, the script alone was correct in 198 of 330 runs and reported success on a wrong result in 93. With the guard, those 93 became stops or reported failures, and correct runs fell to 189, because the guard also refused 9 runs the script had gotten right. A fresh agent was correct more often than either, in 273 of 330 runs, and so was I by hand, in 108 of 110.

When the guard stops a run, a fresh agent can take over, with the guard checking its result. With this fallback, correct runs rose to 271 of 330, about the same as a fresh agent alone, but with none of the fresh agent's 55 wrong results reported as successes.

### Why both checks

On the dashboard move task, the pre-write check alone still let 6 wrong results through as successes, all on the condition where the server drops an update. The post-write check alone reported every wrong result as a failure, but it runs after the write, so in 21 runs something had already been written. With both checks, that happened in 6 runs. These are the same runs where the server drops an update, which a check before the write cannot see coming. None were reported as successes.

![Stacked bars for four setups on the dashboard move task, 126 runs each. Generated script alone: 69 correct, 15 stopped, 42 reported success with a wrong result. Pre-write check only: 66 correct, 54 stopped, 6 reported success with a wrong result. Post-write check only: 69 correct, 36 stopped, 21 reported failure after a write. Both checks: 66 correct, 54 stopped, 6 reported failure after a write.](ablation.svg "Figure 5. The generated script on the dashboard move task with no guard, with each check alone, and with both.")

### Compared with existing checks

The checks that tools already have let most wrong results through. Browser Use's replay summary passed 160 of 171 wrong replays, and its judge passed 39 of 54 wrong results from a fresh agent. The model check I added gets the task, the page before and after, and the script's report. It did better, passing 13 of 93 wrong results with the standard model and 18 with the expert model, but it also rejected 57 and 36 of 198 correct ones. ReplayGuard passed 0 of 93 and rejected 9 of 198.

![Two bar charts across both tasks and both sites. Wrong results passed as a success: Browser Use replay summary 160 of 171, Browser Use judge on a fresh agent 39 of 54, model check with the standard model 13 of 93, model check with the expert model 18 of 93, ReplayGuard 0 of 93. Correct results rejected: replay summary 0 of 72, judge 6 of 274, standard model check 57 of 198, expert model check 36 of 198, ReplayGuard 9 of 198.](checks.svg "Figure 6. Wrong results each check passed as a success (left) and correct results it rejected (right), across both tasks and both sites. Browser Use's replay summary was available for 41 of the 55 sets of conditions.")

### Conditions I did not choose

All the conditions so far were ones I wrote. To test some I did not choose, I asked a model that knew nothing about the guard to list 20 ordinary changes to a ticket dashboard, drew 10 at random, and built them as new conditions after freezing the guard. The guard again passed no wrong results (0 of 33). But it rejected 24 of 141 correct runs. On the same runs, the model check with the expert model rejected 16.

### Sixteen other scripts

To check that the result did not depend on one script, I ran 16 independently generated scripts. Alone, each reported success on a wrong result in 4 to 11 of the 21 conditions. With the guard, none did.

These scripts also exposed a failure in an earlier version of the guard. On a page that showed values with a capital letter, two scripts selected nothing, and the guard agreed there was nothing to do and reported success. I fixed the guard to check that the rule's values still appear on the page, then wrote five new conditions before running the fixed guard on anything. On those, it reported 0 wrong results as successes in 110 runs.

![Grouped bars for 16 scripts, eight for the move task and eight for the close task, counting the conditions out of 21 where a wrong result was reported as a success. Each script alone: between 4 and 11 conditions. With the guard before the fix: 1 condition for two of the scripts and 0 for the rest. With the final ReplayGuard: 0 for every script.](scripts.svg "Figure 7. The number of conditions (of 21) where each of the 16 scripts reported a wrong result as a success when run alone, with an earlier version of the guard, and with ReplayGuard.")

### Time and cost

The guard is cheap. It makes no model calls, and on the one-page list it added about 0.4 seconds to a 0.9-second script. Its time grows with the list: on 150 tickets across 30 pages it took 7.3 seconds, nearly all of it spent reading the table twice. For comparison, a fresh agent took 18 seconds and about one cent per run, and I took 30 seconds by hand.

![Two bar charts on the dashboard move task. Median seconds per run: by hand 29.7, Browser Use replay 8.5, Stagehand replay 3.3, generated script 0.9, fresh agent 18.0, script with ReplayGuard 1.3, script with ReplayGuard and fallback 1.3. Mean model cost per run in US cents: fresh agent 0.87, script with ReplayGuard and fallback 0.27; by hand, the generated script and script with ReplayGuard make no model calls; cost was not recorded for the two replays.](time-cost-blog.svg "Figure 8. Median time and mean model cost per run on the dashboard move task. The time axis is logarithmic.")

## Where it falls short

- Zero wrong results in 21 conditions does not mean zero in general. The earlier guard also looked clean until the twelve extra scripts showed that it and a script could misread the page in the same way.
- I wrote both the guard and most of the conditions. Writing the conditions before the guard had been run on them limits how much it could be fitted to them, but does not remove the problem. The conditions I did not choose were run on the dashboard only.
- The guard checks a run against its rule, not against what the user meant. One of the six rules written by the standard model had its logic reversed, and the guard stopped every run of that task. A wrong rule that agreed with a wrong run would be reported as a success, and I did not test that case.
- The guard stops runs that were fine. All 24 correct runs it rejected on the conditions I did not choose were cases where someone else edited a ticket during the run.
- The guard can report a wrong write but cannot undo it. That happened when the server dropped an update, and in 2 of 126 runs where a live agent finished part of the job and stopped.
- The guard depends on reading the whole table. A page that hides rows with no sign would make it fail. On four table interfaces it read 20 of 22 layouts correctly and refused the other two.
- The scope is narrow: two tasks of the same type (filter, select, update in bulk), on two local sites with generated tickets. By hand I was more accurate than every automated approach, and a fresh agent finished correctly more often than a guarded script.

## What changed since the proposal

I landed between the 75% and 100% goals. I built and evaluated ReplayGuard with both checks, the ablation and held-out conditions, but with a different claim and a smaller workload than the proposal's 100% goal described. I did not attempt the 125% goal, a recorder for human demonstrations.

The claim changed. In October I proposed that ReplayGuard would lower the model cost of reusing a workflow without losing correctness. The pilot showed there was little cost to cut: a replay already needs about one model call. What it did show was replays reporting success on wrong results, so that became the claim.

The workload changed too. The proposal planned four task templates on two sites, the dashboard and Vikunja. I ran two task types on the dashboard and on Django's admin interface.

The repair step is also different. The proposal planned to fix a failed step in place, with two attempts. Instead, when the guard stops a run, a fresh agent redoes the whole task and the guard checks its result.

Some things were added that the proposal did not plan: Stagehand as a second replay tool under changed pages, a live agent running inside the guard, and the comparison with existing checks.

## How I used AI

I used Claude Code and Codex throughout this project. I delegated the implementation of the dashboard, the guard, the experiment runners, and the analysis and figure scripts. I also delegated summaries of results and drafting and editing of documents. I chose the project direction, made the design decisions, drew the conclusions from the results, and did the timed runs by hand.

AI made it possible to set up and run large-scale experiments in a limited time, but it also had limitations. For example, in one set of runs an earlier version of the guard never reported success on a wrong result, and the AI did not question that. I had to propose testing on more scripts to find that the guard did report success on two wrong results. After fixing the guard, I had to rerun guard results and write five new conditions to test the fix.
