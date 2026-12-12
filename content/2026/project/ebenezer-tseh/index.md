---
title: "When Exact Quotes Are Not Enough: Evidence-Grounded Diagnosis of Coding-Agent Failures"
date: 2026-12-08
authors: ["Ebenezer Tseh"]
summary: "I built a deterministic, standard-library Python CLI that verifies every line citation in an LLM's failure diagnosis against SHA-256-hashed run artifacts. Across a two-case held-out pilot, exact quote matching caught 13 formatting-drifted citations (0 fabrications), failed to beat a direct prompt on provisional quality, and showed that character-exact quotes still accompany wrong causal explanations."
tags: ["evaluation", "observability", "agents", "testing"]
cover: "cover.webp"
coverAlt: "Summary infographic of the agent_diagnosis local-first pipeline and two-case held-out pilot showing 10 of 18 verbatim quote matches, zero fabricated quotes across 13 formatting failures, and structured diagnosis failing to beat a direct prompt."
coverCaption: "Overview of the local-first citation-verification pipeline and headline negative findings from the two-case held-out pilot (113 offline unit tests pass in 0.870 s)."
toc: true
draft: false
---

When a coding agent submits a patch that fails evaluation, diagnosing *why* requires cross-referencing three separate artifacts: a long JSONL trajectory of tool calls, a unified patch diff, and a grading log. Asking an LLM to summarize those files is fast, but plausible summaries routinely reverse what changed, conflate test runs across iterations, or cite lines that do not say what the summary claims.

For my CS2680 Product Track project, I built `agent_diagnosis`, a local-first Python CLI that indexes failed-run files with exact physical line numbers and SHA-256 hashes, requests a cited JSON diagnosis from the hosted course model, and deterministically verifies every quoted snippet before a developer reads the report.

The headline result is a negative one—and more useful than a clean win. On two held-out failed runs from my Assignment 2 coding agent (`qwen3.6-35b-a3b`), **the structured CLI never outperformed a plain direct prompt** on provisional AI-assisted rubric scores: it tied `2/5` on `qutebrowser` while running 34% slower and ~19% more expensive, and lost `1/5` to `3/5` on `cachetools`. Across both diagnoses and a second-pass review, **all 13 failed citations were quote-formatting drift rather than fabricated text**, and an exact, character-for-character verified patch quote (`c10`) still backed a reversed causal claim.

---

## 1. Problem, Originating Incident, and the Gap

### The Problem

This project started from an operational failure in Assignment 4 (incident P1): task 12 ran in a 25-worker batch against a single SGLang server, stopped at turn 9 of 100 without repository edits, and produced an empty patch. The agent logged a timeout after a single attempt with roughly zero seconds left in its 600-second call allowance—matching its 600-second per-attempt timeout. Sorting out whether that failure came from prompt mistakes, agent retry logic, or server-side contention meant manually stitching together timestamps, trajectory entries, and harness logs.

### Closest Existing Systems and What Was Tested

In the October 28 proposal, I surveyed three closest observability platforms alongside a direct frontier-model prompt and a manual workflow:

| Alternative | Hands-On Evidence at Proposal Time | Status as of December 8 |
|---|---|---|
| **Direct frontier-model prompt** | Supplied the redacted P1 bundle in a session with prior project context (not blind; model version, wall time, and API cost unrecorded). Identified timeout, exhausted retry allowance, empty patch, and server-latency uncertainty. | Implemented and run cleanly as **Workflow A** (`direct`) on both held-out pilot cases. |
| **Arize Phoenix (20.26.1)** | Installed locally (69 s install, 10 s startup), manually converted the P1 incident (12 s execution), and ingested it (< 1 s). **Blocked:** PXI and LLM-based evaluations could not run because no LLM provider was configured. | Not installed or configured in the final project environment (`E: strongest existing system` remains **not ready**). |
| **Langfuse** | Official documentation reviewed only; no completed hands-on incident run. | Not installed or configured; no madsLoop adapter built. |
| **LangSmith (incl. Engine)** | Official documentation reviewed only; no completed hands-on incident run. | Not installed or configured; no madsLoop adapter built. |
| **Manual workflow** | P1 investigated and documented retroactively; no uncontaminated, prospectively timed baseline existed. | Missing on `qutebrowser`, not planned on `cachetools`; one separate guided walkthrough timed on `ansible-f327` (see Section 3). |

### Testable Gap

My proposal defined the gap as follows:

> From raw coding-agent incident exports, the proposed workflow will produce a verified, evidence-cited diagnosis with less human preparation and verification time than the strongest tested alternative, while maintaining diagnostic quality.

My proposal also noted explicitly that this gap remains unestablished until the three-tool hands-on comparison and timed manual baseline are completed. As documented in Section 6, those two external baselines remain unfinished; what this post establishes instead is how deterministic quote verification behaves head-to-head against a direct model prompt on real failed runs.

---

## 2. System Design

`agent_diagnosis` is implemented from scratch in **3,492 lines of Python** across 17 modules (plus **1,782 lines of unit tests** across 6 test files), using **only the Python 3.9+ standard library** with zero third-party packages. Rather than reusing Assignment 2 code directly, it follows the course's OpenAI-compatible HTTP shape, 300-second request timeout, and `CS2680_MODEL_STANDARD` environment fallback, while treating madsLoop `.jsonl` trajectories, `.diff` patches, and grading logs strictly as opaque bytes.

![System architecture of agent_diagnosis showing local SHA-256 indexing, independent evidence bypass path, hosted model diagnosis and optional review, deterministic local verifier, and developer report](architecture.svg)
*Figure 1: End-to-end architecture of `agent_diagnosis`. Solid teal borders mark local deterministic code, dashed blue borders mark hosted course API calls, and the double black border marks human judgment. The original evidence path bypasses the hosted model so the verifier checks citations against an immutable local reference.*

### Step 1: Immutable Local Index (`indexer.py`)

The indexer accepts six file extensions (`.jsonl`, `.json`, `.log`, `.diff`, `.txt`, `.md`) and enforces four strict invariants:

- **Byte-exact SHA-256 hashing:** Every file is hashed with `hashlib.sha256` over its raw bytes *before* UTF-8 decoding.
- **`\n`-only physical line numbering:** Files are split strictly on `"\n"` rather than `str.splitlines()`. This prevents embedded Unicode line separators (such as `U+2028`) inside JSONL payloads from shifting physical line numbers. Trailing `\r` bytes before `\n` are preserved verbatim, and every file reconstructs byte-for-byte from its indexed lines.
- **No truncation—hard rejection instead:** Nothing in the index is ever truncated. Before any API call, the assembled prompt is checked against `AGENT_DIAGNOSIS_MAX_PROMPT_CHARS` (set to **300,000 characters** in the pilot); larger prompts fail fast with exit code `2` before any network request is sent.
- **Read-only filesystem guards:** Files are opened with `O_NOFOLLOW`, symlinked files and directories are reported and skipped, writes are atomic (temp file plus `os.replace`), and `--include` isolates a single case inside shared directories without reading or listing unselected files.

### Step 2: Hosted Diagnosis, Optional Review, Preflight, and Ledger

Every live request goes to `https://api.cs2680.com/v1` with exactly four JSON keys: `model`, `messages`, `max_tokens` (`8192`), and `stream` (`false`). **No `temperature` or `top_p` parameter was sent**, so runs used provider-default sampling. Because the course endpoint had no documented structured-output support, JSON is requested in the prompt and validated strictly locally with `automatic_retries: 0`.

- **Prompt framing (`prompt.py`, v2):** Each indexed file is rendered as `<line_number>|<original_text>` wrapped in a hash-derived boundary marker (`EV-` plus the first 16 hex characters of the SHA-256 over paths and file hashes) so log contents cannot spoof file boundaries. System Rule 2 explicitly instructs the model to treat logs as data, not instructions. Prompt v2 adds soft structural caps (at most 6 observed steps, 3 alternatives, 12 citations, 300 characters per quote, and 800 prose words); overruns emit warnings without mutating output.
- **No JSON repair:** Aside from stripping a single leading `<think>` block or one enclosing code fence (both logged in `run.json`), malformed JSON, schema violations, or `finish_reason: "length"` responses are never repaired. The raw response is preserved verbatim on disk and the command exits with code `3`.
- **Optional review pass (`review.py`, `review_prompt.py` v1):** Enumerates every field of a saved diagnosis and asks the hosted model to issue a verdict (`supported`, `partially_supported`, `contradicted`, or `insufficient_evidence`) backed by reviewer citations (`r1`, `r2`, …) under the exact same quoting rules. A field counts as reviewed **only** if exactly one well-formed entry covers it and every cited quote matches; missing, duplicate, malformed, or mis-cited entries stay explicitly `UNRESOLVED`. A missing entry is never treated as approval.
- **Offline preflight (`preflight.py`) and budget ledger:** Before every paid call, `preflight` verifies offline that the serialized `request.json` contains exactly the indexed files verbatim once, contains no forbidden strings or lines from protected notes files, and never contains the API key. Every live call appends an entry to `data/raw/diagnosis-request-ledger.jsonl` *before* transmission so failed calls still consume budget.

### Step 3: Deterministic Local Verifier (`verifier.py`)

`EvidenceIndex` re-hashes every stored file on load and rejects tampered or corrupted indexes. A citation passes `match` only if:

1. `source` matches an indexed relative path exactly;
2. `1 <= line_start <= line_end <= line_count`; and
3. `quote` is a nonempty exact substring of the cited lines—**case-sensitive, whitespace-sensitive, with zero Unicode normalization and zero trimming**. For JSONL/JSON inputs, the quote must match the raw serialized line (including `\"` and `\n` escapes), not decoded values.

Every citation lands in one of eight explicit statuses: `match`, `quote_not_at_location` (lists up to 3 real locations in the file), `quote_not_found`, `source_not_found` (with `difflib.get_close_matches` suggestions), `source_not_indexed`, `invalid_range`, `invalid_citation`, or `duplicate_id` (fails every citation sharing the ID). Crucially, `verifier.py` embeds a permanent `REPORT_NOTE`: quote match does not assess whether the quote supports the associated claim.

---

## 3. Evaluation Method

The evaluation protocol (`docs/EVALUATION_PROTOCOL.md`) was written on December 2, 2026, before any pilot answers were generated.

### Workload Selection (53 Trajectories to 2 Held-Out Cases)

To avoid testing on cases already inspected during development, an automated inventory scanned all local Assignment 2 runs (excluding the Incident 001 family). Out of **53** trajectories across **13** distinct task groups with recorded outcomes (41 SWE-bench Pro evaluations and 5 custom `mytest` verified runs), **12** task groups had a failed or uncertain outcome, and **10** of those 12 were excluded for documented contamination, weak linkage, or empty-result reasons—leaving **2** held-out eligible failed cases (against the proposal's target of 12).

![Held-out workload selection funnel narrowing 53 Assignment 2 trajectories to 13 task groups, 12 failed groups, and 2 eligible held-out cases with documented exclusion criteria and the separate ansible-f327 walkthrough note](workload-funnel.svg)
*Figure 2: Held-out case selection funnel from `data/raw/evaluation-inventory.json`, showing why 10 of 12 failed groups were excluded, the two selected held-out cases, and the separate non-matched `ansible-f327` walkthrough.*

| Case | Origin | Failing Coding Agent | Stop Reason & Iterations | Indexed Bundle | Grading Outcome |
|---|---|---|---|---|---|
| **`qutebrowser-21b426b6`** | Assignment 2 SWE-bench Pro (2026-10-05) | madsLoop + `qwen3.6-35b-a3b` | `done` at iteration 43 | 4 files, 427 lines, 151,951 bytes | 1 failed, 27 passed, 3 rerun (`stdout.log` line 56) |
| **`tkem-cachetools-159`** | Assignment 2 custom test `mytest` (2026-10-05) | madsLoop + `qwen3.6-35b-a3b` | `no_tool_calls` at iteration 55 | 3 files, 231 lines, 183,418 bytes | 1 failed (`fail_to_pass: 0/1`), 192 passed (`pass_to_pass: 192/192`), `unresolved` (`verify.log` lines 8–12) |

Two model identities are strictly distinct throughout this study: **`qwen3.6-35b-a3b`** is the Assignment 2 coding agent that *produced the failing patches*, whereas the course API alias **`expert`** (underlying snapshot undocumented) is the model *diagnosing* those failures.

### Arms, Protocol, and Metrics

- **Workflow A (Direct prompt baseline):** `python3 -m agent_diagnosis direct`, sending the same indexed evidence with direct prompt v1 and collecting free-text diagnosis.
- **Workflow B (Structured CLI):** `python3 -m agent_diagnosis diagnose`, generating structured JSON with prompt v2, running `verifier.py`, and rendering `report.md`.
- **Workflow C (Structured CLI + Optional Review):** `python3 -m agent_diagnosis review` on Workflow B's output.
- **Workflow M (Timed manual baseline) & Workflow E (Strongest existing system):** Not completed. On `qutebrowser`, `manual-baseline.json` records `"status": "missing"` because `manual-002-notes.md` contained a fictional CSV-exporter worked example (`demo-csv-export-001`) rather than case findings (preflight confirmed none of its lines leaked into any prompt). No manual session was planned for `cachetools`, and Workflow E remained uninstalled.

Each active arm ran **1 trial per case** (vs. 3 planned) under identical settings (`model: "expert"`, `max_tokens: 8192`, 300,000-character prompt guard, dry-run + preflight before every live call). Outputs were scored on five binary rubric items (max **5/5**): **R1** outcome, **R2** observed sequence, **R3** stop-vs.-failure distinction, **R4** valid file/line support, and **R5** plausible alternative plus distinguishing check, alongside a separate count of demonstrable errors and severe unsupported claims. **Important caveat:** every R1–R5 score below is provisional and AI-assisted (scored by Claude against the evidence files and not independently verified by a human).

### Offline Software Verification and the Separate Ansible Walkthrough

Separate from the live pilot, the software itself was verified offline via two artifacts:

1. **Unit test suite:** `python3 -m unittest discover -s tests -t .` — **113 tests passed in 0.870 s** (re-run December 8, 2026 on commit `a484755`), covering deterministic indexing, exact quote matching, budget/ledger enforcement, non-destructive output writes, malformed/truncated JSON rejection, and review coverage accounting using faked API clients.
2. **Synthetic offline demo:** `python3 -m agent_diagnosis demo` — runs in memory over 2 synthetic files with 3 planted citations (`c1` exact match, `c2` rejected for `...` abbreviation, and `c3` exact match paired with a deliberately false claim), returning **2/3 matched, 1 rejected**.

Separately, I timed a guided manual walkthrough on a third case (**`ansible-f327`**, `data/raw/manual-003-notes.md`, prior familiarity noted as *"I don't remember this task"*), taking **11 min 42.092 s** to identify six failed parameterized collection-name tests and an `iteration_limit` stop at iteration 50. That stopwatch time is reported only as a single contextual data point—**not a matched baseline**—because it used a different case, included guidance, had no automated arm on the same case, and no human reading time was ever timed on Workflows A, B, or C.

---

## 4. Results (Including Where the System Lost)

### Head-to-Head Comparison: Structured CLI vs. Direct Prompt

On the two held-out cases, adding structured JSON citations and a second-pass review **never improved provisional diagnosis quality** over a plain direct prompt, while increasing token volume, API cost, and failure modes.

| Case | Workflow | Status | Quote Match | Rubric Score R1–R5 (Provisional*) | Demonstrable Errors | Severe Unsupported Claims | API Wall Time (s) | Prompt + Completion Tokens | API `cost` (Unitless†) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `qutebrowser` | **A: Direct** | Complete | n/a | **2 / 5** (1,1,0,0,0) | 2 | 1 | 14.008 | 46,517 + 1,226 | 0.105294 |
| `qutebrowser` | **B: Diagnose** | Complete; 6/14 claims flagged | **7 / 10** | **2 / 5** (1,1,0,0,0) | 2 | 1 | 18.720 | 47,666 + 2,974 | 0.125072 |
| `qutebrowser` | **C: B + Review** | Complete; **19/25 fields unresolved** | **5 / 10** (reviewer) | **2 / 5** (nothing withdrawn) | Caught 2/2 + overconfidence; missed 1; added 1 wrong challenge | 1 | 29.875 review (**48.595** total) | 51,888 + 3,868 (review) | 0.142456 review (**0.267528** total) |
| `cachetools` | **A: Direct** | Complete | n/a | **3 / 5** (1,1,0,0,1) | 3 | 1 | 97.685 | 56,269 + 1,039 | 0.122928 |
| `cachetools` | **B: Diagnose** | Complete; 9/13 claims flagged | **3 / 8** | **1 / 5** (1,0,0,0,0) | **5** | **2** | 19.040 | 57,418 + 2,156 | 0.136396 |
| `cachetools` | **C: B + Review** | **Failed: invalid JSON**; 26/26 UNREVIEWED | n/a | **Unscored** | None caught | n/a | 22.942 review (**41.982** total) | 60,872 + 4,117 (review) | 0.162914 review (**0.299310** total) |

*\*Provisional scores are AI-assisted (Claude) and not independently human-verified. †The course API returns a numeric `cost` field without a documented currency unit; values are reported as returned (`cache_read_tokens = 0` on all runs). Prompt character lengths ranged from 156,278 to 204,722, all under the 300,000-character guard.*

![Three-panel chart comparing Workflows A, B, and C across qutebrowser and cachetools on provisional rubric scores, API wall-clock duration, and unitless API cost](pilot-comparison.svg)
*Figure 3: Pilot comparison of Workflow A (direct prompt), Workflow B (structured diagnosis), and Workflow C (optional review stacked onto B) across both held-out cases. On `qutebrowser`, B tied A at 2/5 while taking 34% longer and costing ~19% more; on `cachetools`, B scored lower (1/5 vs. 3/5) with more errors, and C failed with invalid JSON.*

Three concrete losses stand out when measuring one level deeper:

1. **Structured overhead without a quality win:** On `qutebrowser`, Workflow B tied Workflow A (`2/5`, 2 errors each) while taking **34% longer** (`18.720 s` vs. `14.008 s`) and costing **~19% more** (`0.125072` vs. `0.105294`) due to schema framing and 2.4× more completion tokens (`2,974` vs. `1,226`). On `cachetools`, Workflow B cost **~11% more** (`0.136396` vs. `0.122928`) and scored **worse** (`1/5` with 5 demonstrable errors vs. `3/5` with 3 errors), even though Workflow A experienced a `97.685 s` single-call latency spike.
2. **The optional review pass changed zero scores:** On `qutebrowser`, adding review cost another `29.875 s` and `0.142456` in API cost. The reviewer actually caught both real errors and the diagnosis's unjustified `high` confidence—but its own abbreviated quote `r4` (`stdout.log` lines 50–52, shortened with `...`) failed `quote_not_found`, leaving **11 of the 19 unresolved fields** stuck as unresolved (only 6 of 25 fields resolved: 4 `supported`, 2 `insufficient_evidence`, 0 `contradicted`). It also missed an unsupported "misunderstood the task scope" claim and wrongly challenged a directly evidenced claim. On `cachetools`, the reviewer spent `4,117` completion tokens and crashed local parsing (`exit 3`): `Invalid control character at (line 166, column 285)`, leaving all **26** fields `UNREVIEWED`.
3. **Every failed citation was formatting drift, not hallucinated text:** Across the two structured diagnoses, **10 of 18** citations matched verbatim (`7/10` on `qutebrowser`, `3/8` on `cachetools`), plus `5/10` on the `qutebrowser` review—**13 failed citations total** across all three runs with quotes. Inspecting all 13 failures revealed **zero invented quotes**: 4 were abbreviated with `...`, 4 dropped or reordered keys from raw JSONL lines, 2 joined pretty-printed JSON lines, 1 joined non-adjacent substrings on one line, 1 truncated with an added closing `"`, and 1 expanded escaped `\n` sequences into real newlines. Because formatting errors occurred on accurate and inaccurate claims alike, the verifier flagged 6 of 14 `qutebrowser` claims and 9 of 13 `cachetools` claims regardless of causal correctness.

![Two-panel horizontal bar chart showing exact quote verification outcomes per pilot run and the root cause distribution across all 13 failed pilot citations](citation-breakdown.svg)
*Figure 4: Citation verification breakdown across the pilot. Left: exact matches vs. `quote_not_found` failures (and `cachetools` review's invalid JSON crash). Right: root causes of all 13 failed citations—every failure came from quote reformatting rather than fabricated evidence.*

### Case Study 1: Why Exact Quotes Did Not Stop the `qutebrowser` Reversal

The `qutebrowser-21b426b6` failure illustrates both what exact quote checking catches and what it fundamentally cannot catch.

![Three-column anatomy of the qutebrowser case comparing ground truth lines in stdout.log and the patch diff, Workflow B's reversed finding and self-contradictory explanation paired with verbatim match c10, and Workflow C's r4 ellipsis failure](qutebrowser-case.svg)
*Figure 5: Visual anatomy of the `qutebrowser` reversal. Even though citation `c10` matched `.diff` lines 28–31 character for character, the model still built a reversed and self-contradictory explanation on top of it—while the reviewer's correct critique was sunk by abbreviating `r4` with `...`.*

In `stdout.log` lines 48–49 (line 49 is 1,087 characters long), the held-out grading test failed on a single equality check:

```python
# stdout.log line 48
assert repr(values) == expected

# stdout.log line 49 (elided for identical option/value payloads)
E   assert "qutebrowser.config.configutils.Values(opt=Option(...), values=[ScopedValue(...)])"
        == "qutebrowser.config.configutils.Values(opt=Option(...), vmap=odict_values([ScopedValue(...)]))"
```

The left operand (`repr(values)`) is what the agent's patch printed: the original keyword label `values=` with a Python list. The right operand (`expected`) is what the held-out test required: `vmap=odict_values(...)`. Lines 29–30 of the submitted `.diff` confirm this directly—the patch read from `self._vmap` internally while keeping the printed label `values=`:

```diff
-        return utils.get_repr(self, opt=self.opt, values=self._values,
+        return utils.get_repr(self, opt=self.opt, values=list(self._vmap.values()),
```

Yet in `report.md` line 40, the model's `submitted_work_failure` finding got the direction completely backwards—claiming the patch altered `Values.__repr__` to *"expose an internal `_vmap` dictionary."* Both citations backing that finding (`c3` in `output.json`, joining two JSON lines, and `c4` in `stdout.log` line 49, a 573-character abbreviated excerpt that also triggered the pilot's only 300-character length warning) failed `quote_not_found`.

Even more revealing is `report.md` line 55 (`most_likely_explanation`), which contradicted itself inside the same paragraph—claiming the hidden test assumed `_values` while also stating that the patch printed `values=[...]` and the test expected `vmap=odict_values([...])`—all while claiming `Confidence: high` and `evidence_sufficient_for_root_cause: yes` even though `uncertainties[2]` admitted the task instructions were missing from the evidence. Crucially, that paragraph cited **`c10`** (diff lines 28–31), which **matched verbatim character-for-character**—proving that an exact quote gives a developer a fast pointer to the decisive code line, but does not prevent the model from building a wrong or self-contradictory causal story on top of it. (Workflow A's direct prompt also contradicted itself on `answer.md` line 24, claiming both that the patch passed `values=` and that the test expected `values=`.)

{{<collapse summary="Raw citation-check.json excerpt: flagged c4 vs. verified c10 (qutebrowser)">}}
```json
{
  "id": "c4",
  "source": ".../workspace/stdout.log",
  "line_start": 49,
  "line_end": 49,
  "quote_match": false,
  "status": "quote_not_found",
  "reason": "quote does not occur anywhere in '.../workspace/stdout.log'",
  "source_sha256": "a33fc981600c9f7723e9a9531ae51dd983085ef5e9c352831e9b65e7b9bd1229"
}

{
  "id": "c10",
  "source": "model_patch_...21b426b6....diff",
  "line_start": 28,
  "line_end": 31,
  "quote_match": true,
  "status": "match",
  "reason": null,
  "source_sha256": "acd30de14d2c5c80de48920ebe03a0cd86c12bcab81ea8dd629f96471ec3dd65"
}
```
{{</collapse>}}

### Case Study 2: Chronology and Context Errors in `cachetools`

On `tkem-cachetools-159`, `verify.log` lines 8–12 reported `1 failed, 192 passed`, `fail_to_pass: 0/1 passed` (`FAILED tests/test_method.py::CachedMethodTest::test_unhashable`), `pass_to_pass: 192/192 passed (0 regressions)`, and verdict `unresolved`. Because `test_unhashable` is a `fail_to_pass` test, it was expected to fail *before* any fix.

Workflow B nevertheless committed **five demonstrable errors** (while setting `determinable: true` alongside `evidence_sufficient_for_root_cause: false`):

1. Claimed the patch *"broke"* `test_unhashable` (misreading an unfixed `fail_to_pass` test as a regression).
2. Claimed the patch caused the cache key to include the possibly-unhashable instance (both diff branches on lines 10–11 and 21–27 drop the instance).
3. Named `test_dict`, `test_lru`, and `test_nospace` as early failures in `observed_sequence[3]` (trajectory line 40 shows those passing; the failures were the typed and weakref tests).
4. Presented the `"192 passed"` run from iteration 32 (trajectory line 103) as the final state, ignoring a later full run at line 142 that failed 3 tests before the agent stopped at iteration 55.
5. Blamed *"the agent's addition of `_hashkey` and `_methodkey` in `keys.py`"* in `alternative_explanations[1]`—the submitted diff contains **no `keys.py` changes at all**.

None of those five errors could be prevented by substring matching alone: they required understanding test-suite semantics (`fail_to_pass`), reading both sides of a diff, and tracking chronology across 55 iterations.

---

## 5. Limitations, Failure Modes, and Threats to Validity

- **Tiny sample size and single trial (N = 2, 1 trial/arm):** Only 2 of 13 local task groups qualified as held-out failed runs against the proposal's 12-case target, and budget constraints limited each arm to one trial. Results cannot be pooled into aggregate accuracy rates, and the `2 vs. 2` and `3 vs. 1` score gaps are not statistically significant.
- **Unverified, non-blind scoring and prior exposure:** All R1–R5 scores are provisional and AI-assisted (Claude; not independently verified by a human). Workflow formats differ, so scoring cannot be blind, and every candidate task ID appeared in the Assignment 2 Claude Code developer log (`claude_code_session.jsonl`). Furthermore, having now inspected AI outputs for both cases contaminates any future manual timing session on them.
- **Unmeasured proposal targets and missing baselines:** The proposed **≥30% active-time reduction** and **≥95% supported-claims rate** were never measured. No human investigation time was recorded on any automated arm, no matched manual baseline ran on either pilot case, no hands-on existing-system baseline (Phoenix, Langfuse, LangSmith) ran on either case, and neither planned ablation (deterministic checks off; citation verification off) was executed.
- **Mechanism limits (quote fidelity ≠ causal truth):** Exact substring matching catches altered quotes but cannot detect reversed assertions, stale iteration chronologies, or misread `fail_to_pass` semantics. Conversely, strict formatting sensitivity flags accurate claims whenever a model abbreviates long lines with `...` or drops keys from raw JSONL lines—and in Workflow C, a single abbreviated quote (`r4`) invalidated 11 reviewer verdicts.
- **Unpinned sampling and brittle JSON output:** Requests omitted `temperature`/`top_p` (provider-default sampling), no underlying model snapshot is documented behind the `expert` alias, and without API-enforced structured outputs, 1 of 2 pilot review passes (and 2 of 4 development calls) failed JSON parsing or hit `finish_reason: "length"`.
- **Character-count guard without a tokenizer:** The 300,000-character limit rejects oversized runs rather than truncating them, and no tokenizer was configured during the pilot (`token_estimate.available: false`), so exact token counts were unknown until the API returned. Soft length limits (such as 300 characters per quote) emit warnings only (`c4` passed at 573 characters).
- **Evidence asymmetries and reproducibility boundary:** `qutebrowser` lacked the list of expected fail-to-pass tests (stored in an excluded CSV), and `cachetools` contained pytest totals without full failure tracebacks. Locally, all raw outputs under `data/raw/` are git-ignored and the Assignment 2 traces are not redistributable; during verification, the original evidence files had been offloaded to iCloud and had to be cross-checked against the saved `request.json` evidence blocks (all seven SHA-256 hashes matched the index).

---

## 6. Proposal Goals (75% / 100% / 125%) and What Changed

My October 28 proposal defined three outcome tiers:

- **75% goal:** *"An end-to-end importer and evidence-cited report generator for the supported formats; three-tool survey with blocked paths documented; direct-model and manual baseline measurements on a small independent case set; reproducible artifacts even if no improvement appears."*
- **100% goal:** *"The 20-case corpus with a frozen 8/12 split, repeated automated comparisons, both ablations, and the planned human-effort study where recruitment permits. Deliver a usable CLI/viewer, measured conclusions, and an explicit verdict on the 30% target."*
- **125% goal:** *"A second agent-log format plus improved handling of one demonstrated boundary case, evaluated on additional untouched incidents."*

![Proposal goals vs. delivered scope scorecard showing partial completion of the 75% tier across 7 deliverables and quantitative contraction in held-out cases, trials, and API budget](proposal-progress.svg)
*Figure 6: Proposal vs. delivery scorecard. Four of seven 75%-tier components were completed, one was partial, and two external baselines (the three-tool hands-on survey and timed manual baseline) were not completed; 100% and 125% tiers were not attempted.*

### Honest Verdict: Part of the 75% Goal Reached

I reached **part of the 75% tier** and did not attempt the 100% or 125% tiers:

| 75% Deliverable Component | Status | Concrete Evidence |
|---|---|---|
| End-to-end importer | **Done** | `indexer.py` (6 file suffixes, SHA-256, `\n`-only lines, `--include` isolation) |
| Evidence-cited report generator & verifier | **Done** | `diagnose`, `verify`, `review`, `report.py`, `review_report.py`; 113 passing unit tests |
| Three-tool hands-on survey | **Not done** | Only Phoenix 20.26.1 was installed at proposal time (on P1, LLM path blocked); Langfuse/LangSmith docs-only |
| Blocked paths documented | **Done** | Phoenix provider blocker and missing baseline status documented in `docs/PILOT_RESULTS.md` and `docs/EVALUATION_PROTOCOL.md` |
| Direct-model baseline | **Done** | Workflow A (`direct`) run on both held-out cases |
| Timed manual baseline | **Not done** | Missing on `qutebrowser`, not planned on `cachetools`; separate guided `ansible-f327` walkthrough is not a matched baseline |
| Reproducible artifacts | **Partial** | Source code, 113 unit tests, protocol, results docs, and offline synthetic demo are committed; raw pilot outputs under `data/raw/` are git-ignored |

### What Changed Since October

1. **Failure domain shifted:** From Assignment 4 shared-server contention and timeout/retry failures (the P1 family) to Assignment 2 patch-correctness failures (`qutebrowser`, `cachetools`).
2. **Workload & trials contracted:** From 20 cases (8 dev / 12 held-out) × 3 trials to 1 development case (`python-pathspec-129`) + 2 held-out cases × 1 trial, using **10 of the 400 planned API calls (2.5%)**.
3. **Architecture simplified:** Dropped bounded/selective evidence trimming (always sending the full index under a 300k-character rejection guard), dropped deterministic timeline/clock reconstruction (`observed_sequence` became model-generated prose), and built Markdown reports only (no HTML viewer).
4. **Added an explicit second-pass review and preflight guard:** Added `review` (Workflow C) and offline `preflight` checks to enforce zero data leakage and strict accounting of unresolved fields.

---

## 7. Demo, Environment, and Reproducibility

Because the raw Assignment 2 trajectories and grading logs under `data/raw/` are non-redistributable and git-ignored, the project repository is kept private (as permitted by the course policy). Locally, the deterministic pipeline, 113-test suite, and offline synthetic demo run with zero API keys or external packages:

```sh
# Run the full offline unit test suite (no network)
python3 -m unittest discover -s tests -t . -v

# Run the offline 3-citation synthetic demo (no API call, no files written)
python3 -m agent_diagnosis demo
```

{{<collapse summary="Exact terminal output from the offline synthetic demo (re-run 2026-12-08)">}}
```text
$ python3 -m agent_diagnosis demo
SYNTHETIC DEMO: the evidence and citations are invented for this example.
Evidence: examples/synthetic-demo/incident (2 files, indexed in memory)
Offline: no API request, no files written.

c1  MATCH  SYNTHETIC-eval.log lines 5-5
    claim: The evaluation expected mode='strict' but the patch produced level='strict'.
    quote: "E   assert \"Settings(level='strict')\" == \"Settings(mode='strict')\""
    cited text contains the quote exactly

c2  REJECTED  SYNTHETIC-eval.log lines 6-7
    claim: The same fact, but the quote abbreviates the diff lines with '...'.
    quote: "E     - ... mode=...\nE     + ... level=..."
    quote_not_found: quote does not occur anywhere in 'SYNTHETIC-eval.log'

c3  MATCH  SYNTHETIC-eval.log lines 5-5
    claim: WRONG CLAIM: the evaluation expected level='strict'. The quote is exact, so quote match passes it anyway.
    quote: "Settings(level='strict')"
    cited text contains the quote exactly

quote match: 2/3 matched, 1 rejected.
```
{{</collapse>}}

**Verified environment (December 8, 2026):** macOS 26.5.1 (build 25F80), Apple Silicon (`arm64`), Python 3.13.9 (Anaconda, Clang 20.1.8), zero third-party dependencies, git commit `a484755`, `Ran 113 tests in 0.870s / OK`.

---

## 8. AI Use Policy Disclosure

I used Claude Code and Gemini, as permitted by the course policy, to help write and debug code, run experiments, check my records, create posters and figures, format this post, and get feedback on drafts of this post.
