# Fireworks AI on Microsoft Foundry: Serverless Benchmarks, BYOW Upload, and GLM-5.1 Prompt-Cache Tuning

[![Platform](https://img.shields.io/badge/platform-Microsoft%20Foundry%20%C2%B7%20Fireworks%20(preview)-0078D4)](#purpose)
[![Models](https://img.shields.io/badge/models-5%20benchmarked%20%C2%B7%2012%20catalog%20(2026--05--16)-0078D4)](#results)
[![Region](https://img.shields.io/badge/region-East%20US%202%20%C2%B7%20Serverless%20%26%20BYOW-0078D4)](#results)
[![Dates](https://img.shields.io/badge/measured-2026--04--01%20to%202026--06--23-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-23%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Running open-weight models on Microsoft Foundry can route inference through either Azure Native deployments or the Fireworks AI serving stack (Public Preview, announced 2026-03-09). This folder collects field measurements in East US 2 on serverless throughput and latency, Bring Your Own Weights (BYOW) custom model upload, pricing and operational boundaries, and a prompt-cache study for `FW-GLM-5.1` that was a separate project until 2026-12-07 and now lives intact under [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-GLM51-Prompt-Cache-on-Azure/). Five questions organize the evidence:

1. How much faster is Fireworks serverless inference than Azure Native on the same open-weight models, and what happens to time to first token (TTFT)?
2. What serverless throughput and TTFT do Fireworks-only catalog models without an Azure Native counterpart deliver?
3. Can custom full weights be uploaded, registered, and deployed through Fireworks BYOW, and where does the workflow stop?
4. How do Fireworks serverless and Provisioned Throughput Unit (PTU) pricing, minimum PTU floors, and API or compliance boundaries compare with Azure Native?
5. Which prompt layout and session-routing settings raise the `FW-GLM-5.1` prompt-cache hit rate and lower streaming TTFT on Azure AI Foundry?

The answers are under [Results](#results). A compact comparison of the two serving stacks is under [How Fireworks differs from Azure Native](#how-fireworks-differs-from-azure-native). The complete original study, catalog tables, and troubleshooting logs are in [docs/RESULTS.md](docs/RESULTS.md), test scope and assertions are in [docs/TESTING.md](docs/TESTING.md), and the `FW-GLM-5.1` prompt-cache chapter is in [Fireworks-GLM51-Prompt-Cache-on-Azure/README.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README.md). To reproduce the checks in your own subscription, follow the [Steps](#steps).

<img src="images/fireworks_optimizer_mechanism.png" width="900" alt="Fireworks Optimizer architecture slide: a workload profile and optimization goals enter a search space of 84,000 plus possible combinations: 3 speculative decoding modes, 5 quantization modes, 7 hardware SKUs, 4 parallel execution modes, 5 cross-host setups, 10 kernel options and 4 quality tuning approaches, producing a personalized model serving configuration.">

What the figure shows: why Fireworks and Azure Native can deliver different throughput on the same open weights. It is a Fireworks Optimizer slide shared with the author in May 2026 showing the `84,000+` serving search space across FireAttention kernels, speculative decoding, adaptive caching, quantization, parallel execution, hardware setup, and quality tuning. Microsoft Learn documents the optimized Fireworks serving path ([enable-fireworks-models](https://learn.microsoft.com/en-us/azure/foundry/how-to/fireworks/enable-fireworks-models)), but does not disclose the exact per-model optimizer recipe enabled for Foundry deployments.

Four things to know before you start:

- **Dates and versions.** BYOW upload was tested on 2026-04-01 in East US 2 with `azd` v1.23.13; the five-model serverless benchmark ran on 2026-04-03 in East US 2 with `api-version=2024-10-21`; the PTU table reflects Microsoft Learn as of 2026-04-09; the 12-model catalog and BYOW architecture tables reflect Microsoft Learn as of 2026-05-16; the `FW-GLM-5.1` prompt-cache study ran on 2026-06-23 (exact Azure region not recorded) and merged into this folder on 2026-12-07.
- **Preview and compliance status.** As of 2026-05-16, Fireworks on Microsoft Foundry is in Public Preview with no production SLA and no fine-tuning support. Inference data is shared with Fireworks, and Fireworks models are excluded from the EU Data Boundary and FedRAMP commitments.
- **What the numbers cover.** All 2026-04-03 throughput and TTFT figures come from serverless pay-per-token deployments (`DataZoneStandard` for Fireworks vs `GlobalStandard` for Azure Native), not PTU deployments. Catalog models added after launch (`FW-Kimi-K2.6`, `FW-Qwen3.5-122B-A10B`, `FW-Qwen3.5-397B-A17B`, `FW-GLM-4.7`, `FW-Kimi-K2-Instruct-0905`, `FW-Kimi-K2-Thinking`, `FW-DeepSeek-v3.1`) were not benchmarked.
- **Git LFS data files.** The 6 JSON files under `data/` and 7 JSON files under `Fireworks-GLM51-Prompt-Cache-on-Azure/data/` are stored via Git LFS. In a pointer-only checkout, the offline tests verify LFS pointer validity while summary tables live in [docs/RESULTS.md](docs/RESULTS.md) and [Fireworks-GLM51-Prompt-Cache-on-Azure/README.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README.md).

## Results

Five results, in the order of the work:

1. [Fireworks serverless throughput is 2.3x to 3.9x higher than Azure Native](#result-1-fireworks-serverless-throughput-is-23x-to-39x-higher-than-azure-native): on 2026-04-03 in East US 2 (N = 39 to 50 valid samples per deployment), `FW-Kimi-K2.5` reached 135.5 vs 46.3 tok/s (2.9x; TTFT P50 1.454 s vs 1.025 s), `FW-GPT-OSS-120B` reached 133.0 vs 58.4 tok/s (2.3x; TTFT P50 1.211 s vs 1.018 s), and `FW-DeepSeek-V3.2` reached 86.3 vs 22.2 tok/s (3.9x; TTFT P50 1.547 s vs 1.490 s).
2. [Fireworks-only catalog models reach 82.4 to 97.5 tok/s](#result-2-fireworks-only-catalog-models-reach-824-to-975-toks): on 2026-04-03 in East US 2, `FW-MiniMax-M2.5` reached 97.5 tok/s all-tokens P50 (53.1 tok/s content-only, TTFT P50 1.404 s) and `FW-GLM-5` reached 82.4 tok/s all-tokens P50 (TTFT P50 1.818 s; content-only 13.4 tok/s is unreliable at N = 2 because most runs emitted 512 thinking tokens).
3. [Qwen3-14B BYOW upload and registration succeed while PTU deployment stops at quota 0](#result-3-qwen3-14b-byow-upload-and-registration-succeed-while-ptu-deployment-stops-at-quota-0): on 2026-04-01 in East US 2, uploading 27.5 GB of cleaned `Qwen/Qwen3-14B` safetensors took 3 minutes 9 seconds (~150 MB/s) and registration finished in under 1 minute, then `GlobalProvisionedManaged` deployment failed with `InsufficientQuota` requiring 80 PTUs against 0 available.
4. [Fireworks pricing, PTU minimums, and API constraints](#result-4-fireworks-pricing-ptu-minimums-and-api-constraints): serverless `FW-gpt-oss-120b` costs $0.17 input / $0.66 output per 1M tokens (~10% above Azure Native $0.15 / $0.60); `Global Provisioned` PTU is $1/PTU/hr ($260/PTU/mo, $2,652/PTU/yr) with model minimums from 80 to 1,200 PTUs; launch-set API calls require `api-version=2024-10-21` because `2025-06-01` returned HTTP 404.
5. [Prompt layout and x-session-affinity raise FW-GLM-5.1 cache hit rate to 99.64%](#result-5-prompt-layout-and-x-session-affinity-raise-fw-glm-51-cache-hit-rate-to-9964): on 2026-06-23 across 384 streaming requests on catalog `FW-GLM-5.1` PAYGO in [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-GLM51-Prompt-Cache-on-Azure/), a stable prefix with deterministic memory and `x-session-affinity` reached 99.64% cache ratio and 0.1210 s P50 TTFT (0.1689 s P95), cutting P50 TTFT by 87.5% versus the 1.30% / 0.9690 s dynamic-prefix anti-pattern and outperforming the 26.67% / 0.9995 s shuffled-memory anti-pattern.

Where they come from: results 1 and 2 come from the 2026-04-03 serverless benchmark in East US 2 run with [scripts/fw_vs_native_benchmark_v2.py](scripts/fw_vs_native_benchmark_v2.py) (first-pass v1 script: [scripts/fw_vs_native_benchmark.py](scripts/fw_vs_native_benchmark.py)), recorded in [data/benchmark_results_v3.json](data/benchmark_results_v3.json), [data/deepseek_benchmark_v3.json](data/deepseek_benchmark_v3.json), [data/gptoss_benchmark_v3.json](data/gptoss_benchmark_v3.json), [data/gptoss_native_benchmark_v3.json](data/gptoss_native_benchmark_v3.json), [data/glm5_benchmark_v3.json](data/glm5_benchmark_v3.json), and [data/minimax_benchmark_v3.json](data/minimax_benchmark_v3.json), with full tables in [docs/RESULTS.md](docs/RESULTS.md). Results 3 and 4 come from the 2026-04-01 BYOW run and Microsoft Learn pricing/PTU records in [docs/RESULTS.md](docs/RESULTS.md). Result 5 comes from the 2026-06-23 `FW-GLM-5.1` prompt-cache experiments in [Fireworks-GLM51-Prompt-Cache-on-Azure/README.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README.md). Offline verification coverage is documented in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Fireworks serverless throughput is 2.3x to 3.9x higher than Azure Native

All comparable models were tested on 2026-04-03 in East US 2 (`DataZoneStandard` for Fireworks vs `GlobalStandard` for Azure Native, `api-version=2024-10-21`, `max_tokens=512`, `stream=True`, 10 iterations × 5 prompts = 50 requests per deployment, 2 warmup requests, IQR outlier removal, and `reasoning_content` capture).

| Model (East US 2, 2026-04-03) | FW TPS P50 (all tokens, tok/s) | Native TPS P50 (all tokens, tok/s) | TPS Speedup (FW / Native) | FW TTFT P50 (s) | Native TTFT P50 (s) | Valid Samples N (FW / Native) |
|---|---:|---:|---:|---:|---:|---|
| Kimi K2.5 (`fw-kimi-k25` vs `kimi-k25-native`) | 135.5 (47.47 content) | 46.3 (12.66 content) | 2.9x | 1.454 (σ=0.07) | 1.025 (σ=0.16) | 47 / 39 |
| GPT-OSS-120B (`fw-gpt-oss-120b` vs `gpt-oss-120b-native`) | 133.0 (115.1 content) | 58.4 (45.6 content) | 2.3x | 1.211 (σ=0.05) | 1.018 (σ=0.04) | 47 / 46 |
| DeepSeek V3.2 (`fw-deepseek-v32` vs `deepseek-v32-native`) | 86.3 (48.53 content) | 22.2 (22.20 content) | 3.9x | 1.547 (σ=0.12) | 1.490 (σ=0.20) | 50 / 43 |

<img src="images/tps_comparison.png" width="900" alt="Bar chart comparing median throughput (TPS P50, all tokens) between Fireworks Engine and Azure Native: Kimi K2.5 135.5 vs 46.3 (2.9x), GPT-OSS-120B 133.0 vs 58.4 (2.3x), MiniMax M2.5 97.5 (Fireworks exclusive), DeepSeek V3.2 86.3 vs 22.2 (3.9x), and GLM-5 82.4 (no Azure Native counterpart).">

<img src="images/ttft_comparison.png" width="900" alt="Bar chart comparing median time to first token (TTFT P50, lower is better) between Fireworks Engine and Azure Native: Kimi K2.5 1.454 s vs 1.025 s, GPT-OSS-120B 1.211 s vs 1.018 s, MiniMax M2.5 1.404 s, DeepSeek V3.2 1.547 s vs 1.490 s, and GLM-5 1.818 s.">

Limits and fairness notes:

- **TTFT trade-off.** Azure Native TTFT P50 was 30% faster on Kimi K2.5 and 16% faster on GPT-OSS-120B, matching an extra routing hop to the Fireworks serving stack; on Kimi K2.5, higher generation throughput still made total completion time 10% faster for Fireworks (3.763 s vs 4.189 s), whereas on GPT-OSS-120B total time stayed 11% faster for Azure Native (3.120 s vs 3.510 s).
- **Reasoning configuration difference on DeepSeek V3.2.** On 2026-04-03, `fw-deepseek-v32` emitted thinking tokens (`reasoning_content`, R != 0) while `deepseek-v32-native` emitted content tokens only (R = 0); even on content-only TPS, Fireworks measured 48.53 vs 22.20 tok/s (2.2x).
- **Different SKUs.** Fireworks serverless uses `DataZoneStandard` while Azure Native uses `GlobalStandard`, and PTU deployments were not measured.

### Result 2: Fireworks-only catalog models reach 82.4 to 97.5 tok/s

`FW-MiniMax-M2.5` and `FW-GLM-5` had no Azure Native counterpart on 2026-04-03, so both were measured standalone on `DataZoneStandard` in East US 2 under the same de-noised v2 pipeline.

| Fireworks-Only Model (East US 2, 2026-04-03) | TPS P50 (all tokens, tok/s) | TPS P50 (content only, tok/s) | TTFT P50 (s) | Total Time P50 (s) | Valid Samples N |
|---|---:|---:|---:|---:|---|
| `FW-MiniMax-M2.5` | 97.5 | 53.1 | 1.404 (σ=0.08) | 4.816 | 44 to 50 |
| `FW-GLM-5` | 82.4 | 13.4 (N=2, unreliable) | 1.818 (σ=0.18) | 6.197 | 45 to 48 |

On `FW-GLM-5`, almost every response spent the full `max_tokens=512` budget on thinking tokens (`C ≈ 0`, `R = 512`). Only all-token TPS (82.4 tok/s) is reliable for `FW-GLM-5`; content-only TPS (13.4 tok/s) rests on N = 2 samples.

### Result 3: Qwen3-14B BYOW upload and registration succeed while PTU deployment stops at quota 0

On 2026-04-01 in East US 2, `Qwen/Qwen3-14B` full safetensors weights were downloaded, stripped of Hugging Face metadata files (`.lock`, `.metadata`, `.gitattributes`, `LICENSE`, `README.md`) to keep only `config.json`, tokenizer/vocab files, index, and 8 `.safetensors` shards, then uploaded with `azd` v1.23.13 (`azd ai models custom create`).

| BYOW Stage (2026-04-01, East US 2) | Command / Operation | Observed Result | Duration / Detail |
|---|---|---|---|
| 1. Request upload location | `azd ai models custom create` | Succeeded | < 1 s |
| 2. Upload cleaned weights | 27.5 GB (`Qwen/Qwen3-14B`, 8 safetensors shards) | Succeeded | 3 min 09 sec (~150 MB/s) |
| 3. Validate and register | Registered `qwen3-14b-test` version 1 | Succeeded | < 1 min |
| 4. Deploy custom model | `az cognitiveservices account deployment create` (`FireworksCustom`, `GlobalProvisionedManaged`, capacity 80) | Blocked (`InsufficientQuota`) | Required 80 PTUs; available capacity 0 |

Registration output from the 2026-04-01 run:

```text
Name:        qwen3-14b-test
Version:     1
Created:     2026-04-01T11:25:10.1447615+00:00
```

Deployment error from the same run:

```text
InsufficientQuota: This operation requires 80 new capacity in quota
Global Provisioned Managed Throughput Unit - Fireworks,
current available capacity 0.
```

Limits: BYOW accepts merged full weights in original quantization only (no LoRA adapters, no GPTQ/AWQ), permits one custom deployment per project, and supports PTU only (confirmed again in [Fireworks-GLM51-Prompt-Cache-on-Azure/README.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README.md), where `FireworksCustom + DataZoneStandard` returned a Provisioned-only error). Supported BYOW architectures as of 2026-05-16 cover Kimi (`K2`, `K2.5`, `K2.6`), GLM (`4.7`, `4.8`), `gpt-oss-120b`, and Qwen (`qwen3-14b`, `qwen3.5-397B-A17B`, `qwen3.5-122B-A10B`); Llama, Mistral, and Phi are not supported (full matrix in [docs/RESULTS.md](docs/RESULTS.md#3-byow-bring-your-own-weights-deep-dive)).

### Result 4: Fireworks pricing, PTU minimums, and API constraints

Published serverless rates (March 2026, [Microsoft Tech Community Blog](https://aka.ms/fireworks-pricing)) and `Global Provisioned` PTU minimums (2026-04-09, [Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/provisioned-throughput-onboarding)) show the cost and capacity floor for the benchmarked models and `Qwen3-14B`:

| Model | Serverless Input / Cached / Output ($/1M tokens) | Min Global PTU | PTU Scale Increment | Input TPM per PTU |
|---|---|---:|---:|---:|
| `gpt-oss-120b` (`FW-gpt-oss-120b`) | $0.17 / $0.09 / $0.66 (Native: $0.15 / — / $0.60) | 80 | 40 | 13,500 |
| `Kimi-K2.5` (`FW-Kimi-K2.5`) | $0.66 / $0.11 / $3.30 | 800 | 400 | 530 |
| `DeepSeek-V3.2` (`FW-DeepSeek-v3.2`) | $0.62 / $0.31 / $1.85 | 1,200 | 600 | 1,500 |
| `MiniMax-M2.5` (`FW-MiniMax-2.5`) | $0.33 / $0.03 / $1.32 | 400 | 200 | 3,000 |
| `GLM-5` (`FW-GLM-5`) | not recorded in March 2026 table | 700 | 350 | 3,500 |
| `Qwen3-14B` (BYOW) | PTU only | 80 | 40 | 4,800 |

Operational facts verified on 2026-04-01 to 2026-05-16:

- **PTU billing and target.** Fireworks PTU supports `Global Provisioned` only ($1/PTU/hr, $260/PTU/mo, $2,652/PTU/yr; shared with existing Azure OpenAI Global PTU reservations), billed continuously once deployed, with a latency target of 99% > 50 tok/s (p50 per 5 min).
- **Serverless region and TPM quota.** Serverless is limited to 6 US regions (East US, East US 2, Central US, North Central US, West US, West US 3) with a default 250K TPM limit (50–100K per deployment).
- **API version and model-format pitfalls.** On the 2026-04-03 launch models, `api-version=2025-06-01` returned HTTP 404 while `2024-10-21` succeeded; deploying Azure Native `gpt-oss-120b` required `--model-format OpenAI-OSS` rather than `OpenAI`.

### Result 5: Prompt layout and x-session-affinity raise FW-GLM-5.1 cache hit rate to 99.64%

In [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-GLM51-Prompt-Cache-on-Azure/), catalog `FW-GLM-5.1` on Azure AI Foundry Fireworks PAYGO (`DataZoneStandard`, 400k TPM / 400 RPM) was tested on 2026-06-23 across 6 groups × 8 sessions × 8 turns = 384 successful streaming requests (1 complete repeat, N = 64 per group). Prompt layout was the dominant lever; adding `x-session-affinity` cut tail latency (P95 TTFT -86.4% vs no affinity).

| Multi-Turn Companion Group (2026-06-23, N = 64 each) | Cache Ratio | TTFT P50 (s) | TTFT P95 (s) | Output tok/s P50 | Interpretation |
|---|---:|---:|---:|---:|---|
| `x-session-affinity` (stable prefix + deterministic memory) | 99.64% | 0.1210 | 0.1689 | 93.39 | Best measured default: +98.34 pp (76.65x) vs dynamic prefix; P50 -87.5%, P95 -84.9% |
| No affinity (stable prefix + deterministic memory) | 99.63% | 0.1330 | 1.2434 | 100.03 | High cache ratio, but P95 tail is 7.4x higher than `x-session-affinity` (1.2434 vs 0.1689 s) |
| `prompt_cache_key` (stable layout) | 97.99% | 0.1535 | 0.8557 | 93.39 | Body-level fallback when custom headers cannot be set |
| `x-session-affinity` + `prompt_cache_key` (stable layout) | 98.63% | 0.1465 | 0.6725 | 92.67 | Valid, but did not beat `x-session-affinity` alone |
| Shuffled memory anti-pattern | 26.67% | 0.9995 | 1.1872 | 94.12 | Reordering memory blocks loses 72.97 pp of cache hit rate |
| Dynamic prefix anti-pattern | 1.30% | 0.9690 | 1.1221 | 92.67 | Placing request ID or timestamp before system persona destroys prefix reuse |

<img src="Fireworks-GLM51-Prompt-Cache-on-Azure/images/companion-multiturn-cache-ttft.png" width="900" alt="Two-panel chart for the 2026-06-23 FW-GLM-5.1 multi-turn companion benchmark (384 streaming requests): left panel shows prompt cache ratio rising from 1.30% (dynamic prefix) and 26.67% (shuffled memory) to 97.99%–99.64% for stable layouts; right panel shows server TTFT P50 and P95 dropping to 0.1210 s and 0.1689 s with x-session-affinity.">

Supporting chapter runs on the same `FW-GLM-5.1` deployment:

- **HF UltraChat diverse prompts (64 prompts).** Cache ratio moved from 14.84% cold (TTFT P50 1.0140 s, wall 873.41 tok/s) to 44.07% warm (TTFT P50 1.4170 s, wall 1018.59 tok/s).
- **64-concurrency non-streaming smoke run.** Cache ratio rose from 71.53% (Round 1, P50 response latency 4.7426 s, 616.70 completion TPS) to 89.17% (Warm Round 2, P50 3.8579 s, 774.03 completion TPS, 0 errors).
- **Exact-prefix point probe (105–107 prompt tokens).** Repeat hit 99.05% (104/105), changed suffix kept 89.72% (96/107), and changed prefix dropped to 4.72% (5/106).

Limits: these numbers are catalog PAYGO baselines using synthetic companion turns and fixed assistant history; custom full-weight customer models require PTU and must be re-measured on PTU.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, 23 tests (step 1) | your machine; measured on Windows with Python 3.13.17 | under 1 second | no Azure charge |
| Register `Fireworks.EnableDeploy` and create the serverless deployments (step 2) | Azure subscription and a Microsoft Foundry resource in East US 2 | not recorded | no charge recorded for creating deployments; serverless use is billed per token |
| Serverless benchmark, 2026-04-03: 8 deployments, each with 2 warm-up and 50 timed requests (step 3) | serverless deployments in East US 2 (Fireworks `DataZoneStandard`, Azure Native `GlobalStandard`); client machine not recorded | not recorded | per token: Fireworks rates in [Result 4](#result-4-fireworks-pricing-ptu-minimums-and-api-constraints), Azure Native rate recorded only for `gpt-oss-120b`; total not recorded |
| Download `Qwen/Qwen3-14B` from Hugging Face and copy the needed files to a clean folder (step 4) | your machine | not recorded | no Azure charge |
| BYOW upload of 27.5 GB and registration, 2026-04-01 (step 4) | `azd` v1.23.13 in WSL on your machine, into a Foundry project in East US 2 | < 1 s to get the upload location, 3 min 09 sec upload, < 1 min registration | no price recorded for upload or registration; BYOW is billed through PTU once deployed |
| BYOW deployment, `GlobalProvisionedManaged` capacity 80, 2026-04-01 (step 4) | Microsoft Foundry resource in East US 2 | not recorded; refused with `InsufficientQuota` | nothing was deployed; at the 80-PTU minimum a deployment costs 80 USD per hour (1 USD per PTU per hour) |
| `FW-GLM-5.1` exact-prefix cache probe, 2026-06-23 (step 5) | catalog `FW-GLM-5.1`, PAYGO `DataZoneStandard`; region not recorded | 0.96 to 1.95 s per request | per token; no `FW-GLM-5.1` price recorded |
| `FW-GLM-5.1` multi-turn companion benchmark, 384 requests, 2026-06-23 (step 5) | catalog `FW-GLM-5.1`, PAYGO `DataZoneStandard`, 400k TPM / 400 RPM; region not recorded | not recorded | per token; no `FW-GLM-5.1` price recorded |
| `FW-GLM-5.1` Hugging Face UltraChat streaming run, 2 rounds of 64 requests | the same `FW-GLM-5.1` deployment | 7.03 s cold round, 6.03 s warm round | per token; no `FW-GLM-5.1` price recorded |
| `FW-GLM-5.1` 64-concurrency smoke run, 2 rounds of 64 requests | the same `FW-GLM-5.1` deployment | 6.64 s Round 1, 5.29 s Warm Round 2 | per token; no `FW-GLM-5.1` price recorded |
| Custom full-weight `FW-GLM-5.1` deployment on PAYGO `DataZoneStandard`, 2026-06-22 | Azure AI Foundry Fireworks; region not recorded | not recorded; refused with `InvalidRequest` (Provisioned SKU only) | nothing was deployed |

Where these come from: the offline-test time was measured on 8 December 2026 by running step 1 three times (0.27 to 0.29 s each; unittest reported 23 tests in 0.150 s). The BYOW times are the 2026-04-01 measurements in [docs/RESULTS.md](docs/RESULTS.md#46-upload-and-register-model). The 30 minutes for step 2 in the Steps table is the documented maximum wait for the preview registration, not a measurement ([docs/RESULTS.md](docs/RESULTS.md#42-register-preview-feature)). The six benchmark files under [data/](data/) keep each request's time and the moment the file was saved (`test_config.timestamp`), not when the run started, so the duration of the benchmark is not recorded. The `FW-GLM-5.1` times are `elapsed_sec` in [cache_probe_results.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/cache_probe_results.json) and `wall_sec` in [hf_ultrachat_streaming_summary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/hf_ultrachat_streaming_summary.json) and [loadtest_summary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/loadtest_summary.json). [companion_multiturn_summary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/companion_multiturn_summary.json) holds no wall time. The date and error of the custom deployment are in [custom_paygo_boundary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/custom_paygo_boundary.json). No stage ran on an Azure VM, so no VM list price applies; the token and PTU prices are those of Result 4 (Microsoft Tech Community Blog, March 2026; Microsoft Learn, 2026-04-09). The table computes no token bill: the 2026-04-03 files record output tokens but not prompt tokens, and this folder records no price for `FW-GLM-5.1`. It also leaves out storage of the uploaded weights, network traffic and the time deployments stayed idle.

## How Fireworks differs from Azure Native

| Dimension | Azure Native (`GlobalStandard`) | Fireworks on Foundry (`DataZoneStandard` / `GlobalProvisionedManaged`) |
|---|---|---|
| Model weights | Same open weights when both catalog entries exist | Same open weights plus BYOW full-weight upload (4 architectures on the 2026-05-16 Learn page; DeepSeek only on the import page) |
| Serving engine | Azure managed inference stack | Fireworks FireAttention stack + workload optimizer |
| Catalog size (as of 2026-05-16) | Varies by Foundry catalog | 12 catalog models (`FW-` prefix; 5 launch models benchmarked here) |
| Data boundary and SLA | Within Azure; EU Data Boundary supported; SLA by deployment type | Data shared with Fireworks; excluded from EU Data Boundary; no SLA in Public Preview |
| Fine-tuning / LoRA | Supported on designated Foundry models | No fine-tuning in Preview; BYOW requires merged full weights |

For the full 12-model catalog table, BYOW architecture matrix, and five-option selection comparison (including Fireworks native platform and self-hosted vLLM), see [docs/RESULTS.md](docs/RESULTS.md).

## Steps

These steps reproduce the offline checks, serverless benchmark, BYOW upload, and `FW-GLM-5.1` prompt-cache verification in your own Azure subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get this folder and run the 23 offline tests | `git sparse-checkout`, `python -m unittest discover -s tests` | seconds |
| 2 | your machine | register Fireworks preview and deploy serverless models | `az feature register`, `az cognitiveservices account deployment create` | up to 30 minutes for preview registration |
| 3 | your machine | run the FW vs Azure Native serverless benchmark and clean up | `pip install -r requirements.txt`, `python3 scripts/fw_vs_native_benchmark_v2.py ...` | not recorded |
| 4 | your machine | clean weights, upload and register a BYOW model (PTU quota needed for deploy) | `azd auth login`, `azd ai models custom create` | 3 min 09 sec upload + < 1 min registration (2026-04-01, 27.5 GB) |
| 5 | your machine | run `FW-GLM-5.1` prompt-cache probe, verifier, and multi-turn benchmark | `cd Fireworks-GLM51-Prompt-Cache-on-Azure`, `python scripts/cache_probe.py ...` | not recorded |

Prerequisites:

- **Offline tests only.** Python 3.10+ standard library; no Azure subscription, network access, or third-party packages required.
- **Serverless benchmark (steps 2–3).** An Azure subscription with `Microsoft.CognitiveServices/Fireworks.EnableDeploy` registered, a Microsoft Foundry resource in one of the 6 supported US regions (tested in East US 2), Azure CLI (`az`), and `openai` from `requirements.txt`.
- **BYOW upload and deployment (step 4).** `azd` CLI (tested with v1.23.13), `huggingface_hub` for downloading weights, ~28 GB local disk for `Qwen/Qwen3-14B` (twice that when copying to a clean directory), and approved Fireworks `GlobalProvisionedManaged` PTU quota via https://aka.ms/fireworks-quota (default quota is 0).
- **`FW-GLM-5.1` prompt-cache chapter (step 5).** A deployed `FW-GLM-5.1` endpoint on Azure AI Foundry, Microsoft Entra bearer token for `https://cognitiveservices.azure.com` (or API key if local auth is enabled), and packages in `Fireworks-GLM51-Prompt-Cache-on-Azure/requirements.txt` (`aiohttp==3.13.5`, `datasets==4.8.5`, `huggingface_hub==1.15.0`).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Fireworks-on-Azure-Foundry
cd Agents/Fireworks-on-Azure-Foundry

python -m unittest discover -s tests -v
```

Expected ending (no Azure sign-in needed):

```text
Ran 23 tests in <n>s

OK
```

### 2. Register Fireworks preview and deploy serverless models

```bash
az feature register --namespace "Microsoft.CognitiveServices" --name "Fireworks.EnableDeploy"
az provider register -n Microsoft.CognitiveServices
az feature show --namespace "Microsoft.CognitiveServices" --name "Fireworks.EnableDeploy" -o table

az cognitiveservices account deployment create \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "fw-kimi-k25" \
  --model-name "FW-Kimi-K2.5" \
  --model-version "1" \
  --model-format "Fireworks" \
  --sku-name "DataZoneStandard" \
  --sku-capacity 100

az cognitiveservices account deployment create \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "kimi-k25-native" \
  --model-name "Kimi-K2.5" \
  --model-version "1" \
  --model-format "MoonshotAI" \
  --sku-name "GlobalStandard" \
  --sku-capacity 100
```

Wait until `az feature show` reports `Registered` before creating Fireworks deployments.

### 3. Run the Fireworks vs Azure Native benchmark

```bash
pip install -r requirements.txt

python3 scripts/fw_vs_native_benchmark_v2.py \
  --endpoint "https://<your-resource>.cognitiveservices.azure.com/" \
  --api-key "<your-api-key>" \
  --iterations 10 \
  --deployments fw-kimi-k25 kimi-k25-native \
  --output data/my_benchmark.json
```

Expected output format (from the 2026-04-03 Kimi K2.5 run):

```text
======================================================================
COMPARISON TABLE (after outlier removal)
======================================================================
Metric                    | FW-Kimi-K2.5 (Fireworks Engine)  | Kimi-K2.5 (Azure Native)
-----------------------------------------------------------------------------------------------
TTFT P50 (s)              | 1.4543                           | 1.0245
TPS P50 (all)             | 135.52                           | 46.325
TPS Mean (all)            | 135.1676                         | 45.813
TPS P50 (content)         | 47.47                            | 12.66

Results saved to: data/my_benchmark.json
```

Delete test deployments when finished to free the 250K TPM quota and stop any charges:

```bash
az cognitiveservices account deployment delete \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "fw-kimi-k25"

az cognitiveservices account deployment delete \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "kimi-k25-native"
```

### 4. Upload and register a BYOW custom model

Copy only the model config, tokenizer/vocab files, shard index, and `.safetensors` shards into a clean directory, sign in to `azd` independently of `az`, upload and register, and deploy once PTU quota is approved:

```bash
mkdir ~/fireworks-byow-test/qwen3-14b-clean
cd ~/fireworks-byow-test/qwen3-14b
cp config.json generation_config.json merges.txt vocab.json \
   tokenizer.json tokenizer_config.json model.safetensors.index.json \
   model-*.safetensors \
   ~/fireworks-byow-test/qwen3-14b-clean/

export BROWSER=""
azd auth login --tenant-id "<tenant-id>" --use-device-code

azd ai models custom create \
  --project-endpoint "https://<resource>.services.ai.azure.com/api/projects/<project>" \
  -s "<subscription-id>" \
  --name "qwen3-14b-test" \
  --base-model "azureml://registries/azureml-fireworks/models/FW-Qwen3-14B/versions/1" \
  --publisher "Fireworks" \
  --source "<path-to-clean-model-dir>/"

az cognitiveservices account deployment create \
  --name "<foundry-resource>" \
  --resource-group "<rg>" \
  --deployment-name "qwen3-14b-byow" \
  --model-name "qwen3-14b-test" \
  --model-version "1" \
  --model-format "FireworksCustom" \
  --model-source "<project-resource-id>" \
  --sku-name "GlobalProvisionedManaged" \
  --sku-capacity 80
```

Expected registration output (from Result 3): `Name: qwen3-14b-test`, `Version: 1`, `Created: <timestamp>`. Deployment requires approved Fireworks PTU quota (`--sku-capacity 80` for `Qwen3-14B`).

### 5. Run the FW-GLM-5.1 prompt-cache checks

```bash
cd Fireworks-GLM51-Prompt-Cache-on-Azure
pip install -r requirements.txt

export FIREWORKS_AZURE_ENDPOINT="https://<your-ai-services-account>.cognitiveservices.azure.com/"
export FIREWORKS_DEPLOYMENT="<your-deployment-name>"
export FIREWORKS_BEARER_TOKEN="<entra-access-token>"

python scripts/cache_probe.py \
  --endpoint "$FIREWORKS_AZURE_ENDPOINT" \
  --deployment "$FIREWORKS_DEPLOYMENT" \
  --output data/my-cache-probe.jsonl

python scripts/verify_glm51_request_parameters.py \
  --endpoint "$FIREWORKS_AZURE_ENDPOINT" \
  --deployment "$FIREWORKS_DEPLOYMENT" \
  --bearer-token "$FIREWORKS_BEARER_TOKEN" \
  --runs 2 \
  --output data/request-parameter-verification.jsonl \
  --summary data/request-parameter-verification-summary.csv

python scripts/companion_multiturn_loadtest.py \
  --endpoint "$FIREWORKS_AZURE_ENDPOINT" \
  --deployment "$FIREWORKS_DEPLOYMENT" \
  --sessions 8 \
  --turns 8 \
  --repeats 1 \
  --groups no_affinity x_session_affinity prompt_cache_key best_practice_both dynamic_prefix_antipattern shuffled_memory_antipattern \
  --concurrency 8 \
  --max-tokens 12 \
  --request-timeout 45 \
  --output-dir data/my-companion-run
```

On the repeat call of `cache_probe.py` or `verify_glm51_request_parameters.py`, confirm `http: 200` and a jump in `cached_tokens / prompt_tokens` (0.90+ on exact prefix repeats). Additional HF UltraChat and 64-concurrency commands are in [Fireworks-GLM51-Prompt-Cache-on-Azure/README.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README.md).

### If a step stops

| You see | Do |
|---|---|
| `ERROR: Provide --api-key or set AZURE_API_KEY environment variable` | Pass `--api-key "<key>"` to the benchmark script or set `AZURE_API_KEY` in the shell |
| Fireworks models do not appear in the Foundry portal | Run `az feature register --namespace "Microsoft.CognitiveServices" --name "Fireworks.EnableDeploy"` and wait until state is `Registered` |
| `azd auth login` hangs in WSL or exits without signing in | Set `export BROWSER=""`, use `--use-device-code`, and never pipe output through `\| head` (SIGPIPE kills login); remember `azd` authenticates separately from `az` |
| `ValidationError`: `38 of 55 files do not have .safetensors extension` | Copy only `config.json`, tokenizer/vocab files, shard index, and `model-*.safetensors` into a clean directory; exclude `.lock`, `.metadata`, `.gitattributes`, `LICENSE`, and `README.md` |
| `InsufficientQuota: ... Global Provisioned Managed Throughput Unit - Fireworks, current available capacity 0` | Request Fireworks PTU quota at https://aka.ms/fireworks-quota (describe BYOW custom model in Comments if Qwen is not listed) |
| HTTP 404 on launch-set Fireworks inference calls | Use `api-version=2024-10-21` (pinned in `scripts/fw_vs_native_benchmark_v2.py`); `2025-06-01` returned HTTP 404 |
| `ModelNotSupported` when deploying native `gpt-oss-120b` | Set `--model-format OpenAI-OSS` instead of `OpenAI` |
| Fireworks TPM quota exhausted during multi-model benchmarks | Default limit is 250K TPM (50–100K per deployment); test in batches: deploy, measure, delete, then deploy the next model |
| `Provide --endpoint/--deployment or FIREWORKS_AZURE_ENDPOINT/FIREWORKS_DEPLOYMENT.` or `Provide --bearer-token or --api-key...` | Export `FIREWORKS_AZURE_ENDPOINT`, `FIREWORKS_DEPLOYMENT`, and `FIREWORKS_BEARER_TOKEN` (audience `https://cognitiveservices.azure.com`) or pass them as flags |
| HTTP 401, HTTP 429, or missing non-streaming TTFT in the `FW-GLM-5.1` scripts | For 401 refresh the token for `https://cognitiveservices.azure.com`; for 429 lower `--concurrency` or `--max-tokens`; for TTFT use streaming scripts (`companion_multiturn_loadtest.py` or `streaming_ttft_loadtest.py`) |

