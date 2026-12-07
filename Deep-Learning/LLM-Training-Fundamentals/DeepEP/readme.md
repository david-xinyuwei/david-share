# Inside DeepSeek DeepEP: How Extreme Communication Optimization Accelerates Modern MoE Models

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)


## A Brief Look at the Reinforcement Learning Approach of DeepSeek-R1

DeepSeek AI quickly post-trained DeepSeek-V3 (the base version) with a simple reinforcement learning (RL) pipeline and created a new model called DeepSeek-R1. The model now scores highly on a wide range of benchmarks and has 685 billion parameters (6,850 × 10^8).

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/11.png)

DeepSeek AI has released R1 distilled models based on Llama 3.1/3.3 and Qwen2.5.

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/12.png)

Below I first give a rough introduction to the concepts of reinforcement learning, then walk through the reinforcement learning steps of DeepSeek-R1.

### Basic Concepts of Reinforcement Learning

#### State

- Definition: a description of the environment situation or information the agent is in at a particular time step.
- Example: in a board game, the arrangement of all pieces on the board is the current state.

#### Action

- Definition: a behavior or decision the agent can take in a given state.
- Example: in robot control, the robot can choose to move forward, move backward, turn, and so on.

#### Reward

 

- Definition: the feedback signal the agent receives from the environment after taking an action, used to measure how good that action was.
- Example: in a game, the points earned for defeating an enemy.

#### Policy

 

- Definition: a rule or function that maps states to actions and tells the agent which action to choose in each state.
- Notation: ( \pi(s) = a ), i.e., in state ( s ) choose action ( a ).



### Core Models in Reinforcement Learning

#### Policy Model

- Role: generates an action, or a probability distribution over actions, from the current state.
- Goal: learn the optimal policy so that the agent maximizes its cumulative reward in the environment.
- Position: the main model being trained in reinforcement learning.

#### Value Model

- Role: estimates the value of a given state or state-action pair, i.e., the expected cumulative future reward from this point on.
- Goal: give the policy model an estimate of how good its actions are and support its updates.
- Advantages:
  - Balancing short-term and long-term gains: helps the agent balance immediate rewards against future rewards.
  - Higher learning efficiency: lowers the variance of policy updates and makes training more stable.

#### Reward Model

- Role: when the environment cannot provide a reward directly, it evaluates the quality of the policy model's output and produces a reward signal.
- Use cases: natural language processing, dialogue systems and other tasks where the environment cannot quantify the reward directly.
- Position: a model introduced in special cases to simulate the environment's reward signal.

### When the Environment Provides Rewards

#### When the environment can provide a reward signal directly

1. Clear rules and goals

   - Reward signal: a positive reward for a successful action, a negative reward for a failure or a mistake.

2. Reward signal: given immediately based on the game score, the win or loss, and so on.

3. Game environments: e.g., Atari games, Go, chess.

   Robot control and motion planning: e.g., walking, grasping objects.

4. Clear criteria for task success

   - Navigation and path planning: a reward for reaching the target position.

5. Simulated or controllable environments

   - Physics-engine simulation: the reward is computed directly from the simulation result.

#### When the environment cannot provide a reward signal directly

1. Complex natural language tasks
   - Examples: dialogue generation, text summarization.
   - Challenge: text quality is hard to quantify, so the environment cannot provide a reward directly.
2. Tasks that need subjective evaluation
   - Examples: artistic creation, sentiment analysis.
   - Challenge: output quality depends on subjective human perception.
3. Social interaction and ethics
   - Examples: human-computer interaction, moral decision-making.
   - Challenge: complex social norms are involved, which the environment can hardly evaluate.

### Why the Value Model Matters

#### Cumulative reward

 

- Immediate Reward: the reward the agent receives right after its current action.
- Cumulative Reward (or Return): the discounted sum of all future rewards from the current time step on.
- The goal of reinforcement learning: maximize the expected cumulative reward, not just the immediate reward.

#### The value model's role when the environment gives rewards directly


Even when the environment provides an immediate reward signal, the value model still plays a key role in the following ways:

1. Estimating long-term returns
   - Evaluating future returns: the value model predicts the cumulative future reward starting from the current state or action.
   - Supporting policy optimization: it helps the policy model choose actions that bring higher long-term returns.
2. Balancing short-term and long-term interests
   - Avoiding short-sightedness: it keeps the agent from chasing only high immediate rewards while ignoring long-term goals.
   - Planning complex strategies: in tasks that take many steps to reach the goal, the value model helps the agent work out a strategy.
3. Lowering the variance of policy updates
   - Higher learning efficiency: the value model provides stable value estimates and reduces randomness in policy updates.

#### Advantages of the value model

1. Better learning efficiency and stability
   - Lower variance: estimating future returns reduces fluctuations in policy updates.
   - Faster convergence: helps the policy model learn the optimal policy sooner.
2. Effective exploration and decision-making
   - Guiding exploration: the value model identifies high-value states and encourages meaningful exploration.
   - Balancing exploration and exploitation: strikes a balance between known high-value actions and exploring new strategies.
3. Handling delayed rewards
   - Long-horizon tasks: when rewards are delayed, the value model helps the agent understand how its current action affects the future.

### Case Studies

#### (1) Game environments

- Challenges:
  - Delayed rewards: in Go, for example, the final win or loss depends on a long series of complex moves, and there may be no obvious reward along the way.
  - Complex strategy: the agent must form a long-term strategy rather than rely on the immediate score alone.
- Role of the value model:
  - Predicting the future win rate: estimates the advantage of the current board position to support decisions.
  - Guiding policy improvement: helps the policy model choose moves that lead to the final win.

#### (2) Robot control and motion planning

- Challenges:
  - Continuous action space: action selection is complex and continuous.
  - Insufficient real-time feedback: a single-step immediate reward is not enough to guide a complex task to completion.
- Role of the value model:
  - Path planning: estimates the long-term effect of different action sequences and plans the optimal route.
  - Obstacle avoidance and goal reaching: balances avoiding obstacles against reaching the goal and optimizes task completion.

### Summary

- The key role of the value model in reinforcement learning:
  - Estimating long-term cumulative reward: helps the agent weigh immediate rewards against future gains and choose the optimal policy.
  - Improving the policy model's learning efficiency: provides stable value estimates, lowers the variance of policy updates and makes training more stable.
- Even when the environment can provide rewards directly, the value model is still indispensable:
  - Handling complex tasks: in tasks that need long-term planning and multi-step decisions, the value model is key to the policy's success.
  - Avoiding short-sighted behavior: keeps the agent from focusing only on immediate gains and ignoring strategies that may bring higher long-term returns.
- Using the reinforcement learning models together:
  - Policy model: always the core model being trained; it decides the agent's actions.
  - Value model: supports the policy model with value estimates and makes policy training more efficient and effective.
  - Reward model (when needed): when the environment cannot provide a reward signal directly, a reward model is introduced to evaluate the agent's output and produce the reward.



## Reinforcement Learning for Large Language Models

When training large language models, especially with Reinforcement Learning from Human Feedback (RLHF), a value model is usually not used. Let me explain why in detail.

### 1. Models Involved in RLHF


Two models are mainly involved in RLHF training:

1. Policy Model:

   - This is the large language model you want to train; it produces text output from an input (such as a prompt or a question).
   - Goal: generate high-quality answers that meet human expectations.

2. Reward Model:

   - Role: evaluates the quality of the policy model's output and gives a corresponding reward signal.

   - Training method: trained on human feedback data (such as human preference comparisons between different answers) so that it can imitate human evaluation criteria.

     In this setup, no Value Model is introduced.

### 2. Why No Value Model Is Used

#### 2.1 The nature of the task is different

- Short-term decision task:
  - Generation by a language model is usually a one-off, short-term task.
  - Generating the output for each input (such as a question) can be treated as an independent episode, with no long-term state transitions or decision sequences.
- Immediate reward available:
  - The reward model can evaluate the policy model's output right away and provide an immediate reward signal.
  - There is no need to estimate the cumulative future reward, because each generation ends once it receives its reward.

#### 2.2 The value model has no clear role

- What the value model does:
  - In traditional reinforcement learning, the value model estimates the expected cumulative future reward from the current state.
  - In tasks that require a long-term strategy and involve delayed rewards, the value model is essential.
- In language models:
  - There are no clear state transitions or long-term returns, so the value model is of limited use.
  - The result of each generation is visible immediately, so future rewards need not be predicted.

#### 2.3 Practical trade-offs

- Model complexity and compute cost:
  - Adding a value model increases training complexity and compute consumption.
  - For high-dimensional natural language processing tasks, a value model is harder to train and its benefit is not guaranteed.
- Effectiveness of existing methods:
  - The combination of a policy model and a reward model already works well in practice.
  - Policy optimization algorithms such as PPO, combined with direct feedback from the reward model, optimize the policy model effectively.

### 3. Additional Note: When a Value Model Is Used

- Research:
  - Although mainstream RLHF methods do not use a value model, some research may explore adding one to try to improve performance.
  - However, these attempts have not become mainstream, and their actual effect still needs to be validated.
- Special task scenarios:
  - If language generation is extended to settings that need long-term planning, such as multi-turn dialogue or story generation, a value model may be considered.
  - Even so, current mainstream methods still mostly combine a policy model with a reward model.

### 4. Summary

- When training large language models, a value model is basically not used.
- Main reasons:
  - Short-term nature of the task: language generation is usually immediate and completed in one pass.
  - Immediate rewards exist: the reward model can evaluate the output immediately and provide the needed reward signal.
  - Model complexity and compute cost: a value model adds complexity with no clear benefit.
  - Effectiveness of existing methods: the combination of a policy model and a reward model already meets the training needs.



## The GRPO (Group Relative Policy Optimization) Algorithm

DeepSeek-R1 used the GRPO (Group Relative Policy Optimization) algorithm for its reinforcement learning.

**GRPO (Group Relative Policy Optimization) is a reinforcement learning method designed specifically for training large language models (LLMs). Its core goal is to optimize the Policy Model directly, without a Value Model or a Reward Model, and to improve the model's ability to generate high-quality answers.**

 

### Core Ideas of GRPO

1. Group sampling:

   - Step: for each input (such as a question or a prompt), the current policy model generates several candidate answers, which form a group of answers.
   - Purpose: generating several answers provides a set of samples for later comparison and evaluation.

2. Reward assignment:

   - Correctness: whether the answer is correct (for example, the result of a math calculation or the answer to a programming problem).
   - Format compliance: whether the answer follows the specified format or structure (for example, whether it includes the thinking process).

3. Step: each candidate answer is evaluated with predefined rules and given a reward.

   Reward criteria:

   Characteristic: rewards are assessed and assigned automatically from the content of the answer; no reward model needs to be trained.

4. Computing the relative advantage:

   - Advantage = reward of the answer - average reward of all answers in the group

5. Step: for each candidate answer, compute its advantage relative to the group average.

   Calculation method:

   Purpose: determine which answers are better than average and which are worse.

6. Policy update:

   - Raise the probability of answers with a high advantage: makes the model more inclined to generate high-quality answers.
   - Lower the probability of answers with a low advantage: makes the model less likely to generate low-quality answers.

7. Step: adjust the parameters of the policy model according to the computed advantages.

   Characteristic: through relative comparison, the policy is optimized directly without a value model.

### Why Use GRPO?

- Avoiding the complexity of a value model:
  - **A Value Model** is hard to train effectively for large language models, because the state space of language is huge and complex.
  - GRPO compares answers within a group, which removes the need for a value model and simplifies training.
- Lower compute requirements:
  - Only the policy model is trained; no additional value model or reward model has to be maintained, which saves compute and time.
- Suited to high-dimensional output spaces:
  - The output space of a large language model is very high-dimensional, which makes traditional reinforcement learning algorithms hard to apply directly.
  - GRPO is designed for this and optimizes the policy effectively in a high-dimensional space.

### How GRPO Differs from Traditional Reinforcement Learning Algorithms

- No value model:
  - **Traditional algorithms (such as PPO)** usually rely on a value model to estimate state values, which helps compute the advantage function.
  - GRPO computes relative advantages within the same group and needs no value model.
- How rewards are obtained:
  - Traditional algorithms usually get rewards directly from the environment, or train a reward model to evaluate outputs.
  - GRPO uses rule-based rewards that evaluate the correctness and format of the answers directly, which avoids training a reward model.
- How the advantage is computed:
  - Traditional algorithms compute the advantage with a value function (for example, advantage = return of the action - state value).
  - GRPO uses the relative advantage (advantage = reward of the answer - average reward of the group).

### GRPO in Large Language Model Training

- Better reasoning:
  - GRPO encourages the model to produce answers that are more correct and better meet the requirements, which improves its reasoning and problem-solving abilities.
- Self-improvement:
  - Through comparison, the model learns which answers are better and adjusts its policy on its own.
- Simpler training pipeline:
  - It avoids the complexity of training a value model and a reward model, which makes reinforcement learning for large language models more efficient.

### Example: GRPO in Practice

1. The model generates candidate answers:
   - For a math problem, the model generates 5 different step-by-step solutions.
2. Evaluate and assign rewards:
   - Check whether each solution's calculation is correct and whether its format meets the requirements.
   - Give a reward score, for example 1 point for a correct answer and 0 points for a wrong one.
3. Compute the relative advantage:
   - Compute the group's average reward (for example, if 3 of the 5 answers are correct, the average reward is 0.6).
   - Compute each answer's advantage (advantage = reward of the answer - 0.6).
4. Update the policy model:
   - Increase the probability of generating answers with a positive advantage.
   - Decrease the probability of generating answers with a negative advantage.

### Summary


GRPO (Group Relative Policy Optimization) is a reinforcement learning method designed specifically for large language models. It optimizes the policy model directly by computing relative advantages within a group of candidate answers. Its main features are:

- It needs no value model and no reward model, which simplifies training.

- It uses rule-based rewards to evaluate answer quality automatically.

- It suits language models with high-dimensional, complex outputs and improves model performance effectively.

  With GRPO, reinforcement learning can be applied more effectively when training large language models, improving their reasoning ability and the quality of their answers.



## Reinforcement Learning Steps of DeepSeek-R1

### Combining a Cold Start with Multi-Stage Training

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/13.png)

### Stage 1: Cold Start

#### Training tasks

- Tasks involved: reasoning tasks only
- Non-reasoning tasks: not involved in this stage

#### Training method

- Supervised Fine-Tuning (SFT)

#### Data selection

- Only reasoning-task data is used:
  - Several thousand high-quality Chain-of-Thought (CoT) samples were collected, with detailed reasoning processes and answers.
- No non-reasoning data is used:
  - Data for non-reasoning tasks such as writing, question answering and translation is not introduced in this stage.

#### Training objectives

 

- Improve the model's initial reasoning ability and answer format:
  - Through supervised fine-tuning on reasoning tasks, the model learns how to reason and how to produce answers in the required format.
- Solve the cold-start problem of reinforcement learning:
  - Provide a good initial state for the reinforcement learning that follows.

#### Training implementation

 

- Train only on reasoning-task data:
  - During training, the model sees only the questions and answers of reasoning tasks and no non-reasoning data.
- Supervised fine-tuning of the policy model:
  - The policy model is fine-tuned on the reasoning-task data.

### Stage 2: Reasoning-Oriented Reinforcement Learning

#### Training tasks

- Tasks involved: reasoning tasks only
- Non-reasoning tasks: not involved in this stage

#### Training method

- Reinforcement learning algorithm: GRPO (Group Relative Policy Optimization)

#### Data selection

- Only reasoning-task data is used:
  - Tasks with clear reference answers, such as math, programming and logical reasoning.
- No non-reasoning data is used:
  - Non-reasoning data is still not introduced in this stage.

#### Training objectives

- Strengthen the model's reasoning ability:
  - Improve the model's accuracy and capability on reasoning tasks.

#### Training implementation

- Reinforcement learning only on reasoning tasks:
  - During training, the model handles only reasoning-task questions and no non-reasoning ones.
  - A rule-based reward system evaluates the correctness and format of the model's answers.
  - Reward design:
  - Training data:

### Stage 3: Rejection Sampling and Another Round of Supervised Fine-Tuning

#### Training tasks

- Tasks involved: reasoning tasks and non-reasoning tasks

#### Training method

- Supervised Fine-Tuning (SFT)

#### Data selection

- Reasoning-task data:
  - Source: high-quality reasoning data collected with Rejection Sampling from the model produced by the reinforcement learning in Stage 2.
  - Purpose: further enrich the reasoning data and raise its quality.
- Non-reasoning data:
  - Newly introduced: this stage starts to bring in data for non-reasoning tasks such as writing, question answering, translation and self-cognition.
  - Source: human-written data, existing public datasets, or data generated by existing models.

#### Training objectives

- Reasoning tasks:
  - Keep improving the model's reasoning ability.
- Non-reasoning tasks:
  - Extend the model's abilities to non-reasoning tasks so that it handles them effectively.

#### Training implementation

- Data mixing:
  - Reasoning and non-reasoning data are mixed into a new training dataset.
- Supervised fine-tuning of the policy model:
  - The policy model is fine-tuned again on the mixed data.

#### Task separation

- Through data labels or task identifiers:
  - The training data may use different tags or templates to distinguish reasoning tasks from non-reasoning tasks.
- Separate training batches:
  - Reasoning and non-reasoning data can also be split into different batches and trained separately.

### Stage 4: Reinforcement Learning for All Scenarios

#### Training tasks

- Tasks involved: reasoning tasks and non-reasoning tasks

#### Training method

- Reinforcement learning algorithm: GRPO (Group Relative Policy Optimization)
- Reward Model: for non-reasoning tasks

#### Data selection

- Reasoning-task data:
  - Reasoning data continues to be used, to keep the model's high performance on reasoning tasks.
- Non-reasoning data:
  - Non-reasoning data generated by the model fine-tuned in Stage 3, or existing datasets used directly.

#### Training objectives

- Reasoning tasks:
  - Maintain and further improve the model's reasoning ability.
- Non-reasoning tasks:
  - Align with human preferences and improve the model's helpfulness and safety on non-reasoning tasks.

#### Training implementation

- Reinforcement learning for reasoning tasks:
  - This reinforcement learning runs only on reasoning-task data.
  - The rule-based reward system continues to evaluate the accuracy and format of the answers.
  - Reward design:
  - Training process:
- Reinforcement learning for non-reasoning tasks:
  - A reward model evaluates the output on non-reasoning tasks and guides the updates of the policy model.
  - Helpfulness evaluation: how much the model's output helps the user.
  - Safety evaluation: ensures that the model's output contains no harmful or inappropriate content.
  - Introducing a Reward Model:
  - Training process:

#### Task separation

- Different reward designs:
  - Reasoning tasks: rule-based rewards, no reward model needed.
  - Non-reasoning tasks: a reward model is introduced to capture human preferences.
- Separating the training data:
  - During training, the data is separated and processed by task type.

### Summary: How the Tasks Are Trained Separately

#### Separation at the data level

- Different types of training data are introduced in different stages.
- The choice of dataset controls which type of task the model sees in a given stage.

#### Setting the training objectives

- Each stage has a clear training objective, such as improving reasoning ability or extending the model to non-reasoning tasks.
- The training objectives set the direction of training.

#### Separating the reward mechanisms

- Reasoning tasks:
  - Rule-based rewards evaluate the correctness and format of the answers.
  - No reward model is used, because reasoning tasks have clear evaluation criteria.
- Non-reasoning tasks:
  - A reward model is introduced to evaluate the helpfulness and safety of the outputs.
  - It captures human preferences, because the evaluation criteria for non-reasoning tasks are subjective and hard to express as rules.

#### Adjusting the training method

- Combining supervised fine-tuning with reinforcement learning:
  - Supervised fine-tuning:
  - Once the model has a certain level of ability, it is optimized further with reinforcement learning.
  - Reinforcement learning:
  - When a new task is introduced, supervised fine-tuning first teaches the model the basic patterns.

#### A single model structure

- The same policy model is used throughout and is trained in each stage according to the needs of the tasks.
- Different training data and reward mechanisms optimize the model separately for different tasks.



## Several DeepSeek Open-Source Projects

https://github.com/deepseek-ai/open-infra-index/tree/main

### **1. FlashMLA**

FlashMLA is an MLA decoding kernel optimized for Hopper GPUs, with optimized performance for variable-length sequences. It supports BF16 precision and comes with a paged KV cache with a block size of 64. It reportedly reaches a memory bandwidth of 3000 GB/s on the H800 GPU (the GPU DeepSeek used to train V3 and R1) and hits the compute bound at 580 TFLOPS. vLLM is already implementing the technique.

Next, I briefly compare FlashAttention, paged attention and FlashMLA.

To grasp the "essential" differences among the three, look at three core questions: why each one appeared, which problem it solves and how it solves it. That makes the differences much easier to see:

1. FlashAttention:
   • Why it appeared: when a large model computes attention, it has to compute a huge attention matrix (Q×K dimensions). The computation is heavy, and all intermediate results have to be stored, which takes a lot of GPU memory.
   • Problem it solves: with a "chunked" or "streaming" algorithm design, it does not keep the entire attention matrix in GPU memory at once; it reads, computes and writes back chunk by chunk.
   • Essence: an "operator-level" algorithm optimization, i.e., reducing unnecessary GPU memory reads and writes during the math. It can be used in both training and inference and markedly lowers memory use while speeding up computation.

2) Paged Attention / Paged KV Cache:
   • Why it appeared: during inference, a Key/Value (K/V) cache has to be stored for auto-regressive decoding. In many scenarios several sequences (different requests) run concurrently and may have different lengths. One large contiguous cache makes management, reads and writes cumbersome, and tends to waste GPU memory or cause frequent copies.
   • Problem it solves: it "pages" the K/V cache (much like memory paging in an operating system), so K/V access for every sequence becomes more flexible: a sequence that needs more gets more, one that needs less takes less, which reduces the waste of large contiguous blocks and makes scheduling easier.
   • Essence: the core is a "cache management strategy". It does not change the math of attention itself; it splits the K/V data the attention layer needs into pages so that the system reads and writes more efficiently. It is often used together with operators such as FlashAttention; the two do not conflict and in fact speed things up together.

3) FlashMLA:
   • Why it appeared: DeepSeek wanted to squeeze every bit of potential out of Hopper GPUs (such as the H800), with deep optimization in particular for decoder attention in the inference phase (i.e., "multi-head attention decoding"). FlashAttention is already fast, but its generality gives up some room for "hardware-specific optimization".
   • Problem it solves: on one hand it makes full use of Hopper features (such as the new Tensor Cores, BF16 performance and bandwidth allocation); on the other it uses dedicated kernel code for variable sequence lengths and the paged KV cache, to reach higher bandwidth utilization and compute efficiency.
   • Essence: a "hardware + operator" double customization. It inherits the idea of FlashAttention (reducing memory redundancy) and adds extreme performance tuning for the hardware details of Hopper GPUs. The result is bandwidth of up to 3000 GB/s and compute of 580 TFLOPS, which is remarkable performance.
4) Summary:
   • FlashAttention: in essence, "chunked computation that lowers the memory overhead and the amount of reads and writes in attention"; it applies to both training and inference.
   • Paged Attention: in essence, "paged K/V cache management for multiple sequences or variable-length requests"; an optimization at the cache management level.
   • FlashMLA: in essence, "an extremely optimized decoder attention kernel built close to specific hardware (Hopper GPUs)"; it uses both the chunking idea and paged management to maximize inference speed and compute utilization.

Each has its own job: one focuses on the operator algorithm itself (FlashAttention), one on cache management (Paged Attention), and the third digs deeper into the potential of the hardware (FlashMLA). These are the pain points each one fundamentally solves, and this is how they work together.

### Multi-Head Latent Attention from a Mathematical Perspective

### **1. Starting with Tensors**

In AI we often hear the term Tensor. If I say a matrix is a special form of tensor, everyone gets it right away.

**Scalars, vectors and matrices are all special cases of tensors:**

- Scalar: a zero-dimensional tensor.

  Vector: a one-dimensional tensor.

  Matrix: a two-dimensional tensor.

  

- In deep learning frameworks (such as TensorFlow and PyTorch): **all data and parameters are wrapped as tensors, whatever their number of dimensions.



So why does AI use multi-dimensional tensors?

**There are three main reasons:**

- Data complexity: real-world data such as images, audio, text and video often has many features and dimensions and needs high-dimensional tensors to represent it.
- Batch processing: to compute more efficiently, a model usually processes several samples at once (a "batch"), which adds a dimension to the tensor.
- Model structure: the layers of a neural network may involve several dimensions such as time steps, channels and features, which increases the number of tensor dimensions.

**Common examples of tensor dimensions**

 
**Tensors in image processing**

- Grayscale image: shape ((height, width)), a two-dimensional tensor.
- Color image: shape ((height, width, channels)), where the number of channels is usually 3 (red, green, blue); a three-dimensional tensor.
- A batch of color images: shape ((batch size, height, width, channels)), a four-dimensional tensor.

**Tensors in natural language processing (NLP)**

- Word-embedding representation of a single sentence: **shape ((sequence length, embedding dimension)), a two-dimensional tensor.
- A batch of sentences: shape ((batch size, sequence length, embedding dimension)), a three-dimensional tensor.

**Time-series or video data**

- Video data: shape ((frames, height, width, channels)), a four-dimensional tensor.
- A batch of video data: shape ((batch size, frames, height, width, channels)), a five-dimensional tensor.

 

**When a Transformer model processes text**

- Input embeddings: shape ((batch size, sequence length, embedding dimension)), a three-dimensional tensor.
- Attention weights: computing the attention scores produces a four-dimensional tensor of shape ((batch size, number of attention heads, sequence length, sequence length)).
- Output: after several attention layers and feed-forward networks, the tensor keeps its three-dimensional structure.



### **2. Reducing the Dimensions of the Attention Weight Tensors**

**The attention mechanism, especially in Transformer models, mainly involves the following three weight matrices:**

- Query Weight Matrix: usually written as ( W_Q )
- Key Weight Matrix: usually written as ( W_K )
- Value Weight Matrix: usually written as ( W_V )



In Multi-Head Latent Attention (MLA), the dimensionality reduction targets mainly the key weight matrix ( W_K ) and the value weight matrix ( W_V ). MLA jointly compresses keys and values** and maps them into a low-dimensional latent space, which reduces the model's parameter count and computational complexity.

Let's look at roughly how the reduction works:

**Assumed parameters and input:**

For ease of demonstration, we assume some simple parameter values:

- **Batch size (batch_size)**: 1

- **Sequence length (seq_len)**: 2

- **Input/output dimension (d_model)**: 4

  **Model parameters:**

- **Low-rank dimension of the query (q_lora_rank)**: 2

- **Low-rank dimension of the key/value (kv_lora_rank)**: 2

- **Number of attention heads (num_heads)**: 1

- **Dimension without positional encoding (qk_nope_head_dim)**: 1

- **Dimension with positional encoding (qk_rope_head_dim)**: 1

- **Query head dimension (q_head_dim)**: qk_nope_head_dim + qk_rope_head_dim = 2

- **Value head dimension (v_head_dim)**: 2

  **Step 1: Reduce the dimension of the query (Q)**

  **Input matrix x:**

  Shape (batch_size, seq_len, d_model) = (1, 2, 4)

```
x = [  
      [  
        [x11, x12, x13, x14],  
        [x21, x22, x23, x24]  
      ]  
    ]
```

 
**Dimensionality reduction:**

The linear layer `self.q_a_proj` maps the input from the high dimension d_model=4 to the low-rank dimension q_lora_rank=2.

**Weight matrix W_q_a:**

Shape (d_model, q_lora_rank) = (4, 2)

```
W_q_a = [  
          [w_q_a11, w_q_a12],  
          [w_q_a21, w_q_a22],  
          [w_q_a31, w_q_a32],  
          [w_q_a41, w_q_a42]  
        ]
```

 
**Compute the reduced matrix q_a:**

```
q_a = x × W_q_a
```

 
For each sequence position, the computation is:

- For position 0:

  ```
  q_a0_1 = x11 * w_q_a11 + x12 * w_q_a21 + x13 * w_q_a31 + x14 * w_q_a41  
  q_a0_2 = x11 * w_q_a12 + x12 * w_q_a22 + x13 * w_q_a32 + x14 * w_q_a42
  ```

 

- For position 1:

  ```
  q_a1_1 = x21 * w_q_a11 + x22 * w_q_a21 + x23 * w_q_a31 + x24 * w_q_a41  
  q_a1_2 = x21 * w_q_a12 + x22 * w_q_a22 + x23 * w_q_a32 + x24 * w_q_a42
  ```

 
**Reduced matrix q_a:**

Shape (batch_size, seq_len, q_lora_rank) = (1, 2, 2)

```
q_a = [  
        [  
          [q_a0_1, q_a0_2],  
          [q_a1_1, q_a1_2]  
        ]  
      ]
```

 
**Step 2: Apply layer normalization to the reduced query**

Layer normalization (RMSNorm) is applied; the shape stays the same.

```
q_a_norm = LayerNorm(q_a)
```

 
**Step 3: Project the query (Q) back up**

**Up-projection:**

The linear layer `self.q_b_proj` maps q_a_norm from the low-rank dimension q_lora_rank=2 back to the high dimension num_heads * q_head_dim = 1 * 2 = 2.

**Weight matrix W_q_b:**

Shape (q_lora_rank, num_heads * q_head_dim) = (2, 2)

```
W_q_b = [  
          [w_q_b11, w_q_b12],  
          [w_q_b21, w_q_b22]  
        ]
```

 
**Compute the up-projected matrix q:**

```
q = q_a_norm × W_q_b
```

 
Computation:

- For position 0:

  ```
  q0_1 = q_a0_1_norm * w_q_b11 + q_a0_2_norm * w_q_b21  
  q0_2 = q_a0_1_norm * w_q_b12 + q_a0_2_norm * w_q_b22
  ```

 

- For position 1:

  ```
  q1_1 = q_a1_1_norm * w_q_b11 + q_a1_2_norm * w_q_b21  
  q1_2 = q_a1_1_norm * w_q_b12 + q_a1_2_norm * w_q_b22
  ```

 
**Up-projected matrix q:**

Shape (batch_size, seq_len, num_heads * q_head_dim) = (1, 2, 2)

```
q = [  
      [  
        [q0_1, q0_2],  
        [q1_1, q1_2]  
      ]  
    ]
```

 
**Step 4: Reshape the query and split it into the positional-encoding and non-positional-encoding parts**

**Reshape:**

```
q = q.view(batch_size, seq_len, num_heads, q_head_dim).transpose(1, 2)
```

 
The shape becomes (batch_size, num_heads, seq_len, q_head_dim) = (1, 1, 2, 2)

```
q = [  
      [  
        [ [q0_1, q0_2], [q1_1, q1_2] ]  
      ]  
    ]
```

 

### **3. Advantages of MLA over Other Attention Mechanisms**

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/15.png))

#### **1. Multi-Head Attention (MHA)**

 
**Basic concept:**

- MHA is the attention mechanism widely used in Transformer models.

- It uses several parallel attention heads to capture the relationships between different positions in a sequence.

  **Pros:**

- Captures rich feature representations and improves the model's expressiveness.

- Performs well on complex sequence tasks.

  **Cons:**

- In the inference phase, all Keys and Values have to be cached (the KV cache); as the sequence length and model dimension grow, this takes a lot of GPU memory.

- The size of the KV cache can become a performance bottleneck and limits the maximum sequence length and batch size that can be handled.



#### **2. Multi-Query Attention (MQA)**

 
**Basic concept:**

- MQA shares the Key and Value across all attention heads: all heads use the same Key and Value, while the Queries stay independent.

- It aims to reduce the size of the KV cache and speed up inference.

  **Pros:**

- Greatly reduces the size of the KV cache and lowers GPU memory use.

- Makes the decoder more efficient in the inference phase.

  **Cons:**

- May degrade model performance, especially in large models.

- Training may become unstable.

#### **3. Grouped-Query Attention (GQA)**

 
**Basic concept:**

- GQA is a compromise between MHA and MQA.

- It splits the attention heads into several subgroups, and each subgroup shares one set of Key and Value.

  **Pros:**

- Reduces the size of the KV cache while performing better than MQA.

- Offers a balance between performance and efficiency.

  **Cons:**

- Still requires a trade-off between performance and memory use.

- With few groups, performance may fall short of MHA.

#### **4. Multi-Head Latent Attention (MLA)**

 
**Basic concept:**

- MLA applies low-rank joint compression to the Key and Value and embeds them in a latent low-dimensional space.

- In the inference phase, only this low-dimensional latent vector has to be cached, which greatly reduces the size of the KV cache.

  **Pros:**

- Significantly reduces the size of the KV cache and improves inference efficiency.

- Lowers memory use while matching or even exceeding the performance of MHA.

- Solves the performance degradation that MQA and GQA can cause.

  **Cons:**

- More complex to implement; it needs careful matrix operations and optimization.

- Techniques such as decoupled Rotary Position Embedding (RoPE) are needed to keep positional information in the low-rank space.



#### **Summary and Comparison**

- **Performance:**
  - **MHA** performs well but needs the largest KV cache.
  - **MQA** cuts the KV cache drastically, but performance may drop.
  - **GQA** strikes a balance between performance and memory use.
  - **MLA** reduces the KV cache while performing slightly better than MHA.
- **Memory use:**
  - **MHA** > **GQA** > **MQA** ≈ **MLA**
- **Implementation complexity:**
  - **MHA** and **MQA** are fairly simple.
  - **GQA** is a little more complex, because the attention heads must be grouped.
  - **MLA** is the most complex to implement; it needs low-rank compression and a special positional encoding.


### **2. DeepEP**

The DeepSeek R1 architecture uses DeepSeekMoE. This communication library is designed for training and inference of MoE models; it optimizes intra-node and inter-node communication and supports NVLink and RDMA. It includes high-throughput kernels for training and inference prefilling, low-latency kernels for inference decoding, and native FP8 dispatch support. Flexible GPU resource control lets computation and communication run in parallel.

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/7.png)

1. What are DeepSeekMoE and DeepEP?
   • DeepSeekMoE:

- "MoE" is short for "Mixture of Experts". Such a model assigns specific tokens (pieces of the input) to different "experts" for processing, which lets a large model handle higher-dimensional or more specialized features with the same compute.
- DeepSeekMoE refers to the MoE scheme and communication mechanism of the DeepSeek R1 architecture as a whole.

• DeepEP:

- A communication library designed specifically for MoE (expert parallelism). Its core goal is efficient all-to-all communication across many GPUs and nodes: dispatching tokens to their experts and combining the results back.
- It supports NVLink (communication between GPUs in the same machine) and RDMA (communication across machines), and can be used in both training and inference (especially the prefilling phase and the actual decoding phase of inference).

2) Why is it designed this way?
   • One of the biggest pain points of MoE training and inference is the large amount of all-to-all communication:

- During training, each token must find its expert, and after each expert has processed its tokens the results are combined back. This involves a lot of data exchange between GPUs and between nodes.
- Inference is similar, and the communication load is heavy especially when many tokens and many experts are active at the same time.
  • DeepEP combines hardware acceleration, communication optimization and parallel scheduling to cut communication time as much as possible and raise throughput or lower latency.
- It also supports low precision such as FP8 and BF16 to speed up data transfer and computation.

3) Where does this show?
   • High-throughput mode:

- For training and the inference prefilling phase, DeepEP provides "normal kernels" that make maximum use of bandwidth, for example with NVLink (up to about 160 GB/s) and InfiniBand RDMA (around 50 GB/s), so data flies between GPUs and nodes.
- These kernels also handle FP8 dispatch and BF16 combine automatically and keep throughput very high for large token batches (for example 4096 or more at a time).

• Low-latency mode:

- In the inference decoding phase, DeepEP uses a "pure RDMA + minimal kernel" approach that occupies fewer extra SMs and keeps decoding latency as short as possible.
- For example, with a batch size of 128 or 256, it can dispatch tokens to remote experts and combine the results back with latency on the order of a hundred microseconds.

• FP8 support:

- FP8 makes data smaller and computation faster, but places higher demands on communication and operator implementation. DeepEP's native FP8 dispatch shows that it has put real work into both peak performance and memory savings.

• Flexible GPU resource control:

- In "high-throughput" mode, DeepEP lets you specify manually how many SMs are dedicated to the communication kernels.
- This allows "compute while transferring": communication does not block computation, and computation does not crowd out communication resources. Efficiency is higher.

4) How does it differ from traditional approaches or other general-purpose communication libraries?
   • The difference is that it is "tailor-made for MoE":

1. Conventional distributed communication libraries (such as NCCL) are not very efficient at all-to-all, because they are mostly deeply optimized for operations such as All-Reduce and Broadcast.
2. DeepEP focuses on All-to-All and further splits it into two modes, large-batch training (high throughput) and small-batch inference (low latency), each tuned for its own scenario.
3. Built-in support for FP8, BF16, NVLink and RDMA; together these make the library easier to use in an MoE environment.

5) Summary: what benefits does it bring?
   • For large-scale MoE models:

- Faster training: communication packing and bandwidth utilization are better when large numbers of tokens are scheduled to experts.
- Lower inference latency: communication stays relatively stable and fast even for small-batch decoding.
  • For operations and deployment:
- Hardware resources can be allocated flexibly, for example how many SMs are dedicated to communication without disturbing computation; across multiple nodes it can use RDMA for high-speed cross-machine networking, or InfiniBand virtual lanes (VL) for traffic isolation.
  • For future extension:
- DeepEP also provides an auto-tuning mechanism and depends on DeepSeek's own modified NVSHMEM, so more optimizations for the execution environment and network conditions are possible later.
  In one sentence:
  The DeepSeekMoE / DeepEP communication library in DeepSeek R1 is "a tool built specifically for the training and inference of MoE models that optimizes large-scale all-to-all communication between GPUs and across nodes". It delivers very high bandwidth with large batches, keeps latency as low as possible for small-batch inference, and makes full use of hardware features such as NVLink and RDMA to maximize performance.



------

### **4. DeepGEMM**

DeepGEMM is an FP8 GEMM library for dense and MoE GEMM operations that supports V3/R1 training and inference. It reaches 1350+ FP8 TFLOPS on Hopper GPUs while staying lightweight, with no heavy dependencies. The library is fully Just-In-Time compiled; its core logic is only about 300 lines of code, yet it beats expert-tuned kernels at most matrix sizes. It supports a dense layout and two MoE layouts, which gives flexibility for different workloads.

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/8.png)

1. What is DeepGEMM?
   • DeepGEMM is a lightweight library dedicated to matrix multiplication (GEMM) in FP8 precision.
   • Compared with traditional general-purpose GEMM libraries (such as cuBLAS or kernels built on CUTLASS), it reaches 1350+ FP8 TFLOPS on Hopper GPUs, which is very high performance.
   • Its source structure is simple: the key kernel logic is only about 300 lines, and it uses "Just-In-Time" compilation to generate optimal code, which avoids heavy compilation and dependencies.

2) Why is DeepGEMM needed?
   • FP8 precision, popular recently, further reduces tensor storage and speeds up computation, which is very useful for large models and especially for MoE (Mixture of Experts) scenarios. But conventional GEMM kernels support FP8 poorly or need complex modifications.
   • DeepSeek V3/R1 involves not only large dense matrices but also grouped matrix multiplications for expert parallelism (MoE), and many libraries are not necessarily deeply optimized for these shapes.
   • DeepGEMM is highly customized for the matrix sizes common in MoE, inference and training (such as the M, N, K dimensions and the number of groups) and gets high performance in the simplest way.

3) What are its highlights?

1. Supports dense and MoE GEMM: it handles traditional global dense matrices as well as grouped, masked MoE scenarios (for example, different experts receiving different tokens).
2. Fully based on JIT compilation:
   • There is no need to precompile every possible shape at install time;
   • At runtime it generates and compiles kernels automatically from the actual M, N, K, block sizes and other parameters, and fully unrolls the MMA (Matrix Multiply-Accumulate) pipeline for better performance.
3. Lightweight:
   • Little code and simple logic, so it is easy to maintain;
   • It borrows some concepts from CUTLASS and CuTe but does not depend heavily on their templates or large abstractions.
4. Designed for Hopper:
   • Makes full use of Hopper's TMA (Tensor Memory Accelerator), with techniques such as TMA load/store, multicast and prefetch to maximize data transfer efficiency;
   • Uses CUDA Cores for "two-level accumulation" (promotion) to make up for the insufficient precision of FP8 accumulation inside the Tensor Cores.
5. Flexibility:
   • Supports different MoE layouts (a "contiguous layout" and a "masked layout"), covering both the training phase (large token batches) and the inference decoding phase (small batches of variable-length tokens);
   • No heavy manual tuning is needed; the library comes with a strategy that selects the best configuration automatically.

4) How does it perform in practice?
   • The official tests cover many matrix sizes common in DeepSeek scenarios (such as 4096×7168 and 128×2112×7168).
   • In most cases DeepGEMM is faster than the "internal expert-tuned version based on CUTLASS", with speedups ranging from 1.1x ~ 2.7x, and some shapes even run twice as fast.
   • In typical grouped MoE scenarios it also sustains 1000+ TFLOPS of FP8 compute.

5) Use cases
   • Dense GNN/Transformer/BERT models and the like that need efficient FP8 matrix multiplication in training or inference;
   • In MoE models, especially in large-batch training, prefilling (the up-front computation of inference) and small-batch decoding, DeepGEMM can be called for grouped or masked GEMM;
   • Together with a communication library such as DeepEP: after the upper layer completes dispatch and combine, DeepGEMM performs the FP8 multiplications inside the experts and speeds up the end-to-end flow.

6) Summary: why is it worth attention?
   • DeepGEMM targets FP8 and MoE and resolves the dilemma between "high-performance matrix computation" and "simple, flexible code".
   • With JIT compilation plus Hopper TMA optimization, it delivers better-than-expert-tuned performance from a small amount of code.
   • Developers can call its Python interface directly or integrate it into larger distributed training or inference pipelines and enjoy the benefits of FP8 with ease.

In one sentence: DeepGEMM is a minimal FP8 GEMM library with explosive performance; it handles conventional scenarios and adapts flexibly to the grouping needs of MoE, fully unleashing the compute of Hopper GPUs.




### **5. DualPipe and EPLB**

In expert parallelism (EP), different experts are assigned to different GPUs, which can unbalance the workload. DeepSeek-V3 solves this with a "redundant experts" strategy: it duplicates heavily loaded experts and places them heuristically to achieve balance. Group-Limited Expert Routing further reduces inter-node traffic by placing experts of the same group on the same node whenever possible. The open-source `eplb.py` algorithm computes a balanced replication and placement of experts. They also introduced DualPipe, a bidirectional pipeline-parallel algorithm that fully overlaps the forward and backward computation-communication phases while reducing pipeline bubbles.

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/9.png)

1. Background: why does Expert Parallelism need "load balancing"?
   • When an MoE (Mixture of Experts) model uses Expert Parallelism (EP), each "expert" is assigned to a different GPU and processes different tokens.
   • The problem is that experts may have different workloads (some are very busy, others idle), which unbalances the load across GPUs and drags down overall training or inference throughput.
   • As deep learning systems grow, this imbalance becomes more pronounced and hurts model efficiency.
   
2. EPLB: how does it solve expert load imbalance?
   • The redundant experts strategy

- When DeepSeek-V3 encounters an "overheated" expert, it simply makes several copies of it so that more GPUs share that expert's work and spread the pressure.
  • Group-limited expert routing (group-limited gating)

- Experts of the same expert group are preferably placed on the same node, which reduces data transfer between nodes;

- This relieves the pressure on network bandwidth and makes training and inference run more smoothly.
  • The open-source EPLB algorithm (eplb.py)

- Based on each expert's "estimated load", it computes how to replicate the experts and how to place them on nodes and GPUs;

- Its core goal is to keep the load of every GPU as "balanced" as possible, which raises hardware utilization and lowers network communication overhead.
  • Two policies: hierarchical and global

- Hierarchical policy: for cases where "the number of expert groups is divisible by the number of nodes"; it first balances groups across nodes, then replicates and places experts within each node;

- Global policy: for looser cases; it ignores the notion of groups, replicates and places experts globally, and then assigns them to GPUs.


1. DualPipe: why a "bidirectional pipeline" for forward and backward?
   • Traditional pipeline parallelism

- Usually splits the network into stages and runs the forward pass first and then the backward pass, or pipelines them to some extent across several micro-batches.

- Drawback: when switching between forward and backward, "pipeline bubbles" can appear, i.e., resources sit idle and are not fully used.
  • The idea behind DualPipe

- Overlap the forward and backward computation-communication phases as much as possible, so that a GPU can start backward communication while it does forward computation, or communicate for the forward pass while the other end is doing backward computation, and so on.

- The "forward pipeline" and the "backward pipeline" then interleave on the timeline, which cuts waiting time and reduces pipeline bubbles.
  • Benefits

- Higher overall throughput: fewer bubbles (idle time) mean more compute is put to use;

- Reasonable memory pressure: compared with traditional pipelining or the 1F1B schedule, DualPipe's stage partitioning and scheduling keep the peak memory used by activations and parameters under control.

- Especially useful for large-scale distributed training, where network bandwidth and compute are usually both "tight"; DualPipe lets network transfer and computation overlap and shortens the total time.


1. How is it used in practice?
   • Deploying EPLB:

- First obtain each expert's load from historical runtime statistics or manual estimates;
- Pass the load information to eplb.py (or your own wrapper interface), and it outputs a plan for expert replication and placement;
- In the DeepSeek-V3 framework, this result is used to initialize the expert-parallel part of the model.
  • Deploying DualPipe:
- When running pipeline parallelism, use the DualPipe scheduling policy to arrange the order of forward and backward computation and communication;
- An interface such as overlapped_forward_backward has to be implemented in the code (see the official example.py) to plug in the DualPipe schedule.

5) Overall benefits
   • Better overall training or inference efficiency:

- EPLB balances the load so that each GPU "does its own share", with no more waste where "one GPU is very busy while the others sit idle";

- DualPipe pipelines forward and backward to the extreme, reducing waiting and squeezing out bubbles.
  • Higher resource utilization:

- GPU compute and network bandwidth are allocated and scheduled just right.
  • Scalability:

- Across multiple nodes, the combination of group-limited routing + DualPipe + EPLB also delivers the full power of large-scale horizontal scaling.
  In one sentence:
  EPLB + DualPipe is DeepSeek-V3's "two-pronged" optimization at the level of Expert Parallelism and pipeline parallelism: one focuses on solving "expert load imbalance", the other on "overlapping the forward and backward pipelines as much as possible", and together they improve the overall efficiency of model training and inference.



### **6. Fire-Flyer File System (3FS)**

The Fire-Flyer File System is a high-performance distributed file system designed for AI workloads. It uses SSDs and RDMA networks to provide shared storage and simplify the development of distributed applications. It supports data preparation, random-access data loaders, high-throughput checkpointing, and the KV cache for inference.

![Image](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/10.png)

1. What is the Fire-Flyer File System (3FS)?
   • 3FS is a high-performance distributed file system for AI workloads.
   • Built around SSD + RDMA, it provides a shared storage layer that lets every compute node read and write massive amounts of data easily;
   • Compared with common distributed storage, 3FS is optimized specifically for large-scale training and inference, for example concurrent reads and writes from many nodes, large-scale random access and huge numbers of checkpoints.
   
2. What are its highlights?
   
1. Disaggregated architecture

   - Combines many SSDs into a large, high-throughput storage pool and pairs it with high-speed NICs (such as InfiniBand), so compute nodes are not limited to local storage and can get the high bandwidth of remote SSDs.
   - The application layer does not need to care much about "which node the data is actually on", which reduces storage hotspots and the difference between local and remote access.

2. Strong consistency (CRAQ)

   - Achieves strong consistency through "Chain Replication with Apportioned Queries", which ensures there are no problems such as "reading dirty data";
   - For distributed applications, this simplifies much of the logic for concurrent reads and writes.

3. Standard file interface

   - Users can manage large-scale data just like a local folder, with no new API to learn;
   - Underneath, a transactional KV store (such as FoundationDB) tracks the metadata, which keeps operations consistent and scalable.

4. Many AI-specific use cases

   - Data Preparation: makes it easy to organize preprocessed data and manage intermediate outputs;

   - Random-access dataloader: supports random sampling of training examples, reduces repeated data movement and supports distributed concurrency;

   - High-throughput checkpointing: model parameters can be saved quickly during large-scale training;

   - KVCache (Key-Value cache) for inference:
     • The KV cache common in inference (for example, storing the decoder's K and V matrices) is very large, and keeping it in DRAM would be expensive;
     • 3FS provides an "SSD + RDMA" KVCache that keeps decent bandwidth and read/write latency for large data volumes at a lower cost.

1. Why is 3FS needed?
   • Large-model training and inference generate enormous read/write demands (training sets, intermediate preprocessing results, model parameters/gradients, and the KVCache needed for inference).
   • An ordinary storage system without high concurrency, or not adapted to the way AI training works, can become a bottleneck.
   • 3FS combines modern hardware such as SSDs and RDMA with improvements to distributed protocols, so that many nodes can read and write massive data efficiently at the same time and the storage bottleneck is kept to a minimum.
   
2. Performance and real-world results
   • 3FS has published large-scale multi-node test data:

- More than 180 storage nodes and hundreds of high-bandwidth NICs, reaching an aggregate throughput of 6.6 TiB/s;

- Benchmarks such as GraySort also showed very impressive data processing speed;

- KVCache read throughput peaks at 40 GiB/s, while background GC (garbage collection) handles deletions at the same time.
  • These figures show that for large-scale training or inference, 3FS can make full use of network bandwidth and SSDs while offering good consistency and ease of use.

1. Community and impact
   • DeepSeek AI's large model R1 reportedly cost only a few million US dollars of compute to train, thanks to their "low-overhead, high-efficiency" software stack, in which 3FS may have played an important part.
   • 3FS also helped them offer very low-priced APIs for inference; and since these libraries and kernels were open-sourced, they have gained thousands or even tens of thousands of stars in the community, which shows their influence.
   In one sentence:
   The Fire-Flyer File System (3FS) is a high-performance distributed file system built for AI training and inference. It uses SSD + RDMA to provide a high-bandwidth, strongly consistent shared storage layer, with built-in support for core AI needs such as data preparation, random-access dataloaders, fast checkpointing and the KVCache. For large-scale distributed training or inference, 3FS significantly simplifies development and raises throughput while keeping usage costs relatively low.


## DeepEP in Detail

**DeepEP = precise bucketing + concurrent multi-path P2P + background DMA**
On H100-NVLink3 + IB-NDR400, a single line

```
recv, hdl, _ = deep_ep.Buffer.dispatch(...)
```

is all it takes to replace a blocking NCCL All-to-All with asynchronous P2P transfers that overlap deeply with computation:
– The main training path is almost no longer limited by NIC throughput
– Per-token latency of auto-regressive inference (batch = 1, ≤2 k ctx) can drop to **0.4 ms**



In other words, DeepEP splits one synchronous **NCCL All-to-All** communication into **multiple GPU-to-GPU DMAs triggered concurrently within the same kernel**:
The Router first sorts the tokens that *must cross GPUs* into **buckets** by destination GPU and **compresses them to FP8** in small packets, then writes them directly in the background over NVLink or RDMA.

- Transferred data volume: 60–70 %

- Pure communication round-trip overhead **< 0.15 ms**

- Complete single-token inference latency drops to **0.38–0.45 ms**
  Communication is almost no longer the MoE bottleneck.

  

1. What is a bucket?

Before Dispatch, the Router first collects "the tokens bound for the same target GPU" into a small temporary bag.
This small bag holding the data for one destination is commonly called a **bucket**.
In other words:
• bucket→G1 = "the batch of tokens about to be sent to GPU-1"
• bucket→G2 = "the batch of tokens about to be sent to GPU-2"
…

The example scenario has 4 GPUs in total (GPU-0 … GPU-3).
Router-0 looks through all of its tokens one by one, finds that the experts they need are spread over 4 GPUs, and therefore creates 4 buckets:

```
bucket→G0  bucket→G1  bucket→G2  bucket→G3
```

The benefit: once in the communication layer (all-to-all / nvshmem_put), the sender only has to hand each bucket as a whole to the matching GPU, and the receiver can take in its own part in one go, which reduces the overhead of unpacking and repacking.



Below is a **purely illustrative** routing result (to explain the concept; the real numbers change with every batch):

| token ID | First expert chosen by the Router | GPU hosting that expert |
| -------- | ------------------------- | -------------- |
| 0        | #12                       | GPU-0 (local)  |
| 1        | #78                       | GPU-1          |
| 2        | #130                      | GPU-1          |
| …        | …                         | …              |

The totals might be:

- **60 tokens** chose experts that are all on the local GPU-0
  → they go into `bucket→G0`; they actually stay local and are never sent, which is why the figure shows "(local 60tok)".
- **20 tokens** need to go to GPU-1
  → they go into `bucket→G1 (20tok)`.
- **15 tokens** need to go to GPU-2
  → they go into `bucket→G2 (15tok)`.
- **5 tokens** need to go to GPU-3
  → they go into `bucket→G3 (5tok)`.

The number of tokens in each bucket depends entirely on the routing scores, so it is perfectly normal for the buckets to differ in size.

**Summary**

The line "bucket→G0 (local 60tok)" in the example simply tells you:
Router-0 decided that 60 tokens go to experts on **this machine**, so they are put into the bucket of its own GPU; the other 40 tokens (20+15+5) must go to other GPUs, so they are split into three small buckets and sent off.

At runtime the number of buckets changes dynamically for every batch and every GPU, but the flow is exactly the same.



Technical terms:

| Abbreviation       | Full name                  | Meaning in this article               |
| ------------------ | -------------------------- | ------------------------------------- |
| MoE                | Mixture-of-Experts         | Large-model architecture with sparse activation |
| Expert             | —                          | Usually a two-layer MLP (FFN)         |
| Dispatch / Combine | —                          | token→Expert / Expert→token communication |
| FP8                | 8-bit float                | E4M3 or E5M2; DeepEP uses it only for transfer over the link |
| NVLink             | NVIDIA GPU interconnect    | ≈ 150 GB/s (Hopper, one direction, theoretical) |
| RDMA               | Remote DMA over InfiniBand | ≈ 35–38 GB/s (400 GbE CX-7, measured) |
| SM                 | Streaming Multiprocessor   | A "core cluster" inside the GPU       |
| QP                 | Queue Pair                 | A "communication channel" in RDMA     |



**DeepSeek's data types**

"FP8 for the forward pass, FP16 for the backward gradients" is a **mixed-precision training strategy** common in several large-model frameworks today (DeepSpeed, Megatron-LM, NVIDIA Transformer Engine and others). Its core purpose is to **compress GPU memory and bandwidth further without sacrificing accuracy**. Below I untangle a few things that are easily confused:

1. What is FP8 used for?
   • The industry currently has two mainstream FP8 formats: `E4M3` and `E5M2` (4 or 5 exponent bits and 3 or 2 mantissa bits respectively).
   • Typical use:
   – **Forward weights and activation tensors** → FP8 storage + FP8 TensorCore compute
   – **Gradient tensors** → still kept in FP16/BF16
   – **Optimizer states** → usually FP32 (Adam m/v) or 8-bit quantized (Adafactor also has a 16-bit scheme)
2. Why not use FP8 in the backward pass?
   • Gradient distributions are sharper and more prone to overflow or loss of precision at very low bit widths.
   • Industry measurements at GPT-3 / GPT-NeoX scale:
   – Forward FP8 + backward FP16 → the convergence curve almost coincides with full FP16/BF16
   – FP8 in both directions → needs complex loss scaling and segmented re-casting to converge, with little benefit
3. Hardware requirements
   • **A100 (Ampere)**: the TensorCores support FP16/BF16/TF32/INT8 but not native FP8; FP8 can only be emulated in software in CUDA, with almost no speedup.
   • **H100 (Hopper)/GH200**: native FP8 TensorCores, peak 4 PFLOPS (FP8, 2:1); that is why most "FP8 forward" cases assume you have an H100.
   • **Other accelerators**: AMD MI300A, for example, supports FP8 (E4M3), but the ecosystem is still catching up. So if you use an **"FP16 accelerator"** (such as the A100), even if your code says FP8, it eventually falls back to the FP16 path, and you get neither the speed nor the memory savings.
4. Differences between DeepSeek, DeepSpeed and Transformer Engine
   • If you mean **DeepSpeed** (Microsoft's open-source framework), its **FP8 training** module is "forward FP8 / backward FP16".
   • **DeepSeek** (not Microsoft; the team that does retrieval and open-source models) currently has no FP8 training code in its public repos; most of it is still FP16/BF16 mixed precision.
   • **NVIDIA Transformer Engine** provides E4M3/E5M2 kernels, implemented in essentially the same way as DeepSpeed FP8.
5. Summary of the mapping
   | Phase | Tensor type | Recommended bit width | Hardware dependency |
   | -------- | -------- | -------- | -------- |
   | Forward | Weights / activations | **FP8** (E4M3/E5M2) | H100/Hopper required |
   | Backward | Gradients | **FP16** or BF16 | A100 and above are all OK |
   | Optimizer | m/v, statistics | FP32 or 8-bit quantized | Independent of the GPU |

If you are using an A100 or another GPU that only supports FP16 and want to try FP8, you will basically get only "academic experiment" value; the real memory, bandwidth and speed gains have to wait until you have Hopper-class hardware.

## DeepSeek V3/R1 Inference Diagrams

First, here is the overall V3/R1 architecture:

``` 
Input Token IDs
      │
      ▼
│                    Embedding Layer                     │
│  • Token Lookup (vocab → 7168)                         │
│  • Rotary Positional Encoding (RoPE)                   │
      │   (hidden size d = 7168)
      ▼
│   Pre-LayerNorm Transformer – “warm-up” layer ①            │
│   Purpose: stabilize features before sparse MoE part       │
│  1. LN-1                                                   │
│  2. Multi-Head Attention   (128 heads)                     │
│  3. Residual Add                                            │
│  4. LN-2                                                   │
│  5. Feed-Forward  Linear → GELU → Linear (dense FFN)       │
│  6. Residual Add                                           │
      │
│   Same structure as Block 1 – “warm-up” layer ②            │
      │
│   Same structure as Block 1 – “warm-up” layer ③            │
      │
│  1. LN-1                                                  │
│  2. Multi-Head Attention  (128 heads)                     │
│  3. Residual Add                                          │
│  4. LN-2                                                  │
│  5. Router / Gate  (Top-8 selection)                      │
│  6. Residual Add                                          │
      │
      ▼
……  MoE Block 5  …  MoE Block 61   (58 identical MoE blocks) ……
      │
      ▼
│                   Final LayerNorm (global)             │
      │
│     LM Head   (7168 → 129 280 logits, weight-tied)     │
      │
Softmax / Sampling  →  next-token prediction
```

**Key notes:**

1. Dense Blocks 1-3 are dense "warm-up layers": full dense transformer blocks that use a complete feed-forward network to stabilize the feature representation before MoE routing.
2. From MoE Block 4 up to layer 61, every layer replaces the dense FFN with a Router and MoE experts (1 shared expert + 256 routed experts) and introduces cross-GPU communication (two cross-GPU transfers: Dispatch / Combine).
3. The final global LayerNorm and LM Head turn the hidden states into the final vocabulary logits. The LM Head usually shares its weights with the initial Embedding layer.

### The Two Phases of Inference and Their Characteristics

Model inference has two phases: the **Prefill phase** and the **Decode phase**:

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/6.png)

#### (1) Prefill phase:

- Processes all input tokens in parallel in one pass and produces a hidden state for each token, for use in the subsequent generation phase or in other tasks.
- Does not need to read the KV-Cache, but creates and stores the KV-Cache for the Decode phase.

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/4.png)

#### (2) Decode phase:

- Generates output tokens one by one auto-regressively; each step takes only one new token as input and uses the KV-Cache from the Prefill phase to speed things up.
- The Self-Attention in every layer uses the existing KV cache to speed up computation and avoid repeated work.

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/5.png)

#### Both Prefill and Decode pass through all 61 layers

In both the Prefill and the Decode phase, data must flow through **all 61 layers** in order:

- **Prefill phase:**
  Processes the whole input prompt sequence in parallel in one pass; all tokens go through all 61 layers as a batch (3 dense layers + 58 MoE layers), a hidden state is produced for each token, and the KV-Cache is created and stored for the Decode phase.

  Characteristics of the Prefill phase:

  - Can make efficient use of GPU parallelism.
  - For each token, **likewise only 8 routed experts + 1 shared expert are activated** (it also goes through the sparse MoE). The only difference is that in the Prefill phase the prompt sequence is usually longer and there are more tokens, so each batch may process more tokens.
  - In this phase, because the sequences processed in parallel are longer, an EP32 / DP32 configuration is used to improve load balancing and throughput (fewer nodes, more redundant experts deployed, 9 routed experts per GPU).

- **Decode phase:**
  Decode is the auto-regressive generation of one token at a time, producing only 1 token per step. But every new token must pass through all 61 layers (including the MoE layers), and each computation reads the KV-Cache stored in the Prefill phase, executing layer by layer in order.

  Characteristics of the Decode phase:

  - Only a few new tokens (usually just 1) are processed at a time, generated step by step in real time. -**Still only 8 routed experts + 1 shared expert are activated** (it also goes through the sparse MoE). But processing one token at a time differs from the large concurrent batch of tokens in the Prefill phase: with few tokens, the throughput requirement is higher, so the experts are deployed more widely and scheduled across more nodes, which is why the EP144 / DP144 configuration is used (more nodes, only 2 routed experts per GPU).

#### Both Prefill and Decode use the MoE architecture

In fact, at the level of the compute architecture, Prefill and Decode are essentially the same:

- Both pass through all 61 layers in order.
- Inside every MoE Block (layers 4 to 61), gate routing selects 8 routed experts + 1 shared expert for sparse activation; the flow is the same whether you process many tokens at once (Prefill) or one token at a time (Decode).
- The only difference is that Prefill feeds in a large number of tokens at once and focuses on efficient "parallel batch processing", while Decode handles a few tokens at a time and focuses on low latency and fast responses (generating new words step by step).

So the architecture design itself:
**does not need different Transformer layer structures for the Prefill and Decode phases**. Efficient inference only requires adjusting the deployment scale (degree of expert redundancy and number of nodes) for each phase.

------

#### "Every layer has Attention Heads" and "the LM Head is only at the end" hold for both phases:

- The **Attention Heads (128 heads)** in each layer are computed in that layer's Attention sub-module in both Prefill and Decode.
- The **LM Head** appears only at the very end of the model. This also holds for both the Prefill and the Decode phase. Prefill produces hidden states and does not need the LM Head; in the Decode phase, after each pass through all layers, the final LM Head projection produces the logits for the next prediction. The "**LM Head**" is **not part of** these **61 layers** of the Transformer structure; it is the "extra projection layer" right after all Transformer layers have finished. So the fact that Prefill does not need the LM Head does not mean that one layer is skipped; it only means that "the final extra projection does not have to be done in Prefill".

------

## Summary

To answer your original question:

> **"How do MoE Blocks 4 to 61 show up in the Prefill and Decode phases?"**

The core conclusion:

- In the **Prefill phase**, the model processes tokens in parallel batches; in each layer the MoE Block activates 8 routed experts + 1 shared expert for every token, then produces and caches the hidden states, accelerated by batch processing.
- In the **Decode phase**, 1 token is generated per step; it likewise passes through all 61 MoE layers and uses the previously cached KV Cache to speed up computation, and likewise activates 8 routed experts and 1 shared expert per layer. But the emphasis is on real-time generation, with more nodes and a more distributed expert deployment to raise throughput and reduce latency.

So the model's structure is not treated differently in Prefill and Decode: the 61-layer Transformer (1–3 Dense, 4–61 MoE) stays the same, and only how each phase is deployed (EP/DP expert deployment, number of GPUs, degree of redundancy, cross-GPU communication pattern) differs.



- In both Prefill and Decode, the same 61-layer Transformer structure is used, with no extra special handling.
- Every Transformer layer contains a Mixture-of-Experts (MoE) module that activates experts sparsely and efficiently, lowering compute cost while improving scalability.





## MoE Architecture and Deployment Strategy of the DeepSeek R1 Model

Each Transformer decoder layer of DeepSeek R1 consists of the following expert structure:

- 256 routed experts + 1 shared expert:
  - Through gate routing, each token actually activates only 8 routed experts plus the fixed 1 shared expert, so 9 experts per token actually take part in the computation.

### High-Concurrency Distributed Deployment

- Prefill phase: EP32 / DP32
  - Deployed on 32 GPUs (4 nodes × 8 GPUs)
  - Redundant deployment of routed experts: each GPU hosts 9 experts, for a total of 288 expert replicas (32 of them redundant)
  - Each GPU also hosts 1 extra replica of the shared expert (data parallel)
- Decode phase: EP144 / DP144
  - Deployed on 144 GPUs (18 nodes × 8 GPUs)
  - Redundant deployment of routed experts: each GPU holds 2 experts, for a total of 288 expert replicas (32 redundant)
  - The shared expert is likewise replicated to every GPU (data parallel)

### Relationship Between Activated Experts and Redundant Experts:

- Based on the gate scores, each token selects the 8 best routed experts across nodes from the expert replicas on all GPUs. This distributed routing makes the most of the compute redundancy and improves load-balancing efficiency and throughput.



Overall logic diagram:

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/3.png)

Note the difference between the two kinds of "head" in the model.

1. The "head" in Multi-Head Attention

• Appears in the **Attention sub-module of every Transformer layer**.
• Example: the self-attention of DeepSeek-V3 has 128 heads; they compute different attention subspaces in parallel, and their outputs are then concatenated.
• Role: helps the model capture the relationships between tokens from multiple angles.
• Part of the "internal structure of a layer"; every layer has them.

2. LM Head (Language-Model Head)

• Appears only **once, at the very end of the whole network**.
• It is essentially a linear projection matrix: `W ∈ ℝ^{d_model × vocab_size}`
– It maps a vector with hidden dimension d=7168 to logits of vocabulary size V=129 280.
• Role: turns the final semantic representation into a probability distribution over "which word comes next".
• It usually shares weights with the Embedding (weight tying), so it naturally sits at the very end.

Quick comparison

| Name           | Location                  | Count           | Main role                       |
| -------------- | ------------------------- | --------------- | ------------------------------- |
| Attention head | Inside the Attention sub-module of each layer | Dozens to over a hundred per layer | Computes multi-view attention |
| LM Head        | After the whole network   | Only 1          | Projects the final hidden vector to vocabulary logits |

Therefore:

• "Every layer has heads" refers to **Attention heads**;
• **The LM Head is needed only at the last layer**, because only then must word probabilities be output.
Moving the LM Head into a middle layer would make no semantic sense and would also break the model's gradient and residual structure.

Remember it in one sentence

> Attention head ≠ LM Head: the former are small parallel channels inside a layer, the latter is the single output projection of the whole network.



The internal implementation of one **MoE Transformer** **Block**:

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Training-Fundamentals/DeepEP/images/1.png)

1. T1 / T2 / T3 / T4 in the figure
   • T1 (Attention) → the self-attention sub-module of this layer
   • T2 (Dispatch) → Router + sending token buckets across GPUs
   • T3 (Expert)  → the selected experts run Linear-GELU-Linear
   • T4 (Combine) → pulling the expert outputs back across GPUs to the original GPU

###### Note:

```
*在 DeepSeek-V3 中*
*• 第 1–3 层是纯 Dense Block，没有 T2/T3/T4。*
*• **从第 4 层开始的 58 个 MoE Block**（4 ~ 61）内部，都可以套用这张 NVIDIA 图的 T1–T4 流水。*
*• 所以这张图“起点”相当于模型进入 **第 4 层** 之后的 任一 MoE 层，并一直重复到第 61 层结束。*
```

DeepEP concentrates all its firepower on **T2 Dispatch** and **T4 Combine**, the two cross-GPU communication stages, and redesigns them at the system level around "less data, faster paths, better overlap"; T1 (Attention) and T3 (expert MLP) are barely changed and benefit only indirectly through stream overlap.

The table below lays out DeepEP's optimizations side by side in three columns:

| T-stage         | Traditional approach (NCCL All-to-All)                       | DeepEP's approach                                            | Gain                                                    |
| --------------- | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------- |
| T1 Attention    | Local dense computation                                      | **Unchanged**, but once communication runs in the background → computation truly runs in parallel with T2/T4 | GPU SM utilization ↑                                    |
| **T2 Dispatch** | • One NCCL all_to_all per layer<br>• A separate AllGather of the header information first<br>• Uniform FP16/BF16 transfer | ① **Precise bucketing**: the Router picks only the "cross-GPU tokens"<br>② **FP8 compression**: link bandwidth usage ↓ 60-70 %<br>③ **Single-kernel multi-stream DMA**: NVLink / RDMA P2P sends issued in parallel within the same kernel<br>④ **Piggy-back header**: the routing header is packed into the first 64 B of the payload, saving one AllGather | • Measured NVLink/RDMA bandwidth saturated<br>• Pure send latency < 0.07 ms |
| T3 Expert MLP   | Local GPU computation, serialized with communication         | **Algorithm unchanged**, but:<br>• Communication kernels run on a low-priority stream → Expert GEMM fully overlaps with T2/T4<br>• Optional SM quota: communication kernels take only 0-24 SMs, the rest are left for GEMM | Expert compute time ≈ as before, but fully hidden by the communication before and after it |
| **T4 Combine**  | Another all_to_all run to collect the outputs                | ① **RDMA / NVLink background direct writes**: the remote HCA doorbell starts the DMA immediately<br>② **Low-lat kernel (decoding)**: a packet is sent per single token, with zero batch aggregation<br>③ **Handle Hook**: GPU memory is actually read only right before the result is needed | • Pure collection latency < 0.08 ms<br>• Single-token P99 latency ↓ 40-60 % |

**What did DeepEP do?**

1. **Reworked the communication path**: All-to-All → multiple **P2P DMAs** (NVLink + RDMA) triggered concurrently inside a synchronous kernel.
2. **Cut the data volume**: only cross-GPU tokens are sent, compressed to **FP8** on the link; the header travels with the packet, saving one AllGather.
3. **Extreme overlap**: communication kernels run on a low-priority CUDA stream and, with the Hook and the SM quota, T2/T4 are completely hidden behind the T1/T3 computation.
4. **Two sets of kernels**:
   • **normal**: large batches in Prefill & training, aggregated sends, maximum bandwidth;
   • **low-latency**: single-token decoding, immediate doorbell, minimum latency.

**The result:**
• T2+T4, which used to account for over 60% of the bottleneck, shrink to < 15 %;
• GPU utilization rises from 35 % to 95 %;
• Training throughput improves by 1.5-1.6×, and single-token decoding latency drops to ~0.4 ms.

**DeepEP turns the two "loudspeaker" communication stages T2 / T4 into narrow, fast "straight-through pipes", so the whole T1→T4 pipeline is once again dominated by computation instead of waiting on the network.**



## Why MoE Must Solve Communication First

1. **Sparse activation**
   A token goes through only k Experts (k ≪ N_expert) → computation is saved, but *routing information* explodes.

2. **All-to-All, two hops**

   ```
   Router
     ├─ Dispatch : 把 token 送到目标 GPU / Expert
     ├─ Expert   : 多 GPU 并行 MLP
     └─ Combine  : 把结果拉回原 GPU
   ```

   

3. **Communication cost baseline** (Megatron-MoE, H100×8, 8 Expert, BS 4096)

   | Phase    | NCCL All-to-All | Share of total time |
   | -------- | --------------- | -------- |
   | Dispatch | 0.42 ms         | 35 %     |
   | Expert   | 0.48 ms         | 40 %     |
   | Combine  | 0.39 ms         | 25 %     |

   → **65 %** of the step time is spent *waiting on the network*, GPU-util ≈ 35 %.

------

## DeepEP = A Communication Stack Built for Expert Parallelism

### Design Goals

| Goal          | Quantifiable metric                     |
| ------------- | --------------------------------------- |
| Saturate bandwidth | NVLink ≥ 150 GB/s; RDMA ≥ 35 GB/s  |
| Minimal latency | Auto-regressive single token < 0.4 ms |
| Compute-communication overlap | SM Idle < 5 %           |
| Move only what is needed | Only cross-GPU tokens sent; data ↓ ≥ 60 % after FP8 compression |
| Ease of use   | Python API; handles managed automatically |

### Two Sets of Kernels

| Kernel          | Focus    | Recommended scenario | Key features            |
| --------------- | -------- | -------------- | ---------------------------- |
| **normal**      | Throughput | Training / Prefill | Batch aggregation; Ring doorbell |
| **low-latency** | Latency  | Auto-regressive Decode | Immediate doorbell per packet; SM usage ≈ 0 |

------

## The Full Architecture

```
│ Router (Top-k)                          │
│ Buffer API (dispatch / combine)         │
   │
   │     • normal & low-lat kernels
         • 每 Expert = 一组 QP,  VL0/1 分流
```

"T1 / T2 / T3 / T4" are the abstract layers we use in the design document to describe **levels of communication distance (or cost)**;
"NVLink P2P" and "RDMA P2P" are the **concrete links & APIs** called in the actual implementation.
The two naming schemes map one to one, as the table below shows:

| Logical level | Typical distance / cost                                      | Main links & APIs                                         | Implementation file in the code | Mapping              |
| -------- | ------------------------------------------------------------ | --------------------------------------------------------- | ------------------ | -------------------- |
| **T1**   | **On-chip** within one GPU<br>• warp-shuffle / shared-mem within the same SM<br>• L2 copy between different SMs of the same GPU | CUDA `__shfl_*`, `memcpy_async`, NCCL P2P within device   | The kernel code itself | (no external link, on-chip only) |
| **T2**   | **GPU↔GPU within the same node** (inside the chassis)<br>NVLink switch fabric | NVLink **P2P**<br>custom `PTX` / `cudaMemcpyAsync` / NCCL | `intranode.cu`     | NVLink P2P = **T2**  |
| **T3**   | **Across nodes**, under the same TOR in one data center<br>IB/NDR/HDR network | **RDMA P2P**<br>`NVSHMEM_put/get` or ibverbs QP           | `internode.cu`     | RDMA P2P = **T3**    |
| **T4**   | Farther away (across data centers / across Regions)<br>needs multiple switch hops | TCP + gRPC / RoCE + RAAI<br>or hierarchical AllReduce / parameter server | Upper-layer framework (not this library) | T4 needs extra components |

Key points

1. T1–T4 are "abstract levels"; NVLink P2P and RDMA P2P are only the **concrete implementations** of two of them (T2 and T3).
2. runtime.cu decides which level to use from the topology relationship between `src_gpu` and `dst_gpu`:
   • Same host → calls `intranode.cu` (T2)
   • Across hosts → calls `internode.cu` (T3)
3. If training stays within a single machine, communication always stays at T1+T2; only when the cluster grows to multiple machines does it rise to T3/T4.

So "T1 T2 T3 T4" gives the **abstract concepts and performance expectations**;
"NVLink P2P / RDMA P2P" gives **how that level is implemented in code**. The two do not conflict; they form a level → implementation mapping.

### The 12-Step Data Flow

| #    | Step (operation)                                    | Device / Link      | Purpose                                 | Typical Latency (A100, ≈8 k token) | T-Stage                                       |
| ---- | --------------------------------------------------- | ------------------ | --------------------------------------- | ---------------------------------- | --------------------------------------------- |
| 1    | Kernel scans the top-k and decides which tokens are local / cross-GPU | GPU                | Find the sparse subset of tokens that must be sent to other GPUs | 8–12 µs                            | **T1**                                        |
| 2    | `cub::Scan` builds the prefix-sum offset table      | GPU                | Compute each token's write offset in the send-buf | 0.02–0.08 ms                       | **T1**                                        |
| 3    | `cudaMallocAsync` allocates a send-buf of exactly the right size (+3–6 µs on the first frame) | GPU                | Allocate GPU memory for the total byte count, avoiding over-allocation | <0.01 ms                           | **T1**                                        |
| 4    | Pack & FP8 compression                              | GPU                | Write the cross-GPU tokens into the send-buf at a reduced bit width | 0.03–0.10 ms                       | **T1**                                        |
| 5    | Trigger NVLink P2P / RDMA-GDR DMA                   | GPU→DMA            | Push the compressed data directly to the target GPU | NVLink≈0.03 ms<br>RDMA≈0.06 ms     | **T2** (same node)<br>**T3** (across nodes) — Dispatch |
| 6    | Expert MLP computation (FP8 GEMM)                   | GPU                | Run the forward GEMM for the tokens already routed to this GPU | 0.20–0.40 ms                       | **T1**                                        |
| 7    | Doorbell writes a flag (NVSHMEM)                    | HCA                | The GPU DMA sets a bit on the remote QP to signal that the data is ready | overlapped in #6                   | **T2/T3** — end of Dispatch                   |
| 8    | Combine side reads the handle / offsets             | GPU                | Read the remote flag to get the base address and length of the recv-buf | 0.02 ms                            | **T4** — start of Combine                     |
| 9    | Sparse axpy weighted sum                            | GPU                | Merge the cross-GPU results with the local results by weight | 0.05–0.20 ms                       | **T4** — Combine                              |
| 10   | Backward phase: dispatch / combine swapped          | GPU                | Run the same 10 steps in BP, but in the opposite direction | Same as above                      | Dispatch = **T2/T3**; Combine = **T4**        |
| 11   | Checkpoint Push (optional)                          | GPU → CPU → S3/GCS | Periodically write model snapshots to object storage | 1–3 s / GB                         | **T4** (cross-DC, low frequency)              |
| 12   | Remote sync / disaster-recovery replication (optional) | WAN TCP / gRPC     | Sync the latest ckpt / logs to a remote Region | 100–300 ms RTT + size              | **T4** (cross-Region, very long distance)     |

Notes

1. \#1–10 are the **high-frequency core path**; they cover the Dispatch and Combine of one micro-batch and map one to one to T1–T4 in the diagram.
2. \#11–12 are **low-frequency extension steps**, enabled only when cross-Region disaster recovery, cold backup or an active-active deployment is needed; they do not affect the sub-millisecond performance of #1–10.
3. If training is limited to a single node, the RDMA branch (T3) and the extension steps can be ignored; for finer kernel-level tuning, Steps 1, 4 and 6 can be broken down further at the profiler level.

#### Kernel Highlights at a Glance

| Keyword      | Description                                                  |
| ------------ | ------------------------------------------------------------ |
| PTX instruction | `ld.global.nc.L1::no_allocate.L2::256B`: does not pollute L1; 256 B aligned direct writes L2→NVLink |
| RDMA direct write | `nvshmemx_putmem_nbi_block()`; the GPU side posts the WR, with no CPU polling |
| Hook-overlap | `hook()` triggers the RDMA read only right before the result is needed, enabling overlap of two micro-batches |
| SM quota     | `Buffer.set_num_sms(24)` → the communication kernel takes only 1/6 of the SMs, the rest go to GEMM |

------

## Programming Model Example

> Goal: on **H100/H800 + CUDA ≥ 12.3 + PyTorch ≥ 2.1**,
> build NVSHMEM → install the DeepEP Python extension → run a minimal example.
> *Ampere (A100) also works, but FP8 automatically falls back to FP16 and the bandwidth/memory gains drop by about 20 %.*

### Environment

| Component     | Version requirement | How to get it                    |
| ------------- | ------------------- | -------------------------------- |
| NVIDIA Driver | ≥ 535               | `ubuntu-drivers` or the NVIDIA website |
| CUDA Toolkit  | ≥ 12.3              | `sudo apt install cuda-12-3`     |
| NCCL          | Same version as CUDA | Installed with the Toolkit      |
| NVSHMEM       | **v2.10+** (GDR required) | Build from source, see below |
| PyTorch       | ≥ 2.1 (cu12.x)      | `pip install torch==2.1.0+cu121` |
| Python        | 3.8 – 3.11          | Official docs or Conda           |

### Build and Install NVSHMEM

```
# ① 克隆源码
git clone --depth=1 https://github.com/NVIDIA/nvshmem.git
cd nvshmem

# ② 配置 & 编译（启用 GPU-Direct RDMA + GDRCopy）
make -j $(nproc) CUDA_HOME=/usr/local/cuda PREFIX=$HOME/nvshmem \
     NVSHMEM_BUILD_GDRCOPY=1

# ③ 安装到自定义前缀
make install PREFIX=$HOME/nvshmem

# ④ 告知系统库搜索路径
echo 'export NVSHMEM_DIR=$HOME/nvshmem' >> ~/.bashrc
echo 'export LD_LIBRARY_PATH=$NVSHMEM_DIR/lib:$LD_LIBRARY_PATH' >> ~/.bashrc
source ~/.bashrc
```

Check the installation:

```
ls $NVSHMEM_DIR/lib | grep libnvshmem   # 应看到 libnvshmem_host.so 等文件
```

### Get and Install DeepEP

> This assumes your company/team hosts DeepEP at `<org>/deep_ep`;
> if it has been published to PyPI, replace step 2 with `pip install deepep`.

```
# ① 克隆仓库
git clone git@github.com:<org>/deep_ep.git
cd deep_ep

# ② 本地开发模式安装（便于调试）
pip install -e .        # 等同于 python setup.py develop
#   或
# pip install .         # 生产环境用正式 install

# ③ 验证 Python 扩展能正确加载 NVSHMEM
python - <<'PY'
import importlib, torch
deep_ep = importlib.import_module("deep_ep")
print("DeepEP version:", deep_ep.__version__)
buf = deep_ep.Buffer(torch.distributed.group.WORLD)  # 不报错即成功
PY
```

### Minimal Example (Single Machine, 8 GPUs)

```
#!/usr/bin/env bash
export MASTER_ADDR=127.0.0.1
export MASTER_PORT=29500
WORLD=8

python -m torch.distributed.run \
       --nproc_per_node=$WORLD \
       demo_moe.py               # deep_ep/examples/demo_moe.py
```

Core snippet of `demo_moe.py` (FP8 forward / FP16 backward):

```
from deep_ep import Buffer, set_global_expert_mlps
import torch, torch.distributed as dist

group = dist.new_group()
buf   = Buffer(group, nvl_bytes=0, rdma_bytes=256<<20)
Buffer.set_num_sms(24)                     # 通信 kernel 占 1/6 SM

def forward(x_fp8, topk_idx):
    recv, hdl, hook = buf.dispatch(x_fp8, topk_idx, num_experts=8)
    y = expert_mlp(recv)                   # 自定义 MLP
    out, _        = buf.combine(y, hdl)
    return out
```

### Troubleshooting

| Symptom                                              | Possible cause                              | Solution                                                  |
| ---------------------------------------------------- | ------------------------------------------- | --------------------------------------------------------- |
| `libnvshmem_host.so: cannot open shared object file` | `LD_LIBRARY_PATH` does not include `$NVSHMEM_DIR/lib` | Run `source ~/.bashrc` again                  |
| `RuntimeError: FP8 tensor core not supported`        | The GPU is an A100/Ampere                   | Set `export DEEP_EP_FORCE_FP16=1` or upgrade to H100      |
| RDMA throughput only 20 GB/s                         | GDRCopy not enabled / NIC does not support NDR | Make sure `NVSHMEM_BUILD_GDRCOPY=1` is set when running `make`, and upgrade the HCA firmware |

### One-Click Docker (Optional)

```
FROM nvidia/cuda:12.3.2-devel-ubuntu22.04
RUN apt-get update && apt-get install -y git build-essential python3-pip \
    && pip install torch==2.1.0+cu121 \
    && git clone --depth=1 https://github.com/NVIDIA/nvshmem.git \
    && cd nvshmem && make -j$(nproc) CUDA_HOME=/usr/local/cuda \
         PREFIX=/opt/nvshmem NVSHMEM_BUILD_GDRCOPY=1 \
    && make install PREFIX=/opt/nvshmem \
    && echo "export NVSHMEM_DIR=/opt/nvshmem" >> /etc/profile \
    && echo "export LD_LIBRARY_PATH=\$NVSHMEM_DIR/lib:\$LD_LIBRARY_PATH" >> /etc/profile \
    && git clone https://github.com/<org>/deep_ep.git && cd deep_ep \
    && pip install .
```

After completing the steps above, you can call `deep_ep.Buffer` directly on **H100/H800** (or on A100, with reduced functionality) and see the Expert-Parallel speedup of "FP8 forward + FP16 backward" for yourself.



## Performance Measurements

### Training Throughput (train-tokens / s / GPU, top-8)

| GPU×Node | Expert | NCCL   | DeepEP     | Gain    |
| -------- | ------ | ------ | ---------- | ------- |
| 8 × 1    | 8      | 190 k  | **300 k**  | ↑ 1.58× |
| 64 × 8   | 64     | 1.46 M | **2.33 M** | ↑ 1.60× |

### Single-Token Latency (Decode, batch = 128)

| Expert | NCCL (ms) | DeepEP-normal | DeepEP-LL | Notes       |
| ------ | --------- | ------------- | --------- | ----------- |
| 8      | 0.78      | 0.52          | **0.38**  | Within NVLink |
| 256    | 1.23      | 0.74          | **0.45**  | Cross-machine + RDMA |

### Flame Graph Comparison (8 GPUs)

```
NCCL AllToAll        DeepEP normal
██████ 通信          █ 通信提交
▒▒▒▒▒▒ 计算          ████ 计算
██████ 通信          ░░ 通信后台
```

GPU Idle: **39 % → 4 %**



**Refer to：**

https://github.com/naklecha/llama3-from-scratch?tab=readme-ov-file