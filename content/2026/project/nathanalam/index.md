---
title: "Smaller Weights, Leaner Harnesses: Local 3D CAD Agents on a Single RTX 4070"
date: 2026-12-05
authors: ["Nathan Shiham Alam"]
summary: "A first-principles investigation into running 3D CAD coding agents locally on a single 12 GB RTX 4070 SUPER—comparing five local Ollama models on MeshCoder and 3DCodeBench, dissecting what actually happens inside the harness, and documenting the surprising ways things break."
tags: ["agent-harness", "3d-cad", "local-inference", "quantization", "benchmarking"]
cover: "cover.webp"
coverAlt: "Five local Ollama models on an RTX 4070 SUPER compared across the industry-standard MeshCoder and 3DCodeBench benchmarks."
coverCaption: "Five local Ollama models running on a single RTX 4070 SUPER (12 GB VRAM) across two industry-standard 3D-code benchmarks: MeshCoder and 3DCodeBench."
toc: true
mermaid: true
draft: false
---

## The Puzzle

If you have watched recent demos of frontier language models driving Blender—projects like GPT-Astra or Claude Fable—it is easy to come away thinking that 3D modeling is basically solved. You type a sentence, the model clicks around Blender through an MCP server, and out pops a pretty render.

Then you try to use it for actual work, and the magic evaporates very quickly.

In real engineering, interior design, and reality capture, "looks nice from one camera angle" is not enough. If a table leg is fifteen centimeters off the floor, the simulation breaks. If a script confuses `+Y` up (what glTF and reality-capture tools like Brush use) with `+Z` up (what mechanical engineers use), your desk lamp ends up lying on its side. Worse still, real-world scans do not arrive as tidy lists of named objects; they arrive as messy clouds of tens of thousands of triangles with floating dust and crooked walls. Driving a full desktop copy of Blender over an IPC bridge just to straighten a wall or move a chair is like renting a crane to move a coffee cup—slow, brittle, and expensive.

So I asked a simple question: **could I get rid of Blender, get rid of cloud APIs, and run a genuinely accurate 3D geometry agent right on my own desk, on a single consumer NVIDIA RTX 4070 SUPER with 12 gigabytes of VRAM?**

The first time I tried it, it was a complete disaster. I took a small local model (`bonsai-2:9b`), plugged it into a standard coding-agent CLI (**OpenCode**), and asked it to do a straightforward 3D edit. It sat there chewing through tokens for three full minutes, hit the 180-second timeout, and never wrote a single valid 3D file. Score: **0.0 out of 100**. Later, when we tested our best local model (`bonsai-2:27b`) inside OpenCode across all 12 MeshCoder and 3DCodeBench tasks, it also scored **0.0 / 100 (0/12 valid)**.

Now, it is very tempting at that moment to shrug and say, "Well, local models are just too dumb for 3D." But whenever something fails that completely, it is worth stopping and looking closely at *why* it failed. Was the model actually incapable of doing high-school coordinate geometry, or had we handed a carpenter a forty-page corporate handbook before asking him to saw a board in half?

This project—built around an open-source **GLB → GLB** 3D coding agent called **`brush-agent`** ([github.com/rush-automations/brush-agent](https://github.com/rush-automations/brush-agent))—is the story of taking that system apart piece by piece, testing five different local models on two recognizable industry-standard 3D benchmarks, and finding out which parts actually mattered and which clever ideas made things worse.

---

## Why Bother With Small Local Models?

Before getting into the experiments, it is worth asking why anyone should care about squeezing a 3D agent onto a 12-gigabyte gaming card when giant cloud models exist.

The first reason is simple: **real 3D data is often private.** A factory floor scan, an unreleased mechanical part, or a client's commercial interior cannot always be shipped off to a third-party cloud endpoint. If the model runs locally on the workstation, the geometry never leaves the building. The second reason is **economics and feel.** Editing 3D geometry is an iterative, back-and-forth craft. You nudge a shelf, check the clearance, tweak a color, and try again. Paying per token and waiting nearly a minute per cloud round-trip (our `google/gemini-4-neon` reference took **47.1 seconds** for a single task) kills that rhythm. Locally, a tuned setup finishes in **12 to 27 seconds** with zero marginal API cost and no rate limits.

The third reason turned out to be the most interesting systems lesson of the whole project. Think of a 12 GB graphics card as a workbench. You do not just put the model's weights on the table; you also need empty table space for the **KV cache**—the model's working scratchpad as it reads a prompt and writes multi-turn Python scripts. If the weights take up 9.0 gigabytes of a 12-gigabyte table, there is barely room left for the scratchpad.

That is why **1.58-bit ternary weights** (where each parameter is compressed to just $\lbrace -1, 0, +1 \rbrace$) change the game on consumer hardware. A standard 4-bit quantized 14-billion-parameter model (`qwen2.5-coder:14b`) occupies **9.0 GB** on disk and in VRAM. Prism ML's ternary **`bonsai-2:27b`** packs **nearly twice as many parameters (27 billion)** into **less space (8.3 GB)**. On the long point-cloud prompts of MeshCoder, that extra 700-megabyte headroom helped keep `bonsai-2:27b` at **100% validity (6/6 passing, zero OOMs)**, whereas `qwen2.5-coder:14b` hit Ollama out-of-memory `HTTP 500` errors on two of six objects (plus a timeout and one API `TypeError`, while staying 6/6 valid with no OOMs on the shorter text-only 3DCodeBench prompts).

![Model weight footprint vs MeshCoder accuracy inside 12 GB VRAM](fig_vram_pareto.svg "Model weight footprint (GB) versus MeshCoder score on an RTX 4070 SUPER (12 GB). 1.58-bit ternary weights pack 27B parameters into 8.3 GB—avoiding the KV-cache OOM cliff that hit 4-bit qwen2.5-coder:14b at 9.0 GB.")

---

## Taking the Harness Apart

When `bonsai-2:9b` scored zero inside OpenCode, I looked at what OpenCode was actually sending to Ollama on Turn 1. It was roughly **13,000 tokens** of general-purpose software engineering instructions, shell tool schemas, file-patching rules, and multi-agent boilerplate. None of it had anything to do with 3D coordinates, and all of it ate straight into the local model's attention and KV cache before the user's request even began.

So I threw out Blender and threw out the general-purpose CLI, and built a direct **GLB → GLB** Python loop (`brush_agent/native_harness.py`). Every input and output stays in binary glTF 2.0 (`.glb`)—the native format of Brush reality-capture scans—with per-vertex sRGB colors and zero GUI overhead.

```mermaid
flowchart LR
    A["input.glb + prompt"] --> B["Pure-NumPy Scene Inspector\n(JSON bounds, components, height slices)"]
    B --> C["Lean Native Harness (~850 tok)\nDirect Ollama API + serving controls"]
    C --> D["Python Code-as-Action\nMeshBuilder · Edit Ops · slice_clusters"]
    D --> E{"Binary glTF 2.0\nValidity & Stats"}
    E -- "Traceback / Repair" --> C
    E -- "Pass / DONE" --> F["output.glb"]
```

The whole idea rests on three straightforward engineering choices. First, **keep the prompt short**: the lean native harness uses roughly **850 tokens** instead of 13,000, a 15× reduction that tells the model just enough about the `+Z`-up coordinate contract and the `MeshBuilder` API to write one self-contained Python script. Second, **measure the world before asking the model to think**: instead of forcing a small model to waste turns writing exploratory scripts just to find out how tall a chair is, a pure-NumPy inspector runs before Turn 1 and hands the model exact meter bounding boxes, connected components, and height-band point-cloud slices as compact JSON. Third, **talk directly to Ollama's serving knobs**: the native client sets `reasoning_effort`, `temperature`, and `max_tokens` explicitly and bypasses local HTTP proxies, so nothing is hidden behind a wrapper.

Wait—if giving the model helpful tools is good, is giving it *even more* tools even better? We tested that too, by accident and then on purpose. Later in development, we added an expressive set of curved sculpting tools (`rounded_box`, `lathe`, `loft`, `sdf_sculpt`, `deform_region`) along with a prompt instruction telling the model to avoid blocky primitives. That expanded the prompt from ~850 tokens to ~1,450 tokens—and gave us a third harness configuration (**Bloated Native**) to compare directly against **OpenCode** and **Lean Native**.

| Harness Design | System Prompt | Turn-1 Geometry Context | Serving & Tool Surface | Empirical Outcome |
| :--- | :---: | :--- | :--- | :--- |
| **OpenCode CLI** | ~13,000 tok | None (shell exploration) | Generic shell/file tools; no direct `reasoning_effort` | **0.0 / 100** on both `bonsai-2:9b` (180 s timeout on editing baseline) and `bonsai-2:27b` (0/6 valid on MeshCoder, 59.3 s/task; 0/6 valid on 3DCodeBench, 42.6 s/task) |
| **Lean Native Harness** | ~850 tok | Pure-NumPy JSON bounds, components, height slices | Minimal `MeshBuilder`, `slice_clusters`, surgical edit ops, direct Ollama controls | **91.5 / 100** on MeshCoder (6/6 valid, 26.6 s/task); **48.8 / 100** on 3DCodeBench (6/6 valid, 31.7 s/task) |
| **Expanded Native Harness** | ~1,450 tok | Same Turn-1 JSON | Added `rounded_box`, `lathe`, `loft`, `sdf_sculpt`, `deform_region` | **84.8 / 100** on MeshCoder (3-obj subset, 45.5 s/task); **34.6 / 100** on 3DCodeBench (5/6 valid, 91.7 s/task — 2.9× slower) |

---

## How We Measured Everything

To test whether these local models and harnesses actually work—and not just on hand-picked examples—we evaluated every model on **two public, peer-reviewed 3D-code benchmarks** built from six standard furniture objects in the open [`3DCode` dataset](https://huggingface.co/datasets/YipengGao/3DCode) (`ArmChair`, `CoffeeTable`, `SimpleDesk`, `DeskLamp`, `Sofa`, and `LargeShelf`, converted to clean binary `.glb` ground-truth meshes).

The first benchmark is the **MeshCoder Protocol** (*Dai et al., 2025*). For each of the six furniture objects, we take an unstructured **8,193-point surface cloud**—just 8,193 raw $(x, y, z)$ points floating in space with no labels and no clean parts—and hand it to the agent. The agent must inspect those coordinates and write Python code that reconstructs the clean, multi-part 3D object in exact meters (scored at a surface tolerance of $\tau = 0.08\text{ m}$).

The second benchmark is **3DCodeBench Official** (*Gao et al., 2025*). Here we take away the point cloud completely. The agent gets **zero input geometry**—only a plain-English description and construction instruction—and must imagine and code the 3D object from scratch. We score the output directly against the ground-truth 3D mesh in raw, unaligned coordinates ($\tau = 0.10\text{ m}$), making this a demanding test of spatial intuition and orientation.

In addition to those two public benchmarks, we also used a 20-task 3D scene-editing suite (covering room-scan cleanup, furniture placement, and multi-part edits) to run controlled ablations on serving settings (`reasoning_effort`, token caps, and visual preview feedback) and to compare against a cloud frontier model (`google/gemini-4-neon`).

Everything ran on the exact same machine: an **NVIDIA GeForce RTX 4070 SUPER (12,282 MiB VRAM, driver `610.88`)**, Windows, **Ollama `0.40.19`–`0.40.21`**, and **Python `3.14.3`**, with `temperature=0.0` so results are repeatable. I tested five local Ollama models that all target single-GPU 12 GB deployment: **`bonsai-2:27b`** (8.3 GB, 1.58-bit ternary), **`bonsai-2:9b`** (3.2 GB, 1.58-bit ternary), **`qwen2.5-coder:14b`** (9.0 GB, 4-bit), **`qwen2.5-coder:7b`** (4.7 GB, 4-bit), and **`mimo-v2.6:latest`** (6.6 GB).

Every generated mesh first has to pass a **strict binary glTF 2.0 validity gate**—if the file is missing, empty, or has invalid indices, it scores `0.0`. Valid meshes are uniformly sampled at 5,000 area-weighted surface points and scored out of 100:

$$\text{Score} = 100 \times \bigl(0.60 \cdot \text{Surface F1}_{\tau} + 0.25 \cdot \text{3D BBox IoU} + 0.15 \cdot \text{Color Accuracy}\bigr)$$

We also log **symmetric Chamfer distance (in meters)**, **pass rate ($\ge 70$)**, and **wall-clock time per task**.

---

## Five Local Models on One RTX 4070 SUPER

Running all five models sequentially on the same GPU produced a remarkably clear picture—and a couple of genuine surprises.

| Local Model (Ollama) | Harness Used | Weight Size & Quant | MeshCoder Score (6 obj) | MeshCoder Valid / Time | 3DCodeBench Score (6 obj) | 3DCodeBench Valid / Time |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`bonsai-2:27b`** | **Lean native (~850 tok)** | **8.3 GB (1.58-bit)** | **91.5 / 100** (6/6 pass) | **100%** · **26.6 s/task** | **48.8 / 100** (2/6 pass) | **100%** · **31.7 s/task** |
| `bonsai-2:27b` | Expanded `+modifiers` (~1,450 tok) | 8.3 GB (1.58-bit) | 84.8 / 100 (3-obj: DeskLamp, LargeShelf, Sofa) | 100% · 45.5 s/task | 34.6 / 100 (0/6 pass) | 83.3% · 91.7 s/task |
| `bonsai-2:9b` (`bonsai-2-32k`) | Expanded `+modifiers` (~1,450 tok) | 3.2 GB (1.58-bit) | **61.1 / 100** (2/6 pass) | **100%** · 81.0 s/task | 20.7 / 100 (0/6 pass) | 66.7% · 82.6 s/task |
| `qwen2.5-coder:7b` | Expanded `+modifiers` (~1,450 tok) | 4.7 GB (Q4_K_M) | 40.1 / 100 (2/6 pass) | 66.7% · 30.9 s/task | 21.5 / 100 (0/6 pass) | **100%** · **12.0 s/task** |
| `qwen2.5-coder:14b` | Expanded `+modifiers` (~1,450 tok) | 9.0 GB (Q4_K_M) | 29.8 / 100 (2/6 pass) | 33.3% · 144.2 s/task | 30.0 / 100 (0/6 pass) | **100%** · 51.3 s/task |
| `mimo-v2.6:latest` | Expanded `+modifiers` (~1,450 tok) | 6.6 GB | 0.0 / 100 (0/6 pass) | 0.0% · 179.3 s/task | 20.9 / 100 (0/6 pass) | 50.0% · 113.0 s/task |

![Five local Ollama models on MeshCoder and 3DCodeBench](fig_multimodel_standard.svg "Cross-model comparison on a single RTX 4070 SUPER (12 GB). Note that the initial bonsai-2:27b 6-object MeshCoder run (91.5) used the lean ~850-token harness while the later 4-model sweep used the expanded +modifiers default harness; holding the +modifiers harness constant on the 3-object MeshCoder subset still places bonsai-2:27b first at 84.8/100.")

Look at what happened on **MeshCoder**. **`bonsai-2:27b`** sailed through all six objects under the lean harness, scoring **91.5 / 100** with a **0.0415 m** mean Chamfer distance in **26.6 seconds per task**. Even when evaluated under the exact same **expanded `+modifiers` harness** as the other four models (on the 3-object subset of `DeskLamp`, `LargeShelf`, and `Sofa`), `bonsai-2:27b` still leads at **84.8 / 100 (3/3 valid)** vs. `bonsai-2:9b` (`62.3`), `qwen2.5-coder:14b` (`59.7`), `qwen2.5-coder:7b` (`42.8`), and `mimo-v2.6` (`0.0`).

Now look at **`qwen2.5-coder:14b`**, which averaged **29.8 / 100** across all six MeshCoder objects. At first glance you might think Qwen 14B is bad at 3D coding. It is not: on the two tasks where it stayed inside VRAM and avoided API errors (`DeskLamp` and `LargeShelf`), it scored **90.0** and **89.0**. Its four failures came from **two distinct causes**: VRAM/KV-cache pressure at **9.0 GB** of 4-bit weights (Ollama `HTTP 500` errors on `ArmChair` and `CoffeeTable`, plus a 122 s timeout on `SimpleDesk`) and a tool-surface error on `Sofa` (`sdf_sphere()` `TypeError` from the expanded `+modifiers` harness). Meanwhile, `mimo-v2.6` (6.6 GB) spent nearly three minutes per task writing prose without ever producing a valid `.glb` file (`0.0 / 100`).

On **3DCodeBench** (text only, zero input geometry), every model came back down to earth—and here `qwen2.5-coder:14b` had **100% valid files (6/6, zero OOMs)** because the text-only prompts are much shorter. The lean ~850-token `bonsai-2:27b` led at **48.8 / 100** raw (passing 2/6 at ≥70: `CoffeeTable` 73.7 and `DeskLamp` 77.3; ~71% yaw-aligned F1 at 10 cm, `31.7 s/task`). Holding the `+modifiers` harness fixed across all five models, `bonsai-2:27b` still led at **34.6 / 100** over `qwen2.5-coder:14b` (`30.0`), `qwen2.5-coder:7b` (`21.5`, fastest at `12.0 s/task`), `mimo-v2.6` (`20.9`), and `bonsai-2:9b` (`20.7`). The lesson is stark: when a local model can *measure* a point cloud or an existing mesh, it is remarkably accurate; when you ask it to invent canonical proportions and orientations out of thin air, there is still a wide gap.

---

## Looking at What the Models Actually Built

Tables of Chamfer distances are nice, but in 3D you should never trust a number until you actually look at the object. So I rendered the real `.glb` outputs from the exact same locked 3/4 isometric camera angle and bounding-box scale. The pictures tell stories the numbers completely hide.

![Rendered MeshCoder GLB reconstructions across local RTX 4070 models](fig_visual_meshcoder.webp "MeshCoder Protocol (8,193-point cloud to executable Python geometry): Ground Truth and Input Point Cloud compared side-by-side against actual rendered GLB outputs from four local RTX 4070 SUPER models.")

On **MeshCoder**, you can immediately see why `bonsai-2:27b` won: its `DeskLamp` (**98.0**, `0.025 m` Chamfer) has the exact base, stem, and shade proportions, its `LargeShelf` (**91.7**) hits the exact vertical envelope, and its `Sofa` (**73.9**) captures the stepped profile. Yet look closely at `qwen2.5-coder:14b` on `DeskLamp`: it scored **90.0 / 100** by stacking two bulbous ellipsoids that happen to overlap the ground-truth volume—a textbook reminder that geometric overlap metrics can be fooled by blobby approximations. Meanwhile, `bonsai-2:9b` built floating, disconnected shelves on `LargeShelf`, and `qwen2.5-coder:7b` turned `LargeShelf` into a solid black cylinder (`41.1`)—yet unexpectedly beat `bonsai-2:27b` on `Sofa` (**87.2** vs `73.9`).

![Rendered 3DCodeBench text-to-GLB outputs across five local RTX 4070 models](fig_visual_3dcodebench.webp "3DCodeBench Official (verbatim text prompt to GLB under the same expanded +modifiers harness): Ground Truth compared side-by-side against actual rendered outputs from all five local RTX 4070 SUPER models.")

The **3DCodeBench** renders—all five models running the **exact same expanded `+modifiers` harness** for an apples-to-apples visual check—are even more revealing. Why did `qwen2.5-coder:14b` score `27.1` on `CoffeeTable` and `15.4` on `SimpleDesk`? Look at the middle column: **it built both of them upside-down, with the legs sticking straight up into the air!** `qwen2.5-coder:7b` flattened `SimpleDesk` into a slab with two crossed sticks on the floor (`13.5`). Only `bonsai-2:27b` (`+modifiers`) consistently generated right-side-up, structurally sensible furniture across all three rows—a two-tier pedestal `CoffeeTable` (`58.4`, vs. `73.7` under the lean harness), an angled-leg `SimpleDesk` (`40.9`, vs. `43.6` lean), and an open-front `LargeShelf` (`34.8`, vs. `33.5` lean)—while `mimo-v2.6` produced a very clean `SimpleDesk` (`48.3` in `19 s`) on the half of tasks where it actually wrote a valid file.

---

## Holding the Model Fixed: What the Harness Does Visually

Since `bonsai-2:27b` was clearly the best model on the 4070 SUPER, I ran one more controlled experiment: hold **`bonsai-2:27b` (`reasoning_effort=none`, `t=0.0`) completely fixed**, and swap *only* the harness tools and prompts around it.

![Fixed-model bonsai-2:27b harness visual ablation on MeshCoder](fig_harness_visual_meshcoder.webp "Holding bonsai-2:27b fixed on MeshCoder (8,193-point cloud to GLB) across five harnesses: Bare Python (trimesh), MeshBuilder without Turn-1 scene_inspect, Lean Native (+inspect), Full + Modifiers, and Lean + Vision (PNG loop).")

On **MeshCoder**, the visual progression is dramatic. Note that this fixed-model sweep ran on the updated `mesh_builder` prompt (which already exposes `rounded_box`, `lathe`, and `loft` plus curved-craft guidance, unlike the earlier minimal ~850-token lean run that averaged `87.9` across these same three objects). With **Bare Python (`trimesh`, zero custom tools)**, `bonsai-2:27b` got tangled up in `+Y`-up vs. `+Z`-up coordinates and rendered `DeskLamp` **rotated 90° sideways** (`70.6`, taking 244 seconds), then crashed on `LargeShelf` and failed trying to install PyPI dependencies on `Sofa` (`23.5` mean, `384 s` total). Next, I gave it `MeshBuilder` **without** Turn-1 `scene_inspect`—and it collapsed all the way to **0.0 / 100 (0/3 valid)**. Without pre-computed height slices and bounding boxes on Turn 1, the exact same 27B model could not reconstruct a single object. Turning `scene_inspect` back on (**Lean Native**) immediately restored an upright `DeskLamp` (`95.4` in `31 s`) and a detailed `Sofa` (`69.7`, `55.0` mean across 3 objects because `LargeShelf` exited without writing a GLB, `154.9 s` total). Adding closed-loop vision on top of that exact same configuration (**Lean + Vision**) produced **85.3 / 100** across all three objects (`DeskLamp` `96.1`, `LargeShelf` `88.4`, `Sofa` `71.3`) while running **3.7× slower (`573.5 s`)**. Because each cell is a single run (`n = 1`), the `LargeShelf` recovery (`0.0 → 88.4`) cannot be credited solely to vision; on the two objects where both runs wrote valid files (`DeskLamp` `95.4 → 96.1`, `Sofa` `69.7 → 71.3`), vision added only `+0.7` and `+1.6` points at `3.4×–4.6×` higher latency. By comparison, **Full + Modifiers** without vision reached **84.8 / 100 (3/3 valid)** in just `136.6 s` (**2.8× faster** than Bare Python and **4.2× faster** than Lean + Vision, within `0.5` points).

![Fixed-model bonsai-2:27b harness visual ablation on 3DCodeBench](fig_harness_visual_3dcodebench.webp "Holding bonsai-2:27b fixed on 3DCodeBench (verbatim text to GLB) across five harnesses: Bare Python (trimesh), MeshBuilder Only, Lean Native, Full + Modifiers, and Lean + Vision (multimodal PNG loop).")

On **3DCodeBench**, holding `bonsai-2:27b` fixed flipped that lesson on its head. Because there is no input point cloud to inspect, **`MeshBuilder` Only**—the leanest possible `+Z`-up geometry API—was the **#1 winner on both accuracy (`48.3 / 100`, 3/3 valid) and speed (`64.3 s` total, `21.4 s/task`)**. **Bare Python (`trimesh`)** failed on two of three objects (`17.8` mean, burning `841 s`), though it did build a clean `SimpleDesk` (`53.3`). **Lean Native** built `SimpleDesk` (`46.0`) as a floating tabletop and lower shelf with **no legs**, whereas **Full + Modifiers** connected all four angled trapezoidal legs (`40.9`) and hit **3/3 valid (`47.8` mean, `231 s`)**. And **Lean + Vision** (feeding a 256×256 rendered preview PNG back to the model) showed both sides of visual feedback in one strip: on `CoffeeTable`, seeing its own render lifted `bonsai-2:27b` to **73.9 / 100** (`0.051 m` Chamfer, clean symmetrical pedestals), while on `SimpleDesk` a Turn-2 visual rewrite over-corrected and collapsed the legs into tiny stubs (`10.1`).

---

## Things That Backfired (Negative Results & Ablations)

Some of the most useful lessons came from ideas that sounded smart on paper and failed when I measured them.

![Controlled harness and serving ablations showing gains vs negative results](fig_harness_anatomy.svg "Score deltas across six controlled ablations. Prompt compression (+96.3) and domain-agnostic point-cloud slicing (+88.2) delivered massive gains, while tool-surface bloat (−14.2), multimodal --vision PNGs (−0.1, 2.1× slower), and capped reasoning tokens (−31.4, 5.8× slower) all hurt.")

![Serving-parameter and harness Pareto frontier on RTX 4070 SUPER](fig_pareto_latency.svg "Serving-parameter Pareto frontier across our 20-task diagnostic suite and cloud reference. Disabling reasoning on bonsai-2:27b hits 96.3/100 in 19.3 s/task—2.4× faster than cloud gemini-4-neon (47.1 s) and 5.8× faster than reasoning_effort=low.")

First, **more tools can hurt.** Expanding the default prompt on the full 6-object `3DCodeBench` sweep with curved modifiers and SDF sculpting (`rounded_box`, `lathe`, `loft`, `sdf_sculpt`) dropped `bonsai-2:27b` from **48.8 → 34.6** and made it **2.9× slower** (`31.7 s → 91.7 s/task`), because the model kept reaching for elaborate curved primitives that timed out or drifted. On `qwen2.5-coder:14b` and `7b`, those extra primitives directly triggered signature crashes (`sdf_sphere()` and `rounded_box()` `TypeError`s).

Second, **reasoning tokens have a sharp cliff—and optimal effort flips with model size.** On the smaller 9B model (`bonsai-2:9b`), turning on `reasoning_effort="low"` was essential, lifting accuracy on our core editing suite from `69.0 → 82.4` and reaching `87.8 / 100` across all 20 editing tasks. On the 27B model, however, extra thinking tokens bought almost nothing while slowing runs down **5.8×**. Worse, when I ran `bonsai-2:27b` with `reasoning_effort="low"` under a 2,048-token output cap, the model spent its entire 2,048-token budget inside its hidden reasoning trace and stopped before emitting valid Python—crashing accuracy on multi-part tasks from **96.4 → 65.0** and burning **743.1 s**. Turning reasoning *off* (`reasoning_effort="none"`, `t=0.0`) on `bonsai-2:27b` hit **96.3 / 100 (20/20 pass)** in **19.3 s/task**—2.4× faster than the `google/gemini-4-neon` cloud reference (`47.1 s`).

Third, **always-on visual previews doubled latency for zero gain on grounded edits.** Feeding 256×256 rendered preview images back to `bonsai-2:27b` on every turn doubled wall-clock time (`74.5 s → 154.9 s`) while scoring **95.2 vs. 95.3**. When Turn 1 already gives the model exact meter coordinates as JSON, a tiny PNG adds prefill cost without adding precision.

Fourth, **hidden domain assumptions break generalization.** My earliest harness assumed every dense triangle soup was a room scan (`fastpass`). On unseen single-object `MeshCoder` point clouds, that assumption scored **3.2 / 100 (1/6 valid)** until I replaced it with domain-agnostic `inspect_point_cloud` and `slice_clusters` (**91.5 / 100**, 6/6 pass).

And finally, **cloud frontier models still hold an edge on tight ungrounded layouts.** On `blenderbench_side_tables`, `google/gemini-4-neon` scored **99.7 / 100** (`47.1 s`) compared to **87.5 / 100** for `bonsai-2:27b` at `reasoning_effort="none"` (`13.3 s`)—though turning on `reasoning_effort="low"` let `bonsai-2:27b` tie **99.7 / 100** in `33.6 s`.

{{< collapse summary="Per-object MeshCoder & 3DCodeBench numbers across all 5 local models" >}}

**MeshCoder Protocol (8,193-pt cloud → GLB, 6 official objects):**
- `bonsai-2:27b` (8.3 GB): `ArmChair` 91.5 · `CoffeeTable` 93.9 · `SimpleDesk` 99.7 · `DeskLamp` 98.0 · `Sofa` 73.9 · `LargeShelf` 91.7 → **Mean 91.5** (159.8 s)
- `bonsai-2:9b` (3.2 GB): `ArmChair` 34.0 · `CoffeeTable` 79.7 · `SimpleDesk` 66.2 · `DeskLamp` 66.9 · `Sofa` 32.2 · `LargeShelf` 87.7 → **Mean 61.1** (486.1 s)
- `qwen2.5-coder:7b` (4.7 GB): `ArmChair` 0.0 · `CoffeeTable` 84.0 · `SimpleDesk` 28.5 · `DeskLamp` 0.0 (`rounded_box` TypeError) · `Sofa` 87.2 · `LargeShelf` 41.1 → **Mean 40.1** (185.5 s)
- `qwen2.5-coder:14b` (9.0 GB): `ArmChair` 0.0 (HTTP 500 OOM) · `CoffeeTable` 0.0 (HTTP 500 OOM) · `SimpleDesk` 0.0 (timeout) · `DeskLamp` 90.0 · `Sofa` 0.0 (`sdf_sphere` TypeError) · `LargeShelf` 89.0 → **Mean 29.8** (865.4 s)
- `mimo-v2.6` (6.6 GB): 0/6 valid GLBs → **Mean 0.0** (1076.0 s)

**3DCodeBench Official (verbatim text → GLB, raw unaligned, 6 official objects):**
- `bonsai-2:27b` (lean ~850 tok): `ArmChair` 40.2 · `CoffeeTable` 73.7 · `SimpleDesk` 43.6 · `DeskLamp` 77.3 · `Sofa` 24.6 · `LargeShelf` 33.5 → **Mean 48.8** (190.4 s)
- `bonsai-2:27b` (+modifiers bloat): `ArmChair` 0.0 (timeout) · `CoffeeTable` 58.4 · `SimpleDesk` 40.9 · `DeskLamp` 41.4 · `Sofa` 32.1 · `LargeShelf` 34.8 → **Mean 34.6** (550.3 s)
- `qwen2.5-coder:14b` (9.0 GB): `ArmChair` 24.6 · `CoffeeTable` 27.1 · `SimpleDesk` 15.4 · `DeskLamp` 37.9 · `Sofa` 30.8 · `LargeShelf` 44.5 → **Mean 30.0** (307.8 s)
- `qwen2.5-coder:7b` (4.7 GB): `ArmChair` 18.8 · `CoffeeTable` 17.9 · `SimpleDesk` 13.5 · `DeskLamp` 22.8 · `Sofa` 17.6 · `LargeShelf` 38.4 → **Mean 21.5** (71.7 s)
- `mimo-v2.6` (6.6 GB): `ArmChair` 34.6 · `CoffeeTable` 0.0 · `SimpleDesk` 48.3 · `DeskLamp` 0.0 · `Sofa` 0.0 · `LargeShelf` 42.5 → **Mean 20.9** (677.9 s)
- `bonsai-2:9b` (3.2 GB): `ArmChair` 0.0 · `CoffeeTable` 15.4 · `SimpleDesk` 31.5 · `DeskLamp` 0.0 · `Sofa` 30.4 · `LargeShelf` 46.9 → **Mean 20.7** (495.9 s)

{{< /collapse >}}

---

## Limitations, What Changed Since the Proposal, and Where We Landed

To be honest about the boundaries of these results: six official furniture categories do not cover organic sculptures, tight-tolerance mechanical gears, or whole multi-story buildings. In the 6-object MeshCoder table, the `91.5` `bonsai-2:27b` run used the lean ~850-token harness while the other four models ran after the expanded `+modifiers` toolset became the default; the controlled 3-object `+modifiers` comparison (`84.8` vs. `62.3` / `59.7` / `42.8` / `0.0`) confirms the same ranking without that confound, though re-running all four comparison models under the lean harness remains good future work. Raw unaligned scoring on `3DCodeBench` strictly penalizes valid 90°-rotated reconstructions (yaw-aligned F1 on `bonsai-2:27b` is ~71% vs. 48.8 raw). Due to API budget, our cloud baseline (`google/gemini-4-neon`) was measured on a single reference task rather than all external objects, and all local runs used `temperature=0.0` for repeatability rather than multi-seed variance bands. Also, `qwen2.5-coder:14b`'s `HTTP 500` OOMs happened at Ollama's default KV-cache settings; aggressively shrinking `num_ctx` or quantizing the KV cache to Q8_0 could likely recover its validity at the cost of shorter multi-turn memory.

Looking back at my original proposal, every milestone target—the **75% goal** (functional GLB mesh interface, iterative agent loop, and interactive Mini Brush Studio demo), the **100% goal** (multi-task benchmark suite, baselines, and ablations across five local models), and the **125% goal** (zero-shot transfer to unseen `MeshCoder` point clouds at 91.5 / 100 and a 5.8× latency reduction)—was reached.

At the same time, four big things changed once reality pushed back. Instead of tuning for a 72B cloud or multi-GPU model, I pivoted to **smaller-weight local models (3.2–9.0 GB)** on a single 12 GB RTX 4070 SUPER, which uncovered the 1.58-bit vs. 4-bit KV-cache story. I dropped **Blender MCP** entirely in favor of direct **binary GLB → GLB** Python execution. I replaced raw **Hausdorff distance and normal consistency** (which explode on a single floating reality-capture vertex) with validity-gated **Surface F1, 3D BBox IoU, Vertex-Color Accuracy, and symmetric Chamfer distance**. And instead of running an image encoder and renderer on every single step as proposed, I moved to **Turn-1 structured JSON geometry** with opt-in vision, because the data showed JSON was faster and more precise on grounded tasks.

---

## Reproducing Everything

All code, benchmark builders, raw JSON logs (`.brush-bench-cache/`), multi-model and harness sweep scripts, and figure/render generators live in [`github.com/rush-automations/brush-agent`](https://github.com/rush-automations/brush-agent):

```bash
git clone https://github.com/rush-automations/brush-agent.git
cd brush-agent
uv sync

# Pull local RTX 4070 SUPER models (all <= 9.0 GB)
ollama pull bonsai-2:27b
ollama pull bonsai-2:9b
ollama pull qwen2.5-coder:14b
ollama pull qwen2.5-coder:7b

# Run the 5-model sweep, fixed-model harness sweep, and regenerate all charts & 3D renders
uv run python scripts/run_standard_evals.py
uv run python scripts/run_harness_ablation_visuals.py
uv run --with matplotlib --with pillow python scripts/generate_figures.py --out-dir docs/figures
uv run --with matplotlib --with pillow python scripts/render_visual_comparisons.py
```

---

## AI Use

I designed the `brush-agent` architecture, ran all local RTX 4070 SUPER and external benchmark sweeps, and diagnosed the VRAM, coordinate, and harness failure modes. I used AI coding assistants (Claude Code / Antigravity) to help implement geometry utilities, automate the benchmark and plotting/rendering scripts from raw JSON logs, and refine the prose of this write-up. Every number and rendered image in this post comes directly from the raw JSON outputs and `.glb` files in `.brush-bench-cache/`.
