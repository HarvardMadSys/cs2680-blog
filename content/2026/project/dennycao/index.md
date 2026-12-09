---
title: "Inbox Agent"
date: 2026-12-08
authors: ["Denny Cao"]
summary: "A private Gmail agent that keeps my recruiting tracker and calendar up to date and triages my inbox."
tags: ["agent-design", "evaluation", "optimization", "privacy"]
draft: false
cover: "cover.webp"
coverAlt: "The Inbox Agent tracker page on my real inbox, with company names anonymized"
---

## Introduction

My proposal was changed given the time constraints and workload for other classes, as my original idea proved to be too ambitious.

Last fall---recruiting season---I applied to over a hundred companies, internship programs, and events. I tried to keep everything tracked via Simplify, but as the semester went on, as I applied to more and more job postings and classwork piled on, the tracker became increasingly stale. Each application generated a stream of follow-up emails: online assessments, interview invitations, scheduling links, rejections, and occasionally offers, and it became tedidious to go and manually input each change so eventually, I stopped doing it. My Simplify export had 209 rows, of which 179 (86%) had never received a status update after the initial application. There were also 79 companies appearing in my email that weren't in Simplify at all.

I wanted a system that could maintain the tracker for me. But I also wanted something that could answer a more general question: after being away from my inbox for a few days, which emails actually need my attention? This led to Inbox Agent, a Gmail agent that turns email into structured personal workflows. It maintains a recruiting tracker, generates a calendar of upcoming events, triages the inbox, and supports additional trackers for orders, bills, subscriptions, and travel.

Email is a surprisingly difficult source of structured information. Consider a single internship application. The initial confirmation might come from Greenhouse, an assessment invitation from HackerRank, an interview scheduling link from a third-party service, and a rejection from a recruiter's email address. These messages may have different subjects, senders, and thread IDs despite referring to the same application. A useful tracker needs to recognize that these messages belong together, extract the relevant events, and maintain a consistent timeline.

## Design: Selective Inference

The pipeline has seven main steps:

1. **Import headers.** Gmail is accessed using the `gmail.metadata` OAuth scope which allows the importer to retrieve metadata such as senders, subjects, dates, labels, and thread IDs.
2. **Route messages.** Deterministic rules identify bulk mail, calendar invitations, known recruiting platforms, Gmail categories, and potentially relevant recruiting messages. Messages already judged irrelevant can be skipped.
3. **Fetch selected bodies.** Only messages that pass the routing stage are fetched through a separate, read-only Gmail login.
4. **Clean and redact.** HTML is converted to text, quoted replies and signatures are removed, and sensitive information such as phone numbers, addresses, meeting IDs, and one-time codes is redacted. URLs and email addresses are replaced with their domains, preserving useful signals such as `greenhouse.io` or `zoom.us`. 
5. **Call a model.** A single model call extracts structured information as JSON.
6. **Update local state.** Deterministic application logic merges company aliases, reconstructs event timelines, and updates the appropriate trackers.
7. **Cache and audit.** Results are stored in SQLite and cached by email, model, and prompt version.

We found that the second step was extremely important, as by routing on metadata before fetching bodies kept 88% of emails away from the model. On my inbox, this reduced the cost of a full two-week triage by 91% and its runtime by 78%, without reducing the number of important threads found.

For each company, Inbox Agent maintains an event timeline containing applications, assessments, interviews, decisions, and other recruiting-related events. It normalizes company names and merges aliases so that messages from different platforms can belong to the same company. Status updates follow the timeline rather than simply following email arrival order. A later event advances the status when appropriate, while reminder emails do not create duplicate events. Rescheduled or canceled events preserve the original date as a canceled entry. The tracker also includes a monthly calendar, upcoming events, and an `.ics` export.

On my inbox, it identified 154 companies (129 job-related and 25 program-related) from 863 recruiting emails, counting event invitations. The resulting tracker contained 34 processes in progress and 5 offers.

The second application is inbox triage. The model classifies threads into six categories:

- Reply
- To do
- Waiting on others
- Worth reading
- FYI
- Newsletters

Each thread receives a one-line summary, an action, and an optional due date. The interface links directly to Gmail and lets me read the cleaned thread without opening Gmail separately.

The same pipeline also supports daily briefings and trackers for orders, subscriptions, bills, and travel.

## Evaluation

I evaluated the system on two separate tasks: recruiting extraction and inbox triage.

### Recruiting extraction

For recruiting, I created a hand-labeled evaluation set of 321 emails. It included every candidate identified by the header rules, along with seeded samples of emails outside that set. Recall was weighted by the size of each sampling group to estimate performance across the entire inbox.

The evaluation contained 33 relevant emails across 11 companies. Six companies appeared across multiple threads, and five appeared across multiple domains.

I compared three approaches:

| Approach | True positives | False positives | False negatives | Precision | Weighted recall |
|---|---:|---:|---:|---:|---:|
| Header rules only | 30 | 142 | 3 | 17% | 52% |
| Headers + model | 30 | 25 | 3 | 55% | 81% |
| Model on everything | 30 | 26 | 3 | 54% | 81% |

Header rules alone were poor classifiers. They identified many irrelevant messages, producing only 17% precision, though they work well as a routing mechanism. Adding a model after the routing stage increased precision to 55% and weighted recall to 81%. Running the model on every email produced almost identical results.

I also compared several models using the same prompt:

| Model | Precision | Recall | Weighted recall | Event accuracy | Company accuracy | Cost per pass |
|---|---:|---:|---:|---:|---:|---:|
| Standard | 54% | 91% | 81% | 87% | 100% | $0.03 |
| Claude Haiku 5.5 | 61% | 85% | 63% | 86% | 100% | $0.08 |
| GPT-6 Luna | 59% | 91% | 81% | 80% | 97% | $0.05 |
| Gemini 3.5 Flash-Lite | 60% | 82% | 61% | 93% | 100% | $0.14 |
| Claude Opus 5.5 | 66% | 82% | 61% | 89% | 100% | $2.66 |

Standard tied for the best weighted recall at the lowest cost. Opus had the highest precision, but it did worse on recall: it missed 6 relevant emails where standard missed 3, giving 61% weighted recall against 81%, at more than 80 times the cost. There was also a consistent failure mode: every model missed recruiter outreach emails. These messages were difficult to distinguish from generic recruiting advertisements. On a separate 15-case synthetic hard set, only Gemini Flash-Lite and Opus rejected a templated recruiter blast. 

### Inbox triage

For inbox triage, I compared Inbox Agent against Gmail Important (The flag automatically given to certain emails) and Inbox Zero, an inbox management tool.

I froze a snapshot containing 772 unread threads over a two-week period. I used Claude Opus with my written definition of "needs you" as a reference, which identified 15 threads requiring attention.

The results were as follows:

| Tool | Threads flagged | Correct | Precision | Recall |
|---|---:|---:|---:|---:|
| Gmail Important | 60 | 8 | 13% | 53% |
| Inbox Zero | 13 | 4 | 31% | 27% |
| Inbox Agent | 17 | 13 | 76% | 87% |

Gmail Important flagged many newsletters and promotional messages. Inbox Zero's default rules missed several actionable messages because they were categorized as notifications or receipts. Inbox Agent achieved 76% precision and 87% recall against the reference, identifying 13 of the 15 threads that needed attention. One of the two it missed never reached the model: the header filter removed it (see Header filtering below).

I also compared different models on a 38-case synthetic triage benchmark. Both Haiku and Opus classified all 38 cases correctly, while Haiku cost approximately $0.007 per run compared with $0.245 for Opus.

For this workload, the more expensive model did not provide a measurable accuracy advantage.

## System Optimizations

### Header filtering

On my real inbox, the last 14 days contained approximately 847 threads, of which 104 passed the header filter.

I compared running Haiku on every thread against running it only on the routed threads:

| Configuration | Runtime | Billed cost | Important threads found |
|---|---:|---:|---:|
| No header filter | 189 s | $0.172 | 19 |
| Header filter | 42 s | $0.015 | 19 |

The header filter reduced billed cost by 91% and runtime by 78%, while finding the same 19 important threads. Of the 728 threads removed by the filter, Haiku flagged 11, but Opus agreed that only one contained an action requiring attention.

The filter therefore provides a useful tradeoff: it substantially reduces model exposure and cost, but it is not perfect. On this inbox, one actionable thread was filtered out. With more time, we can probably tweak the filter such that this is not missed by making it less strict as inference is not that costly under these constriants. 

For the entire recruiting history from August 2025 onward, the model processed 3,324 of 28,329 emails (12%), using approximately 3.9 million input tokens. Processing every email was estimated to require approximately 33 million tokens. 

### Batching threads

My first implementation made one model call per email thread. This was simple, but each request incurred approximately 1.2 seconds of fixed overhead. I experimented with batching multiple threads into one request.

| Threads per call | Runtime | Cost at list prices | Bucket accuracy |
|---|---:|---:|---:|
| 1 | 31 s | $0.0100 | 74/76 |
| 5 | 15 s | $0.0064 | 76/76 |
| 10 | 12 s | $0.0055 | 75/76 |

Accuracy was measured across two random case orders, so the small differences are within expected run-to-run variation. Batching ten threads reduced the number of requests substantially and improved runtime. On my real inbox, it reduced triage time from 103 seconds to 42 seconds and cost from 2.0 cents to 1.5 cents, with the same number of important threads found against Opus.

One unexpected detail was that billed savings were smaller than list-price estimates suggested. The gateway already cached most of the shared instructions, which accounted for approximately 87% of input tokens. Most of the remaining cost came from output and reasoning tokens.

### Concurrency and reasoning

I also tested increasing the number of concurrent requests. More concurrency initially appeared faster, but the gateway began returning HTTP 429 rate-limit errors. With 11 batched calls in flight, the run took 31 seconds but accumulated 48 seconds of retry time. Four calls in flight took 42 seconds without retries.

I also experimented with disabling model reasoning. This made requests 32–45% faster and preserved accuracy on the synthetic benchmark. However, on my real inbox, it identified only 17 of 20 important threads, compared with 19 of 20 when reasoning was enabled. With a larger test set, we could see if this was just from randomness or there exists some info that is important that is being lost disabling reasoning.

## Limitations

There are several limitations to this evaluation.

**One user's inbox.** All real-world measurements come from my own Gmail account. My email habits, recruiting history, and distribution of messages may differ substantially from those of other users.

**Limited ground truth for triage.** The head-to-head comparison uses Opus as a reference rather than independent human labels. The number of positive threads is also relatively small, so the reported precision and recall should not be interpreted as universal performance guarantees.

**Incomplete recruiting evaluation.** The 321-email evaluation provides evidence about extraction quality, but the end-to-end tracker still needs a more comprehensive manual review. I have not yet completed the timed by-hand baseline, so I do not claim a specific number of minutes saved.

**Routing can miss important messages.** A bulk email may contain a personalized invitation, especially when a company uses a marketing platform. The filter can also miss invitations from domains the system has never encountered.

**Hosted inference is still a privacy tradeoff.** Redaction and selective routing reduce exposure, but some email content still leaves the laptop. A fully local model would remove this dependency.

**Baseline configurations matter.** Inbox Zero was evaluated using its default rules, rather than custom rules tuned to my inbox. Gmail's AI Inbox was not available on my Education account, and Fyxer applied no labels in my test.

These limitations are important because a system that performs well on one person's inbox is not necessarily ready to manage everyone else's email.

## What I Built and What's Next

I reached the main implementation goal: an end-to-end system that imports Gmail, selectively processes email, maintains structured trackers, and provides an interactive interface for reviewing the results.

The implementation contains approximately 5,600 lines of Python, 67 tests, and four synthetic benchmark sets. It runs locally, stores its state in SQLite, and supports a provider-neutral model interface.

The biggest lesson from this project was that the quality of an AI agent depends on much more than the model it calls. A relatively inexpensive model can perform well when the routing logic, input representation, task definition, and surrounding application logic are designed carefully.

There are three directions I would pursue next.

1. **Local inference.** Replace hosted inference with a small local model so that no email content needs to leave the laptop.
2. **More granular recruiting tracking.** Track individual roles rather than merging every application at a company into one record.
3. **Better routing.** Improve detection of personalized invitations sent through unfamiliar domains and bulk-mail infrastructure.

I would also like to test the system on other people's inboxes and complete the independent human evaluation of inbox triage.

Ultimately, Inbox Agent started as a way to stop manually updating my recruiting spreadsheet. It became an experiment in building useful AI workflows without treating an entire inbox as model input. The most effective optimization turned out not to be a more powerful model, but deciding which information the model needed to see in the first place.

## Links

- **Repository:** [INSERT REPOSITORY LINK]
- **Demo:** [Video made using Claude](https://drive.google.com/file/d/1GkYJmn3bwaZDj-ecFFUKRlMYjyRwN6VS/view?usp=drive_link)
- **Poster:** [Poster](https://drive.google.com/file/d/1zVGG17ADFcIwMee6HfPP-ySIKTkb_FBk/view?usp=drive_link)

## AI Use

I used Claude Code extensively during implementation. It wrote most of the code and tests and helped execute experiments and collect measurements.

My contributions were the project direction, system architecture, privacy requirements, routing policies, definitions of relevance and actionability, and evaluation design. I also personally hand-labeled the recruiting evaluation set and reviewed the resulting system behavior.

AI was particularly useful for accelerating implementation and running repeated experiments. It turned "try 5 and 10 threads per call, two random orders each" into a measured table in minutes, and it wrote the synthetic benchmark sets, which use fictional companies so they can be shared. Some issues I came across:

- **Failures cached as answers.** The first version of the model client stored gateway errors in the result cache. 29 of the 321 labeled-set calls failed with HTTP 503s, and reruns skipped them because they looked finished. I caught it when 29 labeled emails had no usable prediction; the fix retries failed calls on the next run instead of caching them.
- **A slow first version of batching.** The first batched implementation sent calls in rounds of three and waited for the slowest call in each round (62 s). The timing measurements exposed it. Keeping all calls in flight brought it to 42 s.
- **Truncated replies.** At a 400-token output limit, Haiku and GPT-6 Luna were cut off before finishing their JSON on 21 and 5 emails. The comparison table showed unparsable replies, so I raised the limit and made truncated replies retry.

In general, I detected problems the same way: controlled comparisons, the synthetic benchmarks with known answers, and recomputing figures from the raw logs rather than trusting a plausible-looking summary.

Model API spending for the project was about $10 at the gateway's list prices ($9.69 over about 12,500 calls), $7.85 of it on Opus reference runs.
