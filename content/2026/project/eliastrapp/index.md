---
title: "An agent for text-to-CAD laser beam layout design"
date: 2026-12-08
authors: ["Elias Trapp"]
summary: "Designing optical beam layouts for laser physics is a tedious task; here, I design an agent that does exactly that. This agent is able to achieve the same solve rate as Claude Code while being 6-times cheaper."
tags: ["agent-design", "evaluation", "cad"]
draft: false
toc: true
---


## 1. The problem, and the gap

I work in experimental neutral-atom quantum computing, where each qubit (a trapped single atom) is manipulated by laser light. Often, the largest, and most tedious, challenge is to distribute laser light through optical fibers to the various places on the experiment where it is needed. Typically, one would build such an optical layout by hand: Parts such as mirrors and mirror mounts, rotation stages, beam blocks, polarization-selective components and active devices like acousto-optic modulators (used for switching light on or off within nanoseconds) arrive as individual components, and the experimentalist (i.e., me) needs to assemble these components onto pedestals at one common beam height, and then align the laser light through these components from scratch. This is a lot of work and can be quite messy - an example of what this may look like is shown in Figure 1a.

More recently, as quantum computing companies are on the rise, experimentalists have been working towards streamlining this tedious process. A recent development is the Python package "PyOpticL" from the University of Massachusetts, which naturally interfaces with the free computer-assisted-drawing (CAD) software "FreeCAD". Here, one starts from an empty layout, and must select and place components manually still, but they are arranged on a machined aluminum baseplate together with machined adapters for select optical components, that then can simply screw into the baseplate. Such an assembled baseplate is shown in Figure 1b. One big perk of PyOpticL is that it traces the laser beam through and along the optics you place, which helps visualize and lets you verify the optical layout as a user. This was a welcome advance, and one that I had been using already prior to this project. Yet, there is still tremendous labor involved: Not only does it require at least some degree of knowledge in CAD design, but also the manual selection and placement of components takes lots of time too.

{{< figure src="figures/fig1_status_quo.webp" alt="Two photographs of baseplate layouts." caption="**Figure 1.** (a) Example of an optical beam layout built by hand on an optical table: every mount is placed and aligned one by one. Photo: Levine et al., Phys. Rev. A 105, 032618 (2022). (b) Example of a production result from the PyOpticL package: a machined baseplate accommodates the user-selected optical components, but every part and distance is typed in by hand. Photo: UMass Ion Trappers." >}}

Unfortunately, since the task of laser beam layout design is quite specific, commercial CAD software and their integrated AI tools (such as AutoDesk Fusion) are of little help. Inspired by using PyOpticL with Claude Code, I thought: Why not build an agent that has the user state the desired function (such as, "design me a layout that takes one optical fiber input and splits it into four, each with optical switches?") and then builds the optical layout end-to-end? This would need to include:

1. selecting the optical components that would fulfill the user request,
2. arranging the components automatically in the correct sequence (a.k.a., "solving" the optimal layout),
3. running various checks and ensuring conformance to a few internal design rules,
4. naturally interfacing with CAD software (I choose FreeCAD),
5. allowing export of the aluminum baseplate and any adapters ("workshop files"),
6. exporting a parts list and price estimate for any of the optical components. 

Only points (4) and (5) exist in the PyOpticL package. In Table 1, I summarize what exists and what my agent's capabilities are.


| | traces the beam | places the parts | checks that the design can be built | hands to the workshop |
|---|---|---|---|---|
| CAD + AI (Autodesk Fusion) | no | no | no | no usable layout |
| PyOpticL | yes | no: the person types in every part and distance | no | baseplate |
| Claude Code + PyOpticL | yes | yes, by the model | no | baseplate |
| my agent | yes | yes, by a solver | yes, against 20 design rules | CAD files and a priced parts list |

**Table 1.** Current alternatives to my proposed agent, and the gap my agent intends to fill.


## 2. What I built

{{< figure src="figures/fig2_pipeline.svg" alt="Image of workflow." caption="**Figure 2.** Workflow of my program. Dark blue: the model. Light blue: programs without a model. White: what goes in and what comes out." >}}

Following the user request, the model writes a human-readable schematic of the parts: In the below example, light comes in at 633 nm wavelength, passes what is called a half-waveplate that sets the light polarization ("hwp"), then hits a polarizing beamsplitter ("pbs"). This arrangement of one hwp followed by one pbs is a common technique to divide one in-going beam into two, where the optical power in the two output paths can be tuned using the hwp. Then, after the pbs, one port (the reflected one) is immediately an output, whereas the transmitted port again is met by a hwp and a pbs to be split again; this time, both splits are outputs.

```json
{
  "name": "three unequal shares",
  "wavelength_nm": 633,
  "input": {"label": "IN", "port": "PAF2A-7B"},
  "chain": [
    {"hwp": 22.5, "label": "first"},
    {"pbs": {"reflected":   [{"out": "HALF"}],
             "transmitted": [{"hwp": 25.38, "label": "second"},
                             {"pbs": {"reflected":   [{"out": "THIRTY"}],
                                      "transmitted": [{"out": "TWENTY"}]}}]}}
  ]
}
```

After the sequence of the layout is determined by the model, my solver includes all functional components (like hwp or pbs) and arranges them optimally on a baseplate, adding mirrors to steer the beam as needed. Here, "optimal" refers to the smallest baseplate size, but also the number of mirrors is considered. For example, one could make an exceptionally compact layout, but use far too many mirrors to steer the beam than necessary, which would drive the cost of parts up and add instability to the layout. So, there is some trade-off between them, which attempts to keep the cost down while still prioritizing compactness of the layout. In addition, a few components are mandated by internal design rules. Those are slightly specific to my line of work so I shall not go into too much depth, but they include best-practices and knowledge of my field and guarantee that the resulting beam layout is functional and actually useful for physicists like myself.

Then comes the build. It runs headless under the FreeCAD software and makes the 3D model of the assembly, traces the beam onto or through every component, and tests a few design rules (such as no collisions, every optic hit in the center, beams fit any aperture it passes through, and so on). It also checks against the 20 design rules.

My agent loops around the solver and the build. The model is given a guide to writing schematics, the design rules, and 9 example schematics. It then writes the schematic based on the user request, hands it to the solver which hands it to the builder. The agent then reads what came back and either says it is finished or changes the schematic and builds again, at most 6 cycles in an attempt and at most for one hour. As such, the model is asked again only when a check fails, which reduces model calls and drives the compute cost down.

{{< figure src="figures/fig3_design.webp" alt="A rendered result." caption="**Figure 3.** Example for a finished design: light from one fiber is shared equally and each arm switched by its own modulator. It is the reference design for one of the tasks, solved and built for this post." >}}

There are three supporting tools that round out the capabilities described above:

1. A user interface, where on the left the user can chat with the agent and on the right a rendered CAD model can be viewed from all angles. The user can follow up, and add more elements to a design or request changes here.
2. An independent export review, where the finished design is rebuilt from scratch and verified once more. I felt this was necessary, because the combined cost of one baseplate with components can be around 10,000 to 20,000 USD, so it is imperative the design be functional.
3. A parts import. Now, all available optical components and their individual CAD files, together with some of their properties, are stored in a model database. With the import function, a part not natively shipped with my model bank can be added: all that is needed is the part's CAD file (in .step format) and a data sheet, if available. An "import agent" then measures the part's model and proposes where the beam goes and how the part is fixed onto the baseplate, asks for manual confirmation of the user, and then writes the part into the library. One part was imported this way, which was included in the design tasks described further below.

{{< figure src="figures/fig4_window.webp" alt="Agent interface." caption="**Figure 4.** The agent interface. To the left the user submits (change) requests through the chat; to the right, the rendered model can be viewed from all angles after it passed all internal checks and its validity is confirmed." >}}


## 3. Evaluation

Given a user request stating the desired function of the beam layout, the agent must deliver a design that passes every check in at least 70% of its attempts on new tasks with an API cost below 5 USD per attempt. In addition, my agent must do at least as well as Claude Code, standalone and with the beam layout solver as described above, on the same tasks. This slightly differs from my proposal, where my goal was to have the agent be 5 times faster than myself at designing by hand.

The above was first measured on 15 tasks, but they turned out to be "easy": Every version passed nearly everything because the test was too close to the design examples the model was shown previously. So, I wrote 10 "hard" tasks, based off of my personal experience in the lab on real-world setups that are either common, already implemented, or needed. 

Here are 5 of the 10 examples from the hard task set: they ask for more parts than the first, for numbers that have to be worked out, and for things no example shows:

| design task | what is asked | what it tests |
|---|---|---|
| `rack_1x4_780` | Take light from one fiber and share it equally among four fibers, each with its own fast switch. | Tests scale; this is the largest design with over 40 parts on one plate and four beam paths that must not run into each other's mounts. |
| `shift_250_780` | Shift the frequency of the light up by exactly 250 MHz (using an acousto-optic modulator ("AOM")). | Tests reasoning; no single AOM in the model bank can do this. The design has to chain several together so that their shifts add up to 250, which hasn't been done for any other task. |
| `scan_two_double_passes_780` | Build a box whose output frequency can be tuned up and down without the beam moving. | Tests knowledge; tuning an AOM switch normally steers the beam off its axis. The fix is to send the light through the switch twice (for each beam individually). |
| `isolator_420` | For blue light, protect the laser with an optical isolator, then send 70 % to one fiber and 30 % to another. | Tests the correct use of imported parts; the optical isolator is an imported part, and the test judges whether an imported part is equally functional as one natively in the model bank. |
| `edit_mot_rack` | Start from an existing design that shares light among three fibers, and add a fast switch to each output. Everything else stays. | Tests design changes; the agent must change what is asked from a present design without altering the rest. Three added switches also lengthen every path, so the beam requires reshaping to still fit through them. |

**Table 2.** Examples of hard tasks my agent was tested against.


After the easy tasks were unable to tell apart my contribution from Claude Code, the hard tasks were benchmarked against five different configurations: my agent, two stripped-down forms of it, and Claude Code with and without my solver. The goal is to give Claude Code the specific tools I developed, and see if it can outperform my agent.

| version | what it is | what it answers |
|---|---|---|
| **My agent** (`full`) | my full pipeline: the model writes a schematic, my solver places the parts, the build checks, the agent repairs | the complete system |
| **My agent, no solver** (`no_solver`) | the same agent and limits, but the model writes the layout script itself (no solver) | what the solver is worth |
| **Claude Code + my solver** (`claude_code_solver`) | Claude Code using all the same tools as my agent, including the solver. | what the agent I developed adds to a general agent that uses the same tooling |
| **Claude Code** (`claude_code`) | Claude Code using all the same tools as my agent, excluding the solver. As in the "my agent, no solver" configuration, the model places the parts itself. | the strongest out-of-the-box alternative |
| **Model alone (1 attempt)** (`direct`) | One pass of the workflow shown in Figure 2, without the verification loop. | what the agent-repair loop is worth, and what iteration buys you in solve rate |

**Table 3.** The five configurations that were tested with the hard tasks.

My test protocol first froze all 10 hard tasks, their checks, a pass rule, and every setting before the first attempt. Every attempt starts fresh and doesn't know about other attempts. 8 attempts run at once to save machine time (so these test runs cannot be used to judge the time per attempt due to finite parallel computing resources). Claude Code ran unattended in a fresh copy of the repository, nowhere near my agent. Each hard task was run 3 times by each configuration, all with the same model (`claude-fable-5-2`, effort `high`) and the same judge. My agent may use at most 6 solve-and-build cycles and 60 minutes per attempt, and it must finish by itself within that time. Claude Code has the same 60 minutes but may build as often as it likes; at the 60 minute mark it is stopped, and the answer that is there is judged. I realized this is slightly asymmetric - in 2 of its 30 attempts my agent ran into the hour with a parts list that was already correct, while the solver was still placing it. By the pass rule as fixed these two count as failed (27 of 30). Judged the way Claude Code is judged they would've counted as correct (29 of 30). To ensure a valid comparison, I used Claude Code's pass rule uniformly also for my agent, which was decided afterwards.

I used the following metrics to evaluate the five configurations:

1. Number of correct designs per run; a design is "correct" if it passes all checks from an external test program, doesn't break any design rules, and meets all user specs (within a tolerance).
2. The model API cost per run; 
3. Auxiliary metrics: The time per attempt, how often the model is asked, and number of tokens written.



## 4. Results

### A. Correct designs

Figure 5 shows the number of correct designs of the 10 hard tasks in the five test configurations. In general, my full agent pipeline and Claude Code when using my solver are even in terms of correct designs at 29/30 of the hard task attempts. When neither have the solver at their disposal, i.e., when the model places the parts, solve rate drops to 27 and 26, respectively. This means that the dedicated solver does increase the chance to achieve a correct design, but both Claude Code and my agent are equally good at achieving a correct design when the solver is available. In addition, comparing the model alone with one attempt versus my full agent, the iterative loop shown in Figure 2 significantly increases the design correctness. 

{{< figure src="figures/fig5_correct_designs.svg" alt="Result matrix." caption="**Figure 5.** Number of correct designs for the 10 tasks with 3 attempts each, for all five test configurations. I compare my agent with and without the part-layout-solver against Claude Code with and without the part-layout solver. Black lines: 95 % interval over the 10 tasks. Hatched: correct, but my agent had not finished within its hour, so it does not count by the pass rule as fixed before the runs. Cost and time are means per design; note that 8 attempts are running at a time, so the time-taken-to-solve is not representative for any given single design task." >}}


### B. Cost

My agent is by far the cheapest while still achieving high correctness, though a lot of the gain comes from the beam layout solver. Solving the layout is rather complex, so not having the model place the optical components saves tokens written and therefore cost. Compared to the agent with the solver, the agent's cost without the solver is 5x, whereas Claude Code without the solver is 6x. Yet, the solver is not everything: Even when Claude Code has access to the solver, its cost is still about 3x higher than my agent with the solver; this means that my agent pipeline is much more efficient at the given tasks than native Claude Code, which is fantastic news. Finally, as expected, the model by itself is the cheapest of all, but only one iteration comes at the expense of much less correctness.

{{< figure src="figures/fig6_cost.svg" alt="Model cost." caption="**Figure 6.** Cost of one design run by itself for the five test configurations." >}}


### C. Calls and Tokens

The reason for the cost savings becomes clear when looking at the number of model calls and amount of tokens written. My agent pipeline, with or without the solver, has significantly (4- to 7-times) fewer model calls, because a large number of tasks are handled outside the model. Further, the agent-with-solver's tokens written are about 10x less than native Claude Code (without the solver) and 3x less than Claude Code with the solver. This is quite remarkable.

{{< figure src="figures/fig7_calls_tokens.svg" alt="Model calls and token numbers." caption="**Figure 7.** How often the model is called and how many tokens the model writes, for each test configuration. Tokens written include the model's thinking." >}}


## 5. Limits, failure modes, validity

### Limitations

There are a few limitations I can think of. One, no actual hardware has been machined based on the agent's output. While the output looks good in software and I cannot find any flaws, it has happened to me before that there are subtle issues only visible on the machined hardware. This would need to be verified. Another limitation is the number of tasks: I had only tested on 10 hard tasks in total with 3 attempts each, and the solve rate where it matters (between Claude and my agents) differed by one count only (~3%). This is presumably within variance, so I'd need to evaluate on more tasks (~100, ideally) to be sure that their solve rate is comparable.

A couple of failures include that (a) my solver is too slow to be able to solve large designs, and (b) the solver does not respect beam expansion. In the former, I've found that the solver is computationally intensive and therefore slow, particularly for larger designs, which may not be feasible at scale. In the latter, the solver is designed to strictly minimize the baseplate area (i.e., shoot for a compact design) while saving auxiliary parts (i.e., fewest mirrors possible). However, a few properties are neglected, for example beam divergence: Laser beams naturally diverge as a function of the distance they travel, and if that distance becomes too large the design is refused because the beam no longer fits through the optical component's aperture. This had happened in my tasks, and remains a real possibility for complex designs.

Regarding validity, the only larger issue that comes to mind is that I not only had 10 tasks, but also I wrote all of the tasks. In the end, beam layouts are not THAT different from each other, and it is possible that even for harder tasks the agent is able to draw on its training set more than it should. I think designing more tasks, and testing the agent pipeline on those tasks with more attempts to tackle the variance in solve rate would be very helpful and further verify my designs.

## 6. Proposal goals and what changed

In my proposal, I stated the project goals as follows:

- **75%: layout maker.** From a functional request and known parts, choose order, spacing, orientation, and beam routing automatically. Deliver a checked baseplate, preview, export package, curated library, and baseline measurements for a bounded family of small layouts. No individual placements are supplied.
- **100%: part adder.** Import unfamiliar components, define optical and mounting interfaces with guided input, and generate needed risers or adapter plates from templates. Save them for immediate use in layout mode. Complete the held-out evaluation and ablations.
- **125%: reusable subsystems.** Save complete layouts as parameterized modules with defined beam inputs and outputs. The agent loads and adapts instances, plans their interconnections and any beam branching, and places them in a larger checked system. Demonstrate at least two module instances composed from a functional request without manually specifying the network.

I certainly reached the 75% and the 100% tasks, as I built the text-to-CAD agent such that it can create any requested beam layout from a functional request using known parts, choosing part order and beam routing automatically. Also the checked baseplate, any preview in the tool, and the export works fully. I also worked out the part adder fully, where new components can be uploaded and be automatically included in the beam layout when the desired function requires it. I did not explicitly reach the 125% goal, but only because I ran out of time. I think it is very easy from this fully functional tool to request and iterate on a larger-scale subsystem, and have this one saved to be reusable for any other users in the future. I will likely work on this on my own time.

What changed from the proposal is that, initially, the motivation was to save time, and I wanted to benchmark my agent against the time it would take me to manually create the same beam layout. While I did not explicitly make this comparison, in my demo run the agent made a baseplate of medium complexity within 3-5 minutes for the demo design; at least from my experience making baseplates with PyOpticL, the same baseplate would've taken me a couple hours. I understand this is not a quantitative comparison, but I did not have the capacity to truly time myself create a baseplate from scratch - yet, I believe my past experience making baseplates is a good indicator for how much time my agent will save me in the future.


## 7. Public repository or demo

I chose not to make those public at this time.

## 8. AI use

I had one "worker" session of Claude Code, and another "review" session. I had the worker session implement all changes to the code, while the review session was only allowed to read the workspace; I iterated with the review session on how we should prioritize which task and what to do next, then had it print out the instructions and fed those to the worker session. This was a surprisingly efficient way of achieving what I wanted.

What helped most is that I came in with a concrete idea: I knew exactly what I was looking for and was able to judge what is good versus what is not. I initially gave Claude a very clear list of details on how I envision the implementation, and from there we divided the build-tasks into steps and then went through them one-by-one. An important milestone also was how I set up one of the final overnight sessions, where I instructed the worker to work through the night on a list of tasks and scheduled when the worker was supposed to be finished. I only used Claude Fable 5.2 on High for my two sessions. The total API cost associated with my worker session was about 2,500 USD, and the review session was rather negligible. 

A couple things that went wrong is that, initially, the chosen task set was too easy; essentially everything passed. I then had to repeat the tests last-minute on harder tasks to have a valid comparison between the five configurations. In addition, as mentioned above, the pass rule was uneven between how my agent versus Claude Code is judged, which was a mistake Claude made that we caught only after the evaluation was already running.

Besides that, everything went very much according to plan, and Claude did exactly what I was hoping it to do. I think much of it came from the fact that, like I mentioned, I had an exact idea of what I wanted and I knew how to communicate it to Claude; in previous assignments, that was not quite the case. In short: know what you're talking about, then Claude will, too.