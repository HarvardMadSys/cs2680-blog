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

We measure step time on a 32 GB RTX PRO 4500 Blackwell using eight-step profiling runs, and inspect hardware counters separately on an RTX PRO 6000 with locked clocks. 

## Fused sampling: removing the largest intermediate tensors

When we first begin profiling, we note immediately that sampling consumes approximately 86% of the 265.86 ms reference step at batch size 8. It is thus immediately apparent that this is where we should start; further examination of the posterior step math itself also shows us that the model materialises multiple full-vocabulary probabilities, posterior values, and sampling scores into DRAM to be read by the next operation.

{{< figure src="method_breakdown.svg" class="post-figure" alt="Sampling accounts for most reference step time and shrinks substantially after fusion." caption="Per-region profiling at batch 8 identifies sampling as the first optimisation target." >}}

As such, on a roofline plot, the reference sampler sits far below the memory roof, at approximately 0.04 trillion floating-point operations per second. The large intermediate tensors motivate reducing memory traffic first.

An immediate fix we can make is to tile the calculation and retain intermediate statistics inside the kernel instead of materialising full distributions, in a similar manner to FlashAttention's original implementation. For us specifically, we choose to run a first pass over the logits to compute an online logsumexp using a running maximum and rescaled exponential sum (the same flavour of trick FlashAttention uses for their online softmax), then to run a second pass to reconstruct probabilities, evaluate the posterior, and make a categorical draw. In this vein, we drastically reduce the amount of memory traffic already and improve efficiency overall.

{{< figure src="method_roofline.svg" class="post-figure" alt="Roofline comparison of the reference sampler and fused operations." caption="Analytic arithmetic intensity against measured throughput. The hardware roof uses dense bfloat16 compute throughput, not the double-precision ceiling." >}}

By eliminating the memory pressure, we would expect the latency to decrease dramatically. However, the fused sampler reaches only 2.4% DRAM throughput compared to nearly 80% compute throughput, suggesting the kernel is now compute-bound. This is because the kernel is written in fp64 to minimise the possibility of rounding errors at fine-grained noise schedule increments. After carefully tuning the rounding methodology across fp32 and bf16 variants, we are able to reduce full-step time to 9.39 ms at batch 1 and 45.68 ms at batch 8.

## Global fusion: reducing intermediate computation

With sampling accelerated, we now face a bottleneck in the fragmentation of the forward pass overall, since at low batch sizes, most of the matmul and elementwise operations are faster than the kernel launch, creating significant overhead. This suggests us to fuse sequences where possible, fusing kernels to eliminate reads and writes to DRAM wherever possible.

Specifically, we combine residual updates, LayerNorm, and adaptive modulation into one kernel; fuse rotary operations; and fold bias and GELU into a matrix-multiplication epilogue. We also store relevant weights in bfloat16 once, cache rotary tables, and compute all modulation projections in one matrix multiplication. Each transformer block consequently uses eight main kernel stages instead of 46.

Fusion reduces step time from 9.39 to 4.81 ms at batch 1 and from 45.68 to 38.13 ms at batch 8. Across the complete batch-8 step, GPU operations fall from 573 with the fused sampler to 124 with global fusion.

## CUDA graphs: removing repeated launch overhead

By default, PyTorch sends operations to the GPU one at a time as the Python code runs (known as eager execution). This lets the computation change as needed, but repeats the cost of sending each operation at every denoising step. For highly fused, repetitive sequences (as in our denoising steps), CUDA exposes the option to capture the fixed sequence once and replay it, reducing dispatch overhead without changing the underlying computation. This is known as a CUDA graph.

When we capture our set of fused kernels, graph replay reduces step time further to 4.23 ms at batch 1 and 27.83 ms at batch 8: 8.8× and 9.6× faster than the reference. Host-side launch counts fall from 150 for eager global fusion to eight with graph replay.

{{< figure src="result_ladder.svg" class="post-figure" alt="Step-time reductions through sampler fusion, transformer fusion, and CUDA graphs." caption="Each optimisation removes a different cost. The combined Hugging Face implementation reaches 4.23 ms at batch 1 and 27.83 ms at batch 8." >}}

Global fusion and graph replay together reduce memory usage as well. Relative to the fused-sampler-only path, peak reserved memory falls from 3.49 to 1.79 GB at batch 8 and from 21.23 to 9.31 GB at batch 64, including the final graph's memory pool.

{{< figure src="result_ncu.svg" class="post-figure" alt="Transformer fusion reduces DRAM utilisation and increases compute utilisation." caption="Nsight Compute profiles of one-step graph replay. Both paths already use the fused sampler; the red path additionally fuses the transformer." >}}

Comparing captured steps with and without transformer fusion isolates its effect on the GPU workload. At batch 8 on the RTX PRO 6000, replay time falls from 21.95 to 14.12 ms, DRAM throughput falls from 41.7% to 22.9% of peak, and compute throughput rises from 31.8% to 47.3%. Fusion reduces memory traffic and shifts execution towards the remaining computation, rather than merely dispatching the original operations faster.

## vLLM deployment: carrying the gains into the engine

Finally, we port the fused model and sampler into our vLLM fork with CUDA graphs. Throughput improves by 8.3–11.5× over the baseline port, reaching 30.00 samples per second at batch 8 compared with 31.95 in Hugging Face. Most of the speedup therefore survives integration into the serving engine.

{{< figure src="result_vllm.svg" class="post-figure" alt="Optimised vLLM throughput closely follows the fused Hugging Face implementation." caption="Eight-step profiling throughput improves by 8.3–11.5× over the baseline vLLM port across the measured batches." >}}

Separate 1,024-step evaluations show similar generative perplexity at close unigram entropies, with no obvious quality collapse. These are single-seed quality checks and in-process speed measurements, not production load tests.

{{< figure src="result_quality.svg" class="post-figure" alt="Generative perplexity and entropy remain similar after optimisation." caption="Separate 1,024-step evaluations at batch 8, all with seed 0. Close entropies and similar perplexities show no obvious quality collapse, rather than statistical equivalence." >}}

We make Duo's denoising step approximately 9× faster through fused sampling, selective precision, transformer fusion, and CUDA graphs. The optimisations carry over to vLLM, improving throughput by 8.3–11.5× over our baseline port without retraining, with similar quality in the measured evaluations. 

*Sources:* [experiment log](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/EXPERIMENT_LOG.md), [generated measurements](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/figures/tables.md), and [poster](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/poster/poster.pdf), at revision `ee0cf0d`. Figures are web-format copies of the poster assets. [Precision analysis](https://github.com/itsjackfan/cs2680-diffusion-kernel/tree/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/flash-sample/outputs/quant-analysis) and [launch counts](https://github.com/itsjackfan/cs2680-diffusion-kernel/blob/ee0cf0d397894d543f2a47b8be1dcf671069179b/results/poster/kernel_stats.json) accompany the measurements.

*AI assistance:* An OpenAI assistant running in Pi helped revise and edit the grammar of this post, convert the poster figures to SVG, and check the publication files and links. The measurements come from the recorded experiments linked above.
