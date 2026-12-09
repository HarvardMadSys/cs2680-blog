---
title: "Show Your Work: Auditing AI Coding-Agent Benchmark Claims Against Raw Logs"
date: 2026-12-08
authors: ["Maher Harp"]
summary: "SYW is a tool that can verify whether coding-agent benchmark claims are actually agreed upon with the raw logs that were generated."
tags: ["evaluation", "agent-design", "benchmarking"]
draft: false
---

## Problem and Gap
For my COMPSCI 2680 final project, I chose the Product Track to work on ‘Show Your Work”, or SYW for short. SYW is a tool that can verify whether coding-agent benchmark claims are actually agreed upon with the raw logs that were generated. While doing Assignment 4, I noticed that a lot of the reported improvements with the relevant tasks were depended on multiple variables like the excluding failed tasks, overlooking retry costs, or comparing systems with different budgets, and more. This increased the time that it took to complete the assignment and the overall efficiency in my workflow. In one evaluation package, an agent was able to achieve 73.9% success by excluding 12 timeouts and eight crashes. 

While assessing this problem that SYW is meant to tackle, I noticed a lot of gaps with existing tools. Claude Code is able to inspect logs and perform calculations, while experiments tracked can check reported metrics against thresholds. However, SYW fills in these gaps from existing tools by combining explicit comparison rules, deterministic calculations, source references, and executable verification. My initial proposal had a target of a 15 percentage point accuracy advantage over the strongest surveyed alternative. The results gave me another framework with the tool as it was able to support a lower runtime and model cost, with more consistent answers. 

## System Design
SYW is able to accept a claim and logs in different formats, including CSV, JSON, split configuration and result files. I used Sonnet 5.5 to have converted the claim into a structured specification without calculating results. A python script is able to check benchmark versions, budgets, time limits, task coverage, and conflicting records. Claims attributing an improvement to the harness require the same model on both sides. Missing or incompatible evidence produces an insufficient evidence verdict. 

The design of SYW has the system to compute the success rate, cost per task, cost per solved task, or mean time per task. The system is organized where all benchmark tasks count toward the denominator. Also, failed attempts count toward cost. Cost per solved task is undefined when nothing is solved. The output of SYW workflow is brought with a supported contradicted, or insufficient evidence verdict, cited records, and an executable analysis script. With read-only inputs and resource limits, the script is ran in a Docket container. Structured claims bypass the model and allow fully local auditing. 

## Evaluation
For the evaluation in SYW, there were ten development packages, twenty held out packages, six additional synthetic A4 layout packages, five human written hard claims, five fresh packages, and three real A4 claims. There were 17 trap categories with around 20 to 50 tasks for every system that were covered in the synthetic packages. There were 36 packages in the synthetic comparison. There were also held out inputs that were frozen before evaluation. The use of baselines were also present with Claude Code, tool-free Opus 5.5, a scripted MLflow threshold check, and Qwen Code with a local 8B model. I also evaluated structured claim SYW and versions without fairness checks or container verification. 

The evaluated package condition pairs received three attempts, except the deterministic MLflow checks which was ran once. The model attempts used fresh sessions. Claude Code received 300 seconds and Qwen received 900 seconds. For evaluation and throughout SYW, the entirely correct audits needed to have a correct verdict, evidence, and numerical values with 1e-6. Throughout more evaluation, I also measured runtime, reported model cost, and answer consistency that was using a package-level bootstrap confidence intervals. There was also a separate pandas calculator generated reference values. I reviewed the held out and real data keys and manually audited five fresh packages. 

## Results
Throughout the evaluation for SYW, the results across the 36 pooled packages had a 108/108 correct attempts. This is compared with Claude Code which had 104/108. The median runtime was 3.4 seconds versus the 30.2 seconds. The reported model costs were $0.005 versus $0.29 for every audit. SYW outputted the same answer across all attempts on 100% of packages. This is compared with 89% for Claude Code. 

There was a reduction in held out accuracy to 80% when fairness was removed. These has failures in different models, tasks, budgets, and benchmark versions. MLflow was able to hit 70% held out accuracy and did not hit all six insufficient evidence cases; however, there was a better runtime and was faster than SYW. Qwen hit about 8% pooled accuracy. SYW, Claude Code, and Opus all answered the human written hard claims correctly. I was able to match SYW’s accuracy on the five fresh packages. The structured, local SYW answered all nine attempts across the three real A4 claims correctly. 

## Limitations
Although I was happy with the results of SYW compared with the existing tools, there were some limitations. Because of testing, most of the packages were synthetic and designed around known errors which limits generalization. The container verification has consistency rather than independent correctness since it shares calculation code with the audit. The manual baseline involved me. There was also a limitation in comparison because of infrastructure and different time limits. Through working in the project, I noticed some runs hit network failures with its original record retained and a response for Qwen needed a transcript based scoring. 

## Proposal’s Goals Reached and What Changed
Looking at the proposal, I was able to hit the 75%, 100%, and 125% goals. The 75% goals worked across the CLI pipeline, executable analysis, initial 30 package workload, and baseline measurements. The 100% goals were able to hit adding verification, sourced linked reports and figures, held out comparisons, and a reproducible repository. The 125% goal was able to hit and add an interactive viewer and evaluation on a fourth log layout. The 15 point accuracy improvement target was missed; however, the accuracy within five points on my manual workflow was achieved on the five fresh packages. The original ten-development and twenty held out split remained unchanged. The main design change narrowed the model from a tool using agent to a claim interpreter. Qwen and scripted MLflow checks expanded the available comparisons. There was also an expansion in evaluation as it had 440 held out attempts against 240 initially planned. 

## Links to GitHub Repository

Here is the link to the GitHub repository: https://github.com/MaherHarp/ShowYourWork-AuditingAICoding-AgentBenchmarkClaimsAgainstRawLogs 

## AI Usage and Cost
The proposal, creation of five hard claims and their keys, completed the fresh manual audits, reviewed held out and real data keys, and made the methodological decisions were all myself. 

Claude Code aided with the code, testings, evaluation runners, helpful figures, and documentation throughout the project to be able to assess and look at to know what to tackle if there was a problem. There were tests that caught a parser silently ignoring a CSV, while inspecting generated claims exposed wording that revealed the intended confound. There was also a rerun that had overwritten two failed transcripts. The cost had an evaluation usage totaled about $44 in the list price model cost. Of course, this cost does not include the human review time.

