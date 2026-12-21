# LLM Quantization Methods Compared: AutoRound, GPTQ, AWQ, NVFP4, BitNet and VPTQ

[![Methods](https://img.shields.io/badge/methods-4--bit%20%C2%B7%20NVFP4%20%C2%B7%202--bit%20%C2%B7%201.58--bit-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-H100%20NVL%2094GB%20%C2%B7%20A100%2080GB-0078D4)](#results)
[![Dates](https://img.shields.io/badge/dates-2024--08%20to%202026--01-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-16%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Choosing a quantization method for open-weight large language models requires trading off weight memory, inference throughput, accuracy retention, calibration sensitivity and GPU hardware support. This topic folder consolidates 3 sets of quantization comparisons and experiments into one reference — moving the earlier AutoRound/GPTQ/AWQ/bitsandbytes guide to [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and keeping the merged [`NVFP4/`](NVFP4/) and [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) folders intact (apart from two clarifications added on 2026-12-09: the 2-bit results table now labels its last column as the non-quantized model's lead, and the centroid note says the example uses 65,536 centroids) — to answer 3 questions:

1. How do 4-bit AutoRound, GPTQ, AWQ and bitsandbytes (plus 2-bit AQLM) compare in weight memory, Open LLM Leaderboard accuracy and vLLM inference throughput on `Meta-Llama-3.1-8B-Instruct`, how does AutoRound scale to `Qwen2.5-72B-Instruct` on a single H100 NVL 94 GB GPU, and how strongly does each method depend on the calibration dataset? See [`docs/EXPLANATION.md`](docs/EXPLANATION.md).
2. How does NVIDIA's NVFP4 (FP4 E2M1 with block-16 FP8 E4M3 local scales and a tensor-level FP32 global scale) compare against MXFP4 and INT4 in quantization error, disk footprint and throughput, and what speedup does it achieve on Blackwell versus H100? See [`NVFP4/`](NVFP4/).
3. How much memory and MMLU accuracy do 1.58-bit BitNet and 2-bit VPTQ trade off, and at what model size across `Qwen2.5-Instruct` (0.5B to 32B) does 4-bit bitsandbytes NF4 drop to negligible accuracy loss on `mmlu_abstract_algebra`? See [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/).

The answers are under [Results](#results), and the commands to verify and reproduce each part are under [Steps](#steps). Detailed explanations and code snippets from the original root guide live in [`docs/EXPLANATION.md`](docs/EXPLANATION.md), and what the offline tests assert is documented in [`docs/TESTING.md`](docs/TESTING.md). For component-level BF16, FP8, NVFP4 and MXFP4 precision of large Mixture-of-Experts checkpoints (550B–975B), see [`../Large-MoE-Precision-and-Deployment-Guide/`](../Large-MoE-Precision-and-Deployment-Guide/).

<img src="images/wx-6d47a4934ba1.webp" width="900" alt="Bar chart comparing vLLM 0.5.4 inference throughput in tokens per second on Meta-Llama-3.1-8B-Instruct across 7 configurations: Original 16-bit at 4681.85 tokens/s, AutoRound 4-bit symmetric at 4571.29 tokens/s, GPTQ 4-bit at 4564.59 tokens/s, AWQ 4-bit at 4509.58 tokens/s, AutoRound 4-bit asymmetric at 3869.90 tokens/s, bitsandbytes 4-bit at 2774.51 tokens/s, and AQLM 2-bit at 2625.73 tokens/s.">

What the figure shows: vLLM 0.5.4 throughput (tokens/s, 1000 prompts, input 100 tokens, output 250 tokens) across 7 precision configurations on `Meta-Llama-3.1-8B-Instruct`. Symmetric 4-bit AutoRound, GPTQ and AWQ run through Marlin kernels near BF16 speed (4509.58 to 4571.29 tokens/s vs 4681.85 tokens/s), while asymmetric AutoRound, bitsandbytes 4-bit and 2-bit AQLM run slower without Marlin optimization. Source: [The Kaitchup](https://kaitchup.substack.com/p/the-best-quantization-methods-to); the full vLLM 0.5.4 benchmark logs are archived in [`docs/EXPLANATION.md`](docs/EXPLANATION.md).

4 things to know before you start:

- **Consolidation and dates.** Until 2026-12-07, [`NVFP4/`](NVFP4/) and [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) were separate folders; they stay intact here with their original READMEs and scripts. Recorded work spans 2024-08 to 2026-01: 8B vLLM throughput logs on 2024-08-09, local 4-bit quantization on 2024-08-17, `Qwen2.5-72B-Instruct` AutoRound quantization on 2024-12-11, calibration-dataset runs committed on 2024-11-11, NVFP4 analysis on 2025-09-03 and H100 end-to-end validation on 2025-10-31, and 4-bit threshold tests on 2026-01-05 and 2026-01-17. Commits of the earlier history, kept under the tag `audio-assets-v1`, record these dates: `1cad21e6` (2024-08-17) added the guide with the `08-09` vLLM logs and the `Aug 17` file listing, `3f7ddec1` (2024-11-11) the calibration comparisons, `dd27565e` (2025-09-03) the NVFP4 analysis with the Blackwell numbers, and `aa666043` (2025-10-31) `end_to_end_nvfp4.py` with its H100 results.
- **Point-in-time versions.** All numbers reflect the library versions recorded at experiment time: `vLLM 0.5.4` as of 2024-08, `vLLM 0.10.0` as of 2025-09 (the 2025-10-31 H100 run pins no version: [`NVFP4/requirements.txt`](NVFP4/requirements.txt) lists `vllm`), and `lm-eval 0.4.9.2` with `transformers 4.47.1` / `4.57.3` and `bitsandbytes 0.45.0` / `0.49.0` as of 2026-01. Check current upstream documentation before reusing commands on newer stacks.
- **Evidence boundaries.** Author-run Azure GPU experiments cover `Qwen2.5-72B-Instruct` AutoRound on `NC40ads_H100_v5` (H100 NVL 94 GB), `Llama-3.1-8B-Instruct` NVFP4 W4A16/W4A4 on H100 NVL 94 GB, and 2-bit VPTQ plus 4-bit `Qwen2.5` threshold tests on `Standard_NC24ads_A100_v4` (A100 80 GB). The 8B multi-method charts and Blackwell RTX 6000 Pro 70B benchmarks cite Benjamin Marie (The Kaitchup). Raw log files referenced in [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) (`logs/phase2_*.log`) are not committed in this repository, and `images/threshold_curve.png` in that chapter is a demo plot generated when `results/raw/*.json` is absent rather than a plot of the 100-question MMLU Abstract Algebra run.
- **Offline tests and Git LFS.** Running `python -m unittest discover -s tests -v` executes 16 standard-library checks with no GPU or network access. `Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json` is stored in Git LFS and requires `git lfs pull` to materialize its JSON body.

## Results

3 results, in the order of the work:

1. [AutoRound, GPTQ, AWQ, bitsandbytes and calibration sensitivity](#result-1-autoround-gptq-awq-bitsandbytes-and-calibration-sensitivity): on `Meta-Llama-3.1-8B-Instruct` with `vLLM 0.5.4`, symmetric 4-bit AutoRound (`4571.29` tokens/s, `5.3494` GB weights), GPTQ (`4564.59` tokens/s) and AWQ (`4509.58` tokens/s) stay close to BF16 (`4681.85` tokens/s, `14.9888` GB); on a single H100 NVL 94 GB, AutoRound quantized `Qwen2.5-72B-Instruct` (`560/561` modules) in `5037.20` seconds (vLLM loading `297.20` s, throughput `39.9` to `1642.26` tokens/s from batch 1 to 128), and AutoRound and AWQ showed lower calibration-dataset sensitivity than GPTQ.
2. [NVFP4 on Blackwell versus H100](#result-2-nvfp4-on-blackwell-versus-h100): NVFP4 (~`4.5` bits/value, block-16 FP8 scales plus tensor FP32 scale) reaches `3358` tok/s (~`2.35×` INT4 at `1431` tok/s) on Blackwell RTX 6000 Pro (`Llama-3.3-70B-Instruct`, `44` GB vs `37` GB INT4); on H100 NVL 94 GB (`Llama-3.1-8B-Instruct`), pure model memory drops `2.66×` (`14.96` GB to `5.62` GB) while W4A16 (`223.0` tok/s, `1.49×`) and W4A4 (`231.1` tok/s, `1.54×`) differ by only `3.6%` over BF16 (`149.6` tok/s) because H100 has no native FP4 Tensor Cores.
3. [Ultra-low-bit quantization and the 4-bit precision-loss threshold](#result-3-ultra-low-bit-quantization-and-the-4-bit-precision-loss-threshold): 2-bit VPTQ reduced `Llama-3.1-8B-Instruct` memory to `17%` of 16-bit with 0-shot MMLU moving from `68.09%` to `63.88%` (`-4.21` percentage points); across `Qwen2.5-Instruct` (`0.5B` to `32B`) on 100 questions of `mmlu_abstract_algebra`, 4-bit bitsandbytes NF4 loss dropped from `3%–8%` at `≤7B` (including a reproducible non-monotonic `7%` drop at `7B`, `0.58` to `0.51`, vs `3%` at `3B`) to `≤1%` at `≥14B` (`0.66` to `0.65` at `14B`, `0.65` to `0.66` at `32B`).

Where they come from: Result 1 comes from the 2024-08-09 vLLM 0.5.4 logs, the 2024-08-17 local 4-bit quantizations, the 2024-12-11 `Qwen2.5-72B-Instruct` AutoRound run on Azure `NC40ads_H100_v5`, and the 2024-11-11 calibration-dataset comparisons archived in [`docs/EXPLANATION.md`](docs/EXPLANATION.md). Result 2 comes from the 2025-09-03 NVFP4 analysis (citing NVIDIA's [NVFP4 blog](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/) and Benjamin Marie's [Blackwell benchmark](https://kaitchup.substack.com/p/nvfp4-same-accuracy-with-23-higher)) and the 2025-10-31 H100 validation run of [`NVFP4/end_to_end_nvfp4.py`](NVFP4/end_to_end_nvfp4.py) recorded in [`NVFP4/`](NVFP4/). Result 3 comes from the BitNet, 2-bit VPTQ and 2026-01-05 / 2026-01-17 4-bit threshold runs on Azure `Standard_NC24ads_A100_v4` recorded in [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/), with offline parity checks in [`docs/TESTING.md`](docs/TESTING.md).

Also in this folder since 21 December 2026: [`INT4-vs-NVFP4-on-B300/`](INT4-vs-NVFP4-on-B300/README.md), which compiles one Triton GEMM for the B300 instruction set (`sm_103a`) on a CPU and reads four Qwen3-8B 4-bit checkpoints. An INT4 (W4A16) checkpoint multiplies as BF16, and its kernel carries 1,340 LOP3 and 1,154 PRMT instructions against 581 and 448 for plain BF16; the Blackwell tensor core instruction `tcgen05.mma` has FP4 kinds but no INT4 kind (`Unknown modifier '.kind::i4'`), and NVFP4 compiles to `UTCOMMA.BLOCK16`.

### Result 1: AutoRound, GPTQ, AWQ, bitsandbytes and calibration sensitivity

On `Meta-Llama-3.1-8B-Instruct` (`vLLM 0.5.4`, 1000 prompts, input 100 tokens, output 250 tokens, `max_model_len=512`, logs from 2024-08-09 in [`docs/EXPLANATION.md`](docs/EXPLANATION.md)), Marlin-backed symmetric 4-bit formats keep throughput within 4% of BF16 while cutting loaded weight memory by 64%:

| Model and quantization method (`Meta-Llama-3.1-8B-Instruct`) | vLLM runtime kernel | Loaded weights (GB) | Request throughput (req/s) | Token throughput (tokens/s) |
|---|---|---:|---:|---:|
| Original BF16 | default | 14.9888 | 13.38 | 4681.85 |
| AutoRound GPTQ 4-bit symmetric | `gptq_marlin` | 5.3494 | 13.06 | 4571.29 |
| GPTQ 4-bit | `gptq_marlin` | 5.3494 | 13.04 | 4564.59 |
| AWQ 4-bit | `awq_marlin` | 5.3748 | 12.88 | 4509.58 |
| AutoRound GPTQ 4-bit asymmetric | `gptq` (non-Marlin) | 5.3767 | 11.06 | 3869.90 |
| bitsandbytes 4-bit (`--enforce_eager`) | `bitsandbytes` | 5.3421 | 7.93 | 2774.51 |
| AQLM PV 2-bit (`1x16`) | `aqlm` | 3.8458 | 7.50 | 2625.73 |

The accompanying accuracy chart ([`images/wx-12f258d063a7.webp`](images/wx-12f258d063a7.webp), stacked Arc Challenge `acc_norm` and MMLU `acc`) and memory chart ([`images/wx-fa3053f2dda2.webp`](images/wx-fa3053f2dda2.webp), in GB) show the same 7 configurations without printed values: in accuracy, the 4-bit bars stay close to 16-bit, GPTQ 4-bit is a little lower and AQLM 2-bit clearly lower; in memory, the five 4-bit bars have one height, well below 16-bit, and AQLM 2-bit is lowest. Per-method scores and memory sizes were not recorded.

On 2024-12-11, quantizing `Qwen/Qwen2.5-72B-Instruct` with AutoRound (`bits=4, group_size=128, sym=True, nsamples=128, iters=512, low_gpu_mem_usage=True`) on a single Azure `NC40ads_H100_v5` (H100 NVL 94 GB, 40 CPU cores, 320 GB RAM) finished 80 transformer layers in 83 minutes 57 seconds:

```text
Quantizing model.layers.79: 100%|██████████| 80/80 [1:23:37<00:00, 63.50s/it]
2024-12-11 09:48:59 INFO autoround.py L340: quantization tuning time 5037.20
2024-12-11 09:48:59 INFO autoround.py L356: Summary: quantized 560/561 in the model,  ['lm_head'] have not been quantized
```

<img src="images/autoround_72b_inference.png" width="900" alt="Terminal output of vLLM inference on Qwen2.5-72B-Instruct-AutoRound-GPTQ-4bit on H100 NVL 94 GB with max_tokens=1000: loading time 297.20 seconds, throughput scaling from 39.9 tokens/s at batch size 1 to 1642.26 tokens/s at batch size 128.">


Calibration-dataset comparisons on `Qwen2.5-7B` (default English calibration vs French Wikipedia `wikipedia-20220301-fr-sample-10k`, committed 2024-11-11 as `3f7ddec1`, now in [`docs/EXPLANATION.md`](docs/EXPLANATION.md)) separate the four methods by calibration sensitivity:

| Quantization method | Calibration dataset dependency | Engineering recommendation |
|---|---|---|
| GPTQ | High (Hessian computed on calibration data; can overfit a narrow domain) | Match the calibration dataset to the target task and language |
| AWQ | Low (activation-aware scaling stays stable across datasets) | Default calibration dataset is usually sufficient |
| AutoRound | Lowest (highest robustness across English and French calibration sets) | Default dataset works for most tasks; add target-language data for non-English workloads |
| bitsandbytes (NF4) | None (data-free quantization) | No calibration required; slower vLLM throughput than Marlin INT4 |

Scope boundary: 8B vLLM numbers are for `vLLM 0.5.4` (2024-08); 72B throughput was measured with a single repeated prompt at `max_tokens=1000` without accuracy evaluation on the 72B checkpoint.

### Result 2: NVFP4 on Blackwell versus H100

[`NVFP4/`](NVFP4/) compares NVIDIA's NVFP4 microscaling format against OCP MXFP4 and standard INT4. NVFP4 pairs FP4 E2M1 elements with an FP8 E4M3 scale per 16 values plus a tensor-level FP32 scale (~`4.5` bits/value, ~`3.5×` smaller than FP16). Because FP8 E4M3 allows fractional scales instead of powers of two (E8M0), reported quantization MSE drops about 9× (`0.08` vs `0.72`), and reported DeepSeek-R1-0528 accuracy drop from FP8 to NVFP4 is `≤1%` across 7 benchmarks.

| Format | Micro-block size | Scale encoding | Hardware acceleration |
|---|---|---|---|
| FP4 (E2M1) | Software-defined | Software scale | No native Tensor Core microscaling |
| MXFP4 (OCP) | 32 values | FP8 E8M0 (power-of-two), no global scale | Cross-vendor OCP standard; emulated on H100/MI300X |
| NVFP4 (NVIDIA) | 16 values | FP8 E4M3 local + FP32 global (~4.5 bits/value) | Native 5th-gen Blackwell Tensor Cores; unpack/emulation on H100 |
| INT4 (AWQ / AutoRound) | 128 values (typical) | FP16 scale (+ optional zero point) | Mature Marlin kernels on Ampere/Hopper/Blackwell |

| Hardware & model | Quantization scheme | Output throughput (tok/s) | Speedup vs baseline | Model size / pure memory | Source & date |
|---|---|---:|---:|---|---|
| Blackwell RTX 6000 Pro · `Llama-3.3-70B-Instruct` | INT4 AutoRound baseline (`vLLM 0.10.0`) | 1431 | 1.00× | 37 GB on disk | Benjamin Marie (2025-09) |
| Blackwell RTX 6000 Pro · `Llama-3.3-70B-Instruct` | NVFP4 W4A4 (`llmcompressor` / NVIDIA FP4) | 3358 (NVIDIA: 3342) | ~2.35× | 44 GB on disk (+7 GB metadata) | Benjamin Marie (2025-09) |
| H100 NVL 94 GB · `Llama-3.1-8B-Instruct` | BF16 baseline (`end_to_end_nvfp4.py`) | 149.6 | 1.00× | 14.96 GB (`transformers`) | Author run (2025-10-31) |
| H100 NVL 94 GB · `Llama-3.1-8B-Instruct` | NVFP4A16 W4A16 (no calibration) | 223.0 | 1.49× | 5.62 GB (2.66× compression) | Author run (2025-10-31) |
| H100 NVL 94 GB · `Llama-3.1-8B-Instruct` | NVFP4 W4A4 (16 calibration samples) | 231.1 | 1.54× | 5.62 GB (2.66× compression) | Author run (2025-10-31) |

Summary output recorded on 2025-10-31 (commit `aa666043`) from [`NVFP4/end_to_end_nvfp4.py`](NVFP4/end_to_end_nvfp4.py) on H100 NVL 94 GB (CUDA 12.8, Python 3.11):

```text
Config      Memory(GB)    Time(s)       Throughput(tok/s) Speedup
----------------------------------------------------------------------
BF16       71.55        1.34          149.6           1.00×
W4A16      71.19        0.90          223.0           1.49×
W4A4       71.19        0.87          231.1           1.54×
```

Scope boundary: H100 lacks native FP4 Tensor Cores, so W4A4 beats W4A16 by only 3.6% (`231.1` vs `223.0` tok/s) and vLLM total VRAM barely changes (`71.55` to `71.19` GB because KV cache dominates). Use W4A16 (or mature INT4) on Hopper GPUs, and reserve full W4A4 NVFP4 for Blackwell. For component-level NVFP4/FP8/MXFP4 verification on 550B–975B MoE models, see [`../Large-MoE-Precision-and-Deployment-Guide/`](../Large-MoE-Precision-and-Deployment-Guide/).

### Result 3: Ultra-low-bit quantization and the 4-bit precision-loss threshold

[`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) covers 3 sub-experiments on Azure `Standard_NC24ads_A100_v4` (A100 80 GB, West Europe):

- **1-bit (1.58-bit ternary) BitNet:** constrains weights to `{-1, 0, 1}` (~`1.58` bits/weight by entropy) with 8-bit activations and `bitnet.cpp` CPU kernels (`I2_S`, `TL1`, `TL2`). The chapter documents the scaling and `RoundClip` math (`gamma=0.4` on a 2×2 example) and CLI commands for `HF1BitLLM/Llama3-8B-1.58-100B-tokens`; no local accuracy table is recorded.
- **2-bit VPTQ (`VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft` vs 16-bit `meta-llama/Llama-3.1-8B-Instruct`):** memory dropped to `17%` of the 16-bit model on A100 80 GB, while 0-shot MMLU accuracy (`lm_eval`) dropped `4.21` percentage points overall:

| MMLU domain (0-shot, `Llama-3.1-8B-Instruct`) | 2-bit VPTQ accuracy | 16-bit baseline accuracy | Accuracy delta (VPTQ vs 16-bit) |
|---|---:|---:|---:|
| Overall MMLU | 63.88% | 68.09% | -4.21 pp |
| Humanities | 58.34% | 64.51% | -6.17 pp |
| STEM | 56.52% | 58.71% | -2.19 pp |
| Social Sciences | 73.19% | 76.93% | -3.74 pp |
| Other | 70.52% | 74.28% | -3.76 pp |

- **4-bit precision-loss threshold (2026-01-05, Runs 1–3; Run 4 on 2026-01-17):** `Qwen2.5-Instruct` (`0.5B` to `32B`) FP16 vs `unsloth/Qwen2.5-*-Instruct-bnb-4bit` (bitsandbytes NF4) on `mmlu_abstract_algebra`, 0-shot, first 100 sequential questions (`lm-eval 0.4.9.2`, `transformers 4.47.1`, `bitsandbytes 0.45.0`; all 3 runs `seed=0, 0, 42` produced identical scores, and Run 4 with `transformers 4.57.3` + `bitsandbytes 0.49.0` reproduced the 3B `-3%` and 7B `-7%` drops):

| Model (`Qwen2.5-Instruct`) | Size | Original FP16 acc | 4-bit NF4 acc | Accuracy delta | Stderr |
|---|---:|---:|---:|---:|---:|
| `Qwen2.5-0.5B-Instruct` | 0.5B | 0.32 | 0.24 | -8% | ±4.7% |
| `Qwen2.5-1.5B-Instruct` | 1.5B | 0.37 | 0.30 | -7% | ±4.9% |
| `Qwen2.5-3B-Instruct` | 3B | 0.48 | 0.45 | -3% | ±5.0% |
| `Qwen2.5-7B-Instruct` | 7B | 0.58 | 0.51 | -7% | ±5.0% |
| `Qwen2.5-14B-Instruct` | 14B | 0.66 | 0.65 | -1% | ±4.8% |
| `Qwen2.5-32B-Instruct` | 32B | 0.65 | 0.66 | +1% (~0%) | ±4.8% |

Scope boundary: on this single 100-question task and model family, the low-loss threshold falls between `7B` and `14B` (with a non-monotonic `7%` loss at `7B` > `3%` at `3B`; the `+1%` at `32B` is within the `±4.8%` standard error). Qwen2.5 has no official size between 7B and 14B; only bitsandbytes NF4 was evaluated in the table above; and the raw `logs/phase2_*.log` files are not stored in this repository.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests of step 1 (`python -m unittest discover -s tests`) | your machine | under 1 second: 16 tests in 0.049 s on 8 December 2026 | no Azure charge |
| vLLM throughput runs of `Meta-Llama-3.1-8B-Instruct` in 7 configurations (result 1) | GPU not named in the log | 10 min 51 s for the 7 runs of 1000 prompts, 1 min 14 s to 2 min 13 s each; model loading not included | no price: VM size not recorded for these runs |
| 4-bit quantization of `Meta-Llama-3.1-8B-Instruct` with AutoRound, GPTQ, bitsandbytes and AWQ (result 1) | GPU not named in the output | not recorded | no price: VM size not recorded for these runs |
| AutoRound 4-bit quantization of `Qwen2.5-72B-Instruct` (result 1) | Azure `NC40ads_H100_v5` (1 × H100 NVL 94 GB, 40 CPU cores, 320 GB RAM), Korea Central | 5037.20 s (83 min 57 s) of quantization tuning; loading and saving the model not included | 13.18 USD at 9.423 USD per hour (Korea Central) |
| vLLM inference test of the 4-bit `Qwen2.5-72B-Instruct`, batch sizes 1 to 128 (result 1) | the same VM | 297.20 s to load the model, then 4 min 40 s for the 8 batch sizes, from 23 s at batch size 1 to 1 min 08 s at batch size 128 | 1.51 USD for 9 min 37 s at 9.423 USD per hour (Korea Central) |
| Calibration-dataset comparison on `Qwen2.5-7B` with AutoRound and AWQ (result 1) | 1 × A100 80GB PCIe in the nvidia-smi output of the AutoRound run; Azure VM size not recorded | AWQ with the French Wikipedia set: 10 min 31 s for its 28 layers; AutoRound runs: not recorded | no price: VM size not recorded |
| NVFP4 end-to-end script on `Llama-3.1-8B-Instruct`: W4A16 and W4A4 quantization, vLLM and memory tests (result 2) | 1 × H100 NVL 94 GB, CUDA 12.8, Python 3.11; Azure VM size not recorded | vLLM generation: 1.34 s (BF16), 0.90 s (W4A16), 0.87 s (W4A4); quantization and the whole script: not recorded | no price: VM size not recorded |
| 1.58-bit BitNet with `bitnet.cpp` (result 3) | CPU kernels; the chapter gives the commands and no run output | not recorded | no price: no run recorded |
| 2-bit VPTQ: quantization, memory check and 0-shot MMLU with `lm_eval` (result 3) | Azure `Standard_NC24ads_A100_v4` (1 × A100 80GB PCIe) | not recorded | 3.673 USD per hour (East US; the chapter names no region for this part) |
| 4-bit threshold runs 1 to 4 on `Qwen2.5-Instruct` 0.5B to 32B (result 3) | Azure `Standard_NC24ads_A100_v4` (1 × A100 80GB PCIe), West Europe | not recorded | 4.775 USD per hour (West Europe) |

Where these come from: the 8B times are the vLLM progress bars of the log in [`docs/EXPLANATION.md`](docs/EXPLANATION.md), and the 72B quantization time is the `quantization tuning time 5037.20` line of the same page. The 72B inference times are read from [`images/autoround_72b_inference.png`](images/autoround_72b_inference.png), and Korea Central is the host name `h100vm.koreacentral.cloudapp.azure.com` in the CPU screenshot [`images/wx-aa53b8321683.webp`](images/wx-aa53b8321683.webp) of the same 72B section. The A100 of the calibration comparison is the nvidia-smi output in [`images/dataset_quant_process.png`](images/dataset_quant_process.png), and the AWQ time is the progress bar in [`images/dataset_quant_awq.png`](images/dataset_quant_awq.png). The NVFP4 times are the summary output in [`NVFP4/readme.md`](NVFP4/readme.md); the A100 VM size and West Europe come from [`Ultra-Low-Bit-Quantization-Experiments/readme.md`](Ultra-Low-Bit-Quantization-Experiments/readme.md); the offline tests in [`tests/test_offline.py`](tests/test_offline.py) were timed on 8 December 2026. [`docs/EXPLANATION.md`](docs/EXPLANATION.md) names `NC40ads_H100_v5` for all of its experiments, but the 8B log and outputs name no GPU and the calibration screenshot shows an A100, so those rows carry no price. Prices are Azure Retail Prices API list prices for Linux pay-as-you-go, read on 8 December 2026. The figures leave out storage, network, model downloads, idle VM time, and the loading and saving steps that the logs do not time. The Blackwell RTX 6000 Pro numbers of result 2 and the 8B charts of result 1 come from Benjamin Marie and have no time or cost here.

## Steps

Follow these steps to verify the folder offline and reproduce the GPU experiments on your own VM.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the 16 offline tests | `git clone`, `python -m unittest discover -s tests -v` | under 1 minute |
| 2 | GPU VM (H100 NVL 94 GB) | run 4-bit AutoRound / GPTQ / AWQ / bitsandbytes and vLLM throughput benchmark | `python benchmark_throughput.py ...` and snippets in `docs/EXPLANATION.md` | ~84 minutes for Qwen2.5-72B AutoRound; not recorded for 8B |
| 3 | GPU VM (H100 or Blackwell) | run end-to-end NVFP4 W4A16/W4A4 quantization and vLLM benchmark | `python3 end_to_end_nvfp4.py` (in `NVFP4/`) | 30 to 45 minutes (first run with download) |
| 4 | GPU VM (A100 80 GB) | check environment and run 4-bit precision-loss threshold evaluation | `bash scripts/00_check_environment.sh`, `bash scripts/phase2_100samples.sh` | not recorded |

The Qwen2.5-72B time in step 2 comes from the quantization log in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); the other times are estimates for a first run, not measurements.

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, Azure subscription or network call is required.
- **GPU hardware (Steps 2–4).** Step 2 was run on Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB, 40 CPU cores, 320 GB RAM); Step 3 was tested on H100 NVL 94 GB (CUDA 12.8, Python 3.11) and requires Blackwell for native FP4 Tensor Core acceleration; Step 4 was run on Azure `Standard_NC24ads_A100_v4` (A100 80 GB, ≥40 GB VRAM for 14B, ≥70 GB VRAM for 32B) with ≥100 GB free disk space.
- **Packages & Hugging Face access.** Gated access to `meta-llama/Meta-Llama-3.1-8B-Instruct` or `meta-llama/Llama-3.1-8B-Instruct` for Steps 2 and 3; `NVFP4/requirements.txt` (`datasets`, `llmcompressor`, `torch`, `transformers`, `vllm`) for Step 3; `lm-eval`, `transformers`, `bitsandbytes`, `torch`, `accelerate` for Step 4.
- **Git LFS.** Run `git lfs pull` if you need the materialized JSON of `Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json`.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Quantization-Methods-Comparison-and-Practice
cd Deep-Learning/Quantization-Methods-Comparison-and-Practice

python -m unittest discover -s tests -v
```

The offline test suite ends with:

```text
Ran 16 tests in <n>s

OK
```

### 2. Run 4-bit quantization and vLLM throughput comparison

Copy the quantization snippets for AutoRound, GPTQ, AWQ, bitsandbytes, Qwen2.5-72B and custom calibration datasets from [`docs/EXPLANATION.md`](docs/EXPLANATION.md). To run the vLLM throughput benchmark from the cloned `vllm/benchmarks/` directory:

```bash
python benchmark_throughput.py --input-len 100 --output-len 250 --max-model-len 512 --device cuda --model kaitchup/Meta-Llama-3.1-8B-Instruct-autoround-gptq-4bit-sym
```

Expected final line from the 2024-08-09 `vLLM 0.5.4` log:

```text
Throughput: 13.06 requests/s, 4571.29 tokens/s
```

### 3. Run the NVFP4 end-to-end script

```bash
cd NVFP4
pip install -r requirements.txt
python3 end_to_end_nvfp4.py
```

The script quantizes W4A16 (5–8 min) and W4A4 (12–15 min with 16 samples from `HuggingFaceH4/ultrachat_200k`), copies `tokenizer.model` if present in cache, benchmarks BF16 / W4A16 / W4A4 with vLLM, and measures pure model memory in `transformers`. Expected summary format matches the H100 block under [Result 2](#result-2-nvfp4-on-blackwell-versus-h100).

### 4. Run the ultra-low-bit and 4-bit threshold scripts

```bash
cd Ultra-Low-Bit-Quantization-Experiments
bash scripts/00_check_environment.sh
bash scripts/phase2_100samples.sh
```

`00_check_environment.sh` checks `nvidia-smi`, VRAM, Python 3.10+, disk space (≥100 GB) and core packages; `phase2_100samples.sh` evaluates `Qwen/Qwen2.5-*-Instruct` and `unsloth/Qwen2.5-*-Instruct-bnb-4bit` (`0.5B` to `32B`) on `mmlu_abstract_algebra` (`--limit 100`). Each model run prints an `lm_eval` table in this format:

```text
|      Tasks       |Version|Filter|n-shot| Metric  |   |Value |   |Stderr|
|------------------|------:|------|-----:|---------|---|-----:|---|-----:|
|mmlu_abstract_alge|      1|none  |     0|acc_norm |↑  |0.5800|±  |0.0500|
```

For 1-bit `bitnet.cpp` and 2-bit VPTQ commands, see [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/).

### If a step stops

| You see | Do |
|---|---|
| `❌ 失败: ...` and exit code 1 in `NVFP4/end_to_end_nvfp4.py` | check Hugging Face access for `meta-llama/Llama-3.1-8B-Instruct` and verify `llmcompressor`, `torch`, `transformers`, `vllm` are installed |
| `⚠️  W4A4 失败 (继续测试): ...` in `NVFP4/end_to_end_nvfp4.py` | W4A4 calibration failed (often `HuggingFaceH4/ultrachat_200k` download or OOM); the script still runs BF16 and W4A16, or retry with fewer `CALIBRATION_SAMPLES` |
| `显存检查: FAIL (<40GB, 显存不足)` or `FAIL nvidia-smi 不可用` in `00_check_environment.sh` | use a GPU VM with at least 40 GB VRAM (up to 14B) or 70 GB VRAM (for 32B) and working NVIDIA drivers |
| `空间检查: FAIL (至少需要 100GB)` or `版本检查: FAIL (需要 Python 3.10+)` in `00_check_environment.sh` | free at least 100 GB of disk space for model weights and activate a Python 3.10+ environment |
| `有 <n> 个模型量化失败，请检查日志` in `scripts/01_quantize_models.py` | inspect `quantized_models/quantization_log.json` and `logs/quantization.log`; note `autoawq`/`auto-gptq` conflict with `transformers 4.57+` (use pre-quantized `unsloth/*-bnb-4bit` or pin `transformers==4.47.1`) |
| `❌ 未找到评估结果文件，请先运行 02_evaluate_models.sh` in `scripts/03_analyze_results.py` | run `02_evaluate_models.sh` first so `results/raw/*.json` exists; otherwise `03_analyze_results.py` falls back to synthetic demo data |
| CUDA illegal memory access during VPTQ quantization | keep `--num_centroids` and `--num_res_centroids` at `4096` or lower unless your CUDA kernel supports larger codebooks |
| `Ultra-Low-Bit-Quantization-Experiments/requirements.txt` pip conflict | install the first pinned block (`torch==2.6.0`, `transformers==4.57.3`, `bitsandbytes==0.49.0`, `lm-eval==0.4.9.2`) or the 2026-01-05 set (`transformers==4.47.1`, `bitsandbytes==0.45.0`, `lm-eval==0.4.9.2`) rather than installing the duplicate lower block |
