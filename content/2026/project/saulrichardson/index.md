---
title: "Agentic Browser: a browser agent built for a laptop"
kicker: "Final project · Saul Richardson"
date: 2026-12-08
authors: ["Saul Richardson"]
summary: "An agent that uses the browser, rehearses actions before executing them, and runs locally without model API fees."
tags: ["browser-agents", "context-management", "inference", "quantization"]
draft: false
---

<figure class="post-figure">
  <video controls playsinline preload="metadata" poster="cover.webp" aria-label="Agentic Browser: real Qwen browser demonstration" style="display:block;width:100%;height:auto;border-radius:8px;">
    <source src="https://www.saulrichardson.io/videos/agentic-browser-demo-2x.mp4" type="video/mp4">
    <a href="https://www.saulrichardson.io/videos/agentic-browser-demo-2x.mp4" target="_blank" rel="noopener noreferrer">Watch the Agentic Browser demo.</a>
  </video>
</figure>

## The browser already gives us access

A lot of the work we want agents to do is already possible in a browser. The information is there, and the controls are there. But connecting a model to an API only gives it access to the parts a service has chosen to expose. We're still left doing the rest ourselves. I built Agentic Browser to use those same interfaces, review its actions before executing them, and run on a laptop without model API fees.

## What existing agents already do well

Routine browser work is already straightforward for frontier models. I completed the ten-invoice task manually in 22 minutes. On the same task, Claude Code and Codex each completed all three trials. Codex took a median of 28.1 seconds and Claude Code 42.2 seconds. Qwen completed one of three runs.

My goal was reliable browser work from a smaller model with no API fees when run locally. I built a harness that reviews actions before live execution, replaces stale browser views, and supports local inference. I then tested the system on 28 tasks.

## Give the model a better way to work

A browser agent usually looks at the page, chooses an action, and executes it. The result gets added to the conversation, and the loop starts again. For a smart model, this works well. It can follow what's happening, remember what matters, and recover from mistakes.

With a smaller model, more depends on how we set up the work. Every page adds another screenshot and set of controls to the conversation, even after the agent has moved on. The model has to separate what's true now from what used to be true, and the input keeps getting larger with every step.

The agent also has to commit to an action before it sees the result. If it fills the wrong field or selects the wrong option, the live browser has already changed by the time it gets another look. The harness gives it a copy of the browser to rehearse actions and a workspace it can update as it goes. It can inspect an action before committing it and keep track of the task without rereading every page it has visited.

## Try the action before committing it

![The browser workflow: copy the live browser, rehearse actions, review clone and live side by side, then accept replay or discard.](workflow.svg "The agent reviews the prepared result before approving live execution.")

**The agent gets to see what its action will do before it changes the live browser.** It writes an action, the harness runs it on an isolated clone, and the model reviews the result alongside the live page. If it approves, the harness replays the action live once. If it discards the proposal, the live browser stays as it was.

The model sees both a screenshot and an accessibility tree describing the page's buttons, links, and fields. It can use the mouse and keyboard like a person, target controls through the accessibility tree, or write Python browser code. It can combine all three within the same task. The harness routes the actions to the clone automatically, so the agent always writes for the live browser.

At review time, the model gets the proposed actions, the clone's resulting screenshot and accessibility tree, and a fresh view of the live browser. For a form, it can check which fields were filled, what values they contain, and whether the result matches the task. The model then accepts or discards the proposal itself. It decides how to use the website; the harness enforces rehearsal and review before live execution.

The clone includes the running browser's memory and disk, so unsaved input and JavaScript state survive. I run the browser inside a Linux VM on Apple Silicon and clone that VM for rehearsal. The clone runs offline, so a new server response arrives only after live execution. If the server rejects an entry, the agent sees the error and prepares a correction through the same process.

## Keep the facts, replace the old pages

![Comparison of an accumulating transcript with an editable workspace containing instructions, notes, evidence, active work, and the latest view.](workspace.svg "The workspace updates in place. Older observations remain available in the archive.")

**The agent shouldn't have to sort through old browser states to understand the page in front of it.** A screenshot and accessibility tree describe one moment. As the agent works, buttons disappear, forms get submitted, and values change. Keeping all those views in the conversation makes the model repeatedly work out which information still applies.

The harness replaces the browser view instead of appending another one. When comparing suppliers, the agent can keep the budget, deadline, prices, pack sizes, and suppliers already checked in its notes. As it switches tabs, the screenshot and controls update to the page open now. It can compare the offers without keeping four old pages in front of it. If it needs to check a shipping rule again, it can retrieve the original observation from the archive.

The prompt has a fixed beginning and an editable workspace. The instructions and objective stay in place. Notes, selected evidence, work in progress, and the browser view update as the task moves forward. During review, that view contains the clone and live page together. The model can revise its notes when new information changes what it knows.

**The active context stays bounded as the task gets longer.** Each step updates the workspace rather than adding another page to everything the model already has to read. That removes stale views from the next decision and limits the context the model has to process. For example, adding 4,000 tokens per turn produces a 200,000-token transcript after 50 turns. A workspace held at 10,000 tokens is twenty times smaller. The full history still exists, but the agent doesn't need it all in front of it to take the next step.

## Run it on a laptop

**Running locally means $0 in model API fees.** The model makes its decisions on the same laptop that runs the browser. I used Qwen4-35B-A3B with llama.cpp and Apple's Metal GPU support, compressed the model to leave room for the browser, and reduced repeated computation between steps.

The first part was compressing the model. A model stores what it has learned in billions of numbers called weights. Quantization represents those numbers with fewer bits, much like rounding a number to fewer decimal places. That saves space, but too much rounding can change the model's answers.

I used GSQ-based compression to adjust those approximations using representative inputs, then gave more precision back to the parts that benefited most. Most of the model stays compact, while the more sensitive parts retain extra detail. I tested the compressed versions on browser decisions, locating controls in screenshots, and producing the requested output, then used those results to choose the model.

The next part was deciding what needed to stay in memory. The model has a large lookup table that supplies information about the tokens it reads. I kept that table on SSD and let the runtime read the portions it needed on demand. The main model computation still runs on the GPU, but the entire table doesn't have to be loaded alongside it. That leaves room for the browser and the agent's working context.

**The agent also shouldn't have to process the same instructions from scratch at every step.** The workspace provides that split: the instructions and objective stay at the beginning, while notes and browser views change after them. I adapted the serving engine to save the computation for the unchanged beginning and resume from there. It checks that the text and images still match before reusing that work; new screenshots and edited content get processed again.

Replacing old pages keeps the model's input from growing with every action, and reusing the unchanged beginning reduces the work between decisions. In a Mac test with 4,000 tokens of repeated text, the wait for the first output token fell from **2.29–2.64 seconds to 0.35 seconds**, roughly seven times faster. Cloning paused the browser for **less than a second** in the Mac tests, including while the model was generating.

## What it accomplished

**The full system passed 24 of 28 browser tasks: 85.7%.** The tasks ranged from arranging layouts and resolving refunds to comparing suppliers and placing an order. Qwen chose the actions and made the review decisions throughout, using the same rehearsal workflow across mouse and keyboard, accessibility controls, and Python.

| Interaction | Example task | Automated passes |
| --- | --- | ---: |
| Mouse and keyboard | Arrange an open-house layout | 2/2 |
| Accessibility controls | Resolve a refund queue | 2/2 |
| Python browser code | Calculate and submit a payment batch | 2/2 |
| All three together | Create a campaign | 2/2 |
| Additional interactions and recovery | Compare supplier quotes across tabs and place an order | 16/20 |
| **Total** | | **24/28 (85.7%)** |

I designed the tests around the different ways the agent uses the browser. I started with eight tasks: a short and a longer task for mouse and keyboard, accessibility controls, Python browser code, and all three together. The tasks asked the agent to finish a piece of work, such as arranging a layout or calculating and submitting payments, so it had to read the page, make decisions, and follow through across several steps.

I built test websites for those tasks so I could control the starting conditions and check what the agent changed. I used the same scenarios during development and evaluation. The longer tasks required it to carry information between steps. Across the suite, some tasks called for calculation or choosing between options, while others involved writing or arranging content. I then expanded the suite with twenty scenarios covering tabs, embedded frames, hover interactions, uploads, keyboard use, revisions, and recovery from live errors.

For the final evaluation, I ran each scenario once from its starting state and gave Qwen the task to complete. Qwen decided which actions to prepare, whether to approve them, and how to respond when the live site returned an error. Automated checks compared the website's saved state with the task requirements, and the success rate counted how many tasks passed those checks.

One longer task asked the agent to buy soldering practice kits for 23 learners, with a $110 budget and a Friday delivery deadline. Four suppliers listed different pack sizes, prices, shipping rules, and delivery dates in separate tabs. The agent had to open the quotes with the mouse, compare the costs in Python, and use accessibility controls to fill the order form.

The lowest unit price wasn't the right choice: that supplier's listed delivery was too late. Qwen chose three packs of eight from Alder Supply, buying 24 kits for **$105.21 including shipping and tax**. Its order rationale explained the extra kit and compared the total with the next-best eligible offer at $107.10. It then submitted the order and opened the server receipt.

The checks confirmed that all four quotes had been opened, all three interaction methods had been used, and exactly one order was saved with the correct supplier, quantity, and total. They also checked that the rationale met the requested length and that the receipt had been viewed. This tested a complete purchase: gathering facts across pages, making a choice, and checking that it went through.

The failed runs selected the wrong room, made duplicate submissions or bookings, or added a venue name when the task required an exact title. The model still has to choose the right option, recognize when work is already complete, and follow the task's requirements through to the end.

Across the suite, the agent read information across pages, compared options, calculated totals, wrote content, and submitted work through the browser. It used all three interaction methods within the same rehearsal-and-review workflow and completed 24 of the 28 tasks. The results show a small model carrying out varied, multistep browser work with a general harness, giving us a foundation to take onto more websites and longer tasks.

## The pivot and where the project stands

**I pivoted from post-training a cheaper browser agent to building a trusted harness and running it locally. I completed both goals and reached the revised 125% milestone.**

The original proposal aimed to match frontier agents at lower cost, with bond trading as a possible focus. Its **75% goal** was a working agent with baseline measurements; **100%** was lower cost per successful task at comparable reliability, speed measurements, and a demo; **125%** was post-training a smaller model to improve reliability on held-out tasks. Qwen already handled basic browser work out of the box, so I shifted the project toward improving the workflow around it and getting it to run locally. The revised milestones reflect those two deliverables:

| Revised milestone | Goal | Status |
| --- | --- | --- |
| **75%** | Build the harness: editable workspace, rehearsal, review, and live replay. | **Achieved.** All three interaction methods use the workflow. |
| **100%** | Demonstrate multistep browser work. | **Achieved.** 24/28 automated passes, with browser recordings. |
| **125%** | Deliver the trusted harness and local deployment together. | **Achieved.** Working harness, Apple Silicon deployment, and $0 in model API fees for local runs. |

## What's next

The next step is a more robust framework for sandboxing and managing browser state on complex websites. A page can depend on an active login, background updates, several connected tabs, and information held on a remote server. Copying the browser preserves its local state, but an offline rehearsal can't reproduce every server response or change happening elsewhere. I want to make those boundaries clearer: what the sandbox can reproduce, how it isolates actions, and how the agent resumes from the live result when the website behaves differently. The framework should give the model a clear view of what happened while keeping rehearsal and review consistent across these cases.

Longer tasks on real websites will be the next test of that design. Work that spans many pages and repeated decisions will show whether the agent keeps track of constraints, recovers from interruptions, and recognizes when a task is finished. I'll test complete workflows over longer sessions, repeat them to measure consistency, and compare the results with another browser agent and a person doing the same work. That will give us a better picture of how the system holds up beyond the websites I built for this evaluation.

Those runs will also give post-training a concrete purpose. Successful runs and recurring failures can provide examples for teaching the model to review its actions, maintain useful notes, recover from live errors, and avoid repeating completed work. I want to train around the problems that appear in sustained use, then test whether the improvements carry over to new websites and tasks. The goal remains an agent that uses the software we already have, with a workflow we can understand and on hardware we own. The <a href="https://github.com/saulrichardson/agentic-browser" target="_blank" rel="noopener noreferrer">repository</a> and <a href="https://github.com/saulrichardson/agentic-browser/releases/download/v0.1.1/poster.pdf" target="_blank" rel="noopener noreferrer">poster</a> document the system and its results.

## How I used AI

I used Codex and Claude to build and test the system. I set the direction and reviewed the results. AI let me make a lot of progress quickly, but I couldn’t always keep up with every change it made. By the time I looked closely, parts of the system had become more complicated than they needed to be. Reading the code and watching the browser runs made that clear. The cost was rework: time spent understanding and removing complexity that shouldn’t have been there. The biggest lesson was to get the simple version working first. Once that was solid, it was much easier to decide what to add and whether it helped.
