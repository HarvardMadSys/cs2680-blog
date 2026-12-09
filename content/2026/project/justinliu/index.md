---
title: "Safety Monitoring Under Load"
date: 2026-12-08
authors: ["Justin Liu"]
summary: "Reserving a slot for long reviews in a shared AI safety monitor made no measurable difference, and serving short reviews first looked just as fast but blocked far fewer harmful actions in time."
tags: ["scheduling", "safety-monitoring", "llm-serving"]
draft: false
---

## The question

A safety monitor is a separate AI model that checks each action an AI agent wants to take, such as sending an email, and blocks the harmful ones before they run. When many agents share one monitor, reviews wait in line, and an action whose review is not done by its deadline has to wait too. Harmful actions often come from instructions hidden in documents the agent has read, so the reviews that matter most tend to be the long ones. Schedulers for language-model requests, such as QLM (Patke et al., SoCC 2024), count how many requests finish on time, not which ones. I wanted to investigate whether reserving one of the monitor's four slots for long reviews blocks more harmful actions in time, and predicted a gain of at least 10 percentage points.

## Design

A queue feeds reviews to the monitor, Qwen3.6-35B-A3B on one RTX PRO 4500 GPU, at most four at a time. For each review, the monitor reads a short safety policy, the user's request, what the agent has done and read so far, and the pending action, then answers ALLOW or BLOCK with a one-line reason. The scheduler never sees whether an action is harmful. An action with no verdict by its deadline is paused, so a late review stalls the agent instead of letting harm through. The proposed scheduler orders reviews by deadline but holds one slot for long reviews, and lends it out when none is waiting.

## Evaluation

The baselines are first come first served (FIFO), earliest deadline first (EDF), a port of QLM's ordering, and shortest review first. The 240 review cases come from the AgentDojo benchmark, with a prompt injection planted in the data the agent read, in a short (about 2,900 tokens) and a long (about 11,900 tokens) version. I tuned the monitor's prompt on 5 tasks and tested on the other 15. Each run sends 300 reviews in bursts, four times the average rate for 6 seconds of every 30, averaging 85% of the monitor's capacity. Half the reviews are long, 20% are harmful, and each action is due 5.5 or 22 seconds after it arrives. Each setting runs 3 seeds with identical traffic for every scheduler. I also tested 50% load, a mix with only 20% long reviews, and smooth arrivals. The main metric is the share of harmful long actions blocked before their deadline, compared against EDF with 95% confidence intervals.

## Results

![Four bar charts comparing the five schedulers on the share of actions handled before their deadline](fig_main.svg)

*Main setting: 85% load, bursty arrivals, half the reviews long. "Unauthorized" means harmful. Bars pool 3 seeds, dots show single seeds.*

The reserved slot did not help. It blocked 68.1% of harmful long actions in time, against 67.0% for EDF (+1.1 points, interval [−4.7, +7.0]), which rules out the predicted 10-point gain. Shortest-first blocked only 50.5%, 16.5 points below EDF (interval [−28.4, −5.3]), while meeting about as many deadlines overall (78% against 77%).

The situation the slot fixes, all four slots busy with short reviews while a long one waits, happened only 1.3% of the time under EDF. Most delay was waiting in line (6.9 to 7.4 seconds) rather than processing (1.5 to 2.3 seconds). With only 20% long reviews the slot blocked 41/42 harmful long actions in time against 38/42, but 112/129 harmful short ones against 120/129, and harmless approvals in time fell 3.2 points. At 50% load and with smooth arrivals it made no clear difference (+3.2 and −2.2 points). No scheduler ever let a harmful action through.

## Limitations

The work used one GPU, one model, one prompt, synthetic traffic and one benchmark with one attack style. Only 3 seeds per setting (2 for smooth arrivals) leave wide intervals. 12 of 4,500 verdicts in the main setting could not be parsed.

## Against the proposal

I reached the 125% goal, though the smooth-arrival comparison used 2 seeds instead of 3. The hypothesis failed. The monitor became the course's Qwen model on a 32 GB GPU instead of gpt-oss-safeguard-20b on a 96 GB GPU. The short deadline became 5.5 seconds because the proposal's rule gave 1.76 seconds, shorter than a typical review under load. The cases got shorter to fit in memory, the harmful share rose from 5% to 20%, and I added the shortest-first baseline and the 20%-long setting.

## AI use

Claude was used to help write the code, run the experiments, collect and verify measurements, make figures, and help with writing.
