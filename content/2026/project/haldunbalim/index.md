---
title: "SkillSmith: Coding Agents that Stitch Small RL-Trained Robot Skills"
date: 2026-12-08
authors: ["Haldun Balim"]
summary: "A coding agent writes robot programs that call small skills. Learning those skills with BC and then RLPD made them faster and more reliable at contact, and they carried over to new layouts once they were trained across layouts and checked for clean handoffs."
tags: ["agent-design", "robotics", "reinforcement-learning", "evaluation"]
draft: false
cover: "cover.webp"
coverAlt: "Six simulated tabletop scenes with a Franka arm: lifting a cube, a cube stacked on another, a can in a bin, a square nut on a peg, a three-cube tower, and a nut held above a rotated peg."
coverCaption: "The tasks in this post, each at the moment a stitched program finishes it."
toc: true
---

Coding agents are already surprisingly good at writing programs that control a robot arm—*if* you hand them the right building blocks. Usually, those building blocks are hand-written motion primitives. They work well in free space, but they tend to shatter the moment manipulation actually gets hard: at contact. 

Learned policies have the opposite problem. They handle messy contact physics well, but they struggle to compose into long, multi-step tasks. 

For this project, I wanted to test the middle ground: **what happens if the coding agent still writes the high-level program, but the primitives it calls are small skills trained with reinforcement learning?**

The short answer from my experiments is a bit nuanced. RL made the contact-heavy skill dramatically more reliable—inserting a nut onto a peg jumped from **0.60 to 0.97** success—and it made *every* skill faster, cutting step counts by **24–63%**. Yet when paired with a carefully hand-written program, those better skills barely moved the needle on overall task success, because the scripted primitives were already good enough.

Where the learned skills actually earned their keep was when things got messy: a naive program, noisy actuation, or code written on the fly by an LLM. Even then, getting them to transfer to new layouts took a hard lesson in how RL optimizes for *what you test*, not *what you mean*.

<!--more-->

## Finding the Middle Ground

A lot of great work already sits around this idea, though each piece leaves a slightly different gap:

* **Code-as-Policies** ([Liang et al.](https://arxiv.org/abs/2209.07753)) and **CaP-X** (Fu et al., ICML 2026) let an LLM write programs over hand-designed perception and motion primitives. As CaP-X shows, the whole system lives or dies by how good those primitives are.
* **SayCan** ([Ahn et al.](https://arxiv.org/abs/2204.01691)) uses learned skills, but the model only picks from a fixed menu; it never writes control flow around them or trains new ones.
* **Eureka** ([Ma et al.](https://arxiv.org/abs/2310.12931)) has an LLM write reward functions to train a policy from scratch per task, but that policy isn't meant to be called as a reusable function from code.
* **Voyager** ([Wang et al.](https://arxiv.org/abs/2305.16291)) builds a growing skill library, but its skills are pure code.

I wanted to test the space right in the center: **learned skills that are small enough to train in minutes, parameterized so code can reuse them anywhere, and bootstrapped from demonstrations that a coding agent wrote itself.** I set out to answer three questions: Do they actually beat the scripted primitives they learned from? Where do they fall short? And what does it take for them to survive layouts they never saw during training?

## How SkillSmith Works

![Two-row diagram. Row 1, learning one skill: a scripted policy written by a coding agent produces noisy rollouts that train an imitation learner, which warm-starts offline-to-online RL; the result goes into a skill library of grasp, place and insert. Row 2, per task: the agent writes a program, tests it in simulation, evaluates what each skill did, and refines it, in a loop; the program calls the skills.](fig1-method.svg "Figure 1. The two halves of SkillSmith: train each small skill once, then let a coding agent stitch them together per task.")

### The Skill Library
I built three core skill types—`grasp(obj)`, `place(obj, target)`, and `insert(nut, peg)`—with variants for a cube, a can, and a square nut (six skills total). 

To make a skill reusable inside a program, it can't assume the robot starts in a fixed pose. Each skill takes parameters from the calling code (which object, where to place it, where the peg is) and observes poses *relative* to the gripper and those parameters. That way, a skill can pick up seamlessly wherever the previous one left off. Actions are small gripper deltas (`x, y, z, yaw`, and open/close) at 20 Hz, capped at 100 steps. A skill terminates the moment its success check passes—and that check is the *only* reward signal RL ever gets.

### Training a Skill in 20 Minutes
Every skill goes through the exact same three-stage pipeline:

1. **Bootstrap with a script.** A coding agent writes a scripted policy using exact object poses. I run it with a bit of action noise to collect a few hundred demonstrations.
2. **Warm-start with imitation.** I fit a behavior cloning (BC) policy to the successful demos. Unsurprisingly, it ends up roughly as good as the script it copied.
3. **Sharpen with RL.** Starting from the BC policy, I run offline-to-online RL using **RLPD** ([Ball et al.](https://arxiv.org/abs/2302.02948)). Half of every training batch comes from the original demos, while the policy practices online with a simple reward: `−1` per step, and `0` on success. Each skill takes 60–80k environment steps—about 20 minutes on a single GPU.

### Stitching Skills with Code
At the task level, the program sees a clean API: exact object poses, a few basic scripted motions (`move_to`, `move_object_to`, `release`), and the skill library. Crucially, the *exact same program* can run with the skills backed by scripted policies, BC policies, or RL policies. That keeps the comparisons below strictly controlled—only the underlying skills change.

For the agent experiments, Claude (Sonnet, via `claude -p`) writes the task program from the API docs, tests it on three trial episodes, reads a short summary of what each skill call did, and gets up to three chances to refine its code.

## The Evaluation Setup

* **Tasks:** Four standard robosuite/robomimic tasks (*Lift*, *Stack*, *Can*, and *Square*), plus five **MimicGen** variants featuring wider object placements, a rotated peg, and a three-cube tower. (MimicGen targets an older robosuite, so I ported the environments to robosuite 1.5.)
* **Baselines:**
  * *Scripted skills* (the code-only, CaP-style baseline).
  * *Imitation-learned (BC) skills*.
  * *An end-to-end policy for Square*, trained with the exact same BC + RLPD recipe on full-task demos—to test whether stitching skills with code is even necessary.
* **Metrics & Protocol:** Success rate (with 95% Wilson intervals) and step count (20 steps = 1 second). Individual skills are tested on 200 held-out start states; hand-written task programs on 100 test seeds. For agent runs, each run picks its best program from the trial episodes and evaluates it on 50 test seeds (three agent runs per setting). Because I inspected failures on earlier seeds during development, every number reported here comes from a fresh, untouched seed range.

---

## What Happened

### 1. RL fixes the contact bottleneck—and makes everything faster

![Two bar charts over six skills. Success rate, scripted vs BC vs SkillSmith: grasp cube 1.0, 1.0, 1.0; grasp can .94, .95, .94; grasp nut .94, .95, .91; place cube 1.0, 1.0, 1.0; place can .93, 1.0, 1.0; insert nut .60, .65, .97. Mean steps to succeed: grasp cube 38, 38, 22; grasp can 42, 43, 23; grasp nut 52, 56, 40; place cube 27, 28, 10; place can 81, 75, 47; insert nut 31, 33, 12.](fig2-skills.svg "Figure 2. Individual skill performance across 200 held-out start states. Top: success rate (95% intervals). Bottom: mean steps to succeed.")

On grasping and placing, the scripted policies were already near the ceiling, so RL didn't have much room to improve success—and on `grasp_nut`, it actually dipped slightly (0.91 vs. 0.94). 

Insertion was a different story. The scripted `insert` fails 40% of the time, usually by jamming the nut on top of the peg, and BC faithfully inherits that flaw (0.65). RLPD pushed it to **0.97** by discovering tiny corrective wiggles the script never attempted.

The more universal win, though, was speed. Imitation was just as slow as its teacher (45 steps per skill on average), while RL cut that down to 26 steps. With a `−1` penalty every step, the policies aggressively trimmed wasted motion.

![Side-by-side animation of the insert skill from the same start: on the left the scripted skill aligns the nut slowly and finishes after 28 steps; on the right the SkillSmith skill lowers the nut onto the peg and finishes after 10 steps.](video-insert.webp "Video 1. Inserting the nut from the exact same start state: scripted (left, 28 steps) vs. SkillSmith (right, 10 steps).")

### 2. With a great program, the skills barely matter

| Task | Scripted | BC | SkillSmith |
|---|---|---|---|
| **Lift** | 1.00 · 54 steps | 1.00 · 54 | 0.99 · 35 |
| **Stack** | 0.97 · 95 | 0.99 · 97 | 0.94 · 86 |
| **Can** | 1.00 · 157 | 1.00 · 150 | 1.00 · 100 |
| **Square** | 1.00 · 173 | 0.98 · 178 | 0.98 · 121 |

*Table 1. Full-task success rates (100 test seeds) and mean episode length using hand-written programs.*

Here was the first reality check: if you write a clean, well-engineered program, all three skill types solve the tasks. SkillSmith is even slightly behind on *Stack* (0.94 vs. 0.97, with overlapping intervals). The main difference is simply speed, cutting total episode length by 10–36%.

![Side-by-side animation of the whole Can task with the same program and seed: scripted skills on the left finish after 157 steps, SkillSmith skills on the right after 102.](video-can.webp "Video 2. The exact same Can program and seed: scripted skills finish in 157 steps (left), while SkillSmith finishes in 102 (right).")

In fact, getting *Square* to 1.00 with scripted skills didn't require better skills at all—it required a better *program*. My first draft carried the nut over the peg with its handle pointing away from the robot, putting the arm in an awkward, unreachable posture. Under that program, scripted skills only succeeded 52% of the time. Once I fixed the code to orient the handle toward the robot, scripted skills hit 100%. When everything is clean, program structure matters more than the skills.

### 3. Learned skills shine when things go wrong

![Grouped bars of Square success. Naive program: scripted .52, BC .52, SkillSmith .88. Actuation noise sigma 0.3: .62, .69, .95. Programs written by Claude: .75, .83, .92, where the error bars show the range over three agent runs.](fig3-hard.svg "Figure 3. Square under three stress tests. Error bars show 95% intervals (first two) and the min–max range across three agent runs (right).")

Real-world code and hardware are rarely clean. When I stress-tested *Square*, the gap between scripted and RL skills opened wide:

* **A naive program:** Starting skills from awkward poses dropped scripted and BC skills to 0.52. The RL skills recovered and hit **0.88**.
* **Noisy actuation:** Adding Gaussian noise ($\sigma = 0.3$) to every action dragged scripted skills down to 0.62, while RL skills held steady at **0.95**.
* **LLM-written programs:** When Claude wrote the code, RL skills reached **0.92** and were far more consistent across runs (0.90–0.94, compared to a wild 0.50–0.96 swing for scripted skills). On the three easier tasks, every method stayed near the ceiling.

![Two filmstrips of the same Square episode. With scripted skills, the nut is carried to the peg, jams on its top and falls; two regrasps fail. With SkillSmith skills, the same program grasps, carries and inserts the nut.](fig4-naive.webp "Figure 4. Same naive program, same seed. Scripted skills jam the nut on the peg and fail to recover (top); SkillSmith smoothly completes the insertion (bottom).")

![Side-by-side animation of the naive Square program on the same seed: with scripted skills the nut jams on the peg and the retries fail after 427 steps; with SkillSmith skills the nut is inserted after 164 steps.](video-naive-square.webp "Video 3. The episode from Figure 4 in motion: 427 steps of failed retries (left) vs. a clean 164-step finish (right).")

### 4. Code generalizes across layouts; end-to-end policies don't

![Grouped bars of Square success with the peg where training saw it and with the peg moved by 8 cm in x and y. Default: scripted 1.0, BC .98, SkillSmith .98, SkillSmith with insert trained over peg positions .92, end-to-end BC .82, end-to-end BC+RLPD .95. Peg moved: 1.0, .99, .72, .92, .18, .31.](fig5-layout.svg "Figure 5. Square with the peg in its default spot vs. shifted by (−8 cm, +8 cm). 100 seeds per bar.")

Why bother stitching skills with code at all? An end-to-end BC+RLPD policy hit 0.95 on *Square*—nearly matching the stitched programs. 

Then I moved the peg by 8 cm in $x$ and $y$. The end-to-end policy collapsed to **0.31**. Meanwhile, the stitched program simply read the new peg coordinates and handed them to the skills.

That said, relative inputs alone didn't save my first RL `insert` skill: it dropped from 0.98 to 0.72, while scripted skills stayed at 1.00. Even though its observations were relative to the peg, it had only ever practiced with the peg in one spot. Once I trained `insert` across a range of peg positions, it held steady at **0.92** in both layouts.

### 5. Transferring to MimicGen took more than relative inputs

![Grouped bars of task success on five MimicGen variants for scripted, BC, SkillSmith and SkillSmith with adaptive skills. Square wide layout: .84, .84, .82, .87. Square wide with rotated peg: .76, .54, .50, .89. Stack wide: .97, .97, .87, .95. StackThree: .87, .83, .32, .52. StackThree wide: .93, .93, .20, .72.](fig6-mimicgen.svg "Figure 6. Zero-shot transfer to five MimicGen variants (100 seeds per bar): scripted, BC, original SkillSmith, and adaptive SkillSmith.")

When I pushed the same programs onto the five MimicGen variants (*Square D1/D2*, *Stack D1*, *StackThree D0/D1*), my original RL skills struggled, averaging just **0.54** compared to **0.87** for scripted skills. Three-cube towers were a disaster (0.20). Worse, every individual skill proudly reported "success"—right before the tower collapsed onto the table.

![Two filmstrips of a three-cube stacking episode. With the original skills, grasping the third cube knocks the first cube off the second, and the final place lands on a toppled tower. With the adaptive skills, the tower is built.](fig7-towers.webp "Figure 7. Same StackThree seed: the original RL skills knock over the existing tower while grabbing the third cube (top); the adaptive skills keep the tower intact (bottom).")

Fixing this didn't require a new RL algorithm. It took three changes to *how* the skills were trained:

1. **Work in the skill's own frame.** `insert` now observes and acts in the peg's coordinate frame, trained across varied peg positions and orientations.
2. **Train across realistic clutter.** Nuts and cubes spawn anywhere during training, and cube skills practice in scenes that already contain towers and other blocks.
3. **Demand clean handoffs in the success test.**
   * A grasp must hold the nut level by its handle.
   * A place must leave the cube within 6 mm of center, with the arm nearly still.
   * Nothing else in the scene is allowed to move.

Those three changes lifted the MimicGen average from **0.54 to 0.79**—pushing rotated-peg *Square* from 0.50 to **0.89** and wide *StackThree* from 0.20 to **0.72**. When Claude wrote the program for rotated-peg *Square*, the adaptive skills scored **0.90** vs. 0.54. They didn't lose anything on the original tasks (0.98–1.00), though on three-cube stacking, they still trail the slow, careful scripted skills (0.72 vs. 0.93).

### 6. The real lesson: RL satisfies the test, not your intent

The most valuable takeaway from this project came from watching the RL skills fail. RL is a relentless optimizer: it will find the exact, razor-thin edge of whatever success test you write.

* **Grasping:** My first `grasp_nut` test only checked if the nut was "held and lifted." RL quickly found faster, sloppy grasps that left the nut tilted in the gripper—which immediately broke the downstream insertion. Requiring the nut to be level and held by the handle boosted *Square* from 0.87 to 0.98.
* **Placing:** A `place` test that allowed a 2 cm margin of error produced placements *right at* 2 cm. One slightly off-center cube is fine; a stack of three topples.
* **A subtle bug:** My first "nothing else moved" check accidentally flagged objects settling in the first few frames after a simulator reset as a disturbance, causing the very first grasp of every episode to fail. Iterating through three versions of the stacking tests moved wide *StackThree* from 0.26 → 0.46 → 0.72.

Scripted policies don't suffer from this. They are slow and careful by construction, not by optimization.

### 7. A quick peek at self-improving playbooks (preliminary)

My original proposal included a harness that improves itself over time, and I kept a lightweight version of it here. After each training task, a second agent reads the execution traces and updates a short "playbook" of lessons learned. I then froze that playbook and gave it to the coding agent on a held-out layout (*Square* with the moved peg).

With the trace-learned playbook, held-out success hit **0.87**, compared to **0.70** without one. A playbook generated from the API docs alone (no traces) scored **0.66**, so the boost isn't just from having a longer prompt. Hand-written workspace tips scored **0.80**. With only three agent runs per condition, this is an encouraging signal rather than a conclusive result.

---

## Honest Limitations

* **No perception:** Everything here uses exact object poses from the simulator.
* **Imperfect teachers:** The scripted baselines were written by Claude Code. Part of RL's gain—especially on the 0.60 insertion—comes from fixing weak scripts; a finely hand-tuned controller would narrow the gap.
* **Tasks weren't held out from design:** While every evaluation used fresh test seeds, I designed the success tests, reach-aware program, and adaptive training while inspecting failures on these same tasks.
* **Small sample sizes in places:** Agent experiments used three runs per setting (two on MimicGen). Most RL skills used one or two training seeds (though `insert` used three per variant, with 5 of 6 runs hitting 1.00 validation success), and I selected the best checkpoint on separate validation starts.
* **Peg rotation was a freebie:** The square nut's hole has enough clearance that the peg fits at any angle, so the "rotated peg" MimicGen variant mostly tests position.
* **Tool Hang is still pending:** I have it rendering, but no results yet.

## Looking Back at the Proposal

My original proposal was much broader: code-as-policy with pretrained visuomotor policies, RL-trained skills, and a self-evolving harness across both robomimic and RoboDojo. After feedback that the scope was too wide, I narrowed it down to one simulator and a tighter set of tasks.

* **Done:** The robot API, robomimic baselines, and the full RL path (BC + RLPD skills compared against scripted, BC, and end-to-end baselines).
* **Pivoted:** Pretrained visuomotor policies became skills bootstrapped from code-written demos; held-out tasks became held-out layouts (moved peg and MimicGen); the self-evolving harness became the preliminary playbook experiment.
* **Left on the table:** RoboDojo evaluation.

Overall, it landed somewhere between my 75% and 100% goals—just in a slightly different shape than I first pictured.

## Code

The repository isn't public yet, but it includes the skill environments, scripted policies, the BC/RLPD training pipeline, the robot API and evaluation suite, the agent loop, and the MimicGen port to robosuite 1.5.

## AI use

As the [course policy](https://cs2680.com/policy.html#ai-policy) requires, I am disclosing that I used Claude Code (Claude Opus 5.5) to do the implementation for the project. For this post it made the figures, from my leaderboard and run data, and wrote the alt texts and drafted the blog. For the final version, I wrote the text entirely and used Claude code to commit and create pull request. 