# Chapter 4: Fine-Tuning Models for the Edge

[![Book](https://img.shields.io/badge/book-Chapter%204%20%C2%B7%20China%20Machine%20Press%202026-0078D4)](../README.md)
[![Models](https://img.shields.io/badge/models-Phi--3.5%20%C2%B7%20Phi--4%20%C2%B7%20Florence--2-0078D4)](#results)
[![Methods](https://img.shields.io/badge/methods-LoRA%20%C2%B7%20QLoRA%20%C2%B7%20Full%20Fine--Tuning-0078D4)](#results)
[![Committed](https://img.shields.io/badge/committed-2026--09--18-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-13%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Fine-tuning a small language or vision-language model for edge deployment breaks down when batch sizing, learning-rate schedules, end-of-sequence (EOS) markers, or LoRA target modules are misconfigured. This folder holds the companion code, notes, sample outputs, and project snapshots for Chapter 4 (*Fine-Tuning Models for the Edge*) of [*Edge-Side AI: Training, Optimizing and Deploying Small Models*](../README.md) (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026): 15 book listings and samples (7 Python scripts, 1 formula file under `notes/`, and 7 files under `samples/`), [`requirements.txt`](requirements.txt), and 2 full project snapshots under `projects/`. The files and saved snapshot logs answer 4 questions:

1. How does Section 4.1 estimate global batch size and training time, and configure `TrainingArguments` and `LoraConfig`?
2. How does Section 4.2 evolve `microsoft/Phi-3.5-mini-instruct` code-generation samples and EOS formatting, and what VRAM and throughput numbers are recorded in [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/)?
3. In Section 4.3.3, when fine-tuning `microsoft/Florence-2-base-ft` with LoRA on custom `box` / `wheel` object detection, what trainable parameter share, 30-epoch loss curve, mAP scores, and adapter size were measured?
4. In [`projects/Florence-2/`](projects/Florence-2/), how do the full fine-tuning runs on `HuggingFaceM4/DocumentVQA` and custom `BlueJay` object detection compare in duration and loss convergence?

The verified answers are under [Results](#results), the section-to-file index and printed-book differences are under [Book Listings and Project Snapshots](#book-listings-and-project-snapshots), reproduction commands are under [Steps](#steps), and the offline test scope is in [`docs/TESTING.md`](docs/TESTING.md).

<img src="projects/Florence-2/images/wx-3114cde0f93a.png" width="900" alt="Figure 2 of the Florence-2 paper: an input photo goes through the Image Encoder into visual embeddings, multi-task prompts become text + location embeddings, both pass through Transformer Encoders and Transformer Decoders, and the output text + location tokens give a caption, object boxes, a grounded phrase, a region description and a region polygon.">

What the figure shows: Figure 2 of the Microsoft Florence-2 paper ([arXiv:2311.06242](https://arxiv.org/abs/2311.06242)), an official figure that [`projects/Florence-2/intro.md`](projects/Florence-2/intro.md) also stores. An image goes through the image encoder (DaViT in the paper) into visual embeddings; task prompts such as "Locate the objects in the image." become text + location embeddings; Transformer encoders and decoders turn both into text + location tokens. The right side shows what those tokens decode to: a detailed caption, labeled object boxes, a grounded phrase, a region description and a region polygon. This chapter fine-tunes Florence-2 with the `<OD>` prompt in result 3 and with the `<DocVQA>` prompt in result 4.

Four things to know before you start:

- **Dates and package versions (as of 18 September 2026).** This chapter folder was committed on 2026-09-18 (snapshot headers mark 2026-09). Inside `projects/Florence-2/`, the saved full fine-tuning run executed on 11 March 2025 (`NVIDIA H100 NVL`) and the LoRA object-detection run executed on 17 March 2025 (`NVIDIA A100 80GB PCIe`); exact run dates and Azure regions for Sections 4.1, 4.2, and `projects/Phi-Model-Family/` are not recorded. [`requirements.txt`](requirements.txt) lists 9 unpinned packages.
- **API drift in older listings.** `evaluation_strategy="steps"` in [`4.1.2_training_arguments_full_example.py`](4.1.2_training_arguments_full_example.py) and [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py) was renamed to `eval_strategy` in newer `transformers`; `projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb` cells 12, 16, 32, and 34 call deprecated `sv.Detections.from_lmm` (updated to `sv.Detections.from_vlm(vlm="florence_2", ...)` in [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py)).
- **Hardware and offline boundary.** Book GPU experiments ran on Azure NVIDIA A100 80 GB and H100 NVL VMs, the GPUs that `nvidia-smi` prints in cell 2 of [`Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) and cell 1 of [`Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb). Running the 13 offline tests requires only Python 3 standard library with no GPU, network, Hugging Face, or Roboflow access.
- **Private paths and notebook-scoped variables.** [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) references `/home/david/Phi3.5_20241031_1question.csv`, [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) references `/content/florence2-lora` and `/var/3.png`, and [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) expects `train_loader`, `val_loader`, `peft_model`, `processor`, and `render_inference_results` from [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb).

## Results

Four results, in the order of the work:

1. [Section 4.1 hyperparameter formulas and configuration templates](#result-1-section-41-hyperparameter-formulas-and-configuration-templates): 3 sizing formulas in `notes/` and 3 scripts define an 18-field `TrainingArguments` preset (per-GPU batch size 8 via `4 * 2`, `adamw_8bit`, `1e-4`, 3 epochs), 5 tuning snippets (`warmup_steps=500`, `save_total_limit=3`), and `LoraConfig` (`r=16`, `lora_alpha=16`) targeting 7 attention and MLP projection modules.
2. [Section 4.2 Phi-3.5 dataset formatting and Phi-Model-Family snapshot results](#result-2-section-42-phi-35-dataset-formatting-and-phi-model-family-snapshot-results): 4 sample files and 1 formatting script add 4 chat tokens (`<|endoftext|>` EOS) for `microsoft/Phi-3.5-mini-instruct`; in [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/), QLoRA fine-tuning of 41.9B `Phi-3.5-MoE-instruct` used 52,565 MiB of 95,830 MiB on 1 H100 GPU, and 4-bit AutoRound GPTQ `Phi-4` (14B) held 8.51 GiB of weights in vLLM and generated 1,152 total tokens across 7 prompts in 4.4306 seconds (260.01 tokens/s).
3. [Section 4.3.3 Florence-2 LoRA object detection run](#result-3-section-433-florence-2-lora-object-detection-run): on 17 March 2025 on 1 `NVIDIA A100 80GB PCIe`, LoRA (`r=8`, `lora_alpha=8`, 8 target modules) trained 1,929,928 of 272,733,896 parameters (0.7076%) of `microsoft/Florence-2-base-ft` for 30 epochs on `box-versus-wheel-auto-dataset` v5, cutting training loss from 6.3805 to 1.4797 and validation loss from 4.9283 to 1.8690 (1.8783 at epoch 30), reaching `map50_95` 0.88, `map50` 0.95, and `map75` 0.93 with a 7,747,264-byte (`7.39 MiB`) `adapter_model.safetensors`.
4. [Florence-2 full fine-tuning runs in the bundled snapshot](#result-4-florence-2-full-fine-tuning-runs-in-the-bundled-snapshot): on 11 March 2025 on 1 `NVIDIA H100 NVL`, 1-epoch `DocumentVQA` fine-tuning of `Florence-2-large-ft` (`batch_size=10`, 3,947 train steps) took 2 hours 42 minutes 15 seconds with training loss 0.8966 and validation loss 0.7106; the `Florence-2-base-ft` log (`batch_size=20`, 1,974 steps) reached 1.8126 / 0.7708 in 2 hours 49 minutes 29 seconds; 7-epoch custom `BlueJay` detection (`Florence-2-large`, 144 steps/epoch) lowered loss from 3.4285 to 2.1209 (val 2.6094 to 2.3098).

Where they come from: result 1 and the Section 4.2.7 formatting behavior come from static inspection and isolated offline checks of the 15 book listings committed on 2026-09-18 (verified by [`tests/test_offline.py`](tests/test_offline.py), details in [`docs/TESTING.md`](docs/TESTING.md)); result 2's GPU memory and vLLM measurements come from [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) and [`projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp`](projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp); result 3 comes from the 17 March 2025 notebook outputs in [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) and the 3 `samples/4.3.3_*` logs; result 4 comes from the 11 March 2025 run in [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb), [`projects/Florence-2/README.MD`](projects/Florence-2/README.MD), and [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md).

### Result 1: Section 4.1 hyperparameter formulas and configuration templates

Section 4.1 pairs 3 batch-size and duration formulas with 3 Python configuration files covering optimizer, mixed precision, evaluation/checkpoint cadence, and LoRA projection targets.

| Listing | Scope | Verified parameter settings |
|---|---|---|
| [`notes/4.1_training_time_and_batch_size_formulas.txt`](notes/4.1_training_time_and_batch_size_formulas.txt) | §4.1 sizing formulas | 3 lines defining total training time, global batch size, and per-GPU effective batch size (`micro_batch * gradient_accumulation_steps`) |
| [`4.1.2_training_arguments_full_example.py`](4.1.2_training_arguments_full_example.py) | §4.1.2 full `TrainingArguments` | 18 fields: `per_device_train_batch_size=4`, `per_device_eval_batch_size=4`, `gradient_accumulation_steps=2` (per-GPU batch size 8), `optim="adamw_8bit"`, `learning_rate=1e-4`, `logging_steps=50`, `eval_steps=50`, `save_steps=100`, `num_train_epochs=3`, `warmup_ratio=0.1`, `lr_scheduler_type="linear"`, `gradient_checkpointing=True`, auto `bf16`/`fp16` |
| [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py) | §4.1.3–4.1.9 parameter snippets | 5 `TrainingArguments` blocks showing `per_device_train_batch_size=8`, `warmup_steps=500`, `optim="adamw_8bit"`, `bf16=True`, `eval_steps=500`, `save_steps=500`, `save_total_limit=3` |
| [`4.1.10_lora_config.py`](4.1.10_lora_config.py) | §4.1.10 `LoraConfig` | `r=16`, `lora_alpha=16`, `bias="none"`, `task_type="CAUSAL_LM"`, 7 `target_modules` (`k_proj`, `q_proj`, `v_proj`, `o_proj`, `gate_proj`, `down_proj`, `up_proj`) |

Verbatim formulas from [`notes/4.1_training_time_and_batch_size_formulas.txt`](notes/4.1_training_time_and_batch_size_formulas.txt):

```text
总训练时间 = (epoch数 × 训练数据样本总量 ÷ 全局批大小) × 单步耗时
全局批大小 = 梯度累积步数 × 节点数量 × 每个节点的GPU个数 × 每个GPU的微批大小
批大小 = 微批次大小 × 梯度累积步数
```

Limits: these 3 scripts construct configuration objects only and store no training log; `evaluation_strategy="steps"` requires renaming to `eval_strategy="steps"` on newer `transformers` releases.

### Result 2: Section 4.2 Phi-3.5 dataset formatting and Phi-Model-Family snapshot results

Section 4.2 walks through 4 data-quality iterations for .NET / NEBULA SDK code generation with `microsoft/Phi-3.5-mini-instruct`, ending in [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py), which enables `add_eos_token=True`, sets `padding_side='left'` and `pad_token = unk_token`, registers 4 special tokens (`<|system|>`, `<|user|>`, `<|assistant|>`, `<|endoftext|>`), drops missing `Question`/`Answer` rows, and formats each training string with `tokenizer.eos_token` (`<|endoftext|>` per [`samples/4.2.7_special_tokens_map_eos_fragment.txt`](samples/4.2.7_special_tokens_map_eos_fragment.txt)).

| Stage or snapshot record | Source | Verified configuration or measured result |
|---|---|---|
| §4.2.2 first-attempt failure | [`samples/4.2.2_first_attempt_data_sample.txt`](samples/4.2.2_first_attempt_data_sample.txt) | Small Chinese prompt yields broken C# mixing Chinese keywords (`使用 Qu.PaaS;`, `范围。上下文`) |
| §4.2.4 English CoT data | [`samples/4.2.4_cot_english_data_sample.txt`](samples/4.2.4_cot_english_data_sample.txt) | 2-step English analysis paired with a complete ASP.NET MVC `HomeController` calling `User.Identity.GetCampEnglishName()` |
| §4.2.5 random swapping | [`samples/4.2.5_random_swapping_augmentation_sample.txt`](samples/4.2.5_random_swapping_augmentation_sample.txt) | Line-swapping augmentation example showing swapped comment/declaration displacing `{` above `public ActionResult Index()` |
| §4.2.7 EOS formatting | [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) | `microsoft/Phi-3.5-mini-instruct`, 4 special tokens, `format_dataset(row)` returns `<|system|>...<|user|>\n{Question}\n<|assistant|>\n{Answer}<|endoftext|>\n` |
| `Phi-3.5-MoE-instruct` QLoRA (41.9B, 16 experts, 2 active/token) | [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md), [`wx-c70a2cccdf05.webp`](projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp) | 4-bit NF4 QLoRA (`r=16`, `lora_alpha=16`, 11 modules including `gate`, `w1`, `w2`, `w3`) fits on 1 `NVIDIA H100 NVL` at 52,565 MiB / 95,830 MiB VRAM and 71% GPU utilization |
| `Phi-4` (14B) AutoRound GPTQ 4-bit + vLLM | [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) | `bits=4`, `group_size=128`; vLLM (`gpu_memory_utilization=0.15` = 11.89 GiB of 79.25 GiB) loads 8.51 GiB weights + 2.18 GiB KV cache; 7 prompts run in 4.4306 seconds (1.58 req/s, 1,152 total tokens, 260.01 tokens/s) |

<img src="projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp" width="900" alt="nvidia-smi screenshot from host h100vm: a single NVIDIA H100 NVL with driver 535.183.01 and CUDA 12.2, 52565 MiB of 95830 MiB memory used, 71% GPU utilization and 261 W of 400 W power draw; the python process of the phi3.5-sft conda environment holds 52016 MiB.">

Author screenshot from [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/): `nvidia-smi` on a single `NVIDIA H100 NVL` at 52,565 MiB / 95,830 MiB VRAM and 71% GPU utilization, with 52,016 MiB held by the `python` process of the `phi3.5-sft` environment. The snapshot page shows it as its answer to which GPU 4-bit QLoRA of `microsoft/Phi-3.5-MoE-instruct` (41.9B) needs: a single H100.

Limits: the private CSV `/home/david/Phi3.5_20241031_1question.csv` is not distributed in this repository; `projects/Phi-Model-Family/readme.md` also includes 2-GPU `bf16` full fine-tuning code for `Phi-4` (`num_train_epochs=150`, `gradient_accumulation_steps=32`) and 3-epoch `Phi-3.5-Mini-instruct` QLoRA on `iamtarun/python_code_instructions_18k_alpaca` (`checkpoint-393`), without raw loss CSVs.

### Result 3: Section 4.3.3 Florence-2 LoRA object detection run

On 17 March 2025, [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) ran on 1 `NVIDIA A100 80GB PCIe` (driver 560.35.05, CUDA 12.6) to fine-tune `microsoft/Florence-2-base-ft` (`revision="refs/pr/6"`) with LoRA on Roboflow `marcelo-rovai-riila/box-versus-wheel-auto-dataset` version 5 (`florence2-od`, classes `box` and `wheel`, 68 training batches and 6 validation batches per epoch at `batch_size=2`).

| Metric (17 March 2025, `NVIDIA A100 80GB PCIe`) | Measured value | Source |
|---|---|---|
| LoRA config | `r=8`, `lora_alpha=8`, `lora_dropout=0.05`, `use_rslora=True`, 8 target modules (`q_proj`, `o_proj`, `k_proj`, `v_proj`, `linear`, `Conv2d`, `lm_head`, `fc2`) | `Florence2_LoRA_ObjectDetection.ipynb` cell 27 |
| Trainable / total parameters | 1,929,928 / 272,733,896 (0.7076%) | `Florence2_LoRA_ObjectDetection.ipynb` cell 27 |
| Schedule and speed | `EPOCHS=30`, `LR=5e-6`, linear scheduler, ~18 seconds/epoch train + <1 second/epoch val | `4.3.3_florence2_lora_train.py`, cell 30 |
| Average training loss (Epoch 1 → Epoch 30) | 6.3805 → 1.4797 (minimum 1.4554 at Epoch 25) | `Florence2_LoRA_ObjectDetection.ipynb` cell 30 |
| Average validation loss (Epoch 1 → Min → Epoch 30) | 4.9283 → 1.8690 (Epoch 16) → 1.8783 (Epoch 30) | `Florence2_LoRA_ObjectDetection.ipynb` cell 30 |
| Validation mAP (`box`, `wheel`) | `map50_95`: 0.88 · `map50`: 0.95 · `map75`: 0.93 | `Florence2_LoRA_ObjectDetection.ipynb` cell 35 |
| Saved adapter directory (`/content/florence2-lora/`) | 10 files (`total 12848`); `adapter_model.safetensors`: 7,747,264 bytes (`7.39 MiB`); `adapter_config.json`: 817 bytes | [`samples/4.3.3_florence2_adapter_files.txt`](samples/4.3.3_florence2_adapter_files.txt), cell 38 |

Excerpt from the saved 17 March 2025 notebook outputs (cells 27, 30, 35) and [`samples/4.3.3_florence2_adapter_files.txt`](samples/4.3.3_florence2_adapter_files.txt):

```text
trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076
Training Epoch 1/30:  68/68 [00:18]  Average Training Loss: 6.3805049237082985 | Validation Loss: 4.9282846848169966
Training Epoch 16/30: 68/68 [00:18]  Average Training Loss: 1.640938120729783  | Validation Loss: 1.8690208594004314
Training Epoch 30/30: 68/68 [00:18]  Average Training Loss: 1.4797345303437288 | Validation Loss: 1.8783089121182759
map50_95: 0.88 | map50: 0.95 | map75: 0.93
-rw-r--r-- 1 root root 7747264 Mar 17 14:41 adapter_model.safetensors
```

Limits: in cell 34 of the notebook, evaluation calls `model.generate(...)` (on the in-place PEFT-wrapped `model`) and deprecated `sv.Detections.from_lmm`; [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) updates inference to `peft_model.generate(...)` and `sv.Detections.from_vlm(vlm="florence_2", ...)`. Validation loss plateaued after Epoch 16 (1.8690 vs 1.8783 at Epoch 30), indicating slight overfitting on the small dataset.

### Result 4: Florence-2 full fine-tuning runs in the bundled snapshot

[`projects/Florence-2/`](projects/Florence-2/) also stores 3 full fine-tuning logs (with `vision_tower` frozen) across `HuggingFaceM4/DocumentVQA` and a local `BlueJay` detection dataset.

| Snapshot run | Base model & dataset | Hardware & batch setup | Duration | Average train loss | Average validation loss |
|---|---|---|---:|---:|---:|
| [`Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) (11 March 2025) | `microsoft/Florence-2-large-ft` on `DocumentVQA` | 1 × `NVIDIA H100 NVL`, `batch_size=10`, 1 epoch, `lr=1e-6`, 3,947 train / 535 val batches | 2:42:15 train + 11:39 val | 0.8966 | 0.7106 |
| [`projects/Florence-2/README.MD`](projects/Florence-2/README.MD) (date not recorded) | `microsoft/Florence-2-base-ft` on `DocumentVQA` | GPU VM, `batch_size=20`, 1 epoch, `lr=1e-6`, 1,974 train / 268 val batches | 2:49:29 train + 12:55 val | 1.8126 | 0.7708 |
| [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md) (date not recorded) | `microsoft/Florence-2-large` on `/root/BlueJayAnnotation` (`<BIRD_OD>`) | GPU VM, `batch_size=1`, 7 epochs, `lr=1e-6`, 144 train / 35 val batches per epoch | ~40 seconds/epoch train + ~6–7 seconds/epoch val | 3.4285 → 2.1209 | 2.6094 → 2.3098 |

Verbatim training log from [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) (cell 6, 11 March 2025):

```text
Training Epoch 1/1: 100%|██████████| 3947/3947 [2:42:15<00:00,  2.47s/it]
Average Training Loss: 0.8966494457891071
Validation Epoch 1/1: 100%|██████████| 535/535 [11:39<00:00,  1.31s/it]
0.7105821662417082
Checkpoint saved at /root/models/florence2/checkpoint-epoch-1
Model saved at /root/models/florence2
```

Limits: these 3 runs used different datasets and GPUs and are not controlled A/B comparisons against LoRA. In [`Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb), cell 3 sets `param.is_trainable = False` instead of PyTorch's `param.requires_grad = False` (corrected in [`train-task.md`](projects/Florence-2/train-task.md)), and cell 6 ends with `NameError: name 'shutil' is not defined` after saving the checkpoint. Reloading full checkpoints locally also requires setting `config.vision_config.model_type = 'davit'`.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| §4.2 fine-tuning of `microsoft/Phi-3.5-mini-instruct` on the private NEBULA SDK CSV | not recorded | not recorded | no price: no VM size recorded |
| `Phi-Model-Family` snapshot: 4-bit QLoRA of `microsoft/Phi-3.5-MoE-instruct` on `timdettmers/openassistant-guanaco`, 1 epoch | 1 × `NVIDIA H100 NVL` on host `h100vm`, in the `nvidia-smi` screenshot the page shows above its code; the VM size is not recorded | not recorded | no price: the VM size is not recorded |
| `Phi-Model-Family` snapshot: `Phi-4` AutoRound GPTQ 4-bit quantization (`nsamples=128`, `iters=256`) | not recorded: the page's resource screenshots point outside this folder | not recorded | no price: no VM size recorded |
| `Phi-Model-Family` snapshot: `Phi-4` 4-bit vLLM batch inference, 7 prompts | a GPU with 79.25 GiB of memory (vLLM log); GPU model and VM size not recorded | 4.4306 seconds for the 7 prompts; engine start-up (memory profiling, KV cache, warm-up) 17.27 seconds | no price: no VM size recorded |
| `Phi-Model-Family` snapshot: `Phi-4` full fine-tuning in `bf16`, `num_train_epochs=150` | 2 GPUs (`accelerate` with `num_processes: 2`) on host `h1002gpuvm`; GPU model and VM size not recorded | not recorded | no price: no VM size recorded |
| `Phi-Model-Family` snapshot: 4-bit QLoRA of `Phi-3.5-Mini-instruct` on `iamtarun/python_code_instructions_18k_alpaca`, 3 epochs | not recorded: the page's GPU screenshot points outside this folder | not recorded | no price: no VM size recorded |
| §4.3.3 data preparation: download Roboflow `box-versus-wheel-auto-dataset` version 5 in `florence2-od` format | 1 × `NVIDIA A100 80GB PCIe`, in the same notebook as the LoRA training | not recorded | no price: the VM size is not recorded |
| §4.3.3 LoRA training of `microsoft/Florence-2-base-ft`, 30 epochs, 17 March 2025 | 1 × `NVIDIA A100 80GB PCIe` (driver 560.35.05, CUDA 12.6); the VM size is not recorded | 8 minutes 50 seconds of training (30 epochs of 17 or 18 seconds each) plus 30 validation passes of under 1 second each; the sample renders and checkpoint saves after each epoch are not timed | no price: the VM size is not recorded |
| §4.3.3 evaluation: predictions and mAP on the validation set (cells 34 and 35) | 1 × `NVIDIA A100 80GB PCIe`, same notebook | not recorded | no price: the VM size is not recorded |
| §4.3.3 inference test with [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) | not recorded | not recorded | no price: no VM size recorded |
| `Florence-2` snapshot: full fine-tuning of `microsoft/Florence-2-large-ft` on `DocumentVQA`, 1 epoch, 11 March 2025 | 1 × `NVIDIA H100 NVL` (driver 560.35.05, CUDA 12.6); the VM size is not recorded | 2 hours 42 minutes 15 seconds of training + 11 minutes 39 seconds of validation = 2 hours 53 minutes 54 seconds | no price: the VM size is not recorded |
| `Florence-2` snapshot: full fine-tuning of `microsoft/Florence-2-base-ft` on `DocumentVQA`, 1 epoch | not recorded: the page's GPU screenshot points outside this folder | 2 hours 49 minutes 29 seconds of training + 12 minutes 55 seconds of validation = 3 hours 2 minutes 24 seconds | no price: no VM size recorded |
| `Florence-2` snapshot: full fine-tuning of `microsoft/Florence-2-large` on `BlueJay`, 7 epochs | not recorded | 4 minutes 39 seconds of training + 44 seconds of validation over the 7 epochs | no price: no VM size recorded |
| Offline tests (step 1) | local machine; measured on Windows with Python 3.13.17 | under 1 second: `Ran 13 tests in 0.090s`, 0.27 s wall clock | no Azure charge |

Where these come from: the LoRA times are the 30 training and 30 validation progress bars in cell 30 of [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb), and the `nvidia-smi` output in its cell 2 names the GPU. The `Florence-2-large-ft` GPU and times are cells 1 and 6 of [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb). The `Florence-2-base-ft` times are the training log in [`projects/Florence-2/README.MD`](projects/Florence-2/README.MD), and the `BlueJay` times are the 7-epoch log in [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md); each total in the table adds up the progress bars. The `Phi-4` vLLM times and the 79.25 GiB GPU come from the inference log in [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md), which also holds the 2-process `accelerate` configuration of the `Phi-4` full fine-tuning; the H100 NVL of the `Phi-3.5-MoE-instruct` row is the screenshot [`projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp`](projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp). The other stages left no log, notebook output or stated duration in this folder. The offline-test time was measured on 8 December 2026 by running the step 1 command. No row has a price: this folder names GPU models but no Azure VM size or region, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read on 8 December 2026) applies. The table leaves out model and dataset downloads, storage, network and idle VM time, which this folder does not record.

## Book Listings and Project Snapshots

All 15 companion code, formula, and sample files retain their printed-book filenames and paths:

| Section | File | Description |
|---|---|---|
| 4.1 | [`notes/4.1_training_time_and_batch_size_formulas.txt`](notes/4.1_training_time_and_batch_size_formulas.txt) | Training time and global batch size estimation formulas |
| 4.1.2 | [`4.1.2_training_arguments_full_example.py`](4.1.2_training_arguments_full_example.py) | Complete `TrainingArguments` configuration example (18 fields) |
| 4.1.3–4.1.9 | [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py) | Parameter snippets for batch size, LR scheduler, optimizer, BF16, and eval/save steps |
| 4.1.10 | [`4.1.10_lora_config.py`](4.1.10_lora_config.py) | LoRA `r`, `lora_alpha`, and 7 `target_modules` configuration |
| 4.2.2 | [`samples/4.2.2_first_attempt_data_sample.txt`](samples/4.2.2_first_attempt_data_sample.txt) | First-attempt small dataset sample showing broken mixed-language output |
| 4.2.4 | [`samples/4.2.4_cot_english_data_sample.txt`](samples/4.2.4_cot_english_data_sample.txt) | English chain-of-thought training sample for .NET MVC code generation |
| 4.2.5 | [`samples/4.2.5_random_swapping_augmentation_sample.txt`](samples/4.2.5_random_swapping_augmentation_sample.txt) | Random line-swapping code augmentation sample |
| 4.2.7 | [`samples/4.2.7_special_tokens_map_eos_fragment.txt`](samples/4.2.7_special_tokens_map_eos_fragment.txt) | Phi-3.5 `special_tokens_map.json` `eos_token` (`<|endoftext|>`) fragment |
| 4.2.7 | [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) | Phi-3.5 tokenizer special tokens, system prompt, and training sample formatting |
| 4.3.3 | [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py) | Download Roboflow object-detection dataset (`florence2-od` format, version 5) |
| 4.3.3 | [`samples/4.3.3_florence2_annotations_sample.jsonl`](samples/4.3.3_florence2_annotations_sample.jsonl) | `annotations.jsonl` single-row annotation format sample |
| 4.3.3 | [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) | Florence-2 LoRA fine-tuning loop, training launch, and adapter save |
| 4.3.3 | [`samples/4.3.3_florence2_adapter_files.txt`](samples/4.3.3_florence2_adapter_files.txt) | Saved `/content/florence2-lora/` adapter directory listing (10 files) |
| 4.3.3 | [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) | Load base model + LoRA adapter for `<OD>` object detection and visualization |
| 4.3.3 | [`samples/4.3.3_florence2_inference_output.txt`](samples/4.3.3_florence2_inference_output.txt) | Saved `<OD>` inference console and JSON output sample |

Snapshots of the 2 full `david-share` projects cited in Chapter 4 (saved under `projects/` as of 2026-09):

| Folder | Section | Content | Original location |
|---|---|---|---|
| [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/) | §4.2 | Phi-3.5 code-generation fine-tuning, Phi-3.5-MoE QLoRA, and Phi-4 4-bit quantization/vLLM | [`Deep-Learning/Phi-Model-Family`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/Phi-Model-Family) |
| [`projects/Florence-2/`](projects/Florence-2/) | §4.3 | Florence-2 LoRA object-detection and full fine-tuning notebooks plus CV write-ups | [`Multimodal-Models/Florence-2`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/Florence-2) |

Differences from the printed text:

- §4.1.3–4.1.9 [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py): `...` placeholders in print were turned into comments so the file parses cleanly in Python.
- §4.3.3 [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) and [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py): imports and the `DEVICE` definition that exist in [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) but were omitted in print are added.

## Steps

These steps run the 13 offline verification tests locally and outline how to execute the GPU scripts and bundled notebooks.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | fetch this chapter and run the 13 offline unit tests | `git clone`, `python -m unittest discover -s tests -v` | seconds |
| 2 | NVIDIA GPU VM | install the 9 Python dependencies | `pip install -r requirements.txt` | not recorded |
| 3 | NVIDIA GPU VM | test §4.1 configs, §4.2.7 formatting, or §4.3.3 dataset download and inference | `python 4.1.10_lora_config.py`, `python 4.3.3_florence2_lora_inference.py` | not recorded |
| 4 | NVIDIA A100 / H100 VM (optional) | run the full Florence-2 LoRA (30 epochs) or full fine-tuning (1 epoch) notebooks in `projects/` | open [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) or [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) | ~10 minutes (LoRA, A100 80 GB); ~2 hours 54 minutes (DocumentVQA full, H100 NVL) |

The offline tests of step 1 were timed on 8 December 2026 and the DocumentVQA time of step 4 is the sum of the saved notebook's progress bars (see [Time and cost](#time-and-cost)); the other times are estimates for a first run, not measurements.

Prerequisites:

- **Offline checks (Step 1).** Python 3 with the standard library only; no GPU, network, Hugging Face token, or Roboflow API key is required.
- **Chapter GPU scripts (Steps 2 and 3).** An NVIDIA GPU VM (the book ran on Azure A100 80 GB and H100 NVL VMs; see [Time and cost](#time-and-cost)), internet access to Hugging Face Hub for `microsoft/Phi-3.5-mini-instruct` and `microsoft/Florence-2-base-ft` (`revision="refs/pr/6"`), a Roboflow API key replacing `"YOUR_ROBOFLOW_API_KEY"` in [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py), and your own CSV/image paths in [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) and [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py).
- **Bundled project snapshots (Step 4).** Jupyter plus [`projects/Florence-2/requirements.txt`](projects/Florence-2/requirements.txt) (and `flash_attn`, `timm`, `einops` for Florence-2; `vllm`, `auto-round`, `bitsandbytes`, `trl`, `accelerate` for [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/)).

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter4-Fine-Tuning
cd Code-of-Book-Edge-AI/Chapter4-Fine-Tuning
python -m unittest discover -s tests -v
```

The last command needs no GPU or network access and ends with:

```text
Ran 13 tests in <n>s

OK
```

### 2. Install GPU dependencies and run the chapter scripts

```bash
pip install -r requirements.txt
python 4.1.10_lora_config.py
python 4.3.3_florence2_download_dataset.py
python 4.3.3_florence2_lora_inference.py
```

Before running [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py), replace `"YOUR_ROBOFLOW_API_KEY"` with your Roboflow key. Before running [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py), point `ADAPTER_PATH` to a trained LoRA directory and `IMAGE_PATH` to an existing image. A successful run prints (matching [`samples/4.3.3_florence2_inference_output.txt`](samples/4.3.3_florence2_inference_output.txt)):

```text
Loading base model...
Loading processor...
Loading LoRA adapter from: /content/florence2-lora
[推理] 读取图像: /var/3.png
[推理] 正在生成推理结果...
[推理] 解析检测框并可视化...
[完成] 已将检测结果保存至: result.jpg
```

### 3. Run the bundled notebooks and project snapshots

Run [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) end to end to define `train_loader`, `val_loader`, `peft_model`, `processor`, and `render_inference_results` before calling `train_model(...)`, which saves `/content/florence2-lora/`. For `Phi-3.5-MoE` QLoRA, `Phi-4` 4-bit AutoRound GPTQ + vLLM, or `Phi-4` 2-GPU full fine-tuning, follow [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md).

### If a step stops

| You see | Do |
|---|---|
| `Error: 图像路径不存在 -> /var/3.png` in [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) | set `IMAGE_PATH` to a real local image file and `ADAPTER_PATH` to your saved LoRA directory |
| `FileNotFoundError` for `/home/david/Phi3.5_20241031_1question.csv` in [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) | point `pd.read_csv(...)` to your own CSV file containing `Question` and `Answer` columns |
| `NameError: name 'train_loader' is not defined` (or `render_inference_results`) in [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) | run the training loop inside [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb), which constructs the data loaders, `peft_model`, and `render_inference_results` |
| `TypeError: TrainingArguments.__init__() got an unexpected keyword argument 'evaluation_strategy'` in §4.1 scripts | rename `evaluation_strategy="steps"` to `eval_strategy="steps"` on newer `transformers` releases |
| `Detections.from_lmm is deprecated` or `AttributeError` in `supervision>=0.31.0` | replace `sv.Detections.from_lmm(sv.LMM.FLORENCE_2, ...)` with `sv.Detections.from_vlm(vlm="florence_2", result=response, resolution_wh=image.size)` as in [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) |
| `GenerationMixin` or `AdamW is deprecated` warnings on `transformers>=4.50` when loading `microsoft/Florence-2-base-ft` | import `AdamW` from `torch.optim` and use a `transformers` version compatible with Florence-2 `revision="refs/pr/6"` |
| `FileNotFoundError` for `config.json` or wrong `vision_config.model_type` when reloading a full Florence-2 checkpoint | verify the checkpoint path and set `config.vision_config.model_type = 'davit'` as shown in [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md) |
| `NameError: name 'shutil' is not defined` at the end of [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) cell 6 | add `import shutil` before running post-save cleanup; the checkpoint is already saved before that line |
| Roboflow authentication failure in [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py) | replace `"YOUR_ROBOFLOW_API_KEY"` with a valid key from Roboflow Settings |
