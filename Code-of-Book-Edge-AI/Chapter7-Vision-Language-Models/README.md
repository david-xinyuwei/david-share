# Chapter 7: Vision-Language Models and Computer Vision on the Edge

[![Book](https://img.shields.io/badge/book-Chapter%207%20%C2%B7%20China%20Machine%20Press%202026-0078D4)](../README.md)
[![Models](https://img.shields.io/badge/models-Phi--3.5--vision%20%C2%B7%20Qwen2--VL%20%C2%B7%20BiomedParse%20v2-0078D4)](#results)
[![Hardware](https://img.shields.io/badge/hardware-A100%2080GB%20%C2%B7%20H100%2094GB%20%C2%B7%20A10%2024GB-0078D4)](#results)
[![Committed](https://img.shields.io/badge/committed-2026--09--18-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-15%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Deploying vision-language models (VLMs) and pixel-level medical segmentation models on edge GPUs hits three practical limits: 4-bit quantization can corrupt character-level OCR fields, base VLMs fail on domain-specific catalog pricing without fine-tuning, and medical segmentation models drop to empty masks if pixel intensity ranges or organ prompts drift from pretraining. This folder holds the companion code, prompts, ground-truth data, and project snapshots for Chapter 7 (*Vision-Language Models and Computer Vision on the Edge*) of [*Edge-Side AI: Training, Optimizing and Deploying Small Models*](../README.md) (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026; [MIT license](../../LICENSE)): 9 companion files (5 Python scripts, 1 JSON ground-truth file, 1 prompt file, and 2 files under `samples/`), [`requirements.txt`](requirements.txt) (9 packages), and 3 full project snapshots under `projects/`. These files and snapshot records answer 4 questions:

1. On the 13-field US passport OCR task defined by Section 7.1.1, how do 5 open-source VLMs and 3 inference runtimes (Hugging Face Transformers, vLLM, and ONNX Runtime GenAI) compare on field accuracy, latency, and VRAM?
2. How does Section 7.1.2 prepare the Burberry product image dataset and configure `microsoft/Phi-3.5-vision-instruct` fine-tuning, and what validation behavior is recorded in the bundled snapshot?
3. How does Section 7.3.3 configure 2D BiomedParse v2 (`371M` parameters) CT organ segmentation (0–255 input range, filename-based prompts, and Dice Loss), and what before-vs-after Dice scores are recorded on NVIDIA A10 24 GB?
4. How does Section 7.3.4 convert 3D NIfTI volumes to NPZ and run 3D adrenal gland fine-tuning, and what before-vs-after Dice scores are recorded?

The verified answers are under [Results](#results), the section-to-file index and printed-book errata are under [Book Listings and Project Snapshots](#book-listings-and-project-snapshots), reproduction commands are under [Steps](#steps), and the offline test scope is in [`docs/TESTING.md`](docs/TESTING.md).

4 things to know before you start:

- **Dates and version status (as of 2026-09-18).** This chapter folder was committed on 2026-09-18 (all 3 snapshot headers mark `2026-09`). The underlying experiments were recorded in June 2024 (2024-06-24 to 2024-06-28 for Phi-3-Vision runtime tests, vLLM `v0.5.0.post1`, CUDA `12.2` / `12.5`), December 2024 (BiomedParse v2 on NVIDIA A10 24 GB), and January 2026 (5-model passport OCR benchmark on A100 80 GB). Exact Azure regions, full fine-tuning wall-clock times, and the Burberry run date are not recorded. [`requirements.txt`](requirements.txt) lists 9 unpinned packages (`torch`, `transformers`, `datasets`, `pandas`, `requests`, `pillow`, `wandb`, `numpy`, `nibabel`).
- **Hardware and offline boundary.** Book experiments ran on Azure GPU VMs: `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB), NVIDIA A100 80 GB PCIe, and `Standard_NV36ads_A10_v5` (NVIDIA A10 24 GB). Running the 15 offline unit tests needs only the Python 3 standard library with no GPU, network, or Hugging Face access.
- **External assets and snippet prerequisites.** Sample images (`images/usa-passport.jpg`), `biomedparse_v2.ckpt` (`4.4 GB`), and CT-AMOS NIfTI/NPZ volumes are not stored in this folder; images inside `projects/` link to external repository URLs. [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) is a partial snippet (omits `np`, `torch`, `img`, `fname`), [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) invokes `prepare_3d_data(...)` at import time on `ct_volume.nii.gz`, and [`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) calls `dice_loss` defined in [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py).
- **Known discrepancies left untouched in the source files.** Four source details remain verbatim and are documented rather than modified: (1) [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) notes 18 training / 6 test images and [`projects/BiomedParse-Fine-Tuning/finetune_2d.py`](projects/BiomedParse-Fine-Tuning/finetune_2d.py) sets `NUM_EPOCHS = 100`, while the saved 2D training log in [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) prints `Train: 72, Test: 18` and `30` epochs; (2) [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) writes NPZ keys `image`/`label`/`prompts` (`1` = left, `2` = right), while [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) reads CT-AMOS keys `imgs`/`gts`/`text_prompts` (`11` = right, `12` = left) and [`projects/BiomedParse-Fine-Tuning/visualize_3d.py`](projects/BiomedParse-Fine-Tuning/visualize_3d.py) maps `11` to left and `12` to right; (3) lines 318 and 348 of [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) contain unquoted f-string names (`{Organ}`, `{Before}`, `{After}`, `{Improve}`, `{Average}`) that raise `NameError` when printing the final summary; (4) the 4 scripts under `projects/Phi3-vision-Inference-on-Edge/scripts/` request 9 or 10 fields instead of all 13 fields in [`7.1.1_passport_ocr_prompt.txt`](7.1.1_passport_ocr_prompt.txt).

## Results

4 results, in the order of the work:

1. [Section 7.1.1 passport OCR across 5 VLMs and 3 runtimes](#result-1-section-711-passport-ocr-across-5-vlms-and-3-runtimes): on the 13-field US passport task (January 2026, A100 80 GB), only `Qwen2-VL-7B FP16` reached 13/13 (100%, `15.49 GB` VRAM, `32.94 s`), while `Qwen2-VL-7B-AWQ` cut latency to `1.27 s` and VRAM to `6.49 GB` but dropped to 11/13 (85%) with `Surname = USAGUPTA`; in June 2024 on H100 NVL 94 GB, vLLM `v0.5.0.post1` ran Phi-3-Vision in `2.96 s` (`22 GB` VRAM) vs `8.5 s` with Hugging Face FP16.
2. [Section 7.1.2 Phi-3.5-vision Burberry fine-tuning setup and validation](#result-2-section-712-phi-35-vision-burberry-fine-tuning-setup-and-validation): downloads `DBQ/Burberry.Product.prices.United.States`, formats prompts as `Product: {title}, Category: {category3_code}, Full Price: {full_price}`, and trains `microsoft/Phi-3.5-vision-instruct` (`float16`, `flash_attention_2`, `AdamW` `lr=5e-5`, `gradient_accumulation_steps=64`, `eval_steps=150`, 90% / 10% split, `max_length=512`, 1 epoch on H100 NVL 94 GB), producing `$115.00` for size 6.5 and the full Nike product name on the e-commerce validation check.
3. [Section 7.3.3 BiomedParse 2D CT organ segmentation fine-tuning](#result-3-section-733-biomedparse-2d-ct-organ-segmentation-fine-tuning): keeping 0–255 `float32` pixel values, extracting full organ prompts (`"left kidney"`), and training BiomedParse v2 (`371M` params, `batch_size=1`, `lr=1e-5`, Dice Loss) on NVIDIA A10 24 GB (December 2024) raised average 6-slice CT Dice from `42.5%` to `91.0%` (`+48.5%`, per-slice range `68.7%` to `97.7%`).
4. [Section 7.3.4 BiomedParse 3D adrenal gland conversion and fine-tuning](#result-4-section-734-biomedparse-3d-adrenal-gland-conversion-and-fine-tuning): converting NIfTI to compressed NPZ and fine-tuning BiomedParse 3D over 30 slices (`[1, 30, 512, 512]`, `1247` left / `892` right adrenal voxels, frozen backbone, 100 epochs, `lr=1e-5`) on NVIDIA A10 24 GB (December 2024) raised average Dice from `73.9%` to `90.2%` (`+16.3%`: left `70.8%` -> `87.7%`, right `76.9%` -> `92.6%`).

Where they come from: all companion configurations, prompt schemas, and 13-field ground-truth values come from the 9 files committed on 2026-09-18 and are checked offline by [`tests/test_offline.py`](tests/test_offline.py) (details in [`docs/TESTING.md`](docs/TESTING.md)); benchmark numbers and saved execution logs come from the 3 snapshots under [`projects/Phi3-vision-Inference-on-Edge/`](projects/Phi3-vision-Inference-on-Edge/) (including `Phi3-vision-Inference-on-Edge.ipynb` from June 2024 and the January 2026 5-VLM comparison), [`projects/Phi3-vision-Fine-tuning/`](projects/Phi3-vision-Fine-tuning/), and [`projects/BiomedParse-Fine-Tuning/`](projects/BiomedParse-Fine-Tuning/) (December 2024).

### Result 1: Section 7.1.1 passport OCR across 5 VLMs and 3 runtimes

[`7.1.1_passport_ocr_prompt.txt`](7.1.1_passport_ocr_prompt.txt) requests JSON extraction of 13 US passport fields matching [`7.1.1_passport_ground_truth.json`](7.1.1_passport_ground_truth.json) (`Type: "P"`, `Code: "USA"`, `Passport_No: "31195855"`, `Surname: "GUPTA"`, `Given_Names: "RAHUL RAM"`, `Date_of_birth: "22 JAN 1974"`, `Endorsements: "SEE PAGE 51"`). In the January 2026 comparison on NVIDIA A100 80 GB (3 deterministic runs per model with `do_sample=False`), MRZ code `P<USAGUPTA<<RAHUL<RAM<<<` caused country-code prefix errors on 4-bit and smaller models:

| Model (2026-01, A100 80 GB) | Parameters | Quantization | Peak VRAM | Latency (s) | Field accuracy (of 13) | Surname output | Observed issue |
|---|---:|---|---:|---:|---|---|---|
| Qwen2-VL-7B FP16 | 7B | None | 15.49 GB | 32.94 | 13/13 (100%) | `GUPTA` | Only 100% accurate model |
| Qwen2-VL-7B-AWQ (vLLM) | 7B | 4-bit AWQ | 6.49 GB | 1.27 | 11/13 (85%) | `USAGUPTA` | 58% less VRAM, 26x faster, MRZ prefix merged |
| Qwen2-VL-2B | 2B | None | ~5 GB | 6.36 | 11/13 (85%) | `RAM` | Surname/given-name confusion |
| Phi-4-multimodal | 5.6B | None | ~12 GB | 11.34 | 11/13 (85%) | `USAGUPTA` | MRZ parse error |
| Phi-3-Vision | 4.2B | None | ~8 GB | ~8 | 11/13 (85%) | `GUPTA` | Formatting issue |

Earlier June 2024 tests in [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD) and `Phi3-vision-Inference-on-Edge.ipynb` compared inference runtimes for `microsoft/Phi-3-vision-128k-instruct`: on A100 80 GB (driver `535.54.03`, CUDA `12.2`), Hugging Face FP16 took about `13 s` (`~12 GB` VRAM; notebook cell 9 logged `8.58 s` on a `600x805` image) vs bitsandbytes INT4 at about `17 s` (`6 GB` VRAM). On Azure `NC40ads_H100_v5` (H100 NVL 94 GB, driver `555.42.02`, CUDA `12.5`), Hugging Face FP16 took `8.5 s`, vLLM `v0.5.0.post1` took `2.96 s` (`22 GB` VRAM, `7.7732 GB` weights, `109.73 toks/s`), and ONNX Runtime GenAI (`1phi3v.py -m cuda-fp16`, `nvcc 11.0.194`) took about `4 s` (`11 GB` VRAM) with incomplete fields. On non-passport images, traffic scene captioning ran in `4.56 s` (notebook cell 11 logged `4.67 s`), while Chinese ID card OCR (cell 7, `9.62 s`) produced inaccurate names and addresses.

Verbatim excerpt from `projects/Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb` (cell 13, 27 June 2024):

```text
INFO 06-27 01:51:56 llm_engine.py:164] Initializing an LLM engine (v0.5.0.post1) with config: model='microsoft/Phi-3-vision-128k-instruct', ... dtype=torch.bfloat16, max_seq_len=4096
INFO 06-27 01:51:58 model_runner.py:224] Loading model weights took 7.7732 GB
Processed prompts: 100%|██████████| 1/1 [00:02<00:00,  2.94s/it, est. speed input: 737.22 toks/s, output: 109.73 toks/s]
Inference time: 2.96 seconds
```

Limits: the benchmark evaluates a single US passport sample image; all 3 repeats per model produced identical outputs because `do_sample=False`, so errors are deterministic rather than sampling noise.

### Result 2: Section 7.1.2 Phi-3.5-vision Burberry fine-tuning setup and validation

Section 7.1.2 prepares the Hugging Face dataset `DBQ/Burberry.Product.prices.United.States` via [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py) (saving `./data/burberry_dataset/images/{product_code}.jpg` and `./data/burberry_dataset/burberry_dataset.csv`) and configures `microsoft/Phi-3.5-vision-instruct` in [`7.1.2_phi35_vision_train_config.py`](7.1.2_phi35_vision_train_config.py) and [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD):

| Configuration item (§7.1.2) | Companion listing value | Full snapshot script (`projects/Phi3-vision-Fine-tuning/README.MD`) |
|---|---|---|
| Base model & hardware | `microsoft/Phi-3.5-vision-instruct`, `device_map="cuda"`, `torch.float16`, `flash_attention_2` | Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB), `torch_dtype="auto"`, `trust_remote_code=True` |
| Optimization & tracking | `AdamW`, `lr=5e-5`, `gradient_accumulation_steps=64`, `eval_steps=150`, `wandb` project `davidwei-phi35-v` | `torch.manual_seed(3)`, 90% train / 10% val split, `max_length=512`, `batch_size=1`, `num_epochs=1`, 10 logged val images (`336x336`) |
| Checkpoint & inference | — | saves best model to `/root/phi35v-saved_models/best_model` (plus 3 processor files via `wget`); inference uses `max_new_tokens=500`, `do_sample=False` |

Verbatim training sample format from [`samples/7.1.2_phi3_vision_training_sample_format.txt`](samples/7.1.2_phi3_vision_training_sample_format.txt):

```text
<|user|>\n<|image_1|>What is shown in this image?<|end|><|assistant|>\n
Product: {title}, Category: {category3_code}, Full Price: {full_price}<|end|>
```

In [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD), both base `Phi-3-v` and base `Phi-3.5-v` answered `"1.what is the price in 6.5? 2.What is the good?"` incorrectly before SFT. After fine-tuning, querying an e-commerce product image (`/root/5.jpg`) returned:

```text
Predicted Text: 1. The price for size 6.5 is $115.00. 2. The good is Nike Dunk Low DD1503-101 Women's White Black Leather Sneaker Shoes Size 9 PRO43.
```

Limits: the snapshot reports qualitative validation and links to Weights & Biases screenshots in the original repository, but does not record total dataset row count, numeric train/validation loss values, exact run date, or total training duration.

### Result 3: Section 7.3.3 BiomedParse 2D CT organ segmentation fine-tuning

[`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) and [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) highlight three requirements for fine-tuning `microsoft/BiomedParse` v2 (`371M` parameters, `biomedparse_v2.ckpt` `4.4 GB`) on CT slices: keep pixel values in `0–255` (`np.float32`, never `/ 255.0`), preserve multi-word organ prompts from filenames (`slice025_left_kidney.png` -> `"left kidney"`), and train with `batch_size=1`, `AdamW` (`lr=1e-5`, `weight_decay=0.01`), `CosineAnnealingLR`, and `dice_loss`. On Azure `Standard_NV36ads_A10_v5` (NVIDIA A10 24 GB, December 2024), [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) records the 6-slice test results:

| Test CT slice (2024-12, A10 24 GB) | Text prompt | Ground-truth pixels | Predicted pixels | Before fine-tuning (Dice) | After fine-tuning (Dice) |
|---|---|---:|---:|---:|---:|
| `slice025` | `left kidney` | 2,174 | 2,117 | 34.9% | 97.7% (+62.8%) |
| `slice025` | `right kidney` | 1,763 | 1,786 | 47.6% | 97.5% (+50.0%) |
| `slice030` | `left kidney` | 2,079 | 2,012 | 41.7% | 95.9% (+54.2%) |
| `slice030` | `liver` | 1,299 | 1,423 | 53.2% | 92.0% (+38.8%) |
| `slice030` | `right kidney` | 2,902 | 2,834 | 39.8% | 94.2% (+54.4%) |
| `slice035` | `left kidney` | 2,897 | 2,156 | 37.9% | 68.7% (+30.8%) |
| Average (6 slices) | — | — | — | 42.5% | 91.0% (+48.5%) |

Verbatim training log excerpt from [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md):

```text
[1/4] Loading model...
   Loaded 1050/1050 params
[2/4] Loading data...
   Train: 72, Test: 18
   Sample input range: 0 - 255   ← Critical: NO normalization!
[3/4] Evaluating ORIGINAL model...
   Original Dice: 42.5%
[4/4] Training for 30 epochs...
Epoch   1: Loss=0.7854
Epoch  30: Loss=0.1359, Dice=91.0%
DONE! Original: 42.5% -> Best: 91.0%
Improvement: +48.5%
```

Limits: the saved log prints `Train: 72, Test: 18` and `30` epochs, whereas [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) annotates 18 training / 6 test images and [`projects/BiomedParse-Fine-Tuning/finetune_2d.py`](projects/BiomedParse-Fine-Tuning/finetune_2d.py) sets `NUM_EPOCHS = 100`. Training wall-clock time is not recorded.

### Result 4: Section 7.3.4 BiomedParse 3D adrenal gland conversion and fine-tuning

[`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) loads a NIfTI volume and label map with `nibabel`, scales intensities to `0–255` (`np.uint8`), and saves a compressed NPZ (`image`, `label`, `prompts=['left adrenal gland', 'right adrenal gland']`). [`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) shows the 100-epoch per-organ, per-slice training loop (`AdamW`, `lr=1e-5`, saving `output/finetune_3d/final.pth`). In [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py), the backbone is frozen and `forward_eval_with_grad` (`slice_batch_size=2`) trains on slices `15:45` of `CT_AMOS_amos_0018.npz` (`torch.Size([1, 30, 512, 512])`, `0–255`) for 100 epochs on NVIDIA A10 24 GB (December 2024):

| 3D target organ (2024-12, A10 24 GB) | Ground-truth voxels | Before fine-tuning (Dice) | After fine-tuning (Dice) | Dice change |
|---|---:|---:|---:|---:|
| Left adrenal gland | 1247 | 70.8% | 87.7% | +16.9% |
| Right adrenal gland | 892 | 76.9% | 92.6% | +15.7% |
| Average (2 organs) | — | 73.9% | 90.2% | +16.3% |

Verbatim training log excerpt from [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md):

```text
[2/4] Loading data...
   Input shape: torch.Size([1, 30, 512, 512]), range: 0-255
   Left adrenal: 1247 voxels
   Right adrenal: 892 voxels
[3/4] Evaluating ORIGINAL model...
   Left Adrenal: 70.8%
   Right Adrenal: 76.9%
   Average: 73.9%
[4/4] Training for 100 epochs...
Epoch  10: Loss=0.4521, Dice=75.6%
Epoch 100: Loss=0.0745, Dice=90.2%  -> New best!
DONE! Original: 73.9% -> Best: 90.2%
Improvement: +16.3%
```

Limits: the 3D run evaluates on the same 30-slice volume (`CT_AMOS_amos_0018.npz`, slices `15:45`) that it fine-tunes on; [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) and [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) use different NPZ key names and label IDs; [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) lines 318 and 348 leave `{Organ}`, `{Before}`, `{After}`, `{Improve}`, and `{Average}` unquoted.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| §7.1.1 snapshot, June 2024: `microsoft/Phi-3-vision-128k-instruct` with Hugging Face on one passport, one Chinese ID card and one traffic image | Azure "NC A100 GPU VM" (the snapshot's words) with 1 × `NVIDIA A100 80GB PCIe` (driver 535.54.03, CUDA 12.2); the VM size is not recorded | FP16 per image: 8.58 s for the passport, 9.62 s for the ID card and 4.67 s for the traffic image (notebook cells 9, 7 and 11); the page states about 13 s per passport with FP16 and about 17 s with bitsandbytes INT4; model loading not timed | no price: the VM size is not recorded |
| §7.1.1 snapshot, June 2024: the same model on the passport with Hugging Face FP16, vLLM `v0.5.0.post1` and ONNX Runtime GenAI | Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB, host `h100vm`) | Hugging Face FP16 8.5 s; vLLM 2.96 s after 13 s of engine start-up (log 01:51:56 to 01:52:09, of which 9 s CUDA graph capture); ONNX Runtime GenAI about 4 s; model downloads and the vLLM source build not timed | 0.02 USD for the 8.5 s, 0.03 USD for the 15.96 s of vLLM with start-up, 0.01 USD for the 4 s, at 6.98 USD per hour (East US; the region is not recorded) |
| §7.1.1 benchmark, January 2026: 5 VLMs on the 13-field passport, 3 runs each | `NVIDIA A100 80GB GPU`; the VM size is not recorded | 1.27 s (`Qwen2-VL-7B-AWQ`, vLLM) to 32.94 s (`Qwen2-VL-7B FP16`) per image, the average each script prints over its 3 runs; model loading and the whole benchmark not timed | no price: the VM size is not recorded |
| §7.1.2 data preparation: download the `DBQ/Burberry.Product.prices.United.States` images and write the CSV | the snapshot's Azure GPU VM, `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB) | not recorded | 6.98 USD per hour (East US; the region is not recorded) |
| §7.1.2 fine-tuning of `microsoft/Phi-3.5-vision-instruct` on the Burberry data, 1 epoch | Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB) | not recorded | 6.98 USD per hour (East US; the region is not recorded) |
| §7.1.2 inference test: base `Phi-3-v` and `Phi-3.5-v` before fine-tuning, the fine-tuned model on `/root/5.jpg` after | Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB) | not recorded | 6.98 USD per hour (East US; the region is not recorded) |
| §7.3.3 and §7.3.4 data preparation: 2D CT slices saved as PNG with the organ in the file name; NIfTI to NPZ with [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) for 3D | not recorded | not recorded | no price: no VM size recorded |
| §7.3.3 BiomedParse v2 2D fine-tuning, 30 epochs in the saved log, with the 6-slice test evaluation, December 2024 | Azure `Standard_NV36ads_A10_v5` (NVIDIA A10 24 GB) | not recorded | 3.20 USD per hour (East US; the region is not recorded) |
| §7.3.4 BiomedParse 3D fine-tuning on the adrenal glands, 100 epochs, December 2024 | Azure `Standard_NV36ads_A10_v5` (NVIDIA A10 24 GB) | not recorded | 3.20 USD per hour (East US; the region is not recorded) |
| Offline tests (step 1) | local machine; measured on Windows with Python 3.13.17 | under 1 second: `Ran 15 tests in 0.059s`, 0.22 s wall clock | no Azure charge |

Where these come from: the A100 times are the outputs of cells 9, 7 and 11 of [`Phi3-vision-Inference-on-Edge.ipynb`](projects/Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb), whose cell 0 runs `nvidia-smi` on the A100; the vLLM inference and start-up times are the log in its cell 13. The "about 13 s" and "about 17 s", the other H100 times, the `NC40ads_H100_v5` size and the January 2026 latencies are stated in [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD), and each script under `projects/Phi3-vision-Inference-on-Edge/scripts/` times 3 runs and prints their average. The VM of the Burberry stages is named in [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) and the VM of the BiomedParse runs in [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md); neither page states a duration, and the Burberry training screenshots are outside this folder. The offline-test time was measured on 8 December 2026 by running the step 1 command. Prices are list prices from the Azure Retail Prices API (Linux pay-as-you-go, read on 8 December 2026); no page names a region, so the East US price is used. The figures leave out model, checkpoint and dataset downloads, the vLLM source build, storage, network and idle VM time, which this folder does not record.

## Book Listings and Project Snapshots

All 9 companion files preserve their printed-book paths:

| Section | File | Description |
|---|---|---|
| 7.1.1 | [`7.1.1_passport_ocr_prompt.txt`](7.1.1_passport_ocr_prompt.txt) | JSON extraction prompt for 13-field passport OCR |
| 7.1.1 | [`7.1.1_passport_ground_truth.json`](7.1.1_passport_ground_truth.json) | 13-field US passport ground truth |
| 7.1.2 | [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py) | Download Burberry product images and write CSV |
| 7.1.2 | [`samples/7.1.2_phi3_vision_training_sample_format.txt`](samples/7.1.2_phi3_vision_training_sample_format.txt) | Phi-3-Vision training sample format |
| 7.1.2 | [`7.1.2_phi35_vision_train_config.py`](7.1.2_phi35_vision_train_config.py) | Phi-3.5-vision core fine-tuning configuration |
| 7.3.3 | [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) | Filename-as-prompt 2D CT data directory layout |
| 7.3.3 | [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) | Three 2D fine-tuning details (0–255 input, prompt extraction, Dice Loss) |
| 7.3.4 | [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) | NIfTI to compressed NPZ conversion |
| 7.3.4 | [`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) | 3D per-slice fine-tuning core loop |

Snapshots of the 3 `david-share` projects cited in Chapter 7 (saved under `projects/` as of 2026-09; images link back to the original folders):

| Folder | Section | Content | Original location |
|---|---|---|---|
| [`projects/Phi3-vision-Inference-on-Edge/`](projects/Phi3-vision-Inference-on-Edge/) | §7.1.1 | Passport OCR multi-VLM and multi-runtime inference scripts and notebook | [`Multimodal-Models/Phi3-vision-Inference-on-Edge`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/Phi3-vision-Fine-tuning/Phi3-vision-Inference-on-Edge) |
| [`projects/Phi3-vision-Fine-tuning/`](projects/Phi3-vision-Fine-tuning/) | §7.1.2 | Phi-3.5-vision Burberry product recognition fine-tuning guide and code | [`Multimodal-Models/Phi3-vision-Fine-tuning`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/Phi3-vision-Fine-tuning) |
| [`projects/BiomedParse-Fine-Tuning/`](projects/BiomedParse-Fine-Tuning/) | §7.3 | BiomedParse 2D/3D fine-tuning and visualization scripts | [`Multimodal-Models/BiomedParse-Fine-Tuning`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/MedImageParse/BiomedParse-Fine-Tuning) |

Differences from the printed text:

- §7.1.2 [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py): `import pandas as pd` and output-directory creation (`os.makedirs("./data/burberry_dataset/images", exist_ok=True)`) added.

## Steps

These steps run the offline test suite locally and then invoke the chapter's passport OCR, Burberry fine-tuning, and BiomedParse 2D/3D workflows on a GPU host.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | fetch this chapter and run the 15 offline unit tests | `git clone`, `python -m unittest discover -s tests -v` | seconds |
| 2 | NVIDIA GPU VM | install dependencies and run §7.1.1 passport OCR scripts | `pip install -r requirements.txt`, `python projects/Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py <passport.jpg>` | `1.27 s` to `32.94 s` per image (3-run model avg); install not recorded |
| 3 | NVIDIA GPU VM | download §7.1.2 Burberry dataset and prepare Phi-3.5-vision fine-tuning | `python 7.1.2_burberry_download_dataset.py` | not recorded |
| 4 | NVIDIA GPU VM (the book used an A10 24 GB) | clone `microsoft/BiomedParse` and run §7.3 2D/3D fine-tuning | `python finetune_2d.py`, `python finetune_3d.py` | not recorded |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, network, or Hugging Face account is required.
- **Passport OCR inference (Step 2).** NVIDIA GPU (`~5 GB` VRAM for `Qwen2-VL-2B`, `6.49 GB` for `Qwen2-VL-7B-AWQ`, `15.49 GB` for `Qwen2-VL-7B FP16`; book benchmark used A100 80 GB and H100 NVL 94 GB), `qwen-vl-utils` / `accelerate` (or `vllm` for AWQ, `onnxruntime_genai` for `1phi3v.py`), and a local passport image path.
- **Burberry fine-tuning (Step 3).** NVIDIA GPU VM (book used Azure `NC40ads_H100_v5`, H100 NVL 94 GB), `flash-attn`, Hugging Face Hub access to `DBQ/Burberry.Product.prices.United.States` and `microsoft/Phi-3.5-vision-instruct`, and a Weights & Biases (`wandb`) login.
- **BiomedParse 2D/3D fine-tuning (Step 4).** NVIDIA GPU (book used Azure `Standard_NV36ads_A10_v5`, A10 24 GB; the minimum VRAM is not recorded), a clone of [microsoft/BiomedParse](https://github.com/microsoft/BiomedParse), `biomedparse_v2.ckpt` (`4.4 GB`), `hydra` / `matplotlib` (from [`projects/BiomedParse-Fine-Tuning/requirements.txt`](projects/BiomedParse-Fine-Tuning/requirements.txt)), and prepared CT-AMOS 2D PNGs or 3D NPZ volumes.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models
cd Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models
python -m unittest discover -s tests -v
```

The test command needs no GPU or network access and ends with:

```text
Ran 15 tests in <n>s

OK
```

### 2. Install dependencies and run Section 7.1.1 passport OCR

```bash
pip install -r requirements.txt
pip install transformers torch accelerate qwen-vl-utils pillow
python projects/Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py images/usa-passport.jpg
```

To compare the other models from [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD), run `test_qwen2vl_7b_awq.py` (needs `pip install vllm`), `test_qwen2vl_2b.py`, `test_phi4mm.py`, or `python3 projects/Phi3-vision-Inference-on-Edge/1phi3v.py -m cuda-fp16` with your passport image path. Each comparison script prints 3 runs, average latency, peak VRAM, and consistency (`Consistent` when all 3 outputs match).

### 3. Download Burberry data and run Section 7.1.2 fine-tuning

```bash
python 7.1.2_burberry_download_dataset.py
```

This creates `./data/burberry_dataset/images/*.jpg` and `./data/burberry_dataset/burberry_dataset.csv`. For the full training and inference loop built around [`7.1.2_phi35_vision_train_config.py`](7.1.2_phi35_vision_train_config.py), follow [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) and fetch the 3 processor files into the saved checkpoint directory before inference:

```bash
cd /root/phi35v-saved_models/best_model
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/preprocessor_config.json
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/processing_phi3_v.py
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/image_processing_phi3_v.py
```

### 4. Run Section 7.3 BiomedParse 2D and 3D fine-tuning

```bash
git clone https://github.com/microsoft/BiomedParse.git
cd BiomedParse
# Place biomedparse_v2.ckpt (4.4GB) in the BiomedParse root, copy finetune_2d.py / finetune_3d.py,
# and update SAVE_DIR, data_root, IMG_PATH, and GT_PATH to your CT-AMOS dataset paths.
python finetune_2d.py
python finetune_3d.py
```

In the December 2024 A10 24 GB runs, 2D training printed `DONE! Original: 42.5% -> Best: 91.0%` and 3D training printed `Epoch 100: Loss=0.0745, Dice=90.2% -> New best!`. After training, run `visualize_2d.py` or `visualize_3d.py` to generate before-vs-after comparison figures.

### If a step stops

| You see | Do |
|---|---|
| `FileNotFoundError: Image file not found: <path>` in `1phi3v.py` or a missing `images/usa-passport.jpg` error in `scripts/test_*.py` | pass an existing local passport image path as the CLI argument (`images/usa-passport.jpg` is not stored in this snapshot) |
| Passport OCR returns `Surname = "USAGUPTA"` on `Qwen2-VL-7B-AWQ` or `Phi-4-multimodal` | switch to `Qwen2-VL-7B FP16` (only 13/13 model) or strip the MRZ country-code prefix with `fix_mrz_country_code` from [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD) |
| Warning `` `nvidia-ammo` package is now deprecated and renamed as `nvidia-modelopt` `` during vLLM FP8 quantization | follow the warning and use `nvidia-modelopt` (TensorRT Model Optimizer) |
| `Failed to download <image_url>` or HTTP error in [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py) | skip failed image URLs with the `download_image` try/except guard shown in [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) |
| `Error loading model or processor` when loading `/root/phi35v-saved_models/best_model` | download `preprocessor_config.json`, `processing_phi3_v.py`, and `image_processing_phi3_v.py` into the checkpoint directory (Step 3) |
| `NameError` running [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) or [`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) directly | those two root files are chapter snippets (`dice_loss` is defined in `7.3.3_biomedparse_2d_key_snippets.py`); run the complete scripts [`projects/BiomedParse-Fine-Tuning/finetune_2d.py`](projects/BiomedParse-Fine-Tuning/finetune_2d.py) and [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) |
| `FileNotFoundError` for `ct_volume.nii.gz` when running [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) | replace the example call paths (`ct_volume.nii.gz`, `adrenal_label.nii.gz`) with your own NIfTI volume and label paths |
| BiomedParse 2D outputs empty or incorrect masks | keep input pixel intensities in `0–255` (`img.astype(np.float32)`); do not divide by `255.0` |
| BiomedParse 2D predicts both kidneys when prompted for `"left kidney"` | extract the full organ prompt via `" ".join(base.split("_")[1:])` instead of taking only `fname.split("_")[-1]` |
| `GlobalHydra is already initialized` on a second BiomedParse load | call `GlobalHydra.instance().clear()` before `initialize(config_path="configs/model", ...)` |
| `ValueError: Batch size > 1 is not supported.` or unstable 2D masks across mixed prompts | keep `batch_size=1` in both 2D `DataLoader` and 3D inputs |
| `Warning: Fine-tuned model not found at output/finetune_2d/biomedparse_2d_correct_best.pt` (or `output/finetune_3d/biomedparse_3d_adrenal_best.pt`) | run `finetune_2d.py` / `finetune_3d.py` first, or update `ft_path` in `visualize_2d.py` / `visualize_3d.py` |
| `NameError: name 'Organ' is not defined` at the end of [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) (lines 318 and 348) | the checkpoint is already saved before that summary table; quote `'Organ'`, `'Before'`, `'After'`, `'Improve'`, and `'Average'` in your local working copy if you want the summary header printed |

