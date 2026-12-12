---
title: "Shakedown: Agent Simulation Worlds and Evaluations"
date: 2026-12-08
authors: ["Alexander Aghili"]
summary: "I built Shakedown, a tool that runs teams of AI agents inside a simulated copy of a company's systems, records every step, and can rewind a run to any point. On an airline's thunderstorm day, a single agent and a six-agent team both kept every safety rule, and with one run each neither clearly beat the other."
tags: ["evaluation", "testing", "agent-design", "observability", "subagents"]
cover: "poster-disruption.webp"
coverAlt: "Shakedown's operations view of a simulated airline day in the late afternoon, with headline scores across the top (on-time rate, completion, cost against doing nothing, legality breaches, misconnects, total cost), a map of the United States with aircraft markers, and a column of alerts about flights running hours late and passengers about to miss connections."
coverCaption: "The thunderstorm in Shakedown's operations view, about two hours in, with the running scores, every aircraft in the air, and alerts for late flights and passengers about to miss connections, from the network-day run."
toc: true
draft: false
---

Companies are starting to let AI agents change real things like schedules, orders and payments. Before they do,
someone has to answer a simple question. If we hand this job to this team of agents, will the business end up
better or worse off, and will any rules get broken along the way? For my CS2680 project I built Shakedown to help
answer that. It runs a team of agents inside a simulated copy of a company's systems, records everything they do,
and scores the final state of those systems rather than the agents' own account of what happened.

<!--more-->

The main example here is an airline's operations center on the day a thunderstorm hits its hub. I ran one agent
working alone against a team of six, on the same day with the same random events. Both kept every safety rule. The
team kept a few more flights on time and made far fewer schedule changes, while the single agent ran a slightly
cheaper day. With only one run per setup neither difference means much, and I'll explain why below.

## The Problem

Say you run an agent team that handles customer orders and you want to swap one agent's model or add a rule to its
prompt. How do you find out whether that breaks anything? Right now you can run a public benchmark (which rarely
looks like your systems), try it by hand, or write a custom harness for that one team.

Before writing my proposal I tried the closest existing approaches on a small customer-service task from
[τ²-bench](https://arxiv.org/abs/2506.07982). In it, a triage agent hands a ticket to a resolver agent, which then
changes the store's database. I swapped the resolver from Claude Code to Codex and tried to find out whether the
change hurt. These runs used a small test harness I wrote myself, not Shakedown, on 10 retail tasks picked at
random.

| What I tried | What happened |
|---|---|
| Rerun both versions from scratch, 100 runs in total | Codex passed 44 of 50 and Claude passed 50 of 50. Even after 100 runs the confidence interval for the difference still reached zero. |
| Fork the finished Claude Code and Codex sessions and redo the resolution | All 4 forks started from the database as the first run had left it, not as it was at the fork point. Both agents noticed that the database had not been reset. |
| Replay recorded tool results for the swapped agent, as record-and-replay tools do | Almost half of the new resolver's tool calls had no recorded answer or would have gotten a stale one. Most runs went off script at the very first call. |
| Inject a generic fault (a timeout) and a fault taken from the business data (a stale order status) | All 20 timeout runs passed, but only 9 of 20 stale-status runs did. A suite of generic faults would have called the team robust. |
| Ask Claude Opus to predict which tasks the swap would break, from one recorded run each | It got the direction wrong. The two tasks that broke most were the ones it was most confident would pass. |

One result went against my plan. When the stale-status runs failed, Opus read the logs and named the faulty step
every time. If the cause shows up in the log, reading the log is enough, and forks don't add much.

So the gap wasn't one missing feature. Coding agents and frameworks like
[LangGraph](https://docs.langchain.com/oss/python/langgraph/use-time-travel) can fork a conversation, but not the
systems the agents changed. Record-and-replay tools like [rewind](https://github.com/agentoptics/rewind) play back
recorded calls, which breaks as soon as the changed agent does something different. Failure-attribution methods
like [Who&When](https://arxiv.org/abs/2505.00212) read logs after the fact, and fault-injection tools add generic
errors. None of them gives you a copy of your own systems, with your rules and data, that a whole team can work in,
that rewinds along with the team, and that scores the outcome you actually care about.

## Architecture

Shakedown is built around a few ideas, shown in Figure 1 as they appear on my poster.

![Concepts: three groups (World: systems and tools, start data, clock; Scenario: task, disruptions, checks; Agent setup: model, harness, environment) feed an Experiment, which runs n times; each run produces steps and checks, and can be forked.](poster-concepts.webp "Figure 1. The concepts. A world, a scenario and an agent setup together make an experiment, which produces runs. Each run is a list of steps with checks at the end, and any run can be forked.")

A world is the simulated company. It is made of systems, and each one is a separate program with its own state,
like a Postgres database, an ERP, or an airline's crew-tracking system. Each system declares which tools agents can
call on it and enforces its own rules, so an illegal crew assignment gets refused by the crew system rather than by
a line in a prompt. Every run starts from the same starting data, which is what makes runs comparable. A world also
has a clock. Reading is free, writing costs a few minutes of world time, and scheduled events fire when the clock
reaches them, so the day keeps moving while the agents think.

A scenario says what the team is asked to do and what goes wrong. The task is the ticket the lead agent starts
with, for example "recover the bank" after the storm. Disruptions can be timed events like an afternoon
thunderstorm, random processes like sick calls, or a fault planted at a single step, such as one system giving a
stale answer. Checks look at the final state of the systems instead of the transcript. Some are safety rules that
pass or fail, and others are measures like cost and on-time rate.

An agent setup is the team being tested. It says which model each agent uses, what harness runs it, and where the agent process runs. The harness can be a coding agent like Claude Code or Codex,
Shakedown's own loop for API models, or your own program over HTTP.
Agents in one team can use different harnesses. Model keys never reach the agents and stay behind the gateway.

An experiment runs each setup several times on the same scenario with matching random seeds. A run records every
step, meaning each model call, tool call, message and world event, and ends with the checks. A fork starts a new run
from any step of an old one, which I describe below.

### The system

![System architecture: clients (UI, SDK) talk to the engine's API; the runner starts agents; agents call tools through MCP into the tool router, and models through the gateway to model APIs; an event recorder writes to Postgres; the tool router talks JSON-RPC to the world runtime (simulator, database, files), which writes snapshots.](poster-architecture.webp "Figure 2. The system architecture. Everything an agent does passes through the engine, so it can be recorded and replayed.")

The engine is a Rust daemon called shaked. Starting from the top of Figure 2, the clients are a web UI and a Python
SDK. Both use the same HTTP API, and the API also speaks MCP, so a coding agent can build worlds and start
experiments the same way a person would. The runner starts the agents in a run and keeps them going. In a team it
hands the ticket to the lead, leaves the other agents idle until work or a message arrives for them, and ends the
run when the lead says it is done or a limit is reached. Runs execute locally, or in a cloud sandbox on the hosted
version.

Agents can only reach the world through two doors, so nothing they do goes unrecorded. The first is the tool
router. Agents call tools over MCP and the router sends each call to the system that owns that tool. The second is
the gateway, which every model call goes through. It holds the API keys, calls the provider, and records tokens and
cost for each agent. Behind both doors, the event recorder writes one event per step to the run's log in Postgres,
including the call, its result, the agent, the world time, and which systems the step changed.

The world runtime runs the world's systems. A system can be a simulator (the airline), a database (the retail store
is a real Postgres), a folder of files, or real software such as ERPNext running in Docker. Whenever a step changes
a system, its state is saved as a snapshot. Those snapshots are what let a fork put every system back exactly as it
was at an earlier step. If a system can't be saved exactly, it can be replayed or restored approximately instead,
and the fork is marked that way.

Because state is saved at every step, a fork can go back to any step, restore every system to how it was at that
point, change one thing (a prompt, a model, an agent, a disruption) and keep going. The steps before the fork are
copied from the original run instead of being run again. On the retail task, forking at the start of the resolver
cost about a third as much as running the whole thing again, and saving the store's database took a fraction of a
second ([measurements](https://github.com/CopperTide/Shakedown/blob/main/docs/measurements.md)).

### Reading long runs

A team run on the airline world has thousands of steps, far too many to read. Shakedown's reasoning analysis
(Figure 3) labels every sentence an agent thinks or writes, and every tool call, by what the agent is doing at that
moment.

![Reasoning analysis pipeline: recording (every step), units (sentences, calls), sample (across agents), judge, labeler, labels (kinds, flags), highlights (in the run view). All units go to the labeler; the judge's label set goes to the labeler.](poster-reasoning-analysis.webp "Figure 3. Reasoning analysis. A strong model proposes the labels from a sample, and a small, cheap model applies them to every step.")

The agents' reasoning is already in the recording, both what they wrote and the thinking returned with model
responses. The analysis splits a run into small units (sentences and tool calls) and takes a sample spread across
agents and kinds of step. A strong model, the judge, reads the sample and proposes a set of labels
for that run, such as waiting, comparing what-if costs, or delegating. It always includes two flags, one for a
possible reasoning error and one for messages that add nothing. A small decision model, the labeler, then
labels every unit in the run, not just the sample. Since it answers with probabilities rather than text it is
cheap, and labelling a whole airline run cost under 30 cents. The result shows up as counts per agent and as colored
sentences in the run view (Figure 8), so you can jump straight to where an agent got stuck or made a mistake.

Linus Habetha and I built the first core together and then split the work. His part is the assistant inside the app
that diagnoses failed runs, which he describes in [his post](https://github.com/HarvardMadSys/cs2680-blog/pull/91).
My part is the engine, the worlds, faults, experiments, forks, the reasoning analysis, and the airline example
below.

### The airline world

![The airline world: BTS flights (on-time records), the FAA registry (the fleet) and disruptions (storm, sick calls) feed the airline simulator (clock, movements, ATC programs, duty limits, connections), which drives four systems: flight ops (2,495 flights, 128 stations), crew (1,488 pairings, duty limits), maintenance (797 aircraft, defects, MEL) and passengers (14,851 groups, connections), exposed as MCP tools for the agents and the operations view.](poster-world.webp "Figure 4. The airline world, with the sizes of the full-network version. The hub-day version used in the comparison below is a smaller slice of about 200 flights at Washington Dulles.")

The example world simulates one day at a US airline. The schedule, tail numbers and delay patterns come from the
Bureau of Transportation Statistics' on-time records for a real day, aircraft types and seat counts come from the
FAA registry, and airports come from OurAirports. The scenario adds the disruptions, which are the thunderstorm and
random sick calls.

The simulator moves aircraft along the world clock, applies air traffic control programs like an arrival cap during
the storm, and tracks crew duty time and passenger connections. It also puts a dollar cost on the day, counting
delays, cancellations, refunds, crew overtime, and aircraft and crews left out of position at the end of the day.

It drives four systems that match the desks of a real operations center. Flight ops is where agents delay, swap,
cancel or ferry flights, and it also has what-if forecasts and an optimizer. Crew tracking holds crew pairings and
duty limits and refuses any reassignment that breaks the duty rules. Maintenance tracks defects, deferred repairs
and upcoming checks. Passengers handles connections, seats and rebooking. The crews, maintenance records and
passengers are synthetic. Agents see these systems as MCP tools, and a person sees them as the map and boards in the
cover image.

In the scenario, an early afternoon forecast warns of thunderstorms, and for about four hours after that Dulles
accepts only 12 arrivals an hour. Crew members also call in sick at random. The agents take over the operations
center at noon.

![The agent team: the VP of Operations approves, and the duty manager leads four controllers, Ops (movement), Crew (crew), Maintenance (maintenance) and Customer (passengers).](poster-team.webp "Figure 5. The six-agent team. Each controller works in one system, the duty manager coordinates, and the VP approves anything above the duty manager's authority.")

The team in Figure 5 is modeled on a real airline operations center. The duty manager owns the plan. It reads the
situation, hands work to the controllers, weighs their reports, asks the VP for approval when it needs to, and ends
the run. Under it, the ops controller handles delays, swaps and cancellations, the crew controller reassigns crews
and calls in reserves, the maintenance controller keeps every aircraft within its maintenance limits, and customer
recovery rebooks passengers. The VP of Operations only acts when asked, for things like extra cancellations, ferry
flights or long duty extensions.

Every run is compared to a do-nothing day, with the same storm and the same random events handled only by the
airline's routine automation and no agents at all. There are three safety rules that pass or fail (no crew past its
duty limit, no aircraft past a maintenance limit, and no flight into a curfew). A run also passes if its day costs
less than doing nothing. Total cost and the share of flights arriving on time are reported alongside.

### What one run looks like

Figures 6 to 8 and the cover come from the team's run on the full-network version of the world, except the
timeline, which comes from the same team on the hub day.

![A timeline with one lane per agent (duty manager, four controllers, VP), the world and the check; arrows mark hand-offs and reports. Below it, step 1037: a delegation from the duty manager giving the crew controller an urgent sick-crew case.](poster-timeline.webp "Figure 6. The timeline of a run on the hub day. Each lane is one agent and each arrow is a hand-off or report. Clicking a step shows it in full, here a task handed to the crew controller.")

![The score of the network-day run: six passed checks (three of them safety rules), the cost of the day with no agents (30.4 million dollars) against the team (28.1 million dollars), and six tiles: 63.4% arrivals on time, 0 safety violations, 16 actions refused, 234 groups rebooked, 11 reserve crews called, 5.58 dollars agent cost over 22.8 minutes.](poster-score.webp "Figure 7. The score of the network-day run. All six checks passed, and the day cost 28.1 million dollars against 30.4 million with no agents.")

![Steps 11 and 12 of the duty manager's reasoning in the network-day run, each sentence colored by what the agent is doing (blocked or waiting, what-if cost, delegating, coordinating, reporting), with a wavy underline on a possible error.](poster-reasoning.webp "Figure 8. The duty manager's reasoning, colored by the reasoning analysis. By this point three controllers had dropped out, so when the VP approved ten cancellations, no running agent had the tool to make them.")

## System Evaluation Methods

The question I tested was whether it pays to put four specialist controllers under the duty manager, or whether one
agent with every tool should run the operations center alone.

The workload is the hub-day thunderstorm scenario described above, about 200 flights at Dulles with the afternoon
arrival cap and random sick calls. There are two baselines. The first is the do-nothing day, which shows whether
agents help at all compared to the airline's own automation. The second is the other setup, since the single agent
and the team are each other's comparison.

Setup A is the duty manager working alone with all 47 tools, plus the VP for approvals. Setup B is the full team
from Figure 5, where each controller only gets the 13 to 17 tools for its own system. Both run on Claude Code. In A
both agents use Fable, and in B the duty manager and VP use Fable while the controllers use Sonnet. The setup files
are published with this post ([solo](data/setup-solo.yaml), [team](data/setup-team.yaml)).

I ran one experiment ([config](data/experiment.yaml)) with one run per setup, one after the other. Both runs used
the same seed, so they got the same storm, the same sick calls and the same do-nothing baseline. Each run had a
spend cap of <span>$</span>40. Claude Code was on a subscription, so the model costs below are estimates from token counts at
API list prices, not money actually spent.

I measured the checks above, plus model spend, tokens, wall-clock time and the actions each run took, all counted
from the run's event log. Everything ran on my laptop (an Intel Core Ultra 9 with 30 GB of RAM, running Linux) with
a release build of Shakedown. The airline world lives in a private repository.

## Results

![Shakedown's compare page for the two runs: a table of checks passed, safety violations, cost against doing nothing, total cost, on-time arrivals and agent cost, with a column saying which run was better on each row.](poster-compare.webp "Figure 9. The duty manager alone (A) against the six-agent team (B) on the hub-day storm, same seed, one run each, as Shakedown's compare page shows it. Raw numbers are in data/airline-compare.json.")

| | Alone (A) | Team (B) |
|---|---|---|
| Safety rules kept | 3 of 3 | 3 of 3 |
| Cost of the day vs doing nothing | 87.0% | 88.4% |
| Total cost | <span>$</span>1,080,469 | <span>$</span>1,097,592 |
| Flights on time | 67.0% | 69.5% |
| Delays ordered | 52 | 17 |
| Other changes | 1 crew plan | 5 crew reassignments and 1 rebooking plan |
| Model spend (estimate) | <span>$</span>6.06 | <span>$</span>5.09 |
| Wall-clock time | 6.2 min | 5.4 min |

Neither run cancelled a flight, and the VP never got a single request, so the approval path was never tested.

The single agent did better on the number that matters most to the airline, running a day about <span>$</span>17,000 cheaper
while ordering three times as many delays. I didn't break the cost down by category, so I can't say where those
extra delays saved money. The team got more flights in on time and was cheaper to run. Splitting the work kept each
agent's context about half the size of the single agent's, and the controllers ran on a cheaper model, so the team
made more than twice as many model calls and still spent less.

Neither difference is significant. With one run per setup I can't tell either one apart from normal run-to-run
variation. In the October retail test, 100 runs weren't enough to settle a 12-point difference, and here the gaps
are only 1 to 2 points. The same team on the same world a couple of days earlier, with a different seed, finished
at 58% of its do-nothing cost. The seed moved the result much more than the team design did. What the experiment
does show is that both designs stayed safe on this day, and what each one gave up.

### A fork that changed the outcome

The airline world can also run the whole network, about 2,500 flights. In an earlier run with a six-agent team on
DeepSeek V4, the duty manager ended its watch early in the afternoon, before the storm forecast came in, and left
the storm to the routine automation. That day finished slightly worse than doing nothing.

I forked the run at the step where the duty manager signed off and changed one thing, a standing order from the VP
to stay on watch until 10 pm. Everything before that step was identical in both branches.

| | Original | Fork (kept watch) | Do nothing |
|---|---|---|---|
| Total cost | <span>$</span>25,969,860 | <span>$</span>25,133,458 | <span>$</span>25,858,897 |
| Cost vs doing nothing | 100.4% | 97.2% | 100% |
| Passengers who missed connections | 5,988 | 5,062 | 6,222 |

Staying on watch was worth about <span>$</span>836,000 that day. This is the kind of question forks are good at, since
everything before the change is held fixed and the difference has to come from that one change. It is still one
fork of one run, though.

![Two line charts over the network day. Top: the day's cost as scored at each moment for doing nothing, the team that ended its watch at 14:05, and the fork that kept the watch; the lines match until 14:05 and the fork ends lowest, at 25.13 million dollars. Bottom: each run's difference from doing nothing at the same moment, with the fork point, the 14:40 forecast, the 15:10 to 19:30 capacity program and the VP's 18:40 approval marked; the original ends 111 thousand dollars above doing nothing, the fork 725 thousand below.](airline-fork-cost.webp "Figure 10. The fork over the course of the day. Up to the fork point the two branches are the same run. After it, only the fork has agents watching the storm.")

The same team on the hub day that week did worse than doing nothing, finishing at 109% of the do-nothing cost. It
held 13 flights because its forecasts said the holds would be cheap, but those forecasts assumed normal delays and
left crews out. With the real delays and crews the holds cost <span>$</span>78,000, and one 10-minute hold pushed a crew past its
legal duty time, so the flight needed a new crew. A team that looks busy and sensible can still lose money, and you
wouldn't see it in the transcript.

![A bar chart of five sets of holds on the hub day. For each set, a gray bar shows what the team's what-if forecast predicted and an orange bar what the day actually did. Most predicted savings shrank; the 10-minute hold on UA688 was predicted to save 8 thousand dollars and cost 77 thousand, because it timed out crew P0065.](airline-hub-holds.webp "Figure 11. Why the hub-day team lost money. Its forecasts assumed normal delays and ignored crews. Replayed on the day's real delays with crews included, holds that were supposed to save 61 thousand dollars cost 78 thousand.")

## Limitations and threats to validity

The biggest weakness of the main result is that it's one run per setup. My proposal called for at least five runs
per task with confidence intervals, and I didn't get there, so the airline comparison is a worked example and not
evidence that one design is better. Matching seeds fix the storm and the random events, but the models themselves
aren't deterministic and Claude Code has no way to fix their sampling, so the same seed doesn't give the same run.

I also wrote the world and its checks myself, including the cost model, the rules and the do-nothing automation.
The schedule is real, but the crews, passengers and maintenance records are synthetic, and no airline has validated
the simulator. So "87% of doing nothing" says something about this model of an airline, not about a real one. The
model spend numbers are estimates too, because the Claude Code runs were on a subscription.

The harness itself broke in places. On the network-day run with Claude Code, three of the four controllers dropped
out partway through because their turns hit a 15-minute timeout, and the duty manager kept asking them for reports
that never came (Figure 8). The day still came in under the do-nothing cost with no safety breaches, but that run
measured a broken team. An earlier attempt at the same run also hit a one-hour limit on how long a single task
could take. Both limits were in my code, not in the agents.

Finally, the result can't be reproduced from public code yet. The airline world is in a private repository, and
the runs used some Shakedown changes that aren't on the public main branch yet. The raw measurements, experiment and
setup files, and export script are published with this post, but nobody else can rerun the airline experiment until
both of those are public.

## Which goals I reached, and what changed

My proposal had three goals. The 75% goal was a working version on the customer-service task with recording,
replay, forking, faults and attribution, plus a first comparison against the baselines. The 100% goal was the full
platform on several environments, with fault search and design search, tested on held-out tasks, in a reproducible
repository. The 125% goal was live shadow testing on forks of real traffic.

I reached most of the 75% goal and part of the 100% goal. Recording, replay, forking and planted faults work on the
retail task, and recording, replay and forking work on the airline world. Attribution comes from Linus's assistant,
which found the planted step in 20 of 21 runs (his post has the details). The comparison against baselines is the
October work above, but I did that with my earlier harness, before Shakedown existed in its current form. I wrote a
protocol in November for comparing Shakedown itself against rewind, reruns from scratch and timed manual debugging,
but I never froze it or took the manual timings. On the 100% goal, I do have several environments besides retail
and the airline, including a factory, a plant floor and a data-center construction project. Fault search, design
search and held-out evaluation were never built or run, and neither was live shadow testing.

What changed was the question itself. The proposal was about debugging, which means going back to a step, changing
something and seeing what differs. While building it I found that the harder part, and the part people kept asking
me about, was building a believable copy of a company's systems and scoring the outcomes the company cares about, in
dollars and broken rules. So the work moved toward worlds, scenarios and experiments, and forks became one tool among
several instead of the main point.

## Links

Shakedown is public at [github.com/CopperTide/Shakedown](https://github.com/CopperTide/Shakedown), along with the
[retail measurements](https://github.com/CopperTide/Shakedown/blob/main/docs/measurements.md). This post includes the
raw measurements behind the results ([airline-compare.json](data/airline-compare.json)), the
[experiment](data/experiment.yaml), [scenario](data/scenario.yaml) and setup files ([solo](data/setup-solo.yaml),
[team](data/setup-team.yaml)), and the [export script](data/export.py). Most figures are panels from my poster, and
two are charts from the airline demo. The airline world is private for now. Linus Habetha's post on the assistant is
[pull request #91](https://github.com/HarvardMadSys/cs2680-blog/pull/91). There is no public demo.

{{< collapse summary="How to rerun the airline comparison" >}}

To rerun the experiment you need access to the airline world and a Shakedown build that includes the changes the
runs used (see Limitations). Then run the steps below.

```bash
# 1. Build shaked and start its Postgres (Shakedown README)
cd Shakedown && (cd core && cargo build --release -p shaked)
docker compose -f deploy/compose.yml up -d

# 2. Start shaked on a project folder, import the airline world, and add this post's files
mkdir -p project/{experiments,scenarios,setups}
cp experiment.yaml project/experiments/thunderstorm-hub-day-solo-vs-team.yaml
cp scenario.yaml project/scenarios/thunderstorm-at-the-hub-day.yaml
cp setup-solo.yaml project/setups/occ-solo-claude-code.yaml
cp setup-team.yaml project/setups/occ-team-claude-code.yaml
SHAKEDOWN_PROJECT=$PWD/project SHAKEDOWN_DISPATCH_MAX_MINUTES=240 core/target/release/shaked &
core/target/release/shaked import git@github.com:CopperTide/airline-world.git

# 3. Sign in to Claude Code, then run the experiment (about 12 minutes)
curl -X POST localhost:4510/api/project/experiments/thunderstorm-hub-day-solo-vs-team/deploy

# 4. Export the measurements
curl localhost:4510/api/experiments/<experiment id>/results > results.json
# per-branch counts, for each of the two result branches:
#   select kind, count(*) from shakedown.events where branch_id = '<branch>' group by 1;          -> kinds_<branch>.tsv
#   select coalesce(agent, '-'), count(*) from shakedown.events
#     where branch_id = '<branch>' and kind = 'model_call' group by 1;                            -> models_<branch>.tsv
#   select coalesce(agent, '(world link)'), payload->>'name', count(*),
#     sum(case when payload->>'error' is not null then 1 else 0 end)
#     from shakedown.events where branch_id = '<branch>' and kind = 'tool_call' group by 1, 2;    -> calls_<branch>.tsv
python3 export.py results.json kinds_*.tsv models_*.tsv calls_*.tsv > airline-compare.json
```

The numbers in this post come from experiment 762af6c49555472ebdbce11420be1161, with run 5399b0d1 (branch
c306c9bd) for A and run b4311d6d (branch f37de138) for B, both using seed 8682964298736242, on Shakedown commit
66243d88.

{{< /collapse >}}

## AI use

Almost all of the code was written with AI. Of my 981 commits to Shakedown this term, 945 list Claude Code as a
co-author and 8 list Codex. The airline world, the October test harness, the poster's layout code and the first
draft of this post were also written by Claude Code under my direction.

What I did myself was choose the problem and the change in direction, decide what each world should model and which
runs to make, pick the airline comparison for this post, and check results against the run records before using
them.

The biggest help was speed. The first version of the airline world, tests included, was written in a single day.
Models also do part of the analysis inside Shakedown, since the reasoning colors in Figure 8 come from the judge and
labeler models described above.

AI also misled me a few times. The October harness counted runs where the agent never started. In the first
stale-status test, 19 of 20 triage agents had stopped with a usage-limit message, and the harness scored them as
failures. This was caught by reading the agents' output. Those runs were thrown out, the harness was changed to stop
on any agent error, and the test was rerun. In the same harness, an exact label match meant that some runs labelled
as using the Claude resolver had actually used Codex. That was caught when the agents in the logs didn't match the
labels, and the runs were relabelled.

Shakedown's own generated summary on the compare page said the team "did it for less". That's true for model spend,
but it leaves out that the team's day cost the airline about <span>$</span>17,000 more. It was caught while writing this post by
reading the table right under it, which is a good reminder that the product's own summaries need the same checking
as the agents it tests. Drafts of the poster and of this post also included claims that no measurement backed up,
and those were removed after checking each number against the run records.

As for cost, the airline comparison used <span>$</span>11.15 of model spend at API prices on a subscription, the DeepSeek airline
runs including the fork cost <span>$</span>13.62 on OpenRouter, and the 100-run October comparison used about <span>$</span>9.75 of Claude
usage at API prices plus 13.4 million Codex input tokens. I didn't track the cost of the AI coding subscriptions
themselves.
