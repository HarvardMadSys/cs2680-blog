---
title: "Cost-aware EvoX"
date: 2026-12-08
authors: ["Lance Bae"]
summary: "We investigate if self-evolving harnesses for LLM-driven evolutionary search perform better when given a variety of model options for mutation operations."
tags: ["agent-design", "agent-harness"]
draft: true
---

# Introduction

## LLM-driven Evolutionary Search

As LLMs become more and more capable in math and programming, new methods have emerged to use them to solve optimization problems. One such method is *LLM-driven evolutionary search*. First introduced by [FunSearch](reference), the method has many variants such as [AlphaEvolve](reference), [openevolve](reference), and [AdaEvolve](reference).

The main idea behind LLM-driven evolutionary search is to view a collection of candidate programs as a *population*, then surface certain programs as *parents* to an LLM in order to generate a child/*mutation*; you could imagine the prompt to the LLM being something like "We are trying to solve a problem $X$. Here are two potential candidates $A$ and $B$, create a new program that combines their ideas and performs better." The generated program is then potentially added to the population by some criteria. Note that this system can be considered a harness, as it is infrastructure built around an LLM API to achieve some goal.

## The Gap

As suggested by the number of different approaches to LLM-driven evolutionary search, there are many design choices that developers have to make when implementing their harnesses, such as the following:
- How is the population structured? Is it just one big collection, or are there sub-populations that are only allowed to mix every so often?
- How do we select the parent programs? Is it just one at a time? Two? Five? Do we select them uniformly, or give more weight to those with a higher optimization score?
- How do we prompt the LLM? Do we want it to create more diverse programs, or just focus on increasing our best score? Maybe we have different priorities at different phases?
- When do we accept new mutations into our population? And when do we evict old ones?

I thought that the right answers to these questions could very much vary depending on where the evolution process is at. For example, at the start, it might make sense to encourage diversity to create a variety of approaches; and once a promising idea has been found, it could make sense to encourage exploiting that direction. And so, I thought it would be interesting to design a self-evolving harness that could update its strategies as the evoltionary process progressed... only to find out that it had been done already [EvoX](reference).

However, investigating their implementation, I thought it was odd that they pretty much used the same model for everything. I thought it could make sense to provide a variety of model tiers for mutation e.g., when you're prioritizing diversity, it could make sense to use cheaper models to save money since you just want a greater number of programs. Whereas when you're exploiting, you might want to use a more expensive and capable model to find nicher optimizations.


# The Experiment

## Design and Evaluation

## Results



# Closing Thoughts
## Limitations


## Deviations from Proposal

## Future Directions

# AI Usage
