---
title: "Building an Inbox Agent"
date: 2026-12-08
authors: ["William Wu"]
summary: "I built an inbox agent that acts as a morning brief for my new emails. I built in a novelty filter that cuts repeated details across emails and newsletters."
tags: ["voice-agents", "evaluation"]  # 2-5 tags
draft: false  # set to false before opening the PR
---

You wake up and you have an eye-watering number of emails. A reading group has been scheduled for noon, someone then asks to move it to 1:30. The 15 newsletters you subscribed to when you were convinced that you were gonna stay up to date on the latest tech news have hit your inbox. Catching up on my inbox should not be an exhausting task. I built Inbox Agent to do that. I experimented with deciding what I have already heard and building out a filter that helped with briefing long newsletters.

## The problem and the gap

Every day, I get countless emails: some are important asking to meet or updates to deadlines. Some can wait, new promotions and deals. Some are the myriad of newsletters I subscribe to, but when piled up can take ages to read and often pile in my inbox. 

Frankly, I've been tired of always staring at my screen. When I catch up on my inbox, I don't want to be hunched over parsing through these emails and switching between apps. I also enjoyed the idea of being able to engage in conversation with an assistant to work through my inbox. This became especially relevant when I encountered several head injuries that made it difficult to look at a screen for long periods of time.

Current systems like Gemini, ChatGPT, Claude, and Superhuman can summarize emails and perform actions like adding an event to a calendar. However, they are often costly and do not have a strong balance between being voice-first (in a briefing style) and being able to visually see emails, replies, images, and graphics when needed. The overall workflow I wanted was to be talking with an intelligent assistant who was just focused on getting me to inbox zero. I wanted a spoken briefing where I could interrupt it, act on it as I went, and perform actions based on the correct context.

## Design

![Inbox Agent shows a rescheduled dental appointment email. Above it, the agent summarizes the change and offers to add it to the calendar. Inbox progress and an action log flank the email, with Later, Mark read, and voice controls below.](app-screenshot.webp "UI")

The design shows the current email being analyzed with captions from the agent and an action log. When the briefing starts, the backend sorts unread emails into Important, Newsletters, and Can Wait. I also made sure to put messages in the same thread into one update. Newsletters of the same caliber and topic were combined into one report and merged many of the overlapping stories. 

I also used STT, end-of-turn detection, and TTS all on-device. The language model was accessed through the API. The speech also stops when I interrupt it, and the agent works to match the command to an action like starring a message, drafting a reply, or proposing a calendar event. The common commands are able to just jump straight to actions without going to the model.

## How I evaluated it

I used eight synthetic emails with predetermined facts, repeated details, and updates. I also used a second batch containing nine emails (7 newsletters and 2 random promotions) from my inbox that I use. 

I had the agent run, once with the novelty filter off and once with it on. I also compared it with the Opus 5.5 prompt that contained all the emails three times each. I also used a keyword-only method twice. The scripted action tests used the typed commands with simulated Gmail and Calendar. It measures whether the agent was able to make the right action. 

To measure the quality of briefings, I used fact coverage, which tries to measure the share of the annotated facts. Story recall is the share of newsletter stories that were mentioned at least once. GPT 6.1 Terra helped to score the narration against the previously defined stats. I used one manual read of the mixed inbox and timed it with the phone stopwatch. The agent listening times are estimated based on how long it would take to speak the words at 150 words per minute. I also measured the speech-to-audio latency across 71 turns in eight sessions.

## Results

Based on the eight synthetic emails, the novelty filter helped to cut repeated details from 13% to 5%. Both versions also covered all the facts we were looking for. On the inbox which contained the synthetic emails mixed with the emails pulled from my account, repeats only fell from 6% to 5%. However, the newsletter story recall fell from 69% to 56%. Overall fact coverage also fell from 79% to 62%. The filter barely had an impact because the newsletter reports were already merging overlapping stories. It did remove whole stories, mostly opinion pieces and quick hits. On long newsletters, the filter cost more than it saved.

Additionally, the Opus prompt had no repeats but it ended up having the shortest narration and covered only 16% of newsletter stories and 33% of annotated facts.

![Four bar charts comparing the agent, the agent without the novelty filter, one Opus 5.5 prompt, and keyword rules. On the 17-email inbox: story recall 56%, 69%, 16%, 2%; facts covered 62%, 79%, 33%, 15%; repeated items 5%, 6%, 0%, 10%. On the 8 made-up emails, repeated items 5%, 13%, 0%, 15%.](fig-quality.svg "TODO: caption")

When I read the 17 emails on my own, it took me 23.3 minutes. Most of the time spent was on the newsletters at 21.3 minutes. On the other hand, using the agent, it would take 6.4 minutes with the filter at 62% fact coverage, or 8.3 minutes without it at 79% coverage. While it was deemed to be much faster than reading it on my own, I did not develop a good way to measure fact recall. I could have designed some test for before and after reading the batch of emails on my own versus using the agent. This could account for the fact that while I did spend less time using the agent, I may not have had better recall of the email. Overall, we can confidently conclude that using the agent saves time, but future testing must be done to measure whether there are any tradeoffs that come with this.

![Bar chart of minutes to get through the 17-email inbox: 23.3 reading by hand, 8.3 for the agent without the filter, 6.4 for the agent, 2.6 for one Opus prompt, 3.0 for keyword rules, with the share of facts each one said.](fig-time.svg "TODO: caption")

In the live voice sessions, the median delay between the end of my speech and the first reply audio was 1.67 seconds. This was below my two-second target. The 90th percentile was 4.53 seconds, so some replies still felt slow. A future feature I could add is for the agent to say let me look into this, to buy a little bit more time and to prevent the user from thinking the program may have stalled.

![Bar chart of voice-turn latency by stage, median and 90th percentile: end-of-speech wait 0.22 s, Smart Turn 0.04 s, speech to text 0.14 s, agent model call 0.46 s, first speech audio 0.42 s; whole turn 1.67 s median, 4.53 s at the 90th percentile.](fig-latency.svg "TODO: caption")


## Limitations

The testing suite that I used was small. Moreover, many of the trials were done by me and biased toward me. For example, the timed trial where I read the emails manually was only on the one suite of emails and done by just me. For the listening timing estimates, it does not include the actual commands and the wait times associated with that. This was because I ultimately did not hook up my email to the actual inbox and chose to run it on a synthetic inbox. However, I believe that the commands of sending an email, creating a calendar event, or saving a draft would not have heavy influence on the latency. Moreover, the agent could respond to the user while performing the action to reduce the feeling that it is taking a long time.

The voice turn detector also would sometimes interrupt me early if I talked slowly or sought to pause. I added a check that waits a little longer when the transcript sounds unfinished. That helped with thinking pauses, but makes it not immune to certain bugs.

## Goals reached and what changed

I reached the 75% goal and implemented many 100% features like fact extraction, briefing history, novelty filtering, and calendar actions. I also added voice reply drafts from the 125% goal. I did only one by-hand inbox test and a smaller evaluation than initially proposed.

I used saved emails rather than the initially planned Gmail and Calendar integration. This made it possible to restart every trial and be able to identify key issues that kept popping up. It also helped prevent the agent from making mistakes and actually affecting my email. I also folded the novelty check into the narration call. The original plan had a separate step that matched facts using embeddings.

## Links

https://github.com/willyamwu/CS2680 I have decided to make the repository only accessible to the course heads for now.

## AI use
I used Claude and Codex to build out the application and to generate the charts in this post. I also used them to review the results from my runs and to score some of the benchmarking I did.