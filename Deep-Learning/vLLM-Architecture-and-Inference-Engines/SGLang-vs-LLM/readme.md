# Understanding SGLang and vLLM: A Technical Comparison of LLM Inference Engines

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

As large language models (LLMs) keep advancing quickly, inference engines have become a cornerstone of putting models into production. Among the many open-source inference engines, SGLang and vLLM have recently drawn the most attention from the community. This article compares the two thoroughly and accurately, from their underlying architecture to their core techniques.



## 1. Core architecture differences

Large language models are huge (for example DeepSeek-V3 and the GPT series), typically with tens of billions to hundreds of billions of parameters. Running them in real production requires efficient management of GPU memory and compute, plus optimized kernels and scheduling strategies, to achieve low latency and high throughput. That is the job of an inference engine: schedule user requests efficiently and optimize model computation so that LLM applications run efficiently.

Two of today's popular open-source engines, **SGLang** and **vLLM**, take different implementation approaches, and each has its own strengths.



Below we look at their differences and design trade-offs on several key technical points:

### (1) KV-Cache storage: Block-KV vs. PagedAttention

When an LLM generates text, it caches the Key-Value values computed for earlier tokens so that it does not have to recompute them; this is called the KV-Cache. How the KV-Cache is stored directly affects GPU memory utilization and performance:

- **SGLang: Block-KV (contiguous block) layout**
  Stores the KV-Cache of each request in one contiguous region of GPU memory. The layout is simple and easy to manage, but when requests have different lengths it easily fragments GPU memory and lowers utilization.
- **vLLM: PagedAttention (paged) layout**
  Stores the KV-Cache in fixed-size "pages" and keeps an index table of where each request's data lives. The structure is somewhat more complex, but pages can be allocated flexibly, which effectively reduces fragmentation and gives higher overall utilization.

| Dimension | vLLM | SGLang |
| ------------ | ------------------------ | ------------------------------- |
| Physical storage layout | PagedAttention (pages) | Block-KV (contiguous blocks) |
| Prefix reuse strategy | Block Hash (fixed-block matching) | Radix Tree (variable-length token matching) |

| Scenario | vLLM Block-Hash | SGLang Radix-Tree |
| ------------------------- | ------------------------------------------------------------ | ------------------------------------------------------- |
| A. Single-turn long context | Almost never hits (every prompt is different) → performance difference ≈ 0 | Same as left; maintaining the tree does not help either |
| B. Multi-turn progressive conversation | In each turn the first N blocks of 16/32 tokens are most likely unchanged → high hit rate, very fast lookup | Also hits, but tree traversal and node maintenance are a bit heavier; benefit ≈ vLLM at a higher cost |
| C. Agent/tool-chain tree-shaped context | Many branches change only the last few tokens, so block hashes easily mismatch → low reuse | Reuses a common prefix of any length; a very good fit for this kind of "forking" context |

Next, a quick comparison of Block-KV and PagedAttention:

**Think of the LLM as "a function that is expensive to call"**

Suppose we have the model reason step by step:

① System prompt: You are ChatGPT
② User question: Prove Fermat's little theorem for me
③ Model answer …
④ User follow-up: Please write the proof in Python

The intermediate results (KV-cache) of steps ① ② ③ have already been computed once on the GPU.
At step ④, if we can reuse the results already computed for ①②③, we save more than half the time. This is called "prefix reuse".



How the two approaches record the same sequence

1. vLLM: splits the tokens into blocks of **a fixed 16 tokens** and takes a "fingerprint" (hash) of each block.

   ```
   块1 = token[0‒15] → 指纹A
   块2 = token[16‒31]→ 指纹B
   块3 = token[32‒47]→ 指纹C
   ```

   

   Whenever it later meets **an identical whole block** again (fingerprint match), it reuses it directly and saves time.

2. SGLang: links the whole token sequence into a **prefix tree**:

   ```
   根 ─► "You" ─► "are" ─► "ChatGPT"
                       └──► "你好"
   ```

   

   Any new request whose beginning matches can walk down the tree to the "longest common prefix" and then grow a new branch from there.

------

Which approach wins in which scenario?

• One large prompt that never changes (for example "summarize this whole paper for me")
‑ There is no step ④ at all, so prefix reuse does not apply → the two are about the same.

• Linear multi-turn conversation (one question after another, no backtracking)
‑ At step ④ the leading tokens, in multiples of 16, are mostly unchanged; vLLM only needs to hit a few whole blocks → fastest lookup.
‑ SGLang also hits, but maintaining the tree takes a few more operations → no advantage.

• Forking reasoning / agents ("try 3 approaches" within one conversation, or RAG inserting retrieved passages)
‑ The prefix of existing content is long, but each line of reasoning differs slightly at the end.
‑ vLLM: a change in the last few tokens → once the blocks are aligned, every fingerprint changes → reuse fails and they must be recomputed.
‑ SGLang: shares the tree up to the fork point, then grows new branches → computes only the part that differs and saves more.

**In one sentence**

Fixed 16-token blocks, no changes allowed → vLLM (fast)
Prefix length can change freely, forks allowed → SGLang (flexible)

------

### (2) Compute optimization: Torch Compile and CUDA Graph

In large-model inference, GPU kernel launch overhead and compute efficiency are critical. The two engines optimize them in different ways:

- **CUDA Graph (SGLang's main, default approach)**:
  Captures the complete execution sequence during the first run; later inference replays the captured graph. This removes the overhead of sending the same CPU-to-GPU commands again and again, significantly speeds up identical work, and is especially suited to inference jobs with a fixed batch size.
- **Torch Compile (enabled by default in vLLM)**:
  PyTorch's official compilation toolchain. It traces the model's execution path dynamically (Dynamo), and Inductor then translates it into efficient GPU kernels. The first compilation takes several minutes, but later runs of the same kind are significantly faster: a "slow first start, better efficiency over the long run" approach.

| Dimension | CUDA Graph (records the "order") | Kernel Fusion / Inductor (rewrites the "code") |
| -------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| Core idea | Records the "call order" of **N kernels that already exist** once, then simply **replays them as a batch** | **Regenerates N small kernels as a new piece of code**, merged into **1 large kernel** |
| Number of kernels left at the GPU level | Still N; they are just no longer launched one by one | 1 (or a few) |
| Rewrites the operators' internal logic? | No, reuses the original kernels as they are | Yes, regenerates larger, more complex kernels |
| First-run cost | One real run during capture → milliseconds to seconds | Trace + compile (NVCC/Triton) → minutes |
| Runtime requirement | Batch shapes must stay the same, otherwise a new capture is needed | More tolerant of shapes (Inductor supports shape-polymorphic) |
| Are intermediate tensors still written back to GPU memory? | Yes, because the boundaries between kernels remain | Many temporary tensors can stay in registers/shared memory and are not written to GPU memory |
| Typical use case | Fixed batches, fast cold start | Long-running 7×24 services chasing maximum throughput |
| Default in the engines | On by default in SGLang, no compilation | On by default in vLLM (Graph + Fusion) |

The difference in one sentence
• **CUDA Graph**: leaves the kernels themselves untouched and only merges *N launches* into *one launch of the same N kernels*.
• **Kernel Fusion / Inductor**: "forges" *N kernels* directly into *1 kernel*, so even intermediate results are passed in place inside the GPU.

So the two save different things:

- CUDA Graph saves **launch commands**;
- Kernel Fusion saves both **launches** and **memory round trips**, at the cost of compile time and higher complexity.

### (3) **Scheduling: Async-Python vs. a two-layer scheduling architecture (Python + ExecutionEngine)**

With a large number of inference requests, efficient task scheduling becomes the key:

- **SGLang uses asynchronous Async-Python scheduling**: task switching and queuing are built on Python asynchronous programming (asyncio), which is simple and intuitive. It suits fast development iterations and lightweight needs, but its scalability and low-latency scheduling control are relatively basic.
- **vLLM uses a two-level scheduling architecture**:
  A high-level scheduler written in Python (which prioritizes user requests) works together with a separate, efficient low-level execution engine written in C++ (ExecutionEngine). It is somewhat more complex but allows fine-grained scheduling control and meets the scheduling demands of larger-scale, more demanding concurrency.

**Comparison overview**

| Dimension | SGLang (asynchronous Async-Python) | vLLM (two-layer scheduling: Python Scheduler + C++ Execution Engine) |
| ------------ | ----------------------------------------------- | ---------------------------------------------------------- |
| **Code composition** | Pure Python, a single layer of asyncio coroutines | Python on top (queuing, policy) + C++ underneath (inference compute, GPU memory management) |
| **Overall idea** | Like one all-round waiter handling every request on a single thread | Like an efficient restaurant: a front-of-house manager (management) + a team of professional chefs (actual execution) |
| **Execution granularity** | Python coroutine event loop; each iteration merges requests and runs them | The upper layer dispatches work in batches; the lower layer splits it into micro-batches for execution |
| **Pros** | Simple, easy to understand, fast iteration | Feature-rich, high throughput, supports complex scheduling and multiple models running concurrently |
| **Cons** | Throughput is enough in favorable cases; heavy concurrency hits bottlenecks; high CPU load | Complex code; development and debugging cost relatively more |
| **Best for** | Simple services, lightweight needs, test demos, batch scripts | Large-scale production services, high concurrency, strict latency and QoS requirements |

------

**In detail: SGLang's asynchronous scheduling (Async-Python)**

#### Workflow diagram

```
用户请求 → Python asyncio事件循环 → 凑成批次(batch) → 调用GPU kernel执行
```



#### How it works:

- **Event loop**: uses the event loop that comes with Python's standard asyncio library to manage multiple requests cleanly;
- **Batching**: incoming requests are held first; once a condition is met (such as reaching the maximum batch size or a time limit), they are assembled into a batch the GPU can run;
- **Execution**: GPU kernels are called directly from the Python code;
- **Use cases**: few concurrent requests, simple inference tasks, and situations that need fast development.

#### Strengths:

- Simple, intuitive programming, little code, easy to maintain and iterate;
- Best for rapid prototyping and low-throughput inference tasks.

#### Weaknesses:

- Single-threaded execution, so throughput is limited when the CPU is busy;
- Lacks advanced capabilities such as QoS, task preemption and multi-priority scheduling.



**In detail: vLLM's two-layer scheduling (Python Scheduler + C++ Execution Engine)**

#### Workflow diagram

```
[上层Python Scheduler(请求优先级排序、任务划分)]
              ↓
[下层C++ Execution Engine(高性能拼batch、显存管理、调用GPU kernel)]
```

#### How it works:

- **Upper-layer Scheduler (Python)**: decides task priorities and owns the request scheduling policy, such as ordering and how batches are composed;
- **Lower-layer Execution Engine (C++)**: does the actual computation, allocates GPU memory precisely and runs micro-batch tasks on the GPU, with fine-grained performance optimization;
- **Use cases**: large-scale services, high concurrency, complex QoS, task preemption, and managing a mix of multiple models.

#### Strengths:

- Intuitive business logic on top (Python), efficient GPU execution underneath (C++);
- Supports production-grade features such as complex scheduling policies, multiple models, and high QPS with low latency;
- CPU scheduling is decoupled from GPU execution, giving more performance headroom and more stability.

#### Weaknesses:

- Complex architecture, with higher development cost and debugging complexity;
- Slightly slower cold start and many extra tuning parameters, which take more tuning effort.

------

## 2. Optimizations for DeepSeek

DeepSeek models perform particularly well in FP8 inference, and that performance comes mainly from several low-level optimizations. These optimizations were built jointly by the DeepSeek model team and the SGLang inference engine team, and they are integrated closely and deeply with the characteristics of the DeepSeek models. Below we explain these key techniques one by one:

#### (1) **FP8 Blockwise Scaling quantization**

- **What is FP8**?
  FP8 is an 8-bit floating-point format. Compared with FP16 (16 bit) and FP32 (32 bit), FP8 uses fewer bits, saves GPU memory and computes faster; but the lower precision can also cost computational accuracy.
- **What Blockwise Scaling means**:
  To avoid precision loss in low-precision FP8 arithmetic, this technique splits large tensors (such as weights and activations) into small blocks. Each block gets its own finely adjusted value-range scaling (scale), so FP8 precision is "good enough" without wasting precision.
- **Value**:
  Balances high accuracy and high execution efficiency at very low precision (FP8).

------

#### (2) **Tree-based NextN Speculative Decoding**

- **What is Speculative decoding?**
  In speculative decoding, while the model generates tokens (text), a small model quickly guesses several likely next tokens ahead of time, and the large model then verifies these guesses together in one batch. Correct guesses are used directly, which greatly improves generation efficiency.
- **What the NextN mode and the tree structure mean**:
  Instead of guessing linearly one token at a time, NextN predicts several possible trajectories at once and organizes them into a tree-like structure; the large model then checks and confirms the node paths of the tree in one global pass. The tree structure explores multiple candidate generation paths in a batch more efficiently.
- **Value**:
  Clearly increases inference speed and throughput and greatly reduces end-to-end latency.

------

#### (3) **Mixture-of-Experts (MoE) operator fusion and tuning**

- **What is MoE?**
  MoE splits a model into multiple experts (sub-models). Each inference step activates only a few experts instead of the entire huge model, which makes inference more efficient.
- **What fusion and tuning mean**:
  The operators of several steps such as "expert selection → expert computation → result aggregation" are fused together to cut the compute overhead of the intermediate steps, and the number of experts and the way they run are tuned to the hardware to improve inference efficiency further.
- **Value**:
  A large model with a low running cost; fine-grained resource control and optimization give highly cost-effective inference.

------

#### (4) **Multi-Head Latent Attention (MLA) parallelization**

- **What is MLA?**
  In traditional multi-head self-attention (Attention), every head attends to all previous tokens, which is computationally expensive. MLA instead attends to a more efficient, information-dense latent representation, which significantly reduces the computation of the attention matrix.
- **What the parallelization means**:
  Runs the computation of multiple attention heads efficiently in parallel on the GPU, avoiding bottlenecks where compute waits on memory, for true parallelism.
- **Value**:
  Less attention computation, more efficient parallel computation, lower inference latency.

------

#### (5) **Deep FP8 GEMM optimization with the CUTLASS CUDA template library**

- **What is CUTLASS?**
  An open-source GPU matrix-computation library developed by NVIDIA. It provides highly customizable, optimized GEMM (General Matrix Multiplication) operations and reaches peak performance through CUDA kernel templates.
- **What is FP8 GEMM optimization?**
  FP8 GEMM performs matrix multiplication in 8-bit floating point (FP8). CUTLASS combines finely optimized kernels with the hardware's features to push the GPU to its performance limits.
- **Value**:
  Gives DeepSeek models extremely efficient matrix computation at ultra-low FP8 precision.



SGLang works closely with the DeepSeek model team and has deeply customized and integrated the techniques above. General-purpose inference frameworks such as **vLLM** could implement them too, but because of how their development resources are prioritized, they have not yet finished the same level of dedicated optimization and deep adaptation, and for now they clearly lag behind.
**In the long run**, however, as the community and the ecosystem keep growing, vLLM may gradually catch up and close the gap.

## **3. Choosing an inference engine: pick the right one for your scenario**

Current state of SGLang's support for each type of parallelism:

| Parallelism type | SGLang support | Typical usage / official examples | Use case | Notes |
| ------------------- | ------------------------------------- | ------------------------------------------------------------ | ---------------------------------------------------------- | ------------------------------------------------------------ |
| **Tensor parallelism (TP)** | **✅ Fully supported**<br>single node & multi-node | `--tp 8` (one machine with 8×GPU)<br>`--tp 16` (two machines with 8×GPU each) | Default parallelism for DeepSeek V3/R1, used to split very large weights into N parts | The "Multi-Node Tensor Parallelism" section gives examples such as 2×8 H200 / 4×8 A100 |
| **Data parallelism (DP)** | **✅ Supported** (MLA Attention path only) | `--enable-dp-attention --tp 8 --dp 8` (8×H200, pure DP)<br>`--enable-dp-attention --tp 16 --dp 2` (across 2 nodes) | High-batch decoding and scenarios bottlenecked by KV-cache capacity; can raise decode throughput 1.5–1.9× | Only effective for the MLA of the DeepSeek series; not recommended for small-batch, low-latency scenarios |
| **Pipeline parallelism (PP)** | **❌ No official implementation yet** | — | Very large deployments that need to split the model by layers | If you must use PP, use another framework such as vLLM |

Based on the technical differences above, here are our recommendations:

| Scenario or requirement | Recommended engine | Why, and technical advantages |
| ------------------------------------------------------------ | :----------: | ------------------------------------------------------------ |
| Inference focused on DeepSeek or a specific very large model, running at FP8 precision<br>(high TP requirements, no frequent DP scaling) | **SGLang** | - Deep kernel optimizations for specific models (FP8 GEMM, NextN Speculative, etc.)<br>- Close collaboration with the official DeepSeek team<br>- TP support is already good |
| Fast switching between general large models and broad compatibility<br>(full TP, PP and DP support) | **vLLM** | - torch.compile covers a wide range of models; a more complete ecosystem<br>- Mature, easy-to-use TP/PP/DP parallelism<br>- Active documentation and community; new models are supported quickly |
| Large enterprises, high-QPS services, GPU parallelism across large clusters<br>(needs DP, PP and TP) | **vLLM** | - More mature and stable C++ Execution Engine<br>- Supports production-grade scheduling and operations tools such as Kubernetes and Ray<br>- Excellent PP + DP combinations, better suited to enterprise production |