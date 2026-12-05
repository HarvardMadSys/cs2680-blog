---
title: "0 to 96.3 on a Single RTX 4070: Harness and Serving Optimizations for Local 3D CAD Agents"
date: 2026-12-05
authors: ["Nathan Shiham Alam"]
summary: "Dropping a local 1.58-bit ternary model into a standard coding CLI yields 0/100 on 3D mesh tasks. Replacing the 13K-token harness with an 850-token geometry-native Python loop and tuning serving parameters lifts bonsai-2:27b to 96.3/100 across 20 tasks in 19.3 s/task on a single 12 GB RTX 4070 SUPER—and exposes two costly failure modes."
tags: ["agent-harness", "3d-cad", "local-inference", "benchmarking", "systems-optimization"]
cover: "cover.webp"
coverAlt: "Accuracy versus latency scatter plot showing local bonsai-2:27b achieving 96.3/100 in 19.3 seconds per task on an RTX 4070 SUPER compared against cloud and baseline configurations."
coverCaption: "Accuracy versus average latency per task on an NVIDIA RTX 4070 SUPER (12 GB VRAM). Harness and serving choices move local ternary models from 0.0/100 timeouts to 96.3/100 in 19.3 s/task."
toc: true
mermaid: true
draft: false
---

## The Problem: Why 3D Agents Stall on Local Hardware

Frontier models paired with Blender MCP—like GPT-Astra and Claude Fable—produce eye-catching 3D demos, yet they remain impractical for everyday CAD and reality-capture workflows. Every routine operation (straightening a scanned wall, resizing a plinth, placing a table in exact meter coordinates) pays for heavyweight Blender IPC, cloud API latency, and poor geometric repeatability.

When I tried to move this workflow onto a single consumer GPU—an **NVIDIA GeForce RTX 4070 SUPER (12 GB VRAM)** running Prism ML's ternary (1.58-bit) **`bonsai-2`** models via Ollama—the default stack collapsed completely. Plugging `bonsai-2:9b` (`bonsai-2-32k`) into a standard general-purpose coding agent CLI (**OpenCode**) scored **0.0 / 100** and hit the **180-second timeout** without writing a single valid mesh.

The bottleneck was not raw model intelligence. It was a mismatch between a ~13,000-token general-purpose coding harness and a local ternary model asked to emit precise 3D geometry. In this project, I built **`brush-agent`** (an open-source **GLB → GLB** 3D coding agent and benchmark suite, [github.com/rush-automations/brush-agent](https://github.com/rush-automations/brush-agent)) to test how far harness design, geometry primitives, and serving parameters can push local 12 GB GPU inference relative to frontier cloud models.

---

## System Design: `brush-agent` and the Lean Native Harness

Rather than automating Blender over MCP, `brush-agent` operates directly on binary glTF 2.0 (`.glb`) files—the native mesh format of Brush reality-capture scans (right-handed `+Y` up, meters, per-vertex sRGB colors in `COLOR_0`). Removing Blender eliminates GUI/IPC overhead and makes every edit a self-contained, reproducible Python script.

```mermaid
flowchart LR
    A["input.glb + prompt"] --> B["Scene Inspector\n(JSON bounds, components, height slices)"]
    B --> C["Native Harness (~850 tok)\nOllama: bonsai-2:27b / 9b"]
    C --> D["Python Code-as-Action\nMeshBuilder · Edit Ops · FastPass"]
    D --> E{"Valid GLB +\nStats Check"}
    E -- "Traceback / Mismatch" --> C
    E -- "Pass / DONE" --> F["output.glb"]
```

Three systems decisions drove the architecture in [`brush_agent/native_harness.py`](https://github.com/rush-automations/brush-agent/blob/main/brush_agent/native_harness.py):

- **Prompt compression (~13,000 → ~850 tokens):** OpenCode ships a huge general-purpose system prompt, tool schemas, and multi-turn shell scaffolding that saturate local KV cache and prefill time. Replacing it with a single-file native Python loop cut prompt overhead by ~15× and kept the model focused purely on emitting a complete ` ```python``` ` script that writes `./output.glb`.
- **Pre-computed geometric context on Turn 1:** Instead of forcing the model to write exploratory scripts just to discover object bounds, the harness runs pure-NumPy scene analysis before Turn 1 (`inspect_glb`, connected-component extraction via `inspect_components`, and point-cloud height slicing via `inspect_point_cloud`) and injects exact meter coordinates and sRGB colors as compact JSON.
- **High-level 3D editing and scan primitives:** Low-level triangle indexing is error-prone for small models. I added surgical edit ops (`delete_box`, `transform_box`, `duplicate_box`), a deterministic `<1 s` RANSAC room-scan builder (`fastpass.build_room_builder`), domain-agnostic point-cloud clustering (`slice_clusters`), safe oriented boxes (`obox`), and an optional `build123d` B-rep CAD bridge.
- **Direct Ollama serving control:** The native client talks straight to Ollama's OpenAI-compatible endpoint with explicit `reasoning_effort` (`none` vs `low`), `temperature`, `max_tokens`, and `num_ctx`, bypassing proxy overhead and letting us ablate thinking budgets cleanly.

---

## Evaluation Methodology

### Hardware & Software Stack
All local runs were executed on a single consumer workstation:
- **GPU:** NVIDIA GeForce RTX 4070 SUPER (12,282 MiB VRAM, Driver `610.88`)
- **Local Serving:** Ollama `0.40.19`–`0.40.21` (100% GPU offload, zero CPU layer spill)
- **Local Models:** Prism ML ternary `bonsai-2:27b` (8.9 GB VRAM) and `bonsai-2:9b` / `bonsai-2-32k` (3.9 GB VRAM)
- **Cloud Reference:** `google/gemini-4-neon` via OpenRouter + OpenCode CLI
- **Runtime:** Python `3.14.3`, `numpy`, `trimesh`, `pillow` (managed via `uv`)

### Benchmark Suites (20 Internal + 12 External Runs)
To avoid testing only toy cubes, I built three progressively harder GLB → GLB suites (20 tasks total) plus two unseen external validation suites derived from 6 official [`YipengGao/3DCode`](https://github.com/YipengGao/3DCode) (**3DCodeBench**) objects (`ArmChair`, `CoffeeTable`, `SimpleDesk`, `DeskLamp`, `Sofa`, `LargeShelf`):

- **`brush-core` (6 tasks):** Fundamental edits and reconstructions (`resize_and_recolor_plinth`, `remove_floating_clutter`, `add_centered_table`, `clean_rotated_room_scan`, `add_acoustic_slat_wall`, `blenderbench_side_tables`).
- **`brush-hard` (6 tasks):** Multi-part assemblies and chained edits inspired by 3DCodeBench, BlenderBench, and MeshCoder (`3dcodebench_bookcase`, `3dcodebench_office_chair`, `blenderbench_move_recolor_delete`, `blenderbench_l_desk_and_monitor`, `3dcodebench_ring_pendant`, `meshcoder_furnished_room_scan`).
- **`brush-real` (8 tasks):** Underspecified natural-language requests, rotated coordinates, and combined scan-cleanup + furniture placement (`real_rotate_and_recolor_sofa`, `real_duplicate_colonnade`, `real_connect_staircase`, `real_framed_window_mullions`, `real_tiered_cylindrical_planter`, `real_halve_plinth_and_add_topper`, `real_open_corner_room_scan` at 37°, `real_clean_scan_and_add_table`).
- **External Validation (6 unseen objects × 2 protocols):** (1) **MeshCoder protocol** (reconstruct GLB from an unstructured 8,193-point cloud) and (2) **3DCodeBench official protocol** (verbatim text prompt → GLB with no input geometry).

### Scoring Protocol
Every predicted mesh must first pass a **strict binary glTF 2.0 validity gate** (valid header, finite vertices, non-empty triangle faces). Invalid outputs score `0.0`. Valid outputs are scored out of **100** using 5,000 area-weighted surface samples:

$$\text{Score} = 100 \times \bigl(0.60 \cdot \text{Surface F1}_{\tau} + 0.25 \cdot \text{3D BBox IoU} + 0.15 \cdot \text{Color Accuracy}\bigr)$$

We also record **symmetric Chamfer distance (m)**, **pass rate** (valid and score ≥ 70), and **wall-clock latency per task (s)**.

---

## Results

### Main 20-Task Summary

| Model (RTX 4070 SUPER, 100% GPU) | Harness & Serving | `brush-core` (6) | `brush-hard` (6) | `brush-real` (8) | **20-Task Mean** | Pass (≥70) | Avg Time / Task |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `google/gemini-4-neon` (OpenRouter) | `opencode` (1-task ref) | 99.7 (`side_tables`) | — | — | ~99–100 ref | — | 47.1 s |
| `bonsai-2:9b` (3.9 GB VRAM) | `opencode` (baseline) | 0.0 (`side_tables`) | — | — | 0.0 | 0% | 180.0 s (timeout) |
| **`bonsai-2:27b`** (8.9 GB VRAM) | **`native` v5, `none`, `t=0.0`** | **95.3** | **96.4** | **96.9** | **96.3 / 100** | **100% (20/20)** | **19.3 s** |
| **`bonsai-2:9b`** (3.9 GB VRAM) | `native` v5, `low`, `t=0.0` | **83.4** | **94.7** | **85.9** | **87.8 / 100** | **90% (18/20)** | **41.8 s** |

![Accuracy vs latency scatter plot on RTX 4070 SUPER](fig_pareto_latency.svg "Pareto frontier of geometric accuracy versus average latency per task (log scale) on an RTX 4070 SUPER. Disabling reasoning on bonsai-2:27b inside the lean native harness reaches 96.3/100 in 19.3 s/task—2.4× faster than the cloud reference and nearly 6× faster than reasoning_effort=low.")

Across all 20 internal tasks, **`bonsai-2:27b`** with `reasoning_effort="none"` and `temperature=0.0` reaches **96.3 / 100** with a **100% pass rate (20/20)** in **19.3 seconds per task**—**2.4× faster** than the frontier cloud reference (`47.1 s` on `blenderbench_side_tables`) while running entirely offline inside 8.9 GB of VRAM.

### 15-Experiment Iteration Trajectory

![15-experiment progression from OpenCode baseline to final native harness](fig_harness_progression.svg "Progression across 15 controlled experiments: moving from OpenCode (0.0) to native v1–v5, scaling from 9B to 27B, hitting the Exp 8 token-budget cliff (65.0), and stabilizing at 95.3–96.9 across all three suites.")

Two findings stand out across the 15-run trajectory:

1. **Optimal `reasoning_effort` flips with model capacity.** On the 9B model, enabling `reasoning_effort="low"` was essential—lifting `brush-core` from **69.0 → 82.4** (Exp 2 → Exp 3) and reaching **87.8 / 100** across 20 tasks (18/20 pass). On the 27B model, however, the extra thinking tokens bought almost nothing (`95.3` vs `97.3` on `brush-core`, Exp 10 vs Exp 7) while inflating wall-clock time **5.8×** (`74.5 s → 434.8 s`).
2. **Targeted geometry primitives beat prompt engineering.** Adding `transform_box`, `duplicate_box`, and `fastpass.build_room_builder` in `native` v5 lifted `real_clean_scan_and_add_table` on `bonsai-2:27b` from **15.2 → 92.2** (Exp 11 → Exp 13) and `real_rotate_and_recolor_sofa` on `bonsai-2:9b` from **71.7 → 97.6** (Exp 12 → Exp 14).

### Unseen External Generalization

![Internal 20-task suites and unseen external 6-object benchmarks](fig_suite_breakdown.svg "Left: Per-suite scores across the 20 internal tasks. Right: Zero-shot evaluation on 6 unseen official 3DCodeBench objects under both the MeshCoder point-cloud protocol (3.2 → 91.5) and verbatim text-to-GLB protocol (42.1 → 48.8 raw).")

When we evaluated `bonsai-2:27b` zero-shot on the 6 unseen external objects:
- **MeshCoder protocol (8,193-pt cloud → GLB):** After replacing our room-only scan assumption with domain-agnostic `inspect_point_cloud` + `slice_clusters`, score jumped from **3.2 / 100 (1/6 valid)** to **91.5 / 100 (6/6 pass, 0.0415 m mean Chamfer, 26.6 s/task)**.
- **3DCodeBench official (verbatim text → GLB):** Validity reached **100% (6/6)** after fixing zero-length direction vectors in `obox`, but raw unaligned score stayed at **48.8 / 100** (~71% yaw-aligned F1@10cm, 31.7 s/task).

### Negative Results & Controlled Ablations

![Controlled ablations comparing positive systems gains against negative results](fig_ablations.svg "Score deltas from five controlled ablations. Prompt compression and domain-agnostic primitives delivered +77 to +96 point gains, while multimodal PNG previews and capped reasoning tokens hurt latency or accuracy.")

Several intuitive ideas **performed worse** when measured directly:

- **The Token-Budget Cliff (Exp 8 — −31.4 pts, 5.8× slower):** Running `bonsai-2:27b` on `brush-hard` with `reasoning_effort="low"` and `max_tokens=2048` dropped mean score from **96.4 → 65.0** and validity from **100% → 66.7%** while burning **743.1 s** (vs `127.8 s` with `none` and `max_tokens=4096`). On multi-part tasks (`3dcodebench_office_chair`, `blenderbench_l_desk_and_monitor`), the model spent the entire 2,048-token budget inside its hidden reasoning trace and terminated before emitting valid Python code.
- **Multimodal `--vision` Feedback Backfired on Latency (Exp 15 — −0.1 pts, 2.1× slower):** Feeding 256×256 2×2 orthographic preview PNGs back to `bonsai-2:27b` on `brush-core` **doubled latency** (`74.5 s → 154.9 s`) while leaving accuracy virtually identical (`95.3 → 95.2`). Because Turn 1 already injects exact meter-level JSON bounds, component sizes, and RGB values, low-resolution renders add prefill cost without adding spatial precision. `--vision` is now opt-in for subjective aesthetic tasks.
- **Hidden Domain Assumptions Break External Transfer (MeshCoder Before — 3.2 / 100):** Our initial harness assumed every dense triangle soup was a room scan (`fastpass`). On single-object 8,193-point clouds, the model tried to index raw arrays with mismatched boolean masks or invoked room reconstruction, failing 5 of 6 objects.
- **Where Cloud Frontier Still Wins:** On `blenderbench_side_tables`, `google/gemini-4-neon` scored **99.7 / 100** versus **87.5 / 100** for `bonsai-2:27b` (`none`). Enabling `reasoning_effort="low"` lets `bonsai-2:27b` match **99.7 / 100** in `33.6 s` (Exp 7), showing a real speed–precision trade-off on tight multi-object layouts. And on **ungrounded text-to-3D** (`3DCodeBench Official`, 48.8 / 100 raw), local ternary models still struggle with arbitrary canonical orientation and unstated proportions.

{{< collapse summary="Full 15-experiment table (all runs from .brush-bench-cache)" >}}

| Exp | Model | Harness | Serving | Suite | Mean | Valid | Pass (≥70) | Total Time |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| Ref | `google/gemini-4-neon` | `opencode` | default | `side_tables` (1) | 99.7 | 100% | 100% | 47.1 s |
| Base | `bonsai-2:9b` (32k) | `opencode` | default | `side_tables` (1) | 0.0 | 0% | 0% | 180.0 s |
| Exp 1 | `bonsai-2:9b` (32k) | `native` v1 | `none`, `t=0.1` | `brush-core` (6) | 48.5 | 83.3% | 50.0% | 100.3 s |
| Exp 2 | `bonsai-2:9b` (32k) | `native` v2 | `none`, `t=0.1` | `brush-core` (6) | 69.0 | 83.3% | 66.7% | 66.6 s |
| Exp 3 | `bonsai-2:9b` (32k) | `native` v2 | `low`, `t=0.1` | `brush-core` (6) | 82.4 | 100% | 83.3% | 200.6 s |
| Exp 4 | `bonsai-2:9b` (32k) | `native` v3 | `low`, `t=0.1` | `brush-core` (6) | 86.3 | 100% | 83.3% | 143.5 s |
| Exp 5 | `bonsai-2:9b` (32k) | `native` v3 | `low`, `t=0.0` | `brush-hard` (6) | 94.7 | 100% | 100% | 268.2 s |
| Exp 6 | `bonsai-2:9b` (32k) | `native` v3 | `low`, `t=0.0` | `brush-core` (6) | 83.4 | 100% | 83.3% | 195.9 s |
| Exp 7 | `bonsai-2:27b` | `native` v3 | `low`, `t=0.0` | `brush-core` (6) | 97.3 | 100% | 100% | 434.8 s |
| Exp 8 | `bonsai-2:27b` | `native` v3 (2k cap) | `low`, `t=0.0` | `brush-hard` (6) | 65.0 | 66.7% | 66.7% | 743.1 s |
| Exp 9 | `bonsai-2:27b` | `native` v4 (4k cap) | `none`, `t=0.0` | `brush-hard` (6) | 96.4 | 100% | 100% | 127.8 s |
| Exp 10 | `bonsai-2:27b` | `native` v4 | `none`, `t=0.0` | `brush-core` (6) | 95.3 | 100% | 100% | 74.5 s |
| Exp 11 | `bonsai-2:27b` | `native` v4 | `none`, `t=0.0` | `brush-real` (8) | 84.3 | 100% | 87.5% | 144.4 s |
| Exp 12 | `bonsai-2:9b` (32k) | `native` v4 | `low`, `t=0.0` | `brush-real` (8) | 78.3 | 100% | 87.5% | 385.9 s |
| Exp 13 | `bonsai-2:27b` | `native` v5 | `none`, `t=0.0` | `brush-real` (8) | 96.9 | 100% | 100% | 183.7 s |
| Exp 14 | `bonsai-2:9b` (32k) | `native` v5 | `low`, `t=0.0` | `brush-real` (8) | 85.9 | 100% | 87.5% | 372.9 s |
| Exp 15 | `bonsai-2:27b` | `native` v5 + `--vision` | `none`, `t=0.0` | `brush-core` (6) | 95.2 | 100% | 100% | 154.9 s |

{{< /collapse >}}

---

## Limitations & Threats to Validity

- **Single-task cloud reference:** Due to OpenRouter API budget constraints, `google/gemini-4-neon` was measured on `blenderbench_side_tables` (`99.7 / 100`, `47.1 s`) rather than all 20 tasks. Full 20-task cloud parity remains future work.
- **Internal suite co-evolution:** `brush-core`, `brush-hard`, and `brush-real` were authored during harness development, which risks overfitting prompts or primitives to our own tasks. Validating zero-shot on 6 unseen external `3DCodeBench` / `MeshCoder` objects directly mitigated this threat and exposed the room-only assumption bug.
- **Deterministic single runs (`t=0.0`):** Final sweeps used `temperature=0.0` for reproducibility, so stochastic pass@k variance is not reported.
- **Metric blind spots:** Area-weighted Surface F1 + 3D BBox IoU + Color Accuracy is robust to scan noise, but does not penalize flipped face normals or aesthetic surface smoothness on organic sculpted assets.

---

## Proposal Goals Reached & Scope Changes

### Goal Evaluation (75% / 100% / 125%)

| Proposal Target | Original Scope | Outcome |
| :--- | :--- | :--- |
| **75% Goal** | Core 3D mesh interface + functional iterative agent loop | **Reached** — Pure-NumPy GLB → GLB toolkit (`brush-agent`), `native_harness.py`, and Mini Brush Studio web demo. |
| **100% Goal** | Multi-task benchmark suite + baseline evaluations | **Reached** — 20-task internal benchmark (`brush-core`, `brush-hard`, `brush-real`), 15 experiments, OpenCode & cloud baselines, and ablations. |
| **125% Goal** | Zero-shot transfer to unseen meshes + latency optimizations | **Reached** — Zero-shot transfer on 6 unseen external `3DCodeBench` / `MeshCoder` objects (`91.5 / 100`, 6/6 pass) and nearly 6× speedup (`19.3 s/task` on RTX 4070 SUPER). |

### What Changed Substantively Since the Proposal
1. **72B cloud/multi-GPU → Local ternary models on 12 GB VRAM:** Instead of optimizing for a 72B-class model, I targeted Prism ML's ternary `bonsai-2:9b` (3.9 GB) and `bonsai-2:27b` (8.9 GB) models so the entire stack runs 100% GPU-resident on a single consumer RTX 4070 SUPER.
2. **Blender MCP → Direct binary GLB → GLB:** Dropping Blender eliminated IPC overhead and aligned directly with Brush's native reality-capture format (with optional `build123d` B-rep CAD support).
3. **Hausdorff + normal consistency → Validity-gated Surface F1 + BBox IoU + Color + Chamfer:** Raw Hausdorff distance explodes on a single floating reality-capture vertex, and normals are noisy on raw scans; area-weighted Surface F1 (`τ = 0.08 m`) paired with Chamfer distance proved far more informative.
4. **Always-on vision loop → Structured JSON first, opt-in vision:** The proposal assumed an image encoder + renderer on every iteration; Exp 15 showed structured JSON geometry beats 256×256 previews on both speed and accuracy.

---

## Reproducing the Results

All code, benchmark tasks, raw JSON logs (`.brush-bench-cache/`), and the figure-generation script (`scripts/generate_figures.py`) are available in the [`brush-agent`](https://github.com/rush-automations/brush-agent) repository:

```bash
git clone https://github.com/rush-automations/brush-agent.git
cd brush-agent
uv sync

# Pull local ternary model in Ollama and run the 20-task benchmark (~6.5 min total on RTX 4070 SUPER)
ollama pull bonsai-2:27b
uv run brush-agent bench --suite brush-core --provider ollama --model bonsai-2:27b --backend native --reasoning-effort none --temperature 0.0
uv run brush-agent bench --suite brush-hard --provider ollama --model bonsai-2:27b --backend native --reasoning-effort none --temperature 0.0
uv run brush-agent bench --suite brush-real --provider ollama --model bonsai-2:27b --backend native --reasoning-effort none --temperature 0.0

# Regenerate all figures directly from the raw JSON benchmark logs
uv run --with matplotlib --with pillow python scripts/generate_figures.py --out-dir docs/figures
```

---

## AI Use

I designed the `brush-agent` architecture, ran all local GPU and external benchmark experiments on my RTX 4070 SUPER, and interpreted the ablations. I used AI coding assistants (Claude Code / Antigravity) to help implement geometry utilities, generate the matplotlib figure script from the raw JSON results, and refine the wording and structure of this write-up. All numbers in the tables and plots were programmatically read from the raw benchmark JSON logs.
