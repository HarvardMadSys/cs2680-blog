---
title: "Do RL-trained agents actually use their observations?"
date: 2026-12-08
authors: ["Eric Sun"]
summary: "I built a test that changes the board an agent is looking at and checks if the agent changes its move. Then I trained an agent with a reward for passing this test. This post tells what improved, what did not improve, and what broke during training."
tags: ["evaluation", "agent-design", "reinforcement-learning"]
draft: false
toc: true
cover: "cover.webp"
coverAlt: "Two Sokoban boards. In the first board the agent has a route to the target. In the second board the target has moved, and two routes are drawn: the old route and the new route."
coverCaption: "The question of this post. When the target moves, does the route of the agent move too?"
---

In the assignments of this course I built a harness for an agent and I served the model for the agent. In the final project I wanted to work on the agent itself. I wanted to know one thing: when we train an agent with reinforcement learning (RL), does the agent really look at what we show it before it acts?

<!--more-->

To answer this question I did two things. First, I built a test that measures if an agent uses what it sees. Second, I built a new training method that rewards the agent for using what it sees. This post tells the whole story of the project. Some parts of the project went well. Some parts did not go well, and I will show those parts too.

## The problem

An LLM agent works in a loop. First the agent gets an observation. The observation can be the result of a tool, a web page, or a game board. Then the agent replies with an action. Then the agent gets the next observation, and the loop continues.

Agentic RL is a way to improve the agent. The agent plays many episodes. When an episode ends well, the training makes the actions of that episode more likely in the future.

I started from three published methods.

- **GRPO** (Shao et al., 2024). The agent tries the same task many times. GRPO compares these tries with each other. The tries with a score above the average become more likely.
- **RAGEN-2** (Wang et al., 2026). The RAGEN-2 paper found a problem with GRPO: after training, the reasoning of an agent can become a fixed template that does not depend on the input. RAGEN-2 adds a filter that removes tasks with a weak training signal. RAGEN-2 also proposes two indicators to watch during training. The indicators are called reasoning entropy and Retrieval-Acc.
- **InfoPO** (Kong et al., 2026). InfoPO adds a reward when the feedback from the environment changes the next action of the agent.

These three methods have one thing in common. In all three methods, the main reward is the success of the task. The two indicators of RAGEN-2 check if the reasoning is different for different tasks. The reward of InfoPO pays for any change of action, and it does not matter if the new action is right or wrong.

So here is the gap. None of these methods check if the agent takes the **correct** action after its observation changes. I wanted to measure this, and I wanted to train for this.

## The two games

I used two puzzle games from RAGEN (Wang et al., 2025). The games are Sokoban and FrozenLake. I chose these games for one reason. For these games, a solver program can compute the best move for any board. The solver can also compute the best move for a board that I changed by hand.

![A Sokoban board and a FrozenLake board drawn with the games' own tiles.](games.webp "Left: Sokoban. The player must push the box onto the red target. Right: FrozenLake. The player must walk to the gift and must not step into a hole. Both boards come from real validation episodes.")

The agent does not see these pictures. The agent sees the board as text, with a grid of symbols and with coordinates. The agent answers with text like `<answer>Up || Right</answer>`.

Three rules of the RAGEN games are important for this post.

- One reply of the agent can contain at most 2 moves.
- One game has at most 5 turns and at most 10 moves.
- After every reply, the agent sees the new board.

Because of these rules, the agent usually cannot solve a puzzle with one reply. The agent must read the new board and then continue. Here is a real Sokoban game. The agent in this game was trained with my method.

![Five Sokoban boards, one per turn, each with the agent's two moves written below.](episode_sokoban.webp "A real Sokoban game on a puzzle that was not used in training (TwinPO agent, training step 120). The moves of the agent are written under each board. In the first four turns the agent does not make progress. In turn 5 the agent pushes the box onto the target.")

You can see that the agent does not play well. The agent walks into walls. The agent also cancels its own moves. This is normal for a small model with 1.5 billion parameters. Before any training, this model solves only about 11% of the Sokoban puzzles. Please remember this number when you read the results.

There is one more detail about FrozenLake. The prompt of FrozenLake tells the agent that the ice is slippery. But in my runs, I set the game so that every move always succeeds. So both games were fully predictable in my experiments. I will explain in the limitations why this detail is important.

## The measurement: the follow rate F

The question of this section is simple. When the agent chooses a move, does the agent really use the board that it sees?

It is hard to answer this question with the normal training setup. In the normal setup, the agent gets its reward at the end of the game. The reward only tells us if the agent won. The reward does not tell us how the agent chose each move. An agent can win a game because it read the board. An agent can also win a game because it repeated a pattern that worked before. From the outside, these two agents look the same.

So I set up a trick for the agent. I take a board that the agent already knows how to play. Then I secretly change one thing on the board, for example I move the target to a new place. After the change, the old route is wrong and a new route is the best route. Then I show the changed board to the agent and I watch what the agent does.

- If the agent still takes the old route, then I caught the agent. The agent did not really use the board. The agent only repeated what it did before.
- If the agent changes to the new route, then the agent really used the board that it saw.

I run this trick on every saved version of the agent. I save one version every 20 training steps, so I can see how the answer changes during the training.

![Four boards showing the original board with its best route, the board with the target moved and a new best route, the agent taking the new route (counts 1), and the agent keeping the old route (counts 0).](measurement.webp "How the test works. Board 1 is the original board with its best route. In board 2, I moved the target, so now a different route is the best route. I show board 2 to the agent. If the agent takes the new best move, the board counts as 1. If the agent takes the old move, the board counts as 0. This board is an example that I made. The solver checked both routes.")

I call the result of this test the follow rate, and I write it as $F$. Suppose I show $N$ changed boards to the agent. Suppose the agent takes the new best move on $N_{\text{new}}$ of these boards. Then the follow rate is:

$$F = \frac{N_{\text{new}}}{N}$$

There are three more details about the test.

- The solver checks every change that I make to a board. After the change, the best first move must be different from before. The puzzle must also still have a solution.
- I only count a board if the agent chose the best move on that board before I changed it. Without this rule, the follow rate would mostly measure if the agent can solve the puzzle at all.
- I test each saved version of the agent on 500 boards. The boards come from puzzles that were not used in training.

## The method: TwinPO

My training method is called TwinPO. The name means Twin-Observation Policy Optimization.

TwinPO follows the same logic as the measurement. In the measurement, I trick the agent with a changed board, and I only count the result. In TwinPO, I play the same trick during the training, and I pay the agent when the agent is not fooled. The idea is that the agent will learn to look at the board, because looking at the board is now rewarded.

![Four small boards: the board in training, a changed copy with the target moved, the new route with reward 1, and the old route with reward 0.](twinpo.webp "How TwinPO works. During training, TwinPO sometimes makes changed copies of the board that the agent is looking at. I call these copies twins. The agent answers each twin one time. If the move of the agent is the best move for the twin, the agent gets a reward of 1. If not, the agent gets a reward of 0.")

Here are the details of TwinPO.

- In 5% of the training steps, the agent also answers 4 twins of its current board.
- For 2 of the 4 twins, the change makes a different move the best move. For the other 2 twins, the change does not affect the best move. So the agent is also rewarded when it does not react to a change that is not important.
- A twin is only one step. The game does not continue from a twin.

### The reward of normal training

In normal training, the reward comes from the game. Here are the points for Sokoban.

| Event | Points |
| --- | --- |
| The agent makes one move | −0.1 |
| The box arrives on the target | +1 |
| The puzzle is solved | +10 |
| A reply of the agent has a wrong format | −0.1 |

FrozenLake is simpler. The agent gets +1 when it reaches the gift, and −0.1 for a reply with a wrong format. All the other moves give 0 points.

The reward of one game is the sum of all its points. I write this reward as $R_{\text{game}}$. For example, the Sokoban game in the figure above has 10 moves and ends with the box on the target, so its reward is $10 \times (-0.1) + 1 + 10 = 10$.

GRPO does not use $R_{\text{game}}$ directly. The agent plays the same puzzle 16 times. GRPO compares each game with the average of these 16 games:

$$A_{\text{game}} = \frac{R_{\text{game}} - \text{mean of the 16 games}}{\text{standard deviation of the 16 games}}$$

If $A_{\text{game}}$ is positive, the training makes the replies of this game more likely. If $A_{\text{game}}$ is negative, the training makes the replies of this game less likely. This is the whole reward of normal training. Nothing in this reward looks at a single board.

### The reward of TwinPO

TwinPO keeps everything above and adds one more reward. Each twin gets its own reward:

$$R_{\text{twin}} = \begin{cases} 1 & \text{if the move of the agent is the best move for the changed board} \\\\ 0 & \text{if not} \end{cases}$$

The 4 twins of one board are compared with each other, in the same way as the 16 games above. This gives $A_{\text{twin}}$ for each twin.

The training loss of TwinPO is then the normal loss plus the twin loss, and the twin loss has half the weight:

$$L_{\text{TwinPO}} = L(A_{\text{game}}) + 0.5 \times L(A_{\text{twin}})$$

So normal RL gives the reward only one time, at the end of the game. TwinPO also gives a reward immediately, when the agent acts correctly on the board that it sees.

I want to be clear about one thing. The reward of TwinPO uses the answer of the solver. The normal GRPO training never gets this answer. This means two things. First, TwinPO only works for tasks where a program can compute the correct action. Second, TwinPO gets extra help that the other methods do not get.

## How I evaluated

**The model and the training.** I used the model Qwen2.5-1.5B-Instruct with a LoRA adapter of rank 64. I trained each agent for 200 steps with the RAGEN trainer. Each training run used one RTX PRO 4500 GPU with 32 GB of memory. Each training run took about 12 hours.

**The baselines.** I compared TwinPO with four baselines. The first baseline is the model before any training. The second baseline is GRPO. The third baseline is GRPO with the filter of RAGEN-2. This third baseline is the strongest published method for these games. The fourth baseline is the InfoPO reward, which I moved into the same trainer. I ran all the baselines again on my own machine. I only compare TwinPO with my own runs of the baselines. I do not compare TwinPO with the numbers in the papers.

**Two extra controls.** I added two more comparisons to understand where an improvement comes from.

- The first control uses the same twins as TwinPO, but it rewards any changed move. It does not matter if the changed move is right or wrong. I call this the any-change control. It is the idea of InfoPO inside the system of TwinPO.
- The second control is about the amount of training. In each training step, the trainer updates the model several times. The number of updates depends on how many training rows a method produces. The twins add training rows, so my first TwinPO runs updated the model 7 times in each step, and the baselines updated the model only 2 or 4 times. To separate the effect of the reward from the effect of more updates, I ran TwinPO again with only 2 updates in each step, and I ran GRPO with the filter again with 7 updates in each step.

**Which runs are in which figure.** Because of the second control, there are several versions of TwinPO and of the baseline. This table lists every version that appears in this post. In the figures, every label also shows the number of updates.

| Method | Game | Learning rate | Updates in each step | Seeds |
| --- | --- | --- | --- | --- |
| GRPO | FrozenLake | 3e-5 | 4 | 3 |
| GRPO + filter | FrozenLake | 3e-5 | 4 | 3 |
| GRPO + filter, more updates | FrozenLake | 3e-5 | 7 | 3 |
| TwinPO, fewer updates | FrozenLake | 3e-5 | 2 | 3 |
| TwinPO, more updates | FrozenLake | 3e-5 | 7 | 3 |
| GRPO | Sokoban | 3e-5 | 4 | 3 |
| GRPO + filter | Sokoban | 3e-5 | 2 | 3 |
| InfoPO-style | Sokoban | 3e-5 | 4 | 3 |
| TwinPO, fewer updates | Sokoban | 3e-5 | 2 | 3 |
| TwinPO, more updates | Sokoban | 3e-5 | 7 | 3 |
| GRPO + filter, any-change control, TwinPO | Sokoban | 6e-6 | 2 for all three | 5 |

The last row is the second experiment. In the second experiment, all three methods have the same number of updates.

**The test puzzles.** Every 20 training steps, I measured the success rate on 512 puzzles that were not used in training. I measured the follow rate on 500 boards for each saved version of the agent.

**Two experiments.** I ran two experiments.

1. The first experiment is the main experiment. It uses a learning rate of 3e-5 and 3 random seeds for each setting. It covers both games.
2. The second experiment is smaller. It only uses Sokoban. It uses a lower learning rate of 6e-6 and 5 random seeds for each method. Before I started the second experiment, I wrote down the metric, the threshold, and the result that I expected.

**The cost.** In total, 96 training runs with the 1.5B model produced results. The first experiment has 27 settings with 3 seeds each, which gives 81 runs. The 27 settings are: 5 settings for the published baselines on the two games, 6 settings for TwinPO and its variants with 7 updates, the same 6 settings with 2 updates, 4 settings for GRPO with the filter with more updates, and 6 settings for the harness test. The second experiment has 3 methods with 5 seeds each, which gives 15 runs. One training run took about 14 hours on average on one GPU, and the 96 training runs used 1,334 GPU-hours together. The project also needed early test runs, runs to choose the settings, and evaluation runs. When I count every run of the project, the total is about 1,760 GPU-hours.

## What went well

### Agents with the same accuracy follow a changed board 33% to 56% of the time

![Bar chart for five FrozenLake settings. Accuracy on unchanged boards: GRPO 0.75, GRPO + filter 0.79, GRPO + filter with 7 updates 0.57, TwinPO with 2 updates 0.74, TwinPO with 7 updates 0.81. Follow rate F: 0.34, 0.33, 0.55, 0.37 and 0.56. Dots show the seeds.](f_vs_accuracy.svg "FrozenLake at the end of training, with a learning rate of 3e-5. Each bar is the average of the seeds, and each dot is one seed. The label under each pair of bars shows the method and the number of updates in each training step. The grey bars show how often the agent chooses the best move on a normal board. The red bars show the follow rate F. For GRPO + filter with 7 updates, only 2 of the 3 seeds have a follow rate at this step.")

First look at the grey bars. On normal boards, four of the five agents are close to each other. These four agents choose the best move on 74% to 81% of the boards.

Now look at the red bars. When I change the board, the agents are not close anymore. The follow rate is between 0.33 and 0.56. For example, GRPO with the filter (4 updates) and TwinPO (7 updates) have almost the same accuracy, 0.79 and 0.81. But their follow rates are 0.33 and 0.56.

So the follow rate measures something that the accuracy does not measure. The accuracy tells how often the agent chooses the best move on a board that it sees for the first time. The follow rate tells how often the agent changes to the new best move after the board changes. Two agents can be equal on the first number, 0.79 and 0.81, and be far apart on the second number, 0.33 and 0.56.

The label under each pair of bars shows the number of updates in each training step. The number of updates also matters for the follow rate. I show this in the next figure, and I come back to it in the limitations.

### TwinPO learns to follow the change much earlier

![Line chart of the follow rate F over 200 training steps on FrozenLake for TwinPO with 7 updates, TwinPO with 2 updates, GRPO + filter with 7 updates, GRPO + filter with 4 updates, and GRPO with 4 updates.](f_training.svg "The follow rate F on FrozenLake during training, with a learning rate of 3e-5. Each line is the average of 3 seeds, and each label shows the number of updates in each training step. The colored areas show the lowest and the highest seed for two of the lines. The line of GRPO + filter with 7 updates stops at step 180, because one seed has no value at step 200.")

This figure shows the follow rate during the whole training. To see the effect of the reward alone, compare the two lines with 7 updates. These two runs update the model the same number of times. The only difference is the reward of TwinPO.

With TwinPO, the agent learns to follow the change much earlier. At step 80, the follow rate of TwinPO is 0.42, and the follow rate of GRPO with the filter is 0.19. At step 120, the follow rate of TwinPO is 0.49, and the follow rate of GRPO with the filter is 0.16. From step 20 to step 180, the follow rate of TwinPO is higher than the follow rate of this baseline at every step. At steps 60, 80 and 120, it is more than two times higher.

The baseline catches up only at the very end of the training. I discuss this in the limitations.

### Inside each game, the follow rate goes together with success

![Two horizontal bar charts of rank correlations with held-out success, one for FrozenLake and one for Sokoban. FrozenLake: strict follow rate +0.56, loose follow rate +0.55, accuracy +0.70, RAGEN-2 entropy -0.11, RAGEN-2 Retrieval-Acc -0.06. Sokoban: strict follow rate +0.39, loose follow rate +0.77, accuracy +0.81, RAGEN-2 entropy -0.28, RAGEN-2 Retrieval-Acc +0.06.](correlation.svg "How strongly each measure is related to the success rate on new puzzles, computed separately for each game. All the saved agents come from the first experiment, so they all have the same learning rate of 3e-5. A value of +1 means that the measure and the success rate always go up and down together. A value of 0 means that there is no relation.")

During training I saved the agent every 20 steps. For each saved agent, I have its success rate on new puzzles, and I have several measures. This figure shows which measures go together with the success rate. I computed the numbers separately for each game. If I mix the two games, the result can come only from the difference between the games, because the FrozenLake agents have both a higher success rate and a higher follow rate than the Sokoban agents.

The figure has two versions of the follow rate. The first version is the follow rate F that I defined above. It only counts boards that the agent answered correctly before the change. I call it the strict version. The second version counts all the changed boards. I call it the loose version.

Inside each game, the strict follow rate F still goes together with the success rate. The value is +0.56 on FrozenLake and +0.39 on Sokoban. The two indicators of RAGEN-2 are close to zero or negative in both games. So inside one game, the two indicators of RAGEN-2 tell almost nothing about which agent is good. This was one of the tests in my proposal, and the follow rate passed it.

I also need to be honest about the grey bars. The grey bars are the simple accuracy on normal boards. In both games, the simple accuracy predicts the success rate better than the follow rate F does. So the follow rate is not the best tool to predict success. The follow rate is useful for a different reason, which I showed in the first figure: the follow rate tells how often an agent changes to the new best move after the board changes, and two agents with the same accuracy can have very different follow rates.

### TwinPO beat the published method on Sokoban, because it stays stable longer

![Two line charts for Sokoban at learning rate 6e-6: success on held-out puzzles and share of valid actions over 200 training steps, for TwinPO, GRPO + filter and the any-change control.](sokoban_lr6e6.svg "The second experiment: Sokoban with a learning rate of 6e-6 and 5 seeds for each method. All three methods update the model 2 times in each training step. Each line is the average of the 5 seeds. The colored areas show the lowest and the highest seed. The left chart shows the success rate on new puzzles. The grey area marks the steps that I chose for the comparison before the experiment. The right chart shows how many actions of the agent are legal moves.")

This is the second experiment. Before the experiment, I wrote down what I expected. I expected that TwinPO would not be better than GRPO with the filter by 0.03 or more. I was wrong. Here are the average success rates for training steps 160 to 200. The number after ± is the standard deviation over the 5 seeds.

| Method (5 seeds each, 2 updates in each step) | Success rate, steps 160 to 200 |
| --- | --- |
| Model before training | 0.109 |
| GRPO + filter (RAGEN-2) | 0.082 ± 0.017 |
| Any-change control | 0.108 ± 0.024 |
| TwinPO | 0.130 ± 0.025 |

The success rate of TwinPO is higher than the success rate of GRPO with the filter by 0.049. A one-sided Welch test gives p = 0.0045 for this difference. The number of updates cannot explain this difference, because all three methods have 2 updates in each step in this experiment. But the two methods with twins still train on extra rows in each step, and the baseline does not.

The reason for this result is stability. In these late steps, every method is going down. GRPO with the filter falls below the model before training. TwinPO stays above the model before training, 0.130 against 0.109. So TwinPO keeps its ability for a longer time than the baseline does.

The right chart shows this. After training step 120, all three methods start to write replies that are not legal moves. When this happens, the success rate goes down. TwinPO goes down more slowly than the others. At step 200, 41% of the actions of TwinPO are still legal moves. For GRPO with the filter, only 28% of the actions are still legal moves. Before the methods start to go down, at step 100, I cannot clearly separate the methods.

The any-change control is between the two. It never uses the answer of the solver, and it reaches 0.108. So a part of the difference comes from the twin steps themselves, and not from rewarding the correct move.

I also compared the best saved agent of each run. The best agents are above the model before training for all methods: 0.19 for TwinPO, 0.17 for the any-change control, and 0.15 for GRPO with the filter.

## What did not go well

### TwinPO did not solve more FrozenLake puzzles

![Two bar charts of success at steps 160 to 200 for every method, on Sokoban and on FrozenLake, at learning rate 3e-5. Each label shows the method and its number of updates. Dots show the three seeds.](success_lr3e5.svg "The success rate at the end of training in the first experiment, with a learning rate of 3e-5. Each bar is the average of 3 seeds. Each dot is one seed. The label under each bar shows the method and the number of updates in each training step. If a run stopped early, I count its success as 0 after it stopped.")

On FrozenLake, TwinPO solved fewer puzzles than the published methods. The success rate of GRPO is 0.44, and the success rate of GRPO with the filter is 0.46. Both use 4 updates. The success rate of TwinPO is 0.26 with 2 updates and 0.30 with 7 updates. GRPO with the filter with 7 updates reaches 0.33. So on FrozenLake, TwinPO did not give a higher success rate with either number of updates.

On Sokoban in this first experiment, every method ended below the untrained model. The untrained model solves 11% of the puzzles. All three seeds of TwinPO with 2 updates ended at zero. This experiment cannot tell which method is better on Sokoban. This experiment mostly shows that the training failed.

### TwinPO did not raise the follow rate on Sokoban

In the second experiment, TwinPO solved more Sokoban puzzles. But the follow rate of TwinPO was not higher there. At step 200, the follow rate of TwinPO is 0.03, and the follow rate of GRPO with the filter is 0.10.

This means that I cannot explain the better result on Sokoban by saying that the agent reads the board better. The any-change control gives another hint. The any-change control never uses the answer of the solver, and it still gets a large part of the same improvement. So I think the twin steps help the training to stay stable for a longer time. It seems that the exact reward of the twin steps is less important.

So my two good results are in two different places. On FrozenLake, with one learning rate, TwinPO learned to follow the change much earlier. On Sokoban, with another learning rate, TwinPO beat the published method. I do not have one single setting where both results appear together.

### The training breaks, and the agent stops replying

In the first experiment, the most common result was not that one method won. The most common result was that the agent stopped playing the game.

![Two rows of FrozenLake boards. Top: an untrained agent replies on turns 1 to 3 and reaches the gift. Bottom: after 120 GRPO steps the agent replies on turns 1 and 2, then returns blank replies on turns 3, 4 and 5.](episode_frozenlake.webp "Two real FrozenLake games. In the top row, the model before training replies in every turn and reaches the gift in turn 3. In the bottom row, the agent after 120 steps of GRPO training replies two times. After that, the agent sends empty replies until the game ends.")

![Three line charts of the share of later turns that get a reply, over training: FrozenLake at learning rate 3e-5, Sokoban at 3e-5, and Sokoban at 6e-6.](replies.svg "How often the agent still replies after its first turn, on puzzles that were not used in training. Left and middle: the first experiment, with a learning rate of 3e-5 and 3 seeds. Right: the second experiment, with a learning rate of 6e-6 and 5 seeds. The TwinPO lines are the TwinPO runs with 2 updates in each step. A line ends when a run stopped early.")

In the first experiment, the agent replies in every turn at training step 40. At training step 80, the agent on FrozenLake replies in fewer than half of the later turns. TwinPO does not prevent this problem. The TwinPO lines in this figure are the TwinPO runs with 2 updates, and they are the worst case. From step 80, these TwinPO agents do not reply at all after the first turn.

There is a surprising part. While the agent stops replying, the success rate on FrozenLake still goes up. You can see this in the success figure above. The agent becomes better at the puzzles that it can finish with its first one or two replies. The agent gives up on all the other puzzles. If you only look at the success rate, you cannot see this problem.

In the second experiment, with the lower learning rate, the agent continues to reply. You can see this in the right chart. But as I showed before, the legal moves still decrease late in the training. So this problem depends on the learning rate. I did not find the reason for this problem.

### Ideas that were wrong, and tests that I could not run

- **My first hypothesis was wrong.** In the proposal, I expected that the follow rate would first go up and then go down during GRPO training. This did not happen in any setting. On FrozenLake, the follow rate goes up until step 200.
- **One control did not give a clear answer.** I wanted to know if the improvement comes from the changed boards or only from the extra help of the solver. So I ran a version that gives the solver reward on the normal board, without any change. On Sokoban, this version got a success rate of 0.02, and TwinPO got 0.07. But for each of them, only one seed out of three survived. So this comparison does not prove anything. I also did not run it on FrozenLake.
- **I could not test the harness idea.** I planned to test a harness that gives the agent a short summary of the state. Every run with this harness failed before step 60. So I had nothing to compare.
- **My tool to classify the failures did not work.** I wanted to know if the agent fails because it reads the board wrong, or because it plans wrong. I built a tool that asks the agent questions about the board. This tool had to reach 0.80 on the untrained model before I could trust it. It reached only 0.77 on FrozenLake and 0.46 on Sokoban. So I do not use its results.
- **The training makes the agent solve fewer different puzzles.** I gave the agent 16 tries for each puzzle. The untrained model solves 73% of the FrozenLake puzzles at least one time. After GRPO training, this number is only 54%. This happens even though the success rate for a single try went up.

## Limitations

- **I used one small model and two small games.** All the results are for Qwen2.5-1.5B on a 6x6 Sokoban board with one box, and on a 4x4 FrozenLake board.
- **The games were predictable.** In my runs, the ice in FrozenLake never slipped. So the first board already contains all the information. In theory, an agent could make a plan from the first board and never look again. These games do not really force the agent to read the later boards. The real goal is an agent that uses tools, where the result of a tool cannot be predicted. I did not test this.
- **TwinPO trains on the same kind of question that the follow rate asks.** The test boards come from puzzles that were not used in training. But the type of change is the same in training and in the test. So a part of the improvement in the follow rate could be only practice.
- **The number of updates also changes the follow rate.** On FrozenLake, TwinPO with 7 updates is ahead of the baseline with 7 updates during the training, but the baseline catches up at the end: at step 200 the follow rates are 0.56 and 0.55, and the baseline number comes from 2 seeds. TwinPO with only 2 updates reaches 0.37, which is close to the baselines with 4 updates (0.33 and 0.34). So the reward of TwinPO speeds up the follow rate, but I did not show that it gives a higher final follow rate.
- **There are few seeds.** The first experiment has 3 seeds, and the seeds are very different from each other. The second experiment has 5 seeds.
- **The two good results are in different settings.** TwinPO learned to follow the change earlier on FrozenLake with a learning rate of 3e-5. TwinPO beat the published method on Sokoban with a learning rate of 6e-6.
- **The success rate has some noise.** For the success rate, the agent plays each puzzle one time with a sampling temperature of 0.5. Also, I chose the best saved agent of each run on the same puzzles. This makes the best-agent numbers a little too high for every method.
- **I skipped one planned check.** I planned to look at about 200 changed boards by hand, to see if the changes are realistic. I did not do this.

## Which goals I reached, and what changed

**The 75% goal was the measurement.** I reached this goal. The proposal asked for the test, and for a measurement of the follow rate during GRPO training and during training with the RAGEN-2 filter, with 3 seeds. I built the test, the solver checks every change, and I ran the measurement. One small part is missing: I planned to check about 200 changed boards by hand, and I did not do this.

**The 100% goal was the method.** I reached this goal too. The proposal asked for a comparison of TwinPO with all the baselines and controls on both games, and for a test with a different harness. I ran all of these experiments. The comparison gave clear results, and I showed them above. The harness test did not give a result, because every training run with the new harness failed early. So I completed the planned work of this goal, but one part of it has no answer.

**The 125% goal was a task with tools.** Although I didn't start this goal, I used the remaining time for work that was not in the proposal: the second experiment with 5 seeds, the controls with the same number of updates, and the study of why the agent stops replying.

These things changed after the proposal.

- I planned to use a GPU with 96 GB of memory. I got a GPU with 32 GB. So I trained a LoRA adapter, and I did not train the full model.
- In the proposal, TwinPO used twins in 25% of the steps. With this setting, one run would take several days. So I changed it to 5% of the steps, with an upper limit.
- The InfoPO reward does nothing when the RAGEN-2 filter is also active. So I ran the InfoPO baseline on normal GRPO, without the filter.
- In the middle of the project, I found that the TwinPO runs update the model more often than the baselines. So I added controls with the same number of updates.
- After the first experiment, I wrote down a plan for the second experiment, and then I ran it with a lower learning rate and 5 seeds.

## What I want to do next

1. I want to turn on the slippery ice in FrozenLake, or move to a task with tools. Then the agent really needs to look again.
2. I want to run the setting of the second experiment on FrozenLake too. Then I can compare the follow rate and the success rate in one setting.
3. I want to find out what happens between training step 40 and training step 80, when the agent stops replying.

## Repository

The code, the raw measurements, and the scripts for all the figures are in this repository: <https://github.com/Eric3939/TwinPO>.

## AI use

*I used Claude Code for implementation, experiment execution, log inspection, data checks, figure generation, and publication setup.*

**What I gave to the AI.** The AI wrote most of the code. This includes the code of the test, the code of TwinPO inside the RAGEN trainer, the job scripts for the cluster, the analysis scripts, and the scripts for the figures. The AI also started and watched the training runs on the cluster. 

**What I did myself.** I chose the topic and the papers to start from. I decided the direction of the project every time the direction changed. For example, after the first experiment failed, I decided to run a second experiment. I talked with the course staff about the GPU limits. I decided which results go on the poster and how to tell the story. I checked the results by asking how each number was computed.

**Where the AI helped.** The biggest help was speed. I could not run and watch 96 training runs by hand next to the assignments. The AI also found two real problems. The first problem was a bug in the LoRA code of the trainer, which made the early runs invalid. The second problem was that the TwinPO runs updated the model more often than the baselines. Because of the second problem, I added the controls with the same number of updates.

**Where the AI gave me wrong results, and how I found them.**

- A summary from the AI said that the trained agent writes its whole plan in the first turn and then stays silent. This was wrong. I asked to see a real game. In the real game, one reply can contain only 2 moves, so a whole plan in one reply is not possible.
- The AI made a mistake in the harness code. Some runs had the label of the summary harness, but they really ran a different setting. The AI found this mistake later, and the runs were repeated.
- The AI told me that this project has 136 training runs, and later 114. Both numbers were wrong. I asked how the seeds and the settings add up, and a reviewer of this post asked the same question. The correct number is 96 runs that produced results. The other folders were cancelled runs and runs that failed at the start.
- On the poster, one correlation number belonged to a different version of the follow rate than the version in the figures. I corrected this number in this post.

From these cases I learned one rule. I do not trust a summary from the AI. I ask the AI to compute the number again from the raw files, or I ask to see a real example.

**What it cost.** The project used about 1,760 GPU-hours on the course cluster. The AI usage is under the Claude subscription offered by Harvard University. 

## References

- Shao, Z. et al. DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models (GRPO). arXiv:2402.03300, 2024.
- Wang, Z. et al. RAGEN: Understanding Self-Evolution in LLM Agents via Multi-Turn Reinforcement Learning. arXiv:2504.20073, 2025.
- Wang, Z. et al. RAGEN-2: Reasoning Collapse in Agentic RL. arXiv:2604.06268, 2026.
- Kong, F. et al. InfoPO: Information-Driven Policy Optimization for User-Centric Agents. arXiv:2603.00656, 2026.
- Qwen Team. Qwen2.5 Technical Report. arXiv:2412.15115, 2024.
