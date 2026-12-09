# Diffusion Models: Step Distillation, LoRA Merging and Image Quality Metrics

[![Area: DL Algorithm Insights](https://img.shields.io/badge/Area-DL%20Algorithm%20Insights-0078D4)](../README.md)
[![Topics: Distillation · LoRA · Metrics](https://img.shields.io/badge/Topics-Distillation%20%7C%20LoRA%20%7C%20Metrics-2E7D32)](#results)
[![Chapters: 3](https://img.shields.io/badge/Chapters-3-8250DF)](#purpose)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

Author: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer · [中文](README_CN.md)

## Purpose

Accelerating a production diffusion model without losing visual fidelity requires solving three connected engineering problems: reducing the denoising step count, loading distilled LoRA adapters without numerical drift, and measuring image quality with metrics that do not fail silently across pixel and latent spaces. This topic folder brings the three chapters together:

1. How does trajectory distillation compress a 20B diffusion model from 40–50 denoising steps down to 8 steps on a single Azure H100 NVL (94 GB)? See [Diffusion-Distillation](Diffusion-Distillation/).
2. Why does `set_adapters` lose image quality compared with `fuse_lora` on distilled diffusion models (2–18% gap), while chat LLMs show no quality difference? See [LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/).
3. What do MSE, SSIM, LPIPS, FID and CLIP Score actually measure, why do VGG/Inception/CLIP metrics crash on 4-channel latent tensors, and when does each metric mislead? See [Image-Similarity-Metrics](Image-Similarity-Metrics/).

Jump to [Results](#results) for the key figures from each chapter, or [Steps](#steps) to pull the folder and run the Chapter 3 metric scripts locally.

<img src="Diffusion-Distillation/images/two_stage_pipeline.png" width="900" alt="Two-stage diffusion distillation training pipeline: in Stage 1 (SFT) a frozen base model and training data of image pairs go through SFT LoRA training into a merged model (step-N); in Stage 2 (trajectory distillation) the merged model is the teacher for trajectory collection, the stored trajectories (latent tensors) feed Distill LoRA training, and the result is a Distill LoRA for fast inference; at inference the merged model runs 40–50 steps with the LoRA off (high quality, high latency) or 8 steps with the LoRA on (about 4.6× faster, similar quality); the Key Numbers box (H100, 20B DiT, 5 epochs) lists training loss from 0.0084 to 0.0052 (down 38%), the teacher at 40 steps and 44.0 s per image, and the student at 8 steps and 9.5 s per image (4.6× faster).">

What the figure shows: the two training stages of Chapter 1 ([Diffusion-Distillation](Diffusion-Distillation/)) and the inference they lead to. Stage 1 trains an SFT LoRA on image pairs while the base model stays frozen, which gives the merged model. Stage 2 uses the merged model as the teacher, stores its denoising trajectories as latent tensors and trains a Distill LoRA on them. At inference the merged model takes 40–50 steps with the Distill LoRA off, or 8 steps with it on; the Key Numbers box gives 44.0 s and 9.5 s per image on an H100. Chapter 2 ([LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/)) covers how that LoRA is applied at inference, with `fuse_lora` or `set_adapters`, and Chapter 3 ([Image-Similarity-Metrics](Image-Similarity-Metrics/)) the metrics that compare the 8-step output with the 40-step output. It is an original explanatory diagram.

Three things to know before you start:

- Each chapter was a standalone project until 2026-12-07 and keeps its own README, images, scripts and original dates (recorded in 2026-06 to 2026-11).
- Chapter 1 trained and evaluated a 20B diffusion model on one Azure `Standard_NC40ads_H100_v5` VM (1 × H100 NVL 94 GB, 320 GiB RAM); Chapters 2 and 3 analyze BF16 rounding behavior and pixel/latent evaluation metrics on diffusion outputs.
- No training checkpoints or proprietary customer images are included; Chapter 3 includes standalone scripts under `Image-Similarity-Metrics/scripts/`.

## Results

Three results, in workflow order:

1. [Trajectory distillation from 40–50 steps to 8 steps](#result-1-trajectory-distillation-from-4050-steps-to-8-steps): on a single H100 NVL (94 GB), trajectory distillation compressed denoising from 40–50 steps (30–45 s/image) to ~8 steps (~0.2× relative time, ~5× average speedup on the 10-sample DiffSynth check with all samples SSIM > 0.86, followed by a 50-sample diffusers CFG=4 production benchmark).
2. [LoRA fusion vs dynamic adapter loading](#result-2-lora-fusion-vs-dynamic-adapter-loading): on distilled diffusion models (8–16 steps, CFG=4), `fuse_lora` matched offline merge (SSIM = 1.0, ~11 s fusion time) whereas `set_adapters` dropped to SSIM = 0.906 at 8 steps and about 0.91 at 16 steps (a 2–18% quality gap across step/CFG settings; at 40 steps, SSIM = 0.96).
3. [Five image similarity metrics and cross-space constraints](#result-3-five-image-similarity-metrics-and-cross-space-constraints): on the same diffusion image, +30 brightness inflated MSE to 0.0138 while LPIPS stayed 0.029 (SSIM = 0.922), whereas slight blur kept MSE at 0.0009 while LPIPS jumped to 0.329 (SSIM = 0.853); LPIPS, FID and CLIP require 3-channel RGB pixel space and cannot read 4-channel latent tensors.

Where they come from: every number comes from the three chapter READMEs moved here unchanged on 2026-12-07 — [Diffusion-Distillation/README.md](Diffusion-Distillation/README.md), [LoRA-Merge-Quality-Impact/README.md](LoRA-Merge-Quality-Impact/README.md) and [Image-Similarity-Metrics/README.md](Image-Similarity-Metrics/README.md).

### Result 1: Trajectory distillation from 40–50 steps to 8 steps

[Diffusion-Distillation](Diffusion-Distillation/) documents training a LoRA student to match teacher trajectory checkpoints on one `Standard_NC40ads_H100_v5` VM:

| Mode | Steps | Relative Time | Quality |
|---|---:|---:|---|
| Teacher (no distillation) | 40–50 | 1.0× (baseline) | Baseline |
| End-to-end distillation | ~15 | ~0.4× | Good |
| Trajectory distillation | ~8 | ~0.2× | Better |

Scope boundary: exact latency depends on resolution, guidance scale (CFG) and pipeline implementation (DiffSynth vs diffusers).

### Result 2: LoRA fusion vs dynamic adapter loading

[LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/) isolates BF16 rounding divergence between merged weights `W' = W + B×A` (`fuse_lora`) and split execution `x×W + x×(B×A)` (`set_adapters`):

| Metric | `fuse_lora` | `set_adapters` |
|---|---|---|
| Distilled 8–16 steps + CFG=4 | SSIM = 1.0 | SSIM = 0.906 (8 steps) to about 0.91 (16 steps); the chapter's summary table gives SSIM=0.88~0.91, whose 0.88 is the 4-step point of its E13d chart |
| 40 steps + CFG=4 | SSIM = 1.0 | SSIM = 0.96 |
| Fusion time | ~11 s | < 0.01 s |

Scope boundary: chat LLMs show a constant BF16 logit noise floor (KL ~10⁻¹²) with no observable answer-quality difference, unlike continuous-pixel diffusion ODE trajectories.

### Result 3: Five image similarity metrics and cross-space constraints

[Image-Similarity-Metrics](Image-Similarity-Metrics/) compares MSE, SSIM, LPIPS, FID and CLIP Score on controlled image edits and maps which space each metric accepts (pixel `[H×W×3]` vs latent/velocity `[h×w×4]`):

| Modification | Human Perception | MSE | SSIM | LPIPS | Who Got Fooled? |
|---|---|---:|---:|---:|---|
| Brightness +30 | Hard to tell | 0.0138 | 0.922 | 0.029 | MSE over-reacts |
| Slight blur | Obviously blurry | 0.0009 | 0.853 | 0.329 | MSE misses it |

Scope boundary: FID is batch-level (set vs set) and needs enough samples for stable statistics; LPIPS/FID/CLIP backbones accept 3-channel RGB only.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Chapter 1: teacher trajectory collection and LoRA student training, 5 epochs | 1 × H100 NVL 94 GB, Azure Standard_NC40ads_H100_v5; region not recorded | not recorded | 6.98 USD per hour (East US) |
| Chapter 1: 10-sample quality check, DiffSynth, cfg_scale=1 | the same VM | not recorded | 6.98 USD per hour (East US) |
| Chapter 1: per-image inference, teacher 40 steps vs student 8 steps (Key Numbers box of the pipeline figure) | the same VM | 44.0 s per image (teacher), 9.5 s per image (student) | 0.09 USD per image (teacher), 0.02 USD per image (student), at 6.98 USD per hour (East US) |
| Chapter 1: 50-sample production benchmark, diffusers, CFG=4 | the same VM | mean 72.9 s per image (teacher, 40 steps) and 15.1 s per image (student, 8 steps), 4.82× faster; for 50 images each, 4,400 s, about 73 minutes of generation | 8.53 USD for the 4,400 s; 0.14 USD per image (teacher), 0.03 USD per image (student), at 6.98 USD per hour (East US) |
| Chapter 2: `fuse_lora` vs `set_adapters`, 10 image pairs at CFG=1 and 35 at CFG=4 | 1 × H100 NVL 95,830 MiB, Azure Standard_NC40ads_H100_v5, East US | fusion 11.28 s (CFG=1) and about 11 s (CFG=4); one inference 15.10 s fused and 15.68 s with `set_adapters` at CFG=1, 30.3 s and 30.9 s at CFG=4; total run time not recorded | fusion 0.02 USD; one inference 0.03 USD at CFG=1 and 0.06 USD at CFG=4, at 6.98 USD per hour (East US) |
| Chapter 3: cross-space experiments E1 to E6 on real generated images | Azure H100 NVL, NC40ads_H100_v5; region not recorded | not recorded | 6.98 USD per hour (East US) |
| Chapter 3: engine comparison, 4 engine configurations × 50 images | Azure Standard_NC80adis_H100_v5, listed in the chapter with 1 × H100 NVL 94 GB; region not recorded | not recorded | 13.96 USD per hour (East US) |
| Chapter 3: CPU demos `similarity_demo.py` and `fid_demo.py` | your machine, CPU only | not recorded | no Azure charge |
| Offline tests (step 1) | your machine; timed on Windows with Python 3.13.17 | under 1 second: 0.19 to 0.23 s wall clock in each of 3 runs on 8 December 2026 | no Azure charge |

Where these come from: the Chapter 1 VM size and GPU are in the Running on Azure and Setup sections of [Diffusion-Distillation/README.md](Diffusion-Distillation/README.md). That page says training took "a few hours" but records no start or end time, and its 10-sample check records a speedup but no times. The per-image times of Chapter 1 come from the Key Numbers box of [two_stage_pipeline.png](Diffusion-Distillation/images/two_stage_pipeline.png) and the two means in [production_bench_inference_time.png](Diffusion-Distillation/images/production_bench_inference_time.png); the count of 50 images comes from the chapter text. Chapter 2's times, image-pair counts and region come from the Running on Azure and Key Numbers tables of [LoRA-Merge-Quality-Impact/README.md](LoRA-Merge-Quality-Impact/README.md). [Image-Similarity-Metrics/README.md](Image-Similarity-Metrics/README.md) names the Chapter 3 hardware but records no run time on Azure; it gives the CPU demos as about 30 seconds and the three FID experiments as about 2, 2 and 5 minutes without a measured run, and its cross-engine seed-alignment comparison records no hardware or time. The offline tests were timed on 8 December 2026 by running `python -m unittest discover -s tests` 3 times. The hourly prices are the Linux pay-as-you-go list prices in East US of Standard_NC40ads_H100_v5 (6.98 USD) and Standard_NC80adis_H100_v5 (13.96 USD) from the Azure Retail Prices API, read on 8 December 2026. Only Chapter 2 names its region; for Chapters 1 and 3 East US is assumed. The costs exclude storage, network, model download and loading, VM setup and idle time.

## Steps

Pull this topic folder to inspect the figures and run the Chapter 3 evaluation scripts.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Local PC | Sparse-checkout this topic folder | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set DL-Algorithm-Insights/Diffusion-Models` | ~10 s |
| 2 | Local PC | Run the hub offline checks | `cd DL-Algorithm-Insights/Diffusion-Models && python -m unittest discover -s tests -v` | under 1 second ([measured](docs/TESTING.md#hub-offline-tests)) |
| 3 | Local PC | Pull LFS images for the three chapters | `git lfs pull --include "DL-Algorithm-Insights/Diffusion-Models/**"` | ~20 s |
| 4 | Local PC / GPU VM | Inspect and run the Chapter 3 metric scripts | `cd DL-Algorithm-Insights/Diffusion-Models/Image-Similarity-Metrics && ls scripts/` | depends on script |

Step 2 was timed on 2026-12-09 ([docs/TESTING.md](docs/TESTING.md#hub-offline-tests)); the other "Takes about" times are estimates for a first run, not measurements.

**Prerequisites:** Python 3.8+ and Git (with Git LFS for the comparison figures); `torch`, `lpips` and `diffusers` are needed only if running Chapter 3 metric computation or reproducing Chapter 1–2 GPU experiments.

### 1. Run the offline hub tests and read the three chapters

```bash
cd DL-Algorithm-Insights/Diffusion-Models
python -m unittest discover -s tests -v
```

Expected output: all 6 unit tests pass with `OK`. See [docs/TESTING.md](docs/TESTING.md) for scope and limits.

1. [Diffusion-Distillation](Diffusion-Distillation/) for reducing 40–50 steps to 8 steps.
2. [LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/) for serving the distilled LoRA without BF16 drift.
3. [Image-Similarity-Metrics](Image-Similarity-Metrics/) for choosing MSE, SSIM, LPIPS, FID and CLIP Score during distillation and evaluation.

### If a step stops

| You see | Do |
|---|---|
| Comparison images render as small text files | Run `git lfs pull --include "DL-Algorithm-Insights/Diffusion-Models/**"`. |
| Channel-count mismatch error when passing a 4-channel latent tensor to LPIPS, FID or CLIP | Decode the latent tensor through the VAE to 3-channel RGB first, or use MSE in latent space (see Chapter 3). |
| Distilled 8-step output degrades when hot-swapping LoRA via `set_adapters` | Switch to `fuse_lora` (and `unfuse_lora` before swapping) as documented in Chapter 2. |
