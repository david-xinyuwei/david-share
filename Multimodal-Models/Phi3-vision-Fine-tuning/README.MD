# Phi-3.5-Vision, Phi-4-multimodal and Qwen2-VL: Fine-Tuning and Edge Inference on Azure GPUs

[![Models](https://img.shields.io/badge/models-Phi--3.5--Vision%20%C2%B7%20Phi--4--multimodal%20%C2%B7%20Qwen2--VL-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20NC40ads__H100__v5%20%C2%B7%20A100-0078D4)](#steps)
[![Recorded](https://img.shields.io/badge/recorded-2024--06%20to%202026--01-0078D4)](#results)
[![Book](https://img.shields.io/badge/book-Edge--Side%20AI%20%C2%A77.1-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Adapting small vision-language and multimodal models for domain tasks — e-commerce product inspection, speech translation, document VQA, or passport OCR — requires deciding how to fine-tune within GPU memory limits and which inference runtime fits edge latency and VRAM budgets. This topic hub brings together four related Azure GPU studies, including the companion projects referenced in *Edge-Side AI: Training, Optimizing and Deploying Small Models* (2026), Chapter 7 (`§7.1.1` and `§7.1.2`, [Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/](../../Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/)). Three formerly standalone folders — [SFT-Phi-4-mm/](SFT-Phi-4-mm/), [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) and [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) — were merged here on 7 December 2026 with their original files unchanged, except a missing closing parenthesis and a note on code absent from the page, both added to Use-Unsloth-to-fine-tune-VLM on 9 December 2026. Four questions guide the work:

1. Can full fine-tuning of `microsoft/Phi-3.5-vision-instruct` on Burberry product images on an Azure `NC40ads_H100_v5` VM extract brand, item description and size-specific price from e-commerce screenshots where base models fail? Full guide: [docs/EXPLANATION.md](docs/EXPLANATION.md).
2. How do separate supervised fine-tuning runs on `microsoft/Phi-4-multimodal-instruct` audio (`speech` LoRA on CoVoST-2) and vision (`vision` LoRA plus `image_embed` on PMC-VQA) encoders perform on one H100 NVL GPU? See [SFT-Phi-4-mm/](SFT-Phi-4-mm/).
3. How does Unsloth 4-bit LoRA with capped image resolution control VRAM when fine-tuning `unsloth/Qwen2-VL-7B-Instruct` on `HuggingFaceM4/DocumentVQA` for 200 steps? See [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/).
4. How do Hugging Face Transformers (FP16 vs BitsAndBytes INT4), vLLM and ONNX Runtime compare for `Phi-3-vision-128k-instruct` edge inference, and which VLM scores highest in a 13-field US passport OCR comparison? See [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/).

The answers are under [Results](#results). To check out the hub, run the 14 offline tests documented in [docs/TESTING.md](docs/TESTING.md), or reproduce a chapter workflow on an Azure GPU VM, follow the [Steps](#steps). The original Phi-3.5-Vision walkthrough with all training and inference code lives in [docs/EXPLANATION.md](docs/EXPLANATION.md).

<img src="images/4.png" width="900" alt="nvidia-smi output in a Jupyter cell captured on 1 June 2024 at 09:15:01: one NVIDIA H100 NVL idle at 7 MiB out of 95,830 MiB, 0% GPU utilization, 60 W of 400 W, 29 C, no running processes, Driver 535.54.03 and CUDA 12.2.">

What the figure shows: `nvidia-smi` output on the Azure `NC40ads_H100_v5` VM that [docs/EXPLANATION.md](docs/EXPLANATION.md) uses for the Phi-3.5-Vision fine-tuning, taken on 1 June 2024 with the GPU idle: one NVIDIA H100 NVL with 7 MiB of 95,830 MiB in use and no running processes (driver 535.54.03, CUDA 12.2). Author's screenshot from [docs/EXPLANATION.md](docs/EXPLANATION.md).

Four things to know before you start:

- **Dates and status as of recording:** the four studies span June 2024 to January 2026 (`Phi-3-Vision` edge run 24–28 June 2024; `Phi-3.5-Vision` SFT screenshots dated 1 June 2024 and 12 January 2025; Unsloth `Qwen2-VL-7B` SFT 5 December 2024; `Phi-4-multimodal` SFT 31 March 2025; multi-VLM passport OCR update January 2026). Notes about vLLM `v0.5.0.post1` Phi-3-V preview support, vLLM FP8 being under development, `nvidia-ammo` deprecation in favor of `nvidia-modelopt`, and ONNX Runtime needing CUDA 11 reflect status as of June 2024.
- **Book paths and unchanged chapter folders:** `README.MD` (uppercase `.MD`), `README-CN.md` and the three merged subfolders keep their exact filenames, and their contents apart from the corrections noted above, so links from *Edge-Side AI* (`§7.1.1`, `§7.1.2`) remain valid.
- **Offline checks vs GPU runs:** the 14 `unittest` checks in `tests/test_offline.py` need only Python 3.10+ standard library. Training or serving models requires an Azure GPU VM (such as [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) or an A100 80 GB VM) and Hugging Face downloads.
- **Recorded limits:** the Phi-4-multimodal chapter excerpts do not print pre-SFT BLEU or before/after PMC-VQA accuracy values; the Phi-3.5-Vision and Unsloth chapters embed training code in Markdown rather than standalone `.py` files.

## Results

Four results, in the order of the work:

1. [Phi-3.5-Vision fine-tuning on Burberry data learns product extraction on Azure NC40ads_H100_v5](#result-1-phi-35-vision-fine-tuning-on-burberry-data-learns-product-extraction-on-azure-nc40ads_h100_v5): full fine-tuning of `microsoft/Phi-3.5-vision-instruct` on one 94GB NVIDIA H100 NVL (0.9 train split, max length 512, gradient accumulation 64, evaluation every 150 steps) enabled cross-brand e-commerce inference on a Nike listing, returning `$115.00` for size `6.5` and model code `DD1503-101`, where both base models failed.
2. [Phi-4-multimodal audio and vision SFT train separate modality adapters on one H100](#result-2-phi-4-multimodal-audio-and-vision-sft-train-separate-modality-adapters-on-one-h100): audio SFT on 50000 CoVoST-2 samples (200 eval samples) ran 1170 steps in 4835.1682 s (31.023 samples/s) to a train loss of 0.44810804087891537 and post-SFT BLEU 5.03 in the logged `en_zh-CN` run (a separate `en_sl` run gained English-to-Slovenian speech translation); vision SFT on 8000 PMC-VQA samples (500 eval samples, max length 8192) logged step losses from 0.0669 to 0.144 between epochs 1.56 and 1.7.
3. [Unsloth 4-bit LoRA fine-tunes Qwen2-VL-7B-Instruct on DocumentVQA under constrained memory](#result-3-unsloth-4-bit-lora-fine-tunes-qwen2-vl-7b-instruct-on-documentvqa-under-constrained-memory): capping input images at 768 pixels (avoiding ~2000 image tokens from 2667x1786 images vs ~235 tokens at 200x300) and applying 4-bit LoRA (`r = 16`, `max_seq_length = 1024`) trained on 1000 DocumentVQA examples for 200 steps and produced `outputs/checkpoint-200/`, tested on the first of 10 loaded validation documents.
4. [Edge inference trades latency against VRAM, and Qwen2-VL-7B FP16 leads 13-field passport OCR at 100%](#result-4-edge-inference-trades-latency-against-vram-and-qwen2-vl-7b-fp16-leads-13-field-passport-ocr-at-100): on June 2024 Phi-3-Vision US passport OCR, vLLM FP16 on H100 ran in 2.96 s (~22 GB VRAM) vs 8.5 s for Hugging Face FP16 and ~4 s (~11 GB) for ONNX (lower accuracy), while A100 INT4 cut VRAM from ~12 GB to 6 GB (17 s vs 13 s); in the January 2026 A100 80GB 5-model comparison, only `Qwen2-VL-7B` FP16 reached 13/13 (100%, 32.94 s, 15.49 GB), while `Qwen2-VL-7B-AWQ` (1.27 s, 6.49 GB), `Qwen2-VL-2B` (6.36 s), `Phi-4-multimodal` (11.34 s) and `Phi-3-Vision` (~8 s) all scored 11/13 (85%).

Where they come from: Result 1 comes from the Azure `NC40ads_H100_v5` run archived in [docs/EXPLANATION.md](docs/EXPLANATION.md) and its screenshots under `images/`, dated 1 June 2024 and 12 January 2025. Result 2 comes from the `NC40ads_H100_v5` training logs and screenshots in [SFT-Phi-4-mm/](SFT-Phi-4-mm/); its `nvidia-smi` screenshot is dated 31 March 2025. Result 3 comes from the 5 December 2024 Unsloth run in [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/). Result 4 comes from the 24–28 June 2024 notebook ([Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb](Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb)), [Phi3-vision-Inference-on-Edge/1phi3v.py](Phi3-vision-Inference-on-Edge/1phi3v.py) and the January 2026 A100 80 GB passport OCR benchmark scripts in [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/). Offline parity checks are documented in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Phi-3.5-Vision fine-tuning on Burberry data learns product extraction on Azure NC40ads_H100_v5

In the run archived in [docs/EXPLANATION.md](docs/EXPLANATION.md) (its screenshots are dated 1 June 2024 and 12 January 2025), both `Phi-3-v` and `Phi-3.5-v` base models failed the prompt `"1.what is the price in 6.5? 2.What is the good?"` before fine-tuning (`images/7.png`, `images/8.png`). Full fine-tuning of `microsoft/Phi-3.5-vision-instruct` on `DBQ/Burberry.Product.prices.United.States` ran for 1 epoch on one Azure `NC40ads_H100_v5` VM (NVIDIA H100 NVL 94GB):

| Item | Setting or observed value | Source |
|---|---|---|
| Dataset split & tokenization | `0.9` train / `0.1` validation, `max_length = 512`, `batch_size = 1`, `accumulation_steps = 64`, `lr = 5e-5`, `eval_interval = 150` | [docs/EXPLANATION.md](docs/EXPLANATION.md) |
| Training run summary (1 epoch) | `2,732` steps, GPU idle at `7 MiB / 95,830 MiB` at 09:15 on 1 June 2024, Validation Loss `0.11846`, Average Training Loss `0.63825`, final Batch Loss `0.1208`; this W&B summary belongs to run `celestial-sea-5` of project `davidwei-phi3-v` (log folder dated 1 June 2024), while the training code logs to project `davidwei-phi35-v`, whose model artifact `davidwei-phi35-v:v1` (8.3 GB) was created on 12 January 2025 | `images/4.png`, `images/6.png`, `images/9.png`, `images/12.png`, `images/10.png` |
| Saved artifact | `/root/phi35v-saved_models/best_model` plus 3 processor files copied from `microsoft/Phi-3-vision-128k-instruct` | [docs/EXPLANATION.md](docs/EXPLANATION.md) |

<img src="images/6.png" width="900" alt="Weights and Biases run history and run summary printed at the end of run celestial-sea-5 in project davidwei-phi3-v: Step 2732, Epoch 0, Batch Loss 0.1208, Average Training Loss 0.63825, Average Training Price Error 2377.34226, Validation Loss 0.11846 and Validation Price Error Average 403.80263; logs in ./wandb/run-20240601_103239-c1x5amoy/logs.">

What the figure shows: the Weights & Biases run summary at Step 2,732 (Epoch 0), recording Validation Loss `0.11846` and Average Training Loss `0.63825`; the run, `celestial-sea-5`, logged to project `davidwei-phi3-v`, and its log folder is dated 1 June 2024. Author's screenshot from [docs/EXPLANATION.md](docs/EXPLANATION.md).

<img src="images/9.png" width="900" alt="Weights and Biases home page of user davidsajare listing the projects davidwei-phi35-v (starred), davidwei-phi35-v-test, davidwei-phi3-v-test, davidwei-phi3-v and model-registry, under a notice that the 100 GB of free storage is exceeded.">

What the figure shows: the Weights & Biases home page with the author's projects, including `davidwei-phi35-v` and `davidwei-phi3-v`; it shows no loss curves. Author's screenshot from [docs/EXPLANATION.md](docs/EXPLANATION.md).

On an out-of-domain Nike e-commerce listing (`images/7.jpg`, prompt `1.what is the price in 6.5? 2.What is the good?`), the fine-tuned model output:

```text
Predicted Text: 1. The price for size 6.5 is $115.00. 2. The good is Nike Dunk Low DD1503-101 Women's White Black Leather Sneaker Shoes Size 9 PRO43.
```

Scope limits: when given only a plain shoe photo without e-commerce listing text, the model identifies brand and visual features but not price; `Validation Price Error (Average)` was still `403.80263` in the final W&B run summary (`images/6.png`) because `extract_price_from_predictions` parses only the last whitespace-delimited token as a float.

### Result 2: Phi-4-multimodal audio and vision SFT train separate modality adapters on one H100

On 31 March 2025 (the date of the `nvidia-smi` screenshot taken during SFT), [SFT-Phi-4-mm/](SFT-Phi-4-mm/) fine-tuned `microsoft/Phi-4-multimodal-instruct` on Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94GB, `torch==2.6.0`, `transformers==4.48.2`, `flash_attn==2.7.4.post1`, `peft==0.13.2`) in two separate scripts:

| Modality run | Dataset & split | Adapter & training settings | Recorded training metrics | Post-SFT output |
|---|---|---|---|---|
| Audio encoder (`3.py`) | `facebook/covost2` over Mozilla Common Voice Corpus 4 (`en_zh-CN`, `en_id`, `en_sl`), `50000` train / `200` eval | `speech` LoRA, `batch_size = 128`, `batch_size_per_gpu = 32`, `3` epochs, `lr = 4.0e-5` | `1170` steps in `4835.1682` s (`1:20:35`), `31.023` samples/s, `0.242` steps/s, `train_loss = 0.44810804087891537` | `BLEU = 5.03` (`5.033743737529671`, `hyp_len = 218`, `ref_len = 239`) in the logged run, which reloads its model from `english2chinese` (`en_zh-CN`); the `en_sl` run translates English speech to Slovenian; 3-tab Gradio UI |
| Vision encoder (`10.py`) | `xmcmic/PMC-VQA`, `8000` train / `500` eval, `max_length = 8192`, `dynamic_hd = 36` | `vision` LoRA + `image_embed` unfrozen (`audio_embed` and `speech` LoRA deleted), `batch_size = 16`, `batch_size_per_gpu = 1`, `3` epochs | Step loss `0.0669` to `0.144` logged between epochs `1.56` and `1.7` | Verified via Gradio image-choice tab (`SFT-Phi-4-mm/images/4.png`) |

Excerpt from the recorded audio SFT log in [SFT-Phi-4-mm/](SFT-Phi-4-mm/):

```text
{'train_runtime': 4835.1682, 'train_samples_per_second': 31.023, 'train_steps_per_second': 0.242, 'train_loss': 0.44810804087891537, 'epoch': 2.99}
100%|...| 1170/1170 [1:20:35<00:00,  4.13s/it]
BLEU = 5.03 7.3/5.6/5.6/4.2 (BP = 0.908 ratio = 0.912 hyp_len = 218 ref_len = 239)
BLEU Score after finetuning: 5.033743737529671
```

<img src="SFT-Phi-4-mm/images/3.png" width="900" alt="Terminal nvidia-smi output captured on 31 March 2025 at 09:18:36 in ~/phi4-mm/output on host h100vm during Phi-4-multimodal SFT: NVIDIA H100 NVL using 59,990 MiB out of 95,830 MiB (python process 59,882 MiB) at 77% GPU utilization, 337 W of 400 W, 75 C, Driver 560.35.05 and CUDA 12.6.">

What the figure shows: GPU use during Phi-4-multimodal SFT on 31 March 2025 on the H100 NVL (`59,990 MiB / 95,830 MiB` VRAM, 77% GPU utilization, 337 W). Author's screenshot from [SFT-Phi-4-mm/](SFT-Phi-4-mm/).

Scope limits: the chapter log excerpts do not include the pre-SFT BLEU score or the before/after PMC-VQA accuracy numbers; both scripts are documented inline in `SFT-Phi-4-mm/readme.md` rather than committed as standalone `.py` files.

### Result 3: Unsloth 4-bit LoRA fine-tunes Qwen2-VL-7B-Instruct on DocumentVQA under constrained memory

In the 5 December 2024 run ([Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/)), Unsloth (its version and the PyTorch build were not recorded) fine-tuned `unsloth/Qwen2-VL-7B-Instruct` on `HuggingFaceM4/DocumentVQA` (`train[:1000]`) to address VLM sequence-length VRAM growth:

| Factor or result | Value recorded | Source |
|---|---|---|
| Vision encoder vs image tokens | Vision encoder adds ~`670` million parameters (`7.62` B to `8.29` B), while image tokens grow from ~`235` (`200x300` px) to ~`2000` (`2667x1786` px); capping longest side at `768` px fits 12 GB GPUs | [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) |
| Unsloth 4-bit LoRA setup | `load_in_4bit = True`, `use_gradient_checkpointing = "unsloth"`, LoRA `r = 16`, `lora_alpha = 16` on vision, language, attention and MLP layers, `per_device_train_batch_size = 8`, `gradient_accumulation_steps = 16`, `max_steps = 200`, `max_seq_length = 1024`, `optim = "paged_adamw_8bit"` | [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) |
| Observed 200-step training & VRAM | `200` steps (about `25.6` epochs: `200 × 8 × 16` = `25,600` samples over `1,000` examples, [Use-Unsloth-to-fine-tune-VLM/readme.md](Use-Unsloth-to-fine-tune-VLM/readme.md); trainable parameters and run time not recorded), Training Loss fell from `2.369200` (step 25) to `0.696900` (step 200), GPU VRAM `76,759 MiB / 95,830 MiB` at `100%` utilization; checkpoint `outputs/checkpoint-200/` loaded onto `Qwen/Qwen2-VL-7B-Instruct` for `validation[:10]` | `Use-Unsloth-to-fine-tune-VLM/images/4.png`, `Use-Unsloth-to-fine-tune-VLM/images/5.png` |

<img src="Use-Unsloth-to-fine-tune-VLM/images/4.png" width="900" alt="Terminal nvidia-smi output captured on 5 December 2024 at 06:15:52 on host h100vm during Unsloth training: NVIDIA H100 NVL using 76,759 MiB out of 95,830 MiB (qianwenvl python process 76,630 MiB) at 100% GPU utilization, 394 W of 400 W, 68 C, Driver 560.35.03 and CUDA 12.6.">

What the figure shows: `nvidia-smi` during the 5 December 2024 Unsloth run, with the training process holding `76,759 MiB` of `95,830 MiB` at 100% GPU utilization. Author's screenshot from [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/).

<img src="Use-Unsloth-to-fine-tune-VLM/images/5.png" width="900" alt="Training loss table logged every 25 steps: 2.369200 at step 25, 1.032500 at 50, 0.961100 at 75, 0.892700 at 100, 0.870000 at 125, 0.785000 at 150, 0.743600 at 175 and 0.696900 at step 200.">

What the figure shows: the training loss of the 200-step Unsloth run, logged every 25 steps, falling from `2.369200` at step 25 to `0.696900` at step 200. Author's screenshot from [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/).

Scope limits: the free edition of Unsloth supports single-GPU training only; quantitative validation accuracy across all 10 test samples is not tabulated in the chapter (only sample 0 `"What is name of university?"` is shown).

### Result 4: Edge inference trades latency against VRAM, and Qwen2-VL-7B FP16 leads 13-field passport OCR at 100%

[Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) records two sets of experiments: June 2024 runtime comparisons for `microsoft/Phi-3-vision-128k-instruct` (US passport OCR `usa-passport.jpg`, Chinese ID card `1.png`, and traffic image `car.jpg` at `4.555504083633423` s) and a January 2026 5-model benchmark on NVIDIA A100 80 GB across 13 passport fields (3 deterministic runs per model with `do_sample=False` / `temperature=0`, ground truth Surname `GUPTA`, Given Names `RAHUL RAM`).

June 2024 `Phi-3-vision-128k-instruct` runtime comparison (US passport OCR):

| Runtime & precision | Hardware | Latency | GPU VRAM | Observed quality |
|---|---|---:|---:|---|
| Hugging Face Transformers, BitsAndBytes INT4 | Azure NC A100 | ~17 s | 6 GB | Same English OCR accuracy as FP16, slower |
| Hugging Face Transformers, FP16 | Azure NC A100 | ~13 s | ~12 GB | Accurate English OCR; Chinese ID names/addresses inaccurate |
| Hugging Face Transformers, FP16 | NVIDIA H100 NVL | 8.5 s | ~1/3 of vLLM | Accurate; avoids vLLM KV-cache pre-allocation |
| vLLM `v0.5.0.post1`, FP16 (built from source) | NVIDIA H100 NVL | 2.96 s | ~22 GB (weights `7.7732 GB`) | Fastest on H100; pre-allocated KV cache raises VRAM |
| ONNX Runtime GenAI (`1phi3v.py -m cuda-fp16`) | NVIDIA H100 NVL | ~4 s | ~11 GB | Incomplete OCR fields; lower accuracy than HF and vLLM |

January 2026 5-model US passport OCR benchmark on NVIDIA A100 80 GB (13 fields, 3 deterministic runs each):

| Model | Params | Quantization | VRAM | Latency | Accuracy | Surname output |
|---|---|---|---:|---:|---:|---|
| `Qwen2-VL-7B` FP16 | 7B | None | 15.49 GB | 32.94 s | 13/13 (100%) | `GUPTA` (only 100%) |
| `Qwen2-VL-7B-AWQ` (vLLM) | 7B | 4-bit | 6.49 GB (58% less) | 1.27 s (26x faster) | 11/13 (85%) | `USAGUPTA` (MRZ prefix merged) |
| `Qwen2-VL-2B` | 2B | None | ~5 GB | 6.36 s | 11/13 (85%) | `RAM` (name confusion) |
| `Phi-4-multimodal` | 5.6B | None | ~12 GB | 11.34 s | 11/13 (85%) | `USAGUPTA` (MRZ parse error) |
| `Phi-3-Vision` | 4.2B | None | ~8 GB | ~8 s | 11/13 (85%) | `GUPTA` (format issue) |

Scope limits: the January 2026 benchmark evaluates one US passport image (`images/usa-passport.jpg`); all 3 runs per model returned identical outputs, confirming systematic MRZ prefix errors (`P<USAGUPTA...`) rather than sampling noise.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine, CPU only | under 1 second: 14 tests in 0.195 s on 8 December 2026 | no Azure charge |
| Phi-3.5-Vision: Burberry data preparation (step 2) | Azure `NC40ads_H100_v5`, 1 × NVIDIA H100 NVL 94 GB | not recorded | 6.98 USD per hour (East US) |
| Phi-3.5-Vision: full fine-tuning, 1 epoch (step 2) | the same VM | not recorded | 6.98 USD per hour (East US) |
| Phi-3.5-Vision: inference test on the Nike listing (step 2) | the same VM | not recorded | 6.98 USD per hour (East US) |
| Phi-4-multimodal audio SFT, logged `en_zh-CN` run, 1,170 steps over 3 epochs (step 3) | Azure `NC40ads_H100_v5`, 1 × NVIDIA H100 NVL 94 GB | 1 h 20 min 35 s (`train_runtime` 4835.1682 s) | 9.37 USD (East US) |
| Phi-4-multimodal audio: BLEU evaluation after SFT, 7 batches (step 3) | the same VM | 22 s | 0.04 USD (East US) |
| Phi-4-multimodal vision SFT, 3 epochs (step 3) | the same VM | not recorded | 6.98 USD per hour (East US) |
| Unsloth `Qwen2-VL-7B` 4-bit LoRA, 200 steps, and its inference test (step 4) | 1 × NVIDIA H100 NVL (95,830 MiB), host `h100vm` | not recorded | VM size not recorded, so no list price |
| `Phi-3-vision-128k-instruct` with Hugging Face INT4 and FP16, one passport image each (June 2024) | Azure NC A100 VM, 1 × NVIDIA A100 80GB PCIe | about 17 s (INT4) and about 13 s (FP16) per image | VM size not recorded, so no list price |
| `Phi-3-vision-128k-instruct` with Hugging Face FP16, vLLM and ONNX Runtime GenAI, one passport image each (June 2024) | Azure `NC40ads_H100_v5`, 1 × NVIDIA H100 NVL 94 GB | 8.5 s, 2.96 s and about 4 s per image | 0.01 to 0.02 USD per image (East US) |
| Five-model passport OCR benchmark, 3 passes per model (January 2026, step 5) | NVIDIA A100 80 GB | 1.27 s to 32.94 s per pass | VM size not recorded, so no list price |

Where these come from: the offline-test time was measured on 8 December 2026 with `python -m unittest discover -s tests`. The Phi-4-multimodal audio times are the `train_runtime` line and the `running eval` progress bar of the training log in [SFT-Phi-4-mm/](SFT-Phi-4-mm/); that log reloads its model from `english2chinese`, the output folder of the `en_zh-CN` command. The per-image inference times are the chapter text in [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) and the outputs saved in [Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb](Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb). The VM size `NC40ads_H100_v5` is the one named in the Azure tables of [docs/EXPLANATION.md](docs/EXPLANATION.md), [SFT-Phi-4-mm/](SFT-Phi-4-mm/) and [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/); the Unsloth chapter names no VM, and its GPU and host come from [Use-Unsloth-to-fine-tune-VLM/images/4.png](Use-Unsloth-to-fine-tune-VLM/images/4.png). No log or screenshot in this folder times the Burberry fine-tuning or the Unsloth run, so the ~25 min and 1 h 11 min 02 s in the Steps table are not used here. Prices are Azure Retail Prices API list prices (Linux pay-as-you-go, read 8 December 2026): `Standard_NC40ads_H100_v5` costs 6.98 USD per hour in East US, used because the project names no region. The figures leave out model and dataset downloads, model loading, idle VM time, storage, network, Weights & Biases, and the chat-playground deployments of the base-model check (`images/7.png`, `images/8.png`), whose type and price are not recorded; no Azure OpenAI tokens are used.

## Steps

Check out this hub to run the 14 offline tests immediately, then enter the chapter that matches your training or edge inference workload.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-checkout this hub and run the 14 offline tests | `git sparse-checkout set Multimodal-Models/Phi3-vision-Fine-tuning` then `python -m unittest discover -s tests -v` | seconds |
| 2 | Azure H100 VM (optional) | run Phi-3.5-Vision Burberry fine-tuning and copy processor files | run data prep, training and `wget` commands from [docs/EXPLANATION.md](docs/EXPLANATION.md) | ~25 min (1 epoch) |
| 3 | Azure H100 VM (optional) | run Phi-4-multimodal audio or vision SFT | `python 3.py --common_voice_dir ./ --lang en_sl` or `python 10.py --num_train_epochs 3 --output_dir "./sft-vqa"` | 1 h 20 min 35 s (audio, logged `en_zh-CN` run); not recorded (vision) |
| 4 | single-GPU Linux VM (optional) | run Unsloth 4-bit LoRA VLM fine-tuning | run training cells from [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) | 1 h 11 min 02 s (200 steps on H100) |
| 5 | Azure A100 or H100 VM (optional) | run passport OCR comparison scripts or ONNX edge inference | `python scripts/test_qwen2vl_7b.py images/usa-passport.jpg` or `python3 1phi3v.py -m cuda-fp16` | 1.27 s to 32.94 s per pass |

The times of steps 3 (audio) and 5 come from logged runs; the times of steps 2 and 4 are estimates for a first run, not measurements.

Prerequisites:

- **Offline tests (Step 1).** Git and Python 3.10+ standard library only. No GPU, Azure account, network call, or model download is required.
- **GPU hardware (Steps 2–5).** Steps 2 and 3 ran on Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) (NVIDIA H100 NVL 94 GB); Step 4's recorded run used 76,759 MiB of 95,830 MiB on one H100 NVL (free Unsloth is single-GPU only); Step 5 scripts target 8 GB+ (`Qwen2-VL-2B`), 16 GB+ (`Phi-4-multimodal`), or A100 80 GB / H100 GPUs.
- **Python packages and accounts.** Step 2 uses `torch`, `transformers`, `datasets`, `torchvision`, `pandas`, `Pillow`, `wandb` (`davidwei-phi35-v`). Step 3 pins `flash_attn==2.7.4.post1`, `torch==2.6.0`, `transformers==4.48.2`, `accelerate==1.3.0`, `soundfile==0.13.1`, `pillow==11.1.0`, `scipy==1.15.2`, `torchvision==0.21.0`, `backoff==2.2.1`, `peft==0.13.2` plus local Common Voice Corpus 4 audio for CoVoST-2. Step 4 uses `unsloth`, `trl`, `datasets`, `peft`. Step 5 uses `Phi3-vision-Inference-on-Edge/requirements.txt` (`transformers`, `torch`, `accelerate`, `qwen-vl-utils`, `pillow`, `vllm`, `onnxruntime_genai`).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Phi3-vision-Fine-tuning
cd Multimodal-Models/Phi3-vision-Fine-tuning

python -m unittest discover -s tests -v
```

The last command needs no GPU or network access and ends with:

```text
Ran 14 tests in <n>s

OK
```

### 2. Run a chapter training or inference workflow

Run the commands recorded in [docs/EXPLANATION.md](docs/EXPLANATION.md) or the chapter folders on your GPU VM:

```bash
# Phi-3.5-Vision post-training processor files (after saving /root/phi35v-saved_models/best_model)
cd /root/phi35v-saved_models/best_model
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/preprocessor_config.json
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/processing_phi3_v.py
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/image_processing_phi3_v.py

# Phi-4-multimodal audio & vision SFT (after saving 3.py / 10.py from SFT-Phi-4-mm/)
python 3.py --common_voice_dir ./ --lang en_zh-CN --output_dir ./english2chinese
python 3.py --common_voice_dir ./ --lang en_sl
python 10.py --num_train_epochs 3 --output_dir "./sft-vqa"

# Passport OCR multi-VLM scripts (inside Phi3-vision-Inference-on-Edge/)
python scripts/test_qwen2vl_7b.py images/usa-passport.jpg
python scripts/test_qwen2vl_7b_awq.py images/usa-passport.jpg
python scripts/test_qwen2vl_2b.py images/usa-passport.jpg
python scripts/test_phi4mm.py images/usa-passport.jpg

# ONNX Runtime GenAI edge inference (inside Phi3-vision-Inference-on-Edge/)
python3 1phi3v.py -m cuda-fp16
```

Each passport OCR script ([test_qwen2vl_7b.py](Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py), [test_qwen2vl_7b_awq.py](Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b_awq.py), [test_qwen2vl_2b.py](Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_2b.py), [test_phi4mm.py](Phi3-vision-Inference-on-Edge/scripts/test_phi4mm.py)) prints 3 deterministic passes and summary statistics, while [1phi3v.py](Phi3-vision-Inference-on-Edge/1phi3v.py) prompts interactively for an image path and prompt:

```text
Loading model...
Image Path (leave empty if no image): /root/usa-passport.jpg
Loading image...
Prompt: ...
Processing image and prompt...
Generating response...
Inference Time: <n> seconds
```

### If a step stops

| You see | Do |
|---|---|
| `Error loading model or processor:` when loading `/root/phi35v-saved_models/best_model` | download `preprocessor_config.json`, `processing_phi3_v.py` and `image_processing_phi3_v.py` from `microsoft/Phi-3-vision-128k-instruct` into the saved checkpoint directory |
| `Failed to download <image_url>:` during Burberry data prep | expected for unavailable source URLs; the preparation script drops failed rows and continues building `burberry_dataset.csv` |
| `AssertionError: Batch size must be divisible by the number of GPUs` in `SFT-Phi-4-mm` | set `--batch_size` to a multiple of `num_gpus * --batch_size_per_gpu` |
| `facebook/covost2` fails to find audio clips | download and extract Mozilla Common Voice Corpus 4 locally and pass its path with `--common_voice_dir` |
| Unsloth training OOM or multi-GPU request fails | cap `max_size_img` at `768`, keep `remove_unused_columns = False`, `dataset_text_field = ""`, `dataset_kwargs = {"skip_prepare_dataset": True}` and `UnslothVisionDataCollator`; free Unsloth supports 1 GPU only |
| `FileNotFoundError: Image file not found:` in `1phi3v.py` | pass an existing local image path at the `Image Path` prompt (for example `images/usa-passport.jpg`) |
| `UserWarning: nvidia-ammo package is now deprecated and renamed as nvidia-modelopt` | expected on the June 2024 vLLM FP8 quantizer path; migrate to `nvidia-modelopt` |
| Passport OCR returns `USAGUPTA` instead of `GUPTA` on AWQ or `Phi-4-multimodal` | switch to `Qwen2-VL-7B` FP16 (100% accuracy) or apply `fix_mrz_country_code` from [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) |
| Model identifies shoe brand but cannot predict price | supply the e-commerce listing screenshot containing price context rather than an isolated product photo |

