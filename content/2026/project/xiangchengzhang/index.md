---
title: "Learning the Body, Not the Task: Where a Coding Agent's Effort Goes on a Humanoid Robot"
date: 2026-12-11
authors: ["Xiangcheng Zhang"]
summary: "I labelled 7,160 messages from 15 coding-agent sessions on a simulated humanoid. About a third of the agent's effort goes into learning the robot's body, over half on whole-body tasks, and it falls off toward the end of a session."
tags: ["robotics", "coding agents", "humanoid", "measurement"]
draft: false
cover: "cover.webp"
coverAlt: "A simulated Unitree G1 humanoid pushing a cart toward a narrow doorway."
coverCaption: "A controller written by the agent, pushing a cart through a doorway on a starting position it never practised."
mermaid: true
---

A coding agent that learns a humanoid skill by trial and error has to learn two things at once: the task, and
the robot it is acting through. I measured how its effort splits between the two. Across 15 sessions, the median
session spends about a third of its messages on the body, whole-body tasks spend more than half, and body work
falls off toward the end of a session.

<!--more-->

## The question

Coding agents can now learn robot skills in simulation: they write a controller, run it, look at what happened,
and try again, until the controller works on starting positions they never practised. RAX [1] does this on
tabletop arms and wheeled bases and reports whether the agent succeeds. Code as Policies [2] writes robot code
directly from instructions, without the practice loop. Voyager [3] keeps a library of skills that carry over to
new tasks, but in Minecraft, where there is no balance to keep.

A humanoid is different. The agent does not drive the motors. It sends hip and hand targets to a whole-body
balance controller, which keeps the robot upright and quietly changes or refuses any command that would make it
fall. So before the agent can solve the task, it has to work out how this body responds: how far it can reach,
how it shifts its weight, when the controller overrides it.

None of the systems above report how much of the agent's effort goes into that. This matters for reuse. If much
of the effort is about the body, and the body is the same across tasks, then notes from one task should make
the next task on the same robot cheaper. This post measures the first half of that argument: how much of the
effort is about the body, and when it happens.

## Setup

```mermaid
flowchart LR
  A["Coding agent (Claude)<br/>writes and runs code"] -->|hip and hand targets| B["Whole-body balance controller<br/>keeps the robot upright"]
  B -->|joint commands| C["Simulated Unitree G1<br/>humanoid (MuJoCo)"]
  C -->|"camera images, robot status, practice score"| A
```

*Figure 1. The agent reaches the robot only through the balance controller.*

Each session gives the agent one task on a simulated Unitree G1 in MuJoCo [4] and a budget of 128 practice
episodes. The agent writes controller code, runs practice episodes, and reads back camera images, the robot's
status and a practice score. At the end it submits a controller, which is scored on starting positions it never
practised.

![Three frames from agent-written controllers: the G1 pushing a carton, dropping a red box into a black pedal bin, and pushing a cart toward a doorway.](frames.webp "Figure 2. Agent-written controllers on starting positions they never practised: pushing a carton 1 m, dropping a box into a pedal bin it opens with its foot, and pushing a cart through a narrow doorway.")

**Data.** I used 26 existing sessions from my lab's G1 setup. All ran the same agent (Claude Fable 5.2) with a
coach and demonstrations turned on. Eleven sessions stopped early, with fewer than
200 agent messages each, so I left them out. That leaves 15 sessions, one per task, with 7,160 agent messages.
The sessions used a median of 62 practice episodes (range 11 to 82). The three with timing records ran 16 to 22
hours each.

## Method

**Labelling.** I treat one model response (its text plus the commands and tool calls it issued) as one message.
Each message is labelled by which vocabulary dominates:

- **body**: words about how the robot moves and balances, such as hips, pelvis, steps, joints, balance, falls,
  tilt, the tracker that follows commanded targets, and reach limits;
- **task**: words about the object and the goal, such as the box, door or cart, the camera, grasp, the goal,
  the score and the checker;
- **tie** if the counts are equal and non-zero, and **neither** if both are zero, for example reading
  documentation or listing files.

Across the 15 sessions, 75% of messages get a body or task label, 4% tie and 21% are neither.

**Metrics.** The main metric is a session's *body share*: body messages divided by body plus task messages. I
also compute the same share weighted by output tokens, because a message can be one line or a long script. To
see when body work happens, I split each session into tenths by message count and compute the body share in
each.

**Checking the labels.** Keyword rules are crude, so I drew 150 random messages and had a second labeller
classify them blind, from the message text and the same definitions, without seeing the keyword labels. The
second labeller was a separate Claude instance, not a person.

| | Value |
|---|---|
| Agreement where both chose body or task | 85% (66 of 78) |
| Agreement over body / task / neither | 61% (Cohen's kappa 0.42) |
| Body share on the sample, keyword labels | 39% |
| Body share on the sample, second labeller | 39% |

When both labellers commit to body or task, they mostly agree, and they give the same body share. The main
disagreement is about what counts as neither: the second labeller called 68 of the 150 messages neither, where
the keywords called 29 neither. So the keyword labels overstate how much of the session is about either topic,
but not the balance between the two.

## Results

### About a third of the effort is about the body

![Horizontal stacked bars, one per session and task, showing the body share in blue and the task share in orange, sorted from 13% to 60% body.](body_share.svg "Figure 3. Share of each session's labelled messages about the body (blue) and the task (orange). One session per task.")

The median session spends **34%** of its labelled messages on the body (range 13% to 60%). Weighted by output
tokens the median is **41%**, because body messages tend to be longer.

The share depends strongly on the task. The three tasks above half are the ones that move the whole body:
picking a box up off the floor (60%) and lifting a box into a pedal bin the robot opens with its foot (53% and
57%, in two variants). The lowest, 13% to 20%, are door and shelf tasks, where the hard part is the object, not
the robot.

### Body work falls off at the end

![Line chart of the median body share across tenths of a session, with a shaded band for the middle half of sessions. The line stays between 28% and 43% for the first seven tenths and falls to 18% in the last tenth.](over_time.svg "Figure 4. Body share across a session, in tenths of its messages. Line: median session. Band: middle half of sessions.")

Body share is **37%** in the first fifth of a session and **25%** in the last fifth (medians), and it is higher
in the first fifth than the last in 12 of the 15 sessions. The decline is not steady: in tenths, the median moves
between 28% and 43% for the first seven tenths, then drops to 21% and 18% in the last two. So body work runs
through most of a session and thins out near the end, where the agent is refining and submitting its
controller.

### Inside a session

![Three horizontal strips of colored stripes, one stripe per agent message, for the bin drop, cart door and push carton sessions.](barcode.svg "Figure 5. Every agent message of the three sessions that passed their final evaluation, colored by label: body (blue), task (orange), neither or tie (gray).")

The timelines show how different sessions are. In the bin-drop session, where the robot has to open the bin with
its foot, long runs of body messages continue through the whole session (body share 58%, 69% and 45% in its three
thirds). In the cart and carton sessions, body messages are fewer, spread over the first two thirds, and nearly
absent in the last third (9% in both).

### The coach hides the cost of learning the body

![Bar chart of the number of practice attempts until the first success: most sessions succeed on attempt 1 or 2, with one at 6 and one at 9.](first_success.svg "Figure 6. Practice attempts until the first successful practice episode, across the 15 sessions.")

The proposal's main metric was the number of practice attempts before the first success. In these sessions it
tells us almost nothing: with the coach and demonstrations on, 13 of 15 sessions succeeded on their first or
second attempt. The other two took 6 and 9. The agent still spends a third of its messages on the body, but that
work does not show up as failed attempts.

## Where the hypothesis did worse

My proposal predicted that *most* of what the agent learns on a humanoid is about the body. The data do not
support that. The median is 34% of labelled messages and 41% of output tokens, and only 3 of the 15 sessions go
above half. "A third, and more than half on whole-body tasks" is the claim the measurements support.

The second half of the hypothesis, that body knowledge transfers to new tasks on the same robot, is untested. I
did not run the transfer sessions (see below).

## Limitations and threats to validity

- **The labeller is coarse.** Agreement with the second labeller is moderate (kappa 0.42), mostly because the
  keywords label messages as body or task that a reader would call neither. The body share agrees on the sample,
  but per-session shares could be off by several points.
- **The check is not human.** The second labeller is also an LLM. If both share a bias, for example reading any
  mention of the hips as body work, the check would not catch it.
- **End-of-session vocabulary.** Submitting, scoring and checking the final controller use task words by
  construction, and most of the drop in body share happens in the last two tenths of a session. Part of that
  drop may come from the vocabulary of submitting, not from the agent having finished learning the body.
- **One agent, one setting.** All sessions used one model with the coach and demonstrations on. The split may
  differ without them, which is the condition the transfer test needs.
- **One session per task.** Task and run-to-run variation are confounded, so I cannot say how stable a task's
  share is.
- **Selection.** I dropped 11 of 26 sessions that stopped with fewer than 200 messages. I did not analyse why they
  stopped.
- **No link to success.** Only 3 of the 15 sessions have a recorded final evaluation (all three passed), so I
  cannot relate body share to whether the controller worked.

## Proposal goals and what changed

The proposal set three goals:

- **75%:** run from-scratch G1 sessions and break down the agent's steps, tokens and attempts into body and task.
- **100%:** a transfer experiment: the same target task started (A) from scratch, (B) with notes from another
  task on the same G1, and (C) with notes from a different robot, three runs each.
- **125%:** a multi-robot boundary test.

I reached **part of the 75% goal**. The body/task breakdown of messages, tokens and attempts is done, and I added
the blind label check. But it is measured on existing sessions that had the coach and demonstrations on, not on
new from-scratch sessions, and I did not build the planned probe that logs which notes the agent reads.
**[TODO: one sentence on why the new sessions were not run.]** The 100% and 125% goals were not attempted.

The results change what the transfer test has to look like. Because the coach hides the cost of learning the
body (Figure 6), the test has to run with the coach and demonstrations off. Otherwise attempts until the first
success cannot show a difference between conditions. If body knowledge transfers, condition B should need clearly
fewer attempts than A, and C should barely help.

## Demo and code

At the poster session I showed a session explorer: the video of the final controller beside a timeline of every
agent message, colored by label, with the practice scores. It is not public. The analysis code is also not
public, because the session logs it reads contain unreleased code from my lab's agent framework.

## AI use

The sessions I analysed are runs of a Claude agent (Claude Fable 5.2); that agent is the subject of the study,
not a tool I used.

For the project itself I used Claude Code (Claude Opus 5.5). It wrote the analysis and figure scripts, including
the keyword lists, built the poster and the demo page, and drafted this post from the measurements.
**[TODO: what you did yourself, for example the question, the experiment design in the proposal, choosing the
data, checking the numbers, editing this post.]** A separate Claude instance served as the blind second labeller
in the label check.

Where it misled me:

- The keyword rules it wrote were too eager. They label many messages as body or task that a reader calls
  neither. I found this through the blind check and report it as a limitation rather than fixing it.
- It recorded a course rule that does not exist: that AI-written posts lose points. I caught it when it read the
  course policy page.
- **[TODO: anything else that went wrong, and how you noticed.]**

Cost: **[TODO: Claude Code usage and any course API credits used.]**

## References

1. R. Huang, X. Zhang, et al. *RAX: Scaling Online Exploration for Robot Agents.*
   [robot-agent-exploration.com](https://robot-agent-exploration.com/)
2. J. Liang et al. *Code as Policies: Language Model Programs for Embodied Control.* ICRA 2023.
3. G. Wang et al. *Voyager: An Open-Ended Embodied Agent with Large Language Models.* NeurIPS 2023.
4. E. Todorov, T. Erez, Y. Tassa. *MuJoCo: A physics engine for model-based control.* IROS 2012.
