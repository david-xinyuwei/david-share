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

Three things to know before you start:

- Each chapter was a standalone project until 2026-12-07 and keeps its own README, images, scripts and original dates (recorded in 2026-06 to 2026-11).
- Chapter 1 trained and evaluated a 20B diffusion model on one Azure `Standard_NC40ads_H100_v5` VM (1 × H100 NVL 94 GB, 320 GiB RAM); Chapters 2 and 3 analyze BF16 rounding behavior and pixel/latent evaluation metrics on diffusion outputs.
- No training checkpoints or proprietary customer images are included; Chapter 3 includes standalone scripts under `Image-Similarity-Metrics/scripts/`.

## Results

Three results, in workflow order:

1. [Trajectory distillation from 40–50 steps to 8 steps](#result-1-trajectory-distillation-from-4050-steps-to-8-steps): on a single H100 NVL (94 GB), trajectory distillation compressed denoising from 40–50 steps (30–45 s/image) to ~8 steps (~0.2× relative time, ~5× average speedup on the 10-sample DiffSynth check with all samples SSIM > 0.86, followed by a 50-sample diffusers CFG=4 production benchmark).
2. [LoRA fusion vs dynamic adapter loading](#result-2-lora-fusion-vs-dynamic-adapter-loading): on distilled diffusion models (8–16 steps, CFG=4), `fuse_lora` matched offline merge (SSIM = 1.0, ~11 s fusion time) whereas `set_adapters` dropped to SSIM = 0.88–0.91 (a 2–18% quality gap across step/CFG settings; at 40 steps, SSIM = 0.96).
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
| Distilled 8–16 steps + CFG=4 | SSIM = 1.0 | SSIM = 0.88–0.91 |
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

## Steps

Pull this topic folder to inspect the figures and run the Chapter 3 evaluation scripts.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Local PC | Sparse-checkout this topic folder | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set DL-Algorithm-Insights/Diffusion-Models` | ~10 s |
| 2 | Local PC | Run the hub offline checks | `cd DL-Algorithm-Insights/Diffusion-Models && python -m unittest discover -s tests -v` | ~1 s |
| 3 | Local PC | Pull LFS images for the three chapters | `git lfs pull --include "DL-Algorithm-Insights/Diffusion-Models/**"` | ~20 s |
| 4 | Local PC / GPU VM | Inspect and run the Chapter 3 metric scripts | `cd DL-Algorithm-Insights/Diffusion-Models/Image-Similarity-Metrics && ls scripts/` | depends on script |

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
