# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what the offline checks in this topic folder verify and what they do not verify.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Hub offline tests | `python -m unittest discover -s tests -v` | Python 3.8+ (standard library only) | All three chapter folders and bilingual READMEs exist, headline numbers in the hub README match each chapter's source file, and every Python script under the hub parses cleanly | GPU distillation training, LoRA image quality or LPIPS/FID/CLIP runtime outputs |

## Hub offline tests

```bash
python -m unittest discover -s tests -v
```

Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the command above took 0.14 s to 0.20 s from start to exit, and unittest reported 0.024 s to 0.025 s.

| Test class | Tests | What it asserts |
|---|---|---|
| `ChapterStructureTests` | 2 | All three chapter folders (`Diffusion-Distillation`, `LoRA-Merge-Quality-Impact`, `Image-Similarity-Metrics`) with EN/CN READMEs and hub docs are present |
| `EvidenceParityTests` | 3 | Key metrics quoted in the hub README (`40–50`, `30–45`, `0.2×`, `0.86`, `SSIM=0.88~0.91`, `SSIM=0.96`, `0.0138`, `0.029`, `0.0009`, `0.329`) appear verbatim in their source chapters |
| `ChapterPythonSyntaxTests` | 1 | Every `.py` file under the hub (including `Image-Similarity-Metrics/scripts/`) parses cleanly with `ast.parse` |

## What is not tested offline

- Re-training the 20B diffusion distillation model (Chapter 1) requires an H100 94 GB GPU and proprietary training data.
- Re-running `fuse_lora` vs `set_adapters` comparisons (Chapter 2) requires a GPU and diffusers checkpoints.
- Running LPIPS, FID and CLIP scripts (Chapter 3) requires PyTorch, `lpips` and downloaded vision backbones.
