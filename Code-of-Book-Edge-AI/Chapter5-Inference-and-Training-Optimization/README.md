# Chapter 5: Efficient Inference and Performance Optimization on the Edge

[![Book](https://img.shields.io/badge/book-Chapter%205%20%C2%B7%20China%20Machine%20Press%202026-0078D4)](../README.md)
[![Models](https://img.shields.io/badge/models-Qwen2.5--72B--Instruct%20%C2%B7%20Mistral--7B-0078D4)](#results)
[![Techniques](https://img.shields.io/badge/techniques-LoRA%20%C2%B7%20ZeRO--3%20%C2%B7%20FSDP%20%C2%B7%20GaLore-0078D4)](#results)
[![Committed](https://img.shields.io/badge/committed-2026--09--18-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-16%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Fine-tuning or serving a large language model runs out of GPU memory early if parameter storage, activation memory, KV cache, and optimizer states are not budgeted first and paired with parameter-efficient tuning, activation checkpointing, or distributed sharding. This folder holds the companion code, configs, formula notes, and project snapshot for Chapter 5 (*Efficient Inference and Performance Optimization on the Edge*) of [*Edge-Side AI: Training, Optimizing and Deploying Small Models*](../README.md) (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026; [MIT license](../../LICENSE)): 9 companion files (4 Python scripts, 1 shell launcher, 2 JSON configs, 1 YAML config, and 1 formula sheet), [`requirements.txt`](requirements.txt) (9 packages), and 1 full project snapshot under `projects/`. These files and snapshot records answer four questions:

1. How do the Section 5.1 and 5.3 memory estimation formulas quantify training activations, LoRA parameters, and inference VRAM (weights, KV cache, and group-quantization metadata)?
2. What three single-node optimization steps does Section 5.2.3 combine across PEFT LoRA rank stepping, activation checkpointing, and DeepSpeed ZeRO Stage 3 CPU offload?
3. How do the Section 5.2.4 DeepSpeed ZeRO-3 and Accelerate FSDP setups configure 4-bit QLoRA distributed DPO training for `Qwen/Qwen2.5-72B-Instruct`, and where do the two configs differ?
4. What 8 × H100 VRAM budget, step-2 distributed DPO logs, LoRA merge-and-quantization perplexity scores, and GaLore full fine-tuning results are recorded in the bundled `LLM-Fine-Tuning-and-Alignment` snapshot?

The verified answers are under [Results](#results), the section-to-file index and printed-book errata are under [Book Listings and Project Snapshots](#book-listings-and-project-snapshots), reproduction commands are under [Steps](#steps), and the offline test scope is in [`docs/TESTING.md`](docs/TESTING.md).

Four things to know before you start:

- **Snapshot date and versions (as of 18 September 2026).** This chapter folder was committed on 2026-09-18 (the bundled snapshot header marks 2026-09); exact execution dates, Azure regions, and full training durations of the book runs are not recorded (only the Part 8 FSDP log prints `3.37s/it` at step 2 of 10). [`requirements.txt`](requirements.txt) lists 9 unpinned packages (`torch`, `transformers`, `datasets`, `peft`, `trl`, `bitsandbytes`, `accelerate`, `deepspeed`, `flash-attn`).
- **Hardware and offline boundary.** Book experiments ran on Azure GPU VMs (NVIDIA A100 80 GB / H100, as stated in the [book folder's README](../README.md); Part 8 DeepSpeed ran on host `h1002gpu`, and Part 5 GaLore ran on a single H100). Running the 16 offline unit tests needs only the Python 3 standard library with no GPU, network, or Hugging Face access.
- **Snippet state and local adapter prerequisites.** [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) and [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) expect a caller-loaded `model` variable. Both §5.2.4 distributed DPO scripts expect a pre-trained local SFT LoRA adapter (`./adapter/` in [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) and `./SFT_LoRA/` in [`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py)).
- **Known discrepancies left untouched in the source files.** Printed-book filenames and YAML spacing were already corrected in §5.2.4 (`deepspeed_dpo.py`, `fsdp_qlora_dpo.py`, and `num_processes: 2`). Three source discrepancies remain verbatim in the companion files and are documented rather than altered: (1) [`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) writes `70.6B × 2 = 141.2B` bytes as `≈ 122.5GiB`, whereas $141.2 \times 10^9 / 1024^3 \approx 131.50\text{ GiB}$; (2) [`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) uses `torch.float16` alongside `mixed_precision: fp16` in [`5.2.4_distributed_dpo/config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml), yet passes `bf16=True, fp16=False` to `DPOConfig`, and `config_fsdp.yaml` keeps `fsdp_use_orig_params: False` (commented `# 修正为true`) while the script sets `use_orig_params=True`; (3) `deepspeed_dpo.py` passes `tokenizer=tokenizer` to `DPOTrainer` while `fsdp_qlora_dpo.py` passes `processing_class=tokenizer`.

## Results

Four results, in the order of the work:

1. [Section 5.1 and 5.3 memory estimation formulas](#result-1-section-51-and-53-memory-estimation-formulas): [`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) collects 10 formulas (3 for §5.1 training activations with coefficients 34 and 5 plus `C_LoRA`, and 7 for §5.3 inference with activation coefficients 32 and 4, KV cache, and group-quantization metadata), including the 70.6B BF16 example of 141.2B bytes (printed as `122.5GiB`; exact binary conversion `131.50 GiB`).
2. [Section 5.2.3 single-node memory optimization trio](#result-2-section-523-single-node-memory-optimization-trio): 3 files pair PEFT LoRA rank stepping from `r=8` to `r=16` (`lora_alpha=32`, `target_modules=["q_proj", "v_proj"]`), Hugging Face `model.gradient_checkpointing_enable()`, and DeepSpeed ZeRO Stage 3 with both parameter and optimizer CPU offload (`pin_memory: true`).
3. [Section 5.2.4 distributed DPO with DeepSpeed ZeRO-3 and Accelerate FSDP](#result-3-section-524-distributed-dpo-with-deepspeed-zero-3-and-accelerate-fsdp): 5 files under `5.2.4_distributed_dpo/` train 4-bit NF4 QLoRA DPO on `Qwen/Qwen2.5-72B-Instruct` over `mlabonne/orpo-dpo-mix-40k` (`test_size=0.01`, `set_seed(1234)`, `beta=0.1`, `max_steps=10`, `pad_token_id=151655`), contrasting DeepSpeed ZeRO-3 (`bf16`, `flash_attention_2`, `gas=16`, `mseqlen=512`, `lr=1e-5`, 100 MiB buckets `104857600`, 1 MiB persistence `1048576`) against Accelerate FSDP (`FULL_SHARD`, `num_processes: 2`, `eager`, `gas=1`, `mseqlen=32`, `lr=1e-6`).
4. [Bundled snapshot VRAM budget, step-2 logs, and adapter-quantization tradeoffs](#result-4-bundled-snapshot-vram-budget-step-2-logs-and-adapter-quantization-tradeoffs): [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) budgets 70B DPO on 8 × H100 (640 GB total; 140 GB policy + 140 GB reference = 280 GB or 43.75%, plus 280 GB AdamW = 560 GB, leaving 80 GB), logs step 2 of 10 for DeepSpeed (`loss: 0.6914`) and FSDP (`43,802` examples, `210,534,400` trainable parameters, `loss: 0.6931`, `3.37s/it`, `logits/rejected: nan`), ranks 4 LoRA merge strategies by perplexity (`3.55` unmerged to `4.33` merged + bitsandbytes 4-bit), and records 5 single-H100 Mistral-7B GaLore runs (peak `87 GB` at rank 1024, step-50 loss `0.825400`, step-100 loss `0.71`).

Where they come from: results 1, 2, and 3 come from static inspection, JSON/YAML validation, and isolated offline execution of the 9 companion files committed on 2026-09-18, checked by [`tests/test_offline.py`](tests/test_offline.py) and documented in [`docs/TESTING.md`](docs/TESTING.md); result 4 comes from the saved Part 5 and Part 8 records in [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) (2026-09 snapshot of [`Deep-Learning/LLM-Fine-Tuning-and-Alignment`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment)).

### Result 1: Section 5.1 and 5.3 memory estimation formulas

[`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) preserves 10 formulas printed as code blocks in Sections 5.1 and 5.3.

| Formula group | Book section | Verified coefficients and expressions |
|---|---|---|
| Training activations & LoRA parameters (3 formulas) | §5.1 | single-layer elements `(34 × seq_len × batch_size × hidden_dim) + (5 × num_heads × seq_len × batch_size)`; half-precision bytes multiply by `2`; `C_LoRA = L × r × (in_features + out_features)` |
| Inference weight & activation memory (4 formulas) | §5.3 | total VRAM `= model parameters + activations + KV cache`; `706亿 (70.6B) × 2 bytes (BF16) = 141.2B` bytes (printed `≈ 122.5GiB`, exact `131.50 GiB`); single-layer inference activation `2 × (32 × seq_len × batch_size × hidden_dim + 4 × num_heads × seq_len × batch_size)` |
| KV cache & quantization overhead (3 formulas) | §5.3 | `KV cache = 2 × L × B × H × S × D × bytes_per_element`; weight memory (GB) `= params × bit_width ÷ 8`; group metadata (GB) `= params (billions) × 32 ÷ group_size ÷ 8` |

Verbatim excerpt from [`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt):

```text
C_LoRA = L × r × (in_features + out_features)
模型所需显存 = 706亿(70.6B)×2字节(BF16)= 141.2B 字节≈ 122.5GiB
KV缓存显存占用 = 2 × L × B × H × S × D × bytes_per_element
```

Limits: the file is a formula sheet rather than executable code; the printed `70.6B × 2 = 141.2B` bytes line states `≈ 122.5GiB`, whereas dividing `141.2 × 10^9` by `1024^3` gives `131.50 GiB`.

### Result 2: Section 5.2.3 single-node memory optimization trio

Section 5.2.3 packages three standalone building blocks for lowering single-node fine-tuning memory before scaling across multiple GPUs.

| Technique (§5.2.3) | File | Verified settings |
|---|---|---|
| PEFT LoRA rank stepping | [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) | `TaskType.CAUSAL_LM`, `inference_mode=False`, `lora_alpha=32`, `target_modules=["q_proj", "v_proj"]`; first attaches `r=8`, then re-instantiates `get_peft_model` with `r=16` |
| Activation checkpointing | [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) | enables gradient checkpointing on a Hugging Face model via `model.gradient_checkpointing_enable()` |
| DeepSpeed ZeRO-3 CPU offload | [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) | `zero_optimization.stage = 3`, `offload_param = {"device": "cpu", "pin_memory": true}`, `offload_optimizer = {"device": "cpu", "pin_memory": true}` |

Verbatim [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json):

```json
{
  "zero_optimization": {
    "stage": 3,
    "offload_param": {
      "device": "cpu",
      "pin_memory": true
    },
    "offload_optimizer": {
      "device": "cpu",
      "pin_memory": true
    }
  }
}
```

Limits: no measured GPU memory log for §5.2.3 is stored in this folder; both Python listings expect a caller-instantiated `model` and are verified offline via stub `peft` and `model` objects in [`tests/test_offline.py`](tests/test_offline.py).

### Result 3: Section 5.2.4 distributed DPO with DeepSpeed ZeRO-3 and Accelerate FSDP

Section 5.2.4 provides two complete multi-GPU QLoRA DPO configurations for `Qwen/Qwen2.5-72B-Instruct` on `mlabonne/orpo-dpo-mix-40k` (`train_test_split(test_size=0.01)`, 99% train / 1% eval, `set_seed(1234)`, `pad_token="<|image_pad|>"`, `pad_token_id=151655`, `padding_side='right'`, 4-bit `nf4` double quantization, dual adapters `adapter_name="DPO"` + frozen `adapter_name="reference"`, `beta=0.1`, `eval_steps=2`, `logging_steps=2`, `save_steps=5`, `max_steps=10`, `warmup_ratio=0.1`, `lr_scheduler_type="linear"`, `max_prompt_length=512`).

| Configuration item (§5.2.4) | DeepSpeed ZeRO-3 ([`deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) + [`deepspeed_config.json`](5.2.4_distributed_dpo/deepspeed_config.json)) | Accelerate FSDP ([`fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) + [`config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml)) |
|---|---|---|
| Distributed backend & config | ZeRO Stage 3 (`overlap_comm=true`, `contiguous_gradients=true`, `reduce_bucket_size=104857600` [100 MiB], `stage3_prefetch_bucket_size=104857600`, `stage3_param_persistence_threshold=1048576` [1 MiB]) | FSDP `FULL_SHARD`, `TRANSFORMER_BASED_WRAP`, `BACKWARD_PRE`, `fsdp_cpu_ram_efficient_loading: true`, `SHARDED_STATE_DICT`, `num_machines: 1`, `num_processes: 2` |
| Precision & attention | `torch.bfloat16`, `bf16=True` (script + JSON), `attn_implementation='flash_attention_2'` | `torch.float16` + `model.to(torch.float16)` + YAML `mixed_precision: fp16`, `attn_implementation='eager'`; `DPOConfig` sets `bf16=True, fp16=False` |
| Batch, sequence & optimizer | `bs=1`, `gas=16`, `mseqlen=512`, `lr=1e-5`, `optim="adamw_torch"`, `gradient_checkpointing_enable(use_reentrant=True)` | `bs=1`, `gas=1`, `mseqlen=32`, `lr=1e-6`, `optim="adamw_hf"`, `max_grad_norm=1.0`, `report_to="none"` |
| Adapter path, output & trainer API | `sft_adapter="./adapter/"`, `output_dir="./DPO"`, `DPOTrainer(..., tokenizer=tokenizer)`, calls `trainer.save_model(output_dir)` | `sft_adapter="./SFT_LoRA/"`, `output_dir="/workspace/DPO_LoRA"`, `DPOTrainer(..., processing_class=tokenizer)`, omits `trainer.save_model` |
| Launch command ([`run.sh`](5.2.4_distributed_dpo/run.sh)) | `deepspeed deepspeed_dpo.py` | `accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py` |

Limits: `fsdp_qlora_dpo.py` also defines unused local variables `lora_alpha = 16`, `lora_dropout = 0.0`, `lora_r = 4` (the loaded SFT adapter provides its own config), mixes `torch.float16` / YAML `fp16` with `DPOConfig(bf16=True, fp16=False)`, and sets `use_orig_params=True` in code while `config_fsdp.yaml` keeps `fsdp_use_orig_params: False` with comment `# 修正为true`. Offline tests verify syntax, config validity, and both `process(row)` formatters without a GPU.

### Result 4: Bundled snapshot VRAM budget, step-2 logs, and adapter-quantization tradeoffs

The bundled snapshot [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) provides the hardware reasoning, step-2 distributed DPO logs, LoRA merge/quantization benchmark, and GaLore full fine-tuning logs cited alongside Chapter 5.

In Part 8, training a 70B model with DPO on 8 × H100 (640 GB VRAM total) needs about 140 GB for the policy model plus 140 GB for the reference model (280 GB, 43.75% of VRAM) and another 280 GB for 16-bit AdamW states (560 GB subtotal), leaving only 80 GB for activations and gradients. Using the pre-trained SFT LoRA adapter for `Qwen/Qwen2.5-72B-Instruct` (`r=16`, `lora_alpha=16`, `lora_dropout=0.05`, 7 target projection modules, `adapter_model.safetensors` size `842,289,128` bytes), Part 8 records step 2 of 10 (20%) for both backends:

```text
# DeepSpeed ZeRO-3 (host h1002gpu, step 2/10, 20%)
{'loss': 0.6914, 'grad_norm': 3.3615094645372428, 'learning_rate': 8.888888888888888e-06, 'rewards/chosen': 0.0, 'rewards/rejected': 0.0, 'rewards/accuracies': 0.0, 'rewards/margins': 0.0, 'logps/chosen': -536.0, 'logps/rejected': -532.0, 'logits/chosen': 0.1, 'logits/rejected': 0.0, 'epoch': 0.0}

# Accelerate FSDP (Num examples = 43,802, Trainable params = 210,534,400, 2/10 [00:07<00:26, 3.37s/it])
{'loss': 0.6931, 'grad_norm': 0.0, 'learning_rate': 8.888888888888888e-07, 'rewards/chosen': 0.0, 'rewards/rejected': 0.0, 'rewards/accuracies': 0.0, 'rewards/margins': 0.0, 'logps/chosen': 0.0, 'logps/rejected': 0.0, 'logits/chosen': 0.1, 'logits/rejected': nan, 'epoch': 0.0}
```

Part 5 compares 4 LoRA/QLoRA adapter merge and quantization strategies by perplexity (PPL):

| Adapter deployment strategy (Part 5) | Method | Perplexity (PPL) |
|---|---|---:|
| Do not merge adapter | 4-bit base model + 16-bit adapter | 3.55 |
| Merge without quantization | Merge into 16-bit weights | 3.60 |
| Merge then AWQ quantization | Merge -> 16-bit -> AWQ 4-bit | 3.88 |
| Merge then bitsandbytes quantization | Merge -> bitsandbytes 4-bit (not recommended) | 4.33 |

Part 5 also records 5 GaLore full fine-tuning runs of Mistral-7B (`7,241,732,096` trainable parameters) on a single H100 over `openassistant-guanaco` (baseline Mistral-7B BS=8 VRAM: `~22.5 GB` for `galore_adamw_8bit_layerwise`, `~30 GB` at rank 128 and `~35 GB` at rank 512 for `galore_adamw_8bit`):

| Experiment (Part 5) | Batch size | Learning rate | Optimizer | Rank and recorded outcome |
|---|---:|---:|---|---|
| 1 | 128 | `1e-5` | `galore_adamw_8bit_layerwise` | rank 512; suboptimal loss curve |
| 2 | 64 | `2e-5` | `galore_adamw_8bit_layerwise` | rank 512; slight improvement, still suboptimal |
| 3 | 128 | `1e-5` | `galore_adamw_8bit` | rank 512; ideal training curve |
| 4 | 128 | `1e-5` | `galore_adamw_8bit` | rank 1024; peak `87 GB` VRAM without OOM, loss `0.825400` at step 50 and `0.71` at step 100, validation overfits |
| 5 | 128 | `1e-6` | `galore_adamw` | rank 1024, `weight_decay=0.05`, `warmup_ratio=0.2`; best, mitigates overfitting |

Limits: the snapshot logs stop at step 2 of 10 (`20%`) rather than full convergence; the FSDP log ran with `Total train batch size = 1` (the Part 8 snippet right above the FSDP run shows `num_processes: 1`) and recorded `logits/rejected: nan` and `grad_norm: 0.0`; Part 5 does not list the model or dataset used for the 4-strategy PPL table, and snapshot images link to the original repository folder.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| §5.2.3 single-node snippets (LoRA rank stepping, activation checkpointing, ZeRO-3 CPU offload) in your own training script (step 2) | not recorded | not recorded: this folder stores no §5.2.3 log | no price: no VM size recorded |
| §5.2.4 data preparation in both scripts: load `mlabonne/orpo-dpo-mix-40k`, split it 99% / 1% with `test_size=0.01`, format it with `process(row)` | not recorded; it runs inside each DPO script before training | not recorded: the FSDP log shows only its result, `Num examples = 43,802` | no price: no VM size recorded |
| §5.2.4 DeepSpeed ZeRO-3 4-bit QLoRA DPO of `Qwen/Qwen2.5-72B-Instruct`, `max_steps=10` (snapshot Part 8, `deepspeed fsdp+QLoRA_deepspeed.py`) | host `h1002gpu`, from the shell prompt of the launch command; GPU model, GPU count and VM size not recorded | not recorded: the log stops at 20% (step 2 of 10) and prints no time | no price: no VM size recorded |
| §5.2.4 Accelerate FSDP 4-bit QLoRA DPO of `Qwen/Qwen2.5-72B-Instruct`, `max_steps=10` (snapshot Part 8, `accelerate launch --config_file config_fsdp.yaml fsdp+QLoRA.py`) | not recorded: the launch command shows no host, and the other prompts on that page read `YOUR-VM`; GPU model and VM size not recorded | 7 seconds for the first 2 of 10 steps at `3.37s/it` (`2/10 [00:07<00:26, 3.37s/it]`); the log ends there, so the time of the whole training is not recorded | no price: no VM size recorded |
| Snapshot Part 5: perplexity of 4 adapter merge and quantization strategies | not recorded | not recorded | no price: no VM size recorded |
| Snapshot Part 5: 5 GaLore full fine-tuning runs of Mistral-7B on `openassistant-guanaco` | 1 × H100 ("a single H100" on that page); the VM size is not recorded | not recorded in this folder: the page's training screenshots are stored outside it | no price: the VM size is not recorded |
| Offline tests (step 1) | local machine; measured on Windows with Python 3.13.17 | under 1 second: `Ran 16 tests in 0.030s`, 0.2 s wall clock | no Azure charge |

Where these come from: the only duration this folder records is the progress bar of the Part 8 FSDP log in [`projects/LLM-Fine-Tuning-and-Alignment/README.md`](projects/LLM-Fine-Tuning-and-Alignment/README.md); its `00:26` is the bar's estimate for the 8 steps left, not a measured time. The same page gives the host `h1002gpu` in the prompt of the DeepSpeed launch command, `Num examples = 43,802` in the FSDP log, and "a single H100" for the GaLore runs of Part 5. The chapter's scripts, configs and formula notes, and the rest of that page, record no other duration, GPU count or VM size. The offline-test time was measured on 8 December 2026 by running the step 1 command. No row has a price: this folder names a GPU model but no Azure VM size or region, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read on 8 December 2026) applies. The table leaves out model, dataset and adapter downloads, model loading, evaluation, storage, network and idle VM time, which this folder does not record.

## Book Listings and Project Snapshots

All 9 companion code, configuration, and formula files retain their printed-book paths (with the two filename fixes noted below):

| Section | File | Description |
|---|---|---|
| 5.1/5.3 | [`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) | Training activation and inference VRAM estimation formulas |
| 5.2.3 | [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) | PEFT LoRA starting setup (`r=8`) and rank stepping (`r=16`) |
| 5.2.3 | [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) | Enabling Activation Checkpointing on a Transformers model |
| 5.2.3 | [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) | DeepSpeed ZeRO Stage 3 + CPU offload configuration |
| 5.2.4 | [`5.2.4_distributed_dpo/deepspeed_config.json`](5.2.4_distributed_dpo/deepspeed_config.json) | DeepSpeed ZeRO-3 training configuration (`deepspeed_config.json`) |
| 5.2.4 | [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) | Qwen2.5-72B + QLoRA + DeepSpeed ZeRO-3 DPO training script |
| 5.2.4 | [`5.2.4_distributed_dpo/config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml) | Accelerate FSDP configuration (`config_fsdp.yaml`) |
| 5.2.4 | [`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) | Qwen2.5-72B + QLoRA + FSDP DPO training script |
| 5.2.4 | [`5.2.4_distributed_dpo/run.sh`](5.2.4_distributed_dpo/run.sh) | Launch commands for both distributed DPO setups |

Snapshot of the `david-share` project cited in Chapter 5 (saved under `projects/` as of 2026-09; images link back to the original folder):

| Folder | Section | Content | Original location |
|---|---|---|---|
| [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) | §5.2.4 | Full guide covering DeepSpeed ZeRO-3 and FSDP distributed DPO training, LoRA merge/quantization, and GaLore | [`Deep-Learning/LLM-Fine-Tuning-and-Alignment`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment) |

Differences from the printed text:

- §5.2.4 `config_fsdp.yaml`: the printed `num_processes:2` lacks a space (invalid YAML); fixed to `num_processes: 2`.
- §5.2.4: `deepspeed.py` would shadow the `deepspeed` package, so it is renamed `deepspeed_dpo.py`; `fsdp+QLoRA.py` becomes `fsdp_qlora_dpo.py` (see [`5.2.4_distributed_dpo/run.sh`](5.2.4_distributed_dpo/run.sh)).

## Steps

These steps run the offline test suite locally and then launch the GPU optimization snippets and distributed DPO scripts.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | fetch this chapter and run the 16 offline unit tests | `git clone`, `python -m unittest discover -s tests -v` | seconds |
| 2 | NVIDIA GPU VM | install the 9 Python dependencies and apply §5.2.3 snippets inside a model script | `pip install -r requirements.txt` | not recorded |
| 3 | multi-GPU NVIDIA VM | run §5.2.4 distributed DPO with DeepSpeed ZeRO-3 or Accelerate FSDP | `cd 5.2.4_distributed_dpo`, `deepspeed deepspeed_dpo.py` or `accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py` | not recorded (Part 8 FSDP logged `3.37s/it` at step 2 of 10) |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, network, or Hugging Face account is required.
- **GPU training environment (Steps 2 and 3).** A Linux NVIDIA GPU VM with CUDA toolkit matching `torch` and `flash-attn` (book experiments ran on Azure A100 80 GB / H100, see the [book folder's README](../README.md); Part 8 DeepSpeed ran on `h1002gpu`).
- **Model, dataset, and SFT LoRA adapter (Step 3).** Access to Hugging Face Hub for `Qwen/Qwen2.5-72B-Instruct` and `mlabonne/orpo-dpo-mix-40k`, plus a pre-trained SFT LoRA adapter placed at `./adapter/` for `deepspeed_dpo.py` or `./SFT_LoRA/` for `fsdp_qlora_dpo.py` (and a writable `/workspace/DPO_LoRA` or updated `output_dir`).
- **Bundled snapshot reference.** Open [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) for the Part 5 GaLore/LoRA write-up and Part 8 `adapter_config.json` and log walkthrough.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization
cd Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization
python -m unittest discover -s tests -v
```

The test command needs no GPU or network access and ends with:

```text
Ran 16 tests in <n>s

OK
```

### 2. Install dependencies and apply Section 5.2.3 optimizations

```bash
pip install -r requirements.txt
```

Embed [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) (`r=8` -> `r=16`, `lora_alpha=32`, `target_modules=["q_proj", "v_proj"]`) and [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) (`model.gradient_checkpointing_enable()`) into a training script that already loads a Hugging Face causal LM `model`, and pass [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) to `TrainingArguments(deepspeed=...)` or `deepspeed` CLI when CPU offloading parameters and optimizer states.

### 3. Run Section 5.2.4 distributed DPO training

From `5.2.4_distributed_dpo/` (with `./adapter/` ready for DeepSpeed or `./SFT_LoRA/` ready for FSDP), run one of the two commands from [`5.2.4_distributed_dpo/run.sh`](5.2.4_distributed_dpo/run.sh):

```bash
cd 5.2.4_distributed_dpo
deepspeed deepspeed_dpo.py
accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py
```

In the 2026-09 snapshot (Part 8), a working run prints a TRL metrics dictionary every 2 steps (`logging_steps=2`, `max_steps=10`), such as `'loss': 0.6914, 'grad_norm': 3.3615094645372428` under DeepSpeed ZeRO-3, and saves checkpoints every 5 steps (`save_steps=5`).

### If a step stops

| You see | Do |
|---|---|
| `NameError: name 'model' is not defined` in [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) or [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) | load a Hugging Face causal LM into `model` first (these two files are chapter snippets) |
| Import conflict or `AttributeError` when running the printed filename `deepspeed.py` | use [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) instead so the script does not shadow the `deepspeed` package |
| YAML parser error on `num_processes:2` | use [`5.2.4_distributed_dpo/config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml), which already fixes the space to `num_processes: 2` |
| FlashAttention build or runtime error in [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) | switch `attn_implementation` from `'flash_attention_2'` to `'sdpa'` (as noted in the script comment) or `'eager'` |
| CUDA Out-of-Memory (OOM) during 72B DPO training | reduce `bs`, `gas`, or `mseqlen` (commented in `deepspeed_dpo.py`), or enable ZeRO-3 CPU offload from [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) |
| `HFValidationError` or `OSError` loading `./adapter/` or `./SFT_LoRA/` | point `sft_adapter` to an existing local SFT LoRA adapter directory (or Hugging Face repo ID) trained on `Qwen/Qwen2.5-72B-Instruct` |
| `logits/rejected: nan` or `grad_norm: 0.0` in [`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) | align precision across `compute_dtype`, `config_fsdp.yaml`, and `DPOConfig` (use consistent `bf16` on A100/H100 instead of mixing `float16` with `bf16=True`), and set `fsdp_use_orig_params: true` in `config_fsdp.yaml` |
| `TypeError: DPOTrainer.__init__() got an unexpected keyword argument 'tokenizer'` (or `'processing_class'`) | match the keyword to your installed `trl` version: older `trl` expects `tokenizer=tokenizer` (`deepspeed_dpo.py`), newer `trl` expects `processing_class=tokenizer` (`fsdp_qlora_dpo.py`) |
| Warning `The following columns in the evaluation set don't have a corresponding argument in FullyShardedDataParallel.forward and have been ignored` | safe to ignore per the message; `DPOTrainer` drops unused raw dataset columns (`source`, `question`) during evaluation |
