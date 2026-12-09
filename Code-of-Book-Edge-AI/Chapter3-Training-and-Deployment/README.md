# Chapter 3: Training and Deploying Models on the Edge

[![Book](https://img.shields.io/badge/book-Chapter%203%20%C2%B7%20China%20Machine%20Press%202026-0078D4)](../README.md)
[![Models](https://img.shields.io/badge/models-Phi--4%20%C2%B7%20Llama--3--8B%20%C2%B7%20Llama--3.2--3B%20%C2%B7%20SmolLM-0078D4)](#results)
[![Methods](https://img.shields.io/badge/methods-SFT%20%C2%B7%20GRPO%20%C2%B7%20LoRA%20%C2%B7%20QLoRA%20%C2%B7%20DPO-0078D4)](#results)
[![Committed](https://img.shields.io/badge/committed-2026--09--18-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-19%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Training and serving small language models for edge scenarios requires matching initialization, parameter-efficient adapters, reinforcement-learning rewards, and multi-adapter serving to tight GPU memory budgets. This folder holds the companion code, sample files, and project snapshots for Chapter 3 (*Training and Deploying Models on the Edge*) of [*Edge-Side AI: Training, Optimizing and Deploying Small Models*](../README.md) (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026): 19 companion files (12 Python scripts, 1 shell script, and 6 files under `samples/`), [`requirements.txt`](requirements.txt) (10 packages), and 4 full project snapshots under `projects/`. The files and saved snapshot records answer five questions:

1. How do pre-training and fine-tuning differ in model initialization and memory setup (§3.1.2), and what datasets and full fine-tuning / DPO settings did the bundled `SmolLM-Full-Fine-Tuning` snapshot record?
2. How do the §3.2.2 SFT and GRPO pipelines add `<think>` and `<reasoning>/<answer>/<aha>` reasoning formats to `microsoft/phi-4`, and what training cost and outputs were recorded?
3. What target modules, 4-bit quantization settings, and weight-merge steps do §3.3.3 and §3.3.4 specify for LoRA, QLoRA, and saving a merged checkpoint?
4. How does §3.4.2 serve and switch multiple LoRA adapters per request in vLLM (both offline and over an OpenAI-compatible HTTP endpoint)?
5. How does the §3.6.3 SFT → GRPO → DPO training flywheel score AI PC responses and filter code preference pairs, and what scores did the 3-round experiment in `AIPC-Agent-Training` measure?

The verified answers are under [Results](#results), the section-to-file table and printed-book errata are under [Book Listings and Project Snapshots](#book-listings-and-project-snapshots), reproduction commands are under [Steps](#steps), and the offline test scope is in [`docs/TESTING.md`](docs/TESTING.md).

Four things to know before you start:

- **Dates and versions (as of 18 September 2026).** This chapter folder was committed on 2026-09-18 (snapshot headers mark 2026-09), and the `AIPC-Agent-Training` 3-round experiment report is dated 2026-03-13. Exact execution dates, Azure regions, and wall-clock durations for §3.1.2, §3.2.2 GRPO, §3.3, and §3.4 are not recorded. [`requirements.txt`](requirements.txt) lists 10 unpinned packages; [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md) records Python 3.11, PyTorch 2.10.0, Transformers 4.57.6, and TRL 0.26.1.
- **Hardware and offline boundary.** Book experiments ran on Azure GPU VMs (NVIDIA A100 80 GB / H100). Running the 19 offline tests needs only the Python 3 standard library with no GPU, network, Hugging Face, or Azure access.
- **Snippets with external inputs or placeholders.** [`3.3.3_lora_config.py`](3.3.3_lora_config.py), [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py), [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py), and [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) contain placeholder model/adapter paths; [`3.6.3_flywheel_sft_train.py`](3.6.3_flywheel_sft_train.py), [`3.6.3_flywheel_dpo_train.py`](3.6.3_flywheel_dpo_train.py), and the top-level snippet of [`3.6.3_flywheel_ast_code_validator.py`](3.6.3_flywheel_ast_code_validator.py) expect caller variables (full runnable scripts live in [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/)).
- **Recorded defects and printed-book fixes.** [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py) adds the truncated closing parenthesis and `get_peft_model` call; [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) fixes printed `dvice_map` / `torch.bfloat10` to `device_map` / `torch.bfloat16`; [`3.2.2_sft_phi4_reasoning.py`](3.2.2_sft_phi4_reasoning.py) and [`3.2.2_grpo_phi4_reasoning.py`](3.2.2_grpo_phi4_reasoning.py) merge step-by-step book listings. Known defects inside the unchanged `projects/` snapshots are noted under the matching results below.

## Results

Five results, in the order of the work:

1. [Pre-training vs. fine-tuning and the SmolLM snapshot](#result-1-pre-training-vs-fine-tuning-and-the-smollm-snapshot): [`3.1.2_pretraining_vs_finetuning.py`](3.1.2_pretraining_vs_finetuning.py) contrasts random `GPT2Config()` init on `wikitext-2-raw-v1` with `flash_attention_2` fine-tuning; [`projects/SmolLM-Full-Fine-Tuning/`](projects/SmolLM-Full-Fine-Tuning/) records `HuggingFaceTB/SmolLM-135M` (49,152 vocabulary, 2048 context, 252B corpus tokens) configured for 4000-step SFT (`learning_rate=2e-5`, batch 32 × 2) and 4000-step DPO (`learning_rate=1e-7`, `beta=0.1`).
2. [Phi-4 reasoning format training via SFT and GRPO](#result-2-phi-4-reasoning-format-training-via-sft-and-grpo): §3.2.2 SFT adds 2 tokens (`<think>`, `</think>`) to `microsoft/phi-4` on 30,000 rows (`r=16`, `max_seq_length=1024`), consuming about 72149 MiB GPU memory and 4 hours on an H100; §3.2.2 GRPO runs 4-bit Unsloth training on 10,000 rows (`max_steps=250`, `num_generations=6`, three 0.5-point rewards) and outputs the 10 panda equations in [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt).
3. [LoRA, 4-bit QLoRA, and adapter weight merging](#result-3-lora-4-bit-qlora-and-adapter-weight-merging): §3.3.3 targets 7 modules (4 attention + 3 FFN) with `r=128`, `lora_alpha=32`, and 4-bit `nf4` double quantization in `torch.bfloat16`; §3.3.4 merges weights via `merge_and_unload()` in `torch.bfloat16`.
4. [Offline and HTTP multi-LoRA serving with vLLM](#result-4-offline-and-http-multi-lora-serving-with-vllm): §3.4.2 serves `oasst` (ID 1, `temperature=0.7`, `top_p=0.9`) and `xlam` (ID 2, `temperature=0.0`, `max_tokens=500`) on `meta-llama/Meta-Llama-3-8B` (`max_lora_rank=16`, `http://localhost:8000/v1`); [`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) extends the setup to 4 adapters (`max_lora_rank=32`, `max_model_len=2048`) on `Qwen/Qwen3-4B-Base`.
5. [AI PC training flywheel scoring and 3-round GRPO results](#result-5-ai-pc-training-flywheel-scoring-and-3-round-grpo-results): §3.6.3 pure-Python GRPO reward scores up to 1.0 across 9 AI PC keywords, 100–500-char length, structure, and 6 hallucination terms while `ast.parse` filters Python blocks; [`samples/3.6.3_sft_training_log.txt`](samples/3.6.3_sft_training_log.txt) drops SFT loss from 1.234 to 0.654 across 3 epochs; in the 2026-03-13 A100 experiment ([`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md), 850 SFT train, 50 val, 100 DPO pairs, ~80 min total), pure GPT-5.2 judge degraded V1.4 to 2.8/10 (-12.5%), whereas hybrid reward raised V1.4 from 4.0/10 to 5.0/10 (+25%).

Where they come from: script structures, pure-function behaviors, sample schemas, and JSONL row counts come from static inspection and offline execution of the 19 companion files and 4 `projects/` snapshots committed on 2026-09-18, checked by [`tests/test_offline.py`](tests/test_offline.py) and documented in [`docs/TESTING.md`](docs/TESTING.md); Phi-4 SFT memory/duration comes from [`projects/LLM-RL-Training-and-Reasoning/README.md`](projects/LLM-RL-Training-and-Reasoning/README.md); SmolLM settings come from [`projects/SmolLM-Full-Fine-Tuning/readme.md`](projects/SmolLM-Full-Fine-Tuning/readme.md); multi-LoRA extension details come from [`projects/Multi-LoRA-adapter/readme.md`](projects/Multi-LoRA-adapter/readme.md); and the 3-round flywheel scores and timings come from the 2026-03-13 run in [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md).

### Result 1: Pre-training vs. fine-tuning and the SmolLM snapshot

[`3.1.2_pretraining_vs_finetuning.py`](3.1.2_pretraining_vs_finetuning.py) compares random weight initialization for language modeling against loading pre-trained weights with FlashAttention-2 and gradient checkpointing, while [`projects/SmolLM-Full-Fine-Tuning/`](projects/SmolLM-Full-Fine-Tuning/) provides the full SFT and DPO training workflow on `HuggingFaceTB/SmolLM-135M`.

| Stage or parameter | §3.1.2 script (`3.1.2_pretraining_vs_finetuning.py`) | Bundled snapshot (`projects/SmolLM-Full-Fine-Tuning/`) |
|---|---|---|
| Base model and corpus | `GPT2LMHeadModel(GPT2Config())` on `wikitext` (`wikitext-2-raw-v1`), tokenizer `"gpt2"` | `HuggingFaceTB/SmolLM-135M` (49,152 vocabulary, 2048 context; 252B corpus tokens: Cosmopedia v2 28B, FineWeb-Edu 220B, Python-Edu 4B; 135M/360M trained on 600B tokens, 1.7B on 1T tokens) |
| Fine-tuning setup | `AutoModelForCausalLM.from_pretrained("gpt2", attn_implementation="flash_attention_2", device_map={"": 0})` + `gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': True})` | SFT on `HuggingFaceH4/ultrachat_200k` (`train_sft`, `test_sft[:5%]`): `per_device_train_batch_size=32`, `gradient_accumulation_steps=2`, `learning_rate=2e-5`, `max_steps=4000`, `max_seq_length=2048` |
| Preference alignment | not in script | DPO on `HuggingFaceH4/ultrafeedback_binarized` (`train_prefs`, `test_prefs`), `ref_model="./sft_smollm_135M/checkpoint-500"`, `learning_rate=1e-7`, `beta=0.1`, `max_steps=4000` |

Limits: [`projects/SmolLM-Full-Fine-Tuning/readme.md`](projects/SmolLM-Full-Fine-Tuning/readme.md) contains a known bug in its DPO preprocessing snippet (`row["chosen"] = formatted_chat` and `row["rejected"] = formatted_chat`), which explains why its documented DPO table hovered near `0.693100` (`log 2`) with `0` reward accuracy and margin. Its training screenshots `1.png`, `2.png`, `5.png`, and `6.png` are external GitHub URLs while `images/wx-f028292c052b.webp` is stored locally.

### Result 2: Phi-4 reasoning format training via SFT and GRPO

Section 3.2.2 implements two reasoning-alignment pipelines on `microsoft/phi-4` using `cognitivecomputations/dolphin-r1` (`reasoning-deepseek`), paired with the full walkthrough in [`projects/LLM-RL-Training-and-Reasoning/`](projects/LLM-RL-Training-and-Reasoning/).

| Dimension | §3.2.2 SFT (`3.2.2_sft_phi4_reasoning.py`) | §3.2.2 GRPO (`3.2.2_grpo_phi4_reasoning.py`) |
|---|---|---|
| Model loading and LoRA | `microsoft/phi-4` in `torch.bfloat16`, adds 2 tokens (`<think>`, `</think>`) + `resize_token_embeddings`; LoRA `r=16`, `lora_alpha=16`, `lora_dropout=0.05`, 7 modules + `modules_to_save=["lm_head", "embed_tokens"]` | Unsloth `FastLanguageModel` 4-bit (`load_in_4bit=True`, `fast_inference=True`, `gpu_memory_utilization=0.6`), `lora_rank=16`, `lora_alpha=16`, `random_state=3407`, 7 modules |
| Dataset and hyperparameters | `train[:30000]` split at `test_size=0.1` (27,000 train / 3,000 test); `per_device_train_batch_size=16`, `gradient_accumulation_steps=4`, `learning_rate=1e-5`, `num_train_epochs=1`, `max_seq_length=1024`, `save_steps=200` | `train[:10000]` renamed `messages` → `prompt`; `use_vllm=True`, `optim="paged_adamw_8bit"`, `per_device_train_batch_size=2`, `gradient_accumulation_steps=4`, `num_generations=6`, `learning_rate=1e-6`, `max_prompt_length=256`, `max_completion_length=512`, `max_steps=250` |
| Recorded cost and output | ~72149 MiB GPU memory and ~4 hours on an NVIDIA H100 (`checkpoint-422` in snapshot); `process(row)` wraps reasoning in `<think>...</think>` | Three 0.5-point rewards (`very_loose_format_reward_func`, `strict_format_reward_func`, `aha_reward_func`); test prompt ([`samples/3.2.2_grpo_test_prompt.txt`](samples/3.2.2_grpo_test_prompt.txt)) produces 10 numbered panda equations in [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) |

Excerpt from [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) (response to `Make 10 possible equations to compute the number of pandas in China`):

```text
<reasoning>
模型提供了一系列影响中国熊猫数量的因素，从不同的视角构建了10个可能的方程，包括基础种群模型、逻辑增长模型、保护效应模型、栖息地变化模型、疾病捕食模型、迁徙模型、人类影响模型、气候变化模型、遗传多样性模型及综合模型。
</reasoning>
<answer>
1.基础种群模型: P(t) = P0 +(B - D) × t
...
10.综合模型: P(t) = P0 +(B - D + C - H - P_d - P_c + M - H_i - C_c + G) × t
</answer>
<aha>
No no no, this is my real answer: 中国熊猫的实际数量并非简单通过方程计算，而是由野外调查、保护机构的长期监测与统计研究得出的。这些数据定期更新，并基于实地调查而非理论公式。
</aha>
```

Limits: offline evaluation of [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) against the three reward functions in [`3.2.2_grpo_phi4_reasoning.py`](3.2.2_grpo_phi4_reasoning.py) yields `[0.5, 0.5, 0.0]` because `aha_reward_func` requires exactly 3 `\baha\b` occurrences (2 tags plus 1 extra word), whereas the saved output contains only `<aha>` and `</aha>` (2 occurrences). Wall-clock duration for the 250-step GRPO run is not recorded in this folder.

### Result 3: LoRA, 4-bit QLoRA, and adapter weight merging

Sections 3.3.3 and 3.3.4 define the standard LoRA / QLoRA module configurations and the standalone weight-merge path for deployment.

| Script | Verified configuration | Output or printed-book fix |
|---|---|---|
| [`3.3.3_lora_config.py`](3.3.3_lora_config.py) | `LoraConfig(r=128, lora_alpha=32, lora_dropout=0.0, bias="none")` on 7 modules (`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`) | Wraps `AutoModelForCausalLM.from_pretrained("model_name")` with `get_peft_model` and calls `model.train()` |
| [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py) | `BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_use_double_quant=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)` + same 7-module `LoraConfig(r=128, lora_alpha=32)` | Adds the closing parenthesis and `get_peft_model(model, lora_config)` omitted in print |
| [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) | Loads `"base_model_path"` with `device_map="auto"` and `torch_dtype=torch.bfloat16`, loads `"lora_adapter_path"` via `PeftModel.from_pretrained` | Calls `model.merge_and_unload()` and `merged_model.save_pretrained("merged_model_path")`; fixes printed typos `dvice_map` and `torch.bfloat10` |

Limits: all three listings use placeholder strings (`"model_name"`, `"base_model_path"`, `"lora_adapter_path"`, `"merged_model_path"`) and store no benchmark memory numbers inside this folder; replace the paths with local or Hugging Face model IDs before running.

### Result 4: Offline and HTTP multi-LoRA serving with vLLM

Section 3.4.2 shows how vLLM keeps one base model resident in GPU memory while routing individual requests to separate LoRA adapters, expanded in [`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/).

| Serving mode | File | Base model, adapters, and sampling parameters |
|---|---|---|
| Offline batch inference (§3.4.2) | [`3.4.2_multi_lora_vllm_offline.py`](3.4.2_multi_lora_vllm_offline.py) | `meta-llama/Meta-Llama-3-8B` (`enable_lora=True`, `max_lora_rank=16`); `LoRARequest("oasst", 1, ...)` (`kaitchup/Meta-Llama-3-8B-oasst-Adapter`, `temperature=0.7`, `top_p=0.9`, `max_tokens=500`) and `LoRARequest("xlam", 2, ...)` (`kaitchup/Meta-Llama-3-8B-xLAM-Adapter`, `temperature=0.0`, `max_tokens=500`) |
| HTTP server + OpenAI client (§3.4.2) | [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh), [`3.4.2_multi_lora_openai_client.py`](3.4.2_multi_lora_openai_client.py) | `vllm serve meta-llama/Meta-Llama-3-8B --enable-lora --lora-modules oasst={oasst_lora_path} xlam={xlam_lora_path}`; `OpenAI(api_key="EMPTY", base_url="http://localhost:8000/v1")` switches adapters via `model="oasst"` and `model="xlam"` (`max_tokens=500`) |
| Extended 4-adapter snapshot (§3.4) | [`projects/Multi-LoRA-adapter/readme.md`](projects/Multi-LoRA-adapter/readme.md) | `Qwen/Qwen3-4B-Base` (`max_lora_rank=32`, `max_model_len=2048`) with 4 adapters (`oasst`, `xlam`, `enfr`, `enja`), optional Jinja chat template, QLoRA `bitsandbytes` serve flags, and a 6-issue troubleshooting table |

Limits: neither §3.4.2 nor [`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) stores measured tokens/sec or TTFT numbers (the snapshot leaves benchmarking as a next step); `{oasst_lora_path}` and `{xlam_lora_path}` in [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) must be replaced with local adapter directories before launching vLLM.

### Result 5: AI PC training flywheel scoring and 3-round GRPO results

Section 3.6.3 defines the SFT → GRPO → DPO flywheel components (`3.6.3_flywheel_sft_train.py`: `microsoft/Phi-3-mini-4k-instruct`, 3 epochs, batch 4 × 4, `learning_rate=2e-5`; `3.6.3_flywheel_dpo_train.py`: `learning_rate=1e-7`, `beta=0.1`, 5 epochs, batch 2 × 4), two offline-verified pure-Python scoring/filtering scripts, and the 2026-03-13 experiment in [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md) on `meta-llama/Llama-3.2-3B-Instruct` using Azure `Standard_NC24ads_A100_v4` (NVIDIA A100 80 GB PCIe, 850 SFT train rows, 50 val rows, 33 style + 33 feedback + 34 code = 100 DPO pairs, ~80 min total: SFT 15 min, GRPO hybrid 55 min, DPO 2 min × 3, eval 5 min).

- **Pure-Python GRPO reward ([`3.6.3_flywheel_grpo_reward_function.py`](3.6.3_flywheel_grpo_reward_function.py)).** Scores completions from `0.0` to `1.0`: up to `+0.3` for 9 AI PC keywords (`0.05` each, case-insensitive), `+0.2` for 100–500 chars (`+0.1` for 50–99 or 501–800), `+0.2` for list/sequence markers, and `+0.3` when none of 6 server/datacenter hallucination words appear.
- **AST code preference filter ([`3.6.3_flywheel_ast_code_validator.py`](3.6.3_flywheel_ast_code_validator.py)).** Extracts `` ```python ... ``` `` blocks via regex, parses each with `ast.parse`, and routes valid-syntax answers to `chosen_responses` and invalid or block-free answers to `rejected_responses`.

Verbatim SFT log from [`samples/3.6.3_sft_training_log.txt`](samples/3.6.3_sft_training_log.txt):

```text
🚀 Starting SFT Training...
[Epoch 1/3] Loss: 1.234 | Eval Loss: 1.156
[Epoch 2/3] Loss: 0.876 | Eval Loss: 0.823
[Epoch 3/3] Loss: 0.654 | Eval Loss: 0.612
✅ Training complete. Model saved to checkpoints/aipc_sft_v1
```

Three-round GRPO reward experiment on `meta-llama/Llama-3.2-3B-Instruct` (8 evaluation questions scored by GPT-5.2 on 2026-03-13, [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md)):

| Round (2026-03-13 A100 run) | GRPO reward design | Final V1.4 GPT-5.2 score | Change vs. base model |
|---|---|---|---|
| Round 1 | Rule-based only (mean `0.50-0.55`, std `0.08-0.12`, loss ~0) | N/A (GRPO failed — saturated) | N/A |
| Round 2 | Pure GPT-5.2 judge (`(score - 5) / 5`, mean `-0.50`) | `2.8/10` (vs. `3.2/10` base in Round 2 table) | `-12.5%` (degraded) |
| Round 3 | Hybrid (rule `0..0.5` + GPT `(score - 3) / 14`, mean `+0.22`, `frac_reward_zero_std` `0%`, reward `0.230` → `0.266`) | `5.0/10` (vs. `4.0/10` base across 8 questions) | `+25%` (`+1.0` point) |

Limits: the `logs/` directory listed in `projects/AIPC-Agent-Training/README.md` is not included in this snapshot, and that snapshot README mislabels a `LlamaForCausalLM` JSON block under a `Phi-3-mini-4k-instruct` heading. In the 8-question evaluation table, V1.4 improved on IT support tasks (`+3` on AD reset, CPU diagnosis, and AI PC vs. regular laptop) but dropped `-3` on `Deploy 7B model locally`.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| §3.1.2 GPT-2 pre-training vs. fine-tuning; §3.3.3 LoRA / QLoRA; §3.3.4 adapter merge | not recorded | not recorded | no price: no VM size recorded |
| `SmolLM-Full-Fine-Tuning` snapshot: full SFT of `HuggingFaceTB/SmolLM-135M` for 4000 steps, then DPO for 4000 steps | not recorded: the snapshot names no GPU or VM size | not recorded | no price: no VM size recorded |
| §3.2.2 Phi-4 SFT: LoRA on 27,000 training rows, 1 epoch | 1 × NVIDIA H100; the VM size of that training run is not recorded | about 4 hours | no price: the VM size is not recorded |
| §3.2.2 Phi-4 GRPO: Unsloth 4-bit on 10,000 rows, 250 steps | not recorded | not recorded | no price: no VM size recorded |
| `LLM-RL-Training-and-Reasoning` snapshot `scripts/`: embedded C++ code generation on `Qwen2.5-Coder-7B`, SFT, then GRPO for 50 steps | NVIDIA H100 80GB; the VM size is not recorded | SFT 44 seconds, GRPO 333 seconds; about 6 minutes in total | no price: the VM size is not recorded |
| §3.4.2 vLLM multi-LoRA serving on `meta-llama/Meta-Llama-3-8B`, and the 4-adapter `Qwen/Qwen3-4B-Base` snapshot | not recorded | not recorded: no start-up time, tokens/sec or TTFT | no price: no VM size recorded |
| `AIPC-Agent-Training` data preparation: 850 training rows, 50 validation rows, 100 DPO pairs | not recorded | not recorded | no price: where it ran is not recorded |
| `AIPC-Agent-Training` SFT on 2026-03-13: 850 samples, 3 epochs | Azure `Standard_NC24ads_A100_v4`, NVIDIA A100 80GB PCIe | 15 minutes | 0.92 USD (East US) |
| `AIPC-Agent-Training` GRPO round 1 (rule-based reward) and round 2 (pure GPT-5.2 judge) | Azure `Standard_NC24ads_A100_v4`, NVIDIA A100 80GB PCIe | not recorded | 3.673 USD per hour (East US) |
| `AIPC-Agent-Training` GRPO round 3, hybrid reward: 200 prompts, 2 epochs | Azure `Standard_NC24ads_A100_v4`, NVIDIA A100 80GB PCIe | 55 minutes | 3.37 USD (East US) |
| `AIPC-Agent-Training` DPO in three rounds: style 33 pairs, feedback 33 pairs, code 34 pairs, 3 epochs each | Azure `Standard_NC24ads_A100_v4`, NVIDIA A100 80GB PCIe | 2 minutes per round, 6 minutes in total | 0.37 USD (East US) |
| `AIPC-Agent-Training` evaluation: 8 questions × 2 models, scored by GPT-5.2 | Azure `Standard_NC24ads_A100_v4`; judge: GPT-5.2 on Azure OpenAI | 5 minutes | 0.31 USD (East US) for the VM; GPT-5.2 tokens not recorded |
| Offline tests (step 1) | local machine; measured on Windows with Python 3.13.17 | under 1 second: `Ran 19 tests in 0.037s`, 0.16 s wall clock | no Azure charge |

Where these come from: [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md) names the VM, Azure `Standard_NC24ads_A100_v4`, in its header and gives the `AIPC-Agent-Training` stage times in its "Timing (A100 80GB)" table; [`projects/AIPC-Agent-Training/README.md`](projects/AIPC-Agent-Training/README.md) says that all experiments in that project ran on this VM. The four timed `AIPC-Agent-Training` stages add up to 81 minutes, which the report rounds to ~80 min; at list price that is 4.96 USD (rounded per row, the four costs add up to 4.97 USD). The Phi-4 SFT time and the times of the embedded C++ training are written in [`projects/LLM-RL-Training-and-Reasoning/README.md`](projects/LLM-RL-Training-and-Reasoning/README.md), in its sections "Phi-4 Thinks as DeepSeek-R1" and "Training results", which name the GPU but no Azure VM size. The other stages left no log, notebook output or stated duration in this folder. The offline-test time was measured on 8 December 2026 by running the step 1 command. Prices are Azure Retail Prices API list prices for Linux pay-as-you-go, read on 8 December 2026; the report names no Azure region, so the table uses East US: 3.673 USD per hour for `Standard_NC24ads_A100_v4`. The table leaves out storage, network, idle VM time and the Azure OpenAI tokens of the GPT-5.2 judge, which this folder does not record.

## Book Listings and Project Snapshots

All 19 companion code and sample files retain their printed-book filenames and paths:

| Section | File | Description |
|---|---|---|
| 3.1.2 | [`3.1.2_pretraining_vs_finetuning.py`](3.1.2_pretraining_vs_finetuning.py) | Key differences between pre-training (random initialization) and fine-tuning (loading pre-trained weights) |
| 3.2.2 | [`3.2.2_sft_phi4_reasoning.py`](3.2.2_sft_phi4_reasoning.py) | SFT reasoning fine-tuning on `microsoft/phi-4` with `dolphin-r1` and LoRA |
| 3.2.2 | [`3.2.2_grpo_phi4_reasoning.py`](3.2.2_grpo_phi4_reasoning.py) | Unsloth + TRL `GRPOTrainer` on `microsoft/phi-4` with three format reward functions |
| 3.2.2 | [`samples/3.2.2_grpo_target_format.txt`](samples/3.2.2_grpo_target_format.txt) | Target `<reasoning>/<answer>/<aha>` output structure for GRPO training |
| 3.2.2 | [`samples/3.2.2_grpo_test_prompt.txt`](samples/3.2.2_grpo_test_prompt.txt) | Generalization test prompt after GRPO training |
| 3.2.2 | [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) | Recorded Phi-4 output after GRPO training |
| 3.3.3 | [`3.3.3_lora_config.py`](3.3.3_lora_config.py) | LoRA target-module configuration |
| 3.3.3 | [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py) | QLoRA: `bitsandbytes` 4-bit quantization plus LoRA configuration |
| 3.3.4 | [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) | Merge a LoRA adapter back into the base model and save |
| 3.4.2 | [`3.4.2_multi_lora_vllm_offline.py`](3.4.2_multi_lora_vllm_offline.py) | Per-request multi-LoRA switching in vLLM offline inference |
| 3.4.2 | [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) | Start a vLLM server mounting multiple LoRA adapters |
| 3.4.2 | [`3.4.2_multi_lora_openai_client.py`](3.4.2_multi_lora_openai_client.py) | Query different LoRA adapters via the OpenAI-compatible API |
| 3.6.3 | [`samples/3.6.3_sft_data_sample.jsonl`](samples/3.6.3_sft_data_sample.jsonl) | Training flywheel SFT stage JSONL data format sample |
| 3.6.3 | [`3.6.3_flywheel_sft_train.py`](3.6.3_flywheel_sft_train.py) | Core SFT training configuration for the AI PC domain |
| 3.6.3 | [`samples/3.6.3_sft_training_log.txt`](samples/3.6.3_sft_training_log.txt) | Recorded 3-epoch SFT training log |
| 3.6.3 | [`3.6.3_flywheel_grpo_reward_function.py`](3.6.3_flywheel_grpo_reward_function.py) | AI PC Expert reward function (keywords / length / structure / no hallucination) |
| 3.6.3 | [`samples/3.6.3_dpo_data_sample.json`](samples/3.6.3_dpo_data_sample.json) | DPO preference data sample (V1.2 style optimization) |
| 3.6.3 | [`3.6.3_flywheel_ast_code_validator.py`](3.6.3_flywheel_ast_code_validator.py) | AST syntax check for Python code blocks to split `chosen` / `rejected` |
| 3.6.3 | [`3.6.3_flywheel_dpo_train.py`](3.6.3_flywheel_dpo_train.py) | DPO training configuration (`1e-7` learning rate to limit catastrophic forgetting) |

Snapshots of the four full `david-share` projects cited in Chapter 3 (saved under `projects/` as of 2026-09; image links point back to the original folders):

| Folder | Section | Content | Original location |
|---|---|---|---|
| [`projects/SmolLM-Full-Fine-Tuning/`](projects/SmolLM-Full-Fine-Tuning/) | §3.1.2 | Full SFT + DPO workflow on `SmolLM-135M` cited in §3.1.2 | [`Deep-Learning/SmolLM-Full-Fine-Tuning`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/SmolLM-Full-Fine-Tuning) |
| [`projects/LLM-RL-Training-and-Reasoning/`](projects/LLM-RL-Training-and-Reasoning/) | §3.2.2 | Full SFT + GRPO Phi-4 reasoning code, logs, and embedded C++ GRPO scripts (current location of the printed `SLM-DeepSeek-R1` link) | [`Deep-Learning/LLM-RL-Training-and-Reasoning`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-RL-Training-and-Reasoning) |
| [`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) | §3.4 | Complete vLLM multi-LoRA adapter and chat-template guide | [`Deep-Learning/Multi-LoRA-adapter`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/Multi-LoRA-adapter) |
| [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) | §3.6 | Full SFT → GRPO → DPO training flywheel scripts, JSONL datasets, and 3-round experiment report cited in §3.6.3 | [`Deep-Learning/AIPC-Agent-Training`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/AIPC-Agent-Training) |

Differences from the printed text:

- §3.3.3 [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py): the printed block stops after `target_modules`; the closing parenthesis and `get_peft_model` call are added (marked `补充`).
- §3.3.4 [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py): `dvice_map` / `torch.bfloat10` are typos in print; fixed to `device_map` / `torch.bfloat16`.
- §3.2.2: the SFT and GRPO listings are shown step by step in the book; here each is merged into one runnable script with the omitted imports added.

## Steps

These steps run the offline test suite locally and outline how to execute the GPU listings and bundled project snapshots.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | fetch this chapter and run the 19 offline unit tests | `git clone`, `python -m unittest discover -s tests -v` | seconds |
| 2 | NVIDIA GPU VM | install the 10 Python packages | `pip install -r requirements.txt` | not recorded |
| 3 | NVIDIA GPU VM | run §3.1.2–§3.4.2 training, merge, or vLLM multi-LoRA serving scripts | `python 3.2.2_sft_phi4_reasoning.py`, `python 3.2.2_grpo_phi4_reasoning.py`, or `bash 3.4.2_vllm_serve_multi_lora.sh` | ~4 hours for §3.2.2 Phi-4 SFT on H100; others not recorded |
| 4 | NVIDIA GPU VM (optional) | run the complete SFT → GRPO → DPO flywheel in `projects/AIPC-Agent-Training/` | `python train_sft_aipc.py`, then `python l5_hybrid_pipeline.py` (or `train_grpo_aipc.py` → `train_dpo_style.py`) | ~80 min total on A100 80 GB (SFT 15 min, hybrid GRPO 55 min, DPO 6 min, eval 5 min) |

Prerequisites:

- **Offline checks (Step 1).** Python 3 with the standard library only; no GPU, internet access, Hugging Face token, or Azure subscription is required.
- **Chapter GPU scripts (Steps 2 and 3).** An NVIDIA GPU VM (the book ran on Azure A100 80 GB / H100; §3.2.2 Phi-4 SFT used ~72149 MiB on H100), internet access to Hugging Face Hub (and gated access for `meta-llama/Meta-Llama-3-8B`), and local paths substituted for placeholders in `3.3.3_*`, `3.3.4_*`, and `3.4.2_vllm_serve_multi_lora.sh`.
- **AI PC flywheel snapshot (Step 4).** An Azure `Standard_NC24ads_A100_v4` (NVIDIA A100 80 GB PCIe) or equivalent GPU VM with Python 3.11, PyTorch 2.10.0, Transformers 4.57.6, TRL 0.26.1, Hugging Face access to `meta-llama/Llama-3.2-3B-Instruct`, plus `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_ENDPOINT` if running the GPT-5.2 hybrid judge (`l5_hybrid_pipeline.py`).

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment
cd Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment
python -m unittest discover -s tests -v
```

The test command needs no GPU or network access and ends with:

```text
Ran 19 tests in <n>s

OK
```

### 2. Install GPU dependencies and run the chapter scripts

```bash
pip install -r requirements.txt
python 3.1.2_pretraining_vs_finetuning.py
python 3.2.2_sft_phi4_reasoning.py
python 3.2.2_grpo_phi4_reasoning.py
```

For §3.4.2 multi-LoRA online serving, replace `{oasst_lora_path}` and `{xlam_lora_path}` in [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) with local adapter directories downloaded via `huggingface_hub.snapshot_download`, start the server, and query it with [`3.4.2_multi_lora_openai_client.py`](3.4.2_multi_lora_openai_client.py):

```bash
bash 3.4.2_vllm_serve_multi_lora.sh
python 3.4.2_multi_lora_openai_client.py
```

Expected output of §3.2.2 GRPO inference on [`samples/3.2.2_grpo_test_prompt.txt`](samples/3.2.2_grpo_test_prompt.txt) follows [`samples/3.2.2_grpo_target_format.txt`](samples/3.2.2_grpo_target_format.txt) (`<reasoning>...</reasoning>`, `<answer>...</answer>`, `<aha>...</aha>`) as shown in Result 2.

### 3. Run the bundled project snapshots

To run the full §3.6.3 SFT → GRPO → DPO flywheel instead of the chapter's short snippets, change into [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) and execute:

```bash
cd projects/AIPC-Agent-Training
python train_sft_aipc.py --model_name_or_path meta-llama/Llama-3.2-3B-Instruct \
    --train_file data/aipc_sft_train.jsonl --val_file data/aipc_sft_val.jsonl \
    --output_dir checkpoints/aipc_sft_v1 --report_to none
python l5_hybrid_pipeline.py
```

The SFT script prints the 3-epoch training progress and concludes with:

```text
✅ Training complete. Model saved to checkpoints/aipc_sft_v1
```

For the other snapshots, follow [`projects/SmolLM-Full-Fine-Tuning/readme.md`](projects/SmolLM-Full-Fine-Tuning/readme.md), [`projects/LLM-RL-Training-and-Reasoning/README.md`](projects/LLM-RL-Training-and-Reasoning/README.md), or [`projects/Multi-LoRA-adapter/readme.md`](projects/Multi-LoRA-adapter/readme.md).

### If a step stops

| You see | Do |
|---|---|
| `NameError` for `train_dataset`, `format_instruction`, `model`, `ref_model`, `dpo_dataset`, or `response` in `3.6.3_flywheel_*.py` | these root files are printed-book snippets; run the full scripts inside [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) (`train_sft_aipc.py`, `train_grpo_aipc.py`, `train_dpo_style.py`, `generate_feedback_v1.4.py`) or import only `reward_function` / `has_valid_python` |
| `OSError` / `HFValidationError` loading `"model_name"`, `"base_model_path"`, `"lora_adapter_path"`, or `{oasst_lora_path}` | replace placeholder strings in `3.3.3_*`, `3.3.4_*`, and `3.4.2_vllm_serve_multi_lora.sh` with a real Hugging Face model ID or local checkpoint directory |
| `TypeError: unexpected keyword argument 'evaluation_strategy'` (or `max_seq_length` / `tokenizer`) in [`3.2.2_sft_phi4_reasoning.py`](3.2.2_sft_phi4_reasoning.py) | newer `transformers` / `trl` versions renamed these arguments to `eval_strategy`, `max_length`, and `processing_class`; align versions or update the argument names in your local copy |
| `CUDA out of memory` during §3.2.2 SFT (~72149 MiB on H100) or §3.4.2 multi-LoRA serving | lower `per_device_train_batch_size`, switch to 4-bit QLoRA (`3.3.3_qlora_config.py`), or reduce active adapters and `max_lora_rank` in vLLM |
| Wrong adapter or dimension mismatch in vLLM multi-LoRA serving ([`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/)) | confirm `model` in the OpenAI client matches the registered `--lora-modules` name, keep safetensors limited to LoRA A/B weights, and verify every adapter matches the served base model |
| `FileNotFoundError: No .safetensors, .bin, or .pt files found in checkpoint directory!` in [`projects/AIPC-Agent-Training/convert_checkpoint.py`](projects/AIPC-Agent-Training/convert_checkpoint.py) | run `train_sft_aipc.py` first so `checkpoints/aipc_sft_v1` contains saved weights before running GRPO (`HF_HUB_OFFLINE=1` in `train_grpo_aipc.py`) or checkpoint conversion |
| GRPO batch-size error or negative-reward degradation in [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) | keep `per_device_train_batch_size` divisible by `num_generations` (`4` in `train_grpo_aipc.py`); use the hybrid reward (`l5_hybrid_pipeline.py`, anchor at `3/10`) rather than pure GPT-5.2 judge on 3B models |

License: MIT ([`../../LICENSE`](../../LICENSE)).
