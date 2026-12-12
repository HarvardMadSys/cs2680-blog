---
title: "Profiling and fusing the denoising step of uniform-state diffusion language models"
date: 2026-12-02
authors: ["Jack Fan"]
summary: "Profiling Duo's inference bottlenecks and removing them through tiled sampling, selective precision, kernel fusion, and CUDA graphs."
tags: ["diffusion", "inference-serving", "kernel-optimisation", "profiling"]
draft: false
toc: true
---

<style>
figure.post-figure {
  width: 100%;
  margin: 2rem auto;
  text-align: center;
}
figure.post-figure img {
  display: block;
  width: 100%;
  max-width: 100%;
  height: auto;
  margin: 0 auto;
}
</style>

Diffusion language models are becoming an increasingly popular alternative, especially in ultra-low-latency use cases, to the dominant autoregressive paradigm because of their parallel decoding capabilities. Uniform-state diffusion in particular allows every token to be revised at every step as well, providing self-correcting capabilities that diffusion models traditionally did not have. However, this flexibility prevents straightforward exact KV caching, with every position requiring full-vocabulary sampling at each step. It is with this bottleneck in mind that we set out to profile the uniform diffusion forward pass and optimise it to be more compute-efficient.

## Background

Unlike masked diffusion, which corrupts tokens towards a designated mask, uniform-state diffusion corrupts them towards a uniform distribution over the vocabulary. There is therefore no mask-to-token transition that identifies a position as stable. As discussed in the introduction, this prevents straightforward exact KV caching and requires the reference implementation to recompute the whole sequence, or canvas, at every step.

{{< figure src="bg_canvas.svg" class="post-figure" alt="Masked diffusion fills masked positions; uniform-state diffusion can revise every position." caption="Uniform-state diffusion has no absorbing token state: any position can change at any step." >}}

Because of this, existing methods have primarily focussed on reducing the number of forward passes as a method of making these models more efficient. These methods include consistency distillation, improved samplers, or heuristically reducing transformer recomputation through approximate caching. 

In order to take a systems optimisation-style approach, we chose instead to begin inside a single model forward pass. We use Duo's OpenWebText checkpoint: a roughly 170M-parameter transformer with 12 blocks, a 50,258-token vocabulary, and a 1,024-token canvas. Each forward pass produces vocabulary logits for every position, followed by a softmax, posterior calculation, and categorical draw to construct the next canvas.

{{< figure src="method_arch.svg" class="post-figure" alt="Duo's transformer produces vocabulary logits, which are converted into the next canvas through sampling." caption="The computation repeated at every denoising step." >}}

## Evaluation setup

We compare against two baselines throughout: the reference Hugging Face/PyTorch implementation of Duo (with its fp64 sampler) and a direct port of the same model into our fork of vLLM (v0.31.0) without any of our kernels. Both run the same unconditional generation workload, producing full 1,024-token canvases from noise at batch sizes of 1, 8, 16, 32, and 64.

We measure step time on a 32 GB RTX PRO 4500 Blackwell (driver 580.126.20, PyTorch 2.13.0) using eight-step profiling runs, and inspect hardware counters separately on an RTX PRO 6000 with locked clocks. Each timed run starts with an untimed warmup generation so that kernel autotuning and CUDA graph capture stay out of the timings; step time is then the synchronised wall time of one generation divided by the number of steps plus one (the final noise-removal pass). Because the clocks and GPUs differ, we only ever compare Nsight Compute numbers against each other, not using wall-clock step times for anything.

For quality, eight steps is far too few for this checkpoint, so we instead run separate 1,024-step generations of 64 samples at batch 8 and score them with generative perplexity under GPT-2 Large alongside mean unigram entropy (the Duo protocol). Since repetitive text can have deceptively low perplexity, we only compare perplexities at close entropies. All runs use seed 0, and each configuration is run once.

## Fused sampling: removing the largest intermediate tensors

When we first begin profiling, we note immediately that sampling consumes approximately 86% of the 265.86 ms reference step at batch size 8. It is thus immediately apparent that this is where we should start; further examination of the posterior step math itself also shows us that the model materialises multiple full-vocabulary probabilities, posterior values, and sampling scores into DRAM to be read by the next operation.

{{< figure src="method_breakdown.svg" class="post-figure" alt="Sampling accounts for most reference step time and shrinks substantially after fusion." caption="Per-region profiling at batch 8 identifies sampling as the first optimisation target." >}}

As such, on a roofline plot, the reference sampler sits far below the memory roof, at approximately 0.04 trillion floating-point operations per second. The large intermediate tensors motivate reducing memory traffic first.

An immediate fix we can make is to tile the calculation and retain intermediate statistics inside the kernel instead of materialising full distributions, in a similar manner to FlashAttention's original implementation. For us specifically, we choose to run a first pass over the logits to compute an online logsumexp using a running maximum and rescaled exponential sum (the same flavour of trick FlashAttention uses for their online softmax), then to run a second pass to reconstruct probabilities, evaluate the posterior, and make a categorical draw. In this vein, we drastically reduce the amount of memory traffic already and improve efficiency overall.

{{< figure src="method_roofline.svg" class="post-figure" alt="Roofline comparison of the reference sampler and fused operations." caption="Analytic arithmetic intensity against measured throughput. The hardware roof uses dense bfloat16 compute throughput, not the double-precision ceiling." >}}

By eliminating the memory pressure, we would expect the latency to decrease dramatically. In fact, the fp64 fused kernel only reduces step time from 37.04 to 34.16 ms at batch 1 (and from 265.86 to 159.15 ms at batch 8), despite cutting peak memory by roughly 2.3× and 5.4× respectively. However, the fused sampler reaches only 2.4% DRAM throughput compared to nearly 80% compute throughput, suggesting the kernel is now compute-bound. This is because the kernel is written in fp64 to minimise the possibility of rounding errors at fine-grained noise schedule increments. Notably, the naive bf16 version (rounding the noise schedule directly) breaks generation entirely: neighbouring schedule coefficients round to the same value in 514 of 1,025 transitions, cancelling out the posterior's transition term. We thus keep the schedule arithmetic, exponentials, logarithms, and reductions in fp32, and only run the per-element posterior math in bf16. After carefully tuning the rounding methodology across fp32 and bf16 variants, we are able to reduce full-step time to 9.39 ms at batch 1 and 45.68 ms at batch 8.

## Global fusion: reducing intermediate computation

With sampling accelerated, we now face a bottleneck in the fragmentation of the forward pass overall, since at low batch sizes, most of the matmul and elementwise operations are faster than the kernel launch, creating significant overhead. This suggests us to fuse sequences where possible, fusing kernels to eliminate reads and writes to DRAM wherever possible.

Specifically, we combine residual updates, LayerNorm, and adaptive modulation into one kernel; fuse rotary operations; and fold bias and GELU into a matrix-multiplication epilogue. We also store relevant weights in bfloat16 once, cache rotary tables, and compute all modulation projections in one matrix multiplication. Each transformer block consequently uses eight main kernel stages instead of 46.

Fusion reduces step time from 9.39 to 4.81 ms at batch 1 and from 45.68 to 38.13 ms at batch 8. Across the complete batch-8 step, GPU operations fall from 573 with the fused sampler to 124 with global fusion.

## CUDA graphs: removing repeated launch overhead

By default, PyTorch sends operations to the GPU one at a time as the Python code runs (known as eager execution). This lets the computation change as needed, but repeats the cost of sending each operation at every denoising step. For highly fused, repetitive sequences (as in our denoising steps), CUDA exposes the option to capture the fixed sequence once and replay it, reducing dispatch overhead without changing the underlying computation. This is known as a CUDA graph.

When we capture our set of fused kernels, graph replay reduces step time further to 4.23 ms at batch 1 and 27.83 ms at batch 8: 8.8× and 9.6× faster than the reference. Host-side launch counts fall from 150 for eager global fusion to eight with graph replay.

Graph capture is not uniformly helpful, however. Applied to the unfused forward pass, it reduces batch-1 step time from 9.39 to 7.30 ms but leaves batch 8 essentially unchanged (45.68 to 45.65 ms), and the unfused graphed step runs out of memory at batch 64 on the 32 GB card. Removing launch overhead is therefore only worth it once fusion has cut the GPU work itself.

{{< figure src="result_ladder.svg" class="post-figure" alt="Step-time reductions through sampler fusion, transformer fusion, and CUDA graphs." caption="Each optimisation removes a different cost. The combined Hugging Face implementation reaches 4.23 ms at batch 1 and 27.83 ms at batch 8." >}}

Global fusion and graph replay together reduce memory usage as well. Relative to the fused-sampler-only path, peak reserved memory falls from 3.49 to 1.79 GB at batch 8 and from 21.23 to 9.31 GB at batch 64, including the final graph's memory pool.

{{< figure src="result_ncu.svg" class="post-figure" alt="Transformer fusion reduces DRAM utilisation and increases compute utilisation." caption="Nsight Compute profiles of one-step graph replay. Both paths already use the fused sampler; the red path additionally fuses the transformer." >}}

Comparing captured steps with and without transformer fusion isolates its effect on the GPU workload. At batch 8 on the RTX PRO 6000, replay time falls from 21.95 to 14.12 ms, DRAM throughput falls from 41.7% to 22.9% of peak, and compute throughput rises from 31.8% to 47.3%. Fusion reduces memory traffic and shifts execution towards the remaining computation, rather than merely dispatching the original operations faster. On the other hand, achieved occupancy drops from 49.2% to 26.4%, so the fused kernels keep fewer warps resident; the step is faster despite this, not because of it.

## vLLM deployment: carrying the gains into the engine

Finally, we port the fused model and sampler into our vLLM fork with CUDA graphs. Throughput improves by 8.3–11.5× over the baseline port, reaching 30.00 samples per second at batch 8 compared with 31.95 in Hugging Face. Most of the speedup therefore survives integration into the serving engine. The vLLM deployment does remain slightly slower than our Hugging Face version (30.00 vs. 31.95 samples per second at batch 8) because of the serving engine's own overhead, and throughput plateaus at roughly 30 samples per second beyond batch 8 for both, so larger batches only add latency.

{{< figure src="result_vllm.svg" class="post-figure" alt="Optimised vLLM throughput closely follows the fused Hugging Face implementation." caption="Eight-step profiling throughput improves by 8.3–11.5× over the baseline vLLM port across the measured batches." >}}

Separate 1,024-step evaluations show similar generative perplexity at close unigram entropies, with no obvious quality collapse. These are single-seed quality checks and in-process speed measurements, not production load tests. The optimised Hugging Face path is in fact slightly worse than the reference (77.10 vs. 75.55 perplexity, at entropies of 5.563 and 5.547), while the optimised vLLM path scores 75.00 at entropy 5.553 against 82.67 at 5.591 for the vLLM baseline. With a single seed, we cannot tell whether either gap is meaningful.

{{< figure src="result_quality.svg" class="post-figure" alt="Generative perplexity and entropy remain similar after optimisation." caption="Separate 1,024-step evaluations at batch 8, all with seed 0. Close entropies and similar perplexities show no obvious quality collapse, rather than statistical equivalence." >}}

## Limitations

There are several limitations to keep in mind when reading these numbers. Firstly, every configuration is run once with seed 0, so we report no run-to-run variation, and the perplexity differences above are within what a different seed could plausibly change. Secondly, the speed numbers come from eight-step runs that do not produce usable text; they measure the cost of a step, not the quality of eight-step generation. Thirdly, the lower-precision kernels are not lossless: compared against the fp64 trajectory with the same noise, 26.5% (fp32) and 53.6% (bf16) of final tokens differ, because rare local sampling flips change the input to every later step. We therefore rely on the quality evaluation rather than token equality to justify them.

Furthermore, all results come from a single 170M-parameter checkpoint with a 50,258-token vocabulary and a 1,024-token canvas, and we do not test whether the speedups hold for larger models, longer canvases, or larger vocabularies (where the vocabulary-sized sampling cost would grow). The roofline points use analytic FLOP and byte estimates rather than measured counters, the Nsight Compute profiles come from a different GPU than the timings, and the vLLM numbers are in-process engine measurements rather than a serving benchmark under request load.

## Goals and changes since the proposal

Our proposal set a 75% goal of a repeatable profiling and roofline harness, a 100% goal of fused kernels for sampling and training that beat the baseline speed–quality frontier without losing quality, and a 125% goal of composing those kernels with caching and few-step sampling and integrating them into vLLM. We reach the 100% goal on the inference side: the fused sampler and forward pass make each step roughly 9× faster with similar measured quality. Of the 125% goals, we complete only the vLLM integration, and for Duo rather than DiffusionGemma.

Over the course of the project, the scope narrowed from the proposal (originally titled "Drift-Aware Caching for Uniform-State Diffusion LMs") to the per-step inference cost of one checkpoint. As a result, we do not implement training kernels, profile multiple checkpoints or fit scaling relations, sweep vocabulary or canvas size, or build any cache.

## Conclusion

We make Duo's denoising step approximately 9× faster through fused sampling, selective precision, transformer fusion, and CUDA graphs. The optimisations carry over to vLLM, improving throughput by 8.3–11.5× over our baseline port without retraining, with similar quality in the measured evaluations. 

The code, raw measurements, and figure scripts are at [itsjackfan/cs2680-diffusion-kernel](https://github.com/itsjackfan/cs2680-diffusion-kernel), with the vLLM integration on the `cs2680` branch of [itsjackfan/vllm](https://github.com/itsjackfan/vllm/tree/cs2680). There is no public demo as no behaviour of the model itself was changed, and we are unable to set up a server to host the models  to present a live demo.

*Sources:* [experiment log](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/EXPERIMENT_LOG.md), [generated measurements](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/figures/tables.md), and [poster](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/poster/poster.pdf), at revision `ee0cf0d`. Figures are web-format copies of the poster assets. [Precision analysis](https://github.com/itsjackfan/cs2680-diffusion-kernel/tree/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/flash-sample/outputs/quant-analysis) and [launch counts](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/poster/kernel_stats.json) accompany the measurements.

*AI assistance:* AI was strictly constrained to implementation and results aggregation. Though it was very helpful in these regards, roofline analyses, fusions decisions, and other systems-level optimisation was purely human-executed. Furthermore, experimental direction and log maintenance was also purely human-led. This was to maintain clarity about the general direction of the project and to ensure all major decisions were robustly justified, lest AI make decisions that are sabotaging or in bad research taste. Though models provided helpful counsel both during the research and presentation phases, the decisions were ultimately primarily human-led, maintaining the clarity and simplicity of both the codebase structure and the results as a whole. Despite stringent constraints at the research phase, however, AI did mislead us in the presentation phase: drafts of this post used figure paths and links that would not render on the course blog, cut the limitations and goals sections that the course requires, and the repository README briefly listed a checkpoint name that did not match the one actually used. We caught these by previewing the post locally, checking it against the project requirements, and checking every stated number and name against the experiment log, run configs, and generated measurement tables. The main cost of AI use was therefore the time spent verifying its drafts rather than any change to the results themselves.