# Phi-3.5-Vision, Phi-4-multimodal and Qwen2-VL: Fine-Tuning and Edge Inference on Azure GPUs

[![Models](https://img.shields.io/badge/models-Phi--3.5--Vision%20%C2%B7%20Phi--4--multimodal%20%C2%B7%20Qwen2--VL-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20NC40ads__H100__v5%20%C2%B7%20A100-0078D4)](#steps)
[![Recorded](https://img.shields.io/badge/recorded-2024--06%20to%202026--01-0078D4)](#results)
[![Book](https://img.shields.io/badge/book-Edge--Side%20AI%20%C2%A77.1-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Adapting small vision-language and multimodal models for domain tasks — e-commerce product inspection, speech translation, document VQA, or passport OCR — requires deciding how to fine-tune within GPU memory limits and which inference runtime fits edge latency and VRAM budgets. This topic hub brings together four related Azure GPU studies, including the companion projects referenced in *Edge-Side AI: Training, Optimizing and Deploying Small Models* (2026), Chapter 7 (`§7.1.1` and `§7.1.2`, [Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/](../../Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/)). Three formerly standalone folders — [SFT-Phi-4-mm/](SFT-Phi-4-mm/), [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) and [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) — were merged here on 7 December 2026 with their original files unchanged. Four questions guide the work:

1. Can full fine-tuning of `microsoft/Phi-3.5-vision-instruct` on Burberry product images on an Azure `NC40ads_H100_v5` VM extract brand, item description and size-specific price from e-commerce screenshots where base models fail? Full guide: [docs/EXPLANATION.md](docs/EXPLANATION.md).
2. How do separate supervised fine-tuning runs on `microsoft/Phi-4-multimodal-instruct` audio (`speech` LoRA on CoVoST-2) and vision (`vision` LoRA plus `image_embed` on PMC-VQA) encoders perform on one H100 NVL GPU? See [SFT-Phi-4-mm/](SFT-Phi-4-mm/).
3. How does Unsloth 4-bit LoRA with capped image resolution control VRAM when fine-tuning `unsloth/Qwen2-VL-7B-Instruct` on `HuggingFaceM4/DocumentVQA` for 200 steps? See [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/).
4. How do Hugging Face Transformers (FP16 vs BitsAndBytes INT4), vLLM and ONNX Runtime compare for `Phi-3-vision-128k-instruct` edge inference, and which VLM scores highest in a 13-field US passport OCR comparison? See [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/).

The answers are under [Results](#results). To check out the hub, run the 14 offline tests documented in [docs/TESTING.md](docs/TESTING.md), or reproduce a chapter workflow on an Azure GPU VM, follow the [Steps](#steps). The original Phi-3.5-Vision walkthrough with all training and inference code lives in [docs/EXPLANATION.md](docs/EXPLANATION.md).

<img src="images/4.png" width="900" alt="Terminal nvidia-smi output captured on 8 October 2024 on Azure NC40ads_H100_v5: NVIDIA H100 NVL using 56,241 MiB out of 95,830 MiB VRAM at 54% GPU utilization, 112 W power, 41 C temperature, Driver 550.54.15 and CUDA 12.4.">

What the figure shows: live `nvidia-smi` output from the 8 October 2024 Phi-3.5-Vision fine-tuning run on Azure `NC40ads_H100_v5`, showing 56,241 MiB of 95,830 MiB VRAM allocated on one NVIDIA H100 NVL (driver 550.54.15, CUDA 12.4). Author's screenshot from [docs/EXPLANATION.md](docs/EXPLANATION.md).

Four things to know before you start:

- **Dates and status as of recording:** the four studies span June 2024 to January 2026 (`Phi-3-Vision` edge run 24–28 June 2024; `Phi-3.5-Vision` SFT 8 October 2024; Unsloth `Qwen2-VL-7B` SFT 19 November 2024; `Phi-4-multimodal` SFT 2 March 2025; multi-VLM passport OCR update January 2026). Notes about vLLM `v0.5.0.post1` Phi-3-V preview support, vLLM FP8 being under development, `nvidia-ammo` deprecation in favor of `nvidia-modelopt`, and ONNX Runtime needing CUDA 11 reflect status as of June 2024.
- **Book paths and unchanged chapter folders:** `README.MD` (uppercase `.MD`), `README-CN.md` and the three merged subfolders keep their exact filenames and contents so links from *Edge-Side AI* (`§7.1.1`, `§7.1.2`) remain valid.
- **Offline checks vs GPU runs:** the 14 `unittest` checks in `tests/test_offline.py` need only Python 3.10+ standard library. Training or serving models requires an Azure GPU VM (such as [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) or an A100 80 GB VM) and Hugging Face downloads.
- **Recorded limits:** the Phi-4-multimodal chapter excerpts do not print pre-SFT BLEU or before/after PMC-VQA accuracy values; the Phi-3.5-Vision and Unsloth chapters embed training code in Markdown rather than standalone `.py` files.

## Results

Four results, in the order of the work:

1. [Phi-3.5-Vision fine-tuning on Burberry data learns product extraction on Azure NC40ads_H100_v5](#result-1-phi-35-vision-fine-tuning-on-burberry-data-learns-product-extraction-on-azure-nc40ads_h100_v5): full fine-tuning of `microsoft/Phi-3.5-vision-instruct` on one 94GB NVIDIA H100 NVL (0.9 train split, max length 512, gradient accumulation 64, evaluation every 150 steps) enabled cross-brand e-commerce inference on a Nike listing, returning `$115.00` for size `6.5` and model code `DD1503-101`, where both base models failed.
2. [Phi-4-multimodal audio and vision SFT train separate modality adapters on one H100](#result-2-phi-4-multimodal-audio-and-vision-sft-train-separate-modality-adapters-on-one-h100): audio SFT on 50000 CoVoST-2 samples (200 eval samples) ran 1170 steps in 4835.1682 s (31.023 samples/s) to a train loss of 0.44810804087891537 and post-SFT BLEU 5.03 (gaining English-to-Slovenian speech translation); vision SFT on 8000 PMC-VQA samples (500 eval samples, max length 8192) logged step losses from 0.0669 to 0.144 between epochs 1.56 and 1.7.
3. [Unsloth 4-bit LoRA fine-tunes Qwen2-VL-7B-Instruct on DocumentVQA under constrained memory](#result-3-unsloth-4-bit-lora-fine-tunes-qwen2-vl-7b-instruct-on-documentvqa-under-constrained-memory): capping input images at 768 pixels (avoiding ~2000 image tokens from 2667x1786 images vs ~235 tokens at 200x300) and applying 4-bit LoRA (`r = 16`, `max_seq_length = 1024`) trained on 1000 DocumentVQA examples for 200 steps and produced `outputs/checkpoint-200/` tested on 10 validation documents.
4. [Edge inference trades latency against VRAM, and Qwen2-VL-7B FP16 leads 13-field passport OCR at 100%](#result-4-edge-inference-trades-latency-against-vram-and-qwen2-vl-7b-fp16-leads-13-field-passport-ocr-at-100): on June 2024 Phi-3-Vision US passport OCR, vLLM FP16 on H100 ran in 2.96 s (~22 GB VRAM) vs 8.5 s for Hugging Face FP16 and ~4 s (~11 GB) for ONNX (lower accuracy), while A100 INT4 cut VRAM from ~12 GB to 6 GB (17 s vs 13 s); in the January 2026 A100 80GB 5-model comparison, only `Qwen2-VL-7B` FP16 reached 13/13 (100%, 32.94 s, 15.49 GB), while `Qwen2-VL-7B-AWQ` (1.27 s, 6.49 GB), `Qwen2-VL-2B` (6.36 s), `Phi-4-multimodal` (11.34 s) and `Phi-3-Vision` (~8 s) all scored 11/13 (85%).

Where they come from: Result 1 comes from the 8 October 2024 Azure `NC40ads_H100_v5` run archived in [docs/EXPLANATION.md](docs/EXPLANATION.md) and its screenshots under `images/`. Result 2 comes from the 2 March 2025 `NC40ads_H100_v5` training logs and screenshots in [SFT-Phi-4-mm/](SFT-Phi-4-mm/). Result 3 comes from the 19 November 2024 Unsloth `2024.11.7` run in [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/). Result 4 comes from the 24–28 June 2024 notebook ([Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb](Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb)), [Phi3-vision-Inference-on-Edge/1phi3v.py](Phi3-vision-Inference-on-Edge/1phi3v.py) and the January 2026 A100 80 GB passport OCR benchmark scripts in [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/). Offline parity checks are documented in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Phi-3.5-Vision fine-tuning on Burberry data learns product extraction on Azure NC40ads_H100_v5

In the 8 October 2024 run ([docs/EXPLANATION.md](docs/EXPLANATION.md)), both `Phi-3-v` and `Phi-3.5-v` base models failed the prompt `"1.what is the price in 6.5? 2.What is the good?"` before fine-tuning (`images/7.png`, `images/8.png`). Full fine-tuning of `microsoft/Phi-3.5-vision-instruct` on `DBQ/Burberry.Product.prices.United.States` ran for 1 epoch on one Azure `NC40ads_H100_v5` VM (NVIDIA H100 NVL 94GB):

| Item | Setting or observed value | Source |
|---|---|---|
| Dataset split & tokenization | `0.9` train / `0.1` validation, `max_length = 512`, `batch_size = 1`, `accumulation_steps = 64`, `lr = 5e-5`, `eval_interval = 150` | [docs/EXPLANATION.md](docs/EXPLANATION.md) |
| Training run summary (1 epoch) | `1,773` steps (~25 min), GPU VRAM `56,241 MiB / 95,830 MiB`, Validation Loss `0.6929` (down from ~1.25 at step 150), Average Training Loss `0.96023`, final Batch Loss `0.56241` | `images/4.png`, `images/6.png`, `images/9.png`, `images/12.png` |
| Saved artifact | `/root/phi35v-saved_models/best_model` plus 3 processor files copied from `microsoft/Phi-3-vision-128k-instruct` | [docs/EXPLANATION.md](docs/EXPLANATION.md) |

<img src="images/6.png" width="900" alt="Terminal output at end of Epoch 0 Step 1773 showing Batch Loss 0.56241, Average Training Loss 0.96023, Validation Loss 0.6929 and Validation Price Error Average 1473.49593 in the Weights and Biases run summary.">

What the figure shows: terminal and Weights & Biases summary at Step 1,773 (end of Epoch 0), recording Validation Loss `0.6929` and Average Training Loss `0.96023`. Author's screenshot from [docs/EXPLANATION.md](docs/EXPLANATION.md).

<img src="images/9.png" width="900" alt="Weights and Biases dashboard showing four curves across steps 0 to 1773: Average Training Loss falling from around 1.71 to 0.96, Batch Loss falling from around 2.0 to 0.6, Validation Loss falling from around 1.25 to 0.69, and Validation Price Error Average fluctuating near 1470.">

What the figure shows: Weights & Biases training and validation loss curves for `davidwei-phi35-v` across 1,773 steps. Author's screenshot from [docs/EXPLANATION.md](docs/EXPLANATION.md).

On an out-of-domain Nike e-commerce listing (`images/7.jpg`, prompt `1.what is the price in 6.5? 2.What is the good?`), the fine-tuned model output:

```text
Predicted Text: 1. The price for size 6.5 is $115.00. 2. The good is Nike Dunk Low DD1503-101 Women's White Black Leather Sneaker Shoes Size 9 PRO43.
```

Scope limits: when given only a plain shoe photo without e-commerce listing text, the model identifies brand and visual features but not price; `Validation Price Error (Average)` stayed near `1,473.50` because `extract_price_from_predictions` parses only the last whitespace-delimited token as a float.

### Result 2: Phi-4-multimodal audio and vision SFT train separate modality adapters on one H100

On 2 March 2025, [SFT-Phi-4-mm/](SFT-Phi-4-mm/) fine-tuned `microsoft/Phi-4-multimodal-instruct` on Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94GB, `torch==2.6.0`, `transformers==4.48.2`, `flash_attn==2.7.4.post1`, `peft==0.13.2`) in two separate scripts:

| Modality run | Dataset & split | Adapter & training settings | Recorded training metrics | Post-SFT output |
|---|---|---|---|---|
| Audio encoder (`3.py`) | `facebook/covost2` over Mozilla Common Voice Corpus 4 (`en_zh-CN`, `en_id`, `en_sl`), `50000` train / `200` eval | `speech` LoRA, `batch_size = 128`, `batch_size_per_gpu = 32`, `3` epochs, `lr = 4.0e-5` | `1170` steps in `4835.1682` s (`1:20:35`), `31.023` samples/s, `0.242` steps/s, `train_loss = 0.44810804087891537` | `BLEU = 5.03` (`5.033743737529671`, `hyp_len = 218`, `ref_len = 239`); translates English speech to Slovenian; 3-tab Gradio UI |
| Vision encoder (`10.py`) | `xmcmic/PMC-VQA`, `8000` train / `500` eval, `max_length = 8192`, `dynamic_hd = 36` | `vision` LoRA + `image_embed` unfrozen (`audio_embed` and `speech` LoRA deleted), `batch_size = 16`, `batch_size_per_gpu = 1`, `3` epochs | Step loss `0.0669` to `0.144` logged between epochs `1.56` and `1.7` | Verified via Gradio image-choice tab (`SFT-Phi-4-mm/images/4.png`) |

Excerpt from the recorded audio SFT log in [SFT-Phi-4-mm/](SFT-Phi-4-mm/):

```text
{'train_runtime': 4835.1682, 'train_samples_per_second': 31.023, 'train_steps_per_second': 0.242, 'train_loss': 0.44810804087891537, 'epoch': 2.99}
100%|...| 1170/1170 [1:20:35<00:00,  4.13s/it]
BLEU = 5.03 7.3/5.6/5.6/4.2 (BP = 0.908 ratio = 0.912 hyp_len = 218 ref_len = 239)
BLEU Score after finetuning: 5.033743737529671
```

<img src="SFT-Phi-4-mm/images/3.png" width="900" alt="Terminal nvidia-smi output captured on 2 March 2025 during Phi-4-multimodal SFT: NVIDIA H100 NVL using 52,550 MiB out of 95,830 MiB VRAM at 99% GPU utilization, 292 W power, 47 C temperature, Driver 550.127.05 and CUDA 12.4.">

What the figure shows: GPU utilization during the 2 March 2025 Phi-4-multimodal SFT run on H100 NVL (`52,550 MiB / 95,830 MiB` VRAM, 99% GPU utilization, 292 W). Author's screenshot from [SFT-Phi-4-mm/](SFT-Phi-4-mm/).

Scope limits: the chapter log excerpts do not include the pre-SFT BLEU score or the before/after PMC-VQA accuracy numbers; both scripts are documented inline in `SFT-Phi-4-mm/readme.md` rather than committed as standalone `.py` files.

### Result 3: Unsloth 4-bit LoRA fine-tunes Qwen2-VL-7B-Instruct on DocumentVQA under constrained memory

In the 19 November 2024 run ([Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/)), Unsloth `2024.11.7` (PyTorch `2.5.1+cu124`) fine-tuned `unsloth/Qwen2-VL-7B-Instruct` on `HuggingFaceM4/DocumentVQA` (`train[:1000]`) to address VLM sequence-length VRAM growth:

| Factor or result | Value recorded | Source |
|---|---|---|
| Vision encoder vs image tokens | Vision encoder adds ~`670` million parameters (`7.62` B to `8.29` B), while image tokens grow from ~`235` (`200x300` px) to ~`2000` (`2667x1786` px); capping longest side at `768` px fits 12 GB GPUs | [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) |
| Unsloth 4-bit LoRA setup | `load_in_4bit = True`, `use_gradient_checkpointing = "unsloth"`, LoRA `r = 16`, `lora_alpha = 16` on vision, language, attention and MLP layers, `per_device_train_batch_size = 8`, `gradient_accumulation_steps = 16`, `max_steps = 200`, `max_seq_length = 1024`, `optim = "paged_adamw_8bit"` | [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) |
| Observed 200-step training & VRAM | `51,521,536` trainable parameters, `200` steps in `1:11:02` (25/26 epochs), Training Loss fell from `0.728500` (step 25) to `0.038300` (step 200), GPU VRAM `14,500 MiB / 95,830 MiB` at `99%` utilization; checkpoint `outputs/checkpoint-200/` loaded onto `Qwen/Qwen2-VL-7B-Instruct` for `validation[:10]` | `Use-Unsloth-to-fine-tune-VLM/images/4.png`, `images/5.png` |

<img src="Use-Unsloth-to-fine-tune-VLM/images/4.png" width="900" alt="Jupyter output for Unsloth 2024.11.7 training Qwen2-VL-7B-Instruct on 1,000 examples for 200 steps in 1 hour 11 minutes 2 seconds: 51,521,536 trainable parameters, training loss dropping from 0.728500 at step 25 to 0.038300 at step 200.">

What the figure shows: 200-step Unsloth training progress and loss table on 1,000 DocumentVQA examples (`0.728500` at step 25 down to `0.038300` at step 200). Author's screenshot from [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/).

<img src="Use-Unsloth-to-fine-tune-VLM/images/5.png" width="900" alt="Terminal nvidia-smi output captured on 19 November 2024 during Unsloth training: NVIDIA H100 NVL using 14,500 MiB out of 95,830 MiB VRAM at 99% GPU utilization, 311 W power, 60 C temperature, Driver 550.90.07 and CUDA 12.4.">

What the figure shows: `nvidia-smi` during the 19 November 2024 Unsloth run, holding VRAM at `14,500 MiB` at 99% GPU utilization. Author's screenshot from [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/).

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

## Steps

Check out this hub to run the 14 offline tests immediately, then enter the chapter that matches your training or edge inference workload.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-checkout this hub and run the 14 offline tests | `git sparse-checkout set Multimodal-Models/Phi3-vision-Fine-tuning` then `python -m unittest discover -s tests -v` | seconds |
| 2 | Azure H100 VM (optional) | run Phi-3.5-Vision Burberry fine-tuning and copy processor files | run data prep, training and `wget` commands from [docs/EXPLANATION.md](docs/EXPLANATION.md) | ~25 min (1 epoch, recorded in W&B) |
| 3 | Azure H100 VM (optional) | run Phi-4-multimodal audio or vision SFT | `python 3.py --common_voice_dir ./ --lang en_sl` or `python 10.py --num_train_epochs 3 --output_dir "./sft-vqa"` | 1 h 20 min 35 s (audio); not recorded (vision) |
| 4 | single-GPU Linux VM (optional) | run Unsloth 4-bit LoRA VLM fine-tuning | run training cells from [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) | 1 h 11 min 02 s (200 steps on H100) |
| 5 | Azure A100 or H100 VM (optional) | run passport OCR comparison scripts or ONNX edge inference | `python scripts/test_qwen2vl_7b.py images/usa-passport.jpg` or `python3 1phi3v.py -m cuda-fp16` | 1.27 s to 32.94 s per pass |

Prerequisites:

- **Offline tests (Step 1).** Git and Python 3.10+ standard library only. No GPU, Azure account, network call, or model download is required.
- **GPU hardware (Steps 2–5).** Steps 2 and 3 ran on Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) (NVIDIA H100 NVL 94 GB); Step 4 fits within ~14.5 GB VRAM on a single GPU (free Unsloth is single-GPU only); Step 5 scripts target 8 GB+ (`Qwen2-VL-2B`), 16 GB+ (`Phi-4-multimodal`), or A100 80 GB / H100 GPUs.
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

