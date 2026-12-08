# KV Cache in LLM Inference: Sizing Formula, Quantization, Network Offload, and TurboQuant

[![Architectures](https://img.shields.io/badge/architectures-GQA%20%C2%B7%20MLA%20%C2%B7%20Hybrid%20%C2%B7%20Mamba-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-H100%20NVL%2095%20GB%20%C2%B7%20A100%2080%20GB%20%C2%B7%20RTX%204090-0078D4)](#results)
[![Dates](https://img.shields.io/badge/work%20dates-Apr%E2%80%93Jun%202026%20%C2%B7%20merged%20Dec%202026-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-15%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

In long-context and multi-user LLM serving, the KV cache grows linearly with sequence length and batch size and can exceed the model weights in GPU memory. This topic folder pairs the L0–L5 fundamentals and production VRAM sizing guide ([docs/EXPLANATION.md](docs/EXPLANATION.md)) with three earlier chapters merged on 7 December 2026 — [KV-Cache-Quantization/](KV-Cache-Quantization/), [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/), and [TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/) — to answer four questions:

1. How large is the KV cache across standard GQA, compressed MLA, and hybrid architectures, and does the sizing formula match a live vLLM run?
2. How much GPU memory does KV cache quantization save under high-concurrency batching (Transformers HQQ/Quanto and vLLM FP8)?
3. When consumer GPUs run out of VRAM, what concurrency gain and latency trade-off come from offloading KV cache to local or network-attached NVMe?
4. Can sub-4-bit KV cache quantization (TurboQuant) cut KV memory by 4× to 5.3× without breaking long-context retrieval or reasoning accuracy?

The answers are under [Results](#results). The full L0–L5 walkthrough, FlashAttention and PagedAttention comparison, NVIDIA Groq 3 LPX architecture notes, and activation lifecycle are in [docs/EXPLANATION.md](docs/EXPLANATION.md). To run the offline tests, the sizing calculator, or the GPU checks, follow [Steps](#steps); what the offline suite covers is in [docs/TESTING.md](docs/TESTING.md).

<img src="images/en-full-pipeline.png" width="900" alt="End-to-end LLM inference pipeline showing six steps from tokenization and embedding lookup to linear projection of Q, K, V, persistent KV cache storage in HBM, attention computation, multi-head concatenation, FFN across 36 layers, and the decode loop that appends one new K and V vector per generated token.">

What the figure shows: one forward pass from Step 1 (Tokenize on CPU) and Step 2 (Embedding lookup on GPU) through Step 3 (linear projection into Q, K, V), persistent KV cache storage in HBM, Step 4 (attention scoring, softmax, and weighted V sum), Step 4b (multi-head concatenation and output projection), Step 5 (FFN repeated across 36 layers), and Step 6 (LM Head next-token prediction and decode loop). It is an original explanatory diagram by the author.

Four things to know before you start:

- **Dates and versions.** The sizing guide is dated April 2026 (live H100 verification on vLLM 0.19.0). The TurboQuant H100 evaluation ran on 31 May and 1 June 2026 on vLLM 0.22.0 and `lm-eval` v0.4.12. The Transformers HQQ/Quanto chapter and the network-attached NVMe chapter carry no run date in their text (earliest commit in this repository: 15 June 2026). All three chapters were merged into this folder on 7 December 2026 without altering their original pages or results.
- **Scope and provenance of the four chapters.** Result 1 combines HuggingFace `config.json` calculations with a live Azure H100 vLLM check. Result 2 pairs a single-GPU A100 80 GB notebook run ([KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb](KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb), which configures Transformers `HQQ` and `quanto` backends at `nbits=4`, even though earlier cross-references describe that folder as FP8/INT8) with vLLM FP8 sizing. Result 3 reports the 4× RTX 4090 sample table adapted from Natalia Trifonova's [Medium article](https://medium.com/data-science-collective/how-to-give-your-rtx-gpu-nearly-infinite-memory-for-llm-inference-de2c57af1e82); no raw benchmark logs or `generate_multi_turn.json` input file are stored in that folder. Result 4 combines the April 2025 TurboQuant paper ([arXiv:2504.19874](https://arxiv.org/abs/2504.19874)) with independent Azure H100 benchmarks.
- **Git LFS data files.** The 19 result JSON files under `TurboQuant-Sub4bit-KV-Cache-Quantization/data/` are stored via Git LFS; a clone without `git lfs pull` sees pointer files, while all summary tables remain in [TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/).
- **Speed and quantization limits.** KV cache quantization trades compute for VRAM: on Qwen3-8B, TurboQuant generated at 45.0 tok/s vs 75.1 tok/s in BF16 (~60%). For weight quantization, INT4 on `linear_attn` layers or MoE Shared Experts degrades accuracy, and quantized reasoning models can overthink and hit truncation limits (see [docs/EXPLANATION.md](docs/EXPLANATION.md) L4.3–L4.4).

## Results

4 results, in the order of the work:

1. [KV cache sizing across four architectures and live vLLM verification](#result-1-kv-cache-sizing-across-four-architectures-and-live-vllm-verification): at 32K tokens (BF16, batch 1), KV cache drops from 3.00 GiB on Qwen3-30B (GQA) to 1.65 GiB on GLM-4.7-Flash (MLA, −45%), 0.625 GiB on Qwen3.5-35B-A3B (Hybrid Attention, −79%), and 0.19 GiB on Nemotron-3-Nano-30B (Hybrid Mamba, −94%); on Azure H100 NVL 95 GB with vLLM 0.19.0, the Qwen3-8B formula (144 KiB/token) matches vLLM's reported 70.72 GiB pool for 514,944 tokens within 0.01%.
2. [KV cache quantization with Transformers HQQ/Quanto and vLLM FP8](#result-2-kv-cache-quantization-with-transformers-hqqquanto-and-vllm-fp8): on 200 concurrent prompts (`max_new_tokens=1000`, `gradientai/Llama-3-8B-Instruct-Gradient-1048k`), reserved GPU memory drops from 55.99 GB without KV quantization to 29.34 GB with HQQ and 18.94 GB with Quanto; in vLLM, FP8 KV cache halves Qwen3-8B's 32K footprint from 4.5 GiB to 2.25 GiB.
3. [Network-attached KV cache offload on consumer GPUs](#result-3-network-attached-kv-cache-offload-on-consumer-gpus): in the adapted 4× RTX 4090 sample table, local NVMe offload increases throughput to ~2.0x (TTFT ~+1%, TPOT ~0%) and network NVMe offload reaches 2.5–4.0x (TTFT ~+2%, TPOT ~0–3%) over a 1.0x VRAM-only baseline.
4. [TurboQuant sub-4-bit KV cache quantization](#result-4-turboquant-sub-4-bit-kv-cache-quantization): the paper reports 4.57× compression at 3.5 bits with 0.997 NIAH recall; on Azure H100 NVL 95 GB (vLLM 0.22.0, Qwen3-8B), TurboQuant 4-bit (4× theoretical KV savings, 4.5 GB vs 18.0 GB at 128K) and 3-bit (5.3×, 3.4 GB) keep full MMLU (14,042 questions) at 72.82% vs 72.91% BF16, pass all 12 long-context NIAH checks up to 29,070 tokens, and average 86.3% / 84.5% vs 88.0% BF16 on 3-run GSM8K (1,319 problems) at 45.0 vs 75.1 tok/s.

Where they come from: Result 1 comes from [docs/EXPLANATION.md](docs/EXPLANATION.md) (dated April 2026) and [scripts/kv_cache_calculator.py](scripts/kv_cache_calculator.py), verified on an Azure H100 NVL 95 GB VM (Driver 595.58.03, CUDA 13.2, vLLM 0.19.0). Result 2 comes from [KV-Cache-Quantization/](KV-Cache-Quantization/) (A100 80 GB PCIe screenshot, Driver 550.54.15, CUDA 12.4, [KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb](KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb), inspired by Benjamin Marie's [Kaitchup post](https://kaitchup.substack.com/p/kv-cache-quantization-for-memory)) and [docs/EXPLANATION.md](docs/EXPLANATION.md) L4.2. Result 3 comes from [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/). Result 4 comes from [TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/), combining [arXiv:2504.19874](https://arxiv.org/abs/2504.19874) (April 2025) with Azure `NC40ads_H100_v5` runs in `spaincentral` on 31 May and 1 June 2026 (vLLM 0.22.0, `lm-eval` v0.4.12).

### Result 1: KV cache sizing across four architectures and live vLLM verification

For standard Transformer layers, KV cache size in bytes is $L \times 2 \times H_{kv} \times D \times T \times B \times b$; for MLA layers, it is $L \times (r_{kv} + d_{rope}) \times T \times B \times b$. Across four ~30B MoE models at 32K tokens, BF16, batch size 1 ([docs/EXPLANATION.md](docs/EXPLANATION.md) Executive Summary and L3.5):

| Model | Architecture | Attention Layers | Per-Token KV | KV Cache @ 32K (vs Baseline) |
|---|---|---:|---:|---:|
| Qwen3-30B-A3B | Standard GQA | 48/48 (100%) | 96 KiB | 3.00 GiB (baseline) |
| GLM-4.7-Flash | Compressed MLA | 47/47 (100%) | 52.9 KiB | 1.65 GiB (−45%) |
| Qwen3.5-35B-A3B | Hybrid Attention | 10/40 (25%) | 20 KiB | 0.625 GiB (−79%) |
| Nemotron-3-Nano-30B | Hybrid Mamba+Attn | 6/52 (12%) | 6 KiB | 0.19 GiB (−94%) |

Reducing the number of attention layers (Hybrid Attention / Hybrid Mamba) cuts KV cache further than per-layer MLA compression. Limits: Nemotron-3-Nano-30B's exact 32K KV cache is 0.1875 GiB (~192 MiB), and the formula excludes Mamba's fixed recurrent state (~100–200 MiB).

Live check on Azure H100 NVL 95 GB (95,830 MiB / 93.6 GiB), vLLM 0.19.0, `Qwen/Qwen3-8B` BF16 (36 layers, 8 KV heads, 128 head dim → 144 KiB/token; 4.5 GiB at 32K; 18.0 GiB at 128K), `--max-model-len 32768 --gpu-memory-utilization 0.95` ([docs/EXPLANATION.md](docs/EXPLANATION.md) L5.2):

| Metric | Formula Prediction | Live Measurement | Difference |
|---|---:|---:|---:|
| Model weights (BF16) | 16.38 GB (8.19B × 2) | 16.57 GB (16,565 MiB / 16.18 GiB loaded) | +1.2% |
| Total VRAM after vLLM startup | — | 92,049 MiB (89.89 GiB) | — |
| KV pool for 514,944 tokens | 70.72 GiB (514,944 × 144 KiB) | 70.72 GiB reported by vLLM | <0.01% |
| 24K-token inference (FlashAttention v3) | — | 0.1 s | — |

### Result 2: KV cache quantization with Transformers HQQ/Quanto and vLLM FP8

Single-GPU batch check from [KV-Cache-Quantization/](KV-Cache-Quantization/) running `gradientai/Llama-3-8B-Instruct-Gradient-1048k` (4-bit NF4 weights, `torch.float16`, `flash_attention_2`) across 200 concurrent prompts (`max_new_tokens=1000`, notebook `cache_config` set to `nbits=4`, `q_group_size=128`, `residual_length=64`; `nvidia-smi` screenshot shows 1× NVIDIA A100 80 GB PCIe):

| KV Cache Backend | Allocated Before / After | Reserved Before | Reserved After Generation |
|---|---:|---:|---:|
| None (unquantized KV) | 5.31 GB / 5.32 GB | 5.40 GB | 55.99 GB |
| HQQ (`backend="HQQ"`, `nbits=4`) | 5.31 GB / 5.32 GB | 5.40 GB | 29.34 GB |
| Quanto (`backend="quanto"`, `nbits=4`) | 5.31 GB / 5.32 GB | 5.40 GB | 18.94 GB |

In vLLM ([docs/EXPLANATION.md](docs/EXPLANATION.md) L4.2), setting `--kv-cache-dtype fp8` cuts element width from 2 bytes (BF16) to 1 byte (FP8), halving `Qwen3-8B` KV cache at 32K from 4.5 GiB to 2.25 GiB.

Limits: with a single short prompt, KV cache quantization saves little memory; both HQQ and Quanto reduce generation speed, and HQQ is reported slower than Quanto; wall-clock throughput and the exact run date are not recorded in that chapter.

### Result 3: Network-attached KV cache offload on consumer GPUs

When VRAM fills on consumer GPUs (such as RTX 4090 24 GB), offloading computed prefix KV entries to local or network-attached NVMe over RDMA, GPUDirect, or TCP prevents eviction and recomputation across multi-turn chats and GPU nodes. Adapted sample results from [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/) (`4090 ×4, network NVMe`):

| Setup | Requests/sec | Latency TTFT | Latency TPOT |
|---|---:|---:|---:|
| VRAM-only | 1.0x | baseline | baseline |
| NVMe offload (local) | ~2.0x | ~+1% | ~0% |
| NVMe offload (network) | 2.5–4.0x | ~+2% | ~0–3% |

Limits: these numbers come from the chapter's adapted write-up of the Medium source article rather than raw benchmark logs stored in this repository; the multi-turn script is embedded in that chapter's README and no `generate_multi_turn.json` input dataset is included.

### Result 4: TurboQuant sub-4-bit KV cache quantization

TurboQuant ([arXiv:2504.19874](https://arxiv.org/abs/2504.19874), April 2025) applies a random orthogonal rotation, an offline Lloyd-Max scalar codebook, and a 1-bit QJL residual correction so inner products remain unbiased without calibration data (distortion ≤2.7× Shannon's lower bound; 4.57× compression at 3.5 bits and 6.4× at 2.5 bits; 0.997 NIAH score on Llama-3.1-8B up to 104K, matching FP16 0.997).

Independent benchmark on Azure `NC40ads_H100_v5` (H100 NVL 95 GB, `spaincentral`, vLLM 0.22.0, `lm-eval` v0.4.12, 31 May–1 June 2026) for `Qwen/Qwen3-8B` ([TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/)):

| Metric | BF16 (`auto`) | FP8 (`fp8_e4m3`) | TQ 4-bit (`turboquant_4bit_nc`) | TQ 3-bit (`turboquant_3bit_nc`) |
|---|---:|---:|---:|---:|
| MMLU (14,042 questions, 2-shot) | 72.91% | 72.74% | 72.82% | 72.82% |
| GSM8K (1,319 problems, 3-run avg) | 88.0% | 87.2% | 86.3% | 84.5% |
| NIAH 8K / 16K / 32K (up to 29,070 tokens) | Pass (3/3) | Pass (3/3) | Pass (3/3) | Pass (3/3) |
| Speed (1,242-tok prompt, 64 out tok) | 75.1 tok/s | 68.4 tok/s | 45.0 tok/s | 45.0 tok/s |
| Theoretical KV cache at 128K (compression) | 18.0 GB (1×) | 9.0 GB (2×) | 4.5 GB (4×) | 3.4 GB (5.3×) |

Scale check on `Qwen3.5-27B` full MMLU (14,042 questions): BF16 84.37%, TQ 4-bit 84.32%, TQ 3-bit 84.32% (0.05% spread). GSM8K 3-run spreads on Qwen3-8B: BF16 0.0% (88.0% / 88.0% / 88.0%), TQ 4-bit 1.1% (85.7% / 86.6% / 86.7%, −1.7% average), TQ 3-bit 0.5% (84.2% / 84.5% / 84.7%, −3.5% average).

Limits: theoretical 128K KV cache figures omit metadata overhead (rotation matrix Π, QJL matrix S, residual norms γ); generation speed drops to ~60% of BF16 (45.0 vs 75.1 tok/s); 27B GSM8K was excluded because `max_model_len=4096` truncated chain-of-thought (BF16 scored 35.3%); raw JSON files in `data/` are Git LFS pointers in a plain clone.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline test suite, 15 tests (step 1) | your machine | under 1 second | no Azure charge |
| KV cache size from HuggingFace `config.json` (step 2, result 1) | your machine | not recorded | no Azure charge |
| vLLM 0.19.0 sizing check, `Qwen/Qwen3-8B` BF16 (step 3, result 1) | Azure GPU VM with H100 NVL 95 GB | not recorded; one 24K-token inference took 0.1 s | no price: the VM size is not recorded |
| Transformers HQQ / Quanto notebook, 200 prompts (step 4, result 2) | GPU VM with 1 × A100 80 GB PCIe (chapter screenshot) | not recorded | no price: the VM size is not recorded |
| Network-attached NVMe offload benchmark (result 3) | 4 × RTX 4090 with network NVMe (sample table adapted from the Medium article) | not recorded | no price: the VM size is not recorded |
| TurboQuant NIAH, speed and 30 + 20 question checks, `Qwen/Qwen3-8B`, 4 KV configs (result 4) | Azure `Standard_NC40ads_H100_v5` (1 × H100 NVL 95 GB), `spaincentral` | not recorded for the stage; each logged generate call took 0.2 to 6.1 s | 9.07 USD per hour |
| Full MMLU (14,042 questions) and GSM8K (1,319 problems), `Qwen/Qwen3-8B`, 4 KV configs (step 5, result 4) | Azure `Standard_NC40ads_H100_v5`, `spaincentral` | 38.4 minutes: BF16 731 s, FP8 485 s, TQ 4-bit 537 s, TQ 3-bit 552 s | 5.81 USD |
| GSM8K (1,319 problems) run 3 times, `Qwen/Qwen3-8B`, BF16 / TQ 4-bit / TQ 3-bit (result 4) | Azure `Standard_NC40ads_H100_v5`, `spaincentral` | 20.4 minutes: 106 s per BF16 run, 142 to 143 s per TQ 4-bit run, 159 to 160 s per TQ 3-bit run | 3.09 USD |
| Full MMLU and GSM8K, `Qwen3.5-27B` scale check, BF16 / TQ 4-bit / TQ 3-bit (result 4) | Azure `Standard_NC40ads_H100_v5`, `spaincentral` | 91.5 minutes: BF16 1,920 s, TQ 4-bit 1,860 s, TQ 3-bit 1,710 s | 13.84 USD |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` 3 times with Python 3.13 on Windows, about 0.2 seconds per run. The 0.1 s inference time is from [docs/EXPLANATION.md](docs/EXPLANATION.md) L5.2. The TurboQuant times are fields that the runs wrote into the Git LFS files in [TurboQuant-Sub4bit-KV-Cache-Quantization/data/](TurboQuant-Sub4bit-KV-Cache-Quantization/data/) (run `git lfs pull` to read them): `total_evaluation_time_seconds` in the 16 result files that lm-eval v0.4.12 wrote on 1 June 2026 (`results_*` for Qwen3-8B, `repeat_run1_*` to `repeat_run3_*` for the 3 GSM8K runs, `27b_*` for Qwen3.5-27B), and `gen_s`, `time_s`, `mmlu_time_s` and `gsm8k_time_s` in [turboquant_benchmark.json](TurboQuant-Sub4bit-KV-Cache-Quantization/data/turboquant_benchmark.json), [niah_longctx.json](TurboQuant-Sub4bit-KV-Cache-Quantization/data/niah_longctx.json) and [turboquant_accuracy.json](TurboQuant-Sub4bit-KV-Cache-Quantization/data/turboquant_accuracy.json). The ~8 hours in the Steps table is the expected runtime written at the top of [turboquant_full_eval.sh](TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh), not a measurement. Nothing in this folder records a stage time for steps 2 to 4 or for result 3, or the VM size used in steps 3 and 4. Prices are Linux pay-as-you-go list prices from the Azure Retail Prices API, read on 8 December 2026: `Standard_NC40ads_H100_v5` costs 9.074 USD per hour in `spaincentral`, the region of the TurboQuant runs. They cover only the time lm-eval logged; VM setup, model downloads, the time between runs, idle time, storage and network are not included.

## Steps

These steps run the offline verification suite, calculate KV cache memory for HuggingFace models, and reproduce the GPU benchmarks documented in the chapters.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git clone`, `python -m unittest discover -s tests` | seconds |
| 2 | your machine | compute KV cache size from HuggingFace `config.json` | `python scripts/kv_cache_calculator.py Qwen/Qwen3-8B` | seconds |
| 3 | GPU VM (H100 NVL 95 GB) | run vLLM BF16 / FP8 sizing check | `python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3-8B --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.95` | not recorded |
| 4 | GPU VM (A100 80 GB) | run Transformers HQQ / Quanto KV quantization cells | open `KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb` | not recorded |
| 5 | GPU VM (H100 NVL 95 GB) | serve TurboQuant or run full `lm-eval` suite | `vllm serve Qwen/Qwen3-8B --kv-cache-dtype turboquant_4bit_nc --max-model-len 8192` or `bash TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh` | ~8 hours for all 4 configs (~2 hours per config) |

Prerequisites:

- **Offline tests (Step 1).** Python 3 standard library only; no GPU, no Azure account, and no network access.
- **KV cache calculator (Step 2).** Python with `requests` (`pip install -r requirements.txt`) and HTTPS access to `huggingface.co`.
- **vLLM sizing and FP8 check (Step 3).** A CUDA GPU with vLLM installed (verified on Azure H100 NVL 95 GB, Driver 595.58.03, CUDA 13.2, vLLM 0.19.0).
- **Transformers HQQ/Quanto chapter (Step 4).** Single 80 GB GPU (A100 80 GB PCIe in the chapter screenshot, Driver 550.54.15, CUDA 12.4) with `transformers` (git main), `torch`, `hqq`, `quanto`, `bitsandbytes`, `datasets`, `accelerate`, and `flash-attn`.
- **TurboQuant chapter (Step 5).** Single H100 NVL 95 GB (`NC40ads_H100_v5`), vLLM 0.22.0 supporting `turboquant_3bit_nc` / `turboquant_4bit_nc`, and `lm-eval` v0.4.12.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/KV-Cache-Deep-Dive
cd Deep-Learning/KV-Cache-Deep-Dive

python -m unittest discover -s tests
```

The last command needs no GPU or network access and ends with:

```text
Ran 15 tests in <n>s

OK
```

### 2. Calculate KV cache size for any HuggingFace model

```bash
pip install -r requirements.txt

python scripts/kv_cache_calculator.py Qwen/Qwen3-8B
python scripts/kv_cache_calculator.py Qwen/Qwen3.5-35B-A3B
python scripts/kv_cache_calculator.py zai-org/GLM-4.7-Flash
python scripts/kv_cache_calculator.py nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16
```

Expected output for `Qwen/Qwen3-8B` (from [docs/EXPLANATION.md](docs/EXPLANATION.md)):

```text
Model: Qwen/Qwen3-8B
Architecture: gqa
  layers:                        36
  num_kv_heads:                   8
  head_dim:                     128
  per_token_bytes:          147456
  per_token_kib:             144.0
  context_length:            32768
  total_gib:                4.5000

  >>> KV Cache = 4.5000 GiB (4.8318 GB) for 32768 tokens, batch=1
```

### 3. Verify live VRAM allocation and FP8 KV cache in vLLM

```bash
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-8B \
    --dtype bfloat16 \
    --max-model-len 32768 \
    --gpu-memory-utilization 0.95

vllm serve Qwen/Qwen3-8B --kv-cache-dtype fp8
```

On Azure H100 NVL 95 GB with vLLM 0.19.0, the BF16 server loaded 16,565 MiB (16.18 GiB), reserved 92,049 MiB (89.89 GiB) after startup, and reported 70.72 GiB available for KV cache with a capacity of 514,944 tokens.

### 4. Run the chapter benchmarks

- **Transformers HQQ / Quanto:** open [KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb](KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb) and execute its cells for HQQ, Quanto, and unquantized KV cache on `gradientai/Llama-3-8B-Instruct-Gradient-1048k` (200 prompts, `max_new_tokens=1000`).
- **Network-attached NVMe offload:** see the embedded `benchmark_serving_multi_turn.py` example in [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/) and supply your own `generate_multi_turn.json` workload file.
- **TurboQuant in vLLM 0.22.0:** replace `YOUR_MODEL_PATH` inside [TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh](TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh) or serve directly:

```bash
vllm serve Qwen/Qwen3-8B \
    --kv-cache-dtype turboquant_4bit_nc \
    --max-model-len 8192

bash TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh
```

Expected output from `turboquant_full_eval.sh`: per-configuration MMLU and GSM8K summaries printed after each run, ending with `FULL_BENCHMARK_DONE`.

### If a step stops

| You see | Do |
|---|---|
| `Please install requests: pip install requests` | run `pip install -r requirements.txt` before running `scripts/kv_cache_calculator.py` |
| HTTP 401 / 404 or connection error from `fetch_config` | check the HuggingFace model ID, network access to `huggingface.co`, or authentication for gated models |
| `ValueError: No hybrid_override_pattern found.` | verify the target model's `config.json` includes `hybrid_override_pattern` before invoking hybrid Mamba layer counting |
| Quantized reasoning model truncates outputs (`~70%` vs `~30%` on AIME25) or 27B GSM8K drops sharply (35.3% at `max_model_len=4096`) | raise `--max-model-len` or set `max_completion_tokens` so chain-of-thought output is not cut off |
| Accuracy collapses after INT4 weight quantization on a hybrid or MoE model | keep sensitive layers in 16-bit (for example `--ignore_layers "linear_attn"` and MoE Shared Experts; see [docs/EXPLANATION.md](docs/EXPLANATION.md) L4.3) |
| vLLM rejects `--kv-cache-dtype turboquant_4bit_nc` or `turboquant_3bit_nc` | upgrade to vLLM 0.22.0 or a build that includes PR #38479+ |
| `turboquant_full_eval.sh` or `turboquant_accuracy_test.py` fails on `YOUR_MODEL_PATH` | replace `YOUR_MODEL_PATH` (and `YOUR_27B_MODEL_PATH` in `turboquant_comprehensive.sh`) with your local model directory or HuggingFace model ID |
| Multi-GPU tensor parallelism (`--tp N`) fails to initialize | choose `N` so it evenly divides `num_attention_heads` (see [docs/EXPLANATION.md](docs/EXPLANATION.md) L5.4) |
| `flash-attn` or quantization backend import fails in `Quantize_the_KV_Cache.ipynb` | run cell 1 of the notebook to upgrade `transformers` and install `hqq`, `quanto`, `bitsandbytes`, and `flash-attn --no-build-isolation` |
