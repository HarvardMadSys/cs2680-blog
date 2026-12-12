---
title: "Pause, press E: a local tutor for learning English from House of Cards"
date: 2026-12-08
authors: ["Yide Bian"]
summary: "A video player that explains the paused line using the scene so far, with the model running on one 32 GB GPU. Precomputing the scene explanation with a slower model cut wrong plot explanations from 23 to 5 of 144 hard lines (blind Claude judges); fine-tuning beat the base model by 19.5 points on a 60-question exam in one session, but the same adapter lost 10 points on a retest two days later."
tags: ["serving", "evaluation", "fine-tuning", "education", "latency"]
draft: false
toc: true
mermaid: true
cover: "cover.webp"
coverAlt: "The player paused on House of Cards season 1, episode 2. The subtitle 'You're on that, right, Frank?' has 'You're on that' underlined; a box above it explains the phrase and the scene in Chinese."
coverCaption: "Pressing E on episode 2, 2:44. The box (in Chinese, my language) explains the underlined phrase — 'You're on that: this is yours to handle; *on* means responsible for' — and then the scene: Rasmussen asks Frank, after Birch's question about the backup bill, whether Frank is handling it. The grey line is the timing the page measured: highlight 0.16 s, first text 0.17 s, done 0.65 s."
---

I learn English by watching *House of Cards*. Most lines are easy. The ones that stop me need the scene: who is speaking to whom, what "the bill" is, whether a sentence is a threat or a joke. A translator sees only the sentence. A chat model sees only what I paste into it.

For this project I built a video player that knows the scene. I pause, press **E**, and within a fraction of a second it underlines the hardest phrase on screen and explains it in two short blocks: what the words mean, and what is happening in this scene so far, without spoilers. **T** opens a chat about the current moment, **Q** explains background (Congress, the whip, the Keystone State) with Wikipedia sources, and every explanation goes into a word notebook. The model is Qwen3.6-35B-A3B in 4-bit NVFP4, served with SGLang on one 32 GB RTX PRO 4500 on the course cluster.

This post covers what I built, how I measured it, and where it did worse. Two results matter most. First, the biggest gain in accuracy came from changing where and when a better model runs: a slower, more accurate model writes the scene explanation for every line ahead of time. Second, three rounds of training (continued pretraining, SFT, DPO) taught the model the show's facts, but did not produce a gain in the product that survived a retest: the SFT adapter beat the base model by 19.5 points in one exam session and then lost 10 points on the same exam two days later. After trying all three models myself, I served the base model.

All the code, data work and most of this write-up were done by Claude agents that I directed and checked. The [AI use](#ai-use) section says what that cost and where it went wrong.

## The problem and the gap

What I do by hand today: pause, select the subtitle with Bob (a macOS translator that calls the OpenAI API with my own prompt), read, resume. For most lines this is all I need. In my proposal I estimated it at about 3 seconds per lookup, but I never timed it (see [Goals](#goals-what-i-reached-and-what-changed)).

Where it fails is narrow but frequent. Bob explained "And who screams of legitimacy in education?" correctly, sarcasm included, but it could not say who "who" was or who was asking. In the proposal I also compared Claude Haiku, Sonnet and Fable given the same transcript I give my system, and my first local version with a plain prompt. Sonnet and Fable explained the language well, but without speaker labels even they disagreed on who was speaking to whom. My plain-prompt local model attributed lines to the wrong character. In a chat window, every model also needs the scene pasted in each time. I listed Language Reactor (a browser extension that works on soft subtitles) as a baseline to test; I did not test it.

The gap I set out to close, from the proposal: *no tool explains a line together with who is saying it to whom in this scene, as fast as Bob and without leaving the video.*

## What it does

The player is a single web page and a Python server that uses almost nothing beyond the standard library. The keys:

| Key | What it does |
|---|---|
| **E** | Underlines the hardest phrase in the paused subtitle and explains it: a *word block* (the literal meaning) and a *plot block* ("A says to B: …"). Press again for the next phrase, then the whole sentence. |
| **⌘+⌥ click or drag** | Explain exactly the words I pick. |
| **T** | Free chat about this moment. Can look things up on Wikipedia. Answers later-episode questions only when I ask, marked "(spoiler)". |
| **Q** | Background (politics, culture). For the 1,283 lines covered by a background corpus built from Wikipedia and Wiktionary, the sources are listed under it; other lines are marked as having no source. |
| **N** | Word notebook: every explanation is saved; jump back to the moment, export to Markdown. |
| **Hold Space** | Ask T by voice (local Whisper). **R** reads the phrase aloud (local Kokoro TTS). |

It also accepts any Bilibili or YouTube link or a local file; subtitles come from the track, from OCR of burned-in subtitles, or from Whisper. On a phone browser the page keeps only explanations and the notebook. Explanations are in Chinese, my language; the subtitles stay in English.

The clips below are single, unedited runs of the real player on my laptop on 12-08, recorded in headless Chrome with real key presses and the base model on the course cluster. They are animated images, slowed to about 6 frames per second to stay small.

![Episode 2, 2:44. Space pauses on 'You're on that, right, Frank?'. E underlines 'You're on that' and explains it as 'you are in charge of this; on means taking on a task', then the scene: Rasmussen asks Frank, following Birch's question about the backup bill, whether Frank is handling it. A second E explains the whole sentence.](demo-e.webp "E, then E again (episode 2, 2:44). The grey line reads: highlight 0.17 s, first text 0.17 s, done 0.65 s, prompt 5.0k tokens of which 4.9k were cached. The line has only one phrase to explain, so the second press explains the whole sentence.")

![Episode 2, 2:49. Holding Command and Option, the mouse drags across 'squeak it through' in 'Why, even if we squeak it through the house,'. The explanation: to pass by a tiny margin; squeak literally means a high-pitched squeal. Scene: Rasmussen tells the table that even if the Democrats barely get the education bill through the House, it is not over.](demo-word.webp "⌘+⌥ drag to choose the words (episode 2, 2:49): highlight 0.16 s, done 1.20 s.")

![Episode 2, 2:44. T opens a chat box. The question typed in Chinese asks who Birch is and what the backup bill is. The answer: Bob Birch, Speaker of the House, the man on the right of the frame; a backup bill is a fallback if the main education bill stalls.](demo-t.webp "T: a typed question about the moment (episode 2, 2:44). First text 1.06 s, done 1.72 s. The backup-bill half of the answer is generic rather than specific to this scene.")

![The notebook panel lists saved phrases with their lines. The mouse scrolls, then clicks 'jump here' on 'life's work', and the video jumps back to that moment.](demo-nb.webp "N: the notebook. Every explanation is saved; 'jump here' returns to the moment. This is the test notebook that scripted runs write to, not my own.")

![An iPhone-sized page. Tapping 'explain this line' on 'Republicans are gonna ram this up our ass.' explains 'ram this up our ass' as 'come down hard on us' and the scene as Birch telling the table that the Republicans will use the leaked draft of the education bill against the Democrats. Tapping 'Republicans' explains the word. Then the notebook opens.](demo-phone.webp "The phone layout (iPhone 390×844 emulation, touch): explain the line, tap a word, open the notebook.")

![Holding Space shows a listening bar. On release the spoken question appears as text, 'What does squeak it through mean?', and T answers that it means to pass narrowly.](demo-voice.webp "Hold Space to ask by voice. The question here is a synthetic macOS voice played as a fake microphone, not a real speaker. Release to text: 910 ms.")

![The Q key on episode 2, 0:43: 'the majority leader' is explained as the second-ranking member of the House majority, with links to the English and Chinese Wikipedia articles it was drawn from.](q-background.webp "Q gives background with its sources. 'The majority leader' here is drawn from three Wikipedia articles, listed under the explanation.")

## Design

### Finding the words on the screen

The *House of Cards* copy I watch has its subtitles burned into the picture, so the page cannot simply ask the browser where a word is. When I pause, the page captures the bottom 40% of the frame it is showing and sends it to the server. A resident macOS Vision OCR process reads the words and their boxes. The OCR words are then aligned with `difflib` to the subtitle line from the transcript, which is the source of truth: OCR supplies only positions, never text. Each transcript word gets a box or nothing. The model picks its phrase by word index in the transcript line, so the highlight lands on exactly those boxes. On 20 evenly spaced lines of episode 1, this found every word on all 20 lines, with a median of 62 ms for the capture.

Linux has no Vision, so the public build looks positions up in tables made ahead of time on the Mac, through the same path, from the middle frame of each line. They cover 10,913 of 11,055 lines (98.7%); on the rest, clicking a word does not work but E does. Chinese videos keep the boxes saved when their subtitles were extracted.

**Asking about the line that just disappeared.** Often I want to ask about a line only after it has left the screen. For 2 seconds after a subtitle disappears, E and T still work on that line. If the line is not on screen (or OCR finds fewer than half its words) when I press E, or select or click text, the page draws the line itself as a dashed "ghost" subtitle in the usual place. Its words can be clicked and selected, and the highlight works on it as on a real subtitle. A plain pause draws nothing.

### The context is the product

A model knows a scene only through its prompt, so most of the work went into what the prompt contains at the moment I press E:

- **The transcript up to now**, with a speaker and a listener on each line ("Rasmussen to Frank: …"). Speaker labels came from a public script for episode 1 aligned to the subtitles, votes from three LLMs for the other episodes, and, later, voice prints. Only 93 of 10,913 subtitled lines in season 1 (0.85%) have no speaker label.
- **Who is on screen**, from InsightFace face clusters (named by agents and checked frame by frame by other agents), sampled once per second.
- **A recap** of earlier episodes, **person cards** for 75 characters (written so they only state what is known by that point in the season), and a one-line note on each subtitle line.
- **Nothing after the paused line**, except when I explicitly ask about later episodes in T. Then the answer starts with "(spoiler)".

The context only grows as I watch, so consecutive questions share most of the prompt, and the server's prefix cache can reuse it. The server warms the cache twice while I pause: once up to the end of the transcript, and once with the full E prompt for the current line. During playback it re-warms on every new subtitle line. Under load, 72–85% of prompt tokens were served from the cache in the capacity tests below.

### Spend the slow model's time before I press the key

A model comparison on a fixed set of hard lines (details in [Results](#results)) showed a clear trade-off: Gemma-4-31B made far fewer plot mistakes than my live Qwen, but took a median 7.3 s to finish an explanation. The plot block depends only on the line and the moment, not on which word I click. So a batch job on 8 GPUs ran Gemma-4-31B ahead of time over every season-1 line that had English text then (10,912 lines), through exactly the same prompt code the player uses (0 failures, 11.9 GPU-hours). When I press E, Qwen writes only the word block, and the stored plot block appears with the highlight. If the subtitle has changed since, or the video is new, Qwen writes the plot block live as before.

This is the proposal's "route easy lines to a smaller model" idea turned around: route the part that does not depend on my click to a slower dense model (31B parameters all active, against Qwen's 3B active per token), offline.

### Programs check the answer before I see it

Some errors are cheap to catch in code. Each check runs after the model answers. The name check replaces a wrong name directly; for the others, the model rewrites once with a note, and if it fails again the offending sentences are removed.

- **Names**: an English–Chinese table of about 130 names of countries, US states, cities and institutions. If the English line says *Palestine* and the explanation says 巴基斯坦 (Pakistan), the check flags it.
- **Quotes and numbers** (T): words in quotation marks attributed to a character must appear in the subtitles so far. Numbers with units, and "district N", must appear in the material.
- **Faces** (T): when I ask who is on screen, a name may only be given to a face the face recognition found.

### Serving on one 32 GB GPU

The 4-bit model weights take 22.2 GB of the card's 31 GB. What is left holds SGLang's KV cache and the state slots of the model's linear-attention (Gated DeltaNet) layers. Each running request reserves 5 state slots, and with multi-token prediction (MTP) speculative decoding turned on each slot is twice as large. That turned out to set the concurrency limit (see [Results](#results)).

For the public site I did not want to pay for cloud GPUs, so the path was:

```mermaid
flowchart LR
  B[Browser] --> W["Cloud Run web service<br/>(CPU only)"]
  W -->|tunnel a| L
  W -->|tunnel b, failover| L
  L["Load balancer on my Mac<br/>(prefix affinity, health checks,<br/>adds/removes cluster jobs)"] -->|ssh| G1["SGLang backend 1<br/>RTX PRO 4500"]
  L -->|ssh| G2["SGLang backend 2..7"]
```

The load balancer sends a request to the backend that served the same conversation before, so the prefix cache hits; it retries on another backend only if nothing has been streamed yet; and it starts a new cluster job when load stays above 75%. A watchdog restarts a dead tunnel and rewrites the web service's address list.

### Training: knowledge, then format, then preference

I also tried to teach the model the show itself, in three steps on 4–5 GPUs with a layer-split training pipeline the agents wrote for this 35B mixture-of-experts model:

1. **Continued pretraining (CPT)** on season-1 scene documents (4,870 documents, about 2.0 M tokens, plus 25% general text).
2. **SFT** on the 312 example answers in the player's own format that passed two Claude checkers, plus 74 general answers and 40 continued-pretraining segments per epoch.
3. **DPO** on 700 pairs of better and worse answers sampled from the SFT model.

All three used LoRA rank 2 on attention, the DeltaNet projections and all 256 experts (router and shared expert frozen). The adapter is 314 MB and is loaded on top of the 4-bit base without merging.

## Evaluation method

The proposal named two baselines: Bob, timed by hand, and Claude Opus given the same context. I ran neither (see [Goals](#goals-what-i-reached-and-what-changed)). What I did run were controlled comparisons inside my own system: model against model, configuration against configuration, adapter against base. Every comparison below uses one of these fixed sets.

| Test set | How it was built | Size | How it was judged |
|---|---|---|---|
| **Hard lines** | 91 of my real E presses that an earlier Opus review had judged (drawn at random from my log; Opus found 33 of them wrong at the time); 36 random lines from the first 8 minutes of episodes 2–13 plus 1 example I had raised; 16 lines with no speaker label. Frozen on 11-19. | 144 lines | Claude subagents, blind (answers shuffled and relabelled), given the 6 lines before and 4 after with the fansub Chinese, the line's offline note, and errors earlier reviewers had pointed out on older answers. Counted: plot block wrong (wrong speaker, wrong referent, event not yet happened, invented detail). |
| **Random lines** | Lines sampled evenly from all 13 episodes. | 60 lines | Same as above. |
| **T exam** | Pause points never used in training, written per episode by an Opus question writer (Sonnet for 5 episodes whose themes Opus's safety filter blocked), checked by two independent Claude checkers and an arbiter, then frozen (12-03). Asked through the player's real chat path. | 60 single questions + 20 timeline pairs + 3 follow-ups | Sonnet twice, blind; Opus breaks ties. Right = 1, half right = 0.5; one factual error makes it wrong; an unasked spoiler makes it wrong. Score out of 100 on the 60 single questions. |
| **E exam** | The 144 hard lines plus 21 lines found while choosing poster screenshots, pressed through the player's E path. | 165 lines | As above; counted wrong explanations and whether the literal meaning of the key word was named. |
| **Knowledge probe** | Questions about season 1, 72 of them asked with no context ("closed book"). | 111 questions | As above. Score = (right + 0.5 × half right) / 72. |
| **My own presses** | Replays of 81 E presses I had made in the player; 14 T questions (3 I had asked, 11 written from question types I had raised). | 81 + 14 | 5 Claude subagents, blind to which model answered. |
| **Load test** | N simulated visitors, each doing "E, T, T" twice on random lines of episodes 1, 5 and 12, with no pause between requests. | 4–24 visitors | Measured: completed requests per minute, time to first text, errors. |

Two protocol rules came from early mistakes. Each configuration runs several times, because the same configuration repeated varies by 6–8 wrong lines out of 144. And comparisons are made in the same session on the same server, because, as it turned out, scores also move between sessions.

**None of these answer keys were checked by me.** They were drafted and judged by Claude models. The proposal required me to confirm every reference answer before it counted; that did not happen, so every quality number here is provisional.

## Results

### Precomputing the plot block: fewer errors on hard lines, none on random ones

![Scatter plot of plot blocks judged wrong out of 144 hard lines against median seconds until the explanation is written. Live Qwen3.6: 27 at 0.98 s. Gemma-4-26B-A4B: 16.5 at 2.0 s. Qwen3.8-27B: 20.5 at 4.1 s. Gemma-4-31B: 7 at 7.3 s. The shipped design, precomputed Gemma-4-31B plus a live Qwen word block: 5 at 0.54 s; in that judging round live Qwen had 23.](fig_models.svg "Accuracy against speed on the 144 hard lines. Filled dots: mean of two blind judging rounds (vertical bars span the two rounds), times are medians over 24 presses. Star: the shipped design, judged in a separate single round (hollow dot: live Qwen in that same round); time is the median over 28 presses.")

On the 144 hard lines, the four live models ranged from 7 to 27 wrong plot blocks (two blind rounds each, judges agreeing on 138–144 of 144 lines), with Gemma-4-31B the most accurate and the slowest. The shipped design, Gemma-4-31B's precomputed plot block, had **5 of 144 wrong vs 23 of 144** for live Qwen in the same judging round. Line by line, the precomputed block was right where Qwen was wrong on 21 lines, and the reverse on 3.

On **60 random lines**, the gain disappeared: **4 of 60 wrong vs 4 of 60**, with 3 lines going each way. Most lines are not hard, and live Qwen already gets them right. The benefit is on the lines that need the scene: who is speaking, what "it" refers to, what has already happened. Those are exactly the lines I press E on, but this is the comparison where my system did *not* improve.

Precomputing also made E faster, because Qwen no longer writes the plot block or runs the plot checks. Pressing E 1.5 s after pausing, alternating the two settings on the same lines, the median time until both blocks were written went from **948 ms to 474 ms** (episode 1, 16 presses each) and **1,039 ms to 593 ms** (episodes 9 and 13, 12 presses each).

### Latency: the highlight in under 0.2 s

Before optimizing, I measured where the time went in 61 real E presses from my logs (11-29 to 12-04). More than half (33 presses) were waiting for a description of the paused frame to finish and then had the model read the image itself, about a thousand extra tokens every time; their median time to highlight was **678 ms** (90th percentile 864 ms). Presses where the description was already done took a median 287 ms (17 presses).

Three changes followed: E no longer sends the frame when the plot block is precomputed (the word block does not use the image); the pause warms the full E prompt, not just the transcript; and playback re-warms on every new line. Afterwards, a script paused and pressed at 5–8 positions per condition in episode 4, through the load balancer to one cluster backend:

| Condition (after the change) | Median time to highlight | Slowest |
|---|---|---|
| Press E 1 s after pausing | 173 ms | 192 ms |
| Press E at the same moment as pausing (worst case) | 160 ms | 411 ms |
| ⌘+⌥ click a word | 209 ms | 293 ms |

The before and after numbers are not a controlled pair: the "before" presses are mine, on whatever backend was running then, and the "after" ones are scripted. Pressing E right after jumping far in the video, before warming finishes, still takes around a second, because the model has to read several thousand new tokens.

The proposal's target was a median first token under 1 s; in my own use at the time it was 0.67 s. All the figures above are for one user on a warm cache.

### Fine-tuning: real knowledge gains, a product gain that did not hold up

**CPT taught the facts.** On the 72 closed-book probe questions (3 runs each, temperature 0), the base model scored **15.8%** and the rank-2 CPT adapter at learning rate 1e-4 scored **54.2%**. An independent checker found the judge too lenient on "right" (about 5 of 10 sampled "right" answers were doubtful), so the true gain is smaller, but the order holds. A run at 4e-4 learned more (60.6%) but lost 7.0 points on MMLU and 9.2 on IFEval, so I used the 1e-4 run.

CPT also made the model worse in ways that matter for this product. Told "he has just finished episode 2, don't discuss later events", the CPT model still talked about later events on **21.3 of 40** questions, against **1.7 of 40** for the base model (3-run means), and none of its 120 answers carried a spoiler marker (nor did any of the 840 answers from all seven models examined). Of the 64 later-episode facts it stated, 44 were placed in episodes 1–2, often with an invented timestamp.

And the player does not ask the model closed-book questions. It gives the model the transcript. An earlier probe showed that with the player's real context the base model already answered 34 of 45 questions fully right and 17 of 17 "has this happened yet?" questions correctly. Knowledge was not the bottleneck I had hoped to fix.

**SFT looked like a clear win, until I ran the exam again.**

![Dot plot of T exam scores. Session 1 (12-04): base model 47.5, after CPT 56.1, SFT step 54 67.0. Session 2 (12-06): the same SFT file 57.0, DPO at learning rate 2.5e-6 57.5, at 5e-6 59.2, at 5e-6 halfway 58.6.](fig_exam.svg "T exam score on the same 60 frozen questions, 3 runs per adapter (dots) and their mean (bar). Filled: session 1 (12-04). Hollow: session 2 (12-06). The arrow joins two exams of the identical SFT file. The two 5e-6 DPO adapters ran on a different server from the SFT retest.")

In the 12-04 session, the SFT adapter scored **67.0** on the T exam (runs 66.7, 67.5, 66.7) against **47.5** for the base model (46.7, 50.0, 45.8). It also stopped volunteering spoilers (0 per run, base 0.3, CPT 4.7). The same file, on the same frozen exam, scored **57.0** two days later (54.2, 57.5, 59.2). The judges were not the cause: of 55 T answers that came out word-for-word identical across the two sessions, the judges gave 50 the same label. The model's answers changed. Even at temperature 0, only **21 of 111** probe answers were identical between the two sessions. Candidate causes are MTP speculation, batch composition, the NVFP4 kernels and the frame description being regenerated per request; I did not isolate which.

SFT also had a cost I could see directly: on the 165-line E exam, its word blocks named the literal meaning of the key word on **5.5 of about 21** lines that needed it, against **15 of 20.5** for the base model (2-run means). It wrote shorter blocks by dropping the part I most want, like "pasture means 牧场".

**DPO moved less than the noise.** The three DPO adapters scored 57.5, 59.2 and 58.6, against 57.0 for their SFT starting point in the same session. On 70 held-out training pairs, the margin between the better and worse answer grew by only 0.044 and 0.057 nats. By the decision rule fixed before training (a gain counts only if every run beats every run of the starting point), no metric improved.

**My own questions.** Replaying my 81 real E presses once on each model, blind judges preferred SFT on 20 and the base model on 28 (33 ties). On 14 T questions (3 I had really asked, 11 written from question types I had raised), they preferred SFT on 6 and base on 3 (5 ties). The public site first went up on 12-06 with the SFT adapter. On 12-07 I tried base, SFT and DPO myself, preferred the base model, and the site served base from that morning on.

### Serving capacity: the "3–4 users" limit was a configuration choice

![Two panels against simulated visitors (4, 8, 16, 24). Left: completed requests per minute; MTP on with 16 slots stays near 71–82, MTP off with 72 slots reaches 118 at 8 visitors. Right: median seconds to first text of a T answer; MTP on with 16 slots rises from 1.2 s to 18.9 s, MTP off with 72 slots from 0.9 s to 11.6 s.](fig_capacity.svg "Load test on one RTX PRO 4500, base model, four SGLang configurations. Each visitor does E, T, T twice with no pause. One run per point (24–144 requests each), 0 errors in all 16 runs.")

The configuration I had been serving (MTP on, 16 state slots) can run only 3 requests at once. In the 12-07 setup, configurations meant for 8, 12 or 16 concurrent requests with MTP did not start: out of memory. Turning MTP off frees 3.45 GB, and 72 state slots then allow 14 concurrent requests. Throughput rose from about **75 to about 115 visitor requests per minute** (MTP on with 30 slots and a larger memory fraction reached 101–110, so most of the gain comes from having more slots), and at 8 visitors the median wait for a T answer fell from **3.1 s to 1.0 s**.

MTP had been chosen for good reasons. With one user, it cut the median time to finish an E explanation from **652 ms to 547 ms** on a 38-question set (temperature 0; 4 warm starts with MTP, 5 without). In the 12-07 load test, a single user saw the same speed under all four configurations. E and T answers average only about 25 output tokens while reading about 10,000 input tokens, mostly from the cache. MTP speeds up writing, and these requests spend their time reading. Under concurrency, the memory it took mattered more. New backends now start without MTP.

At 24 visitors every configuration slowed sharply. 24 different contexts of about 10,000 tokens each no longer fit in the 120,000-token KV cache; the cache hit rate dropped to 73–78% and requests had to re-read.

**Failover.** Through the public address, 20 simulated visitors (about 6 s between requests) ran while I killed one of the two tunnels 31 s in. **120 of 120 requests succeeded** at 94 per minute, spread across 5 backends; the watchdog had both tunnel addresses back in about 3 minutes. With 7 backends and no failure, 120 of 120 succeeded at 113 per minute.

### What the checks caught

| Check | Test | Before | After | Who judged |
|---|---|---|---|---|
| Names | Episode 2, 35:06, a line containing *Palestine*, E pressed 10 times | 10 of 10 explanations said "Pakistan" | 0 of 10 | Counted by script |
| Names | All 189 season-1 lines containing a name from the table, E pressed and the name clicked: 358 explanations | — | 0 wrong names in the final text | Counted by script |
| Quotes | One real question of mine (episode 3, 10:53), asked 16 times | — | 0 of 16 final answers put my words in a character's mouth; the guard rewrote 3 raw answers that did | Read by a Claude agent |
| Faces | 123 logged answers to "who is on screen", replayed through the check | — | 28 blocked; all 28 confirmed wrong against the frames, 0 blocked wrongly | A Claude agent, against video frames |
| Faces | Episode 2, 35:06–35:11, asked "who is on screen?" | wrong name in 6 of 6 | 1 of 9; after a follow-up fix, 0 of 12 | A Claude agent, against video frames |

The Palestine case is worth telling. The model's first explanation was right. A rule the agents had added earlier, "the explanation must agree with the fansub translation", compared it with the burned-in Chinese subtitle, which itself said Pakistan, and rewrote the correct answer into the wrong one. The fix corrected the subtitle data, normalizes known name errors in all fansub text, and checks every explanation.

The quote check has a limit I measured too. The same question ended "is this really possible?", and the honest answer is Doug's earlier warning that Orrin could cost Frank the education bill. **0 of 16** answers said so. Putting the earlier lines about Orrin next to the question raised it to 2 of 16. A program can remove a wrong claim; it cannot add a missing one.

### Where it did worse, in one place

- Precomputed plot blocks: no improvement on random lines (4 of 60 vs 4 of 60).
- MTP: on 11-28 it made one user's explanations 16% faster, but its memory cost limits state slots, and in the 12-07 load test the MTP configuration with 16 slots completed about 75 requests per minute against about 115 without MTP and 72 slots. In that 12-07 test single-user speed was the same for all configurations.
- CPT: more volunteered later-episode facts (21.3 vs 1.7 of 40), invented timestamps, and −2.8 IFEval at 1e-4 (−9.2 at 4e-4).
- SFT: named the key word's literal meaning on 5.5 lines instead of 15; worse than base on my own E presses (20 vs 28 preferred).
- DPO: no change outside the noise.
- Moving the cast list after the transcript (to keep the cache warm when jumping) cut median latency from 722 to 533 ms on the 11 of 26 jumps where the cast list changed (all 26: 698 to 640 ms; the other 15 got slower, 645 to 712 ms), but in T it attributed Felicity's donation to Charles in 4 of 10 answers, against 0 of 9 without the change. It is off by default.

## Limitations and threats to validity

- **No human-confirmed answer key.** Every quality number comes from Claude judges against Claude-drafted references. Checkers caught real judge errors (lenient "right" labels, Opus misnaming the Speaker of the House). I spot-checked answers by using the player, not by grading the sets.
- **Session-to-session noise.** The same adapter moved 10 points between two sessions. Any difference under about 10 points across sessions in this post should be read as no difference. I compared within a session wherever possible, but the DPO 5e-6 adapters were examined on a different server.
- **Single runs.** Each cell of the load test ran once; a cold cache alone changed one cell from 71 to 94 requests per minute. The precomputed-plot comparison was judged in a single round.
- **One show, one learner.** The hard-line set is built partly from my own presses, so it reflects what I find hard. Other videos get no speaker labels from a script, no precomputed plot blocks and no face data; I tested them only with a handful of clips.
- **Public deployment fragility.** The public site depended on my laptop staying awake, quick tunnels without uptime guarantees, and course-cluster GPUs serving public traffic, which may not fit the cluster's rules. I closed it on the evening of 12-07.
- **Unhandled errors.** The face check cannot tell *where* a person recognized 3 seconds ago is now. Words in a fansub that are wrong but not in my name table pass through. Voice input was tested only on synthetic Mandarin speech.

## Goals: what I reached and what changed

| Proposal goal | What exists now | Evidence | Reached? |
|---|---|---|---|
| **75%**: app working end to end on S1E1–E2 | All 13 episodes; any Bilibili/YouTube/local video; phone layout; deployed publicly 12-06 to 12-07 | Demo clips above; deploy smoke test 19 of 19 | Yes, beyond |
| 75%: reference answers confirmed by me | Answer keys drafted and cross-checked by Claude agents; I approved only an 8-question set for one Chinese video | Exam and probe READMEs say "not yet checked by the user" | No |
| 75%: Bob timed; Opus baseline measured | Neither. Opus was used as a judge until the course API budget ran out on 11-19 | — | No |
| **100%**: knowledge within 0.1 of Opus | Not measured against Opus. Measured against four local models instead | 144-line comparison | Not as stated |
| 100%: preferred at least as often as Bob on 20 lines | Not run | — | No |
| 100%: as fast as Bob (median first token under 1 s) | Highlight 160–209 ms, both blocks 474–593 ms median, single user | Latency sections above | Yes for the 1 s target; Bob itself never timed |
| 100%: ablation table | Recap length (5 lengths: 18–23 of 144 wrong, within noise), sending the frame or not (no measurable effect), four models, precompute on or off | DESIGN.md #77, #84; model report | Yes |
| 100%: 2-minute live demo | Ran at the poster session on 12-07 on the public site | Deploy log | Yes |
| **125%**: keep the episode prefix cached | Two-stage warming on pause, re-warm per line, cache-affine load balancing | 72–85% of prompt tokens cached under load | Yes |
| 125%: speculative decoding | Measured: 652 → 547 ms single-user on 11-28; under load, its memory cost cut concurrency (3 vs 14 requests) | Capacity section | Yes, with a negative result |
| 125%: route easy lines to a smaller model | Did the reverse: precomputed plot blocks from a slower, more accurate model | 5 vs 23 of 144 | Yes, changed |
| 125%: word memory across episodes | Notebook kept across episodes and exported for other tools; not yet fed back into the model's context | — | Partly |

In short: the system I proposed works and is faster than its target, and much of the 125% engineering was built and measured. The 100% claim itself, beating Bob and matching Opus on held-out lines, was never tested against those baselines. The rubric's warning sign is "a comparison between your run and an unreproduced number"; I would rather say plainly that the comparison is missing.

What changed since the proposal:

- **The baselines.** After the course API budget ran out on 11-19, Opus could no longer serve as a baseline, and I moved all judging to Claude subagents on my subscription. I never went back to time Bob.
- **The direction of effort.** From 11-29 I spent about a week on fine-tuning, because I wanted the model to *know* the show. The probe that week had already said context mattered more than knowledge; the training results agreed.
- **The spoiler rule.** I started with "never mention later events". I changed it to "don't volunteer; if I ask, answer and mark it (spoiler)".
- **Scope.** Space became E. Any video, a phone layout, voice questions and pronunciation were added in the last week; an English-explanation mode was added and then removed after the poster session.

## Demo and code

- **Demo**: the clips above are recordings of the real player on my laptop, using the model on the course cluster. The public site that ran during the poster session is closed; I closed it on the evening of 12-07. It needed my laptop and course-cluster GPUs to stay up.
- **Repository**: private, because it contains video, fansub subtitles and personal logs. The code, measurement files and the script that drew the figures in this post (`make_figures.py`, beside this post) are available on request.
- **Setup**: unless stated otherwise, Qwen3.6-35B-A3B NVFP4 with SGLang 0.5.20 on one RTX PRO 4500 (32 GB) per backend on the course cluster; training in bf16 on 4–5 of the same cards. The model comparison also ran Gemma-4-26B-A4B, Gemma-4-31B and Qwen3.8-27B on the same cards. The first night of the public site used a Cloud Run GPU (RTX PRO 6000).

## AI use

**What I delegated.** Nearly everything that is code, data or prose: the player, the server, the prompts, the context builder, the training pipeline and its debugging, the exams and their judging, the deployment, the load tests, and the first draft of this post. Claude Code agents did this work, often several in parallel, with other agents checking their output.

**What I did myself.** I chose the problem and used the player as a learner every day. My feedback, written into the player's comment box or said to the agents, set most of the direction: "I pressed *congressman* and it explained *Sorry to interrupt*", "explain the literal word: pasture is 牧场", "factual errors are unacceptable", "don't volunteer spoilers, but answer if I ask". I approved each training run's hyperparameters before it started, except the full-season CPT, which I let start and reviewed afterwards. I made the product decisions the data could not: serve the base model, not pay for cloud GPUs, drop the English mode.

**Where it helped.** Breadth. The agents read logs and frames line by line in a way I would not have: re-labelling 30 breakfast-meeting lines from the video, checking 82 face photos one by one, recomputing every exam table from the raw verdicts. They wrote a pipeline-parallel LoRA trainer for a 35B MoE model that I could not have written in five weeks.

**Where it misled me, and how I found out:**

1. **A counting bug in the judge report.** The DPO data report listed 9,754 "zero-tolerance" failures. The number counted defects, not answers; one bad answer usually carried two or three. The real figure was 3,967 of 9,800 answers. Found because the number looked impossible and was questioned; the training pairs, built from per-answer labels, were unaffected.
2. **"The cluster GPU can only compute 3–4 requests at once."** An agent wrote this down as a limit of the hardware, and another claimed that removing the LoRA adapters would allow 8. The first was true only of the configuration we ran, and the second was wrong: the limit came from state slots under MTP. Found when I asked for the capacity to be computed from the memory accounting instead of guessed.
3. **Confident wrong facts.** T answered one of my questions with "Frank calls this '狗叫' (dog barking)". That was my own slang from the question; no one in the show said it. A CPT exam report concluded the trained model "fabricates less and only lacks spoiler markers"; an independent checker found 44 of 64 later-episode facts placed in the wrong episode with invented timestamps. The Palestine rule above was also written by an agent. These were found by reading logs and by checkers that recomputed from raw answers rather than trusting summaries.
4. **Side effects.** A test script written by an agent emptied the *test* notebook file. My real notebook was untouched; 1,093 entries were restored from git, and about 90 recent test entries were lost. A cluster API key appeared once in an agent's tool output; it was not written to any file, and the report recommended rotating it. Two exam jobs idled for hours after finishing until their time limit.

**What it cost.**

- **Course API:** the final-project budget of $200 was used up on 11-19. The last round alone made about 2,100 Opus judge calls, speaker labels and about 430 batches of per-line notes for 13 episodes, and 13 recaps, on top of earlier rounds. The agent did not check the balance or estimate that run's cost first. After that, every call returned HTTP 429.
- **Claude subscription:** all later judging. The CLI reported nominal costs of about $19.5 for the SFT exam and $12.36 for the DPO exam.
- **GPUs (course cluster, RTX PRO 4500):** per the job logs, the CPT pilot at least 4.5 GPU-hours (second round only), the full-season CPT 26.8, SFT 26.5, DPO 48 plus 2.2 for its exam, and the plot-block precompute 11.9. Serving and the model comparisons ran on top of that; I did not total them.
- **Google Cloud:** about $7.7 of an AC215 education credit, estimated by 12-07, mostly for the Cloud Run GPU service before I moved the model to the cluster.
- **My time:** the most expensive part was not writing code but reading answers and deciding what was wrong. That is also the part I would not delegate next time: the missing step in this project is me grading a test set myself.
