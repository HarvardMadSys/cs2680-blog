---
title: "Smaller Weights, Leaner Harnesses: Local 3D CAD Agents on a Single RTX 4070"
date: 2026-12-05
authors: ["Nathan Shiham Alam"]
summary: "Evaluating five local Ollama models on a single 12 GB RTX 4070 SUPER across the industry-standard MeshCoder and 3DCodeBench benchmarks reveals why 1.58-bit ternary weights and lean ~850-token harnesses outperform heavier 4-bit models and bloated tool surfaces—while exposing exact VRAM, token-budget, and vision-feedback failure modes."
tags: ["agent-harness", "3d-cad", "local-inference", "quantization", "benchmarking"]
cover: "cover.webp"
coverAlt: "Five local Ollama models on an RTX 4070 SUPER compared across the industry-standard MeshCoder and 3DCodeBench benchmarks."
coverCaption: "Five local Ollama models running on a single RTX 4070 SUPER (12 GB VRAM) across two industry-standard 3D-code benchmarks: MeshCoder (8,193-point cloud to executable geometry) and 3DCodeBench (text to 3D geometry)."
toc: true
mermaid: true
draft: false
---

## Problem Setup: Why 3D CAD Breaks Standard Coding Agents

Recent frontier demonstrations—such as GPT-Astra and Claude Fable driving Blender through MCP—show that language models can author visually striking 3D scenes. In real mechanical engineering, architecture, and reality-capture workflows, however, those stacks rarely survive contact with production work. Unlike ordinary software engineering, 3D geometry editing combines four unforgiving constraints:

1. **Metric spatial precision:** Shifting a chair leg by 15 cm or swapping `+Y`-up (glTF/Brush) with `+Z`-up (CAD/engineering) immediately produces floating or inverted geometry.
2. **Unstructured geometric inputs:** Reality-capture scans and LiDAR/photogrammetry outputs arrive as noisy triangle soups or dense point clouds with thousands of vertices—not clean semantic scene graphs.
3. **Heavyweight execution overhead:** Driving a full Blender GUI over MCP adds process startup latency, brittle state synchronization, and opaque IPC failures on every mundane edit.
4. **Strict binary validity:** A single malformed index buffer or NaN vertex invalidates the entire output mesh (scoring `0.0`).

When I tried to move this workflow from cloud frontier APIs onto a single consumer GPU—an **NVIDIA GeForce RTX 4070 SUPER (12 GB VRAM)**—the standard coding-agent stack collapsed immediately. Dropping a local model (`bonsai-2:9b`) into **OpenCode** (a general-purpose coding CLI) scored **0.0 / 100** and hit the **180-second timeout** without emitting a single valid `.glb` file.

This project builds and evaluates **`brush-agent`** ([github.com/rush-automations/brush-agent](https://github.com/rush-automations/brush-agent)), a direct **GLB → GLB** 3D coding agent, to answer two systems questions:
- **Why do smaller-weight local models fail or succeed inside a 12 GB consumer GPU envelope?**
- **How much of local 3D agent performance comes from the model weights versus the harness around them?**

---

## Why Smaller-Weight Local Models Matter

Running 3D CAD and reality-capture agents locally on a 12 GB consumer GPU is not just a cost-saving exercise—it changes where 3D agents can be deployed:

- **Data privacy and IP:** Mechanical CAD assemblies, manufacturing fixtures, and scanned commercial interiors are often proprietary; many teams cannot upload raw scans to third-party cloud endpoints.
- **Zero marginal API cost & offline reliability:** Iterative 3D editing requires dozens of rapid trial-and-error edits per scene. Local inference removes per-token billing, rate limits, and network jitter.
- **Interactive latency:** On local GPU inference, a well-tuned harness completes a full 3D edit in **12–27 seconds**, beating the **47.1 s** cloud frontier reference (`google/gemini-4-neon` over OpenRouter).
- **The 12 GB VRAM Squeeze (Weights vs. KV Cache):** On a 12 GB card, total VRAM must simultaneously hold **model weights + KV cache + runtime buffers**. A standard 4-bit quantized 14B model (`qwen2.5-coder:14b`, **9.0 GB** weights) leaves barely 3 GB for KV cache and crashes with `HTTP 500` OOM errors on long multi-turn point-cloud prompts. By contrast, a **1.58-bit ternary model** (`bonsai-2:27b`, **8.3 GB** weights) packs nearly **2× as many parameters into less VRAM**, leaving 3.7 GB of KV-cache headroom and running 100% GPU-resident with zero OOMs.

![Model weight footprint vs MeshCoder accuracy inside 12 GB VRAM](fig_vram_pareto.svg "Model weight footprint (GB) versus MeshCoder score on an RTX 4070 SUPER (12 GB). 1.58-bit ternary weights pack 27B parameters into 8.3 GB—avoiding the KV-cache OOM cliff that hit 4-bit qwen2.5-coder:14b at 9.0 GB.")

---

## Harness Analysis: OpenCode vs. Lean Native vs. Bloated Tooling

To isolate what actually governs local 3D agent reliability, I compared three distinct harness designs around the exact same local Ollama server:

```mermaid
flowchart LR
    A["input.glb + prompt"] --> B["Pure-NumPy Scene Inspector\n(JSON bounds, components, height slices)"]
    B --> C["Lean Native Harness (~850 tok)\nDirect Ollama API + serving controls"]
    C --> D["Python Code-as-Action\nMeshBuilder · Edit Ops · slice_clusters"]
    D --> E{"Binary glTF 2.0\nValidity & Stats"}
    E -- "Traceback / Repair" --> C
    E -- "Pass / DONE" --> F["output.glb"]
```

| Harness Design | System Prompt | Turn-1 Geometry Context | Serving & Tool Surface | Empirical Outcome |
| :--- | :---: | :--- | :--- | :--- |
| **OpenCode CLI** (general coding agent) | ~13,000 tok | None (agent must shell-explore) | Generic shell/file tools; no direct `reasoning_effort` control | **0.0 / 100** (180 s timeout on local `bonsai-2:9b`) |
| **Lean Native (`native_harness.py` v5)** | ~850 tok (15× smaller) | Pre-computed JSON bounds, components, and height slices | Minimal `MeshBuilder`, `slice_clusters`, surgical edit ops, direct Ollama `reasoning_effort`/`temperature`/`max_tokens` | **91.5 / 100** on MeshCoder (6/6 pass); **48.8 / 100** on 3DCodeBench; **96.3 / 100** on 20-task ablation suite |
| **Bloated Native (+`modifiers` / SDF)** | ~1,450 tok | Same Turn-1 JSON | Added `rounded_box`, `lathe`, `loft`, `sdf_sculpt`, `deform_region` + "avoid blocky primitives" rule | **−14.2 pts & 2.9× slower** on 3DCodeBench (`48.8 → 34.6`, `31.7 s → 91.7 s`); triggered API signature crashes on Qwen 14B/7B |

Three harness mechanisms explain almost the entire performance gap:

1. **Prompt & KV-cache compression (~13,000 → ~850 tokens):** Eliminating generic shell/editor tool definitions cuts prefill latency ~15× and preserves KV-cache capacity inside 12 GB VRAM.
2. **Pre-computed Turn-1 geometric grounding:** Instead of forcing a small model to write exploratory Python scripts just to measure bounding boxes, the harness computes exact meter bounds, connected components, and height-band slices in pure NumPy before Turn 1 and injects them as compact JSON.
3. **Minimal, crash-proof API surface (avoiding tool-surface bloat):** Adding expressive sculpting primitives (`sdf_sculpt`, `rounded_box`, `loft`) to the default system prompt **hurt** performance across model families. Models spent 2–3× more tokens attempting complex curves and crashed on argument mismatches (`TypeError: sdf_sphere() missing 1 required positional argument: 'r'` on `qwen2.5-coder:14b`; wrong numpy array arguments to `rounded_box()` on `qwen2.5-coder:7b`).

---

## Industry-Standard Evaluation Setup

To avoid relying on homemade toy tasks, the primary cross-model evaluation uses **two recognizable, peer-reviewed 3D-code benchmarks** constructed directly from official [`YipengGao/3DCode`](https://huggingface.co/datasets/YipengGao/3DCode) assets (`ArmChair`, `CoffeeTable`, `SimpleDesk`, `DeskLamp`, `Sofa`, `LargeShelf`, decoded to clean binary GLB via `@gltf-transform/cli dequantize`):

1. **MeshCoder Protocol** (*Dai et al., 2025 — MeshCoder: LLM-Powered Structured Mesh Code Generation from Point Clouds*):
   - **What it tests:** Grounded 3D reverse-engineering. For each of the 6 official furniture objects, we sample an unstructured **8,193-point surface cloud** from the ground-truth mesh and feed it as `input.glb`. The agent must analyze the raw 3D coordinates and emit executable Python geometry code (`MeshBuilder`) that reconstructs the clean, structured, multi-part mesh in exact meters.
   - **Tolerance:** Surface F1 tolerance `τ = 0.08 m`.
2. **3DCodeBench Official** (*Gao et al., 2025 — 3DCodeBench / `YipengGao/3DCode`*):
   - **What it tests:** Ungrounded text-to-3D code generation. The agent receives **zero input geometry**—only the verbatim official `prompt_description.txt` and `prompt_instruction.txt` from `3DCodeBench`—and must synthesize executable 3D geometry code from scratch, scored directly against the official dequantized `_geo.glb` ground truth.
   - **Tolerance:** Surface F1 tolerance `τ = 0.10 m` (raw unaligned coordinates, making canonical orientation and unstated proportions strictly penalized).

In addition, for controlled **serving-parameter and multimodal ablations** (`reasoning_effort`, `max_tokens`, `--vision`, and a single-task `google/gemini-4-neon` cloud reference), we report our 20-task GLB-editing diagnostic suite (`brush-core` / `brush-hard` / `brush-real`, adapting BlenderBench, 3DCodeBench, and MeshCoder editing patterns into Brush's GLB format).

### Hardware, Models, and Scoring Protocol
- **Hardware:** NVIDIA GeForce RTX 4070 SUPER (12,282 MiB VRAM, Driver `610.88`), Windows, Ollama `0.40.19`–`0.40.21`, Python `3.14.3`.
- **Five Local Models Evaluated (all 100% single-GPU targets):**
  - `bonsai-2:27b` (8.3 GB, 1.58-bit ternary, Prism ML, `reasoning_effort=none`, `t=0.0`)
  - `bonsai-2:9b` / `bonsai-2-32k` (3.2 GB, 1.58-bit ternary, Prism ML, `reasoning_effort=low`, `t=0.0`)
  - `qwen2.5-coder:14b` (9.0 GB, Q4_K_M dense coding model, Alibaba, `t=0.0`)
  - `qwen2.5-coder:7b` (4.7 GB, Q4_K_M compact coding model, Alibaba, `t=0.0`)
  - `mimo-v2.6:latest` (6.6 GB, Xiaomi MiMo, `t=0.0`)
- **Metric:** Strict binary glTF 2.0 validity gate (invalid outputs score `0.0`), followed by 5,000 area-weighted surface samples:

$$\text{Score} = 100 \times \bigl(0.60 \cdot \text{Surface F1}_{\tau} + 0.25 \cdot \text{3D BBox IoU} + 0.15 \cdot \text{Color Accuracy}\bigr)$$

We also report **valid rate**, **pass rate (≥ 70/100)**, **symmetric Chamfer distance (m)**, and **average wall-clock latency per task (s)**.

---

## Results

### Five Local Models on Industry-Standard Benchmarks (RTX 4070 SUPER)

| Local Model (Ollama) | Weight Size & Quant | MeshCoder Score (6 obj) | MeshCoder Valid / Time | 3DCodeBench Score (6 obj) | 3DCodeBench Valid / Time |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`bonsai-2:27b` (lean ~850 tok)** | **8.3 GB (1.58-bit)** | **91.5 / 100** (6/6 pass) | **100%** · **26.6 s/task** | **48.8 / 100** (raw) | **100%** · **31.7 s/task** |
| `bonsai-2:27b` (+modifiers bloat) | 8.3 GB (1.58-bit) | — | — | 34.6 / 100 | 83.3% · 91.7 s/task |
| `bonsai-2:9b` (`bonsai-2-32k`) | 3.2 GB (1.58-bit) | **61.1 / 100** (2/6 pass) | **100%** · 81.0 s/task | 20.7 / 100 | 66.7% · 82.6 s/task |
| `qwen2.5-coder:7b` | 4.7 GB (Q4_K_M) | 40.1 / 100 (2/6 pass) | 66.7% · 30.9 s/task | 21.5 / 100 | **100%** · **12.0 s/task** |
| `qwen2.5-coder:14b` | 9.0 GB (Q4_K_M) | 29.8 / 100 (2/6 pass, OOM) | 33.3% · 144.2 s/task | 30.0 / 100 | **100%** · 51.3 s/task |
| `mimo-v2.6:latest` | 6.6 GB | 0.0 / 100 (0/6 pass) | 0.0% · 179.3 s/task | 20.9 / 100 | 50.0% · 113.0 s/task |

![Five local Ollama models on MeshCoder and 3DCodeBench](fig_multimodel_standard.svg "Cross-model comparison on a single RTX 4070 SUPER (12 GB). Left: On MeshCoder (8,193-point cloud to GLB), 1.58-bit bonsai-2:27b reaches 91.5/100 (6/6 pass, 0.0415 m Chamfer) while 4-bit qwen2.5-coder:14b suffers VRAM OOMs at 9.0 GB. Right: On ungrounded 3DCodeBench (text to GLB), lean ~850-token bonsai-2:27b leads at 48.8/100, while adding curved modifiers drops it to 34.6 and triples latency.")

Three concrete findings emerge from the 5-model sweep:

1. **1.58-bit ternary weights dominate inside 12 GB VRAM:** `bonsai-2:27b` (8.3 GB) achieves **91.5 / 100 (6/6 pass, 0.0415 m mean Chamfer)** on MeshCoder in **26.6 s/task**—and even the tiny **3.2 GB `bonsai-2:9b`** (`61.1 / 100`, 100% valid) beats both 4-bit Qwen models on MeshCoder overall.
2. **4-bit 14B hits a VRAM/KV-cache OOM cliff on long prompts:** `qwen2.5-coder:14b` (9.0 GB) actually scored **90.0 / 100** on `DeskLamp` and **89.0 / 100** on `LargeShelf` when it stayed in memory, proving its coding quality is strong—but its 9.0 GB weight footprint caused Ollama `HTTP 500` server errors on `ArmChair` and `CoffeeTable` plus a 122 s timeout on `SimpleDesk`, dragging its suite mean down to **29.8 / 100**.
3. **Grounded geometry (`MeshCoder`) vs. ungrounded imagination (`3DCodeBench`):** Every local model dropped sharply on `3DCodeBench` (best raw score **48.8 / 100**, ~71% yaw-aligned F1@10cm; `qwen2.5-coder:7b` was fastest at `12.0 s/task` with 100% valid GLBs but only `21.5 / 100`). When the agent can measure a point cloud or existing mesh, local models excel; when asked to invent canonical proportions and orientations from text alone, a large gap remains.

### Qualitative Visual Comparison: What the Models Actually Built

Numbers alone hide *how* 3D agents succeed or fail. Rendering the actual binary `.glb` outputs from the exact same locked 3/4 isometric camera reveals concrete geometric failure modes across all five models:

![Rendered MeshCoder GLB reconstructions across local RTX 4070 models](fig_visual_meshcoder.webp "MeshCoder Protocol (8,193-point cloud to executable Python geometry): Ground Truth and Input Point Cloud compared side-by-side against actual rendered GLB outputs from four local RTX 4070 SUPER models.")

- **On MeshCoder (grounded point clouds):** `bonsai-2:27b` faithfully recovers the base, stem, and shade proportions of `DeskLamp` (**98.0 / 100**, `0.025 m` Chamfer), the vertical frame of `LargeShelf` (**91.7 / 100**), and the stepped profile of `Sofa` (**73.9 / 100**). Visually inspecting the other models exposes two subtle failure modes: `qwen2.5-coder:14b` scored `90.0 / 100` on `DeskLamp` by stacking bulbous ellipsoids that overlap the ground-truth volume (highlighting why visual checks complement Chamfer/F1), `bonsai-2:9b` left disconnected floating shelves on `LargeShelf`, and `qwen2.5-coder:7b` collapsed `LargeShelf` into a solid cylinder (`41.1`) yet outperformed `bonsai-2:27b` on `Sofa` (`87.2` vs `73.9`).

![Rendered 3DCodeBench text-to-GLB outputs across five local RTX 4070 models](fig_visual_3dcodebench.webp "3DCodeBench Official (verbatim text prompt to GLB with zero input geometry): Ground Truth compared side-by-side against actual rendered outputs from all five local RTX 4070 SUPER models.")

- **On 3DCodeBench (text-only, zero input geometry):** The renders immediately explain why raw scores sit in the `20–58` range. `qwen2.5-coder:14b` built both `CoffeeTable` (`27.1`) and `SimpleDesk` (`15.4`) **upside-down** with legs pointing straight up into the air; `qwen2.5-coder:7b` flattened `SimpleDesk` into a floor slab with crossed bars (`13.5`); and `bonsai-2:27b` was the only model to consistently produce right-side-up, structurally recognizable furniture across all three rows (a two-tier pedestal `CoffeeTable` at `58.4`, an angled-leg `SimpleDesk` at `40.9`, and an open-front `LargeShelf` at `34.8`), while `mimo-v2.6` produced a clean `SimpleDesk` (`48.3` in `19 s`) on the 50% of tasks where it emitted a valid GLB.

### Fixed-Model Harness Visual Ablation (`bonsai-2:27b`)

Because `bonsai-2:27b` emerged as the clear leader on the RTX 4070 SUPER, we next held **`bonsai-2:27b` (`reasoning_effort=none`, `t=0.0`) completely fixed** and varied only the harness toolset and prompt across both benchmarks:

![Fixed-model bonsai-2:27b harness visual ablation on MeshCoder](fig_harness_visual_meshcoder.webp "Holding bonsai-2:27b fixed on MeshCoder (8,193-point cloud to GLB) across four harnesses: Bare Python (trimesh), MeshBuilder without Turn-1 scene_inspect, Lean Native (+inspect), and Full + Modifiers.")

- **MeshCoder (`bonsai-2:27b` fixed):** Without `brush_agent` (`Bare Python / trimesh`), the model rotated `DeskLamp` **90° sideways** due to `+Y`-up vs. `+Z`-up confusion (`70.6` in `244 s`) and crashed on `LargeShelf` and `Sofa` (`23.5` mean). Removing Turn-1 `scene_inspect` (`MeshBuilder Only`) dropped the model to **0.0 / 100 (0/3 valid)**—proving that structured Turn-1 geometric bounds and height slices are the single most critical harness ingredient. Adding `scene_inspect` restored upright `DeskLamp` (`95.4` in `31 s`) and `Sofa` (`69.7`), and `Full + Modifiers` reached **84.8 / 100 (3/3 valid)** in `136.6 s` total (`2.8×` faster than Bare Python).

![Fixed-model bonsai-2:27b harness visual ablation on 3DCodeBench](fig_harness_visual_3dcodebench.webp "Holding bonsai-2:27b fixed on 3DCodeBench (verbatim text to GLB) across four harnesses: Bare Python (trimesh), Lean Native, Full + Modifiers, and Lean + Vision (multimodal PNG loop).")

- **3DCodeBench (`bonsai-2:27b` fixed):** `Bare Python (trimesh)` failed 2 of 3 objects (`17.8` mean, `841 s` total), though it built a clean `SimpleDesk` (`53.3`). `Lean Native` missed the desk legs on `SimpleDesk` (`46.0`), whereas `Full + Modifiers` connected all four angled trapezoidal legs (`40.9`) and achieved **3/3 valid (`47.8` mean)**. Finally, `Lean + Vision` illustrated the exact trade-off of closed-loop PNG feedback on text-only tasks: it lifted `CoffeeTable` to **73.9 / 100** (`0.051 m` Chamfer, crisp pedestal proportions), yet over-corrected `SimpleDesk` on Turn 2 and collapsed its legs into flat stubs (`10.1`).

### Controlled Harness & Serving Ablations (Including Negative Results)

![Controlled harness and serving ablations showing gains vs negative results](fig_harness_anatomy.svg "Score deltas across six controlled ablations. Prompt compression (+96.3) and domain-agnostic point-cloud slicing (+88.2) delivered massive gains, while tool-surface bloat (−14.2), multimodal --vision PNGs (−0.1, 2.1× slower), and capped reasoning tokens (−31.4, 5.8× slower) all hurt.")

![Serving-parameter and harness Pareto frontier on RTX 4070 SUPER](fig_pareto_latency.svg "Serving-parameter Pareto frontier across our 20-task diagnostic suite and cloud reference. Disabling reasoning on bonsai-2:27b hits 96.3/100 in 19.3 s/task—2.4× faster than cloud gemini-4-neon (47.1 s) and 5.8× faster than reasoning_effort=low.")

Four negative results directly shaped the final system:

- **Tool-Surface Bloat Hurt Both Speed and Accuracy (−14.2 pts, 2.9× slower):** Expanding `native_harness.py` with curved modifiers (`rounded_box`, `lathe`, `loft`, `sdf_sculpt`) dropped `bonsai-2:27b` on official `3DCodeBench` from **48.8 → 34.6** and inflated runtime from **31.7 s → 91.7 s/task**, while causing signature-error crashes on `qwen2.5-coder:14b` and `7b`.
- **The Token-Budget Cliff (Exp 8 — −31.4 pts, 5.8× slower):** Running `bonsai-2:27b` with `reasoning_effort="low"` and `max_tokens=2048` dropped score from **96.4 → 65.0** and burned **743.1 s** (vs `127.8 s` at `none`), because hidden reasoning traces exhausted the 2,048-token cap before emitting complete Python code. Notably, optimal `reasoning_effort` flips by model size: `bonsai-2:9b` *needed* `low` (`69.0 → 82.4`), whereas `bonsai-2:27b` achieved **96.3 / 100 (20/20 pass)** in **19.3 s/task** at `reasoning_effort="none"`.
- **Multimodal `--vision` Feedback Doubled Latency for Zero Gain (Exp 15 — −0.1 pts, 2.1× slower):** Feeding 256×256 2×2 preview PNGs back to `bonsai-2:27b` slowed runs from **74.5 s → 154.9 s** while scoring **95.2 vs 95.3**, because exact Turn-1 JSON meter bounds already carry higher spatial precision than low-resolution renders.
- **Room-Only Domain Assumption Failure (MeshCoder Before — 3.2 / 100):** Assuming every dense triangle soup was a room scan (`fastpass`) scored **3.2 / 100 (1/6 valid)** on unseen `MeshCoder` objects before generalizing to `inspect_point_cloud` + `slice_clusters` (**91.5 / 100**, 6/6 pass).
- **Where Cloud Frontier Still Wins:** On `blenderbench_side_tables`, `google/gemini-4-neon` (OpenRouter + OpenCode) scored **99.7 / 100** in `47.1 s` versus **87.5 / 100** for `bonsai-2:27b` (`none`, `13.3 s`)—though `bonsai-2:27b` with `reasoning_effort="low"` tied it at **99.7 / 100** in `33.6 s`.

{{< collapse summary="Per-object MeshCoder & 3DCodeBench task breakdown across all 5 local models" >}}

**MeshCoder Protocol (8,193-pt cloud → GLB, 6 official objects):**
- `bonsai-2:27b` (8.3 GB): `ArmChair` 91.5 · `CoffeeTable` 93.9 · `SimpleDesk` 99.7 · `DeskLamp` 98.0 · `Sofa` 73.9 · `LargeShelf` 91.7 → **Mean 91.5** (159.8 s)
- `bonsai-2:9b` (3.2 GB): `ArmChair` 34.0 · `CoffeeTable` 79.7 · `SimpleDesk` 66.2 · `DeskLamp` 66.9 · `Sofa` 32.2 · `LargeShelf` 87.7 → **Mean 61.1** (486.1 s)
- `qwen2.5-coder:7b` (4.7 GB): `ArmChair` 0.0 (empty mesh) · `CoffeeTable` 84.0 · `SimpleDesk` 28.5 · `DeskLamp` 0.0 (`rounded_box` TypeError) · `Sofa` 87.2 · `LargeShelf` 41.1 → **Mean 40.1** (185.5 s)
- `qwen2.5-coder:14b` (9.0 GB): `ArmChair` 0.0 (HTTP 500 OOM) · `CoffeeTable` 0.0 (HTTP 500 OOM) · `SimpleDesk` 0.0 (timeout) · `DeskLamp` 90.0 · `Sofa` 0.0 (`sdf_sphere` TypeError) · `LargeShelf` 89.0 → **Mean 29.8** (865.4 s)
- `mimo-v2.6` (6.6 GB): 0/6 valid GLBs (emitted prose/reasoning without writing valid `./output.glb`) → **Mean 0.0** (1076.0 s)

**3DCodeBench Official (verbatim text → GLB, raw unaligned, 6 official objects):**
- `bonsai-2:27b` (lean ~850 tok): `ArmChair` 40.2 · `CoffeeTable` 73.7 · `SimpleDesk` 43.6 · `DeskLamp` 77.3 · `Sofa` 24.6 · `LargeShelf` 33.5 → **Mean 48.8** (190.4 s)
- `bonsai-2:27b` (+modifiers bloat): `ArmChair` 0.0 (timeout) · `CoffeeTable` 58.4 · `SimpleDesk` 40.9 · `DeskLamp` 41.4 · `Sofa` 32.1 · `LargeShelf` 34.8 → **Mean 34.6** (550.3 s)
- `qwen2.5-coder:14b` (9.0 GB): `ArmChair` 24.6 · `CoffeeTable` 28.9 · `SimpleDesk` 31.8 · `DeskLamp` 31.4 · `Sofa` 27.6 · `LargeShelf` 35.9 → **Mean 30.0** (307.8 s)
- `qwen2.5-coder:7b` (4.7 GB): `ArmChair` 18.8 · `CoffeeTable` 17.5 · `SimpleDesk` 26.8 · `DeskLamp` 21.1 · `Sofa` 18.0 · `LargeShelf` 26.8 → **Mean 21.5** (71.7 s)
- `mimo-v2.6` (6.6 GB): `ArmChair` 34.6 · `CoffeeTable` 0.0 · `SimpleDesk` 48.3 · `DeskLamp` 0.0 · `Sofa` 0.0 · `LargeShelf` 42.5 → **Mean 20.9** (677.9 s)
- `bonsai-2:9b` (3.2 GB): `ArmChair` 0.0 · `CoffeeTable` 15.4 · `SimpleDesk` 31.5 · `DeskLamp` 0.0 · `Sofa` 37.8 · `LargeShelf` 39.6 → **Mean 20.7** (495.9 s)

{{< /collapse >}}

---

## Limitations & Threats to Validity

- **6-object external sample size:** While every external object uses verbatim official `3DCodeBench` prompts and dequantized ground-truth meshes, 6 furniture categories do not cover organic shapes, mechanical assemblies with tight CAD tolerances, or full architectural buildings.
- **Unaligned text-to-3D scoring:** Official `3DCodeBench` prompts do not always pin canonical yaw or exact meter dimensions, so raw unaligned F1 penalizes valid 90°-rotated reconstructions (yaw-aligned F1@10cm on `bonsai-2:27b` is ~71% vs. 48.8 raw).
- **Single-task cloud baseline & deterministic runs:** `google/gemini-4-neon` was measured on a single reference task (`47.1 s`, `99.7 / 100`) due to API budget; local runs used `temperature=0.0` for determinism, so multi-seed variance is not reported.
- **Ollama KV-cache configuration:** `qwen2.5-coder:14b`'s `HTTP 500` OOMs occurred at Ollama's default context/KV settings inside 12 GB VRAM; aggressively lowering `num_ctx` or using Q8_0 KV-cache quantization might recover its validity rate at the cost of shorter multi-turn history.

---

## Proposal Goals Reached & Scope Changes

| Proposal Target | Original Scope | Outcome |
| :--- | :--- | :--- |
| **75% Goal** | Core 3D mesh interface + functional iterative agent loop | **Reached** — Pure-NumPy GLB → GLB toolkit (`brush-agent`), `native_harness.py`, and Mini Brush Studio web demo. |
| **100% Goal** | Multi-task benchmark suite + baseline evaluations | **Reached** — Five local Ollama models evaluated on industry-standard `MeshCoder` and `3DCodeBench`, plus OpenCode & cloud baselines and 15+ controlled ablations. |
| **125% Goal** | Zero-shot transfer to unseen meshes + latency optimizations | **Reached** — 91.5 / 100 (6/6 pass) zero-shot on unseen `MeshCoder` point clouds and 5.8× latency reduction (`19.3–26.6 s/task` on RTX 4070 SUPER). |

### Substantive Pivots Since the Proposal
1. **72B multi-GPU → 5 local models on one 12 GB RTX 4070 SUPER:** Shifted focus to smaller-weight local models (`3.2–9.0 GB`), uncovering the 1.58-bit ternary vs. 4-bit KV-cache headroom advantage.
2. **Blender MCP → Direct binary GLB → GLB:** Removed Blender completely to eliminate GUI/IPC overhead and match Brush's native format.
3. **Hausdorff + normal consistency → Validity-gated Surface F1 + BBox IoU + Color + Chamfer:** Replaced raw Hausdorff distance (which explodes on single scan outlier vertices) with area-weighted Surface F1 and symmetric Chamfer distance.
4. **Always-on vision loop → Turn-1 JSON geometry first:** Exp 15 showed exact JSON bounds outperform 256×256 PNG feedback on both speed (2.1× faster) and precision.

---

## Reproducing the Results

All code, external benchmark builders, raw JSON logs (`.brush-bench-cache/`), multi-model runner (`scripts/run_standard_evals.py`), and figure generator (`scripts/generate_figures.py`) live in [`github.com/rush-automations/brush-agent`](https://github.com/rush-automations/brush-agent):

```bash
git clone https://github.com/rush-automations/brush-agent.git
cd brush-agent
uv sync

# Pull local RTX 4070 SUPER models (all <= 9.0 GB)
ollama pull bonsai-2:27b
ollama pull bonsai-2:9b
ollama pull qwen2.5-coder:14b
ollama pull qwen2.5-coder:7b

# Run the 5-model MeshCoder & 3DCodeBench sweep and regenerate all SVG/PNG figures
uv run python scripts/run_standard_evals.py
uv run --with matplotlib --with pillow python scripts/generate_figures.py --out-dir docs/figures
```

---

## AI Use

I designed the `brush-agent` architecture, configured and ran all local RTX 4070 SUPER and external benchmark sweeps, and analyzed the harness and VRAM failure modes. I used AI coding assistants (Claude Code / Antigravity) to help implement geometry utilities, automate the multi-model benchmark runner and matplotlib figure scripts from raw JSON logs, and refine the prose of this write-up. Every reported number is read programmatically from the raw JSON outputs in `.brush-bench-cache/`.
