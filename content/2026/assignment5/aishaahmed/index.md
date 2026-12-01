---
title: "Notes Between Runs"
date: 2026-12-01
authors: ["Aisha Ahmed"]
summary: "I liked building my coding agent, trying things and seeing what happened. These are five cases I kept coming back to, what I figured out, and what I still want to test."
tags: ["agent-design", "tool-use", "caching", "observability", "testing", "inference-serving"]
draft: false
toc: true
cover: "cover.webp"
coverAlt: "Case board: five case files from CS2680 pinned along one pink circuit trace, each with its stamp (closed, cold case, closed, open, partly solved), a scoreboard reading Aisha 1* : Cases 4, and a pink robot mascot packing a next-season suitcase."
---

<style>
/* Styling only: the site's fonts, text colours and background stay as they are; pink is used for these components. */
.case-teasers{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;padding:4px 2px 14px;margin:1.2rem 0;scrollbar-color:#FF2D95 #FFD1E3;-webkit-overflow-scrolling:touch}
.case-teasers a{flex:0 0 82%;scroll-snap-align:start;display:block;border-radius:12px;overflow:hidden;line-height:0;transition:transform .15s}
.case-teasers a:hover,.case-teasers a:focus-visible{transform:translateY(-3px)}
@media (min-width:700px){.case-teasers a{flex-basis:calc((100% - 28px)/3)}}
.case-teasers img,.case-poster img,.case-closing{width:100%;height:auto;display:block}
.case-poster{display:block;margin:1.2rem 0}
.scoreline{display:inline-block;background:#0B0B0F;color:#fff;font-weight:700;font-size:1.15em;letter-spacing:.02em;padding:.35em .9em;border-radius:10px;border:3px solid #FF2D95;margin:.6rem 0 .2rem}
.scoreline b{color:#FF2D95}
a.pile-btn{display:inline-block;background:#FF2D95;color:#fff!important;font-weight:700;padding:.4em 1em;border-radius:999px;text-decoration:none;margin:.2rem 0 .8rem}
a.pile-btn:hover,a.pile-btn:focus-visible{background:#E0218A}
a.back-btn{display:inline-block;border:2px solid #FF2D95;color:#E0218A!important;font-weight:700;padding:.25em .8em;border-radius:999px;text-decoration:none;font-size:.95em}
.note-body h3[id^="what-i-predicted"]::before,.note-body h3[id^="explanation"]::before,.note-body h3[id^="what-actually-happened"]::before{content:"";display:inline-block;width:.7em;height:.7em;border-radius:3px;margin-right:.45em;vertical-align:.05em;transform:rotate(-8deg)}
.note-body h3[id^="what-i-predicted"]::before{background:#FFD1E3;border:2px solid #E0218A}
.note-body h3[id^="explanation"]::before{background:#fff;border:2px solid #0B0B0F}
.note-body h3[id^="what-actually-happened"]::before{background:#FF2D95;border:2px solid #FF2D95}
.ue-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px;margin:1.2rem 0}
.ue-note{background:#FFD1E3;padding:1rem 1.1rem 1.1rem;border-radius:4px;box-shadow:0 3px 8px rgba(11,11,15,.18);position:relative}
.ue-note:nth-child(even){background:#fff;border:2px solid #FFD1E3}
.ue-note:nth-child(3n+1){transform:rotate(-.6deg)}.ue-note:nth-child(3n+2){transform:rotate(.5deg)}
.ue-note p{margin:0 0 .5rem}.ue-note p:last-child{margin:0;font-style:italic}
.ue-note .ue-title{font-weight:700}
.mini-stamp{display:inline-block;border:2px solid #E11D48;color:#E11D48;font-weight:700;font-size:.72em;letter-spacing:.12em;padding:.05em .45em;border-radius:4px;transform:rotate(-6deg);margin-left:.35em;vertical-align:.1em}
.pile{background:#FFF6FA;border:2px solid #FFD1E3;border-radius:0 12px 12px 12px;padding:.4rem 1.2rem 1rem;margin:2.6rem 0 1.6rem;position:relative}
.pile::before{content:attr(data-tab);position:absolute;top:-1.9rem;left:-2px;background:#FFD1E3;color:#0B0B0F;font-weight:700;letter-spacing:.08em;font-size:.85em;padding:.35rem 1rem;border-radius:10px 10px 0 0}
.exhibit-tag{display:inline-block;background:#FF2D95;color:#fff;font-weight:700;letter-spacing:.08em;padding:.15em .6em;border-radius:6px;transform:rotate(-2deg);margin:.8rem 0 .3rem;font-size:.9em}
.exhibit-cap{font-size:.9em;color:#555;margin-top:.2rem;overflow-wrap:anywhere}
.note-body figcaption{overflow-wrap:anywhere}
.exhibit-log{overflow-x:auto}
.katex-display{overflow-x:auto;overflow-y:hidden;position:relative}
@media (prefers-reduced-motion:reduce){.case-teasers a{transition:none}}
</style>

Five case files from CS2680

Across Assignments 2–5, I built a coding agent, ran it against software tasks, and served its model on a GPU. I liked the process: inspect a failure, try something, see what happened.

<!--more-->

I was learning systems while building one. Sometimes a result answered my question. Sometimes I needed to look more closely at what I had actually measured.

These are five investigations, followed by seven smaller findings I wanted to keep.

<div class="case-teasers">
<a href="#case-1"><img src="teaser-case1.svg" alt="Case 1 teaser: The vanishing notes. Where did the time go? Status: ???"></a>
<a href="#case-2"><img src="teaser-case2.svg" alt="Case 2 teaser: The unused tool. Why wasn’t the agent using the tool I made? Status: ???"></a>
<a href="#case-3"><img src="teaser-case3.svg" alt="Case 3 teaser: The expensive shortcut. What did acceptance buy me? Status: ???"></a>
<a href="#case-4"><img src="teaser-case4.svg" alt="Case 4 teaser: The alibi. Which change deserves the credit? Status: ???"></a>
<a href="#case-5"><img src="teaser-case5.svg" alt="Case 5 teaser: The missing brief. Why was everything finishing so quickly? Status: ???"></a>
</div>

## Case 1: The vanishing notes {#case-1}

I let the server handle fewer requests at once, expecting the run to finish sooner. It took longer. Where did the time go?

<a class="case-poster" href="#evidence-1"><img src="case1-vanishing-notes.svg" alt="Case 1 poster, The vanishing notes: the KV cache is a whiteboard that fits 391K tokens of notes, with some notes half-erased. 25 agents needed 926K, so they kept erasing each other's notes and rewriting their own from scratch: thrashing. Real agent runs: 25 agents (F60B2), cache reuse 16%, median request 47 s; 8 agents (s2_ABC), notes stayed up, cache reuse 93%, median request 2.2 s. Stamp: CLOSED. Links to the evidence pile."></a>

### What I predicted

I thought five requests at a time would give the server some breathing room. I expected cache reuse to rise above 70% and the run to finish sooner.

### Explanation

Comparing the uncapped E1 run with the capped E3 run, cache reuse barely moved: 30.8% to 34.3%. The server queue mostly cleared, but the harness logs showed a median 57.5-second admission wait. Requests were waiting for permission to enter the server.

All 25 conversations were still open. Each repeatedly sent its growing history. Prefix caching lets the server reuse computation for the unchanged beginning of a request, but that saved state occupies limited memory. I had restricted access to the whiteboard while leaving everyone’s notes competing for space.

The capped-run traces showed why gaps between turns mattered. Follow-ups within 30 seconds reused 96–98% of their prompts; later follow-ups reused about 5%. Thirty seconds wasn’t a built-in expiration timer. It was an observed boundary under that workload.

Later, starting from a different baseline, F60B2, I admitted eight active tasks, leaving the rest unopened. The rough budget used the KV cache, which stores attention computations, with a margin for headroom:

$$391\text{K} \times 0.8 \div {\sim}40\text{K} \approx 8$$

A subsequent controlled replay tested the same 1,112-turn trace at concurrency 25 and eight. Reuse rose from 36.7% to 96.4%, and median request latency fell from 32.7 to 4.7 seconds. The replay omitted tool pauses and used fixed response lengths, so it tested serving behavior rather than complete agent performance. The poster shows the real agent runs instead: 16% reuse and a 47.3-second median in F60B2, against 93% and 2.2 seconds in s2_ABC. Those two runs also differed in other harness changes, which is why I lean on the replay for the comparison.

The exact constraint remained open. This hybrid model also used a Mamba-state cache, retaining recurrent state between computations. I hadn’t isolated whether KV capacity or Mamba-state availability was the binding limit.

### What actually happened

The five-request cap made the run 25% longer, with reuse reaching only 34.3%. Capping requests left all 25 conversations competing for cached state, so much of the waiting just moved outside the server. Keeping fewer conversations open worked better. In the controlled replay, changing only concurrency raised cache reuse from 36.7% to 96.4%.

<p class="scoreline">Aisha <b>0</b> : Cases <b>1</b></p>

<p><a class="pile-btn" href="#evidence-1">→ Open the evidence pile</a></p>

Faster requests gave the agent more turns. I still had to find out whether my checks changed what it did with them.

## Case 2: The unused tool {#case-2}

My failing tasks spent a median of 44% of their post-edit time checking their work, so I built a tool to make those checks faster. The agent didn’t use it once. What was I missing?

<a class="case-poster" href="#evidence-2"><img src="case2-unused-tool.svg" alt="Case 2 poster, The unused tool, drawn as a terminal filling the frame. Left: real lines from the submitted A4 harness, commit 3253d0c. From src/prompts.py, the prompt told the agent to check its work by building and rerunning the related tests, and to pass timeout_s=600 for slow builds and test runs; timeout_s is an argument of the bash tool. From src/tools.py, the new check tool, which builds and tests only what changed, was described in the tool schema only. Right: an earlier sign from A2 task 9, v6 run 2, turns 13 to 17: read the test, copy it with bash, read the copy, rewrite line 1 as a named import, run jest with bash. Below it, 309 squares, one per tool call in the four-task smoke run: 308 other tools, 1 find_definition, 0 check. A shrink-wrapped box labeled check(paths?) has a price tag reading 0 calls of 309, while the pink mascot sits with its back to it saying bash, please. Stickers: 44% of post-edit time went to checks (median, 6 failing tasks); 22 checks timed out and whole-repository builds took 70 to 165 seconds; 0 of 21 tasks wrote a checklist right after its reminder; A2 task 9 went 0/3, 0/3, 4/4. Stamp: COLD CASE. Links to the evidence pile."></a>

### What I predicted

I expected the tool to check only the relevant code and give a clear result, so the agent could spend less time checking and more time making repairs.

### Explanation

In s2_ABC, the six failing tasks spent about ten minutes each on checks, averaging 4.5 minutes building and 5.6 minutes testing. Across all 25 tasks, 22 checks timed out, and some whole-repository builds took 70–165 seconds. One check even reported success while its test was still running in the background.

I added `check` to build and test only the affected packages, wait for those commands to finish, and return the first error. I explained how to use it in the tool’s description, but left the prompt unchanged.

In a four-task smoke run, check received zero calls out of 309, and find_definition one. The agent kept using `bash`, including a whole-repository Go build and a JavaScript test command that both timed out. Existing instructions still pointed toward the established command-based workflow, making my interface a possible explanation.

I had seen a similar gap between adding something and getting the behavior I wanted. In A4, none of 21 tasks wrote a checklist immediately after its reminder, although all eventually did. Three of 20 edited within three turns of a start-editing note. I disabled both reminders, but had no control run to determine whether they influenced later actions.

In A2, it had happened with an export mistake. On one task, the agent used a named export for a new TypeScript module, while the repository and hidden test expected a default export, a different way of making code available to other files. The usage check ran in all three trials, but none passed. When I asked the agent to copy an existing test, it did, then changed the import line I wanted it to follow. The version that finally passed stated the expected style and stopped the agent from finishing while the inconsistency remained:

| Version | Intervention | Passes |
|---|---|---|
| v5 | Usage check before completion | 0/3 |
| v6 | Copy an existing test | 0/3 |
| v7 | State expected style and restrict completion | 4/4 |

Source grew from about 430 lines to over 4,000, including instrumentation. I enjoyed trying additions; the traces helped distinguish whether they existed, executed, got adopted, or helped.

### What actually happened

The agent never used `check` in the smoke run and continued running the slow commands I had built it to replace. I had added another option, but my instructions still pointed toward the old workflow. Next time, I would try changing how those existing commands behave, such as intercepting whole-repository builds and narrowing them to the affected packages. I estimated that this could save a median of 1.8 minutes across 16 affected task-runs in the 29 I examined.

<p class="scoreline">Aisha <b>0</b> : Cases <b>2</b></p>

<p><a class="pile-btn" href="#evidence-2">→ Open the evidence pile</a></p>

An encouraging number could also hide trouble beneath the harness, inside the model server.

## Case 3: The expensive shortcut {#case-3}

The model accepted roughly 87% of its proposed tokens, yet requests became much slower. What did acceptance buy me?

<a class="case-poster" href="#evidence-3"><img src="case3-expensive-shortcut.svg" alt="Case 3 poster, The expensive shortcut, drawn as a blush newspaper front page, The Daily Token, printed in black. Headline: 87% accepted. Requests got slower. A halftone photo shows the KV cache whiteboard cut in half: 391,068 tokens before MTP, 192,304 after. Running slots 21 to 5, because Mamba-state slots fell from 108 to 28; client concurrency was eight. The article column: the MTP head proposed 4 draft tokens per step over 3 speculative steps; about 87% were accepted, 3.6 tokens per verification step on average; it needed about 1.57 GiB of extra weights plus its own cache; the KV cache shrank by 51%; cache hit rate fell from 97.7% to 20.1%; the trial stopped after about ten minutes, 375 of 1,841 planned requests in. A quote box: High acceptance said nothing about whether those costs were worthwhile. A taped chart clipping of cache tokens: 391,068 baseline, about 320,000 budgeted for 8 conversations, 192,304 with MTP. By the numbers: time to first token 0.37 s to 6.7 s, mean request 2.5 s to 11.7 s, cache hit rate 97.7% to 20.1%, KV cache minus 51%, baseline replay versus MTP partial replay. A ticker repeats the numbers and says not submitted. Stamp: CLOSED. Links to the evidence pile."></a>

### What I predicted

I expected accepted token proposals to reduce generation work enough to make requests faster.

### Explanation

Multi-token prediction, or MTP, proposes tokens that the model can verify together. Accepting several proposals can reduce sequential generation work. I tested three speculative steps with four draft tokens.

The server logs exposed substantial resource costs. KV-cache capacity fell from 391,068 to 192,304 tokens. Separately, Mamba-state slots fell from 108 to 28, causing the running-request cap to drop from 21 to five. Client concurrency was eight.

The configuration had less room for reusable prefixes and fewer slots for running requests. High acceptance said nothing about whether those costs were worthwhile.

I stopped the trial after about ten minutes to preserve time for remaining job checks. When I stopped it, MTP had completed 375 of the 1,841 planned requests, so its results cover only the beginning of the replay.

| Measurement | Baseline replay | MTP: partial replay |
|---|---:|---:|
| Cache hit rate | 97.7% | 20.1% |
| Mean time to first token | 0.37 s | 6.7 s |
| Mean request time | 2.5 s | 11.7 s |

The comparison couldn’t divide the regression among KV pressure, Mamba-state limits, and queueing. I also hadn’t shown that isolated decoding became faster.

### What actually happened

Mean request time was 11.7 seconds with MTP, compared with 2.5 seconds in the baseline replay, though those windows covered different amounts of work. There was already a warning in the memory numbers: I had budgeted about 320,000 cache tokens for eight conversations, but MTP left only 192,304. It was using up memory I already needed to keep conversations cached. Before testing another optimization, I would first ask what it needs more of, and whether that resource is already under pressure. I did not submit that MTP configuration.

<p class="scoreline">Aisha <b>0</b> : Cases <b>3</b></p>

<p><a class="pile-btn" href="#evidence-3">→ Open the evidence pile</a></p>

Serving metrics needed interpretation. Task scores needed it too.

## Case 4: The alibi {#case-4}

A SCons task failed under one version and passed under another with more turns available. Had the larger budget solved it?

<a class="case-poster" href="#evidence-4"><img src="case4-alibi.svg" alt="Case 4 poster, The alibi: a white graph-paper ruler across the poster, marked in turns from 0 to 100, with two lanes for the Assignment 2 SCons task. v4, limit 75: reproduced the bug at turns 35 to 46, one edit at turn 72 that only added imports, stopped at 75, failed. v7, limit 100: reproduced at turns 44 to 48, fixing edits at 55 to 56, review checklist at 86, test file at 95, stopped at 100, passed. A dashed line marks the old limit at 75. Sticky notes: 55 to 56, the fixing edits land here; 75, v4's limit, the fix came first; 86, review checklist, after the fix. Bottom left: what changed from v4 to v7, turn limit 75 to 100, usage check in the review (v5), new-module test step (v6), export-style hold-back (v7), robustness fixes; fired before turn 56: none. Bottom right: twin trading cards from A4, E1 and E3, both 15/25, 12 tasks in common; only E1 solved 2, 3 and 11, only E3 solved 4, 5 and 7. Stamp: OPEN. Links to the evidence pile."></a>

### What I predicted

I thought increasing the limit from 75 to 100 turns could explain the successful run.

### Explanation

The successful v7 trace contained fixing edits at turns 55–56. That was before v4’s 75-turn limit, making the extra allowance an incomplete explanation.

I checked when the other new mechanisms acted. None of the v5–v7 additions had intervened before those edits. The review checklist arrived at turn 86, after the relevant fix.

| Event in successful v7 run | Turn |
|---|---|
| Fixing edits | 55–56 |
| Previous version’s limit | 75 |
| Review checklist | 86 |
| Revised limit | 100 |

This narrowed the explanation without identifying the cause of the different trajectories. The unsuccessful run might have benefited from more time; the successful run simply hadn’t needed the extra turns to make those edits.

Most configurations ran once. Equal scores weren’t easier to interpret: E1 and E3 both solved 15/25, but different tasks passed. Their configurations differed, so that movement mixed possible intervention effects with sampling variation.

Evaluation conditions mattered as well. Identical F60B2 code scored 14/25 locally and 2/26 on the leaderboard. Different tasks and conditions prevented direct attribution. The local result was useful feedback, but clearly no guarantee elsewhere.

### What actually happened

The fixing edits landed by turn 56, before the old limit, with no new mechanism acting beforehand. The extra turns weren’t needed to make this fix, but that still leaves the question of why one run found it and the other didn’t. Too many things changed between versions for me to separate their effects. What I would keep doing is checking the trace: before giving a change credit for a better score, did it actually do anything before the fix?

<p class="scoreline">Aisha <b>0</b> : Cases <b>4</b></p>

<p><a class="pile-btn" href="#evidence-4">→ Open the evidence pile</a></p>

A5 sent me further back than evaluation: I had to ask whether the agent was receiving the task.

## Case 5: The missing brief {#case-5}

My first A5 submission scored 3/89, with most tasks finishing in under 30 seconds. Why was everything finishing so quickly?

<a class="case-poster" href="#evidence-5"><img src="case5-missing-brief.svg" alt="Case 5 poster, The missing brief: a hot-pink MISSING poster with torn edges: MISSING: THE TASK. Have you seen this instruction? A white card taped on, labeled reconstructed from code, shows requirements, interface and problem_statement blocks that each contain (none). The pink mascot holds a magnifying glass over the card, enlarging (none). Last seen: the Nov 24 upload, 3/89, most tasks over in under 30 s. Description: three blocks, each reading (none). If found: stop the run and say so. Tear-off tabs read 3/89, 34/89, minus 861 lines, minus 1,034 lines, 152 min, and crashes 3 to 0; one tab is already torn off. Stamp: PARTLY SOLVED. Links to the evidence pile."></a>

### What I predicted

I suspected the agent wasn’t receiving a meaningful task instruction, so I investigated how the harness constructed its prompt.

### Explanation

The code audit found that the prompt builder expected fields A5 no longer supplied. It inserted three “(none)” blocks instead of including the actual instruction. No traces from that submitted run survive, so the diagnosis rests on later code inspection.

A5 also removed the external grader my recovery loop depended on. I replaced grade → repair → regrade with work → self-check → done. One cleanup commit removed 1,034 net lines; the revised harness was 861 lines smaller overall.

Self-checking exposed another gap. On an OpenSSL task, the agent satisfied its checklist and still failed evaluation. Its checklist had become an incomplete substitute for the requirements. I changed the guidance to check against the original instruction, although rereading it did not make verification independent.

I sorted local failures by cause before treating them as model limitations. Across two 15-task runs, crashes fell from three to zero and solves rose from six to eight. Tasks ended by the agent’s own deadline went from three to five, and one previously solved task failed. Each configuration ran once.

The revised official submission scored 34/89 in 152 minutes, meeting the baseline. Several changes separated it from the first upload, so I can’t assign the gain to input handling alone.

One safeguard remained unfinished: the final code still falls back silently when instructions are missing. Rejecting an empty task before the first model request is a concrete change I would make next.

### What actually happened

The code supported my suspicion that the instruction was missing, but no traces survive from that run, and several fixes came between 3/89 and 34/89. Two things I would take forward don’t depend on explaining the whole score increase. Removing the grader made me notice how much of my harness had been built around its feedback. And if the task is missing, I want the run to stop and tell me, rather than carry on with `“(none)”`.

<p class="scoreline">Aisha <b>1*</b> : Cases <b>4</b></p>

<p><a class="pile-btn" href="#evidence-5">→ Open the evidence pile</a></p>

The point carries an asterisk because the original-run diagnosis is inferred from code.

Some smaller findings remained outside these five cases.

## Unfiled evidence

<div class="ue-grid">
<div class="ue-note"><p class="ue-title">The bottleneck moved.<span class="mini-stamp">OPEN</span></p><p>After the eight-task limit, p90 prompt length reached roughly 68K tokens, above the approximately 40K sizing estimate; cache reuse occasionally dipped into the 40% range.</p><p>A faster agent was changing the workload I had sized for.</p></div>
<div class="ue-note"><p class="ue-title">The benchmark flattered the workload.<span class="mini-stamp">OPEN</span></p><p>At concurrency 25, replay cache reuse was 36.7%, compared with 16% in the live F60B2 run. Tool pauses, response lengths, and other replay differences limited the comparison.</p><p>I needed to keep the benchmark’s question narrower than the agent’s.</p></div>
<div class="ue-note"><p class="ue-title">The loop.<span class="mini-stamp">OPEN</span></p><p>Task 22 called finish 18 times, producing 19 gradings, each reporting one of 156 tests failing.</p><p>Repeated activity needed inspection; it wasn’t evidence of progress.</p></div>
<div class="ue-note"><p class="ue-title">It worked. Did it help?<span class="mini-stamp">OPEN</span></p><p>Idle grading, which checks a patch after a period without edits, detected 11 of 19 successful outcomes in one local run. Those tasks might otherwise have passed at a later grading.</p><p>The trigger logs proved the mechanism operated, not that it added 11 solves.</p></div>
<div class="ue-note"><p class="ue-title">Test before building.<span class="mini-stamp">CLOSED</span></p><p>Two tasks passed under all three tested patch conditions: 6/6 checks. Another task failed three of eight tests both with and without its binary.</p><p>That weakened my junk-file hypothesis enough that I didn’t build the proposed filter.</p></div>
<div class="ue-note"><p class="ue-title">Cheaper had a different score.<span class="mini-stamp">OPEN</span></p><p>An A3 build scored 14/26 at approximately <span>$</span>0.56 per solve; a later configuration scored 11/26 at approximately <span>$</span>0.20 per solve.</p><p>I wanted repeated comparisons before deciding which operating point to prefer.</p></div>
<div class="ue-note"><p class="ue-title">Same knob, different workload.<span class="mini-stamp">OPEN</span></p><p>An A5 run with 12 workers recorded 97.7% cache reuse. It was a different workload from A4, rather than a controlled eight-versus-12 comparison.</p><p>Eight was never a setting I could assume would transfer everywhere.</p></div>
</div>

<img class="case-closing" src="lessons-board.svg" alt="Packed for next season: an open pink suitcase holding five lesson cards, one per case, each quoting this post. Case 1, The vanishing notes: Keeping fewer conversations open worked better. Stamp: closed. Case 2, The unused tool: I had added another option, but my instructions still pointed toward the old workflow. Stamp: cold case. Case 3, The expensive shortcut: ask what it needs more of, and whether that resource is already under pressure. Stamp: closed. Case 4, The alibi: Before giving a change credit for a better score, did it actually do anything before the fix? Stamp: open. Case 5, The missing brief: If the task is missing, I want the run to stop and tell me. Stamp: partly solved. The pink mascot says zipping it up. Final score: Aisha 1* : Cases 4. Several cases are still open.">

## Still open

I would keep the iterative process. I liked following a failure into the logs, trying an intervention, and seeing something I hadn’t expected.

I’d give myself more repetitions and alternatives. I’d write expectations down earlier, follow promising instincts further, and run unattended experiment batches with explicit budgets and shutdown conditions. More tools alone wouldn’t guarantee new behavior; more carefully chosen experiments could help me understand what changed.

Every harness carries choices about its model, tasks, and constraints. I’m leaving with better questions and more experiments I want to try. The agent wasn’t the only one whose predictions needed checking.

<p class="scoreline">Final score: Aisha <b>1*</b> : Cases <b>4</b></p>

Several cases are still open.

## Evidence file {#evidence}

<div class="pile" data-tab="CASE 1 · EVIDENCE">

### Evidence pile 1: The vanishing notes {#evidence-1}

<span class="exhibit-tag">EXHIBIT 1A</span>

![Five stacked time-series panels for the F60B2 run over about 52 minutes: running requests peak near 20 while queued requests climb to about 14; tokens held by open conversations rise past 900 thousand against a 391,068-token KV cache line; cache hit rate falls from about 90% to under 10% after minute 3; median request time rises toward 100 s; most of the 25 tasks stay in the working state until about minute 46.](exhibit-1a-a4-fig1-starting-run.webp "A4 Fig. 1: F60B2 starting run (25 concurrent tasks), server /metrics every 10 s and agent request logs. Source: assignment4/figures/fig1_f60b2_timeline.png")

<span class="exhibit-tag">EXHIBIT 1B</span>

![Five stacked time-series panels for the improved s2_ABC run with eight active tasks over about 67 minutes: running requests stay at or below 7 with at most 4 queued; tokens held by open conversations climb above the 391,068-token KV cache line between roughly minutes 16 and 40, peaking near 550 thousand; cache hit rate stays near 95–100% except for dips between minutes 24 and 42, the lowest about 41% near minute 36; median and p90 request times stay low except for a p90 peak near 77 s around minute 35; tasks move from not opened to working to done.](exhibit-1b-a4-fig3-improved-run.webp "A4 Fig. 3: s2_ABC improved run (eight active tasks), server /metrics every 10 s and agent request logs. Source: assignment4/figures/fig3_s2abc_timeline.png")

<span class="exhibit-tag">EXHIBIT 1C</span>

| Metric | 25 concurrent | 8 concurrent |
|---|---|---|
| Cache hit rate | 36.7% | 96.4% |
| Median request time | 32.7 s | 4.7 s |
| Mean time to first token | 19.2 s | 0.36 s |
| Total duration | 2,001 s | 671 s |
| Peak running / queued requests | 20 / 22 | 8 / 0 |
| Peak KV cache used | ~390K tokens | 278K tokens |
| Retracted requests | 2 | 0 |

<p class="exhibit-cap">Controlled replay of the same conversation traces at concurrency 25 and 8 (SGLang, fixed output lengths). Source: A4 write-up, Section 2.2.</p>

<p><a class="back-btn" href="#case-1">↑ Back to Case 1</a></p>

</div>

<div class="pile" data-tab="CASE 2 · EVIDENCE">

### Evidence pile 2: The unused tool {#evidence-2}

<span class="exhibit-tag">EXHIBIT 2A</span>

| Runs | Version | Result | Turns | Tokens |
|---|---|---|---|---|
| b1–b4 | v1.1–v4 | 0/4 | 16, 13, 25, 22 | 124,156; 83,789; 234,382; 229,370 |
| `saved_runs/t9_v5_run1..3_*` | v5 | 0/3 | 28, 30, 37 | 344,470; 414,088; 442,498 |
| `saved_runs/t9_v6_run1..3/` | v6 (fingerprint eb6b141af3a0a588) | 0/3 | 31, 35, 28 | 415,420; 496,108; 273,154 |
| `saved_runs/t9_v7_run1..3/` | v7 (e1c5c2f18f24fdf9) | **3/3** | 41, 37, 34 | 508,254; 544,694; 484,147 |
| b5 | v7 | ✅ | 33 | 373,724 |

<p class="exhibit-cap">A2 task 9 (protonmail webclients) graded results by harness version: graded <code>eval_results.json</code>, turns from <code>run_end</code>, tokens from the logs. Source: assignment2/evidence_for_writeup.md, "Task 9 before/after".</p>

<span class="exhibit-tag">EXHIBIT 2B</span>

> **Result:** The model never called `check` during the smoke test's 309 tool calls across 4 tasks. It continued using `bash`, including two commands that timed out: a whole-repository Go build and a filtered JavaScript test run. The tool's independent leaderboard effect was therefore not established. I investigated alternatives afterward. An automatic post-edit build hook was estimated to add 0.9 minutes per Go task, while intercepting whole-repository commands could save a median of 1.8 minutes in 16 of 29 tasks, or approximately 33 minutes across a run. Much of the remaining checking time came from already-scoped tests that were inherently slow.

<p class="exhibit-cap">A4 write-up, Change 7 (scoped <code>check</code> tool), Result paragraph, quoted unaltered. Source: assignment4/writeup.md.</p>

<span class="exhibit-tag">EXHIBIT 2C</span>

> **Result:** `find_definition` was called only once in the 4-task smoke test, by task 0, and returned the correct definition. The map named an eventually edited file in 2 of 4 tasks, but in task 19 it also pointed to a test-data file for the generic name `data`. The small smoke test and bundled changes did not establish a reduction in navigation costs.

<p class="exhibit-cap">A4 write-up, Change 8 (navigation tools and repository map), Result paragraph, quoted unaltered. Source: assignment4/writeup.md.</p>

<p><a class="back-btn" href="#case-2">↑ Back to Case 2</a></p>

</div>

<div class="pile" data-tab="CASE 3 · EVIDENCE">

### Evidence pile 3: The expensive shortcut {#evidence-3}

<span class="exhibit-tag">EXHIBIT 3A</span>

> **Result:** In a replay of s2_ABC conversations targeting concurrency 8, KV capacity fell from 391,068 to 192,304 tokens (51%). The server consequently capped running requests at 5 during startup, whereas the baseline client limit was 8 and the baseline server supported up to 21. Cache hit rate fell from 97.7% to 20.1%, mean time to first token rose from 0.37 to 6.7 seconds, and mean request time increased from 2.5 to 11.7 seconds. The speculative mechanism itself performed well, with an average accept length of 3.6 tokens per verification step and approximately 87% acceptance. The replay was interrupted after approximately 10 minutes, completing 375 of 1,841 planned requests, so these results cover only its beginning. The observed memory pressure and latency increase were sufficient for me to reject this configuration.

<p class="exhibit-cap">A4 write-up, Change 10 (MTP speculative decoding), Result paragraph, quoted unaltered. Source: assignment4/writeup.md.</p>

<span class="exhibit-tag">EXHIBIT 3B</span>

<div class="exhibit-log">

```text
[2026-11-11 01:46:45] max_running_requests is capped to 21 by the mamba state cache (max_mamba_cache_size=108, 5 state slots per request). To raise it: increase --mamba-full-memory-ratio or --max-mamba-cache-size, or halve the state size with --mamba-ssm-dtype bfloat16.
[2026-11-11 00:20:09] max_running_requests is capped to 5 by the mamba state cache (max_mamba_cache_size=28, 5 state slots per request). To raise it: increase --mamba-full-memory-ratio or --max-mamba-cache-size, or halve the state size with --mamba-ssm-dtype b
```

</div>

<p class="exhibit-cap">SGLang server startup lines. Line 1: baseline server, F60B2 replay job (bench_f60_server_9932.log, line 52). The s2_ABC baseline replay in Case 3 ran on an earlier server with the same flags, which logged the same cap: 21 running requests, 108 Mamba states (bench_server_baseline.log, line 47). Line 2: MTP server; the log stayed on the cluster, and this line is cut off where the preserved copy ends.</p>

<p><a class="back-btn" href="#case-3">↑ Back to Case 3</a></p>

</div>

<div class="pile" data-tab="CASE 4 · EVIDENCE">

### Evidence pile 4: The alibi {#evidence-4}

<span class="exhibit-tag">EXHIBIT 4A</span>

| Run | Solved | Solved task indices |
|---|---|---|
| E1 | 15/25 | 0, 2, 3, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 22, 24 |
| E3 | 15/25 | 0, 4, 5, 7, 10, 12, 13, 14, 15, 16, 17, 18, 20, 22, 24 |

<p class="exhibit-cap">A4 runs E1 (uncapped) and E3 (capped at five requests): tasks with <code>solved: true</code>. Source: assignment4/ai_collaboration/E1_analysis/analysis.json and E3_analysis/analysis.json, <code>rooms</code>.</p>

<p><a class="back-btn" href="#case-4">↑ Back to Case 4</a></p>

</div>

<div class="pile" data-tab="CASE 5 · EVIDENCE">

### Evidence pile 5: The missing brief {#evidence-5}

<span class="exhibit-tag">EXHIBIT 5A</span>

![Grouped bar chart of how failed tasks ended in run15 (9 failures, 6/15 solved) and run15b (7 failures, 8/15 solved): finished but wrong 2 then 3; agent's own deadline 3 then 4; harness time limit 1 then 0; room crashed 3 then 0.](exhibit-5a-a5-chart-a-failures-by-ending.webp "A5 chart (a): failed tasks by ending, run15 vs run15b, 15 Terminal-Bench 2.0 tasks. Source: assignment5/notes/chart_a_failures_by_ending.png (run15 run_all_results.md and agent.log; run15b agent_runlog.jsonl)")

<span class="exhibit-tag">EXHIBIT 5B</span>

![Bar chart of Terminal-Bench 2.0 tasks solved out of 89: Nov 24 upload 3/89 on the leaderboard; local projection from run15, 6/15 times 89, about 36 (35.6); local projection from run15b, 8/15 times 89, about 48 (47.5); official staff run of the final zip 34/89 in 152 minutes, baseline met.](exhibit-5b-a5-chart-b-projection-vs-official.webp "A5 chart (b): Nov 24 upload, local 15-task projections, and the official result. Source: assignment5/notes/chart_b_projection_vs_official.png")

<span class="exhibit-tag">EXHIBIT 5C</span>

<div class="exhibit-log">

```text
[18] CALL bash: … && echo "=== 4. PEM file exists with both key and cert ===" && test -f /app/ssl/server.pem && grep -q "BEGIN RSA PRIVATE KEY" /app/ssl/server.pem && grep -q "BEGIN CERTIFICATE" /app/ssl/server.pem && echo "OK" || echo "FAIL" && …
    RESULT: …
      === 4. PEM file exists with both key and cert ===
      FAIL
      …
--- [19] CALL bash: head -3 /app/ssl/server.key && echo "---" && head -3 /app/ssl/server.pem
    RESULT: -----BEGIN PRIVATE KEY-----
      [2 lines of key material removed]
      ---
      -----BEGIN PRIVATE KEY-----
      [2 lines of key material removed]
      [exit code 0]
--- [20] CALL bash: echo "=== PEM file has both key and cert ===" && grep -c "BEGIN.*KEY\|BEGIN CERTIFICATE" /app/ssl/server.pem && …
    RESULT: === PEM file has both key and cert ===
      2
      …
```

</div>

<p class="exhibit-cap">Agent trace, A5 smoke3 task 2 (openssl-selfsigned-cert), steps 18–20, as preserved in a Claude Code session log. “…” marks cuts; the throwaway key's base64 lines are removed. At step 18, the strict check for <code>BEGIN RSA PRIVATE KEY</code> fails, because the file starts with <code>BEGIN PRIVATE KEY</code> (step 19). At step 20, the agent swaps in a looser <code>grep -c</code> count that passes. The checklist was satisfied, but the requirement wasn’t checked.</p>

<p><a class="back-btn" href="#case-5">↑ Back to Case 5</a></p>

</div>

## AI use

I used Claude Code and Claude, as permitted by the course policy, to help write and debug code, run experiments, check my records, create posters and figures, format this post, and get feedback on drafts of this post.
