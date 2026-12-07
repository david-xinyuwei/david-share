# Azure NVIDIA GPU Selection, Memory Estimation and Capacity Planning

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD)
[![Scope: H100 · H200 · A100 · RTX PRO 6000 · A10](https://img.shields.io/badge/GPUs-H100%20%7C%20H200%20%7C%20A100%20%7C%20RTX%20PRO%206000%20%7C%20A10-76B900)](#results)
[![Chapters: 3](https://img.shields.io/badge/Chapters-3-2E7D32)](#purpose)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

Author: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer · [中文](README_CN.md)

## Purpose

Choosing an Azure NVIDIA GPU VM for an open model requires answering three linked questions before allocating hardware: which GPU architecture and VM SKU fit the precision and hardware units you need, how much VRAM the weights, activations and KV cache take, and how many GPUs and what parallelism meet your latency and throughput targets. This topic folder puts the three chapters together so each stage stays in one place:

1. Which Azure NVIDIA GPU VM fits a workload across H100 NVL (94 GB HBM3), A100 PCIe (80 GB HBM2e), RTX PRO 6000 Blackwell Server Edition (96 GB GDDR7) and A10 (24 GB GDDR6), and what does FP8 measure on Blackwell? See [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/).
2. Given a model, workload shape and latency SLO, how do you generate reproducible ND/NC H100 and H200 capacity rankings on CPU with NVIDIA AIConfigurator? See [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/).
3. How do you estimate inference and training GPU memory consumption across FP32, FP16, INT8 and INT4 from CLI, Streamlit or notebook before provisioning a VM? See [LLM-Memory-Estimation](LLM-Memory-Estimation/).

Jump to [Results](#results) for the headline figures from each chapter, or [Steps](#steps) to run the sizing and verification commands locally. For AMD Instinct GPUs on Azure, see [Azure-AMD-MI300X-Guide](../Azure-AMD-MI300X-Guide/).

Three things to know before you start:

- Each chapter was a standalone project until 2026-12-07 and keeps its own README, scripts, evidence and commit dates; versions and SKU availability reflect the dates recorded in each chapter (2026-01 to 2026-11).
- Chapter 1 reports measured Azure GPU VM benchmarks (for example RTX PRO 6000 BSE FP8 vs BF16 on 2026-01-04); Chapter 2 reports CPU-offline predictions from NVIDIA AIConfigurator 0.11.0 (`SILICON` mode), not live model serving; Chapter 3 is a formula-based estimator.
- Capacity and memory numbers change with model quantization, sequence length, batch size and engine version; verify against current Azure VM specs and engine releases before production sizing.

## Results

Three results, one per chapter:

1. [Hardware comparison and Blackwell FP8 benchmark](#result-1-hardware-comparison-and-blackwell-fp8-benchmark): on NVIDIA RTX PRO 6000 Blackwell (96 GB GDDR7, vLLM 0.13.0rc2+cu130, CUDA 13.0, measured 2026-01-04), pre-quantized FP8 raised single-request prefill throughput by +65.4% (9,860 to 16,309 tok/s) and 50-concurrent decode throughput by +25.8% (1,777 to 2,235 tok/s) over BF16.
2. [Workload-driven capacity planning with AIConfigurator](#result-2-workload-driven-capacity-planning-with-aiconfigurator): under NVIDIA AIConfigurator 0.11.0 in CPU `SILICON` mode, keeping the same model and GPU budget while changing the workload between long-context coding-agent and short-context chat changed predicted per-GPU throughput by 4.75x.
3. [Formula-based LLM memory estimator](#result-3-formula-based-llm-memory-estimator): `LLM-Memory-Estimation` computes parameter, activation and KV-cache memory across FP32, FP16, INT8 and INT4 via CLI (`src/cli_estimator.py`), Streamlit web app (`app.py`) and Azure App Service deployment scripts, verified by `test_setup.py`.

Where they come from: all figures and configurations come directly from the three chapter folders moved here unchanged on 2026-12-07 — [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/), [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) (with its `evidence/` artifacts), and [LLM-Memory-Estimation](LLM-Memory-Estimation/).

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

## Steps

Start by pulling this folder and running the chapter verification scripts offline on CPU before provisioning any GPU VM.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Local PC | Sparse-checkout this topic folder | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning` | ~10 s |
| 2 | Local PC | Verify Chapter 2 evidence hashes and unit tests | `cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/OSS-Model-Capacity-Planning-on-NVIDIA-GPUs && python -m unittest discover -s tests` | ~5 s |
| 3 | Local PC | Run the Chapter 3 CLI memory estimator | `cd ../LLM-Memory-Estimation && python src/cli_estimator.py` | interactive |
| 4 | Azure GPU VM | Run Chapter 1 GPU benchmarks | See [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) | depends on SKU |

**Prerequisites:** Python 3.8+ (Python 3.11 for AIConfigurator 0.11.0 and Streamlit deployment) and Git. Steps 1–3 require CPU only and no Azure subscription; Step 4 requires an Azure NC/ND GPU VM.

### 1. Run the offline chapter checks

```bash
cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning
python -m unittest discover -s tests -v
cd OSS-Model-Capacity-Planning-on-NVIDIA-GPUs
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
