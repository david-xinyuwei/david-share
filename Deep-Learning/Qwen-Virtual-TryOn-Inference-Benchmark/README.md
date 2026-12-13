# Qwen-Image-Edit-2511 Virtual Try-On Inference Benchmark on H100 and A100: vLLM-Omni, Attention Backends, CFG, and torch.compile

[![Model](https://img.shields.io/badge/model-Qwen--Image--Edit--2511%20(20B%20MMDiT)-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-H100%20NVL%2096GB%20%C2%B7%20A100%2080GB-0078D4)](#results)
[![Engines](https://img.shields.io/badge/engines-vLLM--Omni%20%C2%B7%20SGLang%20%C2%B7%20Diffusers%20%C2%B7%20torch.compile-0078D4)](#results)
[![Dates](https://img.shields.io/badge/dates-2026--02%20to%202026--03-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Virtual try-on with [Qwen/Qwen-Image-Edit-2511](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) (a 20B-parameter Multi-Modal Diffusion Transformer paired with Qwen2.5-VL and a VAE) takes 70.31 s to 88.67 s per 40-step image in eager Hugging Face `diffusers` on a single NVIDIA H100 NVL GPU. This repository compares inference engines (`diffusers`, `torch.compile`, `SGLang`, `vLLM-Omni`, `Cache-DiT`, and `ComfyUI-GGUF`), attention backends (`FlashInfer`, `FlashAttention 2`, `FA3`, and `TORCH_SDPA`), 2-GPU tensor parallelism (`TP=2`), Classifier-Free Guidance (CFG) step-vs-quality trade-offs, and prompt-based detail preservation on H100 NVL. On 7 December 2026, the separate A100 `torch.compile` study [`torch-compile-tryon/`](torch-compile-tryon/) (Azure [`Standard_NC24ads_A100_v4`](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series), NVIDIA A100 80 GB PCIe) was merged into this topic folder with its original README and scripts intact.

1. How fast are `diffusers`, `torch.compile`, `SGLang`, `vLLM-Omni`, `Cache-DiT`, `ComfyUI-GGUF`, and FP8 quantization on a single NVIDIA H100 NVL GPU, and which options degrade output quality?
2. How much speedup do attention backends (`FlashInfer`, `FlashAttention 2`, `FA3`, `TORCH_SDPA`) and 2-GPU tensor parallelism (`TP=2` on 2x H100 NVL) add?
3. How is CFG activated in `Qwen-Image-Edit-2511`, how does CFG compare against adding denoising steps at equal compute budgets, and does `diffusers` pipeline batching raise throughput?
4. How can prompt design preserve model feet, shoes, and garment details (shoulder bows, buttons) without losing `vLLM-Omni` speed, and which `diffusers` version avoids regressions?
5. In the merged [`torch-compile-tryon/`](torch-compile-tryon/) chapter on an A100 80 GB GPU, which `torch.compile` modes work without NaN corruption or CUDA Graph failures, how does resolution change affect latency, and can prompt engineering preserve 8 garment buttons?

The answers are under [Results](#results). The full archived benchmark guide, Mermaid architecture explanations, and complete output logs moved to [`docs/RESULTS.md`](docs/RESULTS.md). Offline test coverage and script caveats are in [`docs/TESTING.md`](docs/TESTING.md). The merged A100 study remains unchanged in [`torch-compile-tryon/README.md`](torch-compile-tryon/README.md). To run the offline checks or reproduce the GPU scripts, follow [Steps](#steps).

<img src="images/vllm_omni_comparison.png" width="900" alt="Three panels under the title 'vLLM-Omni Virtual Try-On (28.96s) - Qwen-Image-Edit-2511 on H100'. Model: a woman in a sleeveless pink shirt and black trousers. Garment (with buttons): a pink ribbed bodysuit with four buttons. Result: the same woman wearing the bodysuit.">

What the figure shows: one `vLLM-Omni` try-on with `Qwen-Image-Edit-2511` on H100. From left to right: the model photo, the garment photo (a ribbed bodysuit with four buttons), and the `vLLM-Omni` output, in which the woman, her pose and the four buttons are kept. The figure title gives `28.96 s` for this image; the times of every engine are in [Result 1](#result-1-single-gpu-engine-speedup-and-quality-on-h100-nvl). Both input photos are from the [VITON-HD dataset](https://github.com/shadow2496/VITON-HD) (CC BY-NC 4.0).

6 things to know before you start:

- **Dates and software snapshot.** Specific H100 measurements in [`docs/RESULTS.md`](docs/RESULTS.md) are dated 3 February 2026 (`FA3` vs `TORCH_SDPA` and `vLLM V1` default `torch.compile`) and 1 March 2026 (Stage-12 4/8/20/40-step x CFG matrix and `diffusers` batching). Earlier single-GPU engine measurements and [`torch-compile-tryon/`](torch-compile-tryon/) runs carry no internal run date; the earliest worktree commit is 15 June 2026 and [`LICENSE`](LICENSE) is dated 2025. Hardware is NVIDIA H100 NVL 96 GB (the Chinese page also lists Azure [`NC40ads_H100_v5`](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series), H100 80 GB), CUDA 12.4, Driver 560.x, `vllm-omni 0.14.0rc1`, `FlashInfer 0.5.3`, and `FlashAttention 2.8.3`; the merged A100 study used `PyTorch 2.5.0+cu124` and `diffusers 0.37.0.dev0`. Azure region was not recorded.
- **Two H100 baseline series exist in [`docs/RESULTS.md`](docs/RESULTS.md).** The archived Key Results table mixes speedups computed against two different `diffusers` baselines: `88.67 s` (576x1024 portrait, `seed=42`, early series covering `torch.compile 73.74 s`, `SGLang 67.81 s`, `vLLM-Omni 28.96 s` at `3.1x`, `Cache-DiT 12.99 s` at `6.8x`, and `ComfyUI-GGUF 115.11 s`) and `70.31 s` NO CFG / `142.47 s` WITH CFG (1340x1785 input, `seed=1`, aligned series covering `vLLM-Omni FlashInfer 28.98 s` at `2.43x`, `FlashAttn 2 28.89 s`, `TP=2 NO CFG 17.85 s` at `3.94x`, and `TP=2 WITH CFG 35.59 s` at `4.00x`). Results below separate both series explicitly.
- **What the committed scripts cover and omit.** Only 4 root scripts exist in `benchmarks/` ([`diffusers_baseline.py`](benchmarks/diffusers_baseline.py), [`diffusers_compile.py`](benchmarks/diffusers_compile.py), [`sglang_test.py`](benchmarks/sglang_test.py), [`vllm_omni_baseline.py`](benchmarks/vllm_omni_baseline.py)), plus 3 A100 scripts in [`torch-compile-tryon/`](torch-compile-tryon/). The `run_all.sh` referenced in the archived Quick Start is absent, and standalone scripts for `Cache-DiT`, `FA3` vs `TORCH_SDPA`, `TP=2`, and Stage-12 are not committed.
- **Unmodified script and dependency gaps.** [`requirements.txt`](requirements.txt) pins `diffusers==0.32.2`, which predates `QwenImageEditPlusPipeline`; running the benchmarks requires `diffusers` [PR #12987](https://github.com/huggingface/diffusers/pull/12987). Two scripts read `../images/model.jpg` and `../images/garment.jpg`, and two read `../images/garment_input.jpg`, while `images/` contains `model_input.jpg` and `00736_00.jpg`; [`benchmarks/diffusers_compile.py`](benchmarks/diffusers_compile.py) imports `FluxFillPipeline` instead of `QwenImageEditPlusPipeline`. All files inside `benchmarks/` and `torch-compile-tryon/` are preserved unchanged; see [`docs/TESTING.md`](docs/TESTING.md).
- **Offline tests do not call a GPU.** The 20 `unittest` checks in [`tests/test_offline.py`](tests/test_offline.py) use only the Python standard library to parse all 7 Python scripts, verify image files and Markdown links, and audit the reported numbers against the archived evidence.
- **Published images.** Every image in `images/` and `torch-compile-tryon/images/` is a [VITON-HD](https://github.com/shadow2496/VITON-HD) photo (CC BY-NC 4.0) or the output of a run on such photos. Several tests also ran on other photos that are not licensed for redistribution, including the `1340x1785` runs, `FA3` vs `TORCH_SDPA`, the Stage-12 grid and the Result 4 prompt tests. Those results are given as numbers and logs only; image files named in the archived logs, such as `output_vllm_omni.png`, are not published.

## Results

5 results, in the order of the work:

1. [Single-GPU engine speedup and quality on H100 NVL](#result-1-single-gpu-engine-speedup-and-quality-on-h100-nvl): `vLLM-Omni` reaches `28.96 s` (`3.06x` / `3.1x` vs `88.67 s` `diffusers` baseline) and `28.98 s` (`2.43x` vs `70.31 s` aligned NO CFG baseline) with maintained or better visual quality; `Cache-DiT` reaches `12.99 s` (`6.83x` / `6.8x`) with visible quality loss; `ComfyUI-GGUF Q4` slows to `115.11 s` (`0.8x`).
2. [Attention backends (FA3 vs SDPA) and 2x H100 tensor parallelism](#result-2-attention-backends-fa3-vs-sdpa-and-2x-h100-tensor-parallelism): `FlashInfer 0.5.3` (`28.98 s`) and `FlashAttention 2.8.3` (`28.89 s`) differ by under `0.5%`; `FA3` (`29.68 s`) beats `TORCH_SDPA` (`37.65 s`) by `27%` at `PSNR 45.38 dB`; `vLLM-Omni TP=2` reaches `17.85 s` NO CFG (`1.62x` vs `TP=1`, `3.94x` vs `70.31 s`) and `35.59 s` WITH CFG (`1.65x` vs `TP=1` CFG `58.90 s`, `4.00x` vs `142.47 s`).
3. [CFG activation pitfall, step-vs-CFG matrix, and batch throughput](#result-3-cfg-activation-pitfall-step-vs-cfg-matrix-and-batch-throughput): `guidance_scale=4.0` is silently ignored; activating CFG via `negative_prompt=" "` plus `true_cfg_scale=4.0` doubles latency (`70.31 s` to `142.47 s`), adds only `+0.008` SSIM at `4` steps (`4.28 s` to `8.08 s`) and `+0.016` at `8` steps (`7.97 s` to `15.44 s`), making `4` to `8` steps (`+0.126` SSIM) `15.75x` more effective than enabling CFG; `diffusers` batch `1`/`2`/`4` stays flat at `0.1254`–`0.1256 img/s`.
4. [Detail preservation via prompt design and diffusers version stability](#result-4-detail-preservation-via-prompt-design-and-diffusers-version-stability): explicit `Requirements` and `Avoid` clauses in the positive prompt preserve feet and shoes (`28.22 s` vs `28.34 s` simple prompt) and shoulder-strap bows (`28.96 s`) without enabling CFG; `diffusers` [PR #12987](https://github.com/huggingface/diffusers/pull/12987) fixes both the `0.36.0` face beauty-filter bug and the `55%` slowdown in `0.37.0.dev0`.
5. [A100 torch.compile modes, resolution cache, and 8-button prompt study](#result-5-a100-torchcompile-modes-resolution-cache-and-8-button-prompt-study): on A100 80 GB (`768x1024`, `40` steps, `BF16 Eager 65.61 s`), `torch.compile(mode="default", dynamic=None)` with `suppress_errors=True` runs in `55.48 s` (`1.18x`, `15.4%` faster) without artifacts, whereas `dynamic=True` (`50.00 s`, `1.32x`) produces NaN-corrupted images and `reduce-overhead` fails on `@lru_cache`; the V3 English prompt preserves `8/8` (`100%`) garment buttons in `142 s` (`16.2%` faster than baseline).

Where they come from: Results 1 to 4 come from the H100 NVL benchmarks recorded in [`docs/RESULTS.md`](docs/RESULTS.md) (including the 3 February 2026 `FA3` vs `TORCH_SDPA` test and the 1 March 2026 Stage-12 matrix), the 4 scripts in `benchmarks/`, and the saved output images under `images/`. Result 5 comes from the merged A100 study [`torch-compile-tryon/README.md`](torch-compile-tryon/README.md) and its 3 scripts in [`torch-compile-tryon/`](torch-compile-tryon/). Offline verification is documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Single-GPU engine speedup and quality on H100 NVL

Across both single-GPU H100 benchmark series (`40` denoising steps, `bfloat16`), `vLLM-Omni` gave the best speed-to-quality trade-off by combining built-in `torch.compile` (`optimization_level=O2` in `vLLM V1`), CUDA Graphs, PagedAttention, and async scheduling.

| Engine and configuration (40 steps, H100 NVL) | Baseline series | Mean latency (s) | Change vs series baseline | Speedup vs series baseline | Visual quality and status |
|---|---|---|---|---|---|
| `diffusers` Baseline | 576x1024, `seed=42` (`88.67 s`) | 88.67 | 0.0% | 1.0x | Reference baseline |
| `diffusers` + `torch.compile` (`default`, `dynamic=None`) | 576x1024, `seed=42` (`88.67 s`) | 73.74 | -16.8% | 1.2x | Identical to baseline; stable |
| `SGLang` (CPU offload disabled) | 576x1024, `seed=42` (`88.67 s`) | 67.81 | -23.5% | 1.3x | Good; stable |
| `vLLM-Omni` (Cache Backend: none) | 576x1024, `seed=42` (`88.67 s`) | 28.96 | -67.3% | 3.1x (`3.06x`) | Maintained or better; recommended |
| `vLLM-Omni` + `Cache-DiT` (`max_warmup_steps=4`, `residual_diff_threshold=0.24`) | 576x1024, `seed=42` (`88.67 s`) | 12.99 | -85.3% | 6.8x (`6.83x`) | Visible blur and edge artifacts; lossy |
| `ComfyUI-GGUF` (`Q4_K_M`, ~12 GB VRAM vs ~32 GB BF16) | 576x1024, `seed=42` (`88.67 s`) | 115.11 | +29.8% | 0.8x | Good quality; 4x slower than vLLM-Omni |
| `diffusers` Baseline (NO CFG) | 1340x1785, `seed=1` (`70.31 s`) | 70.31 | 0.0% | 1.0x | Aligned single-pass reference |
| `diffusers` Baseline (WITH CFG, `true_cfg_scale=4.0`) | 1340x1785, `seed=1` (`70.31 s`) | 142.47 | +102.6% | 0.49x | Aligned dual-pass CFG reference |
| `vLLM-Omni` NO CFG (`FlashInfer 0.5.3`) | 1340x1785, `seed=1` (`70.31 s`) | 28.98 | -58.8% | 2.4x (`2.43x`) | Maintained or better; recommended |
| `vLLM-Omni` NO CFG (`FlashAttention 2.8.3`) | 1340x1785, `seed=1` (`70.31 s`) | 28.89 | -58.9% | 2.4x | Maintained or better; recommended |
| `vLLM-Omni` + CFG (`FlashInfer 0.5.3`) | 1340x1785, `seed=1` (`70.31 s`) | 58.90 | -16.2% vs NO CFG | 2.42x vs `142.47 s` CFG | CFG enabled; 1.2x vs `70.31 s` |
| `vLLM-Omni` + CFG (`FlashAttention 2.8.3`) | 1340x1785, `seed=1` (`70.31 s`) | 58.66 | -16.5% vs NO CFG | 2.43x vs `142.47 s` CFG | CFG enabled; 1.2x vs `70.31 s` |

Excerpt from the saved `vLLM-Omni` H100 NVL run log in [`docs/RESULTS.md`](docs/RESULTS.md):

```text
Device: cuda (NVIDIA H100 NVL)
Model: Qwen/Qwen-Image-Edit-2511
Cache Backend: none
Steps: 40, CFG: 4.0, Seed: 42
Benchmark (5 runs)...
  Run 1/5: 28.96s (0.7240s/step)
  Run 2/5: 28.94s (0.7235s/step)
  Run 3/5: 28.97s (0.7243s/step)
  Run 4/5: 28.95s (0.7238s/step)
  Run 5/5: 28.96s (0.7240s/step)
Results: 28.96s ± 0.01s
Speedup vs Baseline: 3.06x
```

Approaches tested on H100 that slowed inference or failed:

| Attempted optimization | Measured effect on H100 | Documented cause |
|---|---|---|
| `torchao float8_weight_only` / `float8_dynamic` | `+69%` slower / `+7%` slower | Quantization and dynamic scale overhead outweighed compute savings in `diffusers` |
| `transformer_engine fp8_autocast` | No speedup | Applies only to Transformer Engine native layers |
| `SGLang` default configuration | `+14.8%` slower than baseline | CPU offload enabled by default; must be disabled on H100 |
| `ComfyUI-GGUF` (`Q4_K_M`) | `115.11 s` (`4x` slower than `vLLM-Omni`) | Dequantization overhead dominates on high-bandwidth H100; useful only on VRAM-limited edge GPUs |

Limits: the archived Visual Comparison HTML table in [`docs/RESULTS.md`](docs/RESULTS.md) displays `images/output_compile.png` in both the `torch.compile` and `vLLM-Omni` cells. Raw timing JSON files from the H100 runs are not stored in the repository; only the logged tables and screenshots remain.

### Result 2: Attention backends (FA3 vs SDPA) and 2x H100 tensor parallelism

On 3 February 2026, switching `vLLM-Omni` attention backends on H100 showed that `FlashInfer 0.5.3` and `FlashAttention 2.8.3` perform identically (within `0.5%`), whereas `FA3` is `27%` faster than `TORCH_SDPA` with visually identical output (`PSNR 45.38 dB`).

| Attention backend (H100, 3 February 2026) | Average latency (s) | Relative latency vs FA3 | Visual similarity |
|---|---|---|---|
| `FA3` (default) | 29.68 | Baseline | Reference |
| `TORCH_SDPA` (PyTorch native) | 37.65 | +27% slower | `PSNR 45.38 dB`, visually identical |

Adding a second H100 NVL GPU with Tensor Parallelism (`TP=2`, `vllm-omni 0.14.0rc1`, input `1340x1785`, output `896x1184`, `40` steps, `seed=1`, `2` warmup + `5` timed runs trimmed by dropping min and max) delivered `1.62x` to `1.65x` additional speedup over single-GPU `vLLM-Omni`:

| vLLM-Omni multi-GPU configuration (40 steps, 1340x1785 input) | Mean latency (s) | Speedup vs TP=1 | Speedup vs aligned diffusers | Hardware |
|---|---|---|---|---|
| `vLLM-Omni TP=1` NO CFG | 28.98 | 1.00x | 2.43x (vs `70.31 s`) | 1x H100 NVL |
| `vLLM-Omni TP=2` NO CFG | 17.85 (`± 0.100 s`) | 1.62x | 3.94x (vs `70.31 s`) | 2x H100 NVL |
| `vLLM-Omni TP=1` WITH CFG | 58.90 | 1.00x | 2.42x (vs `142.47 s`) | 1x H100 NVL |
| `vLLM-Omni TP=2` WITH CFG | 35.59 | 1.65x | 4.00x (vs `142.47 s`) | 2x H100 NVL |

Excerpt from the `vLLM-Omni TP=2` NO CFG log in [`docs/RESULTS.md`](docs/RESULTS.md) (model loaded in `45.2 s`):

```text
vllm-omni: 0.14.0rc1
GPU 0: NVIDIA H100 NVL
GPU 1: NVIDIA H100 NVL
Model: Qwen/Qwen-Image-Edit-2511
Steps: 40, Seed: 1, TP: 2, CFG: DISABLED
All runs: [17.63, 17.74, 17.82, 17.98, 18.11]
Trimmed (drop min/max): [17.74, 17.82, 17.98]
RESULT (TP=2, NO CFG): 17.85s ± 0.100s
Speedup vs TP=1 (28.98s): 1.62x
Speedup vs diffusers (70.31s): 3.94x
```

Limits: the `TP=2` run script and the `FA3` vs `TORCH_SDPA` driver script are not committed in `benchmarks/`. The output images of both tests are not published, because their input photos are not licensed for redistribution.

### Result 3: CFG activation pitfall, step-vs-CFG matrix, and batch throughput

`Qwen-Image-Edit-2511` is not guidance-distilled. Passing `guidance_scale=4.0` is silently ignored by `QwenImageEditPlusPipeline`, and passing `true_cfg_scale=4.0` without `negative_prompt` also leaves CFG inactive (printing a warning). CFG runs only when both `negative_prompt=" "` and `true_cfg_scale=4.0` are passed, doubling 40-step latency at `1340x1785` from `70.31 s` to `142.47 s`.

On 1 March 2026 (Stage-12), a full `4/8/20/40`-step x `CFG=1/4` matrix was measured on H100 with a LoRA-fused model, using the 40-step `CFG=4` output as the reference (`SSIM = 1.000`):

| Denoising steps | CFG=1 SSIM (vs 40-step CFG=4) | CFG=4 SSIM (vs 40-step CFG=4) | CFG SSIM gain | CFG=1 latency (s) | CFG=4 latency (s) | CFG time multiplier |
|---|---|---|---|---|---|---|
| 4 | 0.662 | 0.670 | +0.008 | 4.28 | 8.08 | 1.89x |
| 8 | 0.788 | 0.804 | +0.016 | 7.97 | 15.44 | 1.94x |
| 20 | 0.859 | 0.913 | +0.054 | 19.01 | 37.58 | 1.98x |
| 40 | 0.902 | 1.000 | +0.098 | 37.46 | 74.47 | 1.99x |

At equal compute cost (~8 s), raising steps from `4` to `8` without CFG yields `+0.126` SSIM (`0.662` to `0.788`), which is `15.75x` the `+0.008` SSIM gained by turning on CFG at `4` steps (`8.08 s`). Perceptible CFG gains appear only at `20` steps (`+0.054`) and `40` steps (`+0.098`).

In the same 1 March 2026 test (`8` steps), `diffusers` pipeline-level batching ran sequentially with flat throughput:

| Diffusers batch size (8 steps, H100) | Total latency (s) | Throughput (img/s) | Throughput ratio vs batch=1 |
|---|---|---|---|
| 1 | 7.97 | 0.1254 | 1.00x |
| 2 | 15.93 | 0.1256 | 1.00x |
| 4 | 31.90 | 0.1254 | 1.00x |

Limits: the Stage-12 matrix used a LoRA-fused checkpoint whose adapter weights and driver script are not in this repository; SSIM is computed against the 40-step `CFG=4` output rather than a ground-truth photo. The comparison grid of this matrix is not published, because its input photos are not licensed for redistribution.

### Result 4: Detail preservation via prompt design and diffusers version stability

Accelerated inference in `vLLM-Omni` can shift foot posture, swap shoes, or drop small garment ornaments (shoulder-strap bows, metal clasps, button counts). Adding explicit preservation requirements and `Avoid:` clauses directly inside the positive prompt keeps the single-pass NO CFG speed (`28.22 s` to `28.96 s`) while retaining those details:

| Prompt strategy on vLLM-Omni (NO CFG, 40 steps) | Latency (s) | Observed detail preservation |
|---|---|---|
| Simple prompt | 28.34 | Feet position and shoes changed |
| Optimized positive prompt with explicit `Requirements:` and `Avoid:` clauses | 28.22 | Model pose, feet position, and shoes preserved |
| Garment-detail positive prompt naming bow, plain strap, and exact button count | 28.96 | Shoulder-strap bow preserved at `3.1x` speedup |

The output images of these prompt tests are not published, because their input photos are not licensed for redistribution.

Using the right `diffusers` version is equally critical for `Qwen-Image-Edit-2511`:

| diffusers version | Speed behavior | Face and output quality | Recommendation |
|---|---|---|---|
| `0.35.2` | Fails | N/A (token mismatch error) | Do not use |
| `0.36.0` | Fast | Beauty-filter face artifact bug | Do not use |
| `0.37.0.dev0` (original) | 55% slower (attention-mask regression) | Normal | Do not use |
| [PR #12987](https://github.com/huggingface/diffusers/pull/12987) (`kashif/diffusers@fix-reg`) | Fast | Normal | Recommended |

Limits: prompt templates that hardcode garment attributes (such as "BOW/RIBBON on shoulder strap" or an exact button count) must be adapted per garment item.

### Result 5: A100 torch.compile modes, resolution cache, and 8-button prompt study

The merged chapter [`torch-compile-tryon/`](torch-compile-tryon/) evaluated `torch.compile` on `Qwen/Qwen-Image-Edit-2511` using an Azure [`Standard_NC24ads_A100_v4`](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series) VM (NVIDIA A100 80 GB PCIe, `PyTorch 2.5.0+cu124`, `diffusers 0.37.0.dev0`, VITON-HD `768x1024`, `40` steps).

| A100 80 GB configuration (40 steps, 768x1024) | Latency (s) | Speedup vs BF16 Eager | Image quality | Production status |
|---|---|---|---|---|
| `BF16 Eager` baseline | 65.61 | 1.00x | Reference | Safe baseline |
| `torch.compile(mode="default", dynamic=None)` + `suppress_errors=True` | 55.48 | 1.18x (`15.4%` faster) | Visually identical to Eager | Recommended (MSRoPE falls back to Eager) |
| `torch.compile(mode="default", dynamic=True)` | 50.00 | 1.32x (`24.5%` reported) | Corrupted with NaN values | Do not use (TorchInductor `complex64` bug) |
| `torch.compile(mode="reduce-overhead")` | Failed | N/A | N/A | Fails: CUDA Graphs conflict with `@lru_cache` in MSRoPE |
| `TensorRT` / `FlashAttention 2` on A100 (`75.36 s` ref) | 75.08 / 75.60 | 0% speedup | N/A | TensorRT falls back (`Unsupported numpy dtype bfloat16`); FA2 is not the bottleneck |

<img src="torch-compile-tryon/images/comparison1_result.png" width="900" alt="Four-column A100 80 GB comparison at 40 steps and 768x1024: model input, garment input, BF16 Eager output at 67.63 s, and torch.compile output at 56.58 s (16% faster) showing identical visual output.">

Two additional experiments in [`torch-compile-tryon/README.md`](torch-compile-tryon/README.md) measured resolution recompilation and an 8-button garment prompt study (Test3):

| Experiment in `torch-compile-tryon/` | Condition tested | Measured result | Operational takeaway |
|---|---|---|---|
| Resolution cache test (1st call) | `768x1024` (cold compile) | 11.58 s | Full initial compilation |
| Resolution cache test (2nd call) | `512x768` (new shape) | 12.86 s | Recompilation triggered; pre-warm all production sizes |
| Resolution cache test (3rd call) | `768x1024` (cached shape) | 7.08 s | Compiled graph reused from cache |
| 8-button prompt study (Test3) | V1 Chinese / V2 Chinese count / V4 generic / V3 English explicit `EXACTLY 8 BUTTONS` + negative prompt | 6/8, 7/8, 7/8, and `8/8` (`100%`) buttons in `142 s` (`16.2%` faster than baseline) | Explicit count + negative prompt hits `8/8`, but requires per-garment hardcoding |

Limits: in [`torch-compile-tryon/README.md`](torch-compile-tryon/README.md), the example log lists 3 runs (`56.18 s`, `55.48 s`, `56.35 s`) and reports `55.48 s` as the average (the arithmetic mean of those 3 numbers is `56.00 s`; `55.48 s` is Run 2 / min), and `dynamic=True` reports `24.5%` (`1.32x`) where `(65.61 - 50.00) / 65.61 = 23.8%` (`1.31x`). Those chapter figures are kept unchanged.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests of step 1 (`python -m unittest discover -s tests -v`) | your machine (CPU) | under 1 second: 20 tests in 0.098 s on 8 December 2026 | no Azure charge |
| `diffusers` baseline, 576x1024 series (result 1) | 1 × NVIDIA H100 NVL | 14 min 59 s (899.38 s): pipeline load 12.45 s, 5 warm-up runs of 88.54 to 89.12 s, 5 timed runs of 88.63 to 88.71 s | 1.74 USD at 6.98 USD per hour for `NC40ads_H100_v5` (East US) |
| `vLLM-Omni`, 576x1024 series (result 1) | 1 × NVIDIA H100 NVL | 4 min 50 s (289.66 s) for 5 warm-up and 5 timed runs of 28.89 to 29.21 s; server start not timed | 0.56 USD at 6.98 USD per hour (East US) |
| `vLLM-Omni` + `Cache-DiT`, 576x1024 series (result 1) | 1 × NVIDIA H100 NVL | 2 min 10 s (130.02 s) for 5 warm-up and 5 timed runs of 12.97 to 13.12 s; server start not timed | 0.25 USD at 6.98 USD per hour (East US) |
| `diffusers` + `torch.compile`, `SGLang` and `ComfyUI-GGUF` (result 1), and the aligned 1340x1785 series of `diffusers` and single-GPU `vLLM-Omni` with and without CFG (results 1 and 3) | H100 NVL 96 GB | not recorded; 28.89 s to 142.47 s per image | 6.98 USD per hour (East US) |
| `FA3` vs `TORCH_SDPA`, 3 February 2026 (result 2) | H100 NVL 96 GB | not recorded; 29.68 s and 37.65 s per image | 6.98 USD per hour (East US) |
| `vLLM-Omni TP=2`, NO CFG and WITH CFG (result 2) | 2 × NVIDIA H100 NVL | NO CFG: 2 min 50 s (170.49 s) for model loading (45.2 s), 2 warm-up and 5 timed runs; WITH CFG: not recorded, 35.59 s per image | no price: the VM size of the 2-GPU runs is not recorded |
| Stage-12 matrix of steps and CFG, and `diffusers` batching, 1 March 2026 (result 3) | H100 NVL, named in the footer of the Stage-12 comparison grid (not published) | not recorded; 4.28 s to 74.47 s per image, 7.97 s to 31.90 s per batch | 6.98 USD per hour (East US) |
| Prompt and `diffusers` version tests (result 4) | H100 NVL 96 GB | not recorded; 28.22 s to 28.96 s per image | 6.98 USD per hour (East US) |
| `torch.compile` with `mode=default` and `dynamic=None` (result 5) | Azure `Standard_NC24ads_A100_v4` (1 × NVIDIA A100 80GB PCIe) | 5 min 3 s (302.51 s): pipeline load 45.2 s, first inference with compilation 89.3 s, 3 runs of 55.48 to 56.35 s | 0.31 USD at 3.673 USD per hour (East US) |
| BF16 Eager, `dynamic=True`, `reduce-overhead`, TensorRT and FlashAttention 2 (result 5) | the same A100 VM size | not recorded; 65.61 s and 50.00 s per image, TensorRT 75.08 s and FlashAttention 2 75.60 s against a 75.36 s baseline; `reduce-overhead` failed after the 45.2 s load | 3.673 USD per hour (East US) |
| Resolution cache test, 3 calls (result 5) | the same A100 VM size | 31.52 s for the 3 calls (11.58 s, 12.86 s, 7.08 s); model loading not included | 0.03 USD at 3.673 USD per hour (East US) |
| 8-button prompt study, 4 prompt versions (result 5) | A100 80GB, named in [`torch-compile-tryon/images/tryon_comparison_v3_8buttons.png`](torch-compile-tryon/images/tryon_comparison_v3_8buttons.png) | not recorded; 142 s per image for V3 | 3.673 USD per hour (East US) |

Where these come from: the H100 times are the example output logs (`diffusers` baseline, `vLLM-Omni`, `vLLM-Omni` + `Cache-DiT`, `vLLM-Omni TP=2`) and the tables of [`docs/RESULTS.md`](docs/RESULTS.md); rows without a log name the GPU that page gives for all tests, H100 NVL 96 GB. The A100 times are the example output log, the resolution table and the Test3 table of [`torch-compile-tryon/README.md`](torch-compile-tryon/README.md), which also names the VM size `Standard_NC24ads_A100_v4`; [`tests/test_offline.py`](tests/test_offline.py) was timed on 8 December 2026. For the H100 work only [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) names an Azure VM size: `NC40ads_H100_v5` for all experiments, with the GPU written as H100 80GB. The single-GPU logs show an H100 NVL, the GPU of that size, so the single-GPU rows use its price; the `TP=2` runs used 2 GPUs and that size has one, so that row has no price. No file names an Azure region, so every price is East US. Prices are Azure Retail Prices API list prices for Linux pay-as-you-go, read on 8 December 2026. The figures leave out storage, network, model downloads, idle VM time, server start-up and every step the logs do not time.

## Steps

These steps run the offline verification suite on any machine and reproduce the committed GPU benchmark scripts on NVIDIA H100 or A100 hardware.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine (CPU) | sparse-checkout the project and run the 20 offline tests | `git sparse-checkout set Deep-Learning/Qwen-Virtual-TryOn-Inference-Benchmark`, `python -m unittest discover -s tests -v` | under 5 seconds |
| 2 | H100 GPU VM | create environment and install `diffusers` PR #12987 and inference engines | `pip install git+https://github.com/kashif/diffusers.git@fix-reg` | not recorded |
| 3 | H100 GPU VM | run the committed root benchmark scripts (`diffusers`, `vLLM-Omni`, `SGLang`) | `cd benchmarks && python diffusers_baseline.py` (or `vllm_omni_baseline.py`) | 2 to 15 minutes per benchmark in the single-GPU [example logs](docs/RESULTS.md#example-output-log) (5 warm-up and 5 timed runs of 13–89 s each; `vLLM-Omni` server start not timed) |
| 4 | A100 GPU VM | run the merged `torch-compile-tryon/` eager, compile, and dynamic scripts | `cd torch-compile-tryon && python benchmark_compile.py --model_image images/model_input.jpg --garment_image images/garment_input.jpg` | 5 min 3 s for `benchmark_compile.py` in its [example log](torch-compile-tryon/README.md#successful-test-log-dynamicnone) (45.2 s load, 89.3 s first run with compilation, 3 runs of 55.48–56.35 s); eager and dynamic scripts not recorded |

Prerequisites:

- **Offline tests (Step 1).** Python 3.10+ (standard library only; no GPU, CUDA, Hugging Face download, or network required).
- **Root H100 benchmarks (Steps 2–3).** NVIDIA H100/A100 GPU with 80 GB+ VRAM (2x H100 NVL for `TP=2`), CUDA 12.4+, Python 3.10+, `torch>=2.5.0`, `diffusers` from [PR #12987](https://github.com/huggingface/diffusers/pull/12987), `transformers`, `accelerate`, `Pillow`, plus `vllm-omni` (`0.14.0rc1` tested) for `vllm_omni_baseline.py` or a running SGLang server on `http://localhost:30000` for `sglang_test.py`.
- **A100 `torch.compile` chapter (Step 4).** NVIDIA GPU with 24 GB+ VRAM (tested on Azure `Standard_NC24ads_A100_v4`, A100 80 GB PCIe), Python 3.10+, `torch==2.5.0`, `diffusers>=0.36.0` (tested with `0.37.0.dev0`), and access to `Qwen/Qwen-Image-Edit-2511`.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Qwen-Virtual-TryOn-Inference-Benchmark
cd Deep-Learning/Qwen-Virtual-TryOn-Inference-Benchmark

python -m unittest discover -s tests -v
```

The offline suite requires no GPU or network access and ends with:

```text
Ran 20 tests in <n>s

OK
```

### 2. Install GPU dependencies for the H100 engine benchmarks

```bash
conda create -n tryon-bench python=3.10 -y
conda activate tryon-bench

# Install diffusers PR #12987 (do not use requirements.txt diffusers==0.32.2 for QwenImageEditPlusPipeline)
pip install git+https://github.com/kashif/diffusers.git@fix-reg
pip install "torch>=2.5.0" transformers accelerate Pillow
```

Install `vllm-omni` (`0.14.0rc1` tested) before running [`benchmarks/vllm_omni_baseline.py`](benchmarks/vllm_omni_baseline.py), or start an SGLang server on `http://localhost:30000` before running [`benchmarks/sglang_test.py`](benchmarks/sglang_test.py).

### 3. Run the root H100 benchmark scripts

Because the preserved scripts in `benchmarks/` look for `../images/model.jpg` and `../images/garment.jpg` (`diffusers_baseline.py`, `vllm_omni_baseline.py`) or `../images/garment_input.jpg` (`diffusers_compile.py`, `sglang_test.py`), copy the VITON-HD pair in `images/` to those names first without overwriting originals, then run the individual scripts (`benchmarks/run_all.sh` is not in the repository). Some runs in Results used other photos that are not published, so your output images will differ from theirs:

```bash
cp images/model_input.jpg images/model.jpg
cp images/00736_00.jpg images/garment.jpg
cp images/00736_00.jpg images/garment_input.jpg

cd benchmarks
python diffusers_baseline.py
python vllm_omni_baseline.py
```

Expected output format from [`benchmarks/vllm_omni_baseline.py`](benchmarks/vllm_omni_baseline.py) (modeled on the H100 NVL NO CFG measurements):

```text
============================================================
vLLM-Omni Benchmark - NO CFG
============================================================
Model: Qwen/Qwen-Image-Edit-2511
Steps: 40, Seed: 1, CFG: DISABLED
------------------------------------------------------------
RESULT (NO CFG): 28.98s
============================================================
```

### 4. Run the A100 torch.compile scripts in torch-compile-tryon/

```bash
cd torch-compile-tryon
pip install -r requirements.txt

# BF16 Eager baseline
python benchmark_eager.py \
    --model_path Qwen/Qwen-Image-Edit-2511 \
    --model_image images/model_input.jpg \
    --garment_image images/garment_input.jpg \
    --output_dir ./outputs

# torch.compile recommended configuration (mode=default, dynamic=None, suppress_errors=True)
python benchmark_compile.py \
    --model_path Qwen/Qwen-Image-Edit-2511 \
    --model_image images/model_input.jpg \
    --garment_image images/garment_input.jpg \
    --output_dir ./outputs

# Dynamic parameter comparison (Eager vs dynamic=None vs dynamic=True)
python benchmark_dynamic_test.py \
    --model_path Qwen/Qwen-Image-Edit-2511 \
    --model_image images/model_input.jpg \
    --garment_image images/garment_input.jpg \
    --output_dir ./outputs_dynamic_test
```

Expected summary from [`torch-compile-tryon/README.md`](torch-compile-tryon/README.md) on A100 80 GB (`mode=default`, `dynamic=None`):

```text
[Loading] Pipeline loaded in 45.2s
[Compiling] First inference (warmup): 89.3s
[Benchmark] Run 1/3: 56.18s (1.40s/step)
[Benchmark] Run 2/3: 55.48s (1.41s/step)
[Benchmark] Run 3/3: 56.35s (1.41s/step)
Average: 55.48s (1.41s/step)
Speedup vs Eager: 1.18x (15.4% faster)
```

### If a step stops

| You see | Do |
|---|---|
| `FileNotFoundError` for `../images/model.jpg`, `../images/garment.jpg` or `../images/garment_input.jpg` | Copy `images/model_input.jpg` to `images/model.jpg`, and `images/00736_00.jpg` to `images/garment.jpg` and `images/garment_input.jpg` (Step 3), or pass explicit paths to the `torch-compile-tryon/` scripts |
| `bash: run_all.sh: No such file or directory` | `benchmarks/run_all.sh` is absent from the repository; run `diffusers_baseline.py`, `vllm_omni_baseline.py`, `diffusers_compile.py`, or `sglang_test.py` individually |
| `ImportError: cannot import name 'QwenImageEditPlusPipeline' from 'diffusers'` | Do not use `diffusers==0.32.2` from `requirements.txt`; install `git+https://github.com/kashif/diffusers.git@fix-reg` (PR #12987) |
| `RuntimeError: Encountered autograd state manager op while running graph, but CUDA Graphs cannot access tensors that have been overwritten` | Switch from `mode="reduce-overhead"` to `mode="default"` (`@lru_cache` in MSRoPE `_compute_video_freqs` conflicts with CUDA Graphs) |
| `torch._dynamo.exc.InternalTorchDynamoError: AttributeError: 'int' object has no attribute 'pos_freqs'` | Set `torch._dynamo.config.suppress_errors = True` with `dynamic=None` so MSRoPE falls back to Eager while Attention/FFN stay compiled |
| Output image is blank or corrupted with NaN pixels under `torch.compile` | Change `dynamic=True` to `dynamic=None` (avoids the TorchInductor `complex64` RoPE bug) |
| CFG=4.0 takes the same time as CFG=1.0 | Pass both `negative_prompt=" "` and `true_cfg_scale=4.0`; `guidance_scale` is silently ignored on `Qwen-Image-Edit-2511` |
| Face smoothing artifacts (`0.36.0`) or `55%` slowdown (`0.37.0.dev0`) or token mismatch (`0.35.2`) | Install `diffusers` [PR #12987](https://github.com/huggingface/diffusers/pull/12987) |
| `SGLang` runs `14.8%` slower than `diffusers` baseline or `sglang_test.py` raises `ConnectionError` | Start the SGLang server on `http://localhost:30000` and disable default CPU offload on H100 |
| `TypeError: Unsupported numpy dtype (bfloat16)` or `WON'T CONVERT` with TensorRT | Do not use TensorRT for `Qwen-Image-Edit-2511` complex RoPE blocks; use `vLLM-Omni` on H100 or `torch.compile(mode="default", dynamic=None)` on A100 |
