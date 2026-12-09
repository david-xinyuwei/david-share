# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md) · [中文 README](../README-CN.md)

This page states what each check in `Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization` proves, how the offline tests run, and what requires multi-GPU hardware.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 4 `.py` scripts parse with `ast.parse`; `5.2.4_distributed_dpo/run.sh` invokes `deepspeed_dpo.py` and `fsdp_qlora_dpo.py`; isolated execution of `5.2.3_peft_lora_rank_stepping.py` (`r=8` -> `r=16`, `lora_alpha=32`) and `5.2.3_activation_checkpointing.py` behaves as coded; both `process(row)` functions format `prompt`/`chosen`/`rejected` with trailing `eos_token`; both DeepSpeed JSON configs (or Git LFS pointers) and `config_fsdp.yaml` (including the fixed `num_processes: 2`) are valid; all 10 formulas in `notes/5_memory_estimation_formulas.txt` and `requirements.txt` (9 packages) match the text; `projects/LLM-Fine-Tuning-and-Alignment/` preserves Part 5 and Part 8 records; key numbers, listing links, and test counts in `README.md` and `README-CN.md` match the files | that `deepspeed`, `accelerate`, `bitsandbytes`, `flash-attn`, or `Qwen/Qwen2.5-72B-Instruct` execute live on your GPUs |
| §5.2.3 single-node snippets | `pip install -r requirements.txt` and run inside an existing model training script | NVIDIA GPU VM with `torch`, `transformers`, `peft`, `deepspeed` | LoRA rank stepping, gradient checkpointing, and DeepSpeed ZeRO-3 CPU offload initialize on a real model | target accuracy or exact memory savings for every model architecture |
| §5.2.4 distributed DPO scripts | `cd 5.2.4_distributed_dpo && deepspeed deepspeed_dpo.py` or `accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py` | Multi-GPU NVIDIA VM (book runs used Azure A100 80 GB / H100, see the [book folder's README](../../README.md); Part 8 DeepSpeed ran on `h1002gpu`), Hugging Face access to `Qwen/Qwen2.5-72B-Instruct` and `mlabonne/orpo-dpo-mix-40k`, and a pre-trained local SFT LoRA adapter (`./adapter/` or `./SFT_LoRA/`) | end-to-end 4-bit QLoRA DPO steps execute and update adapter weights on your GPUs | convergence quality beyond `max_steps=10` or numerical stability of the unmodified mixed `fp16`/`bf16` FSDP configuration |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 16 tests in <n>s

OK
```

All 16 tests use only the Python 3 standard library and make no network, GPU, or Hugging Face calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndPureLogic` | 5 | all 4 `.py` scripts exist and parse via `ast.parse`; `5.2.4_distributed_dpo/run.sh` launches `deepspeed_dpo.py` and `fsdp_qlora_dpo.py`; `5.2.3_peft_lora_rank_stepping.py` builds `LoraConfig` with `r=8` then `r=16`, `lora_alpha=32`, and `target_modules=["q_proj", "v_proj"]` under a stub `peft` module; `5.2.3_activation_checkpointing.py` invokes `model.gradient_checkpointing_enable()`; both `deepspeed_dpo.py` and `fsdp_qlora_dpo.py` keep their documented hyperparameters and their isolated `process(row)` helpers format `prompt`, `chosen`, and `rejected` with `eos_token` |
| `TestConfigsAndFormulas` | 5 | `5.2.3_deepspeed_zero3_offload.json` and `5.2.4_distributed_dpo/deepspeed_config.json` parse as valid JSON (or valid Git LFS pointers) with the expected Stage 3, offload, bucket-size, and batch settings; `5.2.4_distributed_dpo/config_fsdp.yaml` fixes `num_processes: 2` and keeps valid YAML spacing; `notes/5_memory_estimation_formulas.txt` holds 10 formulas across §5.1 and §5.3 and checks the `70.6B * 2 = 141.2B` bytes (`131.50 GiB` vs printed `122.5GiB`) arithmetic; `requirements.txt` lists the 9 expected packages |
| `TestProjectSnapshotIntegrity` | 3 | `projects/LLM-Fine-Tuning-and-Alignment/` contains both non-empty Markdown files with the `2026-09` snapshot header and original location link; Part 8 retains the 8 × H100 `640 GB` VRAM budget, `adapter_config.json`, `842289128`-byte adapter listing, DeepSpeed step-2 log (`loss: 0.6914`), and FSDP step-2 log (`43,802` examples, `210,534,400` trainable parameters, `loss: 0.6931`, `3.37s/it`, `logits/rejected: nan`); Part 5 retains the 4 LoRA merge/quantization PPL scores (`3.55`, `3.60`, `3.88`, `4.33`) and Mistral-7B GaLore measurements (`7,241,732,096` params, `22.5 GB` / `30 GB` / `35 GB` / `87 GB`, `0.825400`, `0.71`) |
| `TestEvidenceParity` | 3 | key numbers across §5.1, §5.2.3, §5.2.4, §5.3, and the snapshot appear in both `README.md` and `README-CN.md`; badges and `Ran 16 tests` lines across both READMEs and both testing docs match the discovered test count; all 9 companion listings, `requirements.txt`, and `projects/LLM-Fine-Tuning-and-Alignment/` exist on disk and are linked in both READMEs |

## What the offline tests do not cover

- **Live GPU training and multi-GPU communication.** No CUDA kernels, FlashAttention 2, DeepSpeed ZeRO-3 communication buckets, or PyTorch FSDP sharding are executed offline.
- **Model, adapter, and dataset downloads.** The tests do not fetch `Qwen/Qwen2.5-72B-Instruct`, `mlabonne/orpo-dpo-mix-40k`, or the pre-trained SFT LoRA adapter (`./adapter/` / `./SFT_LoRA/`).
- **End-to-end convergence and numerical stability.** The Part 5 PPL/GaLore figures and Part 8 step-2 training logs come from the saved `2026-09` snapshot; the unmodified precision mismatch in `fsdp_qlora_dpo.py` (`torch.float16` + `config_fsdp.yaml` `fp16` vs `DPOConfig` `bf16=True, fp16=False`) is only verified statically and documented.
