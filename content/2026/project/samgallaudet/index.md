---
title: "A Harness That Makes Claude Proactive"
date: 2026-12-08
authors: ["Sam Gallaudet"]
summary: "A harness that wakes Claude on its own to remind, research and prepare work from a person's schedule, tested on generated profiles and a hand-labeled one, with ablations of triage hints and a daily planning wake-up."
tags: ["agent-design", "testing", "showcase"]
draft: false
---

My project was a proactive agent harness. Currently, I am not getting as much out of my Claude subscription as I want to. It's very helpful whenever I ask it questions, but even though it knows the basics of my schedule or the projects I'm working on, I always have to ask before it does something. I decided to focus on developing a harness that I could give to Claude so that it would become proactive, anticipating needs and doing work without me having to ask. I know that tech companies are working to address this: Meta has come out with Muse, and OpenAI with Dots. However, I wanted to look into it anyway in order to create a personalized assistant from a service I already have access to.

**Demo:** [a recorded run with the proactive harness](https://samgallaudet.github.io/CS2680Demo/)

## Design

I knew that the first main addition to the harness would have to be some sort of wake-up tool. The harness needed to activate the agent on its own, because I did not want the user (me) to have to interact with it for tool calls to be made. To start, I decided on a daily wake-up call: the agent would see a schedule and then make a plan based on that schedule. Because I was envisioning the agent mainly responding to what it knew about a person's schedule and preferences, I also added some other basic functionality. I added tools to schedule other wake-ups in order to follow up on an item, to mark an item closed, and to view the calendar in the person's file.

Beyond this, I also needed it to have some basic, helpful capabilities. I decided that these would be the abilities to send reminders, create artifacts, request approval to do something like make a reservation or send a message, and ask the user clarifying questions. I wanted to be careful and try to stick to the goal of this actually becoming a useful assistant. Because of this, I tried to limit its capabilities and the things it saw, so prompt injection and other safety concerns would be diminished. Lastly, I wanted the agent to be personalized, so I let it save notes about people and their preferences.

## Evaluation

After this start I had to figure out how to evaluate a proactive agent, which was tricky because some of the important features are subjective. I decided to evaluate it on a few metrics: the level of help per event, its timeliness, and how many model calls it uses. To formalize this I created five tiers of responses for events in a schedule:

1. For things that happen every day, no response.
2. For a meeting where the subject is unclear or doesn't require preparation, just a reminder.
3. For other types of meetings, or times when you travel to a restaurant or something like that, a reminder with some sort of research as well.
4. If the user has a project they are working on, creating an artifact.
5. For trips or dinners where the restaurant isn't booked, looking into setting it up for the user by asking for approval to buy a ticket or send a message.

The other two metrics are more self-explanatory: the messages about an event should fire before the event happens, and the user shouldn't be bombarded with messages.

In order to evaluate the harness, I created an outline for profiles that the proactive harness could treat as users. I specified that each should have certain types of events, like a trip and a project, and also what the correct response should be. I then had the agent randomly generate a bunch of profiles in order to test many options. I ran the agent on the profiles, treating every few seconds as an hour advancing on the schedule. I used these runs to test the general accuracy of the harness as well as to experiment with a few changes. One thing I tried at first was a hardcoded triage function that gave hints based on the words in the schedule, and I wanted to see how well the agent performed without hints. Also, because the agent could schedule wake-ups for itself, I tested whether a daily wake-up with planning was actually effective. I tested both changes with runs on the model-generated profiles and on a profile whose answers I labeled myself.

## Results

![Two bar charts comparing runs with and without triage hints, on generated profiles and on the hand-labeled profile P01. Help level matched the answer key 92% without hints and 90% with hints on generated profiles, and 68% versus 78% on P01. The first message arrived on time 85% versus 100% on generated profiles and 52% versus 64% on P01.](hints-generated-vs-p01.svg)
*Triage hints on and off. Generated: 10 profiles, one week each. Hand-labeled P01: 28 days, 3 repeats per condition. Whiskers are 95% intervals.*

As you can see, the triage hints had a small effect on the correct level of help for model-generated profiles but made a greater difference on the hand-labeled profile, which makes sense: the model-generated profiles likely have correct answers that the model interprets more easily. The hints also clearly helped timeliness, since they gave a clear send time per event. However, the accuracy was decreased on the hand-labeled profile, since the agent is likely to send things early and also likely to give a correct grade to early responses. Whereas I don't always want to hear about things far in the future if it isn't important to act on them now.

![Three bar charts comparing the default harness with a version without the daily planning wake-up. Model calls per run fell from 21 to 10 on generated profiles and from 93 to 68 on P01. Help level matched 92% versus 96% on generated profiles and 68% versus 68% on P01. The first message arrived on time 85% versus 88% on generated profiles and 52% versus 45% on P01.](daily-planning-vs-default.svg)
*Default harness versus no daily planning wake-up, both without triage hints.*

The tests on the daily planning wake-up call showed that it was much more costly to run daily planning, and it did not translate to better accuracy. However, for the hand-labeled profile it did help timeliness.

## Goals

My project shifted since the proposal, but I met my 75% goal of having an agent loop that sent reminders and created artifacts based on a schedule, and most of my 100% goal, where I wanted a system to test runs and live-view the runs as well. I have not met my 125% goal yet of having it as an extension of my Claude subscription that I can switch on so it acts proactively in certain domains while still preserving all of its normal functionality.

## AI use

I used AI throughout my assignment to help me design the harness and implement specific tools. I also used it for brainstorming and for creating the web page that I used to view test runs of the harness.
