# Phi Model Family: Architecture, 4-Bit Quantization, and Fine-Tuning across Phi-4, Phi-3.5-MoE, Phi-3.5-mini, and Phi-3

[![Models](https://img.shields.io/badge/models-Phi--4%20%C2%B7%20Phi--3.5--MoE%20%C2%B7%20Phi--3.5--mini%20%C2%B7%20Phi--3-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-2x%20H100%2080GB%20%C2%B7%201x%20A100%2080GB-0078D4)](#results)
[![Book](https://img.shields.io/badge/book-Edge--Side%20AI%20Ch.%204-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-16%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Deploying Microsoft's Phi small language models on consumer GPUs or single-node cloud GPUs requires concrete numbers for architecture size, 4-bit weight memory, vLLM throughput, and fine-tuning hardware budgets. This folder documents architecture analysis, 4-bit quantization experiments, and fine-tuning setups across **Phi-4** (`14B`), **Phi-3.5-MoE-instruct** (`41.9B`), **Phi-3.5-mini-instruct** (`3.82B`), and **Phi-3-mini**. It is also the repository folder cited in Chapter 4 §4.2 of *Edge-Side AI: Training, Optimizing and Deploying Small Models* (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026); root filenames (`readme.md`, `README-CN.md`) and `images/` paths stay unchanged for book readers.

Five questions guide this record:

1. How much GPU memory and inference throughput does 4-bit Auto-Round GPTQ quantization deliver for Phi-4 (`14B`) under vLLM?
2. What are Phi-4's architecture parameters, training data and compute scale, and 2-GPU `bf16` full fine-tuning setup?
3. How is Phi-3.5-MoE-instruct (`41.9B`) structured across its `16` experts, and what GPU memory does 4-bit inference or QLoRA require?
4. How does Phi-3.5-mini-instruct (`3.82B`) fine-tune with 4-bit QLoRA on general chat and Python code-instruction datasets?
5. How do BitsAndBytes, GPTQ, and AWQ 4-bit post-training quantization compare on Phi-3-mini, and what loss curve does Phi-3-mini QLoRA produce?

The answers are under [Results](#results). The full legacy walkthrough with every code listing, quantization explanation, and screenshot lives in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); offline test details live in [`docs/TESTING.md`](docs/TESTING.md). To run the offline architecture, memory, and log calculator or follow the GPU listings, see [Steps](#steps).

<img src="images/wx-7e259c30c48f.webp" width="900" alt="Microsoft Phi-4 Technical Report standard benchmark table comparing phi-4 (14B) against phi-3 (14B), Qwen 2.5 (14B and 72B), GPT-4o-mini, Llama-3.3 (70B), Claude 3.5 Sonnet, GPT-4o, and Gemini Pro 1.5 across 12 benchmarks: phi-4 scores 84.8 on MMLU, 56.1 on GPQA, 80.4 on MATH, 82.6 on HumanEval, 82.8 on HumanEval+, and 69.5 average.">

What the figure shows: the official benchmark table from the Microsoft Phi-4 Technical Report, reproduced in [`docs/EXPLANATION.md`](docs/EXPLANATION.md). At `14B` parameters, Phi-4 scores `84.8` on MMLU, `56.1` on GPQA (above GPT-4o at `49.9`), `80.4` on MATH (above GPT-4o at `74.6`), `82.6` on HumanEval, `82.8` on HumanEval+, and `69.5` overall average.

Four things to know before you start:

- **Dates and version snapshot.** The earliest commit in this clone is `2026-06-15`; the original article contains a `2024-10-31` dataset filename (`Phi3.5_20241031_1question.csv`), a `12-22` vLLM log, and `transformers 4.43.3` for Phi-3.5-MoE. All library APIs (`auto_round`, `vllm`, `optimum.gptq`, `autoawq`, `trl`, `peft`, `bitsandbytes`) reflect the state as of those records and have not been updated.
- **Book paths preserved.** Every path printed in Chapter 4 §4.2 (`readme.md`, `README-CN.md`, and `images/`) remains in place; the full original guide is moved intact to [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md).
- **Offline vs GPU scope.** The original folder held prose, code listings, and screenshots with no private dataset files; [`examples/phi_model_specs.py`](examples/phi_model_specs.py) and [`tests/test_offline.py`](tests/test_offline.py) run offline using only the Python standard library to verify all worked parameter, memory, and log arithmetic.
- **Recorded hardware.** Phi-4 quantization, vLLM inference, and full fine-tuning ran on `2× NVIDIA H100 PCIe` (`81,559 MiB` each, Driver `535.161.08`, CUDA `12.2`); Phi-3.5-mini code SFT ran on `1× NVIDIA A100 80GB PCIe` (`81,920 MiB`).

## Results

Five results, in the order of the work:

1. [Phi-4 4-bit Auto-Round GPTQ quantization and vLLM throughput](#result-1-phi-4-4-bit-auto-round-gptq-quantization-and-vllm-throughput): `4`-bit weights load in `8.5107 GB` (`8.51 GiB`) inside an `11.89 GiB` vLLM budget (`2.18 GiB` KV Cache, `715` GPU blocks, `5.59x` concurrency at `2048` tokens), processing `7` prompts (`1152` tokens) in `4.4306` seconds at `260.01` tokens/sec (`1.58` requests/sec).
2. [Phi-4 architecture, training scale, and 2-GPU full fine-tuning](#result-2-phi-4-architecture-training-scale-and-2-gpu-full-fine-tuning): `14B` parameters across `40` layers, `100,352` vocabulary, `16,000`-token context (`RoPE` base `250,000`), `40%` synthetic data mix, `1,920` H100-80G GPUs for `21` days (`9.8T` tokens; `10T` pre-training + `250B` mid-training in the stage summary), and `2`-GPU `bf16` full fine-tuning (`max_length=1024`, `gradient_accumulation_steps=32`).
3. [Phi-3.5-MoE-instruct architecture and single-H100 QLoRA](#result-3-phi-35-moe-instruct-architecture-and-single-h100-qlora): `41.9B` total parameters (`41,873,153,344` exact, `6.6B` active per token) across `32` layers, `hidden_size=4096`, `intermediate_size=6400`, `16` experts (`2` active), and `131,072` max context; `4`-bit QLoRA (`r=16`, `max_seq_length=512`, effective batch `32`) fits on `1` H100 GPU.
4. [Phi-3.5-mini-instruct QLoRA fine-tuning for chat and Python code](#result-4-phi-35-mini-instruct-qlora-fine-tuning-for-chat-and-python-code): `3.82B` model fine-tuned with `4`-bit NF4 QLoRA (`r=16`, `batch_size=32`, `gradient_accumulation_steps=4`, `3` epochs) on `iamtarun/python_code_instructions_18k_alpaca` finishes `393` steps (`checkpoint-393`) and generates a `sum_of_numbers()` function matching the dataset template.
5. [Phi-3-mini 4-bit PTQ methods and QLoRA loss curve](#result-5-phi-3-mini-4-bit-ptq-methods-and-qlora-loss-curve): `4`-bit BitsAndBytes, Optimum GPTQ (`model_seqlen=2048`), and AutoAWQ (`q_group_size=128`, `zero_point=True`) quantize Phi-3-mini, and `4`-bit QLoRA (`batch_size=64`, `3` epochs) on `openassistant-guanaco` drops training loss from `1.269000` (step `100`) to `1.162900` (step `400`) and validation loss from `1.282623` to `1.262569` across steps.

Where they come from: every number, log line, configuration field, and screenshot comes from the original article preserved in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (Chinese: [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md); earliest commit `2026-06-15`, referencing [The Kaitchup Phi-4 guide](https://kaitchup.substack.com/p/phi-4-whats-new-and-how-to-fine-tune) and the [YouTube vLLM demo](https://youtu.be/PGWnwSxyrfs)). Parameter counts, quantization weight footprints, vLLM memory/throughput arithmetic, and loss deltas are recomputed offline by [`examples/phi_model_specs.py`](examples/phi_model_specs.py) and checked by [`tests/test_offline.py`](tests/test_offline.py) (see [`docs/TESTING.md`](docs/TESTING.md)).

### Result 1: Phi-4 4-bit Auto-Round GPTQ quantization and vLLM throughput

Quantizing `microsoft/phi-4` (`14B`, `bfloat16`) with Intel `AutoRound` (`bits=4`, `group_size=128`, `sym=True`, `nsamples=128`, `iters=256`, `batch_size=8`) used `37,640 MiB / 81,559 MiB` on `1× NVIDIA H100 PCIe` (`images/6.png`). Serving the 4-bit checkpoint with vLLM (`Flash Attention` + `MarlinLinearKernel`, `max_model_len=2048`, `gpu_memory_utilization=0.15`) produced the following logged profile and batch throughput (`12-22` run):

```text
INFO 12-22 10:55:34 model_runner.py:1097] Loading model weights took 8.5107 GB
INFO 12-22 10:55:34 worker.py:241] the current vLLM instance can use total_gpu_memory (79.25GiB) x gpu_memory_utilization (0.15) = 11.89GiB
INFO 12-22 10:55:34 worker.py:241] model weights take 8.51GiB; non_torch_memory takes 0.26GiB; PyTorch activation peak memory takes 0.94GiB; the rest of the memory reserved for KV Cache is 2.18GiB.
INFO 12-22 10:55:35 gpu_executor.py:76] # GPU blocks: 715, # CPU blocks: 1310
INFO 12-22 10:55:35 gpu_executor.py:80] Maximum concurrency for 2048 tokens per request: 5.59x
INFO 12-22 10:55:51 model_runner.py:1527] Graph capturing finished in 13 secs, took 0.27 GiB
INFO 12-22 10:55:51 llm_engine.py:446] init engine (profile, create kv cache, warmup model) took 17.27 seconds
Batch size: 7
Total time: 4.4306 seconds
Throughput: 1.58 requests/sec
Total tokens: 1152
Tokens per second: 260.01 tokens/sec
```

<img src="images/1.png" width="900" alt="nvidia-smi output on h1002gpuvm after Phi-4 4-bit vLLM inference: NVIDIA H100 PCIe GPU 0 holds 12726 MiB of 81559 MiB (vLLM process 12714 MiB), Driver 535.161.08, CUDA 12.2.">

| Phi-4 4-bit vLLM metric | Recorded value | Source in project | Condition / limit |
|---|---|---|---|
| Static weight estimate (`14B`, `4`-bit `sym`, `g=128`) | `7.22 GB` (`6.72 GiB`, `4.125` bpp) | `examples/phi_model_specs.py` | Pure `4`-bit weight + `16`-bit scale formula (`BF16` is `28.00 GB`) |
| Loaded checkpoint weights in vLLM | `8.5107 GB` (`8.51 GiB`) | `docs/EXPLANATION.md` vLLM log | Logged model `kaitchup/Phi-4-AutoRound-GPTQ-4bit` (`2` shards) |
| vLLM memory budget / `nvidia-smi` process | `11.89 GiB` / `12,714 MiB` (`12,726 MiB` total) | `docs/EXPLANATION.md`, `images/1.png` | Prose notes `11GB`; `gpu_memory_utilization=0.15` of `79.25 GiB` |
| Batch throughput (`7` bilingual prompts) | `260.01` tokens/sec (`1.58` req/sec) | `docs/EXPLANATION.md` vLLM log | `104` input + `1048` output = `1152` tokens in `4.4306` s (`max_tokens=1024`) |

Limits: the quantization listing saves `phi4-Instruct-AutoRound-GPTQ-4bit`, while the logged vLLM run loaded `kaitchup/Phi-4-AutoRound-GPTQ-4bit`; wall time for the Auto-Round quantization stage itself is not recorded.

### Result 2: Phi-4 architecture, training scale, and 2-GPU full fine-tuning

Phi-4 uses a `40`-layer decoder-only Transformer with full global attention (replacing Phi-3-medium's `2,048`-token sliding window), a `100,352`-token `tiktoken` vocabulary, and mid-training context expansion from `4,096` to `16,000` tokens (`RoPE` base frequency `250,000`). Pre-training and mid-training mix `40%` synthetic data, `20%` code, `15%` web rewrites, `15%` organic web data, and `10%` targeted acquisitions (`13-gram` and `7-gram` decontamination), followed by SFT and DPO with Pivotal Token Search (`PTS`).

| Phi-4 attribute | Recorded specification | Source in project |
|---|---|---|
| Architecture and context | `14B` params, `40` layers, full attention, `4,096` -> `16,000` tokens, `RoPE` `250,000`, `100,352` vocab | `docs/EXPLANATION.md` |
| Pre-training / mid-training scale | `10T` pre-training + `250B` mid-training tokens; GPU section lists `1,920` H100-80G GPUs, `21` days, `9.8T` tokens (`40,320` GPU-days) | `docs/EXPLANATION.md`, `examples/phi_model_specs.py` |
| Full fine-tuning (`accelerate` `MULTI_GPU`) | `2` processes, `bf16`, gradient checkpointing, `AdamW` `lr=5e-4`, `batch_size=1`, `gradient_accumulation_steps=32`, `max_length=1024`, `150` epochs, `pad_token_id=100256` | `docs/EXPLANATION.md` |
| Full fine-tuning GPU VRAM (`2× H100 PCIe`) | GPU 0 `63,208 MiB` (`100%` util), GPU 1 `67,526 MiB` (`94%` util) | `images/8.png` |

<img src="images/8.png" width="900" alt="nvidia-smi output during 2-GPU Phi-4 bf16 full fine-tuning on h1002gpuvm: GPU 0 uses 63208 MiB at 100 percent utilization (331W) and GPU 1 uses 67526 MiB at 94 percent utilization (321W).">

Limits: `docs/EXPLANATION.md` shows inference from `checkpoint-epoch10` (`images/11.png`) on a private CSV (`/root/Phi3.5_20241031_1question.csv`) and does not print a numeric loss table or wall-clock duration for Phi-4 full fine-tuning.

### Result 3: Phi-3.5-MoE-instruct architecture and single-H100 QLoRA

From the `Phi-3.5-MoE-instruct` `config.json` parameters listed in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (`PhiMoEForCausalLM`, `32` layers, `hidden_size=4096`, `intermediate_size=6400`, `32` attention heads, `8` KV heads, `16` local experts with `2` active per token, `vocab_size=32064`, `max_position_embeddings=131072` with `longrope`, SwiGLU experts `w1`/`w2`/`w3`), [`examples/phi_model_specs.py`](examples/phi_model_specs.py) computes `41,873,153,344` total parameters (`41.87B`, reported as `41.9B`) and `6,640,999,744` active parameters per token (`6.64B`, reported as `6.6B`, `15.86%` active). In `bfloat16`, static weights alone require `83.75 GB` (`77.99 GiB`), exceeding a single `80 GB` GPU; 4-bit AWQ (`group_size=128`, `4.15625` bpp) lowers static weights to `21.75 GB` (`20.26 GiB`).

<img src="images/wx-c70a2cccdf05.webp" width="900" alt="The Kaitchup memory and throughput table for Microsoft Phi-3.5-MoE-instruct (41.9B total, 6.6B active) on A100 80GB: Transformers bf16 82.6 GB, Transformers bitsandbytes 4-bit 26.8 GB at 13 tok/s, vLLM bf16 OOM, vLLM AWQ 4-bit 26.5 GB at 36 tok/s, Transformers QLoRA 36.3 GB.">

| Framework or quantization (`Phi-3.5-MoE-instruct`) | Recorded memory (`images/wx-c70a2cccdf05.webp`) | Workload mode | Throughput on A100 80 GB |
|---|---|---|---|
| `Transformers (bfloat16)` | `82.6 GB` | Inference | Exceeds `80 GB` single GPU |
| `vLLM (bfloat16)` | `OOM` | Inference | Not runnable on `1× 80 GB` |
| `Transformers + bitsandbytes (4-bit)` | `26.8 GB` | Inference | `13` tokens/sec |
| `vLLM (AWQ 4-bit)` | `26.5 GB` | Inference | `36` tokens/sec |
| `Transformers + QLoRA (bs=1, lr=1e-4)` | `36.3 GB` | Fine-tuning | Fits on `1× H100` / `80 GB` GPU |

Limits: the table image comes from The Kaitchup (`kaitchup.substack.com`, on A100 80 GB) embedded in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); the article provides the 4-bit NF4 QLoRA listing targeting `k_proj`, `q_proj`, `v_proj`, `o_proj`, `gate_proj`, `down_proj`, `up_proj`, `gate`, `w1`, `w2`, `w3` (`r=16`, `batch_size=1`, `gradient_accumulation_steps=32`, `1` epoch, `max_seq_length=512`) on `timdettmers/openassistant-guanaco`, without a logged loss table.

### Result 4: Phi-3.5-mini-instruct QLoRA fine-tuning for chat and Python code

Alongside `Phi-3.5-MoE-instruct` (`41.9B`) and `Phi-3.5-vision-instruct` (`4.15B`), `docs/EXPLANATION.md` documents two 4-bit NF4 QLoRA (`r=16`, `lora_alpha=16`, `lora_dropout=0.05`, `paged_adamw_8bit`, `lr=1e-4`, `max_seq_length=512`) recipes for `microsoft/Phi-3.5-mini-instruct` (`3.82B`; `7.64 GB` BF16 vs `1.98 GB` 4-bit static weights). On the Python code-instruction run (`1× NVIDIA A100 80GB PCIe`), `images/phi35_sft_gpu.png` and `images/phi35_sft_results.png` capture peak VRAM, step runtime, and loss convergence.

| Phi-3.5-mini QLoRA task | Dataset | Effective batch size | Epochs and steps | Measured outcome (`images/phi35_sft_*.png` & `docs/EXPLANATION.md`) |
|---|---|---|---|---|
| General chat SFT | `timdettmers/openassistant-guanaco` | `32` (`8 × 4`) | `1` epoch (steps not logged) | Config listing only; loss table not recorded |
| Python code SFT | `iamtarun/python_code_instructions_18k_alpaca` (`10%` eval split) | `128` (`32 × 4`) | `3` epochs, `393` steps (`34` min `26` s, `2,069.51` s) | `37,873 MiB` on `1× A100 80GB`; `train_loss=0.716369`; step `25` -> `375` eval loss `0.903497` -> `0.671661`; `checkpoint-393` outputs `sum_of_numbers()` |

<img src="images/phi35_sft_gpu.png" width="900" alt="nvidia-smi output during Phi-3.5-mini coding QLoRA SFT on a single NVIDIA A100 80GB PCIe: 37873 MiB of 81920 MiB used (python process 37464 MiB), 98 percent GPU utilization, 275W.">

<img src="images/phi35_sft_results.png" width="900" alt="Phi-3.5-mini coding QLoRA SFT log: 393 steps in 34 minutes 26 seconds (2069.51 seconds), training loss falling from 1.076400 at step 25 to 0.652200 at step 375, validation loss falling from 0.903497 to 0.671661, final TrainOutput train_loss 0.716369.">

Limits: the inference test prints a working `sum_of_numbers()` function for `1` to `100` (`images/phi35_sft_inference.png`), then continues generating a second Alpaca `Prompt:` block because sampling ran to `max_length=500`.

### Result 5: Phi-3-mini 4-bit PTQ methods and QLoRA loss curve

[`docs/EXPLANATION.md`](docs/EXPLANATION.md) contrasts static vs runtime model states, QAT vs PTQ, and three 4-bit PTQ code implementations on Phi-3-mini, followed by a 4-bit NF4 QLoRA SFT run (`r=16`, `lora_alpha=16`, `per_device_train_batch_size=64`, `per_device_eval_batch_size=4`, `lr=1e-4`, `3` epochs, `max_seq_length=512`) on `timdettmers/openassistant-guanaco`.

| Quantization / SFT method | Target model in listing | Key configuration (`docs/EXPLANATION.md`) | Notes / limits |
|---|---|---|---|
| BitsAndBytes NF4 (`bnb`) | `microsoft/Phi-3-mini-4k-instruct` | `load_in_4bit=True`, `bnb_4bit_quant_type="nf4"`, `bnb_4bit_use_double_quant=True` | Weight-only PTQ; saved as `safetensors` |
| Optimum GPTQ | `microsoft/Phi-3-mini-4k-instruct` | `bits=4` (supports `2`/`3`/`4`/`8`), `dataset="c4"`, `model_seqlen=2048` | Calibration PTQ; duration not recorded |
| AutoAWQ | `microsoft/Phi-3-mini-128k-instruct` | `w_bit=4`, `q_group_size=128`, `zero_point=True`, `version="GEMM"` (`4.15625` bpp) | Group-128 weight PTQ; duration not recorded |
| QLoRA SFT (`trl` `SFTTrainer`) | `microsoft/Phi-3-mini-4k-instruct` | `r=16`, `batch_size=64`, `paged_adamw_8bit`, `3` epochs, `eval_steps=100` | Logged loss drops through step `400` below |

Verbatim QLoRA training log from [`docs/EXPLANATION.md`](docs/EXPLANATION.md):

```text
Step	Training Loss	Validation Loss
100	1.269000	1.282623
200	1.170900	1.269450
300	1.165900	1.263883
400	1.162900	1.262569
```

Limits: hardware type and wall-clock duration for the Phi-3-mini QLoRA run and the three PTQ exports are not recorded in `docs/EXPLANATION.md`.

## Steps

These steps run the offline checks and worked calculations on any machine, then point to the GPU code listings preserved in [`docs/EXPLANATION.md`](docs/EXPLANATION.md).

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | fetch this folder and run the `16` offline unit tests | `git clone`, `python -m unittest discover -s tests` | `< 1` second for tests |
| 2 | your machine | recompute Phi-3.5-MoE parameters, 4-bit memory, and log totals | `python examples/phi_model_specs.py` | `< 1` second |
| 3 | `1× H100` or `A100` `80 GB` GPU (`2× H100` for Phi-4 full SFT) | run the quantization, vLLM, or QLoRA listings from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) | copy the listing for your target model into a local `.py` script | Phi-4 vLLM: `17.27` s init + `4.43` s batch; Phi-3.5-mini code SFT: `34` min `26` s (`393` steps); others not recorded |

Prerequisites:

- **Offline tests and calculator (Steps 1–2).** Python `3.10` or newer (standard library only; no GPU, network, or Azure account required). Tested on Python `3.13`.
- **GPU hardware (Step 3).** `1× H100` or `A100` `80 GB` GPU for Phi-4 Auto-Round quantization (`37,640 MiB` peak), Phi-4 4-bit vLLM inference (`12,726 MiB` total VRAM), Phi-3.5-MoE QLoRA (`36.3 GB`), or Phi-3.5-mini QLoRA (`37,873 MiB`); `2× H100 80 GB` GPUs for Phi-4 `bf16` full fine-tuning (`63,208 MiB` + `67,526 MiB`).
- **Python packages (Step 3, as of the original records).** `torch`, `transformers` (`4.43.3` recorded for Phi-3.5-MoE), `accelerate`, `datasets`, `peft`, `trl`, `bitsandbytes`, `auto_round`, `vllm`, `optimum`, `autoawq`, `pandas`, and `scikit-learn`.
- **Datasets (Step 3).** Public Hugging Face datasets `timdettmers/openassistant-guanaco`, `iamtarun/python_code_instructions_18k_alpaca`, and `c4`. Phi-4 full fine-tuning reads a private local file (`/root/Phi3.5_20241031_1question.csv`) not stored in this repository; provide your own `Question,Answer` CSV.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Phi-Model-Family
cd Deep-Learning/Phi-Model-Family

python -m unittest discover -s tests
```

The test run needs no GPU or network access and ends with:

```text
................
----------------------------------------------------------------------
Ran 16 tests in <n>s

OK
```

### 2. Run the worked parameter, memory, and log calculator

```bash
python examples/phi_model_specs.py
```

Expected output (pass `--json` for structured JSON):

```text
Phi Model Family — Worked Architecture, Memory & Log Checks
Phi-3.5-MoE-instruct: 41,873,153,344 total params (41.87B -> 41.9B), 6,640,999,744 active/token (6.64B -> 6.6B, 15.86%)
Phi-4 (14B) weights:  BF16 28.00 GB (26.08 GiB) | INT4 sym g128 (4.125 bpp) 7.22 GB (6.72 GiB) | logged vLLM weights 8.5107 GB
Phi-3.5-MoE weights:  BF16 83.75 GB (77.99 GiB) | INT4 AWQ g128 (4.15625 bpp) 21.75 GB (20.26 GiB)
Phi-3.5-mini weights: BF16 7.64 GB (7.12 GiB) | INT4 AWQ g128 1.98 GB (1.85 GiB)
Phi-4 vLLM log check: budget 11.89 GiB == sum 11.89 GiB | 104 in + 1048 out = 1152 tokens in 4.4306 s -> 260.01 tokens/sec (1.58 req/sec)
Fine-tuning checks:   Phi-4 data mix 100% | Phi-4 pretrain 40,320 GPU-days | Phi-3 QLoRA step 100->400 val loss 1.282623 -> 1.262569
```

### 3. Run the GPU quantization, vLLM, and fine-tuning listings

All GPU code listings remain verbatim in [`docs/EXPLANATION.md`](docs/EXPLANATION.md):

- **Phi-4 4-bit Auto-Round GPTQ and vLLM inference:** load `microsoft/phi-4`, quantize with `AutoRound(bits=4, group_size=128, sym=True, nsamples=128, iters=256)`, save `format='auto_gptq'`, and serve via `vllm.LLM(..., max_model_len=2048, gpu_memory_utilization=0.15)`. Expect `Loading model weights took 8.5107 GB` and `11.89GiB` vLLM memory budget (Result 1).
- **Phi-4 2-GPU `bf16` full fine-tuning:** configure `accelerate` (`distributed_type: MULTI_GPU`, `num_processes: 2`, `mixed_precision: bf16`), replace `/root/Phi3.5_20241031_1question.csv` with your CSV, and run the training and `checkpoint-epoch10` inference listings.
- **Phi-3.5-MoE / Phi-3.5-mini / Phi-3-mini PTQ and QLoRA:** add top-level imports plus `compute_dtype = torch.bfloat16` and `attn_implementation = "flash_attention_2"` (or `"sdpa"`), then run the corresponding BitsAndBytes, Optimum GPTQ, AutoAWQ, or `SFTTrainer` listing. On `iamtarun/python_code_instructions_18k_alpaca`, expect `393` steps and validation loss near `0.67` at step `375` (Result 4); on `openassistant-guanaco` with Phi-3-mini, expect validation loss `1.282623` -> `1.262569` across steps `100` to `400` (Result 5).

### If a step stops

| You see | Do |
|---|---|
| `Warning: Unable to resolve hostname to a (local) address. Using the loopback address as fallback` (vLLM Gloo log) | Set `GLOO_SOCKET_IFNAME` to the local network interface name before starting vLLM |
| `If out-of-memory error occurs during cudagraph capture` (vLLM log) | Lower `gpu_memory_utilization` or `max_num_seqs`, or pass `enforce_eager=True` / `--enforce-eager` |
| `OOM` loading `Phi-3.5-MoE-instruct` in `bfloat16` on an `80 GB` GPU (`82.6 GB` in `images/wx-c70a2cccdf05.webp`) | Switch to 4-bit quantized inference (`AWQ 4-bit` at `26.5 GB` or `bitsandbytes 4-bit` at `26.8 GB`) or 4-bit QLoRA (`36.3 GB`) |
| `NameError` for `compute_dtype`, `attn_implementation`, `BitsAndBytesConfig`, `LoraConfig`, or `SFTTrainer` | The listings in `docs/EXPLANATION.md` omit top-level imports and helper variables; import `torch`, `datasets`, `transformers`, `peft`, `trl`, `pandas`, `sklearn` and set `compute_dtype` and `attn_implementation` before running |
| `FileNotFoundError` for `/root/Phi3.5_20241031_1question.csv` or `/root/phi4-Instruct-AutoRound-GPTQ-4bit` | Replace the author's `/root/...` paths with your own `Question,Answer` CSV or local quantized checkpoint directory |
| Garbled or non-stopping generation after Phi-4 full fine-tuning | Re-register `additional_special_tokens` (`<|system|>`, `<|user|>`, `<|assistant|>`, `<|endoftext|>`) and call `model.resize_token_embeddings(len(tokenizer))` before inference, as shown in `docs/EXPLANATION.md` |
