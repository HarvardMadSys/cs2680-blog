---
title: "Glade: A local-first, AI-assisted qualitative coding tool"
authors: ["Ritesh Kanchi"]
summary: "A native Mac, iPad, and iPhone app for coding interview transcripts, with AI help that runs on-device by default"
date: 2026-12-07
tags: ["qualitative coding", "local-first", "AI-assisted"]
draft: false
cover: "hero.png"
coverAlt: "The Glade app icon"
---

![The Glade app icon](hero.png)

Glade is an AI-assisted native Mac, iPad, and iPhone app for coding interview transcripts. It unifies the coding process: turning a recording into a clean, speaker-labeled transcript, coding it, keeping the codebook up to date, and working through disagreements with your team.

When a definition changes, Glade lists every excerpt it affects so nothing goes stale. On request, an AI assistant suggests whether each one still fits and explains why; the judgement and analysis stays with the researcher. The AI runs on Apple's on-device model by default, or on a model the researcher chooses. Additionally, users can collaborate over iCloud, and the app never sends un-anonymized text to the cloud.

[Link to project repository](https://github.com/ritesh-kanchi/Glade)

## 1. Problem

Interview studies in human-computer interaction (HCI), education, and health end in **coding**. A researcher reads each transcript and marks passages (excerpts) with labels (codes). The labels are defined in a **codebook** that keeps changing as the analysis goes on. Every time a definition is narrowed, merged, or rewritten, earlier coding may no longer fit, and the only way to find out is to re-read every affected excerpt. In my own work, a careful analysis takes at _least_ three passes per transcript: clean, code, revise, and repeat.

Three other costs pile on top of this:

- **Preparation is a separate job.** Someone has to transcribe the audio, label the speakers, and fix errors, usually in a different tool.
- **Team coding is brittle.** Coders work separately, export files, and compare them in meetings, where disagreements are easy to miss.
- **AI help conflicts with IRB protocols.** Built-in AI features send transcripts to the vendor's cloud. Researchers either go without AI or risk breaking their protocol.

Before building anything, I gave one public interview (UCSB01, from the [Curty et al. 2024 _Teaching undergraduates with quantitative data_ dataset on Dryad](https://doi.org/10.25349/D9402J)) to the three closest options:

| System                                                                      | What it does well                                   | What it leaves out                                                                                                       | On UCSB01                                                                                                                                                 |
| --------------------------------------------------------------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [**ATLAS.ti**](https://atlasti.com/) (AI powered by OpenAI)                 | Mature coding interface; merges codes in one action | AI runs in the vendor's cloud; no review step after a codebook change                                                    | About 1 min: 46 quotations and 131 suggested codes. It coded the interviewer's questions and coded whole paragraphs instead of the interviewee's phrases. |
| [**QualCoder**](https://qualcoder.org/doc/en/) (local Qwen 27B / Gemma 12B) | Free, open source, runs locally                     | Hard to set up (version 4.0 crashed); no AI help keeping the codebook current; collaboration means merging project files | About 6 min. It finds quotes, but the reasoning is hard to locate and the researcher still does the coding.                                               |
| **Claude Opus 5.5**                                                         | Strong reasoning, nothing to set up                 | Transcripts go to a cloud provider; no shared codebook or review step                                                    | About 1 min: 6 themes and about 35 codes, one code per quote, imposed from a single interview                                                             |

The fast tools share a pattern: they **decide the themes for you**. They hand back a finished-looking codebook from one interview, which is the opposite of how inductive analysis is supposed to work ([Braun & Clarke, 2006](https://www.tandfonline.com/doi/abs/10.1191/1478088706qp063oa)). Research systems cover parts of the problem: [CollabCoder (CHI '24)](https://arxiv.org/abs/2304.07366) covers AI-assisted reconciliation between coders, and [PaTAT (CHI '23)](https://glassmanlab.seas.harvard.edu/papers/patat_CHI23.pdf) covers interactive code suggestions. **No single tool combines all four of these:**

1. On-device or self-hosted AI by default, with explicit per-project rules for what may leave the device
2. Collaborative coding on one shared codebook
3. A review step after a codebook change that lists every affected excerpt
4. AI that suggests and explains, while the researcher makes every decision

## 2. System Design

Glade is a native SwiftUI app for macOS, iPadOS, and iPhone. It sits on top of a set of Swift packages (store, anonymizer, import, codebook, embeddings, assistant, collaboration) and a command-line test tool (`glade-harness`).

### Import, then anonymize, then share

You can import a text transcript or an audio recording. Audio is transcribed on the device by Apple's speech recognizer ([`SpeechAnalyzer`](https://developer.apple.com/documentation/speech/speechanalyzer)), and [FluidAudio](https://github.com/FluidInference/FluidAudio) works out who is speaking. Both use models bundled with the app, and the import never downloads anything. Speaker separation turned out to be the least reliable part of the pipeline, so Glade wraps it in three safeguards:

- It asks for the number of speakers. Without that count, both voices were merged into one speaker.
- It runs speaker separation three times and keeps the run whose speaker changes best line up with pauses in the transcript.
- It reassigns short stray segments inside an unbroken utterance to the surrounding speaker.

You then fix errors while playing the audio line by line. Before a transcript can be shared, three detectors flag possible identifiers: Apple's name tagger, regular-expression patterns, and the on-device language model. They catch direct identifiers (names, institutions, emails) and indirect ones (_"the only statistics lecturer at a tribal college"_). The uploader reviews every flag, can add ones the detectors missed, and confirms.

![Import review on Mac: flagged identifiers, the placeholders that replace them, and the confirm-and-publish step.](import-review.png)

Audio, the original transcript, and the placeholder list live in a local store that never syncs and is excluded from backups. Only a transcript the uploader has confirmed as anonymized goes into the shareable store.

### Coding in one window

The transcript, codebook, notes, and coder view all live in one window. Code suggestions come from a two-stage pipeline. Apple's text embeddings ([`NLContextualEmbedding`](https://developer.apple.com/documentation/naturallanguage/nlcontextualembedding)) first pick a 12-code shortlist, and the on-device model then ranks that shortlist and explains each suggestion.

![The coding workspace on Mac, showing everyone's codings on interview UCSB01.](coding.png)

### Keeping the codebook current

- **Merge** relabels every coding at once, with no model call, and can be undone.
- **Redefine** puts every coding of that code into a **review queue**. If you ask, the assistant adds a suggestion to each item ("still fits" or "no longer fits", an optional better code, and a one-line reason). You decide every item. The assistant never codes on its own and never runs unless asked.

![A code's detail view on iPad: its definition, merge, and the codings queued for review after a definition change.](code-detail.png)

### Models

Glade uses Apple's on-device Foundation Models by default. If a project's policy allows it, each coder can also point Glade at any OpenAI-compatible endpoint, such as LM Studio, Ollama, vLLM, or a hosted API. Glade plugs these in through the Foundation Models provider API ([`LanguageModel`](https://developer.apple.com/documentation/foundationmodels/languagemodel)). An outside model only ever receives anonymized text.

### Collaboration

Projects are shared over iCloud ([CloudKit](https://developer.apple.com/icloud/cloudkit/)). Each coder can switch between seeing only their own codings and seeing everyone's. A disagreement view lists passages where coders applied different codes, and a filter shows how codes overlap across excerpts.

![Filtering by four codes on Mac, with a chart of how often they overlap.](overlap-chart.png)

## 3. Evaluation

The proposal planned two kinds of evaluation: an **experience comparison** and **technical checks**. Only the technical checks are complete and reproducible.

### Baselines

- _Existing tools:_ ATLAS.ti, QualCoder, and Claude Opus 5.5 on UCSB01 (as described in Section 1). This was an observational comparison.
- _Other models:_ Apple's on-device model against two larger open-weight models on a local server (Gemma 4 12B and Qwen 3.8 27B), on the same review task.
- _Inside the technical checks:_ each check has a non-AI version to compare against:
  - the anonymizer with only the name tagger and patterns, no model;
  - the on-device model's structured-output mode on its own, without Glade's plain-text retry;
  - a bag-of-words "hashing" embedding instead of Apple's contextual one;
  - a deterministic keyword-rule fake model, which checks that the review pipeline runs, not that the answers are good.

### Workloads

Every input is synthetic and committed to the repo, and no IRB-protected data was used:

| Workload            | Contents                                                                                                                                           |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Planted identifiers | 20 interview turns with 29 planted identifiers (20 direct, 9 indirect)                                                                             |
| Sensitive excerpts  | 30 excerpts (7 abuse, 8 health, 7 self-harm, 8 substance use), each sent as one review question: "does this excerpt still fit the new definition?" |
| Sample project      | 3 interviews, 20 codes, and 151 codings by two coders, with two queued redefinitions, including "Workarounds" (16 codings)                         |
| Test recording      | A 63-second recording with two macOS text-to-speech voices, 9 turns, and the true speaker timeline                                                 |

### Metrics

| Check               | What it measures                                                                                                                       |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Anonymizer          | Recall per detector, split into direct vs. indirect identifiers. An identifier counts as caught if any flagged span overlaps it.       |
| Model refusals      | How often the on-device model declines the sensitive excerpts                                                                          |
| Code shortlist      | For 50 held-out codings, the rank of the correct code among all 20 and whether it makes the top 12                                     |
| Speed               | Wall-clock time against fixed targets                                                                                                  |
| Audio               | Share of words transcribed correctly, share of speech time credited to the right speaker, and processing time relative to audio length |
| Redefinition review | Whether the review of the 16 "Workarounds" codings completes, how many items each model says still fit, and how long it takes          |

### Protocol

`scripts/reproduce.sh` runs every check and writes the raw per-item JSON, the logs, the figures, and a `summary.md`. Checks that use the model run 3 times, audio import runs 5 times, and each speed target runs 20 times, and every figure shows every run.

The published run used an Apple M4 Max (64 GB RAM), macOS 27.3, Xcode 27.3, and Swift 6.4.4.

### Interviews

I held informal interviews with two qualitative researchers in HCI for approximately 30 minutes. Interviews were semi-structured: I asked them about how they do thematic analysis today, and showed them Glade. Participants described their current workflow (and their most recent project), including their frustrations and workarounds, and collaboration practices. Afterwards, I showed and talked through Glade's features, and asked them to compare the two workflows and to describe what they liked and disliked about Glade.

## 4. Results

### Anonymizer: the on-device model is what catches indirect identifiers

![Figure 1: Identifiers caught by each detector, out of 29 (20 direct, 9 indirect).](fig1-anonymizer-recall.png)

| Detector                          | Caught (of 29) | Direct (of 20) | Indirect (of 9) |
| --------------------------------- | -------------- | -------------- | --------------- |
| Name tagger                       | 12             | 11             | 1               |
| Patterns                          | 8              | 8              | 0               |
| Name tagger + patterns (no model) | 20             | 19             | 1               |
| On-device model alone (3 runs)    | 22–23          | 14–15          | 8               |
| **All three** (3 runs)            | **28**         | **20**         | **8**           |

Neither half is enough alone. The rule-based detectors find almost every direct identifier but only 1 of 9 indirect ones. The model finds 8 of 9 indirect ones but misses a quarter of the direct ones. One identifier got past all three in every run: "the converted grain elevator on the north side of campus."

### Sensitive content: Glade's plain-text retry gets an answer for every excerpt

![Figure 2: Sensitive excerpts the on-device model declined, by topic, with and without Glade's plain-text retry.](fig2-safety-declines.png)

Asked for structured output alone, Apple's on-device model declined **9 of 30** sensitive excerpts in each of the three runs, mostly on substance use (5 of 8) and abuse (3 of 7). With Glade's fallback (retry once as plain text, then check the reply against the same JSON schema), it declined **0 of 30** in every run, with no invalid replies.

The fallback came from a bug found during early testing. In structured-output mode, the model also declined _harmless_ review prompts whenever the 12-code shortlist included a definition that mentioned AI ("AI trust", "rules about AI use"). With those two lines removed, the same prompt went through. Declines on the "Workarounds" review dropped once the fallback was in.

### Code shortlist: better at the top, about the same at the cutoff

![Figure 3: Share of excerpts whose correct code is at or above each rank, Apple's embedding vs. the hashing baseline.](fig3-shortlist-recall.png)

| Embedding                       | Correct code in top 12 | Median rank (of 20) | Ranked #1 |
| ------------------------------- | ---------------------- | ------------------- | --------- |
| `NLContextualEmbedding`         | 44/50                  | 3                   | 11/50     |
| Hashing bag-of-words (baseline) | 43/50                  | 6                   | 5/50      |

Apple's contextual embeddings rank the right code higher. It's the nearest code twice as often, and it's in the top 5 for 72% of excerpts against 48% for the baseline. At the 12-code cutoff Glade actually uses, though, the two are nearly tied (44 vs. 43).

### Speed: well under every target

![Figure 4: Time for each performance target over 20 runs, against its limit (log scale).](fig4-performance.png)

| Target                                          | Median | Worst of 20 | Limit |
| ----------------------------------------------- | ------ | ----------- | ----- |
| Merge 500 codings, including save               | 7 ms   | 8 ms        | 2 s   |
| Review queue after redefining a 500-coding code | 4 ms   | 4 ms        | 1 s   |
| Embed a 300-code codebook                       | 3.1 s  | 3.4 s       | 60 s  |
| Code suggestion, on-device model                | 2.2 s  | 2.8 s       | 5 s   |

### Audio import

![Figure 5: Speaker attribution, words recovered, and import speed across 5 audio-import runs.](fig5-audio-import.png)

All 5 runs credited **95.9%** of speech time to the right speaker and transcribed **166 of 169 words (98.2%)** correctly. Import ran at about 0.04× real time, so an hour of audio takes under 2.5 minutes against a 15-minute target.

### Redefinition review: the suggestions aren't stable

All four models reviewed all 16 queued "Workarounds" codings:

| Model                                         | Declined | Still fits / No longer fits | Time for 16 items              |
| --------------------------------------------- | -------- | --------------------------- | ------------------------------ |
| Keyword-rule fake model (pipeline check only) | 0        | 7 / 9                       | 0.02 s                         |
| **Apple on-device** (3 runs)                  | 0        | **7–11 / 5–9**              | **21–24 s** (~1.4 s per item)  |
| Gemma 4 12B, local server\*                   | 0        | 7 / 9                       | 277 s                          |
| Qwen 3.8 27B, local server\*                  | 0        | 6 / 10                      | 139 s (needed a 300 s timeout) |

\*Run on 2026-11-15, one run each, on an earlier OS build; these runs are not part of the published results.

Every model finished the review without declining an item, but the verdicts aren't stable. Run three times on the same 16 codings, Apple's on-device model said "still fits" for 11, then 7, then 9. Gemma (7) and Qwen (6) fall at the low end of that range. With no labeled answers, I can't say which is right, and for a subjective judgment there may not be a single right answer. What the spread shows is that a suggestion is one sample of a model's opinion, which is why Glade attaches a reason to each one and leaves the decision to the researcher. The on-device model was also the fastest real model by roughly 6–13×.

### Interviews

Researchers described the same loop I did: clean, code, revise, in at least three passes per transcript. Their rule of thumb was about **3–6× the interview's length** per transcript, and more with video, a long transcript, or a large codebook. The work grows nonlinearly. Coding alone was rarely the bottleneck; discussing and reconciling with collaborators was a large part of the work.

No single step was the hard part; the difficulty was keeping track of all of them:

- **Preparation is manual.** Fixing transcripts, labeling speakers, checking for identifiers, and aligning video to the transcript are separate steps. Listening while reading matters, including noticing where people paused or were thinking.
- **General tools stand in for analysis tools.** Coding happens in document comments, which are exported to spreadsheets for analysis, with a separate copy of the document per collaborator.
- **Codes drift.** A code can carry several interpretations, similar codes get forgotten, and propagating a change across transcripts is hard.
- **The main worry is missing something:** overlapping with collaborators or their own past selves, and connecting what they're reading now with what they've already coded.

Glade addresses some of these (line-by-line audio playback, anonymization at import, one shared codebook, and the review queue after a redefinition) but not others: it has no video support, doesn't annotate pauses, and doesn't yet warn about near-duplicate codes. Participants liked the idea of having an all-in-one system that not only supports the coding process but also helps them keep track of it.

Notably, they liked the speaker separation and anonymization features, as these are often time-consuming and error-prone when done manually. They also appreciated the ability to see everyone's codings in one place, which could facilitate discussions and reduce the risk of missing disagreements. Overall, they saw potential in Glade to streamline their workflow and reduce the cognitive load of managing multiple tools and steps.

### Where Glade did worse, or no better

- **Merging is no better than ATLAS.ti.** Both merge codes in one action. Glade's advantage is the review queue after a _redefinition_, not the merge.
- **Review suggestions change from run to run.** The on-device model said "still fits" for anywhere from 7 to 11 of the same 16 codings across three runs, and without labeled answers I can't score any of them.
- **The contextual embedding doesn't help at the cutoff Glade uses.** It's clearly better at the top ranks but ties the hashing baseline at 12 (44 vs. 43), and the baseline is ahead at ranks 13–14. With 20 codes, a 12-code shortlist covers 60% of the codebook, which makes this an easy test.
- **The on-device model alone misses direct identifiers.** It found only 14–15 of 20 by itself, worse than the free rule-based detectors (19/20). It only works in combination.

## 5. Limitations

- **Synthetic data.** All fixtures are synthetic and written by me, and the audio is two text-to-speech voices. Real interviews have crosstalk, accents, and noise, and real identifiers are harder to spot than ones I planted.
- **No ground truth for review suggestions.** The review check shows that each model _completes_ the review, not that its suggestions are _right_. The correct answer is subjective and depends on the researcher's interpretation of the codebook.
- **Small samples, small codebook.** The checks use 29 identifiers, 30 sensitive excerpts, 50 held-out codings, 16 review items, and one 63-second recording. The shortlist result needs a rerun on a 100+ code codebook.
- **Model results are a snapshot.** Apple's on-device model changes with OS updates and isn't deterministic, and the two local models ran once each.
- **Privacy gaps that are accepted.** Text edited after the first upload isn't re-checked for identifiers, and nothing can be redacted after publishing.
- **Interviews.** They were informal and small, and could be affected by novelty bias. Additionally, participants knew I built Glade, which could have affected their responses.

## 6. Goals met

I reached most of the **100%** tier and part of **125%**:

- **75%:** an on-device and self-hosted coding app, code suggestions, and the existing-tool baseline. Theme evaluation was dropped.
- **100%:** codebook-change propagation (merge, rename, and redefine with a review queue; splitting dropped), speaker separation, and embeddings, each with a technical evaluation.
- **125%:** coder views, disagreements, resolution, and a per-project policy are built and tested on one Mac; sharing between two Apple Accounts is untested.

**What changed since the proposal:**

- **"Agent" became "assistant on request."** The proposal described an agent that reassigns excerpts on its own after a split or merge. The assistant now only adds a suggestion to each queued item, and only when asked. It never codes and never runs in the background.
- **Code splitting and theme evaluation were cut** to keep scope manageable. Both are listed as future work.
- **The privacy model moved earlier in the pipeline.** The proposal anonymized only _before sending text to an outside model_. Once sharing between coders was in scope, anonymization moved to _before anything is shared at all_: the uploader confirms the anonymized transcript, and every other feature works only from that copy.
- **Agreement statistics are out of scope.** Glade supports teams building one interpretation together. It does not support blind double coding with agreement statistics such as Cohen's kappa.

**Next:** test Glade in a real, IRB-approved interview study with a real recording and a known speaker timeline.

## 7. AI use policy

This project was developed using AI tools for code generation, debugging, and refactoring. Additionally, AI assisted the generation of figures and writing present in this blog post. The author made all core design and product decisions and carried out all interactions with the system. The poster was not generated with AI.
