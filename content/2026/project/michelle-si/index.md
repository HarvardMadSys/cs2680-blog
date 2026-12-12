---
title: "Making an AI call-feedback tool cheaper"
date: 2026-12-04
authors: ["Michelle Si"]
summary: "A cost of $841/month rather than $3550/month makes the cost-benefit analysis much more positive."
tags: ["caching", "evaluation", "system-optimization"]
draft: false
---

This past summer, I had the opportunity to work with Money Management International, one of the largest nonprofits in the United States dedicated to debt management. MMI is made up of about 100 counselors. These counselors answer between 5-10 calls every day from clients who need help with their debt and try to determine if the client is eligible for MMI’s flagship product, the debt management plan (DMP). Very simply put, when a client enrolls in a debt management plan, they pay MMI a monthly sum, and MMI distributes the money back to all creditors at negotiated lower rates. The goal of each counselor is to get as many eligible clients enrolled on DMPs as possible, as DMPs can save clients tens of thousands of dollars while leaving them debt free in a couple of years compared to decades.

There were a couple of problems with this system: all counselors are remote, so they have very little chance to interact naturally and learn effective call techniques from each other. Additionally, whether a person makes their first payment in a DMP or not is a 60-90 day lagged outcome variable, so counselors had no way to cognitively connect how they behaved on a call to a client’s outcome–the closest proxy was to measure whether the client created an account on MMI’s portal at the end of the call or not. To address these issues, we created a personalized feedback system for each counselor. Each day, the counselor will receive two “did well” and two “needs improvement” cards based on specific moments in the transcript. The interface shows them which call the feedback is referencing, and, in the case of “needs improvement” an alternate script showing a recommended behavior. This prototype was deployed to all of MMI over a pilot period of two weeks.

<!--more-->

However, we did not optimize for cost: every month, this tool would cost MMI an estimated $3500. To make this tool worth it for MMI to invest in, a simple cost-benefit analysis determined that MMI would need to increase enrollments by about 10% per month – which for DMPs, is a lot! For reference, only about 30% of eligible clients enroll in the DMP. Additionally, we would like the tool to be nearly real time, so a goal for this project was to also optimize speed.

The main tools we compared to is (1) One-shot Claude responses for feedback, (2) Enthu.AI, (3) Rippit. Other top-of-the-line QA companies did not have free demos available. Over the summer, (1) was heavily downvoted by all the managers and MMI exec through many verbal interviews. In general, Claude responses overemphasize empathy or avoiding “curt” sentences. At MMI, most counselors know to be empathetic, and the challenge is rather making sure to keep the empathy component contained enough to make sure the intake is done efficiently and a plan is recommended. Additionally, the “curt” sentences that Claude flagged were never truly curt. Usually, the minimally-cleaned transcripts (we will get back to this later) were just a bit choppy, and Claude misinterpreted slightly awkward phrasing, a consequence of the minimal clean, as behaviorally negative. To give more context, the calls come in in .json format, and the conversations are not split up into coherent turns; every second on the timestamp is associated with a phrase, so the sentences are all cut up.

## Comparisons with existing products

We created synthetic transcripts to preserve privacy and gave them to Enthu.AI and Rippit. Enthu.AI did a good job at qualifying empathy statements, though we were only given access to a very simple free demo, and the true power of Enthu is undetermined (as well as its cost). Its feedback took the form of the following:

> **Improvement Opportunities:**
>
> 1. **Deeper Objection Handling Prep**: While the customer was cooperative, the agent could have proactively addressed common concerns (e.g., credit score impact, card closures) earlier in the conversation rather than waiting for the customer to ask.
> 2. **Verification Process Gap**: When confirming the customer's identity, the transcript shows the response as the person's name rather than a date of birth and address — the agent should ensure full verification fields are confirmed and documented clearly.
> 3. **Explaining the 'Why' Behind Fees**: The agent mentioned the $45 monthly service fee and $50 setup fee but did not elaborate on the value these fees provide. A brief justification could reduce potential future objections or cancellations.
> 4. **Transition from Rapport to Business**: While rapport-building is great, the system saving delay led to an extended personal conversation. The agent should be mindful of balancing warmth with efficiency, especially for customers who may be on a time constraint.

These actually matched quite well with MMI’s official set of “tips and tricks” that we manually curated after many interviews with counselors and MMI’s exec but does not give turn-specific feedback like what the counselor could have said. Rippit, on the other hand, when given the set of tips and tricks, worked very well as a more finance-specific Claude engine and caught behavior-traps we synthetically put in the transcript. However, Rippit doesn’t offer Zero Data Retention for privacy purposes, and its feedback was often about accuracy of budget intake (which is much less of a problem at MMI, where this part is becoming more and more automated) rather than call behavior. Additionally, it was nice to experiment with Rippit because it gave us a cost target: Rippit would cost, very roughly, around $1400 a month. That became the number to beat.

## Design

MMI sends calls into a GCS bucket. One of the big design changes to speed up production was to use the Anthropic batch API on around 100 calls at once. Previously, we would run a script every night to process the calls that had come in. There was really no reason to wait until the end of the day to do this, especially because the calls were already naturally batched for us. Additionally, the batch API costs half as much!

There are three main components of the pipeline: (1) cleaning the transcript, (2) scoring the transcript on each of our 18 tips and tricks that we collected and designed manually, and (3) writing 2 good, 2 bad cards the counselors see each day. We wanted to optimize each of these components independently.

**Cleaning the transcript**

As mentioned earlier, the transcripts that we get from MMI are not split up into coherent turns. Over the summer, we used an LLM to clean up the transcripts before passing them into our scoring pipeline. This was actually very expensive ($0.249/call), and we never really questioned whether this step was needed quality wise for the transcript parsing–we figured that since eventually the counselors would see their own transcripts, it should be readable so they can see which parts of the transcript the feedback was coming from. In this project, we created a rule-based cleaner that would reconstruct the conversation from the original JSON without using an LLM. We also just tried passing in the raw transcript to see how much the models actually cared about the formatting of the conversation.

**Scoring the transcript**

Each of the 18 tips and tricks we curated over the summer is associated with a very long prompt that defines what constitutes a counselor doing well or doing poorly on that tip, as well as many edge cases (broken down into scenario, beginning of scenario, end of scenario, good response, bad response, caveats). Altogether, these prompts were about 26k tokens! In the original pipeline, we would make one API call for each tip for each transcript – each inference call would consist of one transcript and one tip.

Over the summer, we briefly thought about combining all 18 tips into one prompt. However, the reason we didn't do this was that, generally, we were worried about performance and didn’t have time to run an entirely new eval suite over this new prompting scheme. So, instead of treating this as a binary decision (either we make 18 API calls or we make one), we experimented with making 1, 3, or 6 API calls per transcript, with the tips distributed across these calls.

We also changed the way we did prompt caching. In the original pipeline, if we put the transcript first and the tip second, we could cache the transcript across all the API calls for a given client call. However, if we put the tips first, we could cache the tips across all 6,000 client calls that come in every month. The latter becomes much more interesting when we fuse multiple tips together, as a much larger proportion of the prompt is now something that is identical for every client call.

Additionally, we experimented with the format of the output. Previously, we asked Claude to reproduce the section of the transcript that it was referencing verbatim. Not only was this quite expensive (especially when the behavior took place over many turns), but Claude would sometimes slightly modify the quote, which made it difficult to find the corresponding moment in the original transcript. Instead, we numbered each turn of the conversation and asked Claude to give us the first and last turn that was relevant to the tip. We could then programmatically extract the quote. We found something super interesting in our production logs. 14.8% of all of the tip judgments were actually hitting our output token limit of 1024 (for certain tips, this number was as high as 51%). Because our code could not parse the incomplete response, these were essentially being treated as instances where the counselor exhibited neither a positive nor a negative behavior. So – two negatives. We were losing money AND feedback. This actually solved a mystery from the summer, where some tips would get 100% bad cards or 100% good cards, because their reasoning for the other side was thrown away.

Of course, we tried different models: Sonnet 4.6, Sonnet 5.5, Haiku 4.5, Haiku 5.5, and Opus 5.5. One of the things we wanted to determine was whether we could use a cheaper model to extract the moments in the transcript, and then use a more expensive model to write the actual feedback. The latter task is much more qualitative. For example, even if two models correctly identify that the counselor didn't explain the benefits of the DMP well enough, one might be much better at writing an alternate script than the other. Thus, we decomposed these two tasks, which allowed us to compare the quality of the cards without introducing the confounding variable of which tips the model chose to give feedback on.

As a side quest (because it was a glaring error and quite easy to fix), we made the system include many more guardrails. In October, the Anthropic API key that the production system was using became stale. However, because of how we were handling errors, instead of terminating the program, the program was continuing to attempt to process calls. Additionally, when the program couldn't find enough instances of positive and negative behavior for a counselor, it would go further and further back in time to look at more of the counselor's calls. The combination of these two things resulted in a month-long outage that went unnoticed

To address this, we made a couple of changes: (1) if an error occurs that cannot be resolved by just making the API call again (an invalid API key, no more credits, a retired model, etc.), we terminate the run, (2) we put a cap on how far back in time the program can look for feedback for a counselor (7 days or 40 calls), (3) we make sure that an unsuccessful run cannot overwrite feedback that the counselor already has, and (4) we put a cap on how much the pipeline can spend across multiple runs. These were heavily influenced by the time caps/spend caps we implemented in Assignments 2-4 to control agent behavior.

## Evaluation

One of the difficult things about evaluating this project was that there are a couple of different ways to define the quality of the feedback. Over the summer, when we were developing the prompts for each of the tips, my partner and I created the gold labels for whether certain moments picked up by Claude were good/bad behaviors with respect to a single tip. We had 266 of these excerpts in our dev set and 302 in our test set, spanning 140 and 160 calls respectively.

However, classifying an excerpt of a conversation and finding that excerpt given the entire transcript are two very different tasks. The latter is much harder and the core of the product. So, we evaluated both, but put much more emphasis on the latter task when determining which system we would actually recommend to MMI.

**Baselines**

Our baseline was running our original set of prompts on the cleaned transcripts that we had used to create our labeled dataset (let’s call this E0). However, the text being passed into our production pipeline was not necessarily cleaned in the same way as the text from which we had extracted our labels. So, we ended up implementing and measuring the entire production pipeline (including the LLM clean), which we call PE0. All of the claims that we make about replacing the system at MMI are relative to PE0.

Additionally, because we discovered the token truncation bug that was making us throw out feedback, we wanted to create a baseline where the only thing we changed was fixing this bug. Otherwise, it would be quite difficult to disentangle how much of the improvement was due to the actual optimizations we were doing and how much was just due to fixing an issue in the original product.

**Quality**

For the classification task, we measured 3-way accuracy, false negative rate, and false positive rate. For the extraction task, the two numbers that we cared the most about were bad recall (of all the instances of a counselor exhibiting a negative behavior that we labeled, how many did the system actually find?) and good recall (the same thing for positive behaviors). Because the goal of this project wasn't necessarily to improve the quality of the product but rather make it cheaper while maintaining the quality, we did a non-inferiority test. We used a margin of 0.10, i.e. we wanted to be able to establish that the new system was not more than 10 percentage points worse than the production system on recall. This was less strict than the quality goal in the original proposal. For measuring card writing quality, we gave each model the exact same 208 moments and asked the model to write feedback cards. Then, we gave Opus 5.5 two cards at a time without telling it which model wrote which card and asked it which card it would give to the counselor.

**Cost and speed**

We recorded the actual token usage from every response, including cache reads and writes, and calculated the cost based on the listed price of each model. For speed, we initially experimented with processing a real drop of 261 transcripts at different levels of concurrency (4, 16, and 64 calls at once). Additionally, we used all 27,596 of the timestamps that we had from MMI to simulate how different ways of scheduling the API calls would perform. Finally, we took four actual weekdays of calls at MMI and ran them through the new pipeline end to end. We didn’t focus too much on speed at the end of the day, because there is a delay on when the counselor finishes the call versus when it lands in the GCS bucket, and that is a delay we have no control over (and thus cannot properly test).

## Results

**Cost and quality**

The following are the three main configurations that we ended up with, compared to the production system:

| Configuration | Estimated monthly cost | Change in bad recall | Change in good recall |
|---|---:|---:|---:|
| Production | $3,550 | — | — |
| Rule-based clean, 6 fused Sonnet requests | $841 | +0.00 | +0.08 |
| Alternate Sonnet configuration | $920 | -0.07 | +0.06 |
| Rule-based clean, per-tip Haiku requests | $145 | -0.17 | Roughly the same |

We would recommend MMI $841 a month Sonnet plan (take that, Rippit!). This configuration, on our test set, found about as many instances of counselors exhibiting negative behavior as the original system did, while finding more instances of counselors exhibiting positive behavior. The increase in positive recall could likely be fixed by just more tuning to a new gold set, as models tend to be overgenerous compared to their human counterparts.

One caveat: we were just barely unable to establish non-inferiority on bad recall. The lower bound was approximately -0.10, so we cannot confidently say that the new system is within 10 percentage points of the old one. We were able to establish non-inferiority on good recall. The Haiku version was SO cheap, but as we all know, there is no free lunch. The decrease in bad recall of 0.17 was statistically significant. This was too big of a drop, as being able to give correct bad feedback is the main purpose of the tool. Bonus fact: for a very simple optimization that worked very well, we found that the LLM clean that we were spending a decent amount of money on worked no better than a free rule-based clean.

**Writing the cards**

Sonnet 5.5 actually did quite well at writing the cards. When compared to the cards written by our production system, the Sonnet 5.5 cards were preferred 113 times, while the production cards were preferred 60 times (the rest were ties). Sonnet 5.5 cost about 70% of what our production model cost to write the cards. Haiku 5.5, as expected, did very poorly on this task (its cards were only preferred 40 times compared to 141 times for the production cards). So a clear win for Sonnet. Of course, these are LLM judges, and ideally we still need to do the blind evaluation with humans.

**Things that didn't work**

One of our original hypotheses was that, because newer models are generally much better at reasoning, we would be able to just replace the model in our production pipeline with a newer model and get good results. This unfortunately didn’t work (which was interesting)! On the classification task, Sonnet 4.6 had an accuracy of 0.734 on the test set, compared to about 0.69 for Opus 5.5, 0.68 for Sonnet 5.5, and 0.63-0.65 for Haiku 5.5. The likely explanation for this is that the prompts were very heavily hand-tuned to the behavior of the model we were using over the summer. Additionally, combining more and more tips into one prompt hurt recall, as expected.

We also tried majority voting across multiple responses, using a cheaper model and only escalating certain judgments to a more expensive model, giving the models examples labeled by a more expensive model, and using different models for different tips. Like what I learned in Assignments 3-5, higher complexity was rarely justified when looking at overall performance. We tried cutting reasoning as well because in the versions of the product in which we make one API call per tip, about 40% of the cost is due to reasoning tokens. Unfortunately, when we suppressed this reasoning, although we saved about 31% in cost, recall decreased  significantly.

## Limitations

One of the biggest limitations of this project is the amount of labeled data that we have. Although we had 302 excerpts in our test set, only about 100 of those were instances of counselors exhibiting negative behavior. For certain tips, we only had about 5 labeled examples.   Our recall measure was also not perfect. Because we are measuring the overlap with the moment in the transcript that we labeled, if the model finds another perfectly valid instance of the same negative behavior somewhere else in the transcript, we don't give the model credit for it.

Of course, the biggest limitation: none of the changes we made for this project have actually been deployed to MMI yet. So, although we have measured the cost and speed on actual calls from MMI, and have evaluated the quality of the feedback relative to our production system, we don't yet know how counselors would respond to the new cards or whether receiving the cards much earlier would actually increase enrollments. This is particularly difficult to measure given the 60-90 day lag on our outcome variable.

## How much of the original proposal did we accomplish?

In our original proposal, we had three main hypotheses: (1) we would be able to make the product at least 5x cheaper while maintaining quality within 0.04 of the original product, (2) we would be able to decrease monthly spend by 10x relative to what we were seeing in October and November, and (3) we would be able to get the latency down to 5 minutes.

Surprise! None of these three hypotheses ended up being entirely true. For (1), we were able to make the product about 4.2x cheaper with roughly the same bad recall, but we don’t have enough data to answer this confidently. With the super cheap Haiku plan, we could make it about 24x cheaper, but at quite a significant loss in quality. For (2), what we originally thought was an issue with spending in October and November turned out to actually be an issue with the product being down, so this wasn't a valid baseline to compare to in the first place. And for (3), we got to about 10-15 minutes.

For our 75% goal, we implemented and measured the first two levers end to end, including measuring the cost and latency on the drop of 261 calls. However, we were not able to do a full evaluation with two commercial products, as most of the companies that we reached out to required a sales demo. For our 100% goal, we experimented with all five of the levers, including getting rid of the LLM clean, trying the entire set of models, and optimizing how we schedule the calls. Although the different models didn't work very well, the other two did. We were able to evaluate the hypotheses we had set out in the proposal (even though many of them turned out wrong). For our 125% goal, one of the stretch goals for this project was to experiment with hosting our own model rather than using an API. We used SGLang on one of the course GPUs and ran synthetic transcripts through a local model (we could not use actual MMI transcripts for privacy purposes). One of the interesting things about this experiment was that the optimal way to lay out the prompts was very different from what we were seeing with the Anthropic API. By putting the transcript first rather than the tip first, we were able to get a cache hit rate of 71% compared to 16%, and process 16.9 calls/min compared to 8.7 calls/min. Additionally, using the radix cache gave us about a 2.3x increase in throughput. We did not implement the other 125% goal of locally redacting the transcripts, which I believe is still a lucrative product problem!

## Conclusion

A cost of $841/month rather than $3550/month makes the cost-benefit analysis much more positive. Previously, we estimated that we would have to increase enrollments by about 10% for the product to be worth it. Now, it would only have to be about 2.4%, which is amazing and much more realistic for a feedback tool targeting behavior change. Reflecting on the project, a big takeaway is that a lot of the main money savers were a product of really looking at what we were actually asking the models to do and determining how much of it was necessary. I found the turn-based response and the separation of extraction vs. card writing quite clever and will aim to bring the same reasoning to future projects about making systems more efficient and cost effective!

Code: <https://github.com/michelleeesi/cs2680-projects/tree/main/final-project>

## AI use

Claude was used to run all the experiments, but I pointed to the problems that I wanted solved. It misled me at first because it said I had spent over $100k in October, when really that was an outage, so I investigated further and found the outage (and then asked Claude to implement more guardrails).
