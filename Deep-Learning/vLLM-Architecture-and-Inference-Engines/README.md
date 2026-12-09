# vLLM Architecture and Inference Engines on Azure GPUs: Attention Backends, Multi-Node Serving, and PD Disaggregation

[![Engines](https://img.shields.io/badge/engines-vLLM%20%C2%B7%20SGLang%20%C2%B7%20Dynamo%20%C2%B7%20llama.cpp%20%C2%B7%20ExLlamaV2-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20H100%20NVL%20%C2%B7%20A100%20%C2%B7%20RTX%20Pro%206000%20%C2%B7%20A10-0078D4)](#results)
[![Dates](https://img.shields.io/badge/measured-2025--06%20to%202026--05-0078D4)](#results)
[![Chapters](https://img.shields.io/badge/chapters-9%20merged%20folders-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-19%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Running open-weight LLMs on GPU VMs often loses 2x to 10x in throughput or tail latency when the attention backend, execution mode, parallelism layout, or serving engine does not fit the hardware and workload. This topic folder collects the vLLM architecture notes, attention-backend benchmarks, multi-node serving comparisons, and prefill/decode disaggregation validations run on Azure VMs between June 2025 and May 2026. On 7 December 2026, 9 related folders were consolidated here: 3 (`Qwen-32B-vLLM-FlashInfer-Benchmark/`, `vLLM-ExLlamaV2-llama.cpp/`, `vLLM-V1/`) were folded into [`docs/EXPLANATION.md`](docs/EXPLANATION.md) with redirect stubs left in place, and 6 (`SGLang-vs-LLM/`, `Qwen3-Inference-Benchmark/`, `Disaggregated-LLM-Inference/`, `Qwen-Reranker/`, `OAI-OSS-on-Azure/`, `Fara-7B-Azure-Demo/`) remain as chapter folders with their original READMEs and scripts. Together they answer 7 questions:

1. In vLLM across A100, H100 NVL, and RTX Pro 6000, how do Eager vs CUDAGraph modes and FlashInfer vs FlashAttention compare, and does the winner flip on H100 + FP8 under the same vLLM version?
2. How does vLLM V1 change the engine architecture, and how do vLLM, SGLang, ExLlamaV2, and llama.cpp trade off multi-GPU parallelism, prefix reuse, and hardware constraints?
3. On 2-node 4× H100 NVL (`TP=2 + PP=2`) serving `Qwen3-235B-A22B-FP8` and single-node 2× H100 NVL (`TP=2`) serving `Qwen3.5-122B-A10B-FP8`, how do SGLang, vLLM V1, and vLLM V0 compare on throughput, ITL, and stability?
4. On a single 2× H100 NVL node with NVLink, what do NVIDIA Dynamo 1P1D prefill/decode disaggregation, TP=2, RadixAttention prefix cache, FP8 KV cache, and chunked prefill each change?
5. Why does `Qwen3-Reranker-0.6B` trigger vLLM C++ assertions under high-concurrency single-token load, and what sustained document rate does a single H100 reach once stabilized?
6. How fast do OpenAI's open-weight MXFP4 MoE models (`gpt-oss-20b` and `gpt-oss-120b`) run across Azure CPU, NV A10, and NC H100 VMs, and what does LoRA fine-tuning require?
7. How does Microsoft `Fara-7B` run on Azure H100 with vLLM for web-automation tasks and Magentic-UI human-in-the-loop (HITL) pause/resume?

The answers are under [Results](#results). The full vLLM attention deep dive (PagedAttention, FlashAttention, FlashInfer, CUDAGraph, Qwen3-32B-FP8 on H100, ExLlamaV2 vs llama.cpp, and vLLM V1) lives in [`docs/EXPLANATION.md`](docs/EXPLANATION.md), and the offline verification details live in [`docs/TESTING.md`](docs/TESTING.md). To reproduce the offline tests and GPU benchmarks, follow the [Steps](#steps).

<img src="images/benchmark_01_architecture.png" width="900" alt="vLLM attention backend flow: a user request of 1024 input tokens goes to one vLLM server (vllm/vllm-openai:v0.11.2) and then either to FlashAttention 2, the default (peak 4,022.6 t/s, TTFT 1,116 ms, +7.5% faster), or to FlashInfer, selected with VLLM_ATTENTION_BACKEND (peak 3,741.4 t/s, TTFT 1,866 ms, baseline); the flow ends in the recommendation to use FlashAttention 2.">

What the figure shows: the author's diagram of one vLLM 0.11.2 server image (`vllm/vllm-openai:v0.11.2`) serving the same request with FlashAttention 2 (the default) or FlashInfer, so the comparison has no version skew, with the peak throughput and TTFT of each backend. Its numbers are the concurrency-512 results of the `Qwen3-32B-FP8` run on Azure `Standard_NC40ads_H100_v5` (`1× H100 NVL 94GB`) with `scripts/bench_0112.py` in Result 1; the figure itself does not name the VM, the model or the script.

4 things to know before you start:

- **Dates and version snapshots.** Experiments ran between June 2025 and May 2026 on specific engine builds (vLLM `0.10.1` to `0.15.0`, SGLang `0.5.8.post1` to `0.5.10.post1`, NVIDIA Dynamo `1.0.1`). Findings such as the FlashInfer `0.5.2` FP8 heuristic bug (vLLM issue #9471), vLLM V1 `0.11.2` PP>1 Ray DAG crashes, and SGLang's earlier lack of official PP reflect those tested versions as of their test dates.
- **Validation scope.** The `Disaggregated-LLM-Inference/` runs are a single-node 2× H100 NVL functional validation over NVLink, not multi-node RDMA capacity planning. Cross-node PD deployment requires InfiniBand, RoCE v2, or AWS EFA.
- **Git LFS data files.** The 7 files in `results/` and `Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv` are stored with Git LFS; in a sparse checkout without `git lfs pull` they appear as pointer files, while full measured tables and raw 3-run RTX Pro 6000 JSON sit inline in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and each chapter README.
- **Cost boundary.** Running `python -m unittest discover -s tests` needs Python only and incurs no cloud cost. Reproducing GPU benchmarks requires billed Azure GPU VMs (`NC40ads_H100_v5`, `NC80adis_H100_v5`, `NC A100 v4`, `NC RTX Pro 6000V6 BSE`, or `NV A10`).

## Results

7 results, in the order of the work:

1. [vLLM attention backends and execution modes across A100, H100 NVL, and RTX Pro 6000](#result-1-vllm-attention-backends-and-execution-modes-across-a100-h100-nvl-and-rtx-pro-6000): with CUDAGraph on long sequences (1024 tokens, `Qwen2.5-0.5B-Instruct`), FlashInfer reaches 1,757 vs 1,522 tok/s (+15.4%) on A100 and 2,290 vs 2,096 tok/s (+9.3%) on RTX Pro 6000; on H100 NVL + `Qwen3-32B-FP8` under identical vLLM 0.11.2 at 512 concurrency, FlashAttention 2 reaches 4,022.6 vs 3,741.4 t/s (+7.5%) and cuts TTFT from 1,866 to 1,116 ms (-40%).
2. [Engine architecture trade-offs across vLLM V1, SGLang, ExLlamaV2, and llama.cpp](#result-2-engine-architecture-trade-offs-across-vllm-v1-sglang-exllamav2-and-llamacpp): vLLM V1 cites up to 1.7x throughput over V0 via multiprocess execution and `torch.compile`; on 8 GPUs with LLaMA 3.1 70B (50 × 2k-token requests in 2m29s), vLLM reaches ~800 tokens/sec versus ~1 token/sec for CPU-only llama.cpp on DeepSeek 236B; SGLang uses Radix Tree variable-length prefix matching and MLA DP (1.5–1.9x decode throughput) versus vLLM's fixed 16-token Block Hash.
3. [Multi-node Qwen3-235B-A22B-FP8 (4× H100) and Qwen3.5-122B-A10B-FP8 (2× H100)](#result-3-multi-node-qwen3-235b-a22b-fp8-4-h100-and-qwen35-122b-a10b-fp8-2-h100): on 2-node 4× H100 NVL (`TP=2 + PP=2`), SGLang v0.5.8 reaches 1,320.4 t/s peak (C=128) and 13.3 ms avg ITL with 0 failures across 516 benchmark and 1,196 customer requests, versus 610.4 t/s for vLLM V1 v0.11.2 (crashes at C=128) and 304.4 t/s for vLLM V0 v0.10.1 (1,801 requests, 0 crashes, 158 ms ITL); on 2× H100 NVL (`TP=2`), SGLang runs `Qwen3.5-122B-A10B-FP8` at 125.4 TPS (8.0 ms ITL) single-request and 1,111.5 Tokens/s peak at C=64.
4. [Single-node 2× H100 NVL prefill/decode disaggregation functional validation](#result-4-single-node-2-h100-nvl-prefilldecode-disaggregation-functional-validation): TP=2 beats Dynamo PD 1P1D on throughput and TTFT on NVLink, while PD cuts P99 ITL by -52% on Qwen3-8B (24.6 to 11.8 ms; 2179 vs 2259 tok/s) and by -85% on Qwen2.5-32B (201 to 31 ms; 830 vs 966 tok/s); RadixAttention prefix cache cuts 8B TTFT from 31.9 to 18.7 ms (-41%), and disabling chunked prefill pushes 32B TTFT from 369 to 1729 ms (4.7x).
5. [High-concurrency short-generation stability on Qwen3-Reranker-0.6B](#result-5-high-concurrency-short-generation-stability-on-qwen3-reranker-06b): forcing vLLM V0 (`VLLM_USE_V1=0`) with FA2 and bounded concurrency avoids `assert(!_current_out)` crashes and sustains 751.17–792.76 Docs/s (~800 documents/s) at 100% success up to C=32 on one H100 NVL, dropping to 97.97% at C=64 and 91.72% at C=128.
6. [OpenAI OSS MXFP4 MoE serving and fine-tuning on Azure](#result-6-openai-oss-mxfp4-moe-serving-and-fine-tuning-on-azure): on one Azure NC H100 running vLLM (2000 requests, concurrency 256), `gpt-oss-20b` (21B total / 3.6B active) reaches 7645.2 tok/s (29.9 req/s) and `gpt-oss-120b` (117B total / 5.1B active) reaches 4215.6 tok/s (32.9 req/s), compared with 45~55 tokens/s on NV A10 via Ollama and < 10 tokens/s on CPU VM; LoRA fine-tuning dequantizes MXFP4 (`dequantize=True`) over 1,000 rows in ~18 minutes on H100.
7. [Microsoft Fara-7B Computer Use Agent deployment and HITL validation](#result-7-microsoft-fara-7b-computer-use-agent-deployment-and-hitl-validation): on Azure `NC40ads_H100_v5` (Korea Central), vLLM serves `Fara-7B` (7.6B) at `--max-model-len 32768` using 87GB / 95GB VRAM (91%) with 2–5 s per step across 6 validated web cases (Tesla Model Y `$37,490`, Azure NC A100 v4 `$3.673/hr`), and 3 Magentic-UI code patches enable pause-and-resume HITL (`$483.47` Microsoft stock → user redirect → `$180.93` NVIDIA stock).

Where they come from: Result 1 and Result 2 come from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (tests on 2–3 January 2026 and 5 February 2026, plus the folded chapters [`Qwen-32B-vLLM-FlashInfer-Benchmark/`](Qwen-32B-vLLM-FlashInfer-Benchmark/), [`vLLM-ExLlamaV2-llama.cpp/`](vLLM-ExLlamaV2-llama.cpp/), and [`vLLM-V1/`](vLLM-V1/)) and [`SGLang-vs-LLM/`](SGLang-vs-LLM/). Result 3 comes from [`Qwen3-Inference-Benchmark/`](Qwen3-Inference-Benchmark/) (5–11 February 2026) and its nested [`Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/`](Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/). Result 4 comes from [`Disaggregated-LLM-Inference/`](Disaggregated-LLM-Inference/) (20 April and 3 May 2026). Result 5 comes from [`Qwen-Reranker/`](Qwen-Reranker/) (22 September 2025). Result 6 comes from [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/) (August 2025). Result 7 comes from [`Fara-7B-Azure-Demo/`](Fara-7B-Azure-Demo/) (27 November and 12 December 2025).

### Result 1: vLLM attention backends and execution modes across A100, H100 NVL, and RTX Pro 6000

Measured on 2–3 January 2026 with `Qwen/Qwen2.5-0.5B-Instruct` to isolate attention kernel overhead, execution mode (`enforce_eager=True` vs default CUDAGraph) and attention backend (`FLASHINFER` vs `FLASH_ATTN`) act as orthogonal controls. Full tables, raw 3-run JSON, and architecture notes are in [`docs/EXPLANATION.md`](docs/EXPLANATION.md).

| Test and hardware (date) | FlashInfer (tok/s) | FlashAttention (tok/s) | Winner and margin | Scope / condition |
|---|---:|---:|---|---|
| A100 80GB Eager + short seq 256 (2026-01-02/03) | 675 | 682 | FA +1.1% | `Qwen2.5-0.5B-Instruct`, batch=8, 1 run |
| A100 80GB CUDAGraph + long seq 1024 (2026-01-02/03) | 1,757 | 1,522 | FI +15.4% | `Qwen2.5-0.5B-Instruct`, batch=8, 1 run (2.65x vs FI Eager 663) |
| RTX Pro 6000 Blackwell CUDAGraph + long seq 1024 (2026-01-02/03) | 2,290 | 2,096 | FI +9.3% | 3-run average, vLLM 0.13.0, FlashInfer 0.6.0rc2 |
| H100 NVL 94GB Eager mode, 128 requests (2026-01-02/03) | 9,893 | 10,334 | FA +4.5% | `enforce_eager=True`, 3-run average (A100 FA +5.5%, RTX 6000 FA +4.0%) |
| H100 NVL 94GB `Qwen3-32B-FP8` C=512 (2026-02-05) | 3,741.4 | 4,022.6 | FA2 +7.5% | Docker `vllm/vllm-openai:v0.11.2`, 3-run median; TTFT 1,116 vs 1,866 ms (-40%) |

Limits: the `Qwen3-32B-FP8` reversal on 5 February 2026 is specific to `vLLM 0.11.2` + `FlashInfer 0.5.2` + FP8 E4M3 on H100 (linked to [vLLM Issue #9471](https://github.com/vllm-project/vllm/issues/9471)). A prior comparison that showed FlashInfer +16% (4,531.3 vs 3,907.8 t/s) mixed vLLM 0.15.0 against vLLM 0.11.2. Redirect stub: [`Qwen-32B-vLLM-FlashInfer-Benchmark/`](Qwen-32B-vLLM-FlashInfer-Benchmark/).

### Result 2: Engine architecture trade-offs across vLLM V1, SGLang, ExLlamaV2, and llama.cpp

Architecture analysis across [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (incorporating [`vLLM-V1/`](vLLM-V1/) and [`vLLM-ExLlamaV2-llama.cpp/`](vLLM-ExLlamaV2-llama.cpp/)) and [`SGLang-vs-LLM/`](SGLang-vs-LLM/) summarizes four serving choices:

| Engine / version | KV cache and prefix reuse | Compute and scheduling | Multi-GPU parallelism | Recorded benchmark or limit |
|---|---|---|---|---|
| vLLM V1 (2025-01-27 alpha blog) | PagedAttention + fixed 16-token Block Hash, zero-overhead prefix cache | Multiprocess API/engine split, `torch.compile` + piecewise CUDA graphs, FlashAttention 3 | Symmetric TP; PP not yet in initial alpha | Up to 1.7x throughput over V0 reported on Llama 3.1 8B, Llama 3.3 70B, Qwen2-VL |
| vLLM (multi-GPU LLaMA comparison) | PagedAttention, 90% VRAM pre-allocation | Python Scheduler + C++ ExecutionEngine | Native TP, PP, DP | 8× GPU LLaMA 3.1 70B: 50 × 2k-token requests in 2m29s (~800 tokens/sec) |
| SGLang ([`SGLang-vs-LLM/`](SGLang-vs-LLM/)) | Block-KV + Radix Tree variable-length prefix matching | CUDA Graph default + Async-Python loop; DeepSeek FP8 GEMM, NextN speculative, MLA | Native TP + MLA DP (1.5–1.9x decode gain); PP listed as not yet official when written | Later v0.5.8 added PP=2 as measured in Result 3 |
| ExLlamaV2 / llama.cpp | GPU-only EXL2 (ExLlamaV2) vs GGUF CPU/single-GPU (llama.cpp) | Direct generation loops | ExLlamaV2 native TP (`"tensor_parallel": 2`); llama.cpp no native TP | llama.cpp CPU-only on DeepSeek 236B: ~1 token/sec; ExLlamaV2 requires EXL2 weights |

Limits: the vLLM V1 1.7x figure and early alpha unsupported-feature list come from the 27 January 2025 vLLM release blog rather than a local benchmark; the `SGLang-vs-LLM/` PP status reflects the state at writing and was superseded by SGLang v0.5.8 in February 2026.

### Result 3: Multi-node Qwen3-235B-A22B-FP8 (4× H100) and Qwen3.5-122B-A10B-FP8 (2× H100)

<img src="Qwen3-Inference-Benchmark/images/architecture.png" width="900" alt="Multi-node TP=2 + PP=2 architecture on 2x Azure NC80adis_H100_v5 (4x H100 NVL, 376 GB VRAM): in Node 0 (head) and Node 1 (worker), two 94GB GPUs are joined by 600 GB/s NVLink for TP=2; Node 0 holds PP Stage 0 (layers 0-39), Node 1 holds PP Stage 1 (layers 40-79), and the two nodes pass pipeline traffic over Ethernet (~10 Gbps).">

Measured on 5–11 February 2026 across 2× Azure `NC80adis_H100_v5` (4× H100 NVL, 376 GB VRAM, `TP=2 + PP=2`, 1024 input → 1024 output streaming) in [`Qwen3-Inference-Benchmark/`](Qwen3-Inference-Benchmark/), plus a single-node 2× H100 NVL (`TP=2`) SGLang run in [`Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/`](Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/):

| Model and engine (date) | Single-request TPS | Peak throughput | Avg ITL | Stability and load validation |
|---|---:|---|---:|---|
| `Qwen3-235B-A22B-FP8` · SGLang v0.5.8.post1 (2026-02-11) | 70–75 t/s (70.1 @ C=1) | 1,320.4 t/s @ C=128 | 13.3 ms | 516/516 benchmark (0 fail), 1,196 customer requests in 11m22s (0% error), 5/5 Function Calling |
| `Qwen3-235B-A22B-FP8` · vLLM V1 v0.11.2 (2026-02-05) | 17.2 t/s | 610.4 t/s @ C=64 (553.0 before NCCL fix) | ~57 ms | Crashes or stalls at C≥128 (Ray compiled DAG bug, vllm #26899) |
| `Qwen3-235B-A22B-FP8` · vLLM V0 v0.10.1 (2026-02-06) | 6.8 t/s | 304.4 t/s @ ~C=30 | ~158 ms | 1,801 customer requests, 0 crashes, stable up to C=91 |
| `Qwen3.5-122B-A10B-FP8` · SGLang main (2× H100 NVL, TP=2) | 125.4 TPS (111.8 @ C=1 sweep) | 1,111.5 Tokens/s @ C=64 (1,004.8 @ C=512) | 8.0 ms | 516/516 stability, 5/5 Function Calling, 3-run median |

Limits: SGLang `PP>1` requires `--disable-radix-cache` and `NCCL_SOCKET_IFNAME=eth0`; `--kv-cache-dtype fp8_e4m3`, `--enable-mixed-chunk`, `--num-continuous-decode-steps 2`, and `NCCL_ALGO=Tree` failed under `PP>1`. vLLM V0 data came from customer production traffic rather than the synthetic sweep.

### Result 4: Single-node 2× H100 NVL prefill/decode disaggregation functional validation

<img src="Disaggregated-LLM-Inference/images/pd_vs_tp2_summary.png" width="900" alt="Bar charts of the 8B high-concurrency test (200 prompts at 20 req/s, 2x H100 NVL), TP=2 in blue against Dynamo PD in orange: under Average Metrics, where TP=2 wins, output 2259 vs 2179 tok/s, mean TTFT 25.3 vs 53.0 ms and mean E2E 849 vs 995 ms; under Tail Latency, where PD wins, P95 ITL 13.8 vs 8.2 ms (-41%) and P99 ITL 24.6 vs 11.8 ms (-52%).">

Measured on 20 April 2026 on Azure `NC80adis_H100_v5` (`2× H100 NVL 95830 MiB`, NV12 NVLink) with SGLang `0.5.10.post1` and NVIDIA Dynamo `1.0.1` + NIXL `1.0.1` (`1024` input / `256` output) in [`Disaggregated-LLM-Inference/`](Disaggregated-LLM-Inference/):

| Experiment (2026-04-20) | Baseline / TP=2 | Variant / PD 1P1D | Delta | Takeaway |
|---|---:|---:|---|---|
| Qwen3-8B high concurrency (200 @ 20 req/s) | 2259 tok/s, TTFT 25.3 ms, P99 ITL 24.6 ms | 2179 tok/s, TTFT 53.0 ms, P99 ITL 11.8 ms | -3.5% tok/s, +109% TTFT, -52% P99 ITL | TP=2 wins averages; PD cuts tail ITL |
| Qwen2.5-32B-Instruct (100 @ 10 req/s) | 966 tok/s, TTFT 130 ms, P99 ITL 201 ms | 830 tok/s, TTFT 355 ms, P99 ITL 31 ms | -14% tok/s, +173% TTFT, -85% P99 ITL | PD tail-latency benefit grows with model size |
| Qwen3-8B RadixAttention prefix cache (50 @ 5 req/s) | Cold TTFT 31.9 ms (flush 31.5 ms) | Warm TTFT 18.7 ms (P99 53.2 → 26.1 ms) | -41% mean TTFT, -51% P99 TTFT | Highest ROI on single node with zero extra GPUs |
| Qwen2.5-32B chunked prefill ON vs OFF (1 GPU) | ON: 749 tok/s, TTFT 369 ms, P99 ITL 680 ms | OFF: 618 tok/s, TTFT 1729 ms, P99 ITL 341 ms | -17% tok/s, 4.7x TTFT, -50% P99 ITL | Disabling chunked prefill severely hurts TTFT |
| Qwen2.5-32B FP8 KV vs BF16 KV (1 GPU) | BF16: 749 tok/s, TTFT 369 ms | FP8 (`fp8_e5m2`): 741 tok/s, TTFT 393 ms | -1% tok/s, +6% TTFT | No speed gain at 1024-token context |

Limits: single-node NVLink validation only; TP=2 used `--backend sglang` while Dynamo PD only exposes OpenAI-compatible `--backend sglang-oai-chat` (estimated 5–20 ms API overhead).

### Result 5: High-concurrency short-generation stability on Qwen3-Reranker-0.6B

Measured on 22 September 2025 on Azure `NC40ads_H100_v5` (`H100 NVL 94GB`) in [`Qwen-Reranker/`](Qwen-Reranker/) (`server.py` forces `VLLM_USE_V1=0` + FA2):

```text
[Concurrency 8, 80 requests]   TPS: 15.32, Docs/s: 765.92, Tokens/s: 24800.63 | Success: 100.0% | Avg: 516.16 ms, P95: 528.6 ms
[Concurrency 16, 160 requests] TPS: 15.07, Docs/s: 753.26, Tokens/s: 22688.26 | Success: 100.0% | Avg: 1055.31 ms, P95: 1277.12 ms
[Concurrency 32, 320 requests] TPS: 15.22, Docs/s: 760.84, Tokens/s: 25761.95 | Success: 100.0% | Avg: 2054.32 ms, P95: 2316.28 ms
[Concurrency 64, 640 requests] TPS: 15.00, Docs/s: 749.91, Tokens/s: 22887.34 | Success: 97.97% (627/640) | Avg: 3486.57 ms
[Concurrency 128, 1280 reqs]   TPS: 13.97, Docs/s: 698.38, Tokens/s: 21677.83 | Success: 91.72% (1174/1280) | P95: 17776.8 ms
```

In the earlier un-dumped run in the same README, C=16 peaked at 792.76 Docs/s (15.86 TPS, 100.0% success). Production throughput above ~800 documents/s requires horizontal multi-instance scaling rather than pushing a single instance past C=32.

### Result 6: OpenAI OSS MXFP4 MoE serving and fine-tuning on Azure

Measured in August 2025 in [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/) for `gpt-oss-20b` (24 layers, 21B total / 3.6B active, 32 experts) and `gpt-oss-120b` (36 layers, 117B total / 5.1B active, 128 experts):

| Model and Azure VM | Engine and test load | Throughput | Latency / TTFT | Notes |
|---|---|---|---|---|
| `gpt-oss-20b` · NC H100 GPU VM | vLLM, 2000 req, C=256, `max_tokens=256` | 7645.2 tok/s (29.9 req/s) | p50 TTFT 2.271 s, p99 3.775 s | Wall time 66.89 s |
| `gpt-oss-120b` · NC H100 GPU VM | vLLM, 2000 req, C=256, `max_tokens=128` | 4215.6 tok/s (32.9 req/s) | p50 TTFT 3.363 s, p99 4.800 s | Wall time 60.73 s on 1× 80GB+ H100 |
| `gpt-oss-20b` · NV A10 GPU VM | Ollama (MXFP4) | 45~55 tokens/s | TTFT < 1s | Also tested on AKS Spot VM (KAITO) |
| `gpt-oss-20b` · Azure CPU VM | CPU inference | < 10 tokens/s | not recorded | Functional fallback only |

Limits: LoRA fine-tuning (`OAI-OSS-on-Azure/fine-tune-transfomers.ipynb`, 1,000 rows of `HuggingFaceH4/Multilingual-Thinking`, `r=8`, `lora_alpha=16`, ~18 min on H100) requires `Mxfp4Config(dequantize=True)`; directly quantizing FP16 GGUF to MXFP4-MoE GGUF fails, as documented in the bad-case vs good-case sections of [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/).

### Result 7: Microsoft Fara-7B Computer Use Agent deployment and HITL validation

Measured on 27 November 2025 (serving and 6 web tasks) and 12 December 2025 (Magentic-UI HITL) on Azure `NC40ads_H100_v5` in Korea Central in [`Fara-7B-Azure-Demo/`](Fara-7B-Azure-Demo/):

| Metric or validation item | Measured value / outcome | Condition / requirement |
|---|---|---|
| VRAM usage on H100 94GB | 87GB / 95GB (91%) | `vllm serve` with `--max-model-len 32768 --gpu-memory-utilization 0.9`, port 5000 |
| Latency and GPU temperature | 2–5 s/step, 1–3 min/task; ~40°C idle, ~55–65°C inference | A100 40GB minimum (`--max-model-len 8192`); A10 24GB insufficient |
| 6 web automation demo cases | 6/6 succeeded (Tesla Model Y `$37,490`, Azure NC A100 v4 `$3.673/hr`, Beijing Housing Portal, form auto-fill, GitHub Fara repo, usa.gov) | Firefox + `Xvfb :99`, 11 `computer_use` actions |
| Magentic-UI interactive HITL | Paused on `pause_and_memorize_fact` at Microsoft `$483.47`, resumed on user redirect, found NVIDIA `$180.93` | Requires 3 patches in `_fara_web_surfer.py` and `connection.py` |

Limits: anti-scraping sites (Zillow, Realtor) block requests, frequent Bing queries trigger captchas, and `Fara-7B` refuses operations involving real personal data.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests of step 1 | your machine (Python 3.13 on Windows) | under 1 second | no Azure charge |
| Result 1: Eager, batch-size, CUDAGraph and 3-run benchmarks of `Qwen2.5-0.5B-Instruct`, 2–3 January 2026 | 1 × A100 80GB PCIe, 1 × H100 NVL or 1 × RTX Pro 6000 Blackwell (MIG enabled); Azure NC A100 v4, `NC40ads_H100_v5` and NC RTX Pro 6000V6 BSE series | not recorded | H100: 6.98 USD per hour (East US); A100 and RTX Pro 6000: VM size not recorded |
| Result 1: `Qwen3-32B-FP8` FA2 vs FlashInfer sweep, concurrency 1 to 512, 5 February 2026 | Azure `Standard_NC40ads_H100_v5`, 1 × H100 NVL 94 GB | not recorded | 6.98 USD per hour (East US) |
| Step 4: kernel microbenchmark `fair_benchmark.py` | GPU and VM not recorded | not recorded | VM size not recorded |
| Result 2: vLLM batch inference of LLaMA 3.1 70B, 50 × 2k-token requests | 8 GPUs; GPU model and VM not recorded | 2 min 29 s | VM size not recorded |
| Result 3: `Qwen3-235B-A22B-FP8` benchmarks on SGLang, vLLM V1 and vLLM V0, 5–11 February 2026 | 2 × Azure `NC80adis_H100_v5`, 4 × H100 NVL | not recorded | 27.92 USD per hour for the 2 VMs (East US) |
| Result 3: the customer engineering team's load test on SGLang, 1,196 requests, 11 February 2026 | the same 2 × `NC80adis_H100_v5` | 11 min 22 s | 5.29 USD (East US) |
| Result 3: `Qwen3.5-122B-A10B-FP8` SGLang benchmark | 1 × Azure `NC80adis_H100_v5`, 2 × H100 NVL | not recorded | 13.96 USD per hour (East US) |
| Result 4: PD disaggregation suites `run_8b.sh` and `run_32b.sh`, 20 April 2026 | Azure `NC80adis_H100_v5`, 2 × H100 NVL | not recorded | 13.96 USD per hour (East US) |
| Result 5: `Qwen3-Reranker-0.6B` stress test, 22 September 2025 | Azure `NC40ads_H100_v5`, 1 × H100 NVL 94 GB | not recorded | 6.98 USD per hour (East US) |
| Result 6: `gpt-oss-20b` vLLM benchmark, 2,000 requests at C=256 | Azure NC H100 VM, 1 × H100 NVL | 66.89 s | VM size not recorded |
| Result 6: `gpt-oss-120b` vLLM benchmark, 2,000 requests at C=256 | Azure NC H100 VM, 1 × H100 NVL | 60.73 s | VM size not recorded |
| Result 6: `gpt-oss-20b` on Ollama | Azure NV A10 VM with 2 × A10-24Q (the test used one), and Azure `Standard_D16ls_v5` (CPU) | not recorded | A10 VM size not recorded; `Standard_D16ls_v5` is not in the GPU price list used here |
| Result 6: `gpt-oss-20b` on AKS with KAITO | 1 Spot GPU node `Standard_NC24ads_A100_v4` in Southeast Asia (defaults of the AKS deploy script) | not recorded | Spot price not recorded; 4.775 USD per hour at the pay-as-you-go list price (Southeast Asia) |
| Result 6: LoRA fine-tuning of `gpt-oss-20b`, 1,000 rows, 1 epoch | 1 GPU; the notebook is written for 1 × H100 80 GB; VM size not recorded | 1,055.7 s (17.6 min) | VM size not recorded |
| Result 7: `Fara-7B` serving and 6 web tasks, 27 November 2025 | Azure `NC40ads_H100_v5`, Korea Central | 1 to 3 min per task (2 to 5 s per step) | 0.16 to 0.47 USD per task (Korea Central) |
| Result 7: Magentic-UI HITL test, 12 December 2025 | Azure `NC40ads_H100_v5`, Korea Central | not recorded | 9.423 USD per hour (Korea Central) |

Where these come from: the offline-test time was measured on 8 December 2026 (`Ran 19 tests in 0.120s`, 0.25 s wall clock). The other times are the ones this folder records: 2 min 29 s in the benchmark table of [`docs/EXPLANATION.md`](docs/EXPLANATION.md); 11 min 22 s in the customer load test of [`Qwen3-Inference-Benchmark/README.md`](Qwen3-Inference-Benchmark/README.md); 66.89 s and 60.73 s in the stress-test output of [`OAI-OSS-on-Azure/readme.md`](OAI-OSS-on-Azure/readme.md); 1,055.7 s in `train_runtime` of [`OAI-OSS-on-Azure/fine-tune-transfomers.ipynb`](OAI-OSS-on-Azure/fine-tune-transfomers.ipynb); the per-task and per-step times in Performance Data of [`Fara-7B-Azure-Demo/README.md`](Fara-7B-Azure-Demo/README.md). Only the Fara-7B chapter and the AKS deploy script in `OAI-OSS-on-Azure/readme.md` name a region, so the other prices use East US. The `results/*.json` files keep only the generation time of each run (0.85 to 12.36 s), not model loading. The example log in `docs/EXPLANATION.md` shows 2 min 22 s for the concurrency-512 step of the FA2 sweep, but its request count (512) differs from what `scripts/bench_0112.py` sends at that concurrency (1,024), so it is not counted as a measured time. The 122B chapter says its server takes about 10 minutes to start, and `run_32b.sh` waits up to 720 s for a 32B server; neither is a logged time. Prices come from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026). The figures leave out storage, network, idle VM time and model downloads.

## Steps

Start with the offline tests on any machine, then run only the GPU steps that match the Azure VM you have.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse checkout this folder and run the 19 offline tests | `git clone`, `python -m unittest discover -s tests -v` | < 10 seconds |
| 2 | Azure GPU VM (A100 / H100 / RTX Pro 6000) | run the FlashInfer vs FlashAttention Eager, batch-sweep, CUDAGraph, and robustness scripts | `python scripts/benchmark_vllm.py`, `scripts/benchmark_batch_sweep.py`, `scripts/benchmark_advanced.py`, `scripts/robust_test.py` | not recorded |
| 3 | Azure `NC40ads_H100_v5` (1× H100 NVL) | start Docker `vllm/vllm-openai:v0.11.2` for `Qwen3-32B-FP8` and benchmark FA2 vs FlashInfer | `docker run ... vllm/vllm-openai:v0.11.2`, `python3 scripts/bench_0112.py` | ~30 s warmup + benchmark (total not recorded) |
| 4 | Azure GPU VM with `flash-attn` and `flashinfer` | run the isolated paged-attention kernel microbenchmark (`page_size=256`) | `python fair_benchmark.py` | not recorded |
| 5 | Azure `NC80adis_H100_v5` (2× H100 NVL) | run the 8B and 32B SGLang / NVIDIA Dynamo PD functional validation suites | `bash Disaggregated-LLM-Inference/scripts/run_8b.sh`, `bash Disaggregated-LLM-Inference/scripts/run_32b.sh` | ~10 min cold start for 32B (full suite not recorded) |
| 6 | Azure GPU VM (chapter-specific) | run Qwen3.5-122B SGLang bench, Qwen-Reranker server/client, or Fara-7B vLLM + Streamlit | see step 6 commands below | ~10 min startup for 122B; 1–3 min per Fara-7B task |

Prerequisites:

- **Offline tests (Step 1).** Python 3 standard library only; tested with Python 3.13 on Windows ([docs/TESTING.md](docs/TESTING.md#offline-tests)). No GPU, no Azure account, no third-party packages.
- **Attention benchmarks (Steps 2–4).** NVIDIA A100 80GB (SM80), H100 NVL 94GB (SM90), or RTX PRO 6000 Blackwell 96GB (SM120); Python 3.11+, CUDA 12.4/12.8; packages listed in [`requirements.txt`](requirements.txt) (`vllm>=0.10.2`, `torch>=2.5.0`, `flashinfer>=0.5.3`, `flash-attn>=2.8.0`). For `Qwen3-32B-FP8` on vLLM 0.11.2, use Docker instead of `pip install`.
- **Chapter workloads (Steps 5–6).** `Disaggregated-LLM-Inference/`: 2× H100 NVL (`NC80adis_H100_v5`), SGLang `0.5.10.post1`, `ai-dynamo 1.0.1`, `nixl 1.0.1`, NATS, etcd. `Qwen3-Inference-Benchmark/`: 2× `NC80adis_H100_v5` (4× H100 NVL) for 235B or 1× `NC80adis_H100_v5` for 122B. `Qwen-Reranker/` and `Fara-7B-Azure-Demo/`: 1× `NC40ads_H100_v5`. `OAI-OSS-on-Azure/`: NV A10, CPU VM, or NC H100.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/vLLM-Architecture-and-Inference-Engines
cd Deep-Learning/vLLM-Architecture-and-Inference-Engines

python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 19 tests in <n>s

OK
```

### 2. Run the FlashInfer vs FlashAttention vLLM benchmarks

Install dependencies from [`requirements.txt`](requirements.txt), then run [`scripts/benchmark_vllm.py`](scripts/benchmark_vllm.py), [`scripts/benchmark_batch_sweep.py`](scripts/benchmark_batch_sweep.py), [`scripts/benchmark_advanced.py`](scripts/benchmark_advanced.py), and [`scripts/robust_test.py`](scripts/robust_test.py):

```bash
pip install -r requirements.txt

python scripts/benchmark_vllm.py --model Qwen/Qwen2.5-0.5B-Instruct --output results_eager.json
python scripts/benchmark_batch_sweep.py --quick --output batch_sweep.json
python scripts/benchmark_advanced.py --output advanced.json
python scripts/robust_test.py --output robust.json
```

Expected output shape from `scripts/benchmark_vllm.py`:

```text
=== Summary ===
FlashInfer:     <n> tok/s
FlashAttention: <n> tok/s
Winner: FlashAttention (+<p>%)
```

### 3. Benchmark Qwen3-32B-FP8 on H100 NVL with vLLM 0.11.2 Docker

Start `vllm/vllm-openai:v0.11.2` on port 8088 (default `FLASH_ATTN`, or pass `-e VLLM_ATTENTION_BACKEND=FLASHINFER` for the FlashInfer run), wait 30 seconds for warmup, and run [`scripts/bench_0112.py`](scripts/bench_0112.py) (or [`scripts/full_bench.py`](scripts/full_bench.py) for single-request plus concurrency sweeps):

```bash
curl http://localhost:8088/v1/models
python3 scripts/bench_0112.py --url http://localhost:8088 --model /models/Qwen3-32B-FP8
```

Expected output excerpt (from the 5 February 2026 FA2 run):

```text
[2026-02-05 10:17:45] Completed 512 requests
[2026-02-05 10:17:45] Results:
  - QPS: 6.22
  - TTFT: 1116.3 ms
  - Throughput: 4022.6 tokens/sec
  - Total tokens: 524288
```

### 4. Run the kernel-level paged-attention microbenchmark

Run [`fair_benchmark.py`](fair_benchmark.py) (both FlashAttention-2 and FlashInfer configured at `BATCH_SIZE=32`, `SEQ_LEN=512`, `PAGE_SIZE=256`, `WARMUP_ITERS=10`, `BENCHMARK_ITERS=100`):

```bash
python fair_benchmark.py
```

Expected output shape:

```text
============================================================
RESULTS SUMMARY
============================================================
FA2 Paged:       <n> ms, <m> GB
FlashInfer Paged: <n> ms, <m> GB
```

### 5. Run the 2× H100 NVL PD disaggregation validation scripts

After completing the environment setup in [`Disaggregated-LLM-Inference/`](Disaggregated-LLM-Inference/), run the 8B and 32B validation suites:

```bash
bash Disaggregated-LLM-Inference/scripts/run_8b.sh
bash Disaggregated-LLM-Inference/scripts/run_32b.sh
```

Expected output terminator:

```text
========== 8B All Done ==========
========== 32B All Done ==========
```

### 6. Run chapter-specific serving validations

Follow each chapter README for full environment setup, then launch its recorded entry command:

```bash
# Qwen3.5-122B-A10B-FP8 (2x H100 NVL, TP=2, SGLang on port 8000)
python3 Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/scripts/sglang_bench_122b.py --url http://localhost:8000 --mode all --max-concurrency 512 --runs 3

# Qwen3-Reranker-0.6B (1x H100 NVL, VLLM_USE_V1=0 in server.py)
python Qwen-Reranker/server.py
python Qwen-Reranker/client.py

# Fara-7B vLLM server (1x H100 NVL, port 5000)
vllm serve ./model_checkpoints/fara-7b --port 5000 --dtype auto --max-model-len 32768 --gpu-memory-utilization 0.9 --served-model-name microsoft/Fara-7B --trust-remote-code
```

Expected verification lines: `Qwen3.5-122B` reports `Function Calling: 5/5` and `Stability: 516/516`; `Qwen-Reranker/client.py` prints `Docs/s: ~765-792` and writes `h100_reranker_test_results_<timestamp>.csv`; `Fara-7B` answers `curl http://localhost:5000/v1/models` with `microsoft/Fara-7B`. For `gpt-oss-20b` / `gpt-oss-120b` commands and the LoRA notebook, see [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/).

### If a step stops

| You see | Do |
|---|---|
| `ERROR: Cannot install vllm==0.11.2 because: huggingface_hub 0.32.0 requires transformers>=4.45.0` | Use the official pre-locked container `vllm/vllm-openai:v0.11.2` instead of `pip install vllm==0.11.2` |
| `flash-attn: NOT INSTALLED` or `flashinfer: NOT INSTALLED` in `fair_benchmark.py` | Install GPU-matching packages from `requirements.txt`; Blackwell SM120 may require `flashinfer>=0.6.0rc2` built from source |
| Throughput drops 2–2.5x below CUDAGraph numbers | Remove `enforce_eager=True` for production runs; eager mode disables CUDAGraph capture |
| `Warmup failed!` or `Concurrency=<n> failed` in `scripts/bench_0112.py` | Check `curl http://localhost:8088/v1/models` and pass the exact served model ID to `--model` |
| vLLM V1 (`v0.11.2`) crashes or stalls at C≥128 with `PP>1` (`_accelerator_group` / Ray compiled DAG error) | Downgrade to `vLLM v0.10.1` with `VLLM_USE_V1=0` (note `VLLM_USE_V1=0` is a no-op in v0.11+) or switch to SGLang |
| Multi-node Azure startup hangs or throughput drops ~10% | Set `NCCL_SOCKET_IFNAME=eth0` and `NCCL_IB_DISABLE=1` so NCCL avoids `docker0` |
| SGLang `PP>1` fails with `AssertionError: not compatible with PP` or NCCL CUDA-graph error | Pass `--disable-radix-cache` and remove `--enable-mixed-chunk`, `--kv-cache-dtype fp8_e4m3`, `--num-continuous-decode-steps 2`, and `NCCL_ALGO=Tree` |
| `Qwen3-Reranker-0.6B` aborts with `SIGABRT` (`assert(!_current_out)`) under high concurrency | Keep `VLLM_USE_V1=0` (as in `Qwen-Reranker/server.py`), cap concurrency at C=8–32 per instance, and scale out horizontally |
| `ERROR: not ready after <t>s` in `Disaggregated-LLM-Inference/scripts/run_8b.sh` or `run_32b.sh` | Inspect `/tmp/sglang.log`, `/tmp/prefill.log`, and `/tmp/decode.log`; 32B cold start takes ~10 minutes (`WAIT=720`) |
| `Fara-7B` runs out of VRAM on 24GB GPU or Magentic-UI exits instead of pausing on `pause_and_memorize_fact` | Use A100 40GB (`--max-model-len 8192`) or H100 80GB+ (`--max-model-len 32768`), and apply the 3 patches in [`Fara-7B-Azure-Demo/`](Fara-7B-Azure-Demo/) |
