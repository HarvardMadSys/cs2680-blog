---
title: "Understanding AI Coding Agents as System Workload"
date: 2026-12-09
authors: ["Bintang Dwi Marthen"]
summary: "Measurement on AI coding agents have been focused on its task performance, but little is known about their impact as a system workload."
tags: ["agents", "measurement", "workload"]
draft: false
cover: "cover.webp"
---

## Agents as system users

![Timeline from manual coding to AI-assisted programming to agentic computing.](computing_evolution.webp)

The advance in computing have always made it easier for people to interact with systems, from manual coding to AI-assisted programming to agentic computing. Since 2025, the agent has become the primary interface between the person and the system. Agents operate the system on behalf of their human user, translating the user's intent into actions that the system can execute. However, the execution model of these agents differs from humans, yet they still interact with the system through the same interfaces and mechanisms designed for human users. This means that the systems and interfaces that were built with assumptions about human behavior now have to accommodate the different patterns of agent behavior. With a measurement focused on agents as system users (and workload), we can better understand and make grounded decisions to allow better system and agent co-design in the future.

## Measurement methodology

I measured the activity of AI coding agents on a shared HPC cluster by observing the processes they spawn and the resources they consume. The measurement is done by using 5 Hz process sampler, eBPF collectors, and Slurm accounting. The process sampler was run from June to September; while the eBPF collectors were run from October to November (there is a gap in coverage between September and October). The process sampler and eBPF collectors collect process telemetry on the login nodes and compute usage on the compute nodes are collected by using the Slurm accounting. All numbers will be derived from the eBPF collectors unless otherwise stated.

Every processes are attributed one actor: a person, an IDE, or an agent. The attribution is based on the ancestry of the process in the process tree with the priority of agent > IDE > person (i.e., if a process has an agent ancestor, it is attributed to the agent; otherwise, if it has an IDE ancestor, it is attributed to the IDE; otherwise, it is attributed to the person). For slurm jobs, the attribution is based on the actor that submitted the job from the shell tool call history.

![Humans and agents use the login nodes and the scheduler, observed by process collectors and Slurm accounting.](measurement_setup.webp)

![A process tree in which each process belongs to a person, an IDE, or an agent.](process_tree.webp)

![Each sbatch call in the traces is linked to its job record.](job_linkage.webp)


## Results

### A growing workload that cannot be ignored

In late June, the share of login-node users who ran an agent was 23%, and by November, it had risen to 30%. Even though agent users are only a third of the users who ran jobs, they hold a disproportionate share of the computational resources. Agent users hold 49% of the CPU-hours and 72% of the GPU-hours. Even the Slurm jobs that agents submitted themselves already hold 41% of the GPU-hours, up from 9% in June.

Another concern is that majority of agent users are not computer scientists (only 30% are). This mean that many users are relying on agents without fully understanding the underlying computational costs and implications.

![Weekly share of login-node users who ran an agent.](wc_users.webp)

![Share of jobs, CPU-hours, and GPU-hours held by agent users.](wc_compute.webp)

![Share of users who ran an agent, by research domain.](wc_domains.webp)


### Login node

In the login node, we observed that agents hold a median of 58% of active memory. Yet, most of this memory usage comes from idle agents that are not actively performing any work within the last hour. Those idle agents account for 72% of all agents, causing 41% of the total memory usage in the login node to be wasted. Agents also start a login shell for 17% of their tool calls. A login shell reruns the user's start-up files, which turns a trivial command into an expensive operation that requires 84 more processes and 8.3 seconds for start-up.

Agents also runs heavy computational work on the login node. Most login node of HPC clusters have limited computational resources per user, leading to a slower compute for those agents. In our traces, we observed that agents spend a significant portion of their time waiting for available cores, with the main thread of heavy work waiting for its single core 73% of its runnable time. These computations can be done more efficiently on compute nodes, where more cores are available.

![Live and working agent sessions over time.](wc_residency.webp)

![Cost of a login shell per call, and the share of calls that start one.](wc_overhead.webp)

![Running against waiting time and cores used by heavy agent work.](wc_loginwork.webp)

### Scheduler

Slurm is one of the interface that were built with human users in mind instead of agents. One component of Slurm that particularly being challenged by agents is how they answer `squeue` queries. Whenever a user queries for 2+ jobs, the controller must scan through the whole job table (and send the biggest allowed subset to the users and then perform the final filtering in the client side); leading to a longer time the read lock is held (blocking Slurm job submissions and other operations). This is shown by the increased bytes received per `squeue` call. This is shown by the figure below: 458x more bytes are needed for queries for 2+ jobs and 82% of the agent squeue bytes are from queries for 2+ jobs (compared to 52% of human's). This bad query pattern combined with the frequent polling by agents puts significant pressure on the Slurm controller, leading to increased latency and potential blocking of job submissions.

![Controller queries per minute and polling intervals by actor.](wc_scheduler.webp)

![Bytes received per squeue call and in total.](wc_squeue.webp)

### Shared storage

Shared storage systems, which are commonly used in HPC systems, tend to have lower bandwidth compared to local storage. This lower bandwidth can become a significant bottleneck for agents that frequently access and search through the shared storage. This is shown by the figures below: agents performing more scan resulting in them spending more time blocked on I/O. This is another system component being challenged by agents as human users typically do not query the shared storage as intensively (unless using scripts).

![Risky scans and hours blocked on I/O.](wc_risky.webp)

### Compute nodes

We always expect agents to be smarter in resource management, but in practice, they have worse resource requests compared to human users.

Within the same users, agent jobs over-request memory as much as the users' own jobs, and nine in ten jobs of both kinds ask for at least twice the memory they use. An agent could size a job from the usage of its previous jobs, but today it does not. Upon further investigation, we found that agents often request resources using the same patterns as human users, without adapting to their own usage history.

![Peak use of requested resources per job.](wc_sizing.webp)

Now a day, many HPC clusters encourage users to run agents inside compute jobs, which helps to offload the load from the login nodes but can lead to inefficient resource utilization as the reserved cores often remain idle.

![CPU use of jobs that host an agent.](wc_hosted.webp)

## Limitations

The measurements done in this project is a black-box approach. We only observe what a cluster operators can see from the outside, without access to the internal state of the agents or the jobs they submit.

## Change from proposal

In the project proposal, I proposed a product about agent observability for clusters. Yet, the project evolved into a research study focused on understanding the impact of agents on shared clusters. As a result, I would not make any claims about the reached goal of my project.

## Links

As the data is under a non-disclosure agreement, I cannot share it publicly. The same for the scripts as the sanitation procedure may reveal sensitive information.

## AI use

AI was used extensively in this project, from the collection of data to the analysis and presentation of results. Yet, the final interpretation of results and writings were done by human authors.
