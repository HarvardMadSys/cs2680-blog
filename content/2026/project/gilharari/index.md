---
title: "MD Doctor: Efficient Scientific Debugging through Physics-Aware Verification"
date: 2026-12-08
authors: ["Gil Harari"]
summary: MD Doctor extends a molecular simulation agent with fixed, model-free physics checks to identify and repair 
         scientific errors in simulations that run without errors. MD Doctor raises the repair rate over the baseline
         with every model tested, at about half the cost of LLM-based verification.
tags: ["agent-design", "evaluation", "testing"]
draft: false
toc: true
cover: "cover.webp"
---


*tl;dr* Successfully executed molecular simulations can still yield physically incorrect results. MD Doctor augments
LLM-based simulation agents with model-free physics checks, improving repair rates across all evaluated LLMs. Compared 
with full LLM-based verification, MD Doctor is substantially more computationally efficient, although its relative
repair effectiveness depends on the underlying model.


## Introduction

### Molecular simulations

Molecular dynamics (MD) simulates atomic motion by computing interatomic forces and integrating Newton’s equations of
motion over many femtosecond-scale timesteps [[1]](#ref-1). 
MD is used to study a wide range of materials and biomolecules, with the resulting simulation used to compute 
physical, thermodynamic observables that are averaged over the trajectory. The objective is often measuring some
physical property (e.g., density, diffusion coefficient, reaction rate).

![](md_explainer.svg "Molecular dynamics simulation. The black arrows represent the forces acting on the atoms, and the
yellow line is the trajectory of the yellow atom.")

For example, in the following animation we increase the temperature of a copper crystal, slowly melting it. 

![](md-toy-melt.webp "A 2D copper crystal melting as its temperature is raised in an MD simulation. The color of each 
atom indicates whether its local environment is crystal-like or liquid-like (determined by a coordination analysis).")

LAMMPS [[2]](#ref-2) is a widely used, open-source MD simulation package.

### Why agents?

Setting up a simulation requires numerous decisions that involve domain expertise: units, force field, thermostat,
timestep, equilibration and sampling durations, and output analysis [[3]](#ref-3). Getting all of these right can be 
fiddly, and mistakes can lead to erroneous results. Agents such as LammpsAgent [[4]](#ref-4) can automate this process
by writing the simulation script, running LAMMPS, and revising the script until it runs without errors.

### The gap

The problem is that a simulation can run without errors and still produce physically incorrect results. Existing agents
check that the simulation runs successfully, yet they do not explicitly check its physical validity (e.g., whether the 
timestep is too large, the units are incorrect, the system is not equilibrated, or the analysis is faulty)
[[5]](#ref-5)[[6]](#ref-6). 

Existing benchmarks for MD agents, such as MDGym [[7]](#ref-7), test the agent's ability to write a simulation script.
However, MDGym's public tasks have no ground truth values so it cannot benchmark whether a simulation that runs 
successfully gives the right answer. We therefore built our own evaluation suite specifically for repairing physically 
faulty simulations (see [Evaluation method](#evaluation-method)).

For example, consider a task that asks to measure the self-diffusion coefficient of liquid copper at a temperature 
of 1450 K with a LAMMPS input script template:

```text
# Liquid copper at 1450 K and zero pressure: self-diffusion coefficient

units           metal
atom_style      atomic
boundary        p p p

# 864 atoms, started on an expanded fcc lattice
lattice         fcc 3.75
region          box block 0 6 0 6 0 6
create_box      1 box
create_atoms    1 box
mass            1 63.55

pair_style      eam
pair_coeff      1 1 Cu_u3.eam

neighbor        1.0 bin
neigh_modify    every 1 delay 5 check yes

velocity        all create 3000.0 283007 mom yes rot yes dist gaussian
timestep        0.002

thermo          5000
thermo_style    custom step temp press density pe

# equilibrate at 1450.0 K and zero pressure
fix             1 all npt temp 1450.0 1450.0 0.2 iso 0.0 0.0 2.0
run             20000

# production: mean squared displacement every 20 steps
reset_timestep  0
compute         msd all msd com yes
variable        t equal step*dt
fix             out all ave/time 20 1 20 v_t c_msd[4] file msd.dat
run             60000
```

The script includes the correct commands to run the simulation at 1450 K:

```text
velocity        all create 3000.0 283007 mom yes rot yes dist gaussian

# equilibrate at 1450.0 K and zero pressure
fix             1 all npt temp 1450.0 1450.0 0.2 iso 0.0 0.0 2.0
run             20000
```

The script runs successfully at the requested temperature of 1450 K. However, the resulting diffusion coefficient is 
close to zero ($0.00023\ \text{Å}^2/\text{ps}$), far below the reference value ($0.399 \pm 0.088\ \text{Å}^2/\text{ps}$). When
inspecting the trajectory, we can see the crystal hasn't melted. 

![](t10-faulty-traj.webp "The given script's run at 1450 K, one frame every 2 ps. The color of each atom represents its
phase, which is determined by a coordination analysis. At least 98% of the atoms stay crystal-like throughout.")

This is likely due to the initial conditions: we start from a perfect crystal with no defects or surfaces (due to 
periodic boundary conditions). Heating it to 1450 K superheats the crystal without actually melting it. 
Meaning, the simulation runs successfully, at the requested temperature, yet not in the physical conditions required
(phase).

## LammpsAgent (Baseline)

LammpsAgent is an open source scientific agent developed as part of the Universal Research and Scientific Agent (URSA) 
framework by Los Alamos National Laboratory [[4]](#ref-4). Given a task statement, it writes (or rewrites) the LAMMPS 
script, runs it, and revises it if the run fails. Once the simulation runs successfully, the agent reports the result. 
The agent checks that the simulation runs without errors, but not explicitly that the physics is right.

![](lammpsagent.svg "The LammpsAgent pipeline.")

This is the pipeline we use as the baseline and extend with physics-aware verification.

## MD Doctor

MD Doctor augments LammpsAgent with physics checks, diagnosis, and repair. The pipeline is as follows:
1. Statement parsing - **one** model call turns the statement into a spec: ensemble, temperature, pressure, number of 
   atoms, phase, units.
2. Model-free checks - a fixed set of 19 checks is performed after the simulation concludes. The checks can be 
   categorized into three classes:
   1. Input script - system size, density, force field, element map, timestep, ensemble, pressure, temperature, 
      thermostat dynamics.
   2. Output log - warnings, atom count, motion, neighbor list, energy conservation.
   3. Analysis - analysis runs, phase, equilibration, sampling, extraction. 
   
   Each check returns pass, fail, or abstain, along with an explanation and quantitative evidence.
3. If all checks pass, MD Doctor outputs the returned value. If one or more of the checks fail, MD Doctor passes the 
   diagnosis to the model which revises the script, and then reruns it. The output is checked again, and this is 
   repeated until no checks fail or a budget is exhausted.

![](md-doctor.svg "MD Doctor pipeline. After each successful run, fixed physics checks read the script, log and outputs. A failed
check sends a diagnosis back to the model for repair.")

Running fixed model-free checks is cheap and saves the model from having to reason about the validity of the entire 
simulation. It uses the diagnosis it gets from the checks as a hint and can focus on how to fix it.

### Example: the copper crystal that never melts

Returning to the copper example, here is what MD Doctor finds after the first simulation run:

![](md-doctor-round1.webp "MD Doctor's first round of checks on the copper run, the diagnosis it sent to the model,
and the model's correction.")

The phase check identified that the atoms were vibrating in place rather than diffusing (as they would in a liquid). 
Given the diagnosis, the model added a melting stage before equilibration, heating the copper to 2900 K and then cooling
it back to the target temperature of 1450 K (at 2900 K the copper lattice cannot superheat and melts even without
impurities). The extraction check also identified an issue with the analysis script, which the model corrected by 
changing the time window used to compute the diffusion coefficient.

Looking at the new trajectory, we can see that the copper indeed melts, and the resulting diffusion coefficient
($0.387\ \text{Å}^2/\text{ps}$) is close to the reference value ($0.399 \pm 0.088\ \text{Å}^2/\text{ps}$).

![](t10-corrected-traj.webp "The revised simulation, including the added melting stage. The color of each atom indicates
whether its local environment is crystal-like or liquid-like (determined by a coordination analysis).")

## Evaluation method


### Workload: the test suite

To build and evaluate the different harnesses, a benchmark of 42 tasks was built, each consisting of a task statement
and a simulation script that runs without errors. Of these tasks, 32 contain deliberately injected physical faults
into the LAMMPS input script and 10 are controls (physically correct simulations).

The injected faults span eight failure modes:
1. Units and parameters.
2. Initial conditions.
3. Force-field details.
4. Sampling and uncertainty.
5. Ensemble and thermostat.
6. Integration stability.
7. Equilibration.
8. Analysis and extraction.

Each task asks for the value of a physical observable. A faulty script runs successfully but reports an incorrect value.
An agent succeeds in repairing a task if the resulting value is within tolerance of the reference value. For control 
tasks, the value must remain within tolerance.

The tasks were split into a development set which included 14 tasks used to inform the building of the checks for MD 
Doctor, and a test set, which included the rest of the tasks and was used for held-out evaluation. All the results 
presented here are on the 28 task test set (22 fault, 6 control), with each run conducted over three seeds.


### Harnesses

In addition to the vanilla LammpsAgent baseline, to evaluate the benefit of using model-free checks, we also implemented
a full LLM check baseline. After each successful simulation run, the model is asked to check the physical validity of 
the simulation and revise the script if it identifies a problem. Unlike MD Doctor, both verification and repair are 
performed by the model.
![](full-llm-check.svg "Full LLM check pipeline.")

We also include Claude Code as a general-purpose coding agent baseline.

Thus, the four evaluated harnesses are:
1. LammpsAgent (baseline).
2. Full LLM check.
3. MD Doctor.
4. Claude Code.

### Models

1. Qwen (served via the course's API as the `standard` model).
2. Claude Haiku 5.5.
3. Claude Sonnet 5.5.
4. Claude Opus 5.5.

### Metrics

1. Repair rate - the fraction of faulty tasks for which the resulting observable is within tolerance of the reference 
   value.
2. Controls - how often a correct script is incorrectly flagged as faulty, and how often the resulting observable falls 
   outside the tolerance range. An agent can incorrectly diagnose a fault without actually breaking the simulation.
3. Efficiency:
   1. Total token usage (input + output).
   2. Cost in USD per run.
   3. Wall time per run.

The reference value is the mean of a correct version of the script over 16 random seeds. The tolerance is five times the
standard deviation across those seeds, with a small minimum (0.2% of the reference for most properties).

## Results


### Repair rate

![](results-repair-loose.svg "Repair rate by model and arm, mean and standard deviation over three seeds")

1. Compared to the baseline, MD Doctor consistently achieves a higher repair rate. The largest improvement is in 
   Haiku,  from 17% to 70% (53 percentage points). Notably, the baseline itself improves considerably when using 
   stronger models.
2. Compared with the full LLM check, MD Doctor underperforms with Haiku and Sonnet but slightly outperforms it with Qwen
   and Opus. Interestingly, the repair rate of the full LLM check is similar across all three Claude models (89-95%), 
   even with Haiku. In contrast, MD Doctor consistently improves when using stronger models even though the physical
   checks are all the same.
3. Compared with Claude Code (on Opus), MD Doctor is slightly ahead.

### Controls

![](results-controls.svg "Share of correct scripts declared broken (left) and observable outside of
tolerance range (right). Values are mean and error bars are standard deviation over three seeds.")

1. Compared with the full LLM check, MD Doctor consistently flags fewer correct scripts as faulty. With Sonnet and Opus,
   MD Doctor doesn't flag a single correct script as faulty.
2. Interestingly, incorrectly flagging a script as faulty doesn't necessarily mean that the agent will break it.
3. On Sonnet and Opus, every harness has at most 1 of 18 control runs outside tolerance. On Haiku, MD Doctor leaves 4/18
   controls outside tolerance, against 0 for the full LLM check and 3 for the baseline. 
4. Flags and outcomes don't always line up in either direction. Of those four Haiku runs, in two a check fired but the 
   value stayed wrong, and in the other two every check passed while the value ended outside tolerance. A wrong result 
   can pass all of MD Doctor's checks.

### Efficiency

![](results-cost.svg "Tokens (left), dollars (center), and wall time (right) per run. Values are mean and standard 
deviation over three seeds.")

1. Compared with the full LLM check, MD Doctor is 2.0-2.4× cheaper and uses 2.0-2.8× fewer tokens. It is also 1.1-1.3× 
   faster with the Claude models. With Qwen, the full LLM check is about 1.1× faster on average, though there is 
   high run-to-run variability (seems to be due to instabilities in serving speed).
2. Compared with Claude Code, MD Doctor is 4.4× cheaper, uses about 24× fewer tokens, and takes about half the time per
   run.
3. Compared with the baseline, MD Doctor costs 1.3-2.6× more per run, uses 1.6-3.1× more tokens, and takes 1.0-1.9× as 
   long.


### Repair rate by failure mode

We next break down the repair rate by failure mode, to inspect where the fixed physics checks work well and where they 
fall short compared to the full LLM check.

![](mdd-vs-llm-by-family-loose.svg "Difference in repair rate between MD Doctor and the full LLM check, per failure 
mode")

MD Doctor performs particularly well on equilibration faults (two tasks), outperforming the full LLM check by 37.5 
percentage points on average. MD Doctor with Qwen also performs better on faults related to units and parameters. 
However, the full LLM check performs better across the remaining six failure modes, with the largest difference in
analysis and extraction.

A possible explanation is that some faults (such as insufficient equilibration) can be more easily captured with a fixed
set of quantitative checks, while others are harder without the reasoning of an LLM.

### Comparison with the by-hand workflow

Three of the test tasks were repaired by hand (using the same rules as the agents - same task prompt, changes only to 
the input and analysis scripts, at most six LAMMPS runs, and no LLMs). Each task came from a different group of faults. 
However, I knew each task was broken and which group its fault came from while the agents do not. 

| Harness | Task A | Task B | Task C | Total | Time per task |
|---|:---:|:---:|:---:|:---:|:---:|
| By hand | ✓ | ✗ | ✓ | 2/3 | 9-20 min |
| Baseline | 6/9 | 5/9 | 7/9 | 18/27 | 13-35 s |
| Full LLM check | 9/9 | 9/9 | 9/9 | 27/27 | 30-44 s |
| MD Doctor | 9/9 | 9/9 | 6/9 | 24/27 | 19-35 s |
| Claude Code (Opus) | 3/3 | 3/3 | 3/3 | 9/9 | 38-65 s |

Agent counts are repaired runs over the three Claude models and over three seeds (except for Claude Code which only uses
Opus). Agent times are the median wall time per run, per model. 

For the by hand workflow, each task took 9-20 minutes and used 2-6 LAMMPS runs. In task B I found and fixed the injected
fault, but I made another revision (divided the output by the number of atoms when it was already normalized per atom)
so the final value was wrong. MD Doctor repaired 24 of 27 runs, in under 40 seconds (the 3 misses 
were Haiku on task C).

Note that I am far from a LAMMPS expert and have relatively limited experience with the software, so I would expect more
experienced users to identify and fix these faults much faster.

## Further optimizations

After establishing the method works, we made two additional optimizations to reduce the runtime of MD Doctor:
1. Pre-run checks - the checks that only require the task statement and input script are performed before running the 
   simulation. If one fails, the model can correct the script before any simulation time is spent. While the simulations
   in the benchmark are relatively short, real-world simulations can take hours or even days, so catching these faults
   before running them could save a significant amount of time.
2. Overlapping model calls - the model call that turns the task statement into a spec and LammpsAgent's initial script
   rewrite are completely independent. So here they are run in parallel.

We refer to MD Doctor with these two optimizations as MD Doctor 2.

![](md-doctor-fast.svg "MD Doctor 2 pipeline. In addition to the pre-check step, the LammpsAgent's Write and MD Doctor's
model call that turns the task statement into a spec are done in parallel.")

The following Pareto plots compare the tradeoffs between repair rate and efficiency across the different harnesses and
models:
![](results-pareto.svg "Pareto plots of repair rate against tokens, dollars and wall time per run. Values are the mean and 
error bars are standard deviation over three seeds.")

MD Doctor 2 is faster by approximately 1.1× compared with the original MD Doctor in the Claude models and 1.3-1.4× 
compared with the full LLM check (was 1.1-1.3× with MD Doctor). Repair rate is slightly increased in Qwen, Haiku, and
Sonnet, but decreased in Opus to the baseline level. The losses are spread over five tasks, and with three seeds it
remains unclear whether the changes are real or variance between runs.

The speedup from pre-run checks is limited in this benchmark since relatively little of the overall runtime is spent 
running the simulations (designed this way on purpose to allow for fast evaluations). We expect this optimization to be
much more beneficial for real-world longer simulations, where catching a fault before execution could save hours or 
even days of compute time.

## Discussion

### Main takeaways

1. With fixed physics checks silent physics failures are examined which provides the model with a concrete diagnosis and
   quantitative evidence it can act on. Compared with the full LLM check, MD Doctor matched or outperformed it on Qwen 
   and Opus but trailed it by 12–21 points on Sonnet and Haiku, at about half the cost.
2. The full LLM check achieved similar repair rates across all three Claude models, while MD Doctor benefited 
   considerably from using stronger models. This contrast is notable since in MD Doctor the same physics checks are
   performed. Both harnesses start from the same LammpsAgent rewrite, and stronger models fix more faults in it. So
   the full LLM check seems to catch most of the faults that the LammpsAgent rewrite leaves behind, and thus a weak 
   rewrite costs it less. On the other hand, MD Doctor's fixed checks miss some fault modes, so its results depends more
   on how much the rewrite already fixed. When a check does fire, the repair is about as effective as the LLM check's 
   (35 of 38 runs on Haiku).
3. The fixed checks were effective for some failure modes (e.g., equilibration), but not as much in others (e.g., 
   analysis and extraction). MD Doctor also generally flagged fewer correct scripts as faulty than the full LLM check.
4. Future directions:
   1. Improve the checks for failure modes where MD Doctor currently underperforms (e.g., analysis, integration 
      stability, thermostat/ensemble). 
   2. Improve the quality of the physics-aware feedback given to the model, both in terms of diagnosing the fault and 
      suggesting how to fix it. 
   3. Explore combining fixed physics checks with selective model-based verification. 
   4. Evaluate generalization to a wider range of unseen simulation problems.

### Limitations

1. Benchmark design - the faults in the benchmark were deliberately injected and might not be representative of the 
   faults encountered in practice, especially when multiple faults interact. While the evaluation was performed on 
   held-out tasks, the tasks were drawn from the same benchmark and failure modes used to develop the checks.
2. Physical validity vs. repair rate - a task is considered repaired if the resulting observable is within tolerance of
   the reference value. However, getting the right value does not necessarily mean that the simulation was physically 
   correct. Furthermore, passing all of MD Doctor's applicable checks does not guarantee physical validity, as the
   checks do not, and can not, cover all possible failure modes.
3. Simulation duration - the simulations in the benchmark are relatively short. In practice, running the simulation
   itself might dominate the overall runtime rather than the model calls. This could substantially change the efficiency
   trade-offs between the different approaches, particularly the benefit of pre-run checks.
4. Narrow tests - the test suite includes only 22 faulty tasks, with some failure modes only having one to two tasks.

### Proposal goals

The 75% and 100% goals were fully reached. We implemented a diagnosis-repair workflow that identifies scientific errors,
proposes corrections, and verifies them by rerunning the simulation. We also evaluated the repair rate and cost against 
multiple baselines. The 125% goal was partially reached - instead of adaptive check selection, we focused on pre-run 
script-only checks and overlapping model calls. These optimizations reduced runtime (by 2-4 s per run for Claude models)
and the number of LAMMPS reruns, but did not improve the repair rate.

A major change from the proposal was the evaluation suite. We originally intended to use MDGym, but after 
further inspection, we found MDGym's public tasks have no ground truth values and its focus is on writing simulations
not repairing them.


## Repository

[github.com/gharari1/MD_Doctor](https://github.com/gharari1/MD_Doctor)

The container kit in `repro/` can rerun all the experiments on other machines (any linux/arm64 or linux/amd64 Docker 
host).

## AI use

- Delegated to AI: Claude Code sessions with separate roles: planner, suite builder, implementer, runner, analyst, 
  reviewers. They built the harness, MD Doctor's checks, the suite, the scorer and the analysis, and ran the batches.
  Additionally, results analysis, summary of work, and figures design was also done assisted with AI.
- Done myself: Planning, design choices (MD Doctor pipeline, evaluation suite), by-hand workflow, poster, and blog post.
- Where AI misled: faulty initial implementation of MD Doctor and full LLM check (implemented both without the 
  LammpsAgent vanilla rewrite); found by discussion with the agents. Figure bugs (e.g., rounding values incorrectly);
  found by checking figures against the table.
- Cost: $166 course-API budget.

## References

<a id="ref-1"></a>[1] S. A. Hollingsworth and R. O. Dror, Molecular dynamics simulation for all, Neuron 99, 1129–1143 (2018).

<a id="ref-2"></a>[2] A. P. Thompson et al., LAMMPS, Comput. Phys. Commun. 271, 108171 (2022).

<a id="ref-3"></a>[3] E. Braun et al., Best practices for foundations in molecular simulations, LiveCoMS 1, 5957 (2019).

<a id="ref-4"></a>[4] R. Somasundaram et al., An agentic orchestration of atomistic simulations, arXiv:2607.22596 (2026).

<a id="ref-5"></a>[5] P. T. Merz and M. R. Shirts, Testing for physical validity in molecular simulations, PLOS ONE 13, e0202764 (2018).

<a id="ref-6"></a>[6] A. Grossfield et al., Best practices for quantification of uncertainty and sampling quality in molecular simulations, LiveCoMS 1, 5067 (2018).

<a id="ref-7"></a>[7] V. Kumar, et al., Mdgym: Benchmarking ai agents on molecular simulations, arXiv:2605.08941 (2026).