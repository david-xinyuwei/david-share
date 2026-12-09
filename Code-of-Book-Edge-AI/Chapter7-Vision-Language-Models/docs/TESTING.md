# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md) · [中文 README](../README-CN.md)

This page states what each check in `Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models` proves, how the offline test suite runs, and which experiments require NVIDIA GPU hardware.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 14 `.py` scripts (5 chapter listings and 9 snapshot scripts) parse with `ast.parse`; root listings preserve documented hyperparameters; `get_organ_prompt` and `dice_loss` behave as coded in isolation; `7.1.1_passport_ground_truth.json` (or a Git LFS pointer) and `7.1.1_passport_ocr_prompt.txt` share the same 13 field keys; both `samples/` files, all three `requirements.txt` files, and all three `projects/` snapshots (including the 14-cell notebook and Dice averages) match the recorded figures; both READMEs link every file and match the discovered test count | that `Phi-3.5-vision-instruct`, `Qwen2-VL`, `Phi-4-multimodal`, `vllm`, `onnxruntime_genai`, or `BiomedParse` run live on your GPUs |
| §7.1.1 passport OCR scripts | `python projects/Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py <passport.jpg>` (or `test_qwen2vl_7b_awq.py`, `test_qwen2vl_2b.py`, `test_phi4mm.py`) | NVIDIA GPU (8 GB to 80 GB VRAM depending on model; book comparison used A100 80 GB), Hugging Face access, and a local passport image | live VLM inference latency, peak VRAM, 3-run consistency, and field extraction on your image | accuracy across other passport layouts or languages |
| §7.1.2 Burberry dataset & Phi-3.5-vision fine-tuning | `python 7.1.2_burberry_download_dataset.py`, then run the full loop in `projects/Phi3-vision-Fine-tuning/README.MD` | NVIDIA GPU VM (book used Azure `NC40ads_H100_v5`, H100 NVL 94 GB), Hugging Face Hub access, `flash-attn`, and Weights & Biases (`wandb`) | dataset download, CSV creation, and `microsoft/Phi-3.5-vision-instruct` training on your machine | exact loss convergence or product accuracy on non-Burberry catalogs |
| §7.3 BiomedParse 2D / 3D fine-tuning | `python finetune_2d.py` / `python finetune_3d.py` inside a cloned `microsoft/BiomedParse` repository | NVIDIA GPU (book used Azure `Standard_NV36ads_A10_v5`, A10 24 GB; the minimum VRAM is not recorded), `biomedparse_v2.ckpt` (4.4 GB), and prepared CT-AMOS 2D/3D data | 2D CT organ and 3D adrenal gland Dice changes on your dataset | clinical performance or runtime fix of the unmodified summary print bug in `projects/BiomedParse-Fine-Tuning/finetune_3d.py` |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 15 tests in <n>s

OK
```

All 15 tests use only the Python 3 standard library and make no network, GPU, or Hugging Face calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndPureLogic` | 4 | all 14 `.py` scripts (5 root chapter scripts and 9 scripts under `projects/`) exist and parse with `ast.parse`; root listings keep their documented models, paths, and hyperparameters (`lr=5e-5`, `gradient_accumulation_steps = 64`, `eval_steps = 150`, `NUM_EPOCHS = 100`, `LEARNING_RATE = 1e-5`, `BATCH_SIZE = 1`, `output/finetune_3d/final.pth`); extracted `get_organ_prompt` maps `slice025_left_kidney.png` -> `"left kidney"` and `slice030_liver.png` -> `"liver"`; extracted `dice_loss` approaches `0` on matching predictions and rises on inverted predictions under a minimal fake tensor; all three `requirements.txt` files list the expected packages (9 root, 9 inference, 5 BiomedParse) |
| `TestDataPromptsAndSamples` | 4 | `7.1.1_passport_ground_truth.json` parses as valid JSON (or a valid Git LFS pointer) with all 13 expected fields (`Surname="GUPTA"`, `Given_Names="RAHUL RAM"`, `Passport_No="31195855"`, `Code="USA"`); the JSON template inside `7.1.1_passport_ocr_prompt.txt` has the identical 13 keys; `samples/7.1.2_phi3_vision_training_sample_format.txt` keeps the `<|user|>`, `<|image_1|>`, `<|assistant|>`, `{title}`, `{category3_code}`, and `{full_price}` markers; `samples/7.3.3_biomedparse_2d_data_layout.txt` keeps the four split directories (`train/`, `train_mask/`, `test/`, `test_mask/`) and example filenames |
| `TestProjectSnapshotsIntegrity` | 4 | all three `projects/` folders contain bilingual READMEs carrying the `2026-09` snapshot header and original location link; `projects/Phi3-vision-Inference-on-Edge/` preserves the 5-model January 2026 passport OCR table (`15.49GB`, `32.94s`, `13/13 (100%)`, `6.49GB`, `1.27s`, `6.36s`, `11.34s`, `11/13 (85%)`) and valid 14-cell notebook outputs (`NVIDIA A100 80GB PCIe`, `8.578864812850952`, `v0.5.0.post1`, `7.7732 GB`, `2.96 seconds`); `projects/Phi3-vision-Fine-tuning/` preserves the `NC40ads_H100_v5` setup, hyperparameters, and `$115.00` Nike validation output; `projects/BiomedParse-Fine-Tuning/` preserves the `Standard_NV36ads_A10_v5` / A10 24 GB setup, 2D and 3D Dice tables, and arithmetic parity (`42.5% -> 91.0%`, `+48.5%`; `73.9% -> 90.2%`, `+16.3%`) |
| `TestEvidenceParity` | 3 | key numbers across §7.1.1, §7.1.2, §7.3.3, §7.3.4, and all three snapshots appear in both `README.md` and `README-CN.md`; all 9 chapter listings, `requirements.txt`, and all 3 `projects/` directories exist on disk and are linked in both READMEs; badges and `Ran 15 tests` lines across both READMEs and both testing docs match the discovered test count |

## What the offline tests do not cover

- **Live GPU inference, quantization, and fine-tuning.** No CUDA kernels, `flash_attention_2`, vLLM engines, ONNX Runtime GenAI sessions, or BiomedParse model forward passes run offline.
- **Remote downloads and external assets.** The tests do not access Hugging Face Hub, Burberry product image URLs, Weights & Biases, `microsoft/BiomedParse`, `biomedparse_v2.ckpt`, or CT-AMOS NIfTI/NPZ files.
- **Known untouched source defects.** The snippet omissions in `7.3.3_biomedparse_2d_key_snippets.py` and `7.3.4_finetune_3d_core.py`, the dataset/epoch differences between `samples/7.3.3_biomedparse_2d_data_layout.txt`, `finetune_2d.py`, and the 2D training log, the label-ID inversion between `finetune_3d.py` and `visualize_3d.py`, and the unquoted f-string names on lines 318 and 348 of `projects/BiomedParse-Fine-Tuning/finetune_3d.py` are documented rather than modified.
