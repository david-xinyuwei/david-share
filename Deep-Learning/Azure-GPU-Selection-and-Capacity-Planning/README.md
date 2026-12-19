# Azure NVIDIA GPU Selection, Memory Estimation and Capacity Planning

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD)
[![Scope: H100 · H200 · A100 · RTX PRO 6000 · A10](https://img.shields.io/badge/GPUs-H100%20%7C%20H200%20%7C%20A100%20%7C%20RTX%20PRO%206000%20%7C%20A10-76B900)](#results)
[![Chapters: 5](https://img.shields.io/badge/Chapters-5-2E7D32)](#purpose)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

Author: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer · [中文](README_CN.md)

## Purpose

Choosing an Azure NVIDIA GPU VM for an open model requires answering three linked questions before allocating hardware: which GPU architecture and VM SKU fit the precision and hardware units you need, how much VRAM the weights, activations and KV cache take, and how many GPUs and what parallelism meet your latency and throughput targets. This topic folder puts the three chapters together so each stage stays in one place, a fourth chapter asks the same selection and capacity questions for real-time robot simulation, and a fifth for training end-to-end driving models:

1. Which Azure NVIDIA GPU VM fits a workload across H100 NVL (94 GB HBM3), A100 PCIe (80 GB HBM2e), RTX PRO 6000 Blackwell Server Edition (96 GB GDDR7) and A10 (24 GB GDDR6), and what does FP8 measure on Blackwell? See [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/).
2. Given a model, workload shape and latency SLO, how do you generate reproducible ND/NC H100 and H200 capacity rankings on CPU with NVIDIA AIConfigurator? See [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/).
3. How do you estimate inference and training GPU memory consumption across FP32, FP16, INT8 and INT4 from CLI, Streamlit or notebook before provisioning a VM? See [LLM-Memory-Estimation](LLM-Memory-Estimation/).
4. Real-time robot simulation with NVIDIA Isaac Sim, as a sizing guide: what a 30 FPS line means, why Isaac Sim runs on NCv6's RTX PRO 6000 and not on H100, and how many robots one Azure GPU VM simulates in real time. See [Isaac-Sim-Real-Time-Simulation-on-NCv6](Isaac-Sim-Real-Time-Simulation-on-NCv6/).
5. Training end-to-end driving models such as UniAD: what DDP and tensor parallelism exchange, run on CPU with a four-pixel example, which of its operations are limited by memory bandwidth on each GPU, and A100, H100 or H200 from the specifications. See [Driving-Model-Training-Memory-Bandwidth-and-DDP](Driving-Model-Training-Memory-Bandwidth-and-DDP/).

Jump to [Results](#results) for the headline figures from each chapter, or [Steps](#steps) to run the sizing and verification commands locally. For AMD Instinct GPUs on Azure, see [Azure-AMD-MI300X-Guide](../Azure-AMD-MI300X-Guide/).

<img src="OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/images/configuration-problem.png" width="900" alt="Capacity planning as one constrained search: model, workload, service objectives and platform go into a configuration search that checks memory feasibility, serving mode and parallelism, batch, worker and replica shape, and predicted latency and throughput, and returns GPU capacity, topology and ranked candidate configurations.">

What the figure shows: GPU sizing as one constrained search; the title reads "Capacity is a constrained search, not a model lookup". On the left, four inputs are fixed together: the model (architecture and precision, context and KV-cache behavior), the workload (ISL, OSL and prefix; request rate, concurrency and bursts), the service objectives (TTFT, TPOT and latency; goodput and error limits) and the platform (GPU, topology and inference backend). The configuration search in the middle checks memory feasibility, serving mode and parallelism, and batch, worker and replica shape, predicts latency and throughput, and ranks the candidates under the declared constraints. On the right it returns the GPU capacity (the minimum modeled scale plus an explicit reserve), the topology (Aggregated or Disaggregated serving; TP, PP, DP and EP) and the candidates with predicted metrics and generated configurations. In this folder, Chapter 1 covers the platform and precision inputs, Chapter 3 estimates the memory side by formula, and Chapter 2 runs the search itself with NVIDIA AIConfigurator. It is an original explanatory diagram. Chapter 2 uses it as Figure 1.

Three things to know before you start:

- Chapters 1 to 3 were standalone projects until 2026-12-07 and keep their own README, scripts, evidence and commit dates (Chapters 4 and 5 were written for this folder on 2026-12-18 and 2026-12-19); versions and SKU availability reflect the dates recorded in each chapter (from 2025-12 in [benchmark.py](NC-RTX-Pro-6000V6-BSE-Benchmark/benchmark.py) to 2026-08 in the [Chapter 2 run log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/01-support.log); Chapter 3 records no date).
- Chapter 1 reports measured Azure GPU VM benchmarks (for example RTX PRO 6000 BSE FP8 vs BF16 on 2026-01-04); Chapter 2 reports CPU-offline predictions from NVIDIA AIConfigurator 0.11.0 (`SILICON` mode), not live model serving; Chapter 3 is a formula-based estimator; Chapter 4 explains NVIDIA's Isaac Sim documentation, source code and benchmark numbers with arithmetic and a test plan, and did not run Isaac Sim; Chapter 5 runs a small training and inference example on CPU and works out GPU memory and memory bandwidth from NVIDIA's specifications and UniAD's documentation, code and checkpoint, without a GPU.
- Capacity and memory numbers change with model quantization, sequence length, batch size and engine version; verify against current Azure VM specs and engine releases before production sizing.

## Results

Five results, one per chapter:

1. [Hardware comparison and Blackwell FP8 benchmark](#result-1-hardware-comparison-and-blackwell-fp8-benchmark): on NVIDIA RTX PRO 6000 Blackwell (96 GB GDDR7, vLLM 0.13.0rc2+cu130, CUDA 13.0, measured 2026-01-04), pre-quantized FP8 raised single-request prefill throughput by +65.4% (9,860 to 16,309 tok/s) and 50-concurrent decode throughput by +25.8% (1,777 to 2,235 tok/s) over BF16.
2. [Workload-driven capacity planning with AIConfigurator](#result-2-workload-driven-capacity-planning-with-aiconfigurator): under NVIDIA AIConfigurator 0.11.0 in CPU `SILICON` mode, keeping the same model and GPU budget while changing the workload between long-context coding-agent and short-context chat changed predicted per-GPU throughput by 4.75x.
3. [Formula-based LLM memory estimator](#result-3-formula-based-llm-memory-estimator): `LLM-Memory-Estimation` computes parameter, activation and KV-cache memory across FP32, FP16, INT8 and INT4 via CLI (`src/cli_estimator.py`), Streamlit web app (`src/web_estimator.py`) and Azure App Service deployment scripts, verified by `test_setup.py`.
4. [Isaac Sim real-time simulation on NCv6](#result-4-isaac-sim-real-time-simulation-on-ncv6): at 30 FPS each Isaac Sim frame has 33.3 ms; Isaac Sim needs RT Cores, so A100 and H100 are not supported and NCv6's RTX PRO 6000 is the Azure choice; NVIDIA measured one full-sensor Nova Carter robot at 37.30 FPS on one server RTX PRO 6000 (Isaac Sim 6.2 documentation) and states that four such robots are feasible with 4 or 8 GPUs. Isaac Sim was not run on Azure.
5. [End-to-end driving model training](#result-5-end-to-end-driving-model-training): from A100 to H100, dense BF16 compute grows 3.2 times and memory bandwidth 1.6 times; UniAD's weights, gradients and AdamW states take at most 1.6 GB of its about 50 GB per GPU, which grows by about 10 GB per camera frame kept for the backward pass, and in BF16 the linear layers of its BEV encoder (128 and 170 FLOPs per byte) fall under H100's line of 295. Arithmetic on published numbers; no GPU was used.

Where they come from: all figures and configurations come directly from the three chapter folders moved here unchanged on 2026-12-07 — [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/), [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) (with its `evidence/` artifacts), and [LLM-Memory-Estimation](LLM-Memory-Estimation/). Chapter 4's figures come from NVIDIA's Isaac Sim documentation and source, Microsoft Learn and the Azure Retail Prices API, each listed with its source in [Isaac-Sim-Real-Time-Simulation-on-NCv6/evidence/summary.json](Isaac-Sim-Real-Time-Simulation-on-NCv6/evidence/summary.json). Chapter 5's numbers come from its CPU runs of 19 December 2026, NVIDIA's product pages and UniAD's documentation, code and checkpoint, quoted in [Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/sources.json](Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/sources.json) and computed into [Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/summary.json](Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/summary.json).

### Result 1: Hardware comparison and Blackwell FP8 benchmark

[NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) compares six GPU hardware units across H100 NVL (94 GB HBM3), A100 PCIe (80 GB HBM2e), RTX PRO 6000 BSE (96 GB GDDR7) and A10 (24 GB GDDR6), and benchmarks BF16 against pre-quantized FP8 on RTX PRO 6000 Blackwell on 2026-01-04:

| Scenario | BF16 | FP8 Pre-quant | FP8 vs BF16 |
|---|---:|---:|---:|
| Prefill Single | 9,860 tok/s | 16,309 tok/s | +65.4% |
| Prefill 50 Concurrent | 12,250 tok/s | 19,461 tok/s | +58.9% |
| Decode Single | 44 tok/s | 48 tok/s | +10.6% |
| Decode 50 Concurrent | 1,777 tok/s | 2,235 tok/s | +25.8% |

Scope boundary: runtime FP8 (`--quantization fp8`) was not supported on Blackwell SM120 in vLLM 0.13.0rc2; only pre-quantized FP8 weights ran.

### Result 2: Workload-driven capacity planning with AIConfigurator

[OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) pins NVIDIA AIConfigurator `0.11.0` (`614b9c8c8725332533616786e2eb049df48935f0`) and evaluates Qwen3-32B (H200, TensorRT-LLM database) and Qwen3-235B (H100, vLLM database) offline on CPU. Per-GPU throughput varied by 4.75x under the same model and GPU budget when workload shape changed from long-context coding-agent to short-context chat. All logs, Top-N CSVs, Pareto tables and SHA-256 verification scripts sit under `OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/`.

Scope boundary: outputs are AIConfigurator performance-database predictions rather than live GPU server measurements, and AIConfigurator profiles cover NVIDIA platforms only.

### Result 3: Formula-based LLM memory estimator

[LLM-Memory-Estimation](LLM-Memory-Estimation/) breaks down model weights, optimizer states, gradients, activations, vLLM KV cache and DeepSpeed ZeRO memory savings, and ships a CLI estimator, a Streamlit UI (`streamlit>=1.28.0`) and an Azure App Service deployment path (`azure.yaml`).

Scope boundary: formula estimates do not replace engine-specific profiling for CUDA graphs, allocator fragmentation or MoE routing buffers.

### Result 4: Isaac Sim real-time simulation on NCv6

[Isaac-Sim-Real-Time-Simulation-on-NCv6](Isaac-Sim-Real-Time-Simulation-on-NCv6/) carries one example through NVIDIA's documentation and the Isaac Sim v6.0.0 source: three Nova Carter robots with NVIDIA's full sensor set, and a frame that takes 40 ms. That frame is 25 FPS against a 33.3 ms budget; physics then needs 2.4 steps of 16.7 ms to keep up, so the run is either slow motion (real-time factor 0.42) or catches up at a lower frame rate. Isaac Sim requires RT Cores, which A100 and H100 lack; `Standard_NC144lds_xl_RTXPRO6000BSE_v6` gives one whole 96 GB RTX PRO 6000 and 144 vCPUs at USD 7.15 to 7.70 per hour (Linux pay-as-you-go, 18 December 2026). NVIDIA's ROS 2 benchmark ran one full-sensor robot at 37.30 FPS on one server GPU (Isaac Sim 6.2 documentation) and states that four full-sensor robots are feasible with 4 or 8 GPUs; once the GPUs keep up, the chapter infers that NCv6 is most likely limited by single-core CPU speed.

Scope boundary: no Isaac Sim frame rate was measured on Azure; the chapter's Step 4 is the test that would measure three robots on one NC144lds_xl, and its `frame_budget.py` reproduces the arithmetic offline.

### Result 5: End-to-end driving model training

[Driving-Model-Training-Memory-Bandwidth-and-DDP](Driving-Model-Training-Memory-Bandwidth-and-DDP/) carries one small example, four camera pixels in and a steering angle out, through training on one process, DistributedDataParallel on two, tensor parallelism, ONNX export, ONNX Runtime inference and INT8, all run on CPU on 19 December 2026: the two DDP processes compute different gradients, [20.0, 0.0, -10.0, 0.0] and [0.0, 10.0, 0.0, -20.0], and the all-reduce averages them to the single-process gradient [10.0, 5.0, -5.0, -10.0]. It then counts UniAD's released stage-1 checkpoint (100,064,714 numbers, at most 1.6 GB for weights, gradients and AdamW states against about 50 GB per GPU in UniAD's documentation) and compares training operations with each GPU's line of dense BF16 TFLOPS over memory bandwidth: 153 FLOPs per byte for A100, 295 for H100 and 206 for H200. A BF16 training step that runs about 1.6 times faster on H100 than on A100 is limited by memory bandwidth; near 3.2 times, by compute.

Scope boundary: no GPU was used and no training step was timed or profiled; the memory-bandwidth conclusion is arithmetic on published numbers, which `roofline.py` reproduces offline.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Chapter 1: BF16 against FP8 benchmark of Qwen2.5-14B-Instruct with vLLM, 3 and 4 January 2026 | NVIDIA A100 80GB PCIe; NVIDIA H100 NVL; NVIDIA RTX PRO 6000 Blackwell DC-4-96Q vGPU (96 GB partition); VM sizes not recorded | not recorded; the result files keep each run's start time and the times of the measured requests | no price: VM sizes not recorded |
| Chapter 1: full SFT of Qwen/Qwen3-8B-Base in BF16 | H100 NVL, RTX 6000 and A100 PCIe; VM sizes not recorded | 19.74 min (H100 NVL), 25.14 min (RTX 6000), 36.98 min (A100 PCIe) | no price: VM sizes not recorded |
| Chapter 1: network and GPU-to-GPU bandwidth tests | Azure Standard_NC256ds_xl_RTXPRO6000BSE_v6 | not recorded | 12.76 USD per hour (East US; the chapter names no region) |
| Chapter 1: other GPU tests (LLM inference with guidellm, NVFP4, tensor parallelism, SGLang, FP32, FLUX, Blender, NVENC) | RTX PRO 6000 Blackwell, H100 NVL, A100 PCIe and A10, as each test lists; VM sizes not recorded | not recorded per test; the NVFP4 test processed 102,400 input and 25,600 output tokens in 9.22 s with NVFP4 and 12.75 s with FP8 | no price: VM sizes not recorded |
| Chapter 2: Qwen3-32B-FP8 on H200 SXM, support check and recommendation, 31 August 2026 | Linux x86_64 host (identity redacted), Ubuntu 24.04, Python 3.11.15, CPU only | support check 1 s; first recommendation 14 s, exit 1 (plotext 6.0.0); rerun 15 s, of which the search took 12.10 s | no price: no GPU, host size not recorded |
| Chapter 2: Qwen3-235B-A22B-FP8 on H100 SXM, feasibility, minimum worker and 50 req/s capacity | Linux x86_64 host (identity redacted), Python 3.11.15, CPU only | 2-GPU check 6 s, exit 1 as expected; 4-GPU search 9.39 s; 50 req/s search 19.23 s; the 4-GPU search under GNU time 12.27 s wall clock, 496,100 KiB peak memory | no price: no GPU, host size not recorded |
| Chapter 2: Qwen3-235B-A22B-FP8 on H100 SXM, coding-agent and chat workloads | Linux x86_64 host (identity redacted), Python 3.11.15, CPU only | search 11.77 s (coding agent, 16 GPUs), 11.79 s (coding agent, 32 GPUs), 19.92 s (chat, 16 GPUs) | no price: no GPU, host size not recorded |
| Chapter 3: vLLM memory test of Phi3 Mini 4K, `gpu_memory_utilization` 0.2 and not set | H100; VM size not recorded | prefill latency 9.96 s and decode latency 9.27 s in total (first test); 9.96 s and 9.26 s (second test) | no price: VM size not recorded |
| Chapter 3: CLI memory estimator (`src/cli_estimator.py`) | your machine, CPU | not recorded; interactive | no Azure charge |
| Chapter 3: optional web app deployment to Azure App Service with `azd up` | Azure App Service plan B1 (Basic, Linux), Application Insights and Log Analytics, as `infra/main.bicep` defines | not recorded | no price: App Service is not a VM size in the price table |
| Chapter 4: reading NVIDIA's Isaac Sim documentation and v6.0.0 source, and querying NCv6 sizes and prices, 11 to 18 December 2026 | our workstations and Azure CLI, no GPU | not recorded; each query about 1 minute | no charge |
| Chapter 4: NVIDIA's Nova Carter benchmark with three robots on one NC144lds_xl, the chapter's Step 4 (not run) | Azure Standard_NC144lds_xl_RTXPRO6000BSE_v6 | estimate, not measured: about 1 hour | 7.15 USD per hour (Spain Central) or 7.70 (Southeast Asia), Linux pay-as-you-go, read 18 December 2026 |
| Chapter 5: the six example programs, a new virtual environment and the UniAD checkpoint count, 19 December 2026 | a 32-vCPU machine, WSL2, Ubuntu 24.04, CPU only | 23 s for the six programs; 40 s for `pip install`; 19 s for the count | no Azure charge |
| Offline checks: `tests/` here, and the Chapter 2 validator and unit tests | your machine, CPU only; timed on Windows with Python 3.13.17 | hub tests under 1 second; Chapter 2 validator under 1 second; Chapter 2 unit tests under 6 seconds | no Azure charge |

Where these come from: the Chapter 1 times are in the [chapter README](NC-RTX-Pro-6000V6-BSE-Benchmark/README.md), sections [4.1 NVFP4 Quantization](NC-RTX-Pro-6000V6-BSE-Benchmark/README.md#41-nvfp4-quantization---blackwell-exclusive) and [5. SFT Full Fine-tuning Test](NC-RTX-Pro-6000V6-BSE-Benchmark/README.md#5-sft-full-fine-tuning-test); the VM size is in its [1. Network Configuration Test](NC-RTX-Pro-6000V6-BSE-Benchmark/README.md#1-network-configuration-test), and [results/](NC-RTX-Pro-6000V6-BSE-Benchmark/results/) holds the benchmark files. The Chapter 2 times are in the run logs: [01-support.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/01-support.log), [02-recommend-plotext6-failure.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/02-recommend-plotext6-failure.log) and [03-recommend-success.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/03-recommend-success.log) for Qwen3-32B; [01-two-gpu-infeasible.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/01-two-gpu-infeasible.log), [02-four-gpu-worker.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/02-four-gpu-worker.log), [03-capacity-50rps.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/03-capacity-50rps.log) and [04-cpu-memory-profile.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/04-cpu-memory-profile.log) for the Qwen3-235B capacity bundle; [coding-agent-16gpu.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/coding-agent-16gpu.log), [coding-agent-32gpu.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/coding-agent-32gpu.log) and [chat-16gpu.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/chat-16gpu.log) for the workload runs. The Chapter 3 times are in the section KV Cache in vLLM of the [LLM-Memory-Estimation](LLM-Memory-Estimation/) README, and the App Service resources in [infra/main.bicep](LLM-Memory-Estimation/infra/main.bicep). The offline checks were timed on 8 December 2026 with the Chapter 2 Git LFS files in place: the 6 hub tests, the Chapter 2 validator and the 10 Chapter 2 unit tests passed (the test that checks an unchanged copy now also copies this folder's README pair, which the chapter README links to). The price is the Linux pay-as-you-go list price from the Azure Retail Prices API, read on 8 December 2026. The figures leave out storage, network traffic, idle time, VM creation and deletion, model downloads and the App Service charges. The Chapter 4 price was read from the same API on 18 December 2026 ([retail_prices_20261218.json](Isaac-Sim-Real-Time-Simulation-on-NCv6/evidence/retail_prices_20261218.json)); its offline tests run in under 1 second.

## Steps

Start by pulling this folder and running the chapter verification scripts offline on CPU before provisioning any GPU VM.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Local PC | Sparse-checkout this topic folder | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning` | ~10 s |
| 2 | Local PC | Verify Chapter 2 evidence hashes and unit tests | `cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/OSS-Model-Capacity-Planning-on-NVIDIA-GPUs && python -m unittest discover -s tests` | ~5 s |
| 3 | Local PC | Run the Chapter 3 CLI memory estimator | `cd ../LLM-Memory-Estimation && python src/cli_estimator.py` | interactive |
| 4 | Azure GPU VM | Run Chapter 1 GPU benchmarks | See [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) | depends on SKU |
| 5 | Local PC | Run Chapter 4's frame-time arithmetic and offline tests | `cd ../Isaac-Sim-Real-Time-Simulation-on-NCv6 && python frame_budget.py --frame-ms 40 && python -m unittest discover -s tests` | under 1 s |
| 6 | Local PC | Run Chapter 5's arithmetic and offline tests | `cd ../Driving-Model-Training-Memory-Bandwidth-and-DDP && python roofline.py && python -m unittest discover -s tests` | under 1 s |

Step 2 was timed on 2026-12-09 ([docs/TESTING.md](docs/TESTING.md)); the Step 1 time is an estimate for a first run, not a measurement.

**Prerequisites:** Python 3.8+ (Python 3.11 for AIConfigurator 0.11.0 and Streamlit deployment; 3.9+ for Chapters 4 and 5) and Git. Steps 1–3, 5 and 6 require CPU only and no Azure subscription; Step 4 requires an Azure NC/ND GPU VM.

### 1. Run the offline chapter checks

```bash
cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning
python -m unittest discover -s tests -v
cd OSS-Model-Capacity-Planning-on-NVIDIA-GPUs
python -m unittest discover -s tests
cd ../Isaac-Sim-Real-Time-Simulation-on-NCv6
python -m unittest discover -s tests
cd ../Driving-Model-Training-Memory-Bandwidth-and-DDP
python -m unittest discover -s tests
```

Expected result: all unit tests exit with `OK` and zero failures. See [docs/TESTING.md](docs/TESTING.md) for what each test class covers.

### 2. Estimate memory and pick a candidate VM

Run `python src/cli_estimator.py` inside `LLM-Memory-Estimation/` for a first-pass VRAM budget, then follow [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) for AIConfigurator SLO sweeps and [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) for GPU SKU and precision selection.

### If a step stops

| You see | Do |
|---|---|
| `ModuleNotFoundError: No module named 'streamlit'` when launching the Chapter 3 UI | Install dependencies with `pip install -r LLM-Memory-Estimation/requirements.txt` inside a virtual environment. |
| `vLLM --quantization fp8` fails on RTX PRO 6000 Blackwell (SM120) | Use a pre-quantized FP8 checkpoint instead of runtime FP8 quantization, as recorded in Chapter 1 (vLLM 0.13.0rc2). |
| Chapter 2 evidence check flags missing LFS JSON or CSV files | Run `git lfs pull --include "Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/**"` before re-running `unittest`. |
