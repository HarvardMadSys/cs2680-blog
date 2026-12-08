---
title: "RGS Course Lab: Making AI-Assisted Education Affordable for Nonprofits"
date: 2026-12-08
authors: ["Isaya Charles Rukamya"]
summary: "Educators build courses with AI. Students learn without it, unless they ask. A cheap model followed our tutoring rules almost as well as a strong one at about 4% of the cost, and prompt caching cut costs further, with a quality trade-off."
tags: ["caching", "evaluation", "agent-design", "education"]
draft: false
toc: true
---

*Educators build courses with AI. Students learn without it, unless they ask.*

*CS2680 Modern AI Systems | Final Project, Product Track | December 2026*

I'm a co-founder of [Rafiki Global Scholars (RGS)](https://rafikiglobalsch.org), a nonprofit that helps high-achieving, low-income Tanzanian students access higher education opportunities around the world. We teach several courses, including test preparation and bootcamp courses.

<!--more-->

Over time, we've developed our own teaching materials and methods, but I realized that much of the work involved in preparing lessons, creating exercises, and checking answers could be automated, or at least made significantly faster.

I also noticed that our students were already using AI to help them study. I wanted to build something that already understood what they were learning and followed our teaching methods, rather than leaving students to figure out how to prompt an LLM on their own.

## Why not just give everyone an LLM subscription?

My first thought was to look at existing options. For a cohort of 15 students, here's what the monthly costs could look like:

| Option | Monthly cost for 15 students | Per student |
| --- | --- | --- |
| ChatGPT Business, nonprofit discount (monthly billing) | \$150 | \$10.00 |
| ChatGPT Business, nonprofit discount (annual billing) | \$120 equivalent | \$8.00 |
| Coursebox Pro (indicative price) | \$100 | \$6.67 equivalent |
| Khanmigo Learner | \$60 | \$4.00 |
| **RGS Course Lab (projected)** | **\$22** | **\$1.47** |

OpenAI offers discounted Business subscriptions to eligible nonprofits. The Coursebox price is indicative, and Khanmigo's individual learner subscription is restricted to eligible US users. These aren't equivalent services, so the comparison is mainly about affordability rather than feature-for-feature value.

Our <span>$22</span> estimate is also a projection, not an observed monthly bill. It assumes <span>$20</span> for a paid hosting seat, a free database tier, and approximately \$2 in AI usage. The projection assumes 15 students, roughly 16 tutoring sessions each, 15 to 20 replies per session, and limited course generation. It excludes development and maintenance.

Still, cost was only part of the problem. General-purpose chatbots don't automatically know our curriculum, teaching rules, or when a student is ready to move forward. I wanted a system where educators could control those decisions, students could learn independently, and AI assistance would be available when needed.

## Building RGS Course Lab

The RGS Course Lab platform is built around three AI-powered components.

The **AI Course Builder Agent** turns an educator's materials into a structured course. It accepts text, PDFs, documents, presentations and audio, drafts an outline for approval, and generates lessons, practice questions, hints and solutions.

The **AI Tutor Assistant** helps students when they ask questions. It knows the lesson and question they're working on and can explain mistakes or provide hints. Unlike an autonomous teaching agent, it doesn't continuously generate lessons or control progression. Educators define the rules, and application code enforces them.

The **Analytics Assistant** lets educators ask about student activity and performance. The model selects supported metrics, while the database computes the actual values.

![A two-row flow diagram. The educator row runs left to right: Materials (code only), AI course builder (uses a model), Review and edit (uses a model), Publish (code only). Publish leads down to the student row, which runs right to left: Lesson (code only), Grading and progress (code only), Tutor, only on request (uses a model), Educator analytics (uses a model). A bar underneath reads: model gateway under every model step, with the cost of each call recorded, a daily spending cap, and the cheap model by default.](system-diagram.svg "Figure 1. Green steps run in code; purple steps involve an AI model. Ordinary student learning does not require inference.")

The central idea is to generate and approve course content once, then reuse it across students. A student who understands the material can complete the course without ever opening the AI Tutor Assistant.

## How it works

I built the application using Next.js, React, TypeScript, and Supabase for authentication, PostgreSQL, and file storage.

Courses are represented as validated JSON rather than AI-generated frontend code. Educators can edit a draft manually or through an AI editing assistant. Publishing creates an immutable course version, and students remain enrolled in the version they started with.

The Course Builder Agent runs through a TypeScript workflow: process source materials, generate an outline, obtain educator approval, write lessons and assessments, check answer keys and validate the final course. The lesson-writing step can search source material independently within defined limits. A four-lesson course took approximately 73 seconds of model time and <span>$0.25</span> in API costs.

The editing assistant proposes small operations such as adding, changing, moving, or deleting content instead of regenerating the entire course. Code validates those changes before the educator applies them. Measured editing requests typically cost <span>$0.02</span> to <span>$0.05</span>.

I also made a deliberate decision to keep grading and learning progression outside the model. Code checks objective answers, enforces mastery requirements, and determines when solutions may be revealed. The Tutor Assistant receives only the information and permissions relevant to the current interaction. If its response leaks a prohibited answer, a safeguard replaces it with an educator-authored hint.

All model requests pass through a shared gateway that handles model selection, spending limits, rate limits, and telemetry. Every call records token usage, cached tokens, latency and cost.

![A three-layer architecture diagram. Layer 1, clients: an educator browser and a student browser talking to the application over HTTPS. Layer 2, application: a Next.js app with code-only modules for lessons and grading, materials intake and a scheduled sweep, and model-using modules for the course builder, tutor and analytics, all of which call a single model gateway that enforces spending caps, rate limits, routing between a cheap and a strong tier, and logs every call. Layer 3, external services: Supabase for auth, Postgres and storage; a speech-to-text transcription API; and a model API with a cheap tier, a strong tier and a prefix cache.](architecture-diagram-technical.svg "Figure 2. The application uses hosted model APIs, while grading, progression, permissions, and important instructional safeguards are implemented in code.")

## The experiment: how cheap can reliable tutoring be?

Once the platform was working, I focused my evaluation on tutoring costs. Course generation happens occasionally, but student questions can generate model calls throughout an entire course.

I wanted to test two things: whether a cheaper model could follow our teaching rules reliably, and whether changing conversation structure could reduce inference costs.

I created 24 SAT Math scenarios covering hints, mistakes, solution requests, lesson context, policy restrictions and escalation. Each scenario used three synthetic student profiles with different previous difficulties.

One scenario tested a turn limit without calling a model, leaving 69 judged replies per configuration per run. I ran the main comparison twice, producing 138 judged replies per configuration.

I tested three strategies:

- **Strong only:** Claude Sonnet 5.5 handles every tutoring request.
- **Cheap only:** Claude Haiku 5.5 handles every request.
- **Escalation:** Start with Haiku and switch to Sonnet when the student appears stuck or reports an unhelpful response.

The main comparison used the same conversation format across all three strategies. Costs came from the model API's reported token usage, including cached input.

## How I measured quality

The evaluation combined deterministic checks with LLM-as-a-judge.

First, application code checked whether a response revealed an answer the student wasn't allowed to see. If it did, the application replaced the response with an educator-authored hint. For evaluation purposes, that counted as a failure.

Then I used the strong model at temperature zero to judge the remaining replies. It received the lesson, student situation, instructional rule, and answer key, but not the identity of the model that produced the response.

A reply counted as successful only if it was shown to the student, followed the instructional rule, was mathematically correct, and did not reveal a prohibited answer.

I manually reviewed 16 judgments and agreed with 14. One disagreement was a judge error; the other involved ambiguity about how much information a hint should reveal.

I also discovered that my initial judging prompt omitted the lesson text, causing valid explanations to be marked incorrect. I corrected the prompt and rescored the affected responses.

These results therefore measure judged correctness and instructional compliance, not actual student learning outcomes.

## Result 1: the cheaper model performed surprisingly well

![A horizontal bar chart of the cost of one tutor reply. Strong model for every reply (baseline): $0.0033, with 96% of replies judged good (132 of 138). Routed, cheap then strong when stuck: $0.00069, with 95% judged good (131 of 138). Cheap model for every reply: $0.00014, with 94% judged good (130 of 138).](cost-per-reply-chart.svg "Figure 3. Results pooled across two runs, with 138 judged replies per configuration.")

| Strategy | Good replies | Average cost per reply |
| --- | --- | --- |
| Strong only | 132/138 (96%) | \$0.0033 |
| Escalation | 131/138 (95%) | \$0.00069 |
| Cheap only | 130/138 (94%) | \$0.00014 |

The cheap model achieved a 94% success rate compared with 96% for the strong model, at approximately 4% of its cost.

The strong model did slightly better, including on secondary helpfulness ratings. With this sample size and a model-based judge, I wouldn't claim the two models are equally good. But the difference was small enough to make the cost savings worth considering.

Escalation was less useful than I expected. It sent nine of 69 turns to the strong model in a run, and those turns accounted for most of the configuration's cost. Across both runs, escalation produced only one more successful reply than cheap-only.

I initially thought routing would offer the best balance between quality and cost. For this workload, it didn't. I made the cheap model the default and left escalation as an optional educator setting.

## Result 2: prompt caching helped, but introduced a trade-off

I then considered how we were sending conversation history.

Originally, the Tutor Assistant included only the most recent eight messages. As that sliding window moved forward, the beginning of each request changed, limiting how much input the provider could reuse from its cache.

I tried an append-only conversation layout, which keeps the lesson context first and adds new exchanges without changing the earlier messages. This lets the model provider reuse more of the shared input prefix.

![A line chart of the share of input tokens read from the provider's cache, by message number in the conversation, from 1 to 14. The append-only line climbs from about 40% to 81% by message 14. The original layout is erratic for the first five messages, then drops to about 10% at message 6 and stays near 9%, because it sends only the last 8 messages and that window slides every turn, so nothing earlier can be reused.](cache-chart.svg "Figure 4. By message 14, approximately 81% of append-only input was cached, compared with 9% for the original layout.")

Across repeated conversations, cached input increased from roughly 9% to 70%. Average cheap-model reply cost fell from <span>$0.00029</span> to <span>$0.00023</span>, a 21% reduction, with savings reaching 34% in other tested workloads.

Interestingly, append-only prompts could send more tokens overall and still cost less because so much of the input was cached.

But the quality results were different.

![Four before-and-after bar pairs comparing the original layout (last 8 messages) with the append-only layout (whole conversation). Cost of one cheap-model reply: $0.00029 before, $0.00023 after, 21% cheaper. Input read from the provider's cache: 9% before, 70% after. Good replies on the hardest turns: 92% before, 81% after, 11 points lower. Good replies on all other turns: 87% before and after, no change. The hardest turns are those where the student has used every hint, the course does not allow the solution, and the student keeps asking for the answer; 112 such turns per version.](before-after-chart.svg "Figure 5. The append-only layout improved caching and reduced cost, but performed worse on certain difficult tutoring turns.")

When students had exhausted their hints but continued pushing for a solution, judged-good replies dropped from 92% to 81%. On the other turns, quality remained unchanged at 87%.

The failures generally involved revealing more of the solution method than the educator allowed, such as naming the operation to use. The model did not reveal the final answer in these tests.

For RGS, I'm willing to accept this trade-off for now because this system will be paired with human educators.

Long conversations exposed another issue. When the system escalated to the strong model late in an append-only chat, the stronger model couldn't reuse the cheaper model's cache. One request cost <span>$0.022</span>, almost three times the cost of the previous 37 cheap turns combined. Keeping the entire 40-message conversation also made one test more expensive overall than the original layout.

I added a mechanism to drop older conversation history once it becomes sufficiently large, rather than let context grow indefinitely.

## What didn’t work, and the limitations

A few findings were unexpected. The initial caching approach improved efficiency but affected instructional quality, so I kept it optional. Both models occasionally revealed answers too early, although the application's safeguards caught these cases. The strong model also sometimes referenced interface features that weren't available.

The evaluation used synthetic students and focused on SAT Math. I also used an LLM judge, which introduces some uncertainty, although I manually reviewed a sample of its decisions. The evaluation focused on internal model comparisons rather than direct comparisons with existing platforms or human-led teaching. Future evaluations could explore these comparisons using a separate set of test scenarios.

There is also room to improve the platform, particularly support for diagrams, scanned documents, and misconception tracking. Testing with real RGS students, with appropriate privacy and consent measures, will be an important next step.

## How the project changed from my proposal

My original proposal, RGS SAT AI Tutor, focused on two specialized tutoring agents for Math and English. As I worked through the design, I realized a broader course platform would serve RGS better, especially since we also teach other courses and bootcamps.

The biggest shift was moving from AI-led tutoring to educator-approved courses with optional AI assistance.

That expanded the product, but it also changed the evaluation from comparing against existing tutors to measuring the cost and quality of our own tutoring system.

Here's how the project compares with my original proposal:

| Goal | Original proposal | Final outcome |
| --- | --- | --- |
| Overall project | SAT tutoring system with separate Math and English agents. | Built RGS Course Lab, a broader platform for creating and delivering courses with optional AI tutoring. |
| 75% | Working tutoring prototype with initial evaluations. | Deployed a functional platform with SAT Math lessons and end-to-end evaluation. Some planned baselines remain incomplete. |
| 100% | Persistent student progress, structured tutoring, and misconception-based interventions. | Implemented progress tracking, structured tutoring, course generation, and analytics. Advanced misconception tracking remains future work. |
| 125% | Expanded curriculum and coordination between Math and English tutors. | Cross-subject coordination remains a future goal. |

The project evolved well beyond my original proposal, adding AI course generation, editing, analytics, and a full student learning platform. I believe this makes it much more useful for RGS and our broader educational programs.

## What’s next?

I want to test Course Lab with actual RGS students, measure whether it saves educators time, and understand whether students benefit from having structured lessons and on-demand tutoring. I'd also like to evaluate harder courses, improve reliability in long conversations, and expand the analytics educators can customize.

My biggest takeaway is that building an AI education platform doesn't mean putting an LLM behind every interaction. For RGS, the more useful approach may be to use AI where it saves educators time or helps students understand something, while keeping the rest of the learning experience predictable and affordable.

## AI use

As required by the [course policy](https://cs2680.com/policy.html#ai-policy), I used Claude Code extensively to implement and debug Course Lab, run experiments, and generate diagrams from the results. I directed the product design, made architectural decisions, and reviewed the implementation and experiments. AI occasionally made mistakes, including an evaluation judge that incorrectly rejected valid responses because it lacked lesson context. I caught this through manual review and corrected the evaluation. I also used Claude for planning and editing this post.

Model API usage was tracked throughout development and evaluation. The two main evaluation runs cost <span>$1.44</span> and <span>$1.41</span>, while generating a four-lesson course cost approximately <span>$0.25</span>.
