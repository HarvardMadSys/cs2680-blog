---
title: "KV-Edit: Reusing model state across chat edits"
date: 2026-12-08
authors: ["Nathan Ouyang"]
summary: "KV-Edit lets users import, insert, reorder, and delete cached context across chats. I extended AKV’s SGLang backend and built an app to try these operations on Qwen3-4B."
tags: ["kv-cache", "inference", "agents"]
draft: false
toc: true
---

## 1. Problem, question, and gap relative to existing work

One problem I have faced is running into usage limits with ChatGPT. Long context chats are convenient for retaining lots of information about the task, but if the chat's KV is evicted, this triggers an expensive prefill. Splitting into smaller chats is inconvenient because the agent might now have different chats containing different parts of the context. This motivated me to come up with a solution that made it easier to share context across chats without triggering prefill. 

I saw the paper ["Cache Engineering for Agents"](https://arxiv.org/abs/2610.28577), which introduced the idea of compaction via *directly deleting the KV cache of intermediate tokens, then repositioning the suffix using RoPE* rather than deleting text and prefilling the whole thing again. The KV cache then becomes dependent on its edit history, rather than just the visible text. They modify SGLang to allow serving of this edit history-dependent cache, by modifying the radix tree to remember the history of operations performed on a chat. I noticed this idea would allow the editing of the KV cache beyond the simple append-only paradigm. 

So, I thought about what other operations could be useful by leaving the append-only paradigm. Operations other than deletion include *insertion* and *reordering*. Insertion is the solution to the problem described in the first paragraph. If you already prefilled a separate chat with context that you want in your current chat, it is possible to build a system for the user to simply import the KV cache from the separate chat! If only I could do this with ChatGPT, managing my own KV cache, I would save many tokens and be very happy.

I extended [AKV](https://github.com/thu-nics/AKV) with these operations and built an app to use them. Cross-chat import is the feature I find most useful: it lets me bring earlier work into a new conversation without computing its KV again.

## 2. System or experiment design

The system has a serving engine and a local chat app. The engine uses AKV's native SGLang scheduler, radix tree, and GPU cache allocator. It keeps track of each saved version's source tokens and edit history, since the same text can have different KV depending on where it was computed.

To make an edit, the engine allocates new cache pages and copies the selected KV into the requested order. The source chats stay unchanged. When tokens move, their cached keys are inverse-rotated from the old positions and rotated to the new ones using RoPE. Values are copied unchanged.

For inserted text, SGLang computes its KV using the selected left context, then attaches the existing suffix. Importing from another chat only needs copying and repositioning because that text already has KV. The next generated tokens attend to the assembled cache.

In the app, users can import messages, insert text, move or delete messages, and create branches. It shows how many tokens were reused, computed, and repositioned. Users can also compare an edit's preparation time with a full prefill, or save KV locally to restore later. Partial-message deletion is implemented too.

Ordinary coding chats use the Codex app-server harness to work in a local folder. KV editing currently supports text chats; editing tool-call histories is still unfinished.

![KV-Edit poster showing the select, compose, and continue workflow, the serving-engine design, and diagrams of insertion, deletion, and reordering.](kv-edit-poster.webp)

*Figure 1. Project poster.*

## 3. Evaluation: baselines, workload, metrics, and protocol

This is the weakest part of the project. I tested the operations on a small example. With more time, I would evaluate whether they help an agent complete real coding tasks.

The demo uses two prepared chats about a fictional app called Harbor. One explains its authentication flow. The other diagnoses a login redirect failure and includes a long block of irrelevant logs. After prefilling both chats once, I:

1. Import both chats into a new context.
2. Insert a requirement to preserve the original URL path and query string after login, while rejecting external redirects.
3. Delete the irrelevant logs.
4. Ask the model to propose a fix and tests.

After each edit, I compare its preparation time with a fresh prefill of the resulting token sequence. The baseline uses a separate cache namespace and checks that no tokens were reused.

I used Qwen3-4B in BF16 on one 32 GiB RTX PRO 4500 Blackwell GPU. Requests ran one at a time. I measured tokens reused, tokens repositioned, tokens computed, and backend preparation time in milliseconds. Timing includes the cache operations and any new prefill, excluding network transfer and answer generation. Each row below is one sample, with the edit measured before the baseline.

## 4. Results and comparisons, including where we did worse

The December 5 demo run gave these results:

| Edit | Tokens reused | Tokens repositioned | New tokens computed | Full-prefill tokens | Edit time (ms) | Full prefill (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Import both chats | 1,548 | 1,269 | 0 | 1,548 | 6.37 | 115.66 |
| Insert requirement | 1,548 | 1,508 | 40 | 1,588 | 27.12 | 116.18 |
| Delete noisy logs | 498 | 112 | 0 | 498 | 5.81 | 37.88 |

Import was about 18.2× faster, insertion 4.3×, and deletion 6.5× in this run. Only the 40-token insertion needed new prefill. Deleting the logs removed 1,090 tokens, leaving 498 for the final question.

The final answer covered the redirect fix, preserving the path and query string, rejecting external URLs, and adding tests. It got some filenames wrong. An earlier attempt also ran out of output tokens and stopped halfway through its answer. In another test using the reference backend, the model omitted an inserted fact about a color.

Separate GPU checks confirmed that source caches stayed unchanged, values were copied exactly, and repositioned keys matched an independent RoPE calculation. Saving and restoring a 59-token cache also preserved its K/V exactly and required no prefill.

All three preparation comparisons favored KV editing. I have not yet compared answer quality systematically against fresh prefill. The full demo requests took about 2.7–3.1 seconds through the API and tunnel, so network and request overhead were much larger than the preparation times above.

The [recorded demo results](demo-evidence.json) include the timings, token counts, and model answer.

## 5. Limitations, failure modes, and threats to validity

The key limitation is the dependence of token representations on the history of edits, not just the visible text. For deletion this can be a strength - one experiment I ran was giving the sentence "There was a furry feline creature" and after deleting "furry feline", the model knew "creature" was a cat. 

If we perform insertion from a very long context chat A into chat B, then if the KV cache of all chats are evicted, reconstructing the exact KV of chat B that we were using might require a long prefill for chat A to reconstruct history as well. Instead you could prefill using the visible text only, but that would be a different representation, and subtler information in the KV previously present from attention may be lost.  

This limitation requires the user to understand the mechanism of the KV editing operations and work with it.

Repositioning also leaves earlier attention contributions intact: an old suffix does not get recomputed to account for newly inserted text. A fresh prefill of the same transcript can therefore produce different answers.

Local snapshots help with recovery, but storing them is expensive. Qwen3-4B BF16 KV takes roughly 144 KiB per token before archive overhead. Reused tokens also continue to occupy GPU memory and participate in attention.

The evaluation covers one small scenario and one model. Repeated measurements and real coding tasks would give a better picture of the benefit, especially when imported states carry distracting or conflicting information. The current serving setup also handles edits one at a time on a single GPU.

## 6. Proposal goals reached (75%, 100%, or 125%) and changes since the proposal

I changed my project completely from the proposal. I would have liked to do more rigorous evaluation, but I built the core system and app so I would say I accomplished what I set out to do after I set my mind on this direction.

The system supports the core operations I wanted, along with local KV snapshots and the demo. I would do evaluation on real agent tasks if I had more time.

## 7. Public demo and repository links

- [App and guided demo](https://github.com/realGrape1/kv-edit-app)
- [Modified AKV/SGLang serving engine](https://github.com/realGrape1/kv-edit-engine)
- [Demo source and walkthrough](https://github.com/realGrape1/kv-edit-app#run-the-guided-demo)

The app runs locally at `localhost:3000`, and the guided demo at `localhost:3001`. Both need a running GPU backend for inference. Setup instructions and recorded demo results are in the repos.

Built on [AKV](https://github.com/thu-nics/AKV) and the [Codex app-server](https://github.com/openai/codex).

## 8. AI delegation, my contributions, help, mistakes, detection, and cost

AI assisted in creating the app and demo under my direction. AI assisted me in coding the serving engine.  
