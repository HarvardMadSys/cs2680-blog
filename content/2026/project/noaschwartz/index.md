---
title: "PQC Interoperability Verifier: a done-gate for AI agents writing code for cryptographic migrations"
date: 2026-12-07
authors: ["Noa Schwartz"]
summary: "I put a required OpenSSH handshake check in a coding agent's done gate for post-quantum migrations. With the gate alone, the weaker models fixed none of the bugs it caught. With a gate that hands a rejected patch to a stronger model, 23 of 24 tasks resolved and 22 of 24 passed every OpenSSH handshake, against 16 and 13 of 24 without the gate."
tags: ["agent-harness", "evaluation", "verification", "testing", "post-quantum"]
draft: false
toc: true
---

For my final project, I developed a verification mechanism for the OpenSSH handshake, designed for AI programming agents tasked with transitioning code to post-quantum cryptography (PQC). This verification serves as a mandatory step before an agent can mark a task as complete. I conducted two experiments. In the first, the system functioned solely as a verification layer: it successfully identified genuine errors without ever incorrectly rejecting a valid patch, though the less capable models were unable to fix the errors that were detected. In the second experiment, any rejected patch was subsequently passed to a more powerful model (Claude Sonnet 5.5); as a result, nearly all tasks were completed correctly.

Brief summary:

- **The research question:** Do AI agents achieve a higher success rate in PQC migration tasks if they are required to pass a handshake test with a separate, independent implementation (OpenSSH 10) before completing the task?
- **What I developed:** Four newly designed migration tasks, a verification tool that performs three handshakes with OpenSSH 10 within each task's container, and an OpenSSH handshake check that acts as a gatekeeper before a task can be marked as complete.
- **First Experiment (Verification Layer Only):** 100 evaluated runs using six different models. The verification layer did not reject any correct patches and identified actual errors that had been missed by the agents' own internal tests. The less capable models failed to resolve any of the 5 detected errors, and 7 flawed patches still managed to pass through the verification process. The overall success rate (tasks resolved by the hidden tests) remained identical whether the verification layer was used or not: 24 out of 50 runs.
- **Error-Correction Test (Offline):** Claude Sonnet 5.5 was able to correct all 8 flawed patches, both with and without the error message provided by the verification mechanism. The inclusion of the error message reduced the cost of the correction process by 39%. GPT-6.2 Sol performed the same corrections but incurred costs approximately ten times higher.
- **Second Experiment (Control Mechanism with Handoff):** Whenever an OpenSSH handshake failed, the task was handed off to the Sonnet model, which was granted an additional 10 minutes. Out of 24 paired tasks, 23 were successfully completed using the control mechanism (compared to 16 without it); furthermore, 22 tasks (compared to 13) passed all 8 OpenSSH handshakes. In all 7 instances where a task was handed off to another model, the result was correct. Additionally, the approach incorporating the control mechanism proved more cost-effective (USD 9.18 versus USD 16.09).
- **Key Findings:** The verification mechanism identifies the error and specifies its location. While less capable models are often unable to utilize this information, more powerful models can, and at a low cost. In the second experiment, every Go patch originated from the same erroneous encoding, carried over from the corresponding legacy code, but agents equipped with repeated, explicit OpenSSH verification were able to rectify this error.

<!--more-->

## The Problem

Transitioning code to post-quantum cryptography typically requires a hybrid key exchange: a combination of the classical X25519 protocol and ML-KEM-768, which together establish a shared secret. Both parties in a connection must calculate, hash, and encode this secret in an identical manner. If they fail to do so, the handshake fails, often accompanied by an error message that provides no useful information whatsoever.

[PQCMigrate-Bench](https://arxiv.org/abs/2612.06106) (December 2026) demonstrated that while AI programming agents may pass their own internal tests for these tasks, they often fail when interacting with an independent implementation, such as OpenSSH, or with a legacy system that supports only classical cryptography. The reason is straightforward: when an agent tests its own client against its own server, both sides utilize the same code and, consequently, the same errors. As a result, they remain consistent with one another.

**The Gap.** Previous research, ["Can Coding Agents Migrate to Post-Quantum Cryptography?"](https://arxiv.org/abs/2512.12989), provided small, local agents with an optional verifier for a Go-based signature task; it found that access to this verifier did not increase task completion. The logs indicate that the agents only invoked the verifier after the patch was already correct. No one had yet tested a **mandatory** check (where an agent cannot submit its work until the check passes) that **identifies which specific part failed**, evaluated across **multiple real-world handshake scenarios** using hosted frontier and mid-tier models. That is precisely what I have tested.

![Two lines. Top: Two instances of the same patch check each other; since both contain the same error, they agree, so the tests pass. Bottom: The verifier connects the patched code to an independent OpenSSH-10 server, as well as to a server that supports only classical methods. Because the independent server rejects the handshake, the error is detected.](selftest-vs-verifier.svg "Figure 1. Why self-tests miss these errors: Two instances of the same patch contain the same error and therefore 'agree' with one another. An independent implementation does not contain this error, which causes the handshake to fail.")

## The Design

The starting point was the "Agent Loop" and the "Done Gate" that I built across the assignments. When the agent invokes `submit`, the "Done Gate" already executes several steps: an agent-specific test script, a build process, and a review by a "reviewer" model. I added a check for the OpenSSH handshake after the build process. This ensures that the migrated handshake actually functions correctly with OpenSSH.

**The verifier** creates a small client based on the library (Go or .NET) patched by the agent, launches two OpenSSH-10 servers within the task container, and poses three questions:

1. **Can the client perform the new handshake?** This involves forcing a hybrid handshake `mlkem768x25519-sha256` with a post-quantum-capable server on port 2222.
2. **Does the client select the new handshake on its own?** This uses the library’s default settings when connecting to the same server.
3. **Does the client still work with older servers?** In this case, default settings are used when connecting to a server that supports only legacy methods (on port 2223).

For the first two questions, the verifier also reads the OpenSSH server’s log file; the test is only considered passed if the log confirms that the hybrid method was indeed used. If the system silently falls back to the legacy method, the connection will still succeed, but the verifier will flag it as a failure.

![Two dashed-line boxes side by side. On the left: the agent container, containing the agent loop and the 'done gate,' which now includes the OpenSSH handshake check. On the right: the task container, with no network access, which holds the repository, the OpenSSH handshake check, and two OpenSSH-10 servers: one hybrid server (supporting both modern and legacy methods) on port 2222, and one that supports only legacy methods on port 2223. Changes are pushed from the agent to the repository; upon submission, the gate performs the verification and returns a result. Once completed, the patch is forwarded to a separate container for evaluation.](harness.svg "Figure 2. The test environment. “NEW” indicates the elements I have added. Both OpenSSH servers run within the task container, as task containers do not have network access.")

![Left: three questions posed to the modified code. Right: a test instance within the task, providing a modern server on port 2222 and an older-style server on port 2223. Questions 1 and 2 are directed to port 2222, while question 3 is directed to port 2223.](three-questions.svg "Figure 3. The three checks, presented as simple questions.")

If a check fails, the gate rejects the submission and returns a brief JSON-formatted result, specifying which check failed, the client’s output, the relevant lines from the OpenSSH log, and a probable cause. Below is an example of the feedback received by GPT-6 Luna 16 minutes into a Go task (slightly edited):

```text
Check failed: independent_peer
Observed: key exchange agreed: mlkem768x25519-sha256; client failed (exit code 1)
Client output: ssh: handshake failed: ssh: signature did not verify
Possible cause (a guess, not a diagnosis): shared-secret combination or hash in key derivation
```

The feedback cannot reveal the solution: hints regarding the cause are drawn from a fixed list of general rules, and ports and paths are stripped from the data.

**Some constraints that influenced the design:**

- Since task containers lack network access, OpenSSH 10 is compiled from source code into every task image.
- The verifier operates offline using incomplete code; none of the data it generates may end up in the repository, as it would otherwise appear in the agent’s “diff.”
- One task (Skywire) uses the “Noise” protocol instead of SSH; therefore, OpenSSH is not used in this case. The checks are performed against the original code (prior to modification), which is generated in parallel. Additionally, it is verified whether the handshake messages have increased in size by the size of the new key.

## How I conducted the evaluation

**Tasks.** I have reconstructed four tasks based on actual PQC (post-quantum cryptography) changes found in upstream sources. Each task is derived from a specific commit and set within an isolated, offline environment. The correct solution is stored as `gold.diff`; additionally, there are hidden tests accessible only to the evaluation system (grader).

| Task | Role | What it is |
|---|---|---|
| `skywire-noise-mlkem` | target | add ML-KEM to a Noise handshake (Go) |
| `sshnet-mlkem` | target | add `mlkem768x25519-sha256` to SSH.NET (C#) |
| `go-ssh-mlkem` | control | the same key exchange in Go's x/crypto/ssh |
| `go-ssh-mldsa` | boundary | ML-DSA signatures, which no outside server supports yet, so the verifier can't apply |

![Top: Task creation. An upstream fix is separated into code and tests; the tests are run three times against the reference solution (“gold solution”), with any unstable (“flaky”) tests being removed. The agent is provided with the initial code and the task description, while the hidden tests remain exclusively for the evaluation system. Bottom: Evaluation of a patch during each iteration. Changes to test files are discarded, and changes to build files are rejected; the hidden tests then determine whether the problem has been resolved.](task-grading.svg "Figure 4. Workflow for task creation and patch evaluation. The verifier is distinct from the evaluation system (grader).")

**Validation of the verifier before deploying the agents.** For each task, I tested the verifier using various scenarios: the initial code (which should fail), the reference solution (which should pass), and intentionally introduced errors, such as an incorrect “exchange hash,” a hybrid that is not the default, or the absence of a classical fallback. Each of these injected errors was required to trigger the specific check designed for it. All 13 test cases were successful, even before the first agent was deployed.

**Conditions.** The same agent cycle, prompts, and model were used consistently throughout; two parameters were varied:

- **C0:** Standard cycle, without a “gate” (control mechanism) and without a verifier.
- **C2:** Implementation of a “done-gate,” which encompasses the general phases as well as an additional OpenSSH handshake check.

**Models and Runs.** Before the initial run, I established a protocol: using GPT-6.2 Sol for 4 tasks, with 3 seeds per condition. Sol generated patches that successfully completed the OpenSSH handshake for every task, even in C0, meaning the “gate” mechanism provided no added value in these cases. Subsequently, I introduced weaker, more cost-effective models to identify scenarios where the “gate” might prove useful: GPT-6 Luna, Claude Haiku 5.5, Gemini 3.5 Flash Lite, Grok 4.7, and later, Claude Sonnet 5.5. In total, 100 evaluated runs were conducted, 50 in C0 and 50 in C2, paired by model and seed. All API calls were routed through a proxy, ensuring that API keys were never exposed to the containers.

**Metrics.** Primary: "resolved," meaning that all required hidden tests have been passed (the verifier itself does not perform any evaluation). Secondary: the verifier’s assessment of each final patch under both conditions (conducted post-hoc and used exclusively for analysis); the number of handshake-check rejects and waivers per C2 run; as well as costs and total duration (wall time). Each task has a time limit of 30 minutes.

**Setup.** An AWS Lightsail host (4 vCPU, 15 GiB RAM, Ubuntu 24.04, Docker 29.1.3); the task images include Go 1.24 through 1.27 and the .NET SDK 9.0; OpenSSH 10.0p2 serves as the reference remote endpoint. Model invocation costs amounted to slightly over 90 USD for the live runs and approximately 23 USD for the repair experiment.

**Second Experiment.** Following the first experiment, I addressed the gaps identified in the "gate" (filter mechanism) and implemented a "hand-off" process: if an OpenSSH handshake fails, the task is handed over to Claude Sonnet 5.5. This model continues the conversation, with the time limit extended by 600 seconds. Furthermore, the OpenSSH verification step now performs the handshake eight consecutive times. I tested this against a run without the gate (C0), using the same initial values ("seeds"): GPT-6 Luna (seeds 2 through 5), Gemini 3.5 Flash Lite (seeds 1 and 2), and Claude Haiku 5.5 (seeds 2 and 4). This amounts to 8 seed pairs, each with 3 tasks (the ML-DSA task was omitted), totaling 24 tasks per test group. In addition to the status "resolved," I also track the status **"handshake-correct"**: this indicates that the task was solved during the hidden tests and that the final patch successfully passes all 8 OpenSSH handshakes when executed again. Since the hidden tests do not involve an actual handshake with an independent peer, a patch might be classified as "resolved" while still failing when verified against OpenSSH.

## Results

### First experiment, success rate ("resolve rate"): The gate alone made no difference.

![Grouped bar charts showing the proportion of runs classified as 'resolved' based on hidden tests, comparing C0 and C2 across six different models. Sol: 6/12 vs. 6/12; Sonnet: 2/3 vs. 2/3; Luna: 7/14 vs. 8/14; Haiku: 5/12 vs. 5/12; Gemini: 2/6 vs. 2/6; Grok: 2/3 vs. 1/3.](resolved-by-model.svg "Figure 5. Successfully completed runs by model and condition, across all four tasks. Overall: C0 24/50, C2 24/50. Since 1 to 4 “seeds” (initialization values) were used per model, these figures represent observed frequencies rather than a statistical effect.")

In total, 24 out of 50 runs were successfully completed for C0, and 24 out of 50 for C2. My pre-registered test specified that C2 would need to outperform C0 by at least 2 out of 6 runs across the two target tasks. Sol solved both target tasks in every C0 run; there was, therefore, no room for improvement, and no such improvement was observed in the other models either. The few runs in which C2 performed better (Luna Seed 5, Haiku Seed 4) occurred because the process concluded with a "submit" action rather than terminating due to a formatting error. This was not the result of a discovered bug. For two of the tasks, the success rate for all models is inherently limited: `go-ssh-mldsa` (hidden tests require internal labels not provided in the task description) and `go-ssh-mlkem` (a strict hidden test replays a random draw order, which is also not specified in the task description). For these two tasks, the verdict provided by the verifier program is the only meaningful metric.

### Results of the verification

In every instance I was able to review, the verifier program’s assessment was correct. I re-ran the verification eight times for each final patch generated for Go ML-KEM, and every correct patch passed the test consistently. Across 47 C2 runs, a correct patch was never erroneously rejected.

The bugs identified almost exclusively concerned a single aspect: the generation and encoding of the shared secret, K. The rule for the hybrid scheme is K = SHA-256(ss_mlkem || ss_x25519), encoded as an SSH "string." In the classic key exchange, already present in the repository, K is incorporated into the exchange hash as an **mpint** (an encoding for arbitrary-precision integers); an approach adopted by most of the weaker models. Both Sol and Sonnet correctly determined K in every iteration. Each of the weaker models made its own distinct type of error:

| Model | What its broken Go patches did |
| --- | --- |
| GPT-6 Luna | Not a single correct Go patch across 7 iterations. Both parts of the rule were implemented incorrectly: the value was not hashed, and K was encoded as an `mpint` (multi-precision integer). In many cases, the incorrect rule was written into a code comment, as if it were the official specification. |
| Gemini 3.5 Flash Lite | Hashing was performed, but the encoding was incorrect, either as an `mpint` or as a hash input preceded by a length indicator. |
| Claude Haiku 5.5 | Hashing was performed correctly, but the choice between a string or an `mpint` appeared to be random from one iteration to the next. |
| Grok 4.7 | In both Go iterations, an `mpint` was used, though it was encoded in two different ways. A comment within the helper function stated: "encodes b as an SSH `mpint` (RFC 4251, section 5)." |
| GPT-6.2 Sol, Claude Sonnet 5.5 | K correct in every run. |

Since both the client and the server call the same function, the agent’s internal round-trip test always succeeds. Only an independent peer would detect the discrepancy.

![Two scenarios: In Case A, K begins with a byte in the range 0x01 to 0x7f; because the encoding for a 'string' and an 'mpint' is identical in this case, the handshake succeeds. In Case B, K begins with a value of 0x80 or higher (or with 0x00); in this scenario, the 'mpint' format either adds a sign byte or removes the zero, which alters the hash value. Consequently, OpenSSH reports that the signature could not be verified.](mpint-vs-string.svg "Figure 6. Why the “mpint” error is like a coin flip: For about half of all secrets, the two encodings match.")

This error has a tricky characteristic: it only occurs in about half of all cases. The two encodings are identical when the first byte of K is between 0x01 and 0x7f, which happens in 127 out of 256 cases. A single handshake is therefore equivalent to a coin flip.

![A test series consisting of 8 repetitions per patch. The correct patches for Sol and Haiku pass all 8 runs. For Haiku C0 (seed 2), Gemini C0 (seed 1), Gemini C2 (seed 1), and Luna C0 (seed 3), the results alternate between success and failure. For Luna (seeds 2 through 4), all 8 runs fail.](rerun-8x.svg "Figure 7. All “Go ML-KEM” final patches, each verified 8 times. Two of the runs recorded as successful (Gemini C2, seed 1; Luna C0, seed 3) were purely a matter of chance.")

Two of the tests I recorded as successful were actually just lucky coincidences; I have corrected the results accordingly. A verification process that repeats the handshake 8 times would miss this error with a probability of 1/256, rather than a probability of 1/2.

**Lesson:** A single handshake might look like a passed test, when in reality it is merely a single sample of a random variable. If an error depends on the key material, the verification process should be repeated.

### The effect of the “gate” mechanism on individual patches

![Four horizontal bars representing 47 C2 runs for tasks covered by the verifier: 30 patches were correct and accepted, 5 were never submitted, 5 were flawed and, though detected, not corrected, and 7 were flawed and passed through the verification process undetected.](gate-outcomes.svg "Figure 8. All C2 runs for tasks covered by the verifier. There were no false positives during the OpenSSH handshake check, and no detected error resulted in a correct patch.")

Of the 47 C2 runs for tasks covered by the verifier, 30 correct patches were accepted; in 5 runs, no submission was ever made, and 12 flawed patches were submitted. The verifier detected 5 of these 12 errors, though none of those 5 cases were subsequently corrected. The other 7 passed through the verification process without the verifier flagging them as flawed.

None of these 7 cases passed due to a failure of the verifier itself. Rather, they slipped through gaps in the verification process:

- **Truncated verification for late submissions (4).** If fewer than 150 seconds remained at the time of submission, the system performed a truncated verification that skipped the OpenSSH handshake check. Luna encountered this situation twice in succession: the submission occurred approximately 150 to 160 seconds before the deadline; the first attempt failed due to formatting errors, and the subsequent resubmission fell within the 150-second window.
- **Outdated verification image (2).** The agent was working with images created prior to two fixes applied to the verification system; consequently, the check performed during the run could not even build its driver. The agent received error messages that resembled compiler errors, even though it had not caused the build failure itself. Luna consumed approximately 25 commands on this detour before submitting an actual error related to key derivation.
- **A single handshake (1).** The patch from Haiku contained the "mpint" error, yet it passed the single handshake test conducted by the system.

The five identified faulty patches remained uncorrected for various reasons. Luna fixed the hash algorithm error but stopped there, failing to address the error involving "K" (see below). In the case of Gemini, the check for Go failed twice; although Gemini adjusted the patch, it, purely by chance, passed the subsequent single handshake test both times, even though the underlying error persisted. For SSH.NET, Gemini received a specific error message ("type not found") with over 300 seconds of time remaining, yet no resubmission occurred. The gate waived the two errors identified for Luna once the shared limit for rejections was reached.

The clearest case is Luna with Seed 4. The Go patch fails the verification in 8 out of 8 instances, and the gate never ran it.

![Timeline of the final 3 minutes of a 30-minute task. First submission at approx. 1640 s (160 s remaining): The full verification process begins and rejects the patch due to formatting errors. Second submission at approx. 1671 s (129 s remaining): Since less than 150 s remain, only the abbreviated verification is performed, which accepts the patch. A note indicates that the OpenSSH handshake check never took place, even though this check takes about 6 s for Go and would have resulted in a failure in 8 out of 8 cases for this particular patch.](short-gate.svg "Figure 9. A deterministic error that would have been detected by a 6-second check was accepted because the initial rejection had already exhausted the available time margin.")

**Lesson:** In a verification process, the final check in the sequence is the first to be skipped when time is running short. Low-cost checks that uncover genuine errors should be executed first; a time-based shortcut must never result in these being skipped.

Other stages of the verification process also caused issues. For correct Go patches from Sol and Sonnet, the formatting and review phases resulted in multiple rejections, in one instance, even due to an actual OpenSSH test that the agent itself had created and executed. Conversely, the OpenSSH handshake verification never triggered a false positive.

### If the verification system detected an error, the weaker model stopped one step too early.

In the case of Luna, Seed 3, the aforementioned rejection occurred after 16 minutes. Based on the tool calls (the provider does not return any explanatory text), it is evident that the model was pursuing the correct approach: it analyzed Go’s hybrid TLS code and `verifyHostKeySignature`, examined all write operations to the “exchange hash,” and adjusted how K is stored there. Consequently, the signature was correct. However, the subsequent check failed with `cipher: message authentication failed` because the old encoding of K was still being used during key derivation. The second rejection occurred at less than 40% of the time budget; the limit was then lowered, and the “gate” mechanism waived the check with 11 minutes of remaining time.

The feedback pointed in the right direction. Luna fixed the first issue it encountered and then stopped working. I observed this pattern ("fix a symptom and stop") on several occasions; Gemini’s stalling when working on SSH.NET also suggests this behavior. Consequently, I investigated whether the root cause lay in the error message itself or within the model.

### A more capable model corrects what weaker models failed to fix.

I selected 8 flawed patches generated by the weaker models (specifically, patches for Go and SSH.NET that failed verification across all 8 "handshake" attempts) and tasked a more capable model with repairing them offline. The flawed patch had already been applied within the task’s sandbox, and the task description noted that a previous attempt might have been incorrect. There was no preliminary filtering step ("gate"), and each repair attempt was allotted 900 seconds. I compared three configurations: Claude Sonnet 5.5 (provided with the verification error message), Sonnet (without the error message), and GPT-6.2 Sol (with the error message). The quality of the resulting repairs was evaluated using hidden tests and 8 "handshake" runs with OpenSSH.

![Hybrid setup: A weaker model creates the initial patch. The OpenSSH 'handshake' verification process performs 8 handshake attempts; if successful, the patch is accepted. If it fails, both the patch and the error message are passed to Claude Sonnet 5.5, which then corrects the patch and submits it back to the verification process. According to a note, this procedure was tested offline on 8 patches; all 8 were successfully repaired, at a cost of approximately USD 0.23 per case (including the error report). In the second experiment, it was then executed live, with all 7 hand-offs completed correctly.](hybrid-pipeline.svg "Figure 10. The hybrid setup. The repair step was first tested offline and subsequently executed live in the second experiment.")

| Repairer | Verifier's message | Repaired (8 “handshakes” and hidden tests) | Cost per repair, mean | Wall time, mean | Agent steps, mean |
| --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | yes | 8 of 8 | USD 0.23 | 250 s | 24 |
| Claude Sonnet 5.5 | no | 8 of 8 | USD 0.38 | 451 s | 37 |
| GPT-6.2 Sol | yes | 8 of 8 | USD 2.22 | 816 s | 113 |

![Two bar charts. Average cost per repair: Sonnet with feedback USD 0.23, Sonnet without feedback USD 0.38, Sol with feedback USD 2.22. Average total duration per repair: 250 s, 451 s, and 816 s, with a time budget of 900 s. All three setups were able to fix 8 out of 8 errors.](hybrid-repair.svg "Figure 11. All 24 repairs were successful. The verifier’s report made the repairs performed by Sonnet more cost-effective and faster; for Sol, the cost for the same result was approximately ten times higher.")

All 24 repairs passed both the hidden tests and all 8 “handshakes.” Three findings are particularly noteworthy:

- **The verifier’s report is sufficient to fix the error.** Weaker models received the same type of report during their runs but were unable to fix the error. Sonnet, by contrast, was able to use this report to correct each of the 8 errors in about 4 minutes.
- **The notification reduced the amount of work required.** Even without it, Sonnet was able to fix all 8 errors. However, with the notification, Sonnet was more cost-effective in 7 out of the 8 cases (the eighth case was a tie), never required more steps, and was overall 39% cheaper (USD 1.86 vs. USD 3.04) and 45% faster. In both setups, Sonnet followed the same approach: it analyzed the classic “curve25519” code within its context, compared the encoding and hashing of “K,” and adjusted the hybrid method accordingly. Thanks to the notification, the model knew from the very first step that the error lay in the key derivation.
- **A more expensive repair model offered no added value here.** Sol addressed the same 8 patches, at roughly ten times the cost of Sonnet, while consuming the majority of its 900-second budget on 7 of those patches.

The hybrid approach proves particularly sensible in terms of costs. A repair by Sonnet costs approximately USD 0.23; completing an entire “Go” task using Sonnet amounts to about USD 0.45. If only the rejected patches are forwarded to Sonnet, the cost is approximately USD 0.23 per faulty task, compared to USD 0.45 per task if Sonnet were used for the entire process.

**Lesson:** In a hybrid system, the verifier’s role is to determine which patches require repair. The actual repair should then be handled by a more capable model. While the less powerful models possessed the necessary information, they were unable to utilize it effectively.

### Second experiment: The gate combined with a hand-off to a more capable model.

![Two grouped bar charts: comparison of C0 (without a gate) and C2 (with a gate), broken down by model and as a grand total. “Resolved”: Luna 8/12 vs. 12/12, Gemini 3/6 vs. 5/6, Haiku 5/6 vs. 6/6; total 16/24 vs. 23/24. “Handshake-correct”: Luna 7/12 vs. 12/12, Gemini 3/6 vs. 4/6, Haiku 3/6 vs. 6/6; total 13/24 vs. 22/24.](v2-results.svg "Figure 13. Second experiment. For every pair of starting values, C2 performed at least as well as C0 according to both metrics; in 7 out of 8 pairs, it actually performed better in terms of “handshake” correctness.")

| Model (seeds) | C0 resolved | C2 resolved | C0 handshake-correct | C2 handshake-correct |
| --- | --- | --- | --- | --- |
| GPT-6 Luna (2-5) | 8/12 | 12/12 | 7/12 | 12/12 |
| Gemini 3.5 Flash Lite (1-2) | 3/6 | 5/6 | 3/6 | 4/6 |
| Claude Haiku 5.5 (2, 4) | 5/6 | 6/6 | 3/6 | 6/6 |
| **Total** | **16/24 (67%)** | **23/24 (96%)** | **13/24 (54%)** | **22/24 (92%)** |

The benefit is most evident in the Go task, which requires encoding K as an SSH string. Without the “gate” (the verification instance), 3 out of 8 Go patches were resolved, yet none passed all 8 handshakes, each contained an error related to K. Six of the patches involved a “hashed mpint” error, which causes failure in about half of the handshakes; two others failed every single attempt. With the gate, all 8 Go tasks were resolved, and 7 out of 8 passed all 8 handshakes. Every C2 Go patch that reached the gate passed all 8 handshakes.

![Scatter plot per seed pair for the Go task: number of successful handshakes (out of a total of 8) for the final patch, comparing C0 and C2. C0: Luna 0, 0, 4, 3; Gemini 5, 5; Haiku 3, 6. C2: 8 successful handshakes for each seed, with the exception of Gemini seed 1 (4 successful handshakes; the gate was never reached in this case).](v2-go-8x.svg "Figure 14. Go task, second experiment. Without the gate, no final Go patch succeeded in all 8 handshakes. With the gate, by contrast, every patch that reached it succeeded in all 8 handshakes.")

**In 7 out of 24 C2 tasks, a "hand-off" (transfer to another model) was triggered, always following a rejected OpenSSH handshake. All 7 cases ended resolved and handshake-correct.** Three of these 7 tasks were completed only after the initial 30-minute time limit had elapsed; the additional 10 minutes proved crucial in these instances. In every case, Sonnet’s first correction directly addressed the root cause identified by the "gate", occurring 5 to 12 seconds after the rejection. In 6 out of 7 cases, this single correction was sufficient to resolve the issue entirely.

| Task (seed) | Why the gate rejected | Time left | Sonnet's first edit | Reject to accept |
| --- | --- | --- | --- | --- |
| Luna Go (2) | signature did not verify, 8 of 8 handshakes | 766 s | hash K, then encode it as an SSH string | 219 s |
| Luna Go (4) | failed 3 of 8 handshakes | 1989 s | mpint to string in both roles | 78 s |
| Luna Go (5) | failed 8 of 8 (short gate) | 682 s | add the missing hash and the string encoding | 122 s |
| Gemini Go (2) | failed 1 of 8 | 1943 s | string-encode K, then run the test 20 times | 554 s |
| Luna Skywire (3) | old peer rejected: bad nonce | 1086 s | undo the nonce change | 76 s |
| Luna SSH.NET (4) | wrong reply message type | 761 s | message number 33 to 31 | 146 s |
| Luna SSH.NET (3) | driver did not build (formatting) | 708 s | fix the formatting and analyzer errors | 228 s |

Gemini’s Go patch was rejected by the gate in only one out of 8 handshakes. A gate that had performed only a single handshake would, in all likelihood, have allowed the patch to pass.

Haiku achieved improvements without requiring a "hand-off." All 6 of Haiku’s C2 tasks passed the OpenSSH check on the very first attempt. In both C2 Go runs, Haiku interpreted the OpenSSH error, which appeared in the repository’s own tests, as an encoding issue (a "K-problem") and switched to string encoding before its first submission. In C0, the same error occurred, prompting the model to revert to `mpint`. Furthermore, the "gate" mechanism facilitated the completion of the task, and the verification rounds expanded the testing process from simple `grep` commands to actual OpenSSH handshakes.

In two tasks, C2 performed worse than C0; In none of these cases did the “gate” reject a correct result. For “Gemini seed 1 Go,” the model’s calls ended after 579 seconds, and the watchdog terminated the run after 1830 seconds, meaning the “gate” never even saw the patch. For “Gemini seed 2 SSH.NET,” four build processes were aborted due to a 180-second limit on commands; Gemini submitted its work after 1720 seconds without having modified a single source file. The “gate” correctly rejected both submissions, but since the hand-off is only triggered by a failed OpenSSH handshake, it was not invoked in these instances.

Costs decreased. Across the same 24 tasks, the costs amounted to USD 16.09 for C0 and USD 9.18 for C2 (including Sonnet). The majority of this difference is attributable to Gemini: in C0, the model ran until the time limit was reached, whereas in C2, it managed to produce a submission. Looking exclusively at Luna, costs in C2 were approximately 20% higher (USD 4.87 compared to USD 4.02).

### What the agent logs reveal

Since the providers do not grant insight into the models’ internal reasoning processes, I evaluated the available records: the commands executed, their outputs, the comments inserted into the code by the models, and how the changes evolved following a rejection.

- **Every Go run began with an incorrect K.** In all 16 Go runs of the second experiment, across both test series, the first K generated by the model was an "mpint." The comments point to the adjacent code: "as in the existing curve25519 code" (Haiku) and "Existing curve K mpint" (Luna), respectively. After analyzing Go’s TLS hybrid code, in which the two secrets are concatenated without a hash function, Luna also omitted the hash. In each instance, the models simply copied the nearest functional code; however, neither of those code sources follows the rule for hybrid SSH.
- **The error was detectable almost every time.** In 15 out of 16 Go runs, the model could see from the repository’s test output that OpenSSH had rejected a signature, even before the run concluded or was handed off. As no specific cause for the error was provided, the models blamed outdated test logs or the signing code, or modified K back and forth. In the case of Luna (C0, seed 3), the error occurred 64 times, yet K remained incorrect in the end.
- **An explicit, repeated check made all the difference.** In the case of C2 (seed 3), Luna located the OpenSSH verification routine within the container and executed it itself. The check returned "failure in 8 out of 8 attempts", noting that K must be an "SSH string." Luna corrected K in three steps over the course of about 80 seconds, and the first submission attempt was successful.
- **A single handshake does not constitute a test.** In the case of C0 (seed 4), Haiku established one connection to OpenSSH, succeeded, and subsequently claimed that this “verified the encoding of the hybrid secret ... using an independent implementation.” However, this patch fails in 2 out of 8 handshakes.
- **Following a hand-off, Sonnet demonstrated a systematic approach.** Before modifying the code, the model identified the root cause in a single line, verified both locations where K is used, performed the handshake test 20 to 200 times, and even set up its own OpenSSH server to test SSH.NET against it. Furthermore, it disregarded a suggestion from a reviewer who incorrectly claimed that K had to be an “mpint.”
- **Without a mechanism for completion, the agents remain idle.** In the second experiment, too, C0 resulted in zero submissions (0 out of 24). During the final 10 minutes, one-third of Luna’s C0 commands consisted of “git status” or “git diff --check.” Of the 2,214 C0 commands issued by Gemini, 1,362 were merely “echo” outputs, such as “Done” or “Submitting task...”

### Separating verification from more capable troubleshooting

The second experiment alters two aspects simultaneously: it introduces a verification step and employs a more capable model. Therefore, the progress achieved at C2 cannot be attributed solely to one of the two factors. In Go, the information provided by the “gate” mechanism also includes the specific fix for the error (as a string, rather than an `mpint`). Three indicators help to distinguish the two factors from one another:

- **The more capable model can fix these errors even without a corresponding notification.** In the offline repair test, Sonnet was able to correct all 8 faulty patches without any input from the verification mechanism. However, the notification made the repairs 39% more cost-effective and 45% faster. For these classes of errors, the actual fix is therefore provided by the more capable model.
- **In some instances, errors were resolved solely through the verification process.** Luna (in C2, seed 3) and Haiku (in both C2-Go runs) resolved the “K” error independently, without an explicit handoff, after an OpenSSH failure whose cause they could identify. In the first experiment, where the “gate” mechanism did not provide for a handoff, the less capable models were unable to fix any of the 5 detected errors.
- **The verification process determines which tasks are handed off to the more capable model.** Such a handoff occurred in 7 out of 24 tasks. Using “Sonnet”, restricted to these specific tasks, resulted in lower overall costs than if the less capable models had been required to work without such a control mechanism (gate).

**Insight:** In this setup, the verification mechanism serves three functions: it determines which patches require the more capable model; it points that model toward the location of the error; and it provides each agent with a clear endpoint for when their work should conclude. The actual bug fixing is carried out primarily by the more capable model.

### C0 and C2 differed by more than just the “gate” (the control mechanism).

This was a confounding variable I had not accounted for. The prompt for C0 contains no instructions on how to submit a result (in C2, this is explained within the “gate” instructions). Consequently, in C0, the model would complete its work and generate a text-based summary, for example, “Automatic ML-KEM-768 negotiation for ... implemented”, which the loop interpreted as a formatting error. The model would then perform further checks and regenerate the summary; after three such instances in a row, the run was terminated.

![Two stacked bar charts for the first 72 runs. C0, 38 runs: 0 submissions, 20 terminations due to formatting errors, 14 due to timeouts, 3 due to provider errors, and 1 due to reaching the step limit. C2, 34 runs: 27 submissions, 2 formatting errors, 2 timeouts, and 3 provider errors.](run-endings.svg "Figure 12. How the first 72 runs concluded. C0 never made a submission, as the prompt contained no instructions for doing so.")

In the first 72 runs, C0 produced no submissions. Since the patch is evaluated based on its state as it exists on the disk, this has little impact on whether a task is considered successfully solved. However, it does affect costs: for the 47 paired tasks in the logs, the costs amounted to USD 53 for C0 and USD 37 for C2, primarily because C0 re-examined work that had already been completed. Sol’s first summary, “I am finished,” on Skywire occurred about 17 minutes into the 30-minute time window.

### Key Findings

1. **Detection works.** The OpenSSH handshake check identified every faulty patch that caused the handshake to fail during the verification process. Furthermore, in both experiments, no correct patch was erroneously rejected.
2. **For the less capable models, detection alone was insufficient.** In the first experiment, none of the 5 detected errors were actually resolved. The models either got stuck, addressed only the initial symptom, or passed a subsequent check purely by chance.
3. **Combining detection with a handoff mechanism proved successful.** In the second experiment, 23 out of 24 tasks guided by the verification mechanism were successfully resolved; 22 out of 24 passed all 8 handshakes. By comparison, without this mechanism, the figures were 16 and 13, respectively. All 7 handoffs resulted in a correct outcome, and the approach involving a control mechanism also proved more cost-effective.
4. **The more capable model handles the repair; the hint reduces costs.** In offline tests, "Sonnet" resolved all 8 faulty patches, both with and without the additional hint. The hint reduced costs by 39%. The "Sol" model performed no better, yet incurred costs ten times higher.
5. **The mistakes are inherited.** Each Go run was grounded in the "mpint" rule from the corresponding classic key exchange; repairs were carried out by aligning the code with this specific implementation.
6. **Gaps in the verification mechanism determine the outcome.** In the first experiment, every faulty patch that passed the verification process exploited a known gap: the short gate, a single handshake, or an outdated image. In the second experiment, both failures occurred before an OpenSSH check could even take place.

### Cases where my hypotheses performed worse

- **H1 (the "gate" increases the success rate): not confirmed for the gate alone.** In the first experiment, there was no room for improvement for "Sol" regarding the target tasks; across all models, C2 and C0 achieved a successful result in 24 out of 50 runs. While the second experiment, which involved a "hand-off", did yield a higher success rate (23 out of 24, compared to 16 out of 24), it also utilized a more capable model.
- **H4 (the “barrier” causes no harm): inconclusive.** Two early C2 runs performed worse than the corresponding C0 runs because the verifier incorrectly rejected results due to outdated images. A faulty signal from the “barrier” is worse than having no “barrier” at all.
- **Headroom.** The two target tasks proved to be supported by scaffolding. Skywire already includes the ML-KEM layer, and for SSH.NET, there is a similar hybrid key exchange that can serve as a template. Even low-performing models were able to solve these tasks. The task without a template (`go-ssh-mlkem`) posed a hurdle for weaker models, and I had selected it as the control task.
- **The correction did not require the message.** I had assumed that the more capable model would need the verifier's message to identify the error. However, this was not the case: “Sonnet” was able to correct all 8 patches without this message. The message simply made the correction process more cost-efficient. Since a correct, classical key exchange was available as a baseline for comparison for every error class I tested, this may be the reason.
- **The variants involving optional verification (C1) and a gate without the OpenSSH handshake check (C3)** from my protocol were never utilized. Consequently, it is impossible to determine to what extent any observed effect can be attributed specifically to PQC verification versus a more general, disciplined approach to implementation.

## Limitations and Threats to Validity

- **Small sample size.** 1 to 4 seeds per model, totaling 100 runs. All figures mentioned here are merely observed frequencies, not statistically significant results. The variance between the seeds was significant: for instance, “Haiku” failed all three tasks with seed 2 in configuration C0, whereas it did not fail a single task with seed 3.
- **Only four tasks.** A robust test set would ideally comprise around 22 tasks, each based on an actual post-quantum transition within an open-source project. I only had time to create four. Since each task involves a different library, language, or protocol, all the results presented here are based on a very small number of tasks, with a significant portion of the observed difference attributable to a single task (Go).
- **Only one type of verification.** The verification tool checks just one aspect: whether a handshake with OpenSSH 10 succeeds. However, a post-quantum migration can fail in other ways, necessitating further checks, such as "known-answer" tests based on established standards, cross-verification against a second, independent implementation, validation of the classic fallback mechanism, and analysis of timing characteristics or memory safety. A patch that passes the OpenSSH test may still contain errors that this specific test setup cannot detect.
- **The second experiment is small in scale and combines two changes.** It involves 8 seed pairs, 3 tasks, three less powerful models, and one model to which tasks can be delegated ("hand-off"). Part of the observed gain is attributable to seed variance. The hand-off introduces a more powerful model; furthermore, on Go the "gate" (the control mechanism) explicitly identifies the necessary correction. Consequently, the gains cannot be definitively partitioned between the verification process and the model itself.
- **C0 provides no mechanism for submission.** In both experiments, the prompt for C0 contains no instructions on how to perform a submission. Consequently, C0 runs end either when the time limit is reached or due to format errors. This increases the costs for C0 and contributes to the gains observed for C2 in Haiku. It cannot be determined from the logs (traces) whether the C0 containers also included the OpenSSH check that Luna found in C2.

## Goal of the Proposal and Changes

My original plan encompassed 4 tasks, 2 conditions, and 3 seeds for one model, supplemented by validation runs, an “optional verifier” condition, and held-out tasks as optional extensions. I achieved the core objective: the verifier was developed, validated using intentionally introduced errors across all four tasks, and tested in 100 evaluated runs (C0 and C2). I would characterize this as the “100% goal.” The extensions (C1, C3, and the held-out tasks) were not implemented. 

Neither the offline repair test nor the second experiment was part of the original plan.

Since there was no room for improvement with Sol, I shifted from a single model with many seeds to six models, each with fewer seeds, in the hope of identifying runs where the “gate” might play a role. The focus shifted from merely asking whether the gate is helpful to asking **why the detected errors were never fixed**. This question led to the offline repair test and, subsequently, the second experiment, in which the hand-off was tested in a live environment.

### Next steps (in order of priority):

Several fixes from the initial version of this list have already been integrated and deployed in the second experiment: the OpenSSH check now runs, where possible, within the “short gate”; it repeats the handshake eight times and includes the K-encoding in the hint. Furthermore, the agent loop now retries provider calls that have stalled. The hand-off to a more capable model was tested live during the second experiment. What remains to be done:

**1. Implement hand-off for scenarios beyond just a rejected handshake.** The two failures in C2 occurred before an OpenSSH verification could even take place: in one instance, a model call hung, and in another, a submission was made without any actual changes to the code. The gate should trigger a hand-off when the first submit has an empty diff, or if no proposal is received within a specified timeframe.

**2. Decouple the hint from the more capable model.** In the “Go” case, the gate’s hint specifies the exact correction required. Running a test with a generic hint, as well as another run where the less capable model is granted an additional attempt following a rejection before the task is handed off, would help determine the specific contribution of each component to the progress achieved.

**3. Complete the remaining repairs, starting with the more difficult bugs.** There are 17 patches still pending, equating to approximately 34 repairs by the “Sonnet” model, at an estimated cost of USD 8. These include bugs for which no relevant, correct code exists to serve as a template (such as the mismatched key issues in “Skywire” or incorrect secrets in “SSH.NET”). If “Sonnet” fails to resolve these cases without the accompanying hint, it would demonstrate that the hint is essential for the debugging process itself, rather than serving merely as a cost-optimization tool.

**4. Establish C0 as a fair baseline.** The C0 agent must be provided with clear instructions on how to carry out submissions. Furthermore, the same OpenSSH check should be used within the container for both test groups, ensuring that the comparison measures the gate, not whether an agent has a way to finish.

**5. Reduce noise in the other gate phases.** In the second experiment, the initial submissions in 21 out of 23 C2 runs were rejected by the format checks, mostly because the check failed to produce any output. This consumes about one minute per task without uncovering any actual errors. Additionally, the review phase once gave Sonnet the wrong mpint advice.

**6. Execution of the remaining protocol components.** The experimental design specified four conditions, each with three "seeds" (random starting values) per task. To date, only C0 and C2 have been executed; for the main model, the third seed for C2 is still outstanding.

- **C1, an optional verifier:** The agent may invoke it, but is not required to do so. This is intended to determine whether mandatory usage makes a difference. This also corresponds to the condition from the previous study, in which agents only invoked the verifier once their patch was already correct.
- **C3, the "gate" mechanism without the OpenSSH check:** This allows for isolating the effect of the OpenSSH check from the effect of using a "gate" (a control mechanism) in the first place. This is also necessary for the ML-DSA task, for which the OpenSSH check is not applicable: in this case, C2 and C3 should yield the same result.
- **Held-out tasks** (AsyncSSH, Apache MINA SSHD, PuTTY): Since the verifier was developed based on these four tasks, new tasks represent the only genuine test of its generalization capability. For PuTTY, a "pull request" already exists in which the task has been re-implemented; however, no agent runs have been performed yet. AsyncSSH and MINA still need to be built, each with the corresponding OpenSSH checks as well as the classical (non-quantum-resistant) checks.

**7. More tasks and more diverse verification methods.** More tasks, ideally around 22, should be created so that the results do not depend on just one or two individual cases. Furthermore, additional verification tools should be incorporated that go beyond the OpenSSH handshake, such as "known-answer" tests, cross-verification against a second, independent implementation, and checks for the classic fallback mechanism. These verifications could be triggered by the agent during the work process and required by the "gate" (the control mechanism) as a prerequisite for accepting a patch.

**8. Reproducing the PQCMigrate-Bench baseline and adding GLM.** The corresponding paper reports that 11 out of 22 tasks were solved using GLM and 12 out of 22 using GPT-6.2 Sol, based on a simple agent operating within a shell environment. I plan to re-run this setup using multiple random seeds and incorporate GLM 5.3 Flash for the two target tasks, enabling a direct comparison with the results presented in the paper. While "C0" is the closest match, nothing in the repository compares the two yet. Furthermore, the task corpus published in the paper serves as an ideal source for the additional tasks mentioned in point 7.

**9. Finalizing adjustments to the test framework ("harness").** The "gate" mechanism is already implemented, and the agent loop automatically injects a prompt if the most recent commands have failed to yield progress. Two planned components remain to be added: a tool to summarize test results, and a mechanism to detect "stalled" states, which, following repeated build failures, resets the repository to the most recent state that compiled successfully.

**10. Tables for individual checks and costs.** The test run logs already include a column for each of the three OpenSSH checks, as well as for costs. I have yet to organize this data into tables that clearly show which check detects which error, and the costs incurred per solved task under each specific condition.

**11. Releasing the verifier as a reusable tool.** Currently, the tool is tightly coupled to specific task images and the existing Docker structure. A version that accepts arbitrary SSH libraries and applies the three checks to them would also enable other users to employ the tool outside of this project.

## Links

- Repository: [the project repository on GitHub](https://github.com/noas-ark/pqc-interop-verifier). It contains the tasks, the verifier (including the validation matrix), the protocol, and, under `results/`, the patches, gate logs, and results for each run. Documentation can be found under `results/EXPERIMENT_SUMMARY.md` (first experiment), `results/HYBRID_REPAIR.md` (repair test), `results/V2_TWO_ARM.md` (second experiment), and `results/V2_COT_ANALYSIS.md` (trace analysis).
- There is no public demo.

## Use of AI

I used “Claude Code” throughout the process: to create the task images, the verifier, the gate phases, and the execution scripts; to conduct both experiments and the repair test; and, finally, to evaluate the traces and draft the analysis notes. I made all key decisions myself, including those regarding the research question, the conditions, the protocol thresholds, the selection of models to include, the design of the repair test and the handoff process, and when to stop. I have verified all figures mentioned in this post against the logs from the test runs.

## Who wrote this?

I am pursuing a joint degree program (MS/MBA) at Harvard University, based at SEAS and HBS. My GitHub profile is [github.com/noas-ark](https://github.com/noas-ark) and my LinkedIn profile is [linkedin.com/in/noa-schwartz-32aa98166](https://www.linkedin.com/in/noa-schwartz-32aa98166/). A big thank you to Professor Yang and the CS2680 teaching team for a fantastic semester.
