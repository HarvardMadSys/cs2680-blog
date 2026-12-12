---
title: "Ericgong"
date: 2026-12-07
draft: false
---

# Optimizing Multi-Model Engine and Harness Strategies for Resource Constrained Environments

Eric Gong

## Problem and design

Consider a request that starts with a spoken code repair summary and ends with a translated report. The agent has to transcribe the summary, find the relevant code and functions, and use the retrieved information to generate the report. A SOTA model may be able to handle these tasks with relative ease, but smaller models that fit on local hardware may struggle to complete the task. To compensate for this difference, the local hardware can utilize multiple different models, each fine-tuned to a specific part of the task. However, while different models can handle each steps, their weights need to be swapped out: reloading a model each time a task changes can make this approach slow.

Current open-source libraries already enable these capablities, albeit with high latency: we use LangGraph as the workflow baseline and Ollama as the local serving baseline. In those configurations, task orchestration and model loading were separate. I built the Custom Multimodel Agent so the scheduler could use information about which weights were already on the GPU and tell the engine which weights to load next.

The harness breaks requests into dependent tasks and groups ready work across requests by model. While one model runs, the engine can read the next model’s weights into host memory. Once active calls finish, it transfers those weights to the GPU and admits waiting tasks together. Four-bit Qwen3.8-27B handles general, vision, and reasoning tasks. DaisyRose-27B handles code and Hy-MT3-7B handles translation. Smaller speech and retrieval models stay loaded. The engine can decode up to eight sequences concurrently and uses speculative decoding for supported text calls, proposing several tokens before verifying them.

## Evaluation

Each local configuration ran on one RTX PRO 4500 Blackwell GPU with 32 GB of VRAM. The six seeded batch suites included office tasks and chained requests spanning speech, retrieval, translation, and code. They contained 105 requests and 438 answer fields. Each suite was submitted at once. Batch time sums the six suite completion times, and accuracy is the share of fields that pass checks such as numeric references or hidden code tests. A separate 38-request test staggered arrivals with a mean gap of two minutes and measured time from arrival to completion, including queueing.

Ollama used the same harness and model weights. Hosted and local LangGraph transcript baselines received cached speech transcripts. An added single-model control retained the custom harness and resident speech and retrieval models but used one six-bit Qwen3.8-27B for all main tasks. Batch results average two to four complete repetitions. Paired 95% confidence intervals use 5,000 request resamples, without a multiple-comparison adjustment.

## Results

| Configuration | Batch time (min) | Answer accuracy |
|---|---:|---:|
| **Custom Multimodel Agent** | **76.6** | **93.2%** |
| Custom harness + Ollama | 214.4 | 91.0% |
| Custom harness + hosted APIs | 13.4 | 97.1% |
| LangGraph + hosted APIs | 20.9 | 94.1% |
| LangGraph + six-bit Qwen | 130.0 | 90.1% |
| Custom harness + six-bit Qwen + speech and retrieval | 204.9 | 92.4% |

![Median request latency was 4.2 minutes for the custom agent, 40.4 for Ollama, and 1.0 for hosted APIs.](request_latency.svg)

*Figure 1. Median arrival-to-completion latency in minutes, averaged across repetitions of the staggered-arrival test.*

The custom agent completed batches 2.8× as fast as Ollama. With the same speech and retrieval models, the six-bit control was slower but close in accuracy. The paired gain for the custom agent was 0.9 percentage points (95% CI -0.9 to +2.5). Hosted APIs with the same harness were both faster and more accurate. On a separate 40-request vision suite, the custom agent scored 83.8% versus 95.3% for that hosted configuration.

An eight-request diagnostic test on the earlier engine showed where the time went. Disabling concurrent decoding roughly tripled runtime while keeping four switches. Processing requests one at a time in arrival order increased the switch count to 58 and added about 6% to the single-sequence runtime.

## Limitations and proposal goals

The workloads were synthetic, several tasks favored specialist capabilities, and the staggered-arrival suite informed development. Request chains can amplify a single transcription error, and the cached transcripts pass those errors to the baselines. The local LangGraph baseline also hit its context limit on two requests. Few repetitions, one GPU type, and a shared API gateway limit how broadly the timings apply.

I reached **75% and 100%** by evaluating all five proposed configurations, beating Ollama on speed, and obtaining accuracy comparable to the LangGraph baselines. I partly reached **125%**. Accuracy was within one point of LangGraph with hosted APIs, while batches took 3.7× as long. I used six-bit Qwen instead of the proposed Cosmos baseline and added seeded test generators, a staggered-arrival test, and the single-model control to test whether switching added value beyond speech and retrieval.

[Project repository](https://github.com/ericgong2005/MultiModelAgent)

## AI Usage

AI was used to automate the iterative implementation and improvement of the custom model, to create the baselines, and to generate synthetic data by which to evaluate the baselines and the custom model. AI was also used to analyze, summarize, and report the results to support this blog post and the poster. AI was also used to generate the various figures used in the poster and the figure used in this blog post.