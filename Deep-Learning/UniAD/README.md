# UniAD FlashAttention-2 Optimization and VAD Vectorized Perception

[![Models](https://img.shields.io/badge/models-UniAD%20%C2%B7%20VAD-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20NC40ads__H100__v5%20%C2%B7%20H100%20NVL%2094%20GB-0078D4)](#results)
[![Dates](https://img.shields.io/badge/work%20dates-May%20%26%20Nov%202025%20%C2%B7%20merged%20Dec%202026-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Training end-to-end autonomous-driving perception models such as UniAD requires large GPU memory and long epoch times, while dense bird's-eye-view (BEV) planning grids add inference overhead. This folder combines the UniAD Stage 1 FlashAttention-2 optimization code, configurations, and 6-epoch training logs with the merged chapter [VAD-Training/](VAD-Training/) (merged on 7 December 2026; original README and figures preserved) to answer 4 questions:

1. Which attention layers in UniAD are replaced by FlashAttention-2, and why are the BEV encoder and cross-attention left unchanged?
2. On a single Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB), how much training speed and VRAM does FP16 + FlashAttention-2 save over FP32 and FP16 baselines across 6 epochs?
3. How do training loss, gradient stability, and multi-GPU scaling behave under FP16 + FlashAttention-2, and what limits apply?
4. How does VAD ([VAD-Training/](VAD-Training/)) replace dense BEV grids with vectorized polylines and differentiable planning constraints?

The answers are under [Results](#results). The original full deployment guide is preserved in [docs/RESULTS.md](docs/RESULTS.md); detailed reports are in [06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md](06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md), [06_Documentation/UniAD_Architecture_Complete.md](06_Documentation/UniAD_Architecture_Complete.md), and [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md). To run the offline checks or reproduce training on your own GPU, follow [Steps](#steps); what the offline suite covers is in [docs/TESTING.md](docs/TESTING.md).

<img src="VAD-Training/images/5.png" width="900" alt="VAD overall pipeline and three vectorized safety constraints from arXiv:2303.12077: left, multi-view camera images pass through the backbone and BEV encoder to form BEV features; middle, Map Queries feed the Vectorized Map Transformer to output Map Vectors and Agent Queries feed the Vectorized Motion Transformer to output Motion Vectors; right, the Planning Transformer combines Ego Query with updated Agent and Map Queries plus high-level driving command and Ego Status to decode the Ego Vector; far right, three training-only constraints penalize ego-agent collision, lane-boundary overstepping, and lane-direction deviation.">

What the figure shows: the two-stage VAD architecture from [arXiv:2303.12077](https://arxiv.org/pdf/2303.12077) (stored in [VAD-Training/](VAD-Training/) as `VAD-Training/images/5.png`), moving from multi-sensor BEV features to vectorized Map, Motion, and Ego polylines and three training-only safety constraints.

4 things to know before you start:

- **Dates and observed software versions.** The three 6-epoch UniAD logs were recorded on 12–13 November 2025 on an Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) VM (NVIDIA H100 NVL 94 GB; Azure region Korea Central, from the host name `h100vm.koreacentral.cloudapp.azure.com` that the logs print). Raw logs record `Python 3.9.25`, `PyTorch 2.0.1+cu118`, `TorchVision 0.15.2+cu118`, `MMCV 1.6.1`, `MMDetection 2.26.0`, `MMDetection3D 1.0.0rc6+609ee08`, and `NVCC 12.6` (`11.8` in `fp16_test.log`), with `FlashAttention 2.4.2` documented in the analysis report. The older setup notes in [docs/RESULTS.md](docs/RESULTS.md) list `python=3.8`, `mmcv-full==1.6.0`, and `mmdet==2.28.2`. The [VAD-Training/](VAD-Training/) chapter has its earliest repository commit on 18 May 2025 and was merged into this folder on 7 December 2026 without altering its content.
- **Validation limit and dataset scope.** All three UniAD runs trained 6 epochs × 323 iterations/epoch (1,938 steps total, `samples_per_gpu=1`, initialized from `ckpts/bevformer_r101_dcn_24ep.pth`) and saved the epoch-6 checkpoint, then stopped at validation step `0/81` with `torch._dynamo.exc.InternalTorchDynamoError` (`TypeError: cannot create weak reference to 'Box3DMode' object`). No validation mAP or NDS scores appear in the logs. Although the analysis document labels the split "NuScenes v1.0-trainval", 323 training iterations and 81 validation samples at batch size 1 match the size of NuScenes v1.0-mini. Multi-GPU figures (8 GPUs / 16 GPUs) are estimates, not multi-GPU runs; [VAD-Training/](VAD-Training/) is a technical walkthrough with no training scripts or GPU logs.
- **Preserved code and script quirks.** Files under `01_Code/`, `02_Configs/`, and `04_Analysis_Scripts/` are kept unchanged as originally delivered: [01_Code/__init__.py](01_Code/__init__.py) does not import `FlashMultiheadAttention` (add `from .flash_attention import FlashMultiheadAttention, FlashCrossAttention` after copying into upstream UniAD); [02_Configs/base_track_map_flashattn.py](02_Configs/base_track_map_flashattn.py) inherits `./base_track_map.py`; and [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) reads from relative path `training_logs/` rather than `03_Logs/`.
- **Git LFS result CSVs.** [05_Results/comparison_6epochs_15iter.csv](05_Results/comparison_6epochs_15iter.csv) and [05_Results/comparison_with_speedup.csv](05_Results/comparison_with_speedup.csv) are tracked via Git LFS; a clone without `git lfs pull` sees 129-byte pointer files, while the full raw logs live in `03_Logs/` and the offline tests recompute the 50 aligned samples directly from those logs.

## Results

4 results, in the order of the work:

1. [Decoder self-attention integration in UniAD](#result-1-decoder-self-attention-integration-in-uniad): FlashAttention-2 replaces only the 6 `DetectionTransformerDecoder` self-attention layers (`embed_dims=256`, `num_heads=8`, `loss_scale=512`), while the 6-layer BEV encoder and decoder cross-attention stay on sparse deformable attention.
2. [Single-GPU H100 6-epoch training speed and VRAM](#result-2-single-gpu-h100-6-epoch-training-speed-and-vram): across 50 aligned 15-iteration samples over 6 epochs (323 iterations/epoch), `FP16 + FlashAttention-2` averages 3.1907 s/iter (`1.290x` vs FP32 4.1169 s/iter, `1.026x` vs FP16 3.2740 s/iter) and reduces mean memory over all 192 logged iterations from 48.32 GB to 39.91 GB (−17.4%, 8.41 GB saved), with per-epoch speedups in 1.287x–1.295x.
3. [Training convergence, gradient stability, and multi-GPU limits](#result-3-training-convergence-gradient-stability-and-multi-gpu-limits): 50-sample average loss drops from 115.67 (FP32) and 97.78 (FP16) to 93.69 (FP16 + FA2) with zero `loss: nan`, while FP16/FA2 gradient norms rise to 236.99 / 231.14 (vs FP32 83.05) and standard attention accounts for 15–20% of compute on 1 GPU; multi-GPU projections are ~1.38x (8 GPUs) and ~1.45x (16 GPUs).
4. [VAD vectorized scene representation and planning constraints](#result-4-vad-vectorized-scene-representation-and-planning-constraints): compressing a `256×200×200` fused BEV grid into explicit polylines (100 map lines, 15 agent trajectories, 6 ego waypoints) reduces representation size to <25 KB, speeds up inference by 2–9× (~50 ms perception + vectorization, 3 ms planning), and applies 3 differentiable safety constraints (collision 1.5 m / 3 m, boundary <1 m, lane direction).

Where they come from: Results 1–3 come from the 12–13 November 2025 runs on Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) recorded in [03_Logs/fp32_test.log](03_Logs/fp32_test.log), [03_Logs/fp16_test.log](03_Logs/fp16_test.log), and [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log), analyzed by [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) into [05_Results/comparison_6epochs_15iter.csv](05_Results/comparison_6epochs_15iter.csv) and documented in [docs/RESULTS.md](docs/RESULTS.md), [06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md](06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md), [06_Documentation/UniAD_Architecture_Complete.md](06_Documentation/UniAD_Architecture_Complete.md), and [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md). Result 4 comes from the merged chapter [VAD-Training/](VAD-Training/) (earliest commit 18 May 2025, merged 7 December 2026), which summarizes the VAD paper [arXiv:2303.12077](https://arxiv.org/pdf/2303.12077).

### Result 1: Decoder self-attention integration in UniAD

[01_Code/flash_attention.py](01_Code/flash_attention.py) implements and registers `FlashMultiheadAttention` (`flash_attn_qkvpacked_func`) and `FlashCrossAttention` (`flash_attn_func`) via `@ATTENTION.register_module()`. [02_Configs/base_track_map_flashattn.py](02_Configs/base_track_map_flashattn.py) enables FP16 (`loss_scale=512.`) and swaps only the 6 self-attention layers of `DetectionTransformerDecoder` (`embed_dims=256`, `num_heads=8`, `attn_drop=0.1`, `proj_drop=0.1`).

| UniAD Component | Original Implementation | Optimized Implementation | Reason |
|---|---|---|---|
| BEV Encoder (`BEVFormerEncoder`, 6 layers) | `TemporalSelfAttention` + `SpatialCrossAttention` (`MSDeformableAttention3D`) | Unchanged | Sparse deformable attention is incompatible with dense FlashAttention-2 |
| Decoder Self-Attention (`DetectionTransformerDecoder`, 6 layers) | `MultiheadAttention` | `FlashMultiheadAttention` | Dense Query-to-Query attention (900 queries, 256 dims, 8 heads) fits `flash_attn_qkvpacked_func` |
| Decoder Cross-Attention (6 layers) | `CustomMSDeformableAttention` | Unchanged | Sparse BEV sampling pattern (`num_levels=1`) |
| Backbone & Neck | ResNet-101 (DCNv2) + FPN | Unchanged | Convolutional feature extraction, not attention |

Limits: [01_Code/flash_attention.py](01_Code/flash_attention.py) forces `batch_first=True` with a warning when initialized with `batch_first=False`, and [01_Code/__init__.py](01_Code/__init__.py) does not import `FlashMultiheadAttention` (unlike the text in [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md)); see [If a step stops](#if-a-step-stops).

### Result 2: Single-GPU H100 6-epoch training speed and VRAM

All three configurations ran 6 epochs (323 iterations/epoch, 1,938 total steps) on 1 × NVIDIA H100 NVL (94 GB) on 12–13 November 2025. Averages below are over the 50 aligned 15-iteration samples computed by [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) and re-verified from the raw logs by `tests/test_offline.py`; the Memory Usage column is the mean over all 192 logged iterations of each run, as in the original report (the 50 samples give 48.33 GB, 41.20 GB and 39.91 GB):

| Configuration | Avg Time/Iter | Avg Loss | Memory Usage | Speedup vs FP32 |
|---|---:|---:|---:|---:|
| FP32 baseline (`base_track_map_fp32.py`) | 4.1169 s | 115.67 | 48.32 GB | 1.000x |
| FP16 baseline (`base_track_map_fp16.py`) | 3.2740 s | 97.78 | 41.20 GB | 1.257x |
| FP16 + FlashAttention-2 (`base_track_map_flashattn.py`) | 3.1907 s | 93.69 | 39.91 GB | 1.290x |

Per-epoch speed stability across the same 50 samples:

| Epoch | FP32 Avg Time (s) | FP16 Avg Time (s) | FP16 + FA2 Avg Time (s) | FA2 Speedup vs FP32 |
|---:|---:|---:|---:|---:|
| 1 | 4.1000 | 3.2508 | 3.1670 | 1.295x |
| 2 | 4.1157 | 3.2709 | 3.1876 | 1.291x |
| 3 | 4.1080 | 3.2788 | 3.1890 | 1.288x |
| 4 | 4.1272 | 3.2833 | 3.1967 | 1.291x |
| 5 | 4.1273 | 3.2811 | 3.2005 | 1.290x |
| 6 | 4.1313 | 3.2877 | 3.2112 | 1.287x |

Excerpts from [03_Logs/fp32_test.log](03_Logs/fp32_test.log), [03_Logs/fp16_test.log](03_Logs/fp16_test.log), and [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log) (Epoch 1 iter 30 and Epoch 6 iter 320, per-head loss fields omitted):

```text
2025-11-12 13:14:55,497 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, time: 4.081, data_time: 0.101, memory: 49478, ..., loss: 181.5931, grad_norm: 116.2406
2025-11-12 15:52:53,976 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, time: 3.242, data_time: 0.093, memory: 42172, ..., loss: 150.8363, grad_norm: 149.3243
2025-11-13 01:40:12,789 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, time: 3.159, data_time: 0.027, memory: 40862, ..., loss: 135.8908, grad_norm: 136.2294
2025-11-13 03:22:18,208 - mmdet - INFO - Epoch [6][320/323] lr: 1.358e-05, time: 3.182, data_time: 0.031, memory: 40870, ..., loss: 74.0285, grad_norm: 231.5983
```

Wall-clock span from first logged iteration to Epoch 6 iter 320 dropped from 133.0 min (FP32) and 106.0 min (FP16) to 103.1 min (FP16 + FA2). Memory values reported in MMCV logs are peak allocated MiB (`49,492` MiB = 48.33 GiB for FP32, `42,206` MiB = 41.22 GiB for FP16, `40,870` MiB = 39.91 GiB for FA2); the original report's 48.32 GB, 41.20 GB, and 39.91 GB (8.41 GB / 17.4% reduction vs FP32) are the means of all 192 logged iterations per run (MiB / 1024). Across all non-NaN logged rows (192 FP32, 173 FP16, 149 FA2), mean iteration times are 4.1442 s, 3.3018 s, and 3.2244 s.

### Result 3: Training convergence, gradient stability, and multi-GPU limits

Across the 50 aligned samples, mean training loss fell from 115.67 (FP32) and 97.78 (FP16) to 93.69 (FP16 + FA2; 21.98 below FP32, 4.09 below FP16). Final logged training loss at Epoch 6 iter 320 was 96.09 (FP32), 83.79 (FP16), and 74.03 (FA2), with zero `loss: nan` lines across all 192 logged iterations in each file.

Two training observations and two scope limits apply:

- **FP16 gradient norm and overflow skips.** Mean gradient norm across the 50 aligned samples was 83.05 (FP32), 236.99 (FP16), and 231.14 (FA2). Across all 192 logged lines per file, `grad_norm: nan` occurred 0 times in FP32, 19 times in FP16 (`loss_scale='dynamic'`), and 43 times in FA2 (`loss_scale=512.0`). `generate_6epochs_comparison.py` matches only numeric `grad_norm` rows, which is why the 15-iteration alignment produces 50 shared rows.
- **No logged validation accuracy.** All three runs saved `Saving checkpoint at 6 epochs`, then failed at validation step `0/81` with `torch._dynamo.exc.InternalTorchDynamoError` (`TypeError: cannot create weak reference to 'Box3DMode' object`). Validation mAP and NDS were therefore not measured in these runs.
- **Why single-GPU FA2 over FP16 is +2.6% (`1.026x`).** In [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md), ResNet-101 accounts for 40–50% of UniAD compute and deformable attention accounts for 20–30%, leaving 15–20% in standard dense attention.
- **Multi-GPU scaling (projected, not measured).** [docs/RESULTS.md](docs/RESULTS.md) and [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md) report the following multi-GPU projections (8-GPU and 16-GPU rows are estimates, not logged hardware runs):

| GPUs | FP16 Speedup vs FP32 | FP16 + FA2 Speedup vs FP32 | FA2 Additional Gain vs FP16 |
|---|---:|---:|---:|
| 1 GPU (measured on H100 NVL) | 1.257x | 1.290x | +2.6% |
| 8 GPUs (estimated) | 1.257x | ~1.38x | +10% |
| 16 GPUs (estimated) | 1.257x | ~1.45x | +15% |

### Result 4: VAD vectorized scene representation and planning constraints

The merged chapter [VAD-Training/](VAD-Training/) documents how VAD ([arXiv:2303.12077](https://arxiv.org/pdf/2303.12077)) complements dense-BEV pipelines by fusing 6-camera features (ResNet-50 + FPN + DepthHead) and LiDAR voxels (SparseConv, 0.1 m) into a `256×200×200` BEV grid with 4-frame ConvGRU memory, then compressing the scene into explicit polylines before planning:

| Vectorized Element | Source Module | Polyline Representation | Safety Constraint & Training Weight |
|---|---|---|---|
| Static road map | BEV grid + Map Query (`100×256`) | 100 lines × 20 points × 2 coords | `L_map` (Manhattan + Focal, `λ = 1.0`) |
| Dynamic agent motion | BEV grid + Agent Query (300) | 15 vehicles × 6 points × 2 coords (3 s) | `L_motion` (`l1` + Focal, `λ = 1.0`) |
| Ego planned trajectory | Planning Transformer + Ego Query | 6 waypoints × 2 coords (3 s) | `L_imi` (Imitation, `λ = 1.0`) |
| Vectorized safety bounds | Pairwise polyline distances & heading | Collision, lane boundary, lane direction | `L_col` (`1.5 m` lat / `3 m` lon, `λ = 5.0`), `L_bd` (`< 1 m`, `λ = 5.0`), `L_dir` (`> 10°` / `> 20°`, `λ = 2.0`) |

Reported efficiency numbers in [VAD-Training/](VAD-Training/): scene representation drops from tens of MB (dense BEV grid) to `<25 KB`, inference runs `2–9×` faster, and perception + vectorization takes `~50 ms` while the Planning Transformer takes `3 ms` (AdamW `lr=2e-4`, `wd=0.01`, Cosine Annealing for 60 epochs, warm-up 1,000 iters). Note: the chapter states `> 10°` for the lane-direction threshold in the overview and `> 20°` in Section 5.1; both figures are kept as written in [VAD-Training/](VAD-Training/).

<img src="VAD-Training/images/6.png" width="900" alt="Figure 3 of the VAD paper (arXiv:2303.12077), Illustration of Vectorized Planning Constraints: three top-down road sketches with a blue ego car and red cars; left, the Ego-Agent Collision Constraint marks longitudinal and lateral safety gaps; middle, the Ego-Boundary Overstepping Constraint marks a boundary safety gap to the lane edge; right, the Ego-Lane Directional Constraint uses the lane direction as guidance.">

What the figure shows: Figure 3 of [arXiv:2303.12077](https://arxiv.org/pdf/2303.12077) (`VAD-Training/images/6.png`), the paper's sketch of the three vectorized planning constraints that the table above lists as `L_col`, `L_bd` and `L_dir`: keep longitudinal and lateral distance to other cars, stay away from the lane boundary, and follow the direction of the nearest lane. Limits: [VAD-Training/](VAD-Training/) is an explanatory chapter covering architecture, 10 submodules, and dataset coordinate conversions (nuScenes, Lyft-Level5, KITTI, Waymo); it does not include training scripts or local GPU logs.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, 14 tests (step 1) | your machine; Python 3 standard library only | under 1 second, measured on 8 December 2026 | no Azure charge |
| Environment setup, NuScenes preparation, and copying the module and configs into UniAD (steps 2–3) | the training VM below; its logs load the conda environment `uniad` from `/root/anaconda3` | not recorded | 9.423 USD per hour (Korea Central) |
| FP32 baseline training, 6 epochs (step 4) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5`, Korea Central | 134.1 minutes (12 November 2025, 13:12:38 to 15:26:45) | 21.06 USD |
| FP16 baseline training, 6 epochs (step 4) | the same VM | 106.9 minutes (12 November 2025, 15:51:01 to 17:37:57) | 16.79 USD |
| FP16 + FlashAttention-2 training, 6 epochs (step 4) | the same VM | 104.3 minutes (13 November 2025, 01:38:10 to 03:22:27) | 16.38 USD |
| Regenerating the comparison CSV with `generate_6epochs_comparison.py` (step 6) | your machine; Python with `pandas` | not recorded | no Azure charge |

Where these come from: each training time runs from the first time-stamped line of [03_Logs/fp32_test.log](03_Logs/fp32_test.log), [03_Logs/fp16_test.log](03_Logs/fp16_test.log) and [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log) to its `Saving checkpoint at 6 epochs` line; validation then stopped at `0/81` after `elapsed: 0s`. All three logs print the host `h100vm.koreacentral.cloudapp.azure.com`, which gives the region, and [docs/RESULTS.md](docs/RESULTS.md) names the VM size. Cost is hours × 9.423 USD, the list price of `Standard_NC40ads_H100_v5` in Korea Central from the Azure Retail Prices API (Linux, pay-as-you-go, read on 8 December 2026); the three runs took 5.76 hours together, 54.23 USD. The cost section of [06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md](06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md) assumes 2.50 USD per hour for an H100 instead of this list price. [03_Logs/flashattn_test.log](03_Logs/flashattn_test.log) and [03_Logs/flashattn_test_latest.log](03_Logs/flashattn_test_latest.log) are earlier copies of the FP16 + FlashAttention-2 log, cut off in epoch 2 and epoch 4, and add no time. The figures do not include storage (OS disk and NuScenes data), network, the VM's idle time between runs, or multi-GPU training (step 5), which no log records. The offline tests were timed with Python 3.13.17 on a Windows VM: `unittest` reported 0.223 s for the 14 tests.

## Steps

These steps verify the package offline and reproduce the UniAD FlashAttention-2 deployment and 6-epoch training comparison on an NVIDIA GPU machine.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get this folder and run the 14 offline tests | `git sparse-checkout set Deep-Learning/UniAD`, `python -m unittest discover -s tests` | seconds |
| 2 | GPU machine (Linux) | create conda env, clone upstream UniAD, install MMDet3D & FlashAttention-2 | `conda create -n uniad_fa2`, `pip install flash-attn>=2.4.2 --no-build-isolation` | 5–10 minutes for FlashAttention-2 compile (total setup not recorded) |
| 3 | GPU machine (or Windows) | copy FlashAttention code and 3 configs into `$UNIAD_ROOT` | `./deploy.sh $UNIAD_ROOT` (or `.\deploy.ps1 -UniadRoot <path>`) | not recorded |
| 4 | GPU machine | run single-GPU Stage 1 training (FP32, FP16, FP16 + FA2) | `python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py` | 103–133 minutes per 6-epoch run on 1 × H100 NVL |
| 5 | GPU machine (optional) | run multi-GPU distributed training (2 or 8 GPUs) | `bash tools/uniad_dist_train.sh projects/configs/stage1_track_map/base_track_map_flashattn.py 8` | not recorded |
| 6 | your machine | regenerate the 6-epoch comparison table and CSV from logs | `python 04_Analysis_Scripts/generate_6epochs_comparison.py` | not recorded |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, PyTorch, MMCV, pandas, or network required.
- **GPU hardware (Steps 2–5).** Linux (Ubuntu 20.04/22.04) or Windows with WSL2, NVIDIA GPU with ≥ 40 GB VRAM (`sm_80` or newer such as A100 or H100; validated on Azure `NC40ads_H100_v5` with 1 × H100 NVL 94 GB).
- **Software stack (Steps 2–5).** CUDA 11.8 or 12.x, PyTorch `2.0.1`, TorchVision `0.15.2`, `mmcv-full==1.6.0` (logs used `1.6.1`), `mmdet==2.28.2` (logs used `2.26.0`), `mmsegmentation==0.30.0`, `mmdetection3d v1.0.0rc6`, and `flash-attn>=2.4.2`.
- **Upstream repository and dataset.** Official [OpenDriveLab/UniAD](https://github.com/OpenDriveLab/UniAD) (`v2.0`) and NuScenes data prepared under `$UNIAD_ROOT/data/nuscenes` (~5 GB mini or ~300 GB full v1.0-trainval) plus pretrained weights `ckpts/bevformer_r101_dcn_24ep.pth`.
- **Log analysis (Step 6).** Python with `pandas`, and the three 6-epoch log files placed in a `training_logs/` directory relative to the working directory.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/UniAD
cd Deep-Learning/UniAD

python -m unittest discover -s tests
```

Expected output (no GPU or network access needed):

```text
..............
----------------------------------------------------------------------
Ran 14 tests in <n>s

OK
```

### 2. Set up the upstream UniAD environment and FlashAttention-2

Full step-by-step installation commands (including CUDA 12.1 alternatives and NuScenes data prep) are in [docs/RESULTS.md](docs/RESULTS.md). Core setup from the package guide:

```bash
conda create -n uniad_fa2 python=3.8 -y
conda activate uniad_fa2
pip install torch==2.0.1 torchvision==0.15.2 --index-url https://download.pytorch.org/whl/cu118

git clone https://github.com/OpenDriveLab/UniAD.git
cd UniAD
git checkout v2.0
export UNIAD_ROOT=$(pwd)

pip install mmcv-full==1.6.0 -f https://download.openmmlab.com/mmcv/dist/cu118/torch2.0/index.html
pip install mmdet==2.28.2 mmsegmentation==0.30.0
git clone https://github.com/open-mmlab/mmdetection3d.git && cd mmdetection3d && git checkout v1.0.0rc6 && pip install -e . && cd ..
pip install yapf==0.40.1 einops lyft_dataset_sdk networkx==2.2 numba==0.53.0 numpy pandas plyfile scikit-image tensorboard trimesh==2.35.39
pip install flash-attn>=2.4.2 --no-build-isolation
```

### 3. Deploy the FlashAttention module and configs into UniAD

From `Deep-Learning/UniAD`, run [deploy.sh](deploy.sh) on Linux (or [deploy.ps1](deploy.ps1) on Windows PowerShell):

```bash
./deploy.sh $UNIAD_ROOT
# On Windows PowerShell:
# .\deploy.ps1 -UniadRoot "C:\path\to\UniAD"
```

Expected output excerpt from `deploy.sh`:

```text
✓ Found UniAD directory: <UNIAD_ROOT>
✓ Validated UniAD directory structure
✓ FlashAttention module deployed
✓ Configuration files deployed
Deployment Complete!
```

Before starting training, verify that `$UNIAD_ROOT/projects/mmdet3d_plugin/uniad/modules/__init__.py` exports `FlashMultiheadAttention` (see [If a step stops](#if-a-step-stops)) and that `$UNIAD_ROOT/projects/configs/stage1_track_map/base_track_map.py` exists (referenced by [02_Configs/base_track_map_flashattn.py](02_Configs/base_track_map_flashattn.py)).

### 4. Run single-GPU Stage 1 training

```bash
cd $UNIAD_ROOT

# FP32 baseline
python tools/train.py projects/configs/stage1_track_map/base_track_map_fp32.py --work-dir work_dirs/stage1_fp32

# FP16 baseline
python tools/train.py projects/configs/stage1_track_map/base_track_map_fp16.py --work-dir work_dirs/stage1_fp16

# FP16 + FlashAttention-2
python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py --work-dir work_dirs/stage1_flashattn
```

Expected log format from [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log):

```text
2025-11-13 01:40:12,789 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, eta: 2:00:09, time: 3.159, data_time: 0.027, memory: 40862, ..., loss: 135.8908, grad_norm: 136.2294
2025-11-13 03:22:27,870 - mmdet - INFO - Saving checkpoint at 6 epochs
```

### 5. Run multi-GPU training (optional)

```bash
cd $UNIAD_ROOT

bash tools/uniad_dist_train.sh projects/configs/stage1_track_map/base_track_map_flashattn.py 2 --work-dir work_dirs/stage1_flashattn_2gpu
bash tools/uniad_dist_train.sh projects/configs/stage1_track_map/base_track_map_flashattn.py 8 --work-dir work_dirs/stage1_flashattn_8gpu
```

### 6. Run the 6-epoch log comparison script

[04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) reads `training_logs/fp32_test.log`, `training_logs/fp16_test.log`, and `training_logs/flashattn_test_6epochs.log` and writes `training_logs/comparison_6epochs_15iter.csv`. Link or copy `03_Logs/` to `training_logs/` first:

```bash
mkdir -p training_logs
cp 03_Logs/fp32_test.log 03_Logs/fp16_test.log 03_Logs/flashattn_test_6epochs.log training_logs/
python 04_Analysis_Scripts/generate_6epochs_comparison.py
```

### If a step stops

| You see | Do |
|---|---|
| `ModuleNotFoundError: No module named 'flash_attn'` or `ImportError` from `01_Code/flash_attention.py` (`FLASH_ATTN_AVAILABLE=False`) | Install FlashAttention with `pip install flash-attn>=2.4.2 --no-build-isolation` on a CUDA `sm_80+` GPU, or fall back to [02_Configs/base_track_map_fp16.py](02_Configs/base_track_map_fp16.py) |
| `Error: UniAD directory not found` / `Error: Module directory not found` / `Error: Config directory not found` | Pass the root of an `OpenDriveLab/UniAD` checkout (`v2.0`) that contains `projects/mmdet3d_plugin/uniad/modules` and `projects/configs/stage1_track_map` |
| `FlashMultiheadAttention` not found when importing from `projects.mmdet3d_plugin.uniad.modules` | [01_Code/__init__.py](01_Code/__init__.py) does not import `FlashMultiheadAttention`; add `from .flash_attention import FlashMultiheadAttention, FlashCrossAttention` to `__init__.py` after running `deploy.sh` |
| `FileNotFoundError` for `base_track_map.py` when launching `base_track_map_flashattn.py` | Confirm `base_track_map.py` exists in `projects/configs/stage1_track_map/` (as in upstream UniAD), or point `_base_` in your deployed copy to `./base_track_map_fp32.py` |
| `RuntimeError: CUDA out of memory` | Keep `samples_per_gpu=1`, switch from FP32 ([02_Configs/base_track_map_fp32.py](02_Configs/base_track_map_fp32.py)) to FP16 or FA2, or enable decoder gradient checkpointing (`with_cp=True`) |
| `TypeError: cannot create weak reference to 'Box3DMode' object` / `torch._dynamo.exc.InternalTorchDynamoError` at validation `0/81` | Training and epoch-6 checkpoint saving already succeeded before validation; disable `torch.compile` during evaluation or set `torch._dynamo.config.suppress_errors = True` as printed in the traceback |
| `grad_norm: nan` lines or loss divergence under FP16 | Occasional `grad_norm: nan` skips occurred in the logged FP16 (19/192) and FA2 (43/192) runs with zero `loss: nan`; if loss diverges, switch `fp16` to `loss_scale='dynamic'` or lower `optimizer.lr` from `2e-4` to `1e-4` |
| `FileNotFoundError` for `training_logs/fp32_test.log` when running `generate_6epochs_comparison.py` | Copy or symlink `03_Logs/*.log` into `training_logs/` before running [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py), or run `python -m unittest discover -s tests` which parses `03_Logs/` directly |

