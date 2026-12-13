---
title: "Bisect: a research copilot for tuning agent harnesses without fooling yourself"
date: 2026-12-08
authors: ["Aisha Ahmed"]
summary: "Bisect is an overnight copilot that tunes my coding agent's harness one change at a time on Terminal-Bench 2.0 and only keeps changes that beat run-to-run noise. It proposed 23 versions and ended up keeping none. Out of curiosity, I then tested the strongest-looking version on the held-out set: it did not lose there, but its +4 solves cannot be credited to its change."
tags: ["agents", "evaluation", "terminal-bench"]
toc: true
mermaid: true
draft: false
cover: "fig_pareto.svg"
coverInBody: true
---


## The problem

### Tuning by hand: you are the human API

Tuning an agent harness (the prompts, tools and control logic around a model) is mostly waiting, then relaying. The eval runs on its own, but someone has to wake up, read the results, hand them to an AI assistant, and decide: real gain, or luck? That someone is you, **the human API between your results and your agents.**

That was me all semester. I would pile several edits into one run, look at the score, and keep whatever went up. When the score moved, I couldn't tell which edit moved it, or whether anything moved it at all.

### Tuning automatically: the tuner takes your seat

Automated tuners such as [Meta-Harness](https://arxiv.org/abs/2603.28052) and [Agentic Harness Engineering (AHE)](https://arxiv.org/abs/2604.25850) cut the human out by putting a model in the tuner's seat. Each round, a proposer model reads the harness code, past scores and run traces, writes a new version, and runs it on the benchmark; the best version survives and the loop repeats. Meta-Harness searches an archive of every version it has tried. AHE makes each change predict which tasks it will fix, and rolls back the ones that miss.

But no human is in the loop, they only try to push one benchmark score up, one round can change many things at once, and versions are tuned and reported on the same tasks. So luck can pass for progress.

### Bisect: a tuner you can steer, and trust

Bisect keeps the automated loop but puts me back in charge of the direction, and makes every result traceable. It runs in three modes:

- **AUTO:** Bisect drives, with no input from me.
- **FOCUS:** I set the objective (`--focus "solve more"`), and a reviewer pushes back with evidence if the data disagrees.
- **MANUAL:** I bring a hypothesis ("try X"); it plans the experiments, runs them as single changes, and records the verdict.

The gaps it addresses:

- **Single-variable changes:** one diff per version, so every change in solves, time or cost maps to one commit (ablation by construction).
- **Objective steering (FOCUS):** a focus I set conditions the proposer; a reviewer checks the focus against the data and pushes back with evidence.
- **Hypothesis testing (MANUAL):** hand it an idea and it tests it as single-variable changes.
- **Mechanism-checked attribution:** each change logs a marker when it fires; a fail→pass flip counts only where it fired, and the rest is noise.
- **Contamination-free evaluation:** 69 held-out tasks are hidden from the proposer and run once; the judging rules are frozen before results.
- **Auditable ledger:** every version stores its commit, diff, raw results and script-recomputed scores, so any claim traces back to evidence.
- **Bring your own harness:** it tunes your existing agent code, not a tuner's built-in framework.

The question this post answers: **can a copilot propose harness changes for my own agent and decide which ones to keep, without being fooled by noise?**

## Design

Bisect wraps my agent (about 3,000 lines of Python, changed only by Bisect's proposals) and runs this loop overnight:

```mermaid
flowchart TD
    A([run, optional --focus]) --> B{Budget and time left?}
    B -- no --> Z([Write REPORT.md + EVIDENCE.md])
    B -- yes --> C[Build workspace:<br/>current agent, practice traces,<br/>rejected versions, board, focus]
    C --> D[Propose: Claude Opus 5.5 with file tools only<br/>writes candidate code + manifest]
    D --> E{Validate: transcript audit,<br/>held-out check, exactly 1 change,<br/>model-family rule, compiles}
    E -- fail --> I[Mark invalid, keep on board] --> L
    E -- pass --> F[Smoke test on 1 practice task]
    F -- crash --> I
    F -- ok --> G[Evaluate on 20 practice tasks,<br/>1 trial each, 7 at a time]
    G --> H{Decide vs current best}
    H -- keep --> K[New best = candidate]
    H -- inconclusive / reject --> R[Revert; traces shown<br/>to the next proposal]
    K --> L[Record flips, per-task times,<br/>checked manifest, board]
    R --> L
    L --> B
```

*Figure 1. One Bisect iteration. Every version, including invalid and rejected ones, stays on the board.*

**Taken from Meta-Harness:** the propose → validate → smoke → evaluate → record loop, and its proposer instructions, rewritten for my agent's parts. I changed the sandbox to local Docker, used 1 trial instead of 2, and replaced its "keep the best pass rate per task" frontier with a board of every version plus a dominance rule.

**Taken from AHE:** the change-manifest format and the idea of checking predictions against task-level results, re-implemented and limited to exactly one change. Its generic components were replaced by my agent's real parts (system prompt, self-check, turn loop, task life cycle, and so on).

**Added in Bisect:**

- **The keep rule.** A candidate is kept if it solves more tasks and is not slower. "Slower" is judged per task: most tasks must get faster. If solves are within 1 of the current best, it also needs zero pass→fail flips.
- **Counting only where the change fired.** Each change logs when it runs. A task that flips without the change running is treated as noise, not credited to the change.
- **Frozen rules and confirmation reruns.** The rules are hashed before a run so the goalposts can't move, and a gain has to be confirmed on rerun.
- **The held-out lock.** Every data read goes through a path check, the proposer has file tools only in a separate workspace, and after every proposal its transcript is audited for any path outside that workspace.
- **Focus and pushback.** `--focus` passes my direction to the proposer, and a reviewer checks the focus and pushes back before the run. A focus may name a task as evidence, but the change itself must stay general.
- **A model-family rule.** The copilot may route agent turns to a stronger model only from the agent's own course model family (`standard`, and `expert` with dollar caps).
- **Budget and time guards.** Before every iteration Bisect checks the worst-case cost against a spend floor and a stop time, and stops itself cleanly if either would be crossed.
- **A two-layer morning report:** a short `REPORT.md` to read over coffee and a full `EVIDENCE.md` with every flip, time and manifest.

## Evaluation method

- **Benchmark:** Terminal-Bench 2.0, 89 tasks, run with Harbor on a 16-vCPU AWS machine with local Docker.
- **Split:** 20 practice tasks drawn with a fixed seed (2680); the other 69 are held out and run once at the end.
- **Agent model:** the course's `standard` model, plus the `expert` model when a version routes turns to it.
- **Baseline:** my agent baseline: the unchanged agent (v000), run once on all 89 tasks at the start of the project. It solved 11/20 practice and 24/69 held-out tasks (35/89). Every comparison in this post is against this run. It was not rerun alongside the held-out test at the end.
- **Metrics:** tasks solved; agent time per task, with time spent waiting on API retries subtracted; cost from the course API's own per-reply charge.
- **Protocol:** one trial per task, 7 tasks at a time.
- **Runs:**
  - **Run 1:** no focus, 10 proposals.
  - **Run 2:** focus on "when should the agent switch to the expert model", 13 proposals.
  - **Held-out:** the version I chose, on the 69 held-out tasks.

**Why the keep rule needs to be strict.** I ran the unchanged agent on the practice set four times. It scored **11, 11, 9 and 10 out of 20**. A 2-solve swing happens with no change at all, so a tuner that keeps any +1 or +2 would be keeping noise. Bisect's rules are built around that number.

## Results, part 1: what the tuner decided

![Two panels plotting solves out of 20 against total agent time in hours for every evaluated practice version, run 1 on the left and run 2 on the right. The baseline is a blue square, v014 an orange star, the kept v010 an aqua diamond, other versions grey.](fig_pareto.svg)

*Figure 2. Solves vs agent time for every evaluated practice version, one panel per run.*

**What worked:**

- **It ran unattended.** Over two nights Bisect proposed 23 versions of my agent and evaluated the 16 that passed its guards (7 were invalid and never run), and stopped itself on its budget and time limits.
- **Every version held exactly one change**, so every result on the board traces to a single cause.
- **The guards worked.** The transcript audit caught one proposal that read a file outside its workspace and marked it invalid before it ran.
- **The focus steered it.** In run 2, every proposal followed my direction and tested a different rule for when to switch to the expert model (after a cut-off reply, after repeated failing commands, after a crash, after long output with no finish, and so on).

**Run 1 (no focus).** 10 proposals:

- 1 kept: v010, a late "these output files are still missing" note. Repeated API errors knocked 5 tasks out of that comparison, so the rule compared the 15 tasks both runs completed: v010 solved 11 of them, the baseline's run-1 evaluation 8.
- 7 inconclusive.
- 2 invalid.

**The tuner then caught its own false positive.** At the start of run 2, v010 was rerun and tied the baseline at 11/20. Its three run-1 gains were all on tasks where its change never fired. Bisect reverted it rather than building on it.

**Run 2 (focus: when to switch to the expert model).** 13 proposals:

- 0 kept.
- 8 inconclusive (counting the v010 rerun).
- 1 rejected: v021, which sends the first 10 turns of every task to the expert model.
- 5 invalid.

Where versions did worse: v012 (10), v013 (8), v018 (9), v020 (9), v021 (9) and v023 (9) all scored below the baseline's 11/20. The hard tasks the focus aimed at, like write-compressor and chess-best-move, never flipped in any version.

**So the tuner ended up keeping none of them.** None of the single changes it tried beat the noise in my agent's own results.

## Results, part 2: my call

The rules kept none of the run-2 versions, so out of curiosity I took the strongest-looking one to the held-out set to see how it would do: **v014**, which had the most solves in run 2 (12/20) and sits at the top of its solves-vs-time curve. The rules had marked it inconclusive.

**v014's change:** after the first reply that gets cut off by the length limit, the rest of the task goes to the expert model, within a USD 0.80 budget per task.

![Bar charts comparing the baseline and v014 on the 69 held-out tasks: solves 24 vs 28, agent time 15.55 h vs 13.60 h, and cost 2.68 vs 6.73 US dollars with the expert share hatched.](fig_heldout.svg)

*Figure 3. My agent baseline vs v014 on the 69 held-out tasks (totals).*

| | Baseline | v014 |
|---|---:|---:|
| Solves | 24/69 | 28/69 |
| Total agent time, 69 tasks (excluding API waits) | 15.55 h | 13.60 h |
| Total cost | USD 2.68 | USD 6.73 (USD 4.66 expert) |
| Agent time per solved task | 38.9 min | 29.1 min |
| Cost per solved task | USD 0.11 | USD 0.24 |

"Per solved task" is the total over all 69 tasks divided by the number solved, so it includes time and cost spent on failed tasks.

- **9 tasks went fail→pass:** adaptive-rejection-sampler, build-pov-ray, extract-elf, feal-linear-cryptanalysis, large-scale-text-editing, overfull-hbox, sqlite-with-gcov, tune-mjcf, video-processing.
- **5 tasks went pass→fail:** compile-compcert, custom-memory-heap-crash, mcmc-sampling-stan, portfolio-optimization, pytorch-model-cli.
- **Net +4 solves**, and total agent time fell about 13% (15.55 h → 13.60 h), with 38 tasks faster and 30 slower.
- **Total cost went up 2.5×** (USD 2.68 → USD 6.73), almost all of it from expert calls.

**What this does and doesn't show.** By Bisect's own rule, a flip on a task where the change never fired is noise. v014's change fired on only 2 of the 9 gained tasks (adaptive-rejection-sampler and feal-linear-cryptanalysis); the other 7 gains came on tasks where v014 ran the same code as the baseline. So only 2 gains can be credited to the change, and a net +4 is within the swing I measured with no change at all. v014 was also a version the rules had marked inconclusive, not one they kept, and the baseline was run at the start of the project rather than alongside it.

The honest reading: **v014 did not lose on the held-out set, but the +4 is not attributable to its change.** Rerunning the baseline on the held-out set in the same window, with several trials, is the next experiment.

## Limitations

- **Small changes can't make a weak harness much better.** One change at a time is great for knowing *why* a result moved, but in my agent no single change was big enough to stand out from a 2-solve noise range on 20 tasks. A weak harness may need bigger, multi-change steps first, which is why "explore, then bisect" is next (see below).
- **One trial per task.** With the unchanged agent ranging 9–11/20 on practice, single runs can't confirm small gains. More trials per task would let the keep rule accept smaller real improvements.
- **The stronger model costs more.** Routing turns to the expert model raised cost without a matching gain on practice, and v014's cost per held-out solve was about twice the baseline's (USD 0.24 vs USD 0.11). Bisect reports cost but doesn't yet use it in its decisions.
- **The proposer's guesses are often wrong.** Its manifests predicted which tasks a change would fix; those predictions came true 5 times out of 37. That is exactly why decisions come from measured results, not from the model's own prediction.

## Proposal goals and what changed


**What changed since the proposal.** After submitting my October proposal, I reflected on the challenges I had run into throughout the semester. In every assignment I tuned my agent by piling several edits into one run and keeping whatever scored higher, and I often couldn't tell which change helped, or whether anything had helped at all. AI-suggested improvements that looked promising failed on the leaderboard for reasons I only found later. And most of my time went to being the human API: waiting for runs, reading the results, relaying them to an AI assistant, and deciding by hand whether a change was a real gain or luck. I realized the tool I actually needed was one that makes *my own* agent stronger while keeping every result trustworthy. So in early December I changed direction to Bisect, told course staff, and set new goals:

| Level | Goal | Reached? |
|---|---|---|
| 75% | An overnight loop that tunes my own agent on Terminal-Bench 2.0 practice tasks, one change at a time, with records written by code (not by the AI) and a locked held-out set | **Yes.** Two overnight runs, 23 versions, every one with exactly one change |
| 100% | I can direct it (focus + pushback), it reports to me in the morning, and its best version is tested once on the held-out set | **Yes, for the tool.** Run 2 followed my focus and the held-out test ran. The result: v014 did not lose on held-out (28/69 vs 24/69), but the gain is not attributable to its change |
| 125% | A manual mode where I propose ideas and it pushes back before spending anything, "explore, then bisect" for bigger steps, measuring a metric before tuning toward it, and a copilot that works for any agent harness | **Partly.** Manual mode, explore mode and measure-first are built on a branch and tested; manual mode was tried on 4 ideas offline. Not yet merged or used in a full run |

What exists now:

- The full overnight loop, with one change per version, the keep rule, counting only where a change fired, frozen rules, the held-out lock, focus and pushback, budget guards, and the two-layer report.
- Two overnight runs and one held-out run.

Built on a branch, next to bring in:

- **Explore mode:** try several changes at once, then bisect (leave one out) to find which change mattered. This is the answer to "small changes can't lift a weak harness."
- **Manual mode:** I propose an idea and Bisect pre-checks it and pushes back before spending anything.
- **Measure first:** before tuning toward a new metric (like cache hit rate), Bisect has to measure it, or build the tool to measure it.

Further out:

- **Self-tuning:** the copilot is a harness too, so it can tune its own proposer.

## Cost

About **USD 99** in total: USD 46.79 for agent runs (course API charges) and USD 52.12 for copilot calls (Claude Code's list-price estimates, which may differ from what the course charged).

## Links

- Repository: private, shared with course staff: [github.com/aisharashidahmed/bisect](https://github.com/aisharashidahmed/bisect). It includes the code, the run ledger and the per-task results.

## AI use

In accordance with the course policy, I used AI to help build Bisect, to help create the figures in this post, and to help refine the ideas in this post.

**What I delegated:**

- **Bisect's code** was written by Claude Code under my direction. I set the design rules (one change per version, the keep rule, counting only where a change fired, the held-out split, budgets and the model-family rule), the focus directions, and every run decision.
- **The candidate agent changes** (v001–v023) were written by Bisect's proposer model, Claude Opus 5.5.

**Where the AI misled me:**

- **The proposer's predictions.** Its manifests predicted 37 task fixes; 5 happened. If I had trusted its explanations instead of the measured flips, I would have kept noise.
- **A false gain that looked real.** v010's run-1 result looked like a clear win until the rerun and the fired-task check showed it was noise.
- **An operational mistake.** During the baseline, Claude Code cancelled a rerun job and then started the tuner on the incomplete baseline. It was stopped after one proposer call, the bad run was set aside, and the baseline was rerun before tuning started.
