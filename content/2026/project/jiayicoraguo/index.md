---
title: "Pre-Dose Prediction of Drug-Related Bradycardia with LLM Agents"
date: 2026-12-08
authors: ["Jiayi Cora Guo"]
summary: "In a pre-registered test on held-out ICU doses where no single alarm had fired, a four-agent LLM system's AUPRC (area under the precision-recall curve) was not shown to be higher than that of the LightGBM risk score it was shown. Post hoc, the score of a different agent, never shown any model's score, carried information beyond LightGBM in a second database, without an established AUPRC gain."
tags: ["agent-design", "tool-use", "context-management"]
draft: false
---

**Does an LLM agent layer improve on the risk score it is shown?**

Before each ICU dose of a heart-slowing (AV-nodal blocking) drug, a nurse decides whether to give it. Danger can build from signals that each stay below their own alarm (an illustration, not a patient: potassium 5.6 mmol/L, a rising creatinine, heart rate 52/min). I asked whether LLM agents, given the pre-dose record and a LightGBM risk score, rank these doses better than the score itself.

<!--more-->

## The answer

- **Registered.** H1, the registered primary hypothesis, was not supported: on held-out doses where no signal had crossed its alarm, the four-agent system's AUPRC was not shown to be higher than that of LightGBM (the score its coordinator was shown), a single LLM or a DeLiriuMAgents-style system. Its point estimates were above the two LLM baselines (+0.012 and +0.023; both intervals include 0) and below LightGBM (−0.040, −0.066 to −0.013; part of this difference comes from the whole-percent output format). Added after the development results and before any test result (A1): on held-out sub-threshold doses, a gain of 0.03 AUPRC or more over LightGBM, the gain the proposal expected from the agent layer, lies outside the 95% CI (upper bound −0.013; scope and true alerts under Results).
- **Post hoc.** The score of a different agent, never shown any model's score, carries information beyond LightGBM in a second database; no AUPRC gain was established in either database.

AUPRC (area under the precision-recall curve) rewards ranking the rare true cases first; a random order scores about the outcome rate (about 0.01 in the registered test). Intervals are 95% CIs.

## Problem and gap

BRASH syndrome (bradycardia, renal failure, AV-nodal blockade, shock, hyperkalemia) is one rare, severe mechanism: in 131 published cases, which lean toward severe ones, 50.8% needed vasopressors [1]. When I wrote the proposal, I found no model that predicts bradycardia risk before an AV-nodal blocker dose and no test of LLM agents added to a gradient-boosted model on this task; the closest, DeLiriuMAgents [2], wraps LLM agents around a CatBoost delirium model.

## Data and design

MIMIC-IV v3.1 [3] with MIMIC-IV-ECG [10], one centre: 91,538 given ICU doses, 7,330 patients, split by patient; inputs charted and stored by t0, 1 h before the dose. Outcome within 24 h: sustained heart rate below 50/min, or rescue (atropine, isoproterenol, temporary pacing) after the dose: 885 positive doses (0.97%), 330 patients (a pre-specified fallback; heart rate below 40 had too few). Sub-threshold doses: heart rate ≥ 50, potassium < 6.0 mmol/L, PR ≤ 200 ms and no acute kidney injury at t0.

![Two agent designs. Top, the registered four-agent system: the pre-dose record at t0 feeds four stream agents (medications, kidney function and potassium, vital signs, ECG); a code checker verifies their cited values; a coordinator starts from LightGBM's probability and answers a whole percent; an executor turns it into hold advice. Bottom, the post hoc investigator: a heart-rate headline goes to the investigator agent, which opens record parts with tools for up to 3 steps (4 in eICU) and answers 0-8; three runs are pooled and stacked with logit(LightGBM); the read-outs are the coefficient per SD and the AUPRC change.](fig1-agent-designs.svg)

*Figure 1. The two agent designs. Top: the registered four-agent system. Bottom: the post hoc investigator.*

- **Registered system:** four stream agents read one record part each and cite values; code checks the citations; a coordinator shown LightGBM's probability gives a whole-percent risk; an executor gives hold advice. Comparators: LightGBM (117 features) [4], a single LLM given the same inputs, probability and wording, and a multi-agent design adapted from DeLiriuMAgents (deviations in the report).
- **Post hoc investigator:** never shown a score; it opens up to three record parts with tools (four in eICU, with a history tool) and answers a 0-8 risk shift scored by its token probabilities. Its prompt shows other patients' outcome rates under 20 fixed conditions, so it is not zero-shot. Three runs are pooled and stacked with logit(LightGBM).
- Every LLM call on patient data went to open-weight models on my own SGLang [6] server (one cluster GPU), never a hosted model: mainly Qwen3.6-35B-A3B-NVFP4 [5], plus a one-seed gpt-oss-20b [11] swap and a dense 27B model on eICU development.

## Evaluation

- **Registered test** (approved 17 November, before any test-split run): 4,292 sub-threshold doses of a 5,425-dose test sample (all positives plus 30 negatives each, weighted back to all 18,389 given test doses; 66 positive patients); three seeds; paired patient bootstrap. H1: four-agent sub-threshold AUPRC above each comparator's. H2: at least 95% of cited values match the record (and more than in free text). H3: LightGBM's PPV above the nurse hold rule's (heart rate < 60/min or systolic pressure < 100 mmHg) at the rule's alert rate.
- **A1-A4**, added after the development results and before any test result (evidence: the local commit and job records only), are one-sided and tested in a fixed sequence with one margin, 0.03 AUPRC, the low end of the proposal's expected gain; their pre-written disclosure is in the report.
- **Post hoc tests**, frozen and read once: a MIMIC hold-out that reused earlier patients, and eICU-CRD [7], patients of 60 held-out hospitals. Primary: the agent score's coefficient next to logit(LightGBM), chosen after the development results (in eICU by amendment 2, before any test-hospital run); the AUPRC gain was secondary.

## Results

![Figure 2. Four-agent system minus each comparator, AUPRC on sub-threshold test doses with 95% CI: versus LightGBM -0.040 (-0.066 to -0.013); versus single LLM +0.012 (-0.013 to +0.045); versus DeLiriuMAgents-style +0.023 (-0.015 to +0.089).](fig2-registered-h1.svg)

*Figure 2. AUPRC difference on sub-threshold test doses: the four-agent system minus each comparator, with 95% CIs. The shaded band is the gain the proposal expected (+0.03 to +0.05). H1 needed all three intervals above 0.*

- **H1 not supported** (Figure 2). **H2 not supported:** 94.1% of the stream agents' cited values matched the record (bar 95%). **H3 supported:** at the rule's alert rate, on all 18,389 given test doses, LightGBM's PPV minus the rule's was +0.026 (0.017 to 0.034).
- **A1 supported** (above). Scope: one backbone (Qwen3.6-35B-A3B-NVFP4; a one-seed gpt-oss-20b swap is descriptive only: on development its single LLM's point estimate was 0.242 vs LightGBM's 0.217, no paired interval), one task, one centre, 66 positive test patients; retrospective ranking of risk after a dose, not causation. True alerts at the nurse rule's alert rate, sub-threshold: LightGBM 99 (sensitivity 0.825), four-agent system 92 (0.769; mean of three seeds). A system that copied the shown probability in whole percents would also meet A1, so A1 says nothing about whether the agents' reading carries information.
- **A2 not supported:** on all sampled doses (AUPRC 0.285 for LightGBM, 0.242 for the four-agent system), a loss of more than 0.03 AUPRC was not established (0.042, 0.001 to 0.092). Part of this difference comes from the whole-percent output format; inside the band the format control measures it, outside the band it is not separated (the band is LightGBM's uncertain band, probabilities of about 0.48% to 2.93%). True alerts, all doses: 153 (0.874) and 138 (0.790). A3 and A4 were not tested (the sequence stopped at A2).
- **Mechanism (descriptive, not a hypothesis):** the four-agent system's AUPRC depends on the shown probability, as expected for a system told to start from it: on all sampled doses, the same agents without it (one seed) had an AUPRC lower by 0.185 (0.097 to 0.310).
- **Simple baselines (descriptive):** LightGBM's lead over a heart-rate-only logistic regression was not established (0.057, −0.024 to 0.124), and every interval of that regression and of the last heart rate against the three LLM systems includes 0.

### Post hoc (not registered; nothing here changes H1 or A1-A4)

![Figure 3. Investigator agent. MIMIC hold-out, frozen and read once: coefficient +0.372 (+0.124 to +0.608), AUPRC gain +0.0171 (-0.0109 to +0.0326). eICU development, MIMIC design: +0.145 (+0.052 to +0.241), +0.0000 (-0.0055 to +0.0038). eICU validation with the history tool: +0.231 (+0.050 to +0.405), +0.0026 (-0.0092 to +0.0116); next to LightGBM+: +0.220 (+0.048 to +0.392), +0.0021 (-0.0144 to +0.0132). eICU test split (patients of 60 held-out hospitals), frozen and read once: +0.204 (+0.099 to +0.308), +0.0021 (-0.0045 to +0.0107).](fig3-investigator.svg)

*Figure 3. The post hoc investigator. Left: coefficient per SD next to logit(LightGBM); an interval above 0 means association with the outcome after that adjustment. Right: AUPRC gain of the stack. Rows 1 and 5: frozen, read-once tests; rows 2-4: eICU development data, looked at more than once; dashed: the +0.02 gain the eICU development go rule required.*

- **MIMIC hold-out:** the coefficient held, +0.372 (0.124 to 0.608), odds ratio 1.45 (1.13 to 1.84); an AUPRC gain was not established, +0.0171 (−0.0109 to +0.0326).
- **eICU, patients of 60 held-out hospitals:** E2, the primary coefficient, held: +0.204 (0.099 to 0.308), odds ratio 1.23 (1.10 to 1.36); it also held next to LightGBM+ (LightGBM given the agent's history sources as plain features) and with hospitals as resampled clusters. E1, the AUPRC gain, did not: +0.0021 (−0.0045 to +0.0107). After a code review found label and timing issues, post hoc sensitivity analyses approved before any result kept the coefficient's 95% CI above 0 in every row; no row showed an AUPRC gain.
- After a linear adjustment for logit(LightGBM), the score is associated with the outcome, but it was not shown to rank doses better (no AUPRC gain was established); these reads cannot tell whether that comes from the record parts it opens, its outcome-rate table or the LLM's reading.

## What I learned (exploratory)

- **Optimise what you report.** An instruction optimiser raised its own target, the coefficient, yet gave the smallest stacked AUPRC gain of four validated candidates (+0.006 vs +0.035 for empty instructions; intervals overlap).
- **No-LLM add-ons gained more.** On MIMIC training rows, LightGBM plus 44 summary features gained +0.023 (0.002 to 0.049) AUPRC; no LLM add-on's interval excluded 0.
- **Runs vary at temperature 0:** same steps in only 27% of doses; the best of about 30 read-outs (+0.046) gave +0.023 when re-read; pooling three runs moved the median gain only from +0.011 to +0.015.

## Limitations

A1-A4 were chosen after the development results (registration evidence: the local commit and the cluster's job records only; no external timestamp), as were the post hoc primary and the eICU design, which was selected on development outcomes against the first eICU plan. Intervals leave out LLM noise beyond three seeds or runs; LLM risks are whole percents; the registered LightGBM-plus-LLM combination (in the report) was fitted on development, and its solver stopped early. One backbone, one centre, 66 positive test patients; the MIMIC hold-out reused patients. Some inputs postdate t0 (MIMIC order fields in about 7% of sampled doses; eICU labs and orders timed by draw or start reached LightGBM and the agent); the frozen eICU rescue label is broad (375 of 525 positive test patients stay positive under corrected rules); eICU split patients, not hospitals. The coefficient cannot separate new inputs from the LLM's reading. Detectable gains: about 0.06-0.08 (registered), 0.04 (MIMIC hold-out) and 0.02 (eICU) AUPRC. Retrospective ranking only (not causation): no consequence of holding a dose was measured; research software, not a medical device.

## Proposal goals and what changed

75% reached, except two clinical reference rules; 100% mostly (one-seed ablations, some planned baselines and metrics missing, no live demo); 125% partly and changed (an eICU study of the post hoc agent, no clinician review, no gpt-oss-120b). Changed: the fallback outcome (heart rate below 50), the risk-not-causation framing, a newer Qwen backbone, LightGBM tuned inside train, 30 negatives per positive, each LLM system scored by its own risk with ties kept (no LightGBM tie-breaker), A1-A4 added, the post hoc investigator and eICU study. An offline replay on the public eICU-CRD demo [8] was recorded for the poster session and is not public.

## AI use

I used Claude Code with the Claude Opus 5.5 model [9] under the [course AI policy](https://cs2680.com/policy.html#ai-policy). It saw code, public demo data and aggregates, never a credentialed row.

- **Delegated:** most code and its 1,055 tests (count of 3 December); drafts of the plans, report, poster and this post; review workflows.
- **Mine:** the question, plan, credentials and key design decisions; approval of every pre-registration, test read and commit.
- **Helped:** it encoded the study's rules (data guard, small-cell suppression, read-once markers), and its reviews caught real bugs.
- **Misled me:** a mismatched "9x" comparison, a hidden LightGBM tie-breaker, a stalled solver in the registered combination read as "the LLM adds nothing", "unseen" eICU hospitals, and label code that departed from the plan.
- **Caught by:** my re-checks, skeptical reviewer agents, a code review I asked for, and checks against the frozen plans; no fix changed a registered number.
- **Cost:** many hours and tokens (one audit: 60 subagents, about 15.5 million tokens), my checking time, and decisions it often framed.

## Links

- **Repository:** [JiayiCoraGuo/COMPSCI-2680-Assignments, folder final-project](https://github.com/JiayiCoraGuo/COMPSCI-2680-Assignments/tree/main/final-project) (a private repository that also holds my course assignments; course staff can request access): code, SQL, prompts, tests, the pre-registration and amendments, the deviations log and the full report (with the verbatim A1-A4 disclosure and every registered secondary analysis). Figure data: `docs/figures/blog/blog_figures.json`; figure script: `scripts/figures/fig_blog.py`.
- **Data:** MIMIC-IV and eICU-CRD rows, fitted models, per-dose scores, and LLM inputs and outputs stay on the course cluster or in BigQuery under the PhysioNet data use agreement; only aggregates are published, with no count below 10. Reproduction needs your own credentialed access and a GPU. Setup: one RTX PRO 4500 Blackwell GPU (32 GB), SGLang 0.5.20, Python 3.12 (`uv.lock`).

### References

1. Tomulescu et al. BRASH syndrome: a systematic review of clinical manifestations and associated risk factors. World J Emerg Med. 2025;16(6):521-31. doi:10.5847/wjem.j.1920-8642.2025.107
2. Shang W, Shi T, Ma Q, Kong G. A large language model-driven multidisciplinary AI agent system predicts delirium in emergency critically ill patients. Cell Rep Med. 2026;7(9):102986. doi:10.1016/j.xcrm.2026.102986
3. Johnson A, Bulgarelli L, Pollard T, Gow B, Moody B, Horng S, et al. MIMIC-IV (version 3.1). PhysioNet; 2024. doi:10.13026/kpb9-mt58
4. Ke G, Meng Q, Finley T, Wang T, Chen W, Ma W, et al. LightGBM: a highly efficient gradient boosting decision tree. NIPS 2017.
5. NVIDIA. Qwen3.6-35B-A3B-NVFP4. Hugging Face; 2026. https://huggingface.co/nvidia/Qwen3.6-35B-A3B-NVFP4
6. Zheng L, Yin L, Xie Z, Sun C, Huang J, Yu CH, et al. SGLang: efficient execution of structured language model programs. NeurIPS 2024.
7. Pollard T, Johnson A, Raffa J, Celi LA, Badawi O, Mark R. eICU Collaborative Research Database (version 2.0). PhysioNet; 2019. doi:10.13026/C2WM1R
8. Johnson A, Pollard T, Badawi O, Raffa J. eICU Collaborative Research Database Demo (version 2.0.1). PhysioNet; 2021. doi:10.13026/4mxk-na84
9. Anthropic. Claude Code, with the Claude Opus 5.5 model. https://claude.com/claude-code
10. Gow B, Pollard T, Nathanson LA, Johnson A, Moody B, Fernandes C, et al. MIMIC-IV-ECG: Diagnostic Electrocardiogram Matched Subset (version 1.0). PhysioNet; 2023. doi:10.13026/4nqg-sb35
11. OpenAI. gpt-oss-120b & gpt-oss-20b model card [Preprint]. arXiv:2508.10925; 2025.
