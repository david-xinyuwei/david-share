# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, how to run the offline tests, what each test class asserts, and what is not tested without a GPU or NuScenes data.

## The three checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | folder and chapter layout, bilingual README and `docs/` links, `ast.parse` syntax across Python code and configs, `FlashMultiheadAttention` / `FlashCrossAttention` AST structure, exact recomputation of the 50-sample 6-epoch timing, speedup, loss, gradient norm, and VRAM figures directly from `03_Logs/`, `05_Results/` presence or LFS pointer integrity, and number parity between the root README pair and source files | CUDA kernel execution, FlashAttention compilation, or validation accuracy |
| Log comparison scripts | `python 04_Analysis_Scripts/generate_6epochs_comparison.py` | Python + `pandas`, with the three 6-epoch logs placed under `training_logs/` | regenerates `comparison_6epochs_15iter.csv` and prints the 50-sample Time, Loss, and Grad Norm tables | training speed on different GPU models or PyTorch/CUDA versions |
| Live UniAD training on GPU | `python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py` | Linux, NVIDIA GPU with ≥ 40 GB VRAM, PyTorch 2.0.1, MMCV 1.6.x, MMDetection3D `v1.0.0rc6`, `flash-attn >= 2.4.2`, upstream `OpenDriveLab/UniAD`, and NuScenes data | actual iteration time, memory usage, and training convergence on your hardware | validation mAP/NDS unless the `torch._dynamo` evaluation error is resolved |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 14 tests require no GPU, PyTorch, MMCV, pandas, or network access. They inspect the source code with `ast` (handling UTF-16 LE BOM in `02_Configs/base_track_map_fp32.py`) and re-parse the raw training logs under `03_Logs/` directly with the Python standard library.

| Test class | Tests | What it asserts |
|---|---|---|
| `ProjectStructureTests` | 4 | the root README pair (`README.md`, `README-CN.md`), moved guide pair (`docs/RESULTS.md`, `docs/RESULTS_CN.md`), and testing pair (`docs/TESTING.md`, `docs/TESTING_CN.md`) exist and link back to the root README; `01_Code/`..`06_Documentation/`, root deployment scripts, and `VAD-Training/` exist; both root READMEs contain 4 questions and 4 anchor-linked results; every relative link and `<img>` target in the root and `docs/` pages exists on disk |
| `PythonSyntaxAndConfigTests` | 4 | every `.py` file under `01_Code/`, `02_Configs/`, `04_Analysis_Scripts/`, and `VAD-Training/` parses cleanly with `ast.parse`; `01_Code/flash_attention.py` defines `FlashMultiheadAttention` and `FlashCrossAttention` subclassing `BaseModule` with `@ATTENTION.register_module()` and `forward`; `base_track_map_flashattn.py` sets `FlashMultiheadAttention` (`embed_dims=256`, `num_heads=8`), keeps `CustomMSDeformableAttention`, sets `loss_scale=512.` and `total_epochs = 6`, while `base_track_map_fp16.py` sets `loss_scale='dynamic'`; the two log-analysis scripts define `parse_training_log` and the three speedup columns |
| `LogEvidenceParityTests` | 4 | `fp32_test.log`, `fp16_test.log`, and `flashattn_test_6epochs.log` each contain 192 logged iterations across 6 epochs on `NVIDIA H100 NVL` with `PyTorch: 2.0.1+cu118`, `Saving checkpoint at 6 epochs`, and zero `loss: nan`; replicating `generate_6epochs_comparison.py` on those raw logs produces 50 aligned samples with exact means (`4.1169` / `3.2740` / `3.1907` s/iter, `1.257x` / `1.290x` / `1.026x` speedup, `115.67` / `97.78` / `93.69` loss, `83.05` / `236.99` / `231.14` grad norm, and `48.33` / `41.20` / `39.91` GiB memory) and per-epoch speedups `1.287x`–`1.295x`; both CSV files under `05_Results/` exist as either valid Git LFS pointers (`size 5177` / `8050`) or populated CSVs |
| `ReadmeEvidenceParityTests` | 2 | every headline UniAD and VAD number quoted in `README.md` and `README-CN.md` appears verbatim in the source documentation (`docs/RESULTS.md`, `06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md`, and `VAD-Training/readme.md`); `VAD-Training/` bilingual pages retain the arXiv reference `2303.12077` and `VAD-Training/images/5.png` and `6.png` have valid image headers (PNG or JPEG) |

## What is not tested offline

- Importing `01_Code/flash_attention.py` or executing `flash_attn_qkvpacked_func` / `flash_attn_func` on CUDA hardware.
- Deploying into an upstream `OpenDriveLab/UniAD` checkout with `deploy.sh` or `deploy.ps1` and running Stage 1 training on NuScenes.
- Multi-GPU scaling estimates (8 GPUs `~1.38x`, 16 GPUs `~1.45x`), which are projections in `06_Documentation/DEPLOYMENT_GUIDE.md` rather than logged runs.
- NuScenes validation accuracy (`mAP` / `NDS`), because all three 6-epoch logs stop at validation step `0/81` with `torch._dynamo.exc.InternalTorchDynamoError`.
- End-to-end training or inference for `VAD-Training/`, which is an explanatory chapter without bundled code or training logs.
