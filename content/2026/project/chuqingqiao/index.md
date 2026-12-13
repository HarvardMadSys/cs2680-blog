---
title: "FlowMap: from lines changed to paths changed"
date: 2026-12-08
authors: ["Iris Qiao"]
summary: "Code is now written faster than people can read it, so I built FlowMap to show what a pull request does to a program's paths and failures, not just its lines. It beats call-graph tools and costs less than half as much as asking a frontier model, but on pull requests it had never seen, the model beat it 1.00 to 0.60. Most of what I learned was about believing my own numbers too early."
tags: ["evaluation", "agent-design", "benchmarking", "code-understanding"]
toc: false
draft: false
cover: "fig-pr15.svg"
coverInBody: true
---

Code is now written faster than people can read it. Coding agents open pull requests in minutes, and
someone still has to approve each one, often in a repository they didn't write, full of code that
nobody on the team ever wrote line by line. The tools for that job haven't caught up. A code review
shows which lines changed. It doesn't show what the change does when the program runs: which paths a
request can now take, what can fail, and how the run ends. A new `raise` inside an old function looks
like any other line.

I know this from both sides now. Most of FlowMap's own code was written by Claude Code subagents
while I directed and reviewed, which put me in exactly the reviewer's seat I was building it for.

FlowMap, my final project on the product track, is my attempt at a better view for that seat. It
reads a repository through git, never runs it, and draws how execution flows from an entry point to
its endings, with the ways each step can fail. It saves one snapshot of that flow per commit, so a
pull request (PR) becomes the paths and failures it adds or removes. From lines changed to paths
changed.

Here's how it turned out. FlowMap beats the call-graph tools at finding what a PR changed, costs less
than half as much as asking a frontier model, and leaves a map you can click through, compare between
commits and check line by line. But on five PRs it had never seen, it scored 0.60 on F1 (where 1.00
means every change found and nothing wrong reported), and the model asked directly scored 1.00. On the
other side, when a software engineer from industry used FlowMap to learn how FlowMap itself builds a
map, he understood it in about 5 minutes, as fast as with Claude Code and at least three times faster
than by hand, and FlowMap also showed him how the data is transformed and where things can fail.

This post is the story of how I got to those results. If I could keep only one lesson from it, it
would be this: don't believe a score on cases you built until you've seen one on cases you didn't.

<!--more-->

## The question, and who already answers it

The question I wanted answered for any PR was simple to state: from this entry point, which paths end
in success, which failures exist, and what did the change add or remove?

My bet was about what kind of answer fits this problem. When code arrives faster than anyone
can read it, another one-off paragraph of model output doesn't fix much: it can't be clicked through,
it's gone by the next commit, and checking it means reading the code anyway. What a reviewer needs is
an answer that can be checked against the code, kept, and compared commit by commit.

Drawing pictures of a repository is not new: DeepWiki, Google Code Wiki and GitDiagram all generate
wikis or diagrams from a repository, and tools like semarch and rinkaku already put a PR in
architectural context. My pitch also
carried a warning to myself: CodeSee and Sourcetrail, two well-known code visualization tools, both
shut down. A diagram of a codebase is a one-time wow. To be worth keeping, the map had to answer a
question people ask over and over, and "what does this PR do?" gets asked on every merge. So the PR
diff, not the diagram, was the point.

Before building anything, I ran the closest tools I could find on httpie. semarch turned out to check
dependency rules for TypeScript only. rinkaku shows the functions a diff touches, but its binary
wouldn't run in my sandbox. PyVisualizer was the closest: a Python call graph with a viewer and a diff.
On httpie it missed calls through a local import and through a function passed as an argument,
resolved `args.headers.get(...)` to the wrong class, and had no forward flow, timeline or renames.

For the evaluation I then ran, on my own tasks:

- **Four call-graph tools: pyan3 2.9.0, code2flow 2.5.1, PyVisualizer 2.3.1 and code-review-graph
  2.4.0.** They draw which function calls which, and code-review-graph adds a "blast radius" over a
  diff. None of them has a notion of an ending, or of success against failure. A diff of call edges
  can't even see a new `raise` of an existing exception in an existing function, because no edge
  changes.
- **A frontier model asked directly.** `claude-opus-5.5` got the package source at the PR head, the
  full diff and my questions. It answers well. But each answer is a one-off text that costs about
  <span>$0.08</span> per PR at list price, and leaves nothing to browse, compare between commits or
  check line by line.

I also surveyed a few more from their documentation and source, without running them: AppMap, which
records runtime traces and has a mature diff between revisions but has to run the code; Windsurf's and
Devin's Codemaps, drawn by an LLM and proprietary; CodeBoarding and DeepWiki, which describe
architecture rather than execution flow; and GitNexus, which builds static graphs for agents to query.
As far as I could tell, none draws static failure paths from a raising step to its handler to an
ending, and none keeps a map per commit to compare.

That left a gap I could test: for a PR, report the success paths and failures it adds or removes, as a
persistent per-commit artefact with cited evidence. Call-graph tools can't do that, and the frontier
model can, but at a higher cost per PR and with nothing to keep. I turned that into claims that could
prove me wrong: FlowMap should find a PR's path and failure changes more accurately than the
call-graph tools, name the endings they can't, and cost less per PR than asking the model. Beating the
model on accuracy was not one of them, though as you'll see, it's the comparison I ended up caring
about most.

## I drew the answer by hand first

Before writing any generator, I drew the answer myself. I traced httpie's command-line flow by hand at
three points: release 2.2.0, the main branch at commit `5b604c3`, and a small demo PR of my own that is
not upstream. Recorded runs of the real program served as ground truth for the trace. Then I built the
viewer against those hand-made files: stages that open into steps and then into functions, failure
paths from a raising step to its handler to an ending, a step-by-step walk, and a diff between two
snapshots.

Doing it in this order meant that by the time anything was generated, I knew what a good answer
looked like, and I had a file format for it: one JSON snapshot per commit, with a schema and a
validator. The hand trace paid off a second time in the evaluation, where 20 of its call pairs became
the call-edge test.

## The LLM got a smaller job than I planned

My pitch put an agent at the center, with tools to read the graph, propose edges and name clusters. The
first design rule I actually wrote down swung to the other extreme: deterministic tools first, and no
LLM labelling at all. Stages and steps would come straight from the call structure: the entry
function's top-level calls become stages, and their callees become steps.

I rewrote that rule before the generator existed. Parsing can tell you everything a function calls, in
order, under which condition, and what it raises. It can't tell you what the program is for, which of
its many functions a reader actually needs to see, or which of its failures matter. That's judgement,
and judgement is what the model is for. So the final split is: deterministic code produces the facts,
and the LLM only makes judgements over them (Figure 1).

![A flow diagram, top to bottom. A repository at one commit, read through git and never run, feeds step 1, Facts, with no LLM: calls in order with their conditions, raises and handlers, exit codes, writes and entry points. Step 2, Judgement, is a grey LLM box with six build stages and their models: shape on expert, dispatch on gemini-3.5-flash-lite, abstraction on claude-opus-5.5, labels on standard, failures and data on claude-haiku-5.5. Step 3, Validate and repair, has no LLM. Step 4 is the snapshot, one JSON file per commit. A dashed arrow labelled --prev returns from the snapshot to step 2. Step 5 has two boxes: the viewer, with no LLM, and Ask, an LLM agent. A run report box records time and cost.](pipeline.svg "Figure 1. The FlowMap pipeline. White boxes are deterministic code; grey boxes call an LLM. Each LLM reply is validated before the next build stage uses it. Ask also reads the parsed facts, the code and git history.")

Here's what happens when FlowMap builds a snapshot of one commit. First, with no LLM at all, Python's
`ast` reads the files at that commit and records each function's call sites in order, with the `if`,
`try` or loop they sit in, the exceptions it raises and catches, its exit codes, responses and writes,
and the program's entry points. Each call edge is tagged `static` or `heuristic`, and calls it can't
resolve are listed instead of silently dropped. (JavaScript and TypeScript get the same facts through
tree-sitter, as early support.)

Then come six small LLM calls, one per build stage: what kind of program this is and where it starts,
framework calls the parser can't follow, how to group functions into stages and steps, labels, which
failures to draw, and which data to track. In the chart, each distinct response or exit code becomes
its own **ending**. Every reply is checked before the next stage sees it: each id must exist in the
facts, and each cited file:line must exist at that commit. Problems are fed back to the model once, and
whatever is still wrong after that is repaired in code (a bad citation stripped, an unknown id
dropped), or the build fails with a report. Repair, not retry.

For the next commit, FlowMap doesn't start over. Given the previous snapshot with `--prev`, it keeps
the ids and earlier choices and asks the LLM only about functions that are new or changed. That's what
makes a diff mean something: because the same function keeps the same id, the viewer can compare two
snapshots by id, with no LLM, and list the paths, endings and failures a PR added or removed, and what
it renamed. Figure 2 shows it on a PR that adds paying with a gift card to flowmule, a small test
program I'll come back to below. Adding a PR head on top
of an existing base took 1 to 4 calls, <span>$0.002–0.034</span> and 9 to 25 seconds.

Two more pieces came later. **Ask** is a small bounded agent for questions in plain language: at most 3
research turns with 16 read-only tools, then one answer, capped at 10 LLM requests, 60 seconds and
<span>$0.10</span>, with every file:line it cites checked in code before it's shown. And every run logs
its wall time per stage, plus the model, tokens, cost and latency of each call, which is where every
cost in this post comes from.

![FlowMap's step-level chart of flowmule's checkout at PR #15's head, compared with its merge base. Five steps run top to bottom from cli.main to the ending Order placed, exit 0. Two steps carry change badges: Start the CLI, with 1 new and 4 changed functions inside, and Validate, reserve and charge, with 3 new and 2 changed inside, where the PR's gift-card route was added. Dotted failure arrows lead from Validate, reserve and charge to Invalid cart (exit 2), Out of stock (exit 3) and Payment declined (exit 4), and from Fulfil and confirm order to Fulfilment error (exit 5).](fig-pr15.svg "Figure 2. What a reviewer sees for PR #15, which adds a gift-card payment route. Badges mark the steps the PR changed, compared with its merge base rather than today's main; failure paths are dotted and end in their exit codes. The Changes tab lists the added path.")

### Cheap models failed quietly

To keep the cost down, I picked a model per build stage. Each candidate answered the reference model's
exact input, I scored it against the reference, and the cheapest one that passed got the stage. Four
of the six stages ended up on models that cost <span>$0.001–0.003</span> per call. Their mistakes were
mostly mechanical, like an unknown id or a broken citation, and those are exactly what the validator
catches and code repairs for free.

Grouping was different. The cheap models' groupings were structurally valid and badly wrong. On httpie,
the `standard` model agreed with the reference at a step pair-F1 of 0.12 (the share of function pairs
one grouping puts in the same step that the other also puts together), and `gemini-3.5-flash-lite`
scored 0.00 on flowmule, both with zero retries, because nothing the validator checks could see the
problem. It was my Assignment 2 agent all over again, whose own checks happily passed its wrong
answers: a check only catches what it can see. So grouping stayed on `claude-opus-5.5`, which made it 68–95% of a cold build's cost. That
decision rested on less evidence than I thought, and it comes back later.

<div class="tips-box" style="background: var(--surface); border-left: 3px solid var(--crimson); border-radius: 4px; padding: 0.25rem 1.25rem; margin: 1.5rem 0;">

### Tips from building it

**Draw the answer by hand before you generate it.** A hand-made target gives you the output format, a
viewer to judge it in, and ground truth for later, before you spend a single LLM call.

**Let code produce the facts, and the model make the judgements.** Anything a parser can say, the model
shouldn't. Then every id and citation the model returns can be checked against the facts, and most of
its mistakes can be repaired in code instead of retried.

**A validator only catches what it can see.** Structural checks are great for mechanical errors and
blind to a wrong judgement in a valid shape. Know which stages your validator actually covers before
you hand them to a cheaper model.

</div>

## I wrote my own test, and passed it

To score "what did this PR change?", I needed PRs whose right answer was written down. Real projects
don't come with that, so I wrote one: **flowmule**, a checkout command-line program of about 1,000
lines, with PRs that add, remove and rename paths and failures. Its PRs #12–#16 became my development
set. I also picked two real commits, H1 in httpie and R2 in linkding, as a check on real code. And
because I knew I'd be tuning against those flowmule PRs, I wrote five more, #17–#21, as a **held-out**
set: their right answers were fixed before FlowMap had ever seen them, and nothing was tuned on them.

The tasks:

- **T1, PR flow-change detection (the main task).** For the flow from a given entry: which success
  paths and failures did the PR add or remove, and which functions did it rename? For PR #15, for
  example, the answer is one added success path: paying with a gift card. Each truth item has anchor
  strings, and a predicted item matches if its text contains one. I report micro-F1 (pooled over
  all items of all PRs) and the number of **exact** PRs: every category right, with no false positive.
- **T2, call-edge accuracy:** the 20 call pairs from my httpie hand trace. Every false positive was
  checked against the source and labelled "real call, not in the trace" or "wrong".
- **T3, endings:** how many of the 6 ways flowmule's checkout can end a tool names, correctly marked as
  success or failure.

The baselines were the four call-graph tools, with a rule I wrote before the runs to turn two call
graphs into path changes (an added call edge from an existing caller is a new path; an edge into an
exception class is a failure); `claude-opus-5.5` with the source, the diff and my definitions of path,
failure and rename; and FlowMap's own facts with the same call-graph rule, as an ablation.

T1 to T3 are mechanical, and none of them asks whether a person actually understands code faster with
FlowMap. So I also asked a software engineer at a large tech company to learn one thing three ways:
how FlowMap's own generation workflow turns a repository into a map. He did it by reading the commits
and code by hand with no AI, with his AI tool of choice (Claude Code), and with FlowMap's map of its
own build flow. The measure was roughly how long it took him to get a full grasp of the flow at a mid
to high level, and what he understood at the end.

For the automated tasks, I froze the code at commit `0369baf` for the final runs and ran every build
cold, from a separate git worktree with an empty LLM cache, one build at a time. FlowMap and the model
got three trials of everything; the call-graph tools are deterministic (a second run gave
byte-identical output). All three tasks are scored mechanically, with no LLM judge. Costs are at list price, because the course's router
discounts repeated prompts, and a hard cap of <span>$15</span> was checked before every build. It all
ran on one AWS VM with 4 vCPUs and 15 GiB of RAM, on 2026-12-06.

I fixed the tasks, metrics, matching rule, call-graph rule, trial counts, ablations and budget in
advance. A few things changed afterwards, and I'd rather list them than have you find them:

- Two clarifications before the final tables: an equivalent entry point for H1, and the T2 pair count
  (19 to 20).
- code-review-graph was added as a fourth call-graph tool after the main comparison.
- One planned ablation, retry without repair, was never run, because repair can't be switched off
  without code edits.
- The first set of held-out PRs I wrote for a timed by-hand study was retired before anyone ran it,
  because I had read summaries of its PRs. Its replacement, #17–#21, became my only held-out set.

## A perfect score, and then the held-out PRs

After six rounds of fixes to the generator, FlowMap was exact on all five development PRs, in three of
three samples: F1 1.00. The frontier model scored 0.97. For a while I had a table that said my tool
matched the strongest baseline at less than half the cost.

Then I ran the held-out PRs. FlowMap scored 0.60, with 1 of 5 PRs exact, the same in 3 of 3 builds. The
model scored 1.00, 5 of 5, in 3 of 3 trials (Figure 3). FlowMap's precision was 1.00 and its recall
0.43: what it reported was right, and it missed more than half of the changes. It still beat the three
call-graph tools scored on these PRs on F1 (at most 0.44), but two of them, PyVisualizer and code2flow,
got more PRs exactly right (2 of 5 each).

![Two dot plots of T1 micro-F1 from 0 to 1, one row per tool. Development set, flowmule PRs 12 to 16: FlowMap 1.00 with 5, 5, 5 exact of 5; opus-5.5 direct 0.97, range 0.95 to 1.00, with 5, 4, 4 exact; PyVisualizer 0.67 with 2; pyan3 0.67 with 2; code2flow 0.63 with 2; FlowMap facts only 0.74 with 2. Held-out set, PRs 17 to 21: FlowMap 0.60 with 1, 1, 1 exact; opus-5.5 direct 1.00 with 5, 5, 5; PyVisualizer 0.44 with 2; pyan3 0.27 with 0; code2flow 0.40 with 2; FlowMap facts only 0.40 with 1.](fig-main.svg "Figure 3. T1 on the development PRs, top, and the held-out PRs, bottom, with the generator at round 6 (990f2dd), the last version scored on the held-out set. One marker per trial. Square brackets give the mean with its minimum and maximum over trials.")

The thing is, I had predicted this myself. Before building the evaluation, I wrote down
the lessons from the assignments I wanted to apply, and one of them was that a dev set has to fail the
way the real thing does: in Assignment 3 my local tasks were solved 16 of 18 times, and in Assignment 4
the same agent solved 76% locally against 27% on the leaderboard. flowmule was written by me, its truth
was written by me, and every fix in those six rounds was a fix against it. A perfect score on it said
more about how well I had fitted it than about the tool.

The two real commits told the same story more quietly. The model found both changes unaided. FlowMap
found them only after I fixed the generator against them. For R2, the fix gave each distinct response
its own ending, and replaying the same LLM answers through the code before and after the fix takes R2
from 0 of 3 to 3 of 3. That shows the fix works, but it also turned H1 and R2 into development cases,
so they can't tell me how FlowMap does on changes it hasn't seen.

Why does FlowMap miss on the held-out PRs? I don't know yet, and that's deliberate. The per-PR
breakdown, and the frozen code's own held-out score from the final run, are sealed for a separate
timed study on these PRs, whose planned participant (me) must not see them first. So this post can say how much FlowMap
misses on unseen PRs, but not why.

### One bad draw carried forward

The numbers above are from the round-6 generator, the last version scored on the held-out PRs. Then I
froze the code at `0369baf` and re-ran everything else cold, three times, and that added one more
surprise. On the development PRs the frozen code scored 0.89, not 1.00: two trials were perfect and one scored 0.67. That trial had a single cause. At the first
commit, the failures stage (`claude-haiku-5.5`) drew one failure ending instead of four, and the sticky
choices that make diffs clean kept that pick for the next three commits. It cost two PRs and half of
T3. I drew the same request 20 more times and got all four endings every time, so the draw is rare.
But nothing in the pipeline checks that the drawn endings cover the exceptions the facts can reach,
and a check like that would have caught it. Sticky choices are only as good as the first draw.

Here's everything in one place:

| | FlowMap (`0369baf`, 3 cold trials) | opus-5.5 asked directly (3 trials) | Best call-graph tool |
|---|---|---|---|
| T1 development PRs #12–#16: micro-F1, PRs exact | 0.89 [1.00, 1.00, 0.67]; 5, 5, 3 of 5 | 0.97 [0.95–1.00]; 5, 4, 4 | 0.70 (code-review-graph), 2 of 5 |
| T1 real commits H1, R2 (development) | R2 exact 3 of 3; H1 found 2 of 3, exact 1 of 3 | both found 3 of 3 (one extra failure on R2 each time) | 0 of 2, every tool |
| T1 held-out PRs #17–#21 (round 6, `990f2dd`) | **0.60**, 1 of 5 exact, in 3 of 3 | **1.00**, 5 of 5, in 3 of 3 | 0.44 (PyVisualizer), 2 of 5 |
| T2 call pairs, httpie: F1 | drawn chart 0.69 [0.67–0.71]; facts underneath **0.93** | not asked | 0.74 (pyan3) |
| T3 endings named (of 6) | 6, 6, 3 | 6, 6, 6 | 0 (no notion of an ending) |
| List $ for the 5 development PRs | 0.166–0.169 (9 snapshots, cold) | 0.407–0.410 | 0 |
| Wall time for the 5 development PRs | 138–156 s | about 32 s | 1–11 s |

Square brackets give the per-trial values, or the minimum and maximum over trials. code-review-graph
was added after the main comparison; its held-out score is sealed with the per-PR detail, so the
held-out row's best tool is from the other three.

## Where it does pay off

FlowMap lost on accuracy to the model, but not on everything. Where it wins is about what an answer
costs, whether it stays, and what it shows that other answers don't.

Cost is the clearest win. The development chain cost less than half of what the model did, and once a
project is mapped, each new PR is cheap: adding the five held-out PR heads to an existing base took 7
calls and <span>$0.020</span>, against <span>$0.350–0.352</span> for asking the model about the same
five (Figure 4). It is slower, though. A cold chain of nine snapshots takes 138–156 seconds, against
about 32 seconds for the model's five answers, and a further PR head takes 9–25 seconds against 4–9 for
one model call.

The layers above the facts earn their keep. FlowMap's own facts, put through the same call-graph rule
as the baselines, score 0.70 on the development PRs (2 of 5 exact), against 0.89 with the LLM stages on
top. The call-graph tools have no notion of an ending and name none of flowmule's six; FlowMap named
all six in two of three trials (a small mechanical proxy, not a user study). And the facts themselves
are good. The drawn chart hides helpers by design, so its call-edge F1 (0.69) is a little below the
call-graph tools' (0.71–0.74), but the facts underneath it score 0.93, the best of every output: 19 of
the 21 call edges they predict are in my hand trace, and the other 2 are real calls the trace leaves
out.

The map also holds still, which a diff needs. Rebuilding PR #16's head without `--prev` dropped its id
overlap with the base from 0.94 to 0.78 and added 4 spurious failure changes (1 trial). Three cold
builds of one commit agree at step pair-F1 0.99 [0.98–1.00] on flowmule and 1.00 on linkding (httpie is
another story, below). And Ask makes the map something you can question: on 12 questions over 3
trials, 33 of 36 answers were judged correct by an LLM judge, and 35 of 36 on a re-check against the
code (done by a Claude Code agent, not by me). A question cost about <span>$0.025</span> with a median
of 10.9 seconds, and 126 of 128 citations passed the check. Ask has no baseline yet.

![Two scatter plots with T1 micro-F1 on the vertical axis. Top, LLM cost in US dollars at list price for the 5 PRs of a set: FlowMap 0.156 to 0.160 for 9 snapshots built cold, at F1 1.00 on the development set, and 0.020 for 5 PR heads on an existing base, at F1 0.60 on the held-out set; opus-5.5 asked directly 0.407 to 0.410 on the development set and 0.350 to 0.352 on the held-out set, at F1 0.95 to 1.00; call-graph tools at zero cost, F1 0.63 to 0.67 on the development set and 0.27 to 0.44 on the held-out set. Bottom, wall time in seconds: FlowMap 169 to 174 on the development set and 64 on the held-out set; opus-5.5 31.5 to 32.6 and 23.5 to 25.1; call-graph tools 1.0 to 3.2 on the development set, not timed on the held-out set.](fig-cost-time.svg "Figure 4. Cost, top, and wall time, bottom, against T1 F1, at round 6. Open markers are the development set, filled markers the held-out set. FlowMap's two points are not like for like: nine snapshots built from nothing, or five heads added to an existing base. The frozen code's development chain costs $0.166–0.169 and takes 138–156 s.")

### One engineer, three ways to learn FlowMap

The human comparison is where FlowMap looked best, and also where the evidence is thinnest. By hand,
reading the commits and code with no AI, it took the engineer at least 15 minutes to get a full grasp
of how a map is generated at a mid to high level. With Claude Code it took him about 5 minutes: he
understood the forward flow of the project, which big components there were, and the high-level idea
of what each one did.

With FlowMap, in about the same 5 minutes, he understood everything he had with Claude Code, plus two
things he hadn't: how the data is transformed along the way, and the failure paths and error handling.
He said this made it abundantly clear how and where problems could show up, and what they might look
like. That's exactly the part the call-graph tools can't draw and his Claude Code session didn't
surface, and it's the part I built FlowMap for.

It's one person, one task and one codebase, though, and he did all three on the same code, so
whichever way came later started with what the earlier ones had taught him. I read it as a promising
signal about what FlowMap adds, not as a measured speed-up.

## I trusted one sample again

Remember the grouping model? I had kept `claude-opus-5.5` because, from single samples, no cheaper model
came within opus's agreement with itself. In the final re-run I finally gave a cheaper model,
`gpt-6.1-terra`, three trials of its own (ablation b below). It tied opus on every task: T1 1.00 in 3 of
3 (opus's one bad trial came from the failures stage, which both arms share) and T3 6, 6, 6. It was 2.2
times cheaper per chain and 5 times cheaper per cold httpie build. And it was *more* stable on httpie,
where opus wasn't: three cold opus builds of the same httpie commit agreed at only 0.21 [0.14–0.32]
step pair-F1, against 0.68 for terra.

The httpie number had fooled me once already. In round 6, a single pair of opus builds had agreed at 0.85, and I had
counted that as a stability gain (Figure 5). Three cold builds put it back at 0.21. The gain was one
lucky pair. That's the noise lesson from Assignment 3, which I wrote at the top of my lessons file,
learned for the third time.

![Dot rows comparing round 4, open markers, with round 6, filled markers. Grouping agreement as step pair-F1: flowmule 0.63 to 1.00, httpie 0.39 to 0.85 on one pair, linkding 0.61 to 1.00 on one pair that is not like for like. Call-edge F1 of the drawn httpie snapshot: 0.78 to 0.72. Wall time of a cold chain of 9 snapshots: 125 to 171 seconds. LLM cost of that chain at list price: 0.139 to 0.158 US dollars.](fig-round6.svg "Figure 5. Before and after generator round 6, from single pairs for httpie and linkding. Three cold builds of the frozen code put httpie back at 0.21 and linkding at 1.00: the httpie gain did not hold.")

Here are all four ablations I planned, including the one I couldn't run:

| Ablation | What was removed | Result | Trials |
|---|---|---|---|
| (a) no `--prev` | sticky ids and reused choices, for PR #16's head | id overlap with the base 0.94 → 0.78; 4 spurious failure changes; success items still right | 1 |
| (b) cheaper grouping model | `claude-opus-5.5` → `gpt-6.1-terra` for grouping | T1 tie (1.00 in 3 of 3); T3 6, 6, 6; **2.2× cheaper** per chain (<span>$0.069–0.083</span> list); httpie grouping **more stable** (0.68 against 0.21) and closer to the hand trace (step 0.72 against 0.24); flowmule a little less stable (0.94 against 0.99) | 3 |
| (c) deterministic only | every LLM stage | no chart exists; the facts with the call-graph rule: T1 F1 0.70, 0 of 2 real commits; T2 0.93 | deterministic |
| (d) no repair, retry only | deterministic repairs | not switchable without code edits; not run | – |

I didn't change the default after the code freeze, so every other FlowMap number in this post is on
opus.
Switching grouping to terra is the first change I'd make.

<div class="tips-box" style="background: var(--surface); border-left: 3px solid var(--crimson); border-radius: 4px; padding: 0.25rem 1.25rem; margin: 1.5rem 0;">

### Tips from evaluating it

**Hold out before you believe.** Fix a test set nobody tunes on, write its answers down before you run
anything, and don't let a perfect score on your development cases into your head until the held-out
one is in. If you wrote the test yourself, assume you fitted it.

**Three samples before any decision.** My model choice and my "stability gain" both came from single
samples, and three trials overturned both. If a choice is going to stick for the rest of the project,
it deserves more than one draw.

**Check that a sticky choice deserves to stick.** Reusing earlier choices is what makes diffs clean,
and it's also how one bad draw spreads to every later commit. Validate the first draw against the
facts before you carry it forward.

**Put a person in front of it.** My mechanical scores told me where FlowMap loses; one engineer
showed me where it actually helps. A metric only measures what you thought to score.

</div>

## Limitations and threats to validity

Every number above comes with caveats, and these are the ones I'd want to know as a reader:

- **The truth is self-made.** flowmule, its PRs and their truth, including the held-out ones, were
  written inside this project with the same AI-assisted workflow that built FlowMap. The held-out set
  is five PRs on one small repository. A development agent glimpsed three lines of the held-out truth
  during one experiment; the change it made is opt-in and was off in every measured build.
- **Small samples.** Three cold trials for FlowMap and for the model, one for the no-`--prev` ablation.
  One bad draw in 15 PR answers moved the development F1 from 1.00 to 0.89, which is why I report the
  spread and not only the mean.
- **The comparison rules are mine.** The call-graph diff rule and the anchor matching were written
  before the runs, but a different mechanical rule would move the baselines. Anchor matching is lenient
  on wording; every verdict is in the raw results for checking.
- **httpie and linkding were used during tuning.**
- **The LLM judge for Ask is inconsistent.** Regrading 11 unchanged answers flipped 2 verdicts, and in
  the first run it was wrong on 3 of 10 re-checked verdicts, always too strict.
- **FlowMap's map of itself hides its own LLM calls.** It was built before the resolver used type
  annotations, hides two of its LLM build stages, and draws no LLM boundary.
- **Scope.** One entry point and one scenario per chart (a project can have several flows), and calls
  on objects of unknown class are tagged `heuristic` or left out. JavaScript and TypeScript support is
  early: built end to end on one real repository (a React, Firestore and Python app), with Next.js and
  Express tested only on small fixtures. Every number in this post is on Python.
- **Not tested:** the viewer across browsers, and onboarding a repository straight from github.com.
- **The human comparison is one engineer.** One person, one task (FlowMap's own build flow), all three
  ways on the same code, and approximate times. It shows what FlowMap surfaces, not a measured
  speed-up. The map he used is also FlowMap's map of itself, which hides its own LLM calls (above).
- **The timed by-hand study on PRs wasn't run.** The planned comparison on the held-out PRs (two tasks
  by hand, two with FlowMap) is prepared but wasn't run before this deadline, and as
  designed it has one participant, who also wrote the tool. So there's no measurement yet of whether
  FlowMap saves a reviewer time on a PR.

## Did I reach my goal?

My goals come from my pitch, written before any code, and are restated in my proposal. I claim the 75% goal in full and most of the
100% goal.

- **75%: a working end-to-end prototype with baseline measurements.** Reached. FlowMap builds and diffs
  snapshots of four repositories, and I measured it against four call-graph tools and a frontier model,
  with three cold trials, a held-out set and three ablations, plus one engineer's comparison of
  learning a codebase by hand, with Claude Code and with FlowMap.
- **100%: the full plan and its success test.** Mostly reached. The plan is built: LLM-named groups, an
  incremental build per commit with stable ids, and the PR overlay with a timeline. The edge test is
  met: on the httpie trace, 19 of the 21 call edges FlowMap predicts are in the trace and the other 2
  are real calls the trace leaves out, so none was wrong (and the rule "wrong edges are mostly tagged
  heuristic" had nothing to apply to). The flow-change claim against the call-graph tools is met: T1
  F1 0.89 against at most 0.70 on the development PRs, 0.60 against at most 0.44 on the held-out PRs
  (for the three tools scored there), and T3 6 of 6 against 0. The cost claim is met: FlowMap is cheaper than asking the frontier model.
  One part is not met: the pitch's "a timeline step shows a flow change I hadn't noticed" was never
  recorded.
- **125%: TypeScript, and questions answered from the map.** Built, but early: JavaScript and
  TypeScript work end to end on one real repository and aren't evaluated, and Ask has no baseline.

Beating the frontier model on accuracy was never one of my goals, and FlowMap doesn't. But on unseen
PRs it scores 0.60 against the model's 1.00, and that's the result that matters most to a reviewer, so
it's the one I put first.

A lot changed since the pitch. The single offline HTML file became a local server with a modular
viewer. The agent that would resolve uncertain call edges and name clusters became six single LLM calls
with validation. Chat was a non-goal, and then a bounded Ask agent turned out to be the natural way to
question a map. The success test was extended into T1 to T3 and a held-out set. linkding and flowmule
replaced bottle as test repositories, and JavaScript and TypeScript came in late, after I tried FlowMap
on my own web app, whose main feature lived in a React frontend.

## Conclusion

I started from the claim that code now arrives faster than people can read it, and building FlowMap
with agents only made me more sure of it. What I'd say now is that the answer to fast code isn't simply a faster answer. On accuracy, the faster
answer won: a frontier model asked directly found every change on PRs it had never seen, and FlowMap
found less than half. What FlowMap adds is an answer that stays. A reviewer gets the paths and
failures a PR adds or removes, every arrow cites a file and line that was checked, it costs less than
half as much, and the map is still there to compare against the next commit. The one engineer who
compared it with Claude Code put the difference in his own terms: the failure paths showed him how and
where problems could show up.

The numbers taught me more than the tool did. Every time I believed something too early, it came from
the same place: a score on cases I had built, or a choice made from one sample. The perfect development
score, opus for grouping, the httpie stability gain, and even the one bad failures draw, which the
pipeline itself trusted and carried forward. None of these were bugs in the code. Each was a number,
or a draw, trusted before it had earned it. I'd written "measure noise first" and "hold out a test set" at the top of my lessons file
before I started, and I still had to learn both again. At this velocity, that's the habit that matters:
distrust a single good number, and check claims against the code rather than against another model's
opinion.

If I keep going, the next steps are clear: switch grouping to terra, add a check that the drawn failure
endings cover what the facts can reach, run the timed study on PRs with more than one engineer, and
then open the sealed held-out breakdown to find out why FlowMap misses what it misses.

## Trying FlowMap

There's no public demo, and the code isn't public. If you'd like to try FlowMap on your own
repository, or see the evaluation data behind these numbers, please contact me.

Everything in this post is recorded: the raw output of every run (snapshots, run reports, model
replies, baseline call graphs), the exact commits of every target repository, the scripts that score
the runs and draw Figures 2–5, and every LLM call with its cost. The scored tables can be regenerated
from that raw data with no API key and no LLM calls, and on a second machine (Fedora 43, Python 3.12,
Node 22) that reproduced every score in this post unchanged; only timings and file paths differed.

## AI use

I built this project by directing Claude Code, mostly Claude Opus 5.5. A main session planned the work
and handed each piece to subagents, which wrote the code and tests, ran the evaluation, made the
figures, and drafted the documents, this post included.

What I did myself: I wrote the pitch and chose the problem. I made the decisions recorded as agreed in
the design document: never run the analysed code; a modular viewer instead of one HTML file;
hard caps on LLM calls, with every call logged with its cost; and one LLM call per build stage in
production. I tried FlowMap on my own web app, which is why the Data panel now follows in-memory
objects and why JavaScript and TypeScript were added. I set the feature freeze, made the poster
decisions, and reviewed the results and this post.

Where it helped: speed, and thoroughness. The work an agent did cheaply is exactly the work I would
have cut under time pressure: a held-out set, repeated cold trials, a cost ledger, and per-PR
diagnoses.

Where it misled me, and how I caught it: the perfect score on the development PRs suggested FlowMap
generalised; the held-out PRs showed it doesn't (0.60). Keeping opus for grouping rested on single
samples; three trials of the cheaper model overturned it. The stability gain on httpie came from one
lucky pair; three cold builds put it back at 0.21. The LLM judge for Ask was wrong on 3 of 10 verdicts
that were re-checked against the code. And the design documents sometimes described intended behaviour
as built, such as a call cap and an `audit` command; reading the code against the documents caught
these. The common defence was the same each time: distrust a single good number, hold out data, repeat
runs, and check a claim against the code, not against another model's opinion.

What it cost:

- **LLM calls by FlowMap itself:** 1,630 real calls and about <span>$24.1</span> at router prices,
  logged per call. Up to the cost ledger's cutoff: 1,037 calls and
  <span>$18.21</span>, of which <span>$13.18</span> was for the generator, <span>$1.96</span> for Ask
  and <span>$3.07</span> for the first evaluation; opus grouping calls were 16% of those calls and 62%
  of the money. After that, from the call logs: 593 calls and <span>$5.90</span>, of which 276 calls
  and <span>$1.67</span> were for the final re-run and the rest for later development (JavaScript and
  TypeScript, endings per response, the data tracker).
- **Claude Code, from this project's session logs:** 6,866 model responses,
  with 7.1 million output tokens and 1.3 billion input tokens read from the prompt cache (20.5 million
  written to it).
