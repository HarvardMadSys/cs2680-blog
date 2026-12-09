---
title: "InterCell: Shared, Editable Semantic Memory for Long-Horizon Human–AI Collaboration"
date: 2026-12-08
authors: ["Jingyi Zoe Liu"]
summary: "An interactive semantic memory system that enables humans and AI agents to jointly inspect, edit, and manage shared project context, exploring the trade-offs between memory architecture, agent performance, and human control."
tags: ["agents", "memory", "context-management", "human-ai-interaction", "human-ai-collaboration"]
draft: false
toc: true
cover: "figures/cover.webp"
coverAlt: "The InterCell V2 interface in a live session: the conversation on the left, the semantic graph of memory cells in the middle, and an inspector on the right for editing, locking and reviewing the change history of a cell."
---
**Jingyi Zoe Liu | Harvard CS2680 | Fall 2026 | Product Track**

*From conversational history to an editable collaborative state.*

[Click here to watch the DEMO video](https://www.youtube.com/watch?v=JTsdZjH999k).

<figure class="post-figure">
  <a href="figures/poster.webp"><img src="figures/poster.webp" alt="The InterCell poster, in six sections: project motivation, benchmark and experiment, the InterCell interface, the V1 graph-centric and V2 hybrid memory architectures, comparative evaluation, and findings and future work." loading="lazy"></a>
  <figcaption>The <em>InterCell</em> poster (36 × 24 in). Click the poster to open it at full size.</figcaption>
</figure>

## 01 Motivation: Why Is Agent Memory Invisible?

When we work with AI agents on complex projects, our conversations can easily grow to hundreds of messages. Throughout a project, we might change a decision, revise a requirement, or introduce a new constraint. But we often find ourselves wondering whether the agent actually remembers the latest information.

The only way to check is usually to type a prompt in the chatbox to ask the agent again. We can see what an agent says, but not necessarily what it remembers. This makes it difficult to identify misunderstandings, correct outdated information, or maintain a shared understanding of a project over time.

So I started wondering: **what if we could turn agent memory into something that humans could directly see, understand, and edit?**

The goal of *InterCell* is not simply to make an agent remember more, but to reduce the need for humans to repeatedly verify what it remembers through conversation. I wanted to create a persistent, inspectable, and editable shared project state that both humans and AI could work with.

## 02 Existing Systems and the Design Opportunity

Before building *InterCell*, I experimented with *ThoughtDAG*, *Graphlink*, *Mem0*, and direct prompting with GPT-5.5.

I designed a research-planning scenario in which changing an experimental design from within-subjects to between-subjects required updating the procedure and statistical analysis while preserving unrelated decisions.

All four systems performed reasonably well on this short task. However, they differed in how they represented and maintained information.

| **System** | **Observed limitation**                                                             |
| ---------- | ----------------------------------------------------------------------------------- |
| Direct LLM | No separate editable project memory                                                 |
| ThoughtDAG | Dependency management based primarily on conversation structure                     |
| Graphlink  | Limited direct editing of individual project decisions in the tested implementation |
| Mem0       | Original and revised facts could coexist in memory                                  |

These preliminary experiments suggested that generating correct answers and maintaining an editable, up-to-date project state are different problems.

I wanted to investigate whether explicitly representing semantic information and dependencies could improve long-term collaboration while giving users greater control over agent memory.

## 03 What I Built

*InterCell* is a full-stack AI agent with an interactive semantic memory system designed for long-horizon human–AI collaboration. The frontend and agent backend are connected through a shared, persistent graph memory system backed by a SQLite database. Rather than displaying a separate visualization of the conversation, the frontend provides direct access to the same memory that the agent reads from and writes to. Both users and the agent can inspect and update this shared memory.

Alongside a conventional chat interface, *InterCell* organizes important conversational information into six types of editable memory units, which I call **cells**:

- **Goals:** What we want to achieve.
- **Constraints:** Requirements we must respect.
- **Decisions:** Choices we have made.
- **Tasks:** Work that needs to be completed.
- **Questions:** Issues that remain unresolved.
- **Ideas:** Possibilities we may explore.

These cells are connected through semantic dependency relationships, and each cell maintains its source, status, and revision history.

<figure class="post-figure">
  <img src="figures/fig1-interface.webp" alt="Screenshot of the InterCell interface with three panes: the conversation on the left, the semantic graph of memory cells and their dependency links in the middle, and pending AI proposals with Approve and Reject buttons on the right, above an inspector for the selected cell." loading="lazy">
  <figcaption><em>InterCell</em> interface</figcaption>
</figure>

The interface supports four main interactions:

- **Visualize shared memory.** Inspect individual memory cells and their semantic dependencies.
- **Inspect the agent's context.** See the information actually sent to the model for each response.
- **Edit memory directly.** Update individual cells without another chat turn. Confirmed dependency links flag potentially outdated information, while candidate links suggest additional items for review.
- **Control AI-generated changes.** Approve or reject proposed updates and lock important cells against AI edits.

## 04 Evaluating Long-Horizon Collaboration

I wanted to evaluate more than whether an agent could recall an earlier fact. Real projects evolve through changing decisions, dependencies, constraints, and user intentions.

I therefore developed a benchmark based on my own project histories, including AI engineering, wearable computing, research, and spatial design.

In total, the benchmark contains **13 scenarios (3 development and 10 held-out), 611 conversation turns, and 175 evaluation checkpoints**.

![The Long-Horizon Collaboration Benchmark (LHCB): 13 scenarios, 611 turns and 175 checkpoints. It lists 3 development scenarios (115 turns, 35 checkpoints) and 10 held-out scenarios (496 turns, 140 checkpoints) spanning coding, research, engineering, analysis and design; what agents must do (recall past context, revise old decisions, track task dependencies, preserve constraints, respect edit permissions); and the evaluation pipeline of system execution, code measurement, blind LLM audit and deterministic scoring.](figures/fig2-benchmark.webp "Figure 2 — Benchmark design and evaluation pipeline")

I evaluated the following memory conditions:

| **Condition** | **Memory strategy**                        |
| ------------- | ------------------------------------------ |
| A             | Full conversation history                  |
| B0            | Rolling summary + recent dialogue          |
| V1-C          | Graph-centric memory                       |
| V1-D          | Graph memory + simulated user intervention |
| B+            | V2-matched architecture without the graph  |
| V2            | Hybrid memory + answer-first execution     |

Each held-out scenario was repeated three times per condition, resulting in 120 V1 evaluation runs and 60 additional V2 evaluation runs. Each run started with an empty memory state and replayed the same scripted conversation under a fixed system configuration. Evaluation checkpoints assessed predefined requirements, with the macro reply score averaging performance across scenarios and the strict pass rate measuring whether all required criteria at a checkpoint were satisfied.

All main agent experiments used GPT-6 Luna through the CS2680 course API.

I separated evaluation into two components:

- **Code measurement:** Tokens, API cost, reply latency, full-turn latency, memory growth, and execution failures.
- **Blind LLM evaluation:** Reply quality, semantic memory correctness, authorization, and memory state, assessed offline using Claude Opus 5.5 through Claude Code subagents.

The LLM judges annotated semantic outcomes, while deterministic scripts calculated scores using a frozen rubric. This allowed me to evaluate whether an agent answered correctly and whether it maintained memory correctly as separate questions.

## 05 From Graph-Centric Memory to Hybrid Memory

![Two flow diagrams side by side. V1, memory first: chat input passes through LLM 1 (extract memory), validate changes, build answer context and LLM 2 (generate answer), and the assistant responds after memory processing; human edits are validated and committed to a SQLite semantic graph. V2, answer first: chat input passes through assemble hybrid context and LLM 1 (generate answer), and the assistant responds before memory maintenance; LLM 2 then extracts changes, which are validated and committed, and an LLM refreshes the summary, all stored in a SQLite hybrid memory of editable graph, rolling summary, raw dialogue and version tracking.](figures/fig3-architecture-v1-v2.webp "Figure 3 — V1 (left, memory first) and V2 (right, answer first) architectures")

### V1 Memory First

My initial hypothesis was that a structured semantic graph would help an agent reason more effectively about long-term project context.

In V1, I made the graph the central memory representation.

Before generating an answer, V1 performs semantic extraction, validates proposed changes against evidence and user permissions, updates the graph, and retrieves relevant memory. The agent replies after two LLM calls without waiting for users to approve every pending proposal.

The architecture achieved my original interaction goal, but its task performance was disappointing. On the held-out scenarios, V1-C and V1-D reached macro reply scores of only 0.614 and 0.607, compared with 0.802 for full conversation history and 0.783 for a rolling summary. Even a simple rolling summary performed better than the graph-centric architecture.

Analyzing the execution traces revealed several problems:

- **Extraction:** Important information could be lost before entering memory.
- **Updating:** Incorrect revisions could leave outdated decisions active.
- **Retrieval:** Relevant information could be omitted even when it existed in the graph.
- **Answer generation:** Incorrect committed memory could interfere with more recent conversational evidence.

Errors across these stages could accumulate before the model generated its final answer. Processing memory first also increased user waiting time. Using a more capable LLM might improve the accuracy of semantic extraction, memory updates, and retrieval, but it would likely come at a higher API cost. I wanted to explore whether architectural changes could improve performance without relying on a more expensive model.

Rather than continuing to add complexity to the graph, I decided to redesign the underlying memory architecture.

### V2 Answer First

V2 introduces a hybrid memory architecture that combines three complementary representations:

- **Semantic graph:** Structured, editable project information and dependencies.
- **Rolling summary:** Broader historical context and reasoning.
- **Recent raw dialogue:** Original details that might otherwise be lost during compression.

Instead of relying primarily on the graph, V2 builds on the stronger rolling-summary baseline and adds relevant structured memory to the answer context. I also changed the execution order. The agent now answers after one LLM call and performs memory maintenance afterward. The system tracks conversation turns, memory revisions, and update order to help keep the different memory representations synchronized.

This redesign reduces dependence on potentially incomplete graph memory and removes memory maintenance from the immediate reply path.

However, it introduces new challenges involving synchronization, maintenance cost, and authorization. Since memory updates happen after the response, the semantic graph and rolling summary may temporarily fall out of sync with the latest conversation. Maintaining multiple memory representations also requires additional LLM calls and token consumption. Moreover, the system must prevent delayed memory updates from overwriting newer user decisions and ensure that AI-generated changes respect user permissions.

## 06 Experimental Results

### 1. V2 Improves Long-Horizon Task Performance over V1

V2 substantially improved reply quality compared with V1-C, raising the held-out macro reply score from 0.614 to 0.759. When relevant evidence was at least 50 turns old, the reply score increased from 0.413 to 0.615. The strict checkpoint pass rate also increased from 23.6% to 45.2%.

![Held-out long-horizon task performance. The score after 50+ turns rises from 0.413 for V1-C to 0.615 for V2. A line chart shows scores falling as conversations grow, fastest for V1-C and V1-D. Checkpoint pass rates from V1-C to V2: all requirements met 23.6% to 45.2%, remember corrections 3.3% to 33.3%, keep what-ifs separate 37.8% to 62.2%, verify information later 6.7% to 24.4%. Does the graph help? V2 minus B+ is −0.002, with a 95% CI from −0.021 to +0.018.](figures/fig4-long-horizon-performance.webp "Figure 4 — Long-horizon task performance")

However, V2's observed reply score remained below those of full conversation history (0.802) and rolling summary (0.783). It also showed no clear advantage over B+, the matched architecture without the semantic graph. The difference in held-out reply scores was −0.002, with a 95% confidence interval of [−0.021, 0.018]. This suggests that V2's improvements primarily came from its stronger conversational memory architecture rather than the additional graph.

### 2. V2 Is Faster, but Memory Maintenance Still Has a Cost

![Held-out system efficiency. Against full history, V2 cuts peak context by 78.0% (185.6k to 40.9k tokens) and tokens per turn by 43.6% (42.7k to 24.1k); against V1-C, it cuts median reply time by 66.2% (6.7 s to 2.3 s). Charts show average context size per turn, the token breakdown per turn, and reply time versus full-turn time for each condition. V2 costs $2.72 per 1,000 turns, about twice B+ at $1.35.](figures/fig5-system-efficiency.webp "Figure 5 — System efficiency")

Context and token usage are compared with full history, while reply latency is compared with V1-C.

Separating response generation from memory maintenance substantially reduced user-visible waiting time. However, V2 still spends resources maintaining its graph and summary. Its API cost was <span>$2.72</span> per 1,000 turns, approximately twice that of B+ (<span>$1.35</span>).

### 3. Comparison with Existing Systems

I also evaluated Graphlink, Mem0, and ThoughtDAG on the three development scenarios.

| **System**             | **Reply score** | **Median reply latency** | **Cost / 1k turns** |
| ---------------------- | --------------- | ------------------------ | ------------------- |
| Full history           | 0.573           | 1.98 s                   | $0.61               |
| Rolling summary        | 0.582           | 1.83 s                   | $0.87               |
| B+                     | 0.592           | 1.63 s                   | $0.91               |
| V1-C                   | 0.428           | 5.07 s                   | $1.63               |
| V1-D                   | 0.500           | 5.05 s                   | $1.60               |
| V2                     | 0.539           | 1.75 s                   | $1.90               |
| Graphlink (Native)     | 0.587           | 2.22 s                   | $0.30               |
| Graphlink (Compatible) | 0.608           | 2.92 s                   | ≥$0.65              |
| Mem0                   | 0.555           | 2.09 s                   | ≥$0.74              |
| ThoughtDAG             | 0.561           | 2.78 s                   | $4.96               |

V2 narrowed the performance gap with existing systems while providing faster responses than the tested external configurations. However, it did not outperform them in average reply quality.

Looking into their implementations, I found that Graphlink and ThoughtDAG primarily organize context around conversational nodes and their ancestors, preserving more of the original dialogue rather than decomposing everything into semantic units. Mem0 takes a different approach, using embedding-based retrieval to select relevant memories for each query. In comparison, *InterCell* introduces additional complexity through semantic extraction, dependency management, revision tracking, and authorization. These mechanisms are designed to support human inspection and control, but they can also introduce incomplete, outdated, or conflicting information into the answer context. This may partly explain why simpler context management strategies achieved better reply scores.

### 4. Better Answers Do Not Mean Better Memory

One of the most unexpected findings was that V2 improved task performance while introducing more memory governance errors.

I evaluated memory governance using four metrics:

- **Supersession precision:** The proportion of memory supersessions that were correctly performed.
- **Fully unauthorized commits:** The percentage of memory commits classified as entirely unauthorized by the user.
- **Focus items present:** The percentage of information relevant to evaluation checkpoints that is present in the memory view.
- **Authorized updates reflected:** The percentage of authorized updates correctly reflected in memory by the end of the corresponding turn.

![Held-out memory governance for V1-C, V1-D and V2: supersession precision 89.7%, 85.2% and 51.9%; fully unauthorized commits 0.6%, 0.5% and 5.5%; focus items present 74.0%, 74.4% and 63.9%; authorized updates reflected 66.7%, 69.3% and 65.1%.](figures/fig6-memory-governance.webp "Figure 6 — Memory correctness and authorization")

Compared with V1-C, V2's fully unauthorized commit rate increased approximately ninefold, from 0.6% to 5.5%, while supersession precision decreased from 89.7% to 51.9%.

An agent can generate a correct answer while making an incorrect or unauthorized change to persistent memory. This may not affect the current response, but it could influence future interactions. These results highlight the importance of evaluating reply quality and memory governance independently.

## 07 What I Learned

### 1. Memory Structure Is Not Memory Quality

A structured graph does not automatically improve reasoning. Its usefulness depends on what information is extracted, how accurately it is updated, and whether the right information is retrieved. A simple summary that preserves the right information can outperform a sophisticated graph that loses important details.

### 2. Separate Responding from Remembering

Moving memory maintenance outside the reply path significantly improves responsiveness. However, asynchronous maintenance introduces additional computation and consistency risks. Future architectures need to optimize both user-visible latency and total system work.

### 3. Better Answers Do Not Mean Safer Memory

Reply quality and memory governance should be evaluated independently. A collaborative agent needs to understand not only what information to remember, but also what information it is authorized to change.

### 4. Design Memory for Humans, Not Just Agents

Although the semantic graph showed no clear additional benefit in reply quality, it provides an explicit interface for inspecting, correcting, and governing memory.

This made me reconsider my original hypothesis. **The best memory representation for an AI model may not be the best memory interface for a human, and vice versa.** Perhaps the graph's most important contribution is not improving the agent's reasoning, but giving humans a way to participate directly in memory management. This potential benefit requires a separate human-centered evaluation.

## 08 Reflection and Future Work

### What I Achieved

Compared with my original proposal:

| **Goal** | **Outcome**                                                                                                                           |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| 75%      | Achieved: functional agent, persistent memory, visualization, direct editing, and revision history.                                   |
| 100%     | Substantially achieved: dependency management, selective retrieval, memory governance, and comparative evaluation.                    |
| 125%     | Partially achieved: extended benchmark, long-horizon stress testing, plus a second memory architecture implementation and evaluation. |

The project expanded from six planned scenarios to thirteen and evolved from a single graph-centric architecture into a comparative investigation of memory representations and execution strategies.

### Limitations

External products were evaluated only on development scenarios, with differences in native capabilities and available telemetry. They were not tested on my held-out benchmark.

Due to time constraints, I used LLM judges rather than human evaluators to assess benchmark performance, which introduces potential evaluation errors and biases. To mitigate these risks, I used GPT-6 Luna with reasoning effort set to none for agent execution and Claude Opus 5.5 with high reasoning effort for blind offline evaluation. I deliberately selected a judge from a different model family with a higher reasoning budget to reduce potential self-evaluation bias and improve evaluation reliability. However, this does not eliminate evaluation bias or guarantee the correctness of the judgments. Future work should validate these results against independent human annotations.

### How I Used AI

I used coding agents to assist with implementation, debugging, testing, benchmark development, experiment execution, and analysis. I also used Claude Code subagents to conduct blind offline evaluations.

My role focused on defining the research problem, designing the interface and architecture, reviewing implementation decisions, interpreting results, and directing system iterations.

One example of an AI-generated design mistake occurred during V2 development. The proposed memory update mechanism could still allow an older maintenance operation to overwrite a newer user edit. I identified this edge case during the architecture review and directed the agent to revise the conflict-resolution logic based on authorization order rather than execution order. Regression tests were then added to verify the corrected behavior.

This experience reinforced the importance of reviewing AI-generated solutions at the architectural level rather than relying solely on whether the code runs or passes existing tests.

All main benchmark experiments were conducted using the course-provided API, while AI-assisted development and offline evaluation were conducted using coding agents.

I initially used the course API for both *InterCell* agent execution and LLM-based benchmark evaluation. However, I found that evaluating long conversations and persistent memory states required substantial API expenditure. To reduce costs, I switched to Claude Code subagents using my own subscription to re-evaluate the recorded experimental outputs offline, while keeping the original evaluation rubric and scoring methodology unchanged.

### Future Work

I would like to continue exploring three directions:

- **Reliable memory maintenance:** Improve extraction, revision handling, and authorization.
- **Efficient memory architectures:** Reduce maintenance overhead and investigate multimodal graph representations and shared memory across multiple agents.
- **Human-centered evaluation:** Test whether editable memory reduces human effort, improves perceived control, and helps users identify misunderstandings.
