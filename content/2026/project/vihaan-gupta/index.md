---
title: "AgenTrace: Artifact-Aware Debugging and Time-Travel Recovery for AI Agents"
date: 2026-12-06
authors: ["Vihaan Gupta"]
summary: "With the increase in the use of AI agents for complex long-horizon tasks, agent execution runs become increasingly hard to parse manually. Existing tools used for agent observability primarily focus on agent traces, which were never optimised for human oversight in the first place. Additionally, raw traces leave behind dependencies between actions and the artefacts those actions affect. AgenTrace makes these dependencies explicit through a dependency graph representation, making it easier for both humans and LLMs to observe agent runs. This dependency graph structure enables targeted root-cause analysis, checkpoint-based recovery, and live agent steering, all of which enable better monitoring, evaluation, and steering for agent runs. Our preliminary evaluation shows a 48% reduction in diagnosis cost compared to a span-based debugging approach, which we treat as the SoTA baseline. We additionally reduce the estimated recovery cost by 34% by allowing the user to fork executions from dedicated checkpoints instead of restarting execution."
tags: ["AI Agents", "Agent Debugging", "Observability", "LLM Systems", "Artifact Provenance", "Agent Steering"]
draft: false
# cover: "cover.webp"
cover: "Dashboard.png"
coverInBody: true
---

## Introduction

As AI agents become increasingly powerful, a common emergent use case is to use AI agents for long-horizon coding tasks. As these agents operate over long horizons, understanding their failures becomes an increasingly challenging problem. Unlike traditional software, where execution is deterministic and the failure can be traced back to a particular function, an agent's failure may be a consequence of a seemingly harmless decision made dozens of steps earlier. The agent may execute every subsequent tool call successfully, encounter no exceptions, and still produce a result that is incorrect or unsatisfactory. Silent tool call failures, model reasoning drift, and execution environment failures can all contribute to such silent agent failures that can only be diagnosed by a root-cause inspection after the agent run ends.

The conventional approach to debugging agent failures involved inspecting execution logs, examining tools along with their inputs and outputs, and manually reconstructing the relationships between agent actions and the artefacts they impact.

This distinction is what motivated the core of my final project:

**Can we create a platform that makes agent runs easier and cheaper to debug by changing the underlying representation for agent runs?**

To that end, I built **AgenTrace**, a one-stop platform for monitoring, evaluating, and debugging AI agent runs. Instead of treating an agent's execution simply as a sequence of model and tool calls, AgenTrace represents the agent run as a dependency graph of actions and versioned artefacts.

I evaluated AgenTrace along two dimensions: the cost of diagnosing agent failures from execution traces, and the cost of recovering from the failure. Across 28 long-horizon tasks, AgenTrace reduced LLM-led root-cause analysis cost by 48% compared to the SoTA span-query debugging baseline. This cut in cost was achieved while maintaining 100% diagnosis accuracy. In a separate recovery evaluation, checkpoint-based recovery reduced recovery costs by 34% compared to a full agent restart.

The broader goal behind this project is to explore better methods for agent oversight and for improving agent reliability. I took on the problem from a systems and representation angle owing to my background in low-level systems and human-computer interaction, but there are certainly many ways to approach the problem. By explicitly mapping the relationship between agents' actions and their consequences, we can better equip both humans and LLMs with better means to understand, debug, and control these increasingly complex black boxes.

## The Problem with Existing Agent Debugging Tools

[LangSmith](https://www.langchain.com/langsmith) is an agent observability and evaluation platform that represents an agent run as a hierarchical trace where each individual operation is treated as a run. These runs capture information about model input, output, thinking, tool calls, latency, token consumption, etc. Developers can navigate each of these runs to investigate the result of each operation. Recently, LangSmith also added an AI assistant that can query execution traces and suggest potential fixes. 

[Arize Phoenix](https://arize.com/docs/phoenix/) is another open-source observability platform built on OpenTelemetry. Similar to LangSmith, Phoenix represents agent executions through spans to capture individual operations and their hierarchical relationships. It also supports span replay, allowing developers to modify the parameters of an LLM invocation and investigate how those changes affect its output. 

[LangGraph](https://github.com/langchain-ai/langgraph) approaches the problem from a different angle. Instead of being an observability platform, it is an agent orchestration framework that represents agent workflows as graphs connected by control-flow edges. It also provides a persistence layer that periodically checkpoints an agent's state, allowing developers to replay executions or branch from earlier checkpoints. 

However, while these apps are great for providing an **execution hierarchy** for an agent run, none of these platforms look at novel methods of representing **agent-artefact dependencies**. While hierarchy captures which operation invoked other operations, it misses half the picture: what were the downstream effects of those operations on the environment within which the agent operates?

Consider the example of a financial reporting agent that is assigned the task of going through the company's financial data and writing Python scripts to report trends. Imagine a case where a tool call made by the agent accidentally removes legitimate transactions from a dataset while attempting to eliminate duplicate entries. In this case, the tool call executes successfully, and returns no errors, and the agent continues its execution. Then, over the next 40 steps, the agent performs several transformations to the dataset, such as currency conversions and data normalisation. Finally, when the agent produces the report, it might indicate incorrect trends as a result of the tool call error.

A conventional agent observability tool such as LangSmith would provide a trace of the execution, including the inputs and outputs of each tool call. However, the faulty operation may be indistinguishable from other successful tool calls, especially if its output is simply an exit code that indicates successful execution. Even with access to file diffs, a human or LLM must trace each version of the dataset and map it against the agent execution traces to determine which operation contributed to the incorrect output.

With AgenTrace, on the other hand, the human or LLM has access to an explicit dependency-mapped representation of the agent run, capturing which artefact version an operation consumes and produces. Starting from the incorrect report, the LLM can trace the upstream dependencies, parse through intermediate datasets, and finally inspect the operation that incorrectly removed the transactions. This way, it is able to cut real signal from unrelated noise and ignore unrelated operations from its investigation.

The advantage, as a result, is not necessarily an increase in diagnosis accuracy, but instead the ability to arrive at the diagnosis in a substantially more efficient manner.

A similar limitation arises during recovery. While existing checkpointing mechanisms can restore an agent's internal state, they require additional infrastructure to restore the corresponding versions of its workspace artefacts. Simply resuming an agent from an earlier execution state can introduce inconsistencies between the agent state and the external environment, which is especially dangerous in cases with non-idempotent operations.

## Introducing AgenTrace: The Developer Experience

I built AgenTrace with the goal of providing developers with a unified interface to observe, evaluate, debug, and steer agent runs. One of my core missions was to build the platform around the end user: making sure that it can integrate with existing AI agents through a lightweight Python SDK.

### Integrating AgenTrace into an Existing Agent

To connect an existing agent to the AgenTrace dashboard, developers can click "New Agent" on the dashboard and initialise the agent with a name and description. This gives the developer access to an API key that can be used to connect an existing agent harness to the AgenTrace dashboard.

![AgenTrace Dashboard](Dashboard.png)

![New Agent](New-Agent.png)

![Empty Agent](Empty-Agent.png)

The dashboard provides agent-specific integration instructions, including a one-time API key, the project identifier, and instructions for installing the SDK directly from GitHub using `pip install "git+https://github.com/vihaann06/agent-trace@main"`.

Within their agent code, developers can initialise the tracer by specifying the project name and the directory. This has to be the directory within which the agent operates. To connect the agent to the AgenTrace platform, developers can set the API key generated through the dashboard and the ingestion server URL as environment variables (AGENTRACE_API_KEY and AGENTRACE_API_URL, respectively). To integrate model calls, tool calls, and validation functions, developers can use the following Python decorators to integrate AgenTrace into their harness.

```python
from agentrace import AgenTrace

trace = AgenTrace(
    project="financial-reporting",
    workspace="./workspace"
)

@trace.tool
def read_file(path):
    trace.record_read(path)
    return (trace.workspace / path).read_text()

@trace.tool
def write_file(path, content):
    (trace.workspace / path).write_text(content)

@trace.model
def call_model(messages):
    ...

@trace.validation
def validate_report():
    ...
```

The SDK automatically makes it so that changes to the workspace files are detected around the integrated tool calls. Additionally, developers explicitly declare artefact reads to enable more accurate dependency tracking.

Developers who additionally want to enable time-travel debugging can implement the `AgentAdapter` interface, which defines how the state of their agent can be saved, restored, and resumed.

Developers can wrap their agent execution within a `trace.run()` context manager to start recording runs, and optionally consume instructions through `trace.take_steering()` before each model call to enable live steering. To enable execution forking, developers can register their adapter, associate it with the run, and start a local worker using `agentrace worker --adapter-module your_agent_module`, allowing forks initiated from the dashboard to execute on the agent's own machine.

### Monitoring Agent Executions

The primary dashboard interface consists of three components:

- **Runs panel:** The left panel. It provides access to previous and ongoing agent executions, scoped to a single integrated agent, including any forks originating from those executions.

- **Interactive dependency graph:** The central window. It provides a visual representation of agent operations and the workspace artefacts they consume and produce.

- **Timeline and inspector:** The right panel. It provides a chronological view of the execution and, once a node is clicked, allows developers to inspect individual operations, including their inputs, outputs, file changes, and associated metadata.

As the agent executes, the dependency graph is dynamically updated to reflect new operations and artefacts. Developers can inspect the graph without interrupting the agent's execution.

One of my core goals was to avoid overwhelming the user with information: this would be counterproductive to the platform's goal. While raw agent execution traces contain a large amount of metadata, I used a progressive disclosure approach where I kept that data accessible but not included in the primary interface. 

![AgenTrace Execution Graph](Graph.png)

### Exploring Artefacts and Their Dependencies

One of the primary features that differentiate AgenTrace from other tools is the treatment of workspace artefacts as first-class objects within the agent execution graph. 

Consider the case of an AI agent tasked with writing a currency conversion function. Throughout its execution, it generates and writes to intermediate artefacts, primarily Python files. Each version of those artefacts can be inspected independently through the agent dashboard along with explainability for what led to that version.

As a result, instead of going through each tool call to determine when a particular file was modified, the developer can select the artefact directly, inspect its contents, compare them against previous versions, and identify the operation responsible for producing it.

For each artefact, AgenTrace additionally provides two graph exploration functionalities:

- **Upstream dependency exploration:** Starting from any operation or artefact, developers can investigate the preceding operations and artefacts that contributed to it. Since each version is a result of many previous operations, developers can explore as many degrees (or "hops") from the artefact to narrow down the root cause for a hypothesis.

- **Downstream dependency slicing:** Starting from any operation or artefact, developers can investigate which subsequent operations and artefacts potentially depend on it. This is especially helpful in cases where developers want to understand the potential impact of a faulty operation and steer the agent with a better updated prompt.

![Upstream root cause analysis](Upstream.png)

### Diagnosing Agent Failures

Consider the same case of the agent responsible for writing a currency conversion function. In the case where the code written by the agent doesn't pass final checks, the developer can work backwards from the validation tests to diagnose the root cause.

From the dashboard, the developer can select the failed validation and request its upstream dependency slice. AgenTrace highlights the relevant chain of operations and artefacts while dimming unrelated parts of the execution graph.

![Failed Test](Failed-Test.png)

In this case, the agent silently writes the wrong contents to the rates.py file, which leads to the downstream failure. The developer can inspect the relevant file along with its different versions from the upstream dependencies, inspect the tool call that corrupted the file, and identify the expected vs. exhibited behaviour.

Additionally, AgenTrace provides an in-built "Debug" feature that runs an LLM on the agent execution graph to identify the root cause of the failed run. The diagnostic agent selectively queries execution events, artefact contents, file differences, and dependency relationships to formulate an evidence-backed root-cause hypothesis. In this case, it correctly identifies the faulty tool call along with instructions for forking the agent run from the specific tool call. 

![Root Cause](Root-Cause.png)

### Time-Travel Debugging and Execution Forking

Conventionally, the developer might first modify the agent harness and restart the entire execution for the task. However, for long-horizon tasks, this can be an expensive operation since runs go on for hours and restarting execution might mean repeating a large amount of work that was already completed correctly. 

With AgenTrace, developers can select a checkpoint preceding the faulty operation and restore both the agent state and the corresponding workspace version into a forked branch of the previous run.

In the currency conversion example, the developer can restore the checkpoint immediately before the faulty tool call and provide corrective instructions to the agent regarding the true currency conversion rates it needs to use.

![Forking an agent run](Fork.png)

The agent then resumes execution from this checkpoint. The work previously completed by the agent is restored instead of repeated, and the remaining operations are executed again using the updated instructions from the developer.

Most importantly, the original execution of the agent is still available for the developer to inspect. They can compare the original and forked executions and make observations about whether the intervention actually resolved the failure. 

Beyond simply recovering from failures, I want this functionality to be a means of experimentation. Since AI agents are non-deterministic, it often helps to experiment with different instructions at varying points of the run while keeping operations before the checkpoint as a control.

### Steering Agents in Real Time

While forking the execution allows developers to recover from agent failures, I also wanted to provide developers with the ability to pre-emptively prevent mistakes while the agent is still executing.

Through the live dashboard, developers can provide additional instructions to an agent that is currently executing. These instructions are queued and incorporated into the agent's context before its next model call. The prompt is injected mid-run using the steering interface from the SDK integrated into the agent harness.

The intervention itself is represented as a node within the execution graph, which allows the developers to identify where human intervention occurred and which model call received the additional instructions.

The complete implementation, along with instructions for integrating AgenTrace into existing AI agents, is available on [GitHub](https://github.com/vihaann06/agent-trace).

## System Architecture

![System Architecture](System-Architecture.png)

One of the core design decisions I had to make for the platform was to decouple the execution environment for an agent from the platform used for observing and debugging it. To achieve this, I divided the system into four main layers: agent execution, ingestion and storage, core services, and user-facing interfaces. To bridge between the agent harness and the AgenTrace backend, I use the Python SDK that records agent execution events, artefact changes, and checkpoints without imposing constraints on the harness itself. These events are then persisted and used to construct a dependency graph by the AgenTrace backend. This dependency graph serves as the core abstraction that is used for both the developer-facing dashboard and LLM-powered debugger. The architecture also allows for bidirectional communication between the platform and agent runtime, making sure that developers are not only able to observe agent execution but also steer, stop, and fork it.

### Agent Instrumentation, Persistence, and Artefact Versioning

One of my primary considerations when designing AgenTrace was to make it framework-agnostic. Some developers might write their agent harnesses from scratch in Python; others might use frameworks like LangChain, and only God knows what abstractions we will be building agents with a year from now. I decided to build a lightweight Python SDK that wraps existing agent operations through decorators and context managers. Under the hood, the tracer manages the lifecycle of each operation, recording its identifiers, sequence number, inputs, outputs, parent events, execution status, and errors.

The more interesting engineering challenge was figuring out how to capture the effects of agent operations on workspace artefacts. Instead of intercepting filesystem operations, I decided to construct a manifest of the workspace by hashing its files before and after each tool call. By simply comparing the two manifests, we can figure out which files were created, modified, or deleted and attribute those changes to the corresponding tool call.

This works well for writes, but what about reads? Since reading a file leaves no observable changes to the workspace, developers need to explicitly declare artefact reads through trace.record_read(). We again use the file's content hash to identify the exact artefact version being read.

Once we have captured these events, we need somewhere to store them. I separated event capture from persistence through a TraceSink abstraction, allowing the tracer to either store records locally through a LocalSink or transmit them to a remote server through an HttpSink.

The persistence layer itself is divided into a metadata store and a content-addressed artefact store. The former stores execution events, dependency edges, artefact version metadata, and checkpoint manifests, while the latter stores file contents indexed by their SHA-256 hashes. This allows us to preserve the history of individual artefacts without duplicating identical file contents.

Finally, I wanted communication between the agent and AgenTrace to go both ways. The tricky part was enabling developers to steer agents without making assumptions about how their harnesses work. Instead of directly modifying an agent's internal state, AgenTrace makes steering instructions available to the harness, which can then incorporate them into its context before subsequent model calls. This gives developers control over ongoing executions while keeping the SDK framework-agnostic.

### Dependency Graph Construction and LLM-Assisted Debugging

Choosing a dependency graph representation has the following pros:
- Each agent run can be deterministically mapped into a graph, meaning we don't need an LLM to render the semantic meaning of each run.
- Graphical representation is intuitive to human users and leaves room for interaction beyond the simple sequence-of-steps representation.
- It makes root-cause analysis more streamlined through precise upstream and downstream dependency reads.
- It enables features like forking, stopping, and steering much more effectively.

To represent each run as a graph, I use NetworkX, where both execution events and individual artefact versions are represented as nodes. The edges between these nodes can be of different types, allowing the user to distinguish between different relationships: a tool call making a write to a file is fundamentally different from a model invoking the tool itself. Additionally, to distinguish between different artefact versions, it is important to separate nodes representing a file after a read (which remains unchanged) from nodes representing a file after a write (which should be the new version). 

The next step was to make this representation accessible to LLMs since most debugging for long-horizon agent runs involves using an LLM. While I could simply serialise the entire dependency graph and pass it into an LLM's context, that would defeat the purpose of building a representation that allows us to retrieve information much more selectively.

To do this, I expose LLM tools such as upstream() and downstream() that allow an LLM to interact with the graph directly. While these tools are currently available locally, a future goal is to host these over an MCP server so anyone can plug in their local LLMs and use them as debugger agents.

Within the platform, I built a separate diagnostic agent and equipped it with these tools that allow it to interact with the graph just how a human would. The LLM can retrieve individual execution events, inspect artefact versions and file diffs, and perform dependency slicing. The in-app diagnostic agent uses these tools to narrow down the search space and formulate a root-cause hypothesis with a confidence level. It can also recommend a checkpoint and corrective instructions to the user to recover from the agent failure.

### Checkpointing, State Restoration, and Execution Forking

After implementing the directed graph generation, the next challenging part was to implement time-travel debugging. The part was especially hard since the graph is not just a collection of agent steps but instead a collection of agent steps interwoven with artefact changes. As a result, simply restoring the conversation history is not sufficient since the agent might have already modified the workspace substantially. Restoring the agent state without the workspace version would mean that the agent would have access to an out-of-sync and possibly corrupted workspace. As a result, I shifted my focus to restoring both the agent's internal state and the state of the environment within which the agent operates.

Restoring the agent state is not as simple as rolling back in the conversation history due to the framework-agnostic nature of the platform. Different agent harnesses might maintain their internal state differently, and, as a result, there is no one clear way to cleanly restore agent state for all harnesses. As a result, I introduced an `AgentAdapter` abstraction that requires developers to implement the following methods: `save_state()`, `restore_state()`, and `resume()`. These methods ensure that the harness itself is responsible for allowing AgenTrace to roll back the agent execution state.

Restoring the workspace is a relatively straightforward task given that the content-addressed storage mechanism maintains different workspace versions inherently. As a result, all it takes for AgenTrace to add the checkpointing mechanism is to capture the agent's serialised state along with the manifest mapping workspace file paths to their content hashes. Since the underlying file contents are stored already, we can reconstruct a specific workspace version without maintaining multiple complete copies of it.

Another architectural decision I made was to treat failure recovery as a fork instead of a complete rollback. Therefore, instead of modifying the original run, AgenTrace allows developers to create another isolated fork that starts from a chosen checkpoint from the previous run. This preserves the original execution history and allows developers to compare similar agent runs with varying forms of intervention.

An important consideration during the rollback feature design was appropriate environment isolation. AgenTrace should not be able to access the agent's internal source code, model credentials, and execution environment. To achieve this, developers need to run a worker alongside the agent to poll the AgenTrace server using the registered adapter. The local worker can then feed the developer's instructions forward to the locally running agent, maintaining appropriate environment isolation.

One limitation of this approach is that, while it is possible to roll back agent state and workspace artefacts, the approach does not reverse external side effects such as database writes or API requests. This limitation, while definitely an important one, still doesn't undermine the overall utility of the rollback feature and is left intentionally unexplored.

## Evaluation

I wanted to evaluate whether the several functionalities offered by AgenTrace actually translated into measurable improvements over existing approaches. I designed my evaluation around two main hypotheses:

- **H1 — Diagnosis Efficiency:** Quantitatively proving that the graphical representation for agent runs reduces the computational cost of LLM-assisted root-cause analysis without sacrificing the accuracy of failure diagnosis.
- **H2 — Recovery Efficiency:** Measuring the cost gain of restoring and resuming an agent run from a checkpoint compared to restarting the entire run with the same corrective instruction.

While my initial project proposal focused primarily on reducing diagnosis latency for both human-led and LLM-led root-cause analysis, I soon realised that a) getting human subjects for the study would be out of scope for a time-constrained evaluation study and b) I needed to look more broadly at all metrics like latency, token consumption, and API cost. The underlying assumption behind the hypothesis remains the same: I want to investigate whether the amount of computation (whether in wall-clock time or token cost) could be reduced by AgenTrace.

### Benchmark Construction and Failure Injection

The first step in evaluating the debugging tool was constructing a dataset of failed agent runs upon which we can run the root cause analysis. Furthermore, it wasn't just enough to construct failed agent runs but also to ensure that the root cause of the failure was clear in each case. Simply collecting failed agent runs would make it difficult to pinpoint the ground-truth root cause for failures and could potentially introduce subjective judgement into the evaluation.

To address this, I started by building a small coding agent powered by Qwen3.6-35B-A3B through OpenRouter with access to tools for reading, searching, editing, and writing files, as well as running tests. This was inspired by the harnesses I built for the course across assignments 2-5 since the overall harness structure would remain the same. The next step was to give the coding agent a small code workspace to work in, a natural language instruction, and a set of hidden tests.

Using the harness and evaluation structure, I constructed two workloads:

- **Short-horizon workload:** 10 failed executions across four tasks where each task would probe the agent to use the full set of tools available to it. 
- **Long-horizon workload:** 28 failed executions across two more complex tasks. The goal was to construct a workload where agent execution lengths would range from 41 to 63 steps.

The next challenging part was to make the agent fail for these tasks and label the known root cause for each. To do this, I used a combination of naturally occurring agent mistakes and controlled fault injections. For fault injections, I used measures like silently corrupting workspace files during tool calls or reverting previously correct file changes. The goal was to inject synthetic failures, even if the coding agent was unaware of them, to ensure that the debugger was able to correctly identify them.

For the injected faults, I additionally performed counterfactual checks by restoring the affected file to its pre-fault version and rerunning the acceptance tests. This gave me a concrete ground truth for the root cause of acceptance test failures: if reverting the files to their pre-fault versions passed the acceptance tests, we knew that our fault injection is the true root cause of the acceptance test failure.

Finally, I collected 38 failed agent executions. These executions were kept fixed across all the different diagnosis methodologies to ensure the comparison was fair. 

### Experiment 1: Dependency-Aware Root-Cause Diagnosis

For the first experiment, I wanted to isolate the effect of dependency graph representation on LLM-led root cause analysis. I realised that simply comparing an LLM with access to AgenTrace to an LLM with access to raw execution traces would not be a fair comparison since AgenTrace exposes workspace-specific information that might be necessary for the diagnosis. This is especially important in cases where we injected failures through file changes, since those injections do not appear in the raw agent traces at all.

Therefore, I designed four configurations for experimentation that progressively introduce information and retrieval capabilities.

- **Raw Trace:** In this configuration, the diagnostic LLM retrieves the entire execution trace including the inputs, outputs, and status of each operation. As mentioned, this is not treated as a baseline since many fault injections included corrupted files that the LLM did not have access to in this case.
- **Raw Trace + Diffs:** In this configuration, the diagnostic LLM also receives the file changes associated with each agent operation. This allows us to isolate the benefit of exposing workspace changes to the debugger agent.
- **Span Tools + Diffs:** In this configuration, the diagnostic LLM has access to tools such as `get_trace_preview`, `grep_json`, `jq`, and `get_span` that allow it to query execution spans instead of receiving the entire trace upfront. I treated this as the baseline since, as per the project instructions, this is the closest SoTA interface that matches other observability platforms like Arize.
- **AgenTrace:** In this configuration, the LLM only has access to explicit dependency relationships, versioned artefacts and AgenTrace's own graph-querying tools.


For the diagnosis, I used Claude Opus 5.5 as the diagnostic model across all four configurations to maintain fairness. The model was configured with high reasoning effort, 30 turns max, and a generation limit of 16,000 tokens for each turn. This diagnostic model was then run across all 38 failed agent runs using each of the four diagnostic methodologies. For obvious reasons, the diagnostic model did not have access to each run's ground-truth failure label.

To measure correctness, I compared the model-identified root-cause event to the ground-truth failure label. I used Claude Sonnet 5.5 as the blind judge with access to both the LLM diagnosis and ground-truth labels without giving it access to the agent run itself to avoid subjective judgement.

Beyond just accuracy, I recorded metrics like input and output tokens, cached tokens, API cost, wall-clock latency, and tool calls. To estimate the confidence intervals for cost ratios, I used paired bootstrap resampling with 10,000 iterations.

### Experiment 2: Checkpoint-Based Execution Recovery

For the second experiment, I wanted to test how much computation we can save by eliminating redundant agent steps using AgenTrace's forking mechanism. 

For this benchmark, I selected a set of 10 failed agent runs from the previous experiment, consisting of eight long-horizon and two short-horizon agent executions. I used a smaller task subset because a) we only wanted to rerun cases with true agent failures and not the cases with injected workspace failures and b) I had very few credits left (oops). 

For each of the failed runs, I constructed the corrective instructions using the diagnosis generated by the AgenTrace native agent in Experiment 1. I compared the following two configurations:

- **Informed Restart:** The agent restarts its entire run from scratch on a fresh copy of the workspace with the corrective instruction added to its original prompt.

- **AgenTrace Fork:** The agent starts the run from a checkpoint immediately preceding the root cause, with the agent's internal state and workspace restored to that checkpoint.

In both configurations, we used the same underlying coding agent powered by Qwen3.6-35B-A3B. Additionally, in both cases, the corrective instructions were identical to isolate the effect of checkpointing vs. restarting from simply writing better instructions.

I conducted two recovery trials for each configuration for each failed run. The success criterion for this evaluation was simple: a recovery is considered successful if the hidden acceptance tests pass.

For each recovery methodology, I measured the number of model calls, tokens consumed, API cost, and wall-clock execution time. I used paired bootstrap resampling similar to that in Experiment 1 to estimate the confidence intervals for execution time ratios.

## Results

### Experiment 1: Dependency-Aware Root-Cause Diagnosis

As a baseline for Experiment 1, I wanted to establish whether AgenTrace could maintain the same diagnosis accuracy as other methods before looking at computational costs.

![Diagnosis accuracy across configurations](h1_accuracy.png)

For all 38 failed agent runs, AgenTrace correctly identified the root-cause step for all 38/38 cases, compared to 37/38 for the span-query method which serves as the baseline. However, it is important to note that this difference is not statistically significant. Regardless, it served to prove the hypothesis that using AgenTrace maintains at least the same accuracy as the baseline, if not better.

Another interesting observation was that for long-horizon tasks, simply exposing the file diffs increased the accuracy from 0% to 100%. This makes sense since most of the agent run failures were a result of workspace-injected faults which do not appear in raw agent traces without file diffs. 

The next step, then, was to look at the diagnosis costs.

![Diagnosis cost by run length](h1_cost_by_horizon.png)

The key result here was that across all 28 long-horizon runs, AgenTrace reduced the average diagnosis cost from $0.272 to $0.142, which is a **48% reduction**. AgenTrace was the cheapest across the board when compared to the span-query baseline for every single long-horizon run.

However, for short-horizon runs, we observe an opposite effect, where AgenTrace was almost 2x as expensive. This was a particularly interesting observation that has a strong impact on the overall framing of the tool.

### Understanding the Cost-Latency Trade-off

I wanted to investigate one level deeper to understand where these cost savings were actually coming from. 

![Understanding diagnosis cost savings](h1_mechanism_long.png)

As shown in the graph, specifically looking at long-horizon runs, AgenTrace makes almost twice as many model calls as the span-query baseline. However, the average context consumed per turn is significantly lower for AgenTrace. Since AgenTrace exposes a very narrow piece of information per tool call, each turn consumes around **36% fewer total input tokens** despite having to make more model calls.

An important result here was that AgenTrace actually reduces the uncached input tokens from around 47k to 19k per diagnosis. Since these uncached input tokens constitute the largest component of diagnosis costs, these savings, in total, outweigh the additional output tokens generated through extra reasoning turns.

These findings also explain why AgenTrace is less effective for short-horizon runs. For shorter runs, the entire execution already fits into a relatively small context, and as a result, the additional cost of making more turns outweighs the context savings.

![Diagnosis cost savings against execution length](h1_savings_vs_length.png)

Unfortunately, as I soon discovered, reducing the token consumption does not necessarily translate into reducing end-to-end latency. While each AgenTrace turn is faster than a span-query turn on average, the additional model calls simply outweigh the benefit. For long-horizon tasks, an average AgenTrace diagnosis takes around 24.1 seconds compared to 16.8 seconds for the span-query case. Another contributor to these latency differences might be provider-side latency differences, which is still, however, unproven.

![Diagnosis latency](h1_latency.png)

In conclusion, my original hypothesis of reducing diagnosis latency was not supported by these results. However, these results do surface an interesting trade-off between monetary cost and wall-clock time: retrieving smaller amounts of information more frequently is cheaper but slower. 

The comparison I like to draw is that of a shredder vs. scissors. To get a narrow strip of paper from a large sheet, it might be faster to pass the sheet through a shredder. However, shredding the entire sheet is wasteful compared to making precise cuts using scissors.

### Experiment 2: Checkpoint-Based Execution Recovery

![Checkpoint recovery comparison](h2_recovery_comparison.png)

Across 13 paired long-horizon recovery trials, checkpoint-based recovery resulted in:

- **45% fewer model calls** (95% CI: 37–53%).
- **34% lower estimated API costs** (95% CI: 21–44%).
- **34% lower execution time** (95% CI: 6–56%).

Recovery success was comparable, with AgenTrace recovering 14/14 completed attempts against 14/15 for informed restarts.

![Execution steps reused versus re-executed](h2_steps_reused.png)

On average, AgenTrace reused 51% of the original execution steps. Interestingly, the later the fault occurred, the greater the reduction in model calls (Spearman ρ = −0.90, p = 0.004, n = 8).

Something I found particularly interesting was that the reduction in model calls did not proportionally translate into cost savings. This is because a fork resumes from the middle of an agent's conversation history. Consequently, each model call carries a larger context than it would during the early stages of a fresh execution. Essentially, the model calls we eliminate through checkpointing are also among the cheapest ones.

Accounting for the overhead of dispatching fork requests reduces the end-to-end time savings to 25%, with a confidence interval that includes no improvement. For short-horizon runs, this fixed overhead actually makes forking slower end-to-end than restarting.

Additionally, only 35 of the 40 planned recovery trials completed due to exhausted API credits, and recovery was evaluated conditional on a correct diagnosis.

Overall, these results provide evidence that AgenTrace's architectural decisions are particularly useful for long-horizon agent executions, where the costs of processing irrelevant context and repeating previously completed work become substantial. However, for shorter executions, simpler debugging and recovery approaches may be preferable.

## From Proposal to Final Product

I wanted to write this section to discuss the progress I made compared to my initial proposal. Looking back at what I proposed in November, I believe I achieved 100% of the goal I set out to achieve, especially from an implementation standpoint. I built an entire working dependency-aware debugging platform, exceeded my original target of 30 failed runs by actually collecting 38, and implemented checkpoint-based forking. I also extended the platform beyond the 100% goal by adding live agent steering and adding support for remotely connected agents (which took more time than I anticipated).

While the evaluation method I used remained largely the same as the initial proposal, the goals by which I measure the success of my tool drastically changed. Rather than primarily optimising my tool for latency, I investigated broader trade-offs between latency, token consumption, and API cost. 

As for the by-hand baseline, even though I could not recruit human subjects to manually debug agent runs, I tried timing myself against debugging tasks and, on average, took around 5 minutes to find the root cause of the failure. While this did not take the shape of an official study, the results seem to indicate that an LLM debugging agent would perform better than a human in terms of wall-clock time for failure diagnosis (24.1s for AgenTrace vs. ~300s for humans).

| Debugging Method | Average Diagnosis Time | Average Diagnosis Cost | Speedup over By-Hand Baseline |
|---|---:|---:|---:|
| By-Hand Debugging (Self-Evaluation) | ~300s | N/A | 1.0× |
| Span-Query Baseline (SoTA-inspired) | 16.8s | $0.272 | 17.9× |
| AgenTrace | 24.1s | $0.142 | 12.4× |

While I exceeded several of my original engineering objectives, some evaluation objectives remain incomplete, as does my 125% stretch goal of counterfactual replay through direct modification of tool results.

## Limitations & Future Work

While the results are encouraging, there are several limitations to both the evaluation and the platform itself.

From an evaluation standpoint, the long-horizon benchmark is limited to two task families, making it difficult to isolate the effect of execution length from task complexity. Additionally, due to budget constraints, I was unable to conduct sufficient repeated trials to reliably measure run-to-run variance. The span-query baseline is also my own reproduction of existing debugging interfaces rather than a direct evaluation of those platforms. A more comprehensive evaluation would involve a more diverse set of agent workloads, direct comparisons with existing tools, and a formal human usability study.

From a systems standpoint, AgenTrace currently relies on developers explicitly declaring artefact reads, meaning incomplete instrumentation can lead to incomplete dependency graphs. I also did not systematically measure the runtime and storage overhead introduced by workspace hashing, graph construction, and checkpointing. Furthermore, restoring workspace artefacts does not reverse external side effects such as database writes or API requests.

One particularly interesting direction for future work is to investigate hybrid retrieval strategies that dynamically switch between raw traces and dependency-aware queries depending on the complexity of the agent run. This could potentially address the cost-latency trade-off observed in the evaluation. I would also like to extend the platform to support counterfactual replay through direct modification of intermediate artefacts and tool responses, and expose its debugging tools through an MCP server.

## Conclusion

One of my biggest takeaways from this project is that improving the reliability of AI agents does not necessarily require improving the intelligence of the underlying models. There is substantial room for improvement in the systems we build around these models and the representations through which humans and LLMs interact with them.

AgenTrace explores one such representation by making dependencies between agent actions and workspace artefacts explicit. While this representation introduces its own trade-offs, the evaluation demonstrates its utility in reducing the computational cost of debugging and recovering from failures, particularly for long-horizon agent executions. As agents become increasingly autonomous, I believe building better abstractions for human oversight will become just as important as building more capable agents.

## Reproducibility

The complete implementation, experimental protocols, raw measurements, and figure generation scripts are available in the [AgenTrace repository](https://github.com/vihaann06/agent-trace). Instructions for reproducing the experiments are provided in `evaluation/REPRODUCE.md`. All figures presented in this blog can be regenerated from the recorded experimental results by running `python evaluation/plot_results.py`.

## AI Usage & Reflection

I used Claude Code as a coding assistant throughout the development process of my project. All commits on GitHub attribute Claude Code as a collaborator for transparency of AI use during project development.

I used ChatGPT to help brainstorm ideas, structure the evaluation of the project, and make refinements to the blog post. The initial draft of the blog post as a whole was written by me, with ChatGPT giving general guidance on structure and later filling in the gaps as per the outlined proposal requirements and correcting grammar.

I independently took on the initiative to define the problem, come up with the graphical representation, make architectural decisions, design experiments, and interpret the results.

I also delegated tasks such as generating evaluation scripts, aggregating experimental results, and producing visualisations to Claude Code.

One area where AI assistance was occasionally misleading was in the interpretation of experimental results. For instance, some of the AI-assisted analysis framed the comparable diagnosis accuracies as conclusive evidence that AgenTrace maintains accuracy. However, cross-checking these interpretations against the statistical tests revealed that the absence of a statistically significant difference does not necessarily establish equivalence. 

In terms of monetary cost, the root-cause diagnosis evaluation alone incurred $37.40 in API costs. API budget constraints also limited the number of repeated trials and checkpoint-based recovery experiments I could conduct. 
