# LLM Fine-Tuning and Alignment: SFT, LoRA, QLoRA, GaLore, DPO, Multi-LoRA Serving and Distillation

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD)
[![Chapters: 10 + Guide](https://img.shields.io/badge/Chapters-10%20%2B%20Guide-0078D4)](#purpose)
[![Hardware: A100 · H100 · CPU](https://img.shields.io/badge/Hardware-A100%20%C2%B7%20H100%20%C2%B7%20CPU-0078D4)](#results)
[![Dates: 2024--06 to 2025--05](https://img.shields.io/badge/Dates-2024--06%20to%202025--05-0078D4)](#results)
[![Offline tests: 19 unittest](https://img.shields.io/badge/Offline%20tests-19%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Adapting a pre-trained language model to domain behavior requires choosing across training methods, memory budgets, preference alignment algorithms, serving architectures, and edge formats. This topic hub brings together the full 8-part technical guide ([docs/EXPLANATION.md](docs/EXPLANATION.md)) and 10 chapter projects merged into this folder on 2026-12-07. It is cited in *Edge-Side AI: Training, Optimizing and Deploying Small Models* (China Machine Press, 2026; companion folders in [Code-of-Book-Edge-AI](../../Code-of-Book-Edge-AI/) Chapter 2, Chapter 3, and Chapter 5), so the hub and chapter paths stay fixed. The folder answers 8 questions:

1. How do SFT hyperparameters, the 7 fine-tuning methods (SFT, ReFT, RLHF, DPO, PPO, RLAIF, TPO), QLoRA adapter merge strategies, and GaLore full fine-tuning affect VRAM and perplexity? See [docs/EXPLANATION.md](docs/EXPLANATION.md) Parts 1–5.
2. How does DPO compare with PPO in alignment quality and model memory, and how do DeepSpeed ZeRO-3 and Accelerate FSDP run 72B QLoRA DPO? See [docs/EXPLANATION.md](docs/EXPLANATION.md) Parts 6–8.
3. How do full-parameter SFT and DPO behave on a small model (`SmolLM-135M`) versus single-H100 full SFT of 8B–14B models with Unsloth? See [SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/) and [Unsloth-Full-SFT](Unsloth-Full-SFT/).
4. How do Axolotl (merged vLLM vs Hugging Face Transformers inference) and LLaMA-Factory LoRA+ compare for QLoRA fine-tuning, and how does DenseMixer fix zero-gradient routing in hard Top-K MoE fine-tuning? See [Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/) and [DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/).
5. What throughput, latency, VRAM, and domain specialization do concurrent Multi-LoRA adapters achieve in vLLM, and when are Jinja chat templates needed? See [EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) and [Multi-LoRA-adapter](Multi-LoRA-adapter/).
6. How do persona-driven synthetic data generation and iterative batch-size and sample-size tuning work end to end on Azure OpenAI SFT? See [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/).
7. How much does contrastive fine-tuning of a sentence-embedding bi-encoder improve top-k retrieval recall and MRR for domain RAG? See [Fine-Tuning-Sentence-Embeddings](Fine-Tuning-Sentence-Embeddings/).
8. What speed and perplexity trade-offs come from dynamically loading FP16 GGUF LoRA adapters on CPU with `llama.cpp`, and how does teacher-student knowledge distillation compare with quantization, pruning, and SFT? See [GGUF-LoRA](GGUF-LoRA/) and [Knowledge-Distillation](Knowledge-Distillation/).

Jump to [Results](#results) for the measured findings and tables, to [Steps](#steps) to check out the folder and run the offline tests and runnable chapter pipelines, to [docs/EXPLANATION.md](docs/EXPLANATION.md) for the complete 8-part guide, and to [docs/TESTING.md](docs/TESTING.md) for what the 19 offline tests check.

<img src="images/ext_10.png" width="900" alt="Two-panel comparison diagram titled Fine-Tuning: Reinforcement Learning vs. Supervised Learning. Left panel shows Reinforcement Learning as a closed feedback loop from Agent to Action to Environment returning State and Reward to Agent. Right panel shows Supervised Fine-Tuning as a direct loop from Model to Prediction to Comparison with Label returning Loss and Gradient to Model.">

What the figure shows: the structural difference between online reinforcement-learning alignment (an agent acts on an environment and learns from returned states and rewards) and supervised fine-tuning or offline preference optimization (a model updates directly from labeled targets or static preference pairs via loss and gradients). It is an original explanatory diagram from [docs/EXPLANATION.md](docs/EXPLANATION.md) Part 3.

4 things to know before you start:

- **Dates and consolidation.** Logged runs span `2024-06-30` (Axolotl Phi-3-mini), `2025-04-19` (Unsloth 8B/14B full SFT), and `2025-05-15` (LLaMA-Factory LoRA+); the root guide and the remaining 8 chapters do not record run dates in text (first commit in public repo history: `2026-06-15`; all 10 chapters were merged into this folder unchanged on `2026-12-07`).
- **Book paths preserved.** *Edge-Side AI: Training, Optimizing and Deploying Small Models* (2026) cites this hub (`Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization/`) and 3 merged chapters (`4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice` in Chapter 2; `SmolLM-Full-Fine-Tuning` and `Multi-LoRA-adapter` in Chapter 3). Every chapter subfolder keeps its original filenames and content, except one truncated heading in Fine-Tuning-Tools-Axolotl-LLaMA-Factory, completed on 2026-12-09 (Data now reads Data Parallel (DP)).
- **Point-in-time versions, preview features, and licenses.** Software versions reflect their test dates (`vllm 0.15.1`, `transformers 4.57.6` / `5.1.0`, `Unsloth 2025.3.19`, `torch 2.6.0+cu124`). As of writing, Azure OpenAI DPO in [docs/EXPLANATION.md](docs/EXPLANATION.md) Part 2 was in preview, and [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) fine-tuned GPT-3.5 and GPT-4o. `EXAONE-3.5-2.4B-Instruct` uses the non-commercial EXAONE AI Model License 1.1 - NC.
- **Offline tests and Git LFS.** Running `python -m unittest discover -s tests -v` runs 19 standard-library tests with no GPU or network access. Chapter images and [Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv](Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv) (70,328 bytes) are stored in Git LFS and require `git lfs pull` before binary use.

## Results

8 results, in the order of the work:

1. [SFT hyperparameters, QLoRA merge strategies, and GaLore full fine-tuning](#result-1-sft-hyperparameters-qlora-merge-strategies-and-galore-full-fine-tuning): unmerged 4-bit QLoRA + 16-bit adapter gives `3.55` perplexity vs `3.60` merged 16-bit, `3.88` merged + AWQ 4-bit, and `4.33` merged + BnB 4-bit; GaLore full fine-tuning of Mistral-7B (`7,241,732,096` trainable params) fits in `~22.5` GB with `galore_adamw_8bit_layerwise` and peaked at `87` GB without OOM at rank `1024`.
2. [DPO vs PPO preference alignment and 72B distributed DPO](#result-2-dpo-vs-ppo-preference-alignment-and-72b-distributed-dpo): on TÜLU 2 13B across `14` preference datasets, PPO leads DPO by up to `2.5` percentage points on math and `1.2` points on general tasks (`0.7` overall), while high-quality data adds up to `8%`; for 70B DPO on 8 × H100 (`640` GB), policy + reference weights alone take `280` GB (`43.75%`), and `Qwen2.5-72B-Instruct` QLoRA DPO (`210,534,400` trainable params, `43,802` examples) ran with DeepSpeed ZeRO-3 (`loss 0.6914`) and Accelerate FSDP (`loss 0.6931`, `3.37s/it`).
3. [Full-parameter SFT on SmolLM and single-H100 Unsloth 8B–14B](#result-3-full-parameter-sft-on-smollm-and-single-h100-unsloth-8b14b): `SmolLM-135M` full SFT and DPO logged training loss `0.693100` and validation loss `0.693147`; on 19 April 2025 with Unsloth `2025.3.19` on 1 × `NC40ads_H100_v5` (`93.016` GB) over `939,343` examples (`14,676` steps), `Llama-3.1-8B` used `58%` VRAM (`55485MiB`, `24.44s/it`) and 14B `phi-4` (`14,659,507,200` params, `100.00%`) used `96%` VRAM (`91839MiB`, `58.87s/it`).
4. [Axolotl, LLaMA-Factory LoRA+, and DenseMixer MoE fine-tuning](#result-4-axolotl-llama-factory-lora-and-densemixer-moe-fine-tuning): Axolotl-tuned `Phi-3-mini-4k-instruct` reached `219.90` tokens/s (`11.48` s) merged BF16 on vLLM vs `43.47` (`45.78` s) on HF Transformers and `20.87` (`95.35` s) dynamic BnB + adapter; LLaMA-Factory LoRA+ (`20,971,520` trainable params, `0.2605%`, `222` steps on 15 May 2025) finished in `246.2454` s at `train_loss 0.7428`; DenseMixer routes gradients to all `32` experts (including `28` inactive experts in `gpt-oss-20b` Top-4 routing) and lowered eval loss across A/B runs on `Standard_NC24ads_A100_v4`.
5. [Multi-LoRA serving in vLLM and chat template routing](#result-5-multi-lora-serving-in-vllm-and-chat-template-routing): on `NC40ads_H100_v5` with `vLLM 0.15.1`, 4 rank-`32` `EXAONE-3.5-2.4B-Instruct` adapters (`43.99M` params, `168` MB each, `80` samples, trained `90` steps in `142.3s`–`144.8s` to loss `0.025`–`0.033`) achieved `208.5`–`210.6` tok/s sequential (`12.9ms` TTFT vs `346.3` tok/s / `11.6ms` base), `170.0`–`180.9` tok/s across 5 concurrent models with `0` errors, and `73.2%` prefix-cache hit rate over `140` requests, while resident adapters switch with `≈0` delay without requiring a chat template.
6. [Azure OpenAI synthetic-data SFT in four steps](#result-6-azure-openai-synthetic-data-sft-in-four-steps): synthesizing Q&A with GPT-4o from `argilla/FinePersonas-v0.1` (`21` million personas) and scaling GPT-3.5 SFT from `100` samples (batch `1`) to `500` samples (5 epochs, batch `12`) reached `95%` consistency (`100%` structure, `90%` content, `95%` detail, `100%` style); a GPT-4o SFT reference run of `229,000` tokens at batch size `12` took `41` minutes.
7. [Domain-specific sentence-embedding fine-tuning for RAG](#result-7-domain-specific-sentence-embedding-fine-tuning-for-rag): fine-tuning `all-distilroberta-v1` on `shawhin/ai-job-embedding-finetuning` (`102` test queries, `800`-document `corpus.jsonl` pool) lifted `Hit@1` from `0.275` to `0.598` (`+32` pp), `Hit@3` from `0.392` to `0.775` (`+38` pp), `Hit@10` from `0.529` to `0.892` (`+36` pp), and `MRR@10` from `0.351` to `0.694` (`+0.34`).
8. [CPU GGUF LoRA dynamic loading and knowledge distillation](#result-8-cpu-gguf-lora-dynamic-loading-and-knowledge-distillation): loading a separate FP16 GGUF LoRA on a `q4_0` `Llama-3.2-3B-Instruct` base adds only `3%` perplexity over a merged GGUF while 4-bit quantization speeds base CPU inference from `10.93` to `34.26` tokens/sec (`llama-cli` on `24` CPU threads with dynamic FP16 LoRA ran `28.81` tokens/sec eval, `710.04` ms load); the `20`-epoch TensorFlow distillation demo lowered loss from `1.1607104539871216` to `0.16305921971797943` at `0.78` student accuracy.

Where they come from: results 1 and 2 come from the 8-part guide moved unchanged from the previous root README to [docs/EXPLANATION.md](docs/EXPLANATION.md); results 3 through 8 come from the 10 chapter directories consolidated on 2026-12-07 — [SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/), [Unsloth-Full-SFT](Unsloth-Full-SFT/) (logged 19 April 2025 on `NC40ads_H100_v5`), [Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/) (logged 30 June 2024 and 15 May 2025 on `NC40ads_H100_v5`), [DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/) (`Standard_NC24ads_A100_v4`), [EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) (`NC40ads_H100_v5`, with 4 training JSONL files in [EXAONE-Multi-LoRA-on-Azure/data](EXAONE-Multi-LoRA-on-Azure/data/)), [Multi-LoRA-adapter](Multi-LoRA-adapter/), [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) (Azure OpenAI Service), [Fine-Tuning-Sentence-Embeddings](Fine-Tuning-Sentence-Embeddings/) (with [corpus.jsonl](Fine-Tuning-Sentence-Embeddings/corpus.jsonl) and [rag_compare_report.csv](Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv)), [GGUF-LoRA](GGUF-LoRA/) (`Standard_NC24ads_A100_v4` + CPU `llama.cpp`), and [Knowledge-Distillation](Knowledge-Distillation/). All numbers and data files are checked offline by [docs/TESTING.md](docs/TESTING.md).

### Result 1: SFT hyperparameters, QLoRA merge strategies, and GaLore full fine-tuning

[docs/EXPLANATION.md](docs/EXPLANATION.md) Parts 1–4 walk through SFT batch size, padding/truncation (`padding=True`, `truncation=True`), warmup ratio, `adamw_torch` vs `adamw_8bit` vs `paged_adamw_8bit`, Base vs Instruct SFT (`Meta-Llama-3.1-8B` vs `Meta-Llama-3.1-8B-Instruct` on `timdettmers/openassistant-guanaco`), and a 7-method matrix comparing SFT, ReFT, RLHF, DPO, PPO, RLAIF, and TPO. Part 5 compares 4 QLoRA adapter merge options and 5 GaLore full fine-tuning runs on `Mistral-7B` (`7,241,732,096` trainable parameters, 1 × H100):

| QLoRA merge strategy ([docs/EXPLANATION.md](docs/EXPLANATION.md) Part 5) | Precision layout | Perplexity (PPL) | Recommendation |
|---|---|---:|---|
| Do not merge adapter | 4-bit base + 16-bit adapter | 3.55 | Lowest perplexity; manage adapter files separately |
| Merge without quantization | Merged 16-bit weights | 3.60 | Close to unmerged; needs 16-bit VRAM |
| Merge then AWQ quantization | Merge → 16-bit → AWQ 4-bit | 3.88 | Single quantized artifact; minor quality drop |
| Merge then BnB quantization | Merge → bitsandbytes 4-bit | 4.33 | Not recommended; regresses toward pre-finetuning level |

In the GaLore experiments on `Mistral-7B`, `galore_adamw_8bit_layerwise` needed `~22.5` GB (fits a 24 GB GPU), `galore_adamw_8bit` needed `~30` GB (rank 128) or `~35` GB (rank 512) and reached `87` GB without OOM at rank `1024`, and Experiment 5 (`BS=128`, `lr=1e-6`, `galore_adamw`, rank `1024`, `weight_decay=0.05`, `warmup_ratio=0.2`) gave the best loss curve without overfitting. Scope boundary: run dates are not recorded in the guide; GaLore loss curves are stored as screenshots in `images/ext_15.png`–`images/ext_29.png` rather than raw CSV logs.

### Result 2: DPO vs PPO preference alignment and 72B distributed DPO

[docs/EXPLANATION.md](docs/EXPLANATION.md) Parts 6–8 analyze the 4-model PPO architecture (Policy, Reference, Reward, Value) against the 2-model offline DPO objective (Policy + frozen Reference, scaled by `beta`) and cite *Unpacking DPO and PPO* (TÜLU 2 13B across 14 preference datasets): PPO leads DPO by up to `2.5` percentage points on math and `1.2` points on general tasks (`0.7` overall), high-quality preference data yields up to `8%` gains, a 70B reward model adds up to `5%` on math, and targeted prompts lifted Math from `46%` to `62%`.

For 70B DPO on 8 × H100 (`640` GB total VRAM), storing Policy (`140` GB) and Reference (`140` GB) takes `280` GB (`43.75%`) before optimizer states and activations. Part 8 demonstrates `Qwen/Qwen2.5-72B-Instruct` QLoRA DPO (`mlabonne/orpo-dpo-mix-40k`, `43,802` examples, `210,534,400` trainable params, `lora_r=4`, `lora_alpha=16`, `beta=0.1`, `max_steps=10`) under both DeepSpeed ZeRO-3 (`loss: 0.6914`, `grad_norm: 3.3615094645372428`) and Accelerate FSDP (`loss: 0.6931`, `2/10` steps at `3.37s/it`). Scope boundary: the Part 8 logs capture short 10-step distributed smoke runs rather than full-epoch convergence; a SimPO/CPO notebook mentioned in Part 6 is not stored in this folder.

### Result 3: Full-parameter SFT on SmolLM and single-H100 Unsloth 8B–14B

[SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/) covers `SmolLM` `135M`, `360M`, and `1.7B` (pre-trained on `252B` unique tokens from Cosmopedia v2 `28B`, FineWeb-Edu `220B`, and Python-Edu `4B`; `600B` tokens for 135M/360M, `1T` for 1.7B) and runs full SFT (`HuggingFaceH4/ultrachat_200k`) and full DPO on `HuggingFaceTB/SmolLM-135M` (`eval_steps=50`, `per_device_eval_batch_size=32`, logged training loss `0.693100`, validation loss `0.693147`, rewards around `-5.77`, logits around `3.6`).

[Unsloth-Full-SFT](Unsloth-Full-SFT/) tests full-parameter `bfloat16` SFT using gradient checkpointing, activation offloading, and paged 8-bit optimizers on 1 × `NC40ads_H100_v5` (NVIDIA H100 NVL `95830MiB` / `93.016` GB) on 19 April 2025 with Unsloth `2025.3.19`, `Transformers 4.51.3`, and `Torch 2.6.0+cu124` (`939,343` examples, `2` epochs, `14,676` steps, batch `2` × grad accum `64` = `128`):

| Model (19 April 2025, 1 × H100 NVL `95830MiB`) | Trainable parameters | `nvidia-smi` VRAM used | Process VRAM | Logged step speed |
|---|---|---:|---:|---:|
| `meta-llama/Llama-3.1-8B` | 8B full SFT (100%) | 55485MiB (58%) | 40108MiB | 24.44s/it (step 5/14676) |
| `microsoft/phi-4` | 14,659,507,200 (100.00%) | 91839MiB (96%) | 63778MiB | 58.87s/it (step 1/14676) |

The chapter's hardware sizing guide pairs H100 `94` GB with `14B`, H200 `141` GB with `15B–25B`, and AMD MI300X `192` GB with `30B–50B` (up to `40B–65B`). Scope boundary: both Unsloth logs record initial steps (`1/14676` and `5/14676`) and peak `nvidia-smi` snapshots, not full 2-epoch wall-clock completions.

### Result 4: Axolotl, LLaMA-Factory LoRA+, and DenseMixer MoE fine-tuning

[Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/) compares Axolotl QLoRA (logged 30 June 2024 on `NC40ads_H100_v5`, `microsoft/Phi-3-mini-4k-instruct`, DeepSpeed ZeRO-3, `lora_r=16`, `checkpoint-63`) across 4 inference paths with FlashAttention-2 enabled, plus a LLaMA-Factory LoRA+ run (logged 15 May 2025 on `unsloth/llama-3-8b-Instruct-bnb-4bit`, `loraplus_lr_ratio=16.0`, `20,971,520` / `8,051,232,768` trainable = `0.2605%`, `3.0` epochs, `222` steps):

| Tool & scenario (`NC40ads_H100_v5`) | Configuration | Time | Throughput / loss | Notes |
|---|---|---:|---:|---|
| Axolotl Scenario 1 | Merged BF16 on vLLM | 11.48 s | 219.90 tokens/s | Fastest; detailed accurate output |
| Axolotl Scenario 2 | Merged BF16 on HF Transformers | 45.78 s | 43.47 tokens/s | Accurate with extra context |
| Axolotl Scenario 3 | Merged + BnB 4-bit on HF | 21.50 s | 24.93 tokens/s | Concise output |
| Axolotl Scenario 4 | Dynamic BnB base + adapter on HF | 95.35 s (1.92 s load) | 20.87 tokens/s | Slowest; repetitive output |
| LLaMA-Factory LoRA+ (15 May 2025) | 4-bit Llama-3-8B, 222 steps, 3 epochs | 246.2454 s | train_loss 0.7428 (from 1.266) | 7.2 samples/s, 0.902 steps/s |

[DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/) addresses hard Top-K sparse MoE routing (for example `gpt-oss-20b` with `num_local_experts=32` and `num_experts_per_tok=4`, where `28` unselected experts get zero gradient). DenseMixer adds a `no_grad` sensitivity pass plus a straight-through estimator (STE) during training so the router receives gradients from all `32` experts while inference remains 4-expert Top-K. A/B QLoRA comparisons on `Standard_NC24ads_A100_v4` (`Qwen3-30B-A3B-Base` and `Qwen1.5-MoE-A2.7B`, `HuggingFaceH4/ultrachat_200k`) reported consistently lower eval loss than baseline. Scope boundary: exact numeric A/B eval losses are not printed in the chapter text (upstream DenseMixer paper benchmarks appear in `DenseMixer-Better-MoE-Fine-Tuning/images/4.png`).

### Result 5: Multi-LoRA serving in vLLM and chat template routing

[EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) trains 4 domain LoRA adapters (`medical`, `legal`, `customer_support`, `code`; `80` ShareGPT samples each in [EXAONE-Multi-LoRA-on-Azure/data](EXAONE-Multi-LoRA-on-Azure/data/), `rank=32`, `alpha=64`, all 7 EXAONE linear layers, `43.99M` trainable params = `1.80%`, `168` MB each, `30` epochs / `90` steps) on `LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct` (`2.41B` params) and serves all 5 models together on 1 × `NC40ads_H100_v5` (`95.8GB`, `vLLM 0.15.1`, `gpu_memory_utilization=0.9`, `max_model_len=4096`):

| Model (`vLLM 0.15.1`, H100 NVL 95.8GB) | Train loss (start → end) | Train time | Sequential TTFT | Sequential throughput | Concurrent TTFT | Concurrent throughput |
|---|---|---:|---:|---:|---:|---:|
| Base (`EXAONE-3.5-2.4B-Instruct`) | — | — | 11.6ms | 346.3 tok/s | 19.8ms | 180.9 tok/s |
| `medical` (`r=32`, 168 MB) | 2.233 → 0.027 | 143.6s | 12.9ms | 208.5 tok/s | 19.8ms | 180.8 tok/s |
| `legal` (`r=32`, 168 MB) | 2.434 → 0.033 | 143.4s | 12.9ms | 210.6 tok/s | 19.7ms | 177.4 tok/s |
| `customer_support` (`r=32`, 168 MB) | 2.759 → 0.029 | 142.3s | 12.9ms | 209.8 tok/s | 18.9ms | 180.5 tok/s |
| `code` (`r=32`, 168 MB) | 1.862 → 0.025 | 144.8s | 12.9ms | 208.6 tok/s | 19.0ms | 170.0 tok/s |

Peak VRAM during testing was `87,685 MiB / 95,830 MiB` (`91.5%`; base weights `~4.7 GiB` + 4 adapters `~0.66 GiB`), with `0` errors across concurrency levels and a `73.2%` prefix-cache hit rate (`3,680` / `5,030` prompt tokens over `140` requests, `0.0` preemptions). [Multi-LoRA-adapter](Multi-LoRA-adapter/) documents general vLLM multi-adapter patterns (`LoRARequest` offline, `--lora-modules` online, `max_lora_rank=32`, `max_model_len=2048` on `Qwen/Qwen3-4B-Base` and `Meta-Llama-3-8B`): resident adapters switch with `≈0` delay, and Jinja chat templates are optional for switching but required when adapters were trained with distinct prompt formats. Scope boundary: `EXAONE-3.5-2.4B-Instruct` is non-commercial (NC license) and requires 2 patches when served under `transformers 4.57.6`; `Multi-LoRA-adapter` records architecture and scripts without a numeric benchmark table.

### Result 6: Azure OpenAI synthetic-data SFT in four steps

[4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) runs a 4-stage pipeline on Azure OpenAI Service (no GPU VM): sample programmer personas from `argilla/FinePersonas-v0.1` (`21` million descriptions), generate Q&A pairs with GPT-4o (`gpt-4o-2`), format `aoai-final-sft.jsonl`, and iterate GPT-3.5 SFT over 3 rounds to stabilize loss and curb overfitting:

| AOAI SFT round (GPT-3.5) | Training samples | Epochs | Batch size | Learning rate multiplier |
|---|---:|---:|---:|---:|
| First SFT | 100 | 1 | 1 | 1 |
| Second SFT | 100 | 3 | 1 | 1 |
| Third SFT | 500 | 5 | 12 | 1 |

Comparing the fine-tuned response against the training set on the embedded microcontroller prompt scored approximately `95%` overall consistency (`100%` structural, `90%` content, `95%` level of detail, `100%` language style). A separate GPT-4o SFT reference job (`229,000` tokens, batch size `12`) took `41` minutes. Scope boundary: run date is not recorded; consistency scores are manual rubric ratings on one held-out prompt rather than an automated multi-prompt test suite.

### Result 7: Domain-specific sentence-embedding fine-tuning for RAG

[Fine-Tuning-Sentence-Embeddings](Fine-Tuning-Sentence-Embeddings/) fine-tunes `sentence-transformers/all-distilroberta-v1` with `MultipleNegativesRankingLoss` (`5` epochs, batch size `8`) on `shawhin/ai-job-embedding-finetuning` and evaluates retrieval over the `800`-document candidate pool ([Fine-Tuning-Sentence-Embeddings/corpus.jsonl](Fine-Tuning-Sentence-Embeddings/corpus.jsonl)) across `102` test queries using FAISS `IndexFlatIP`:

| Retrieval metric (`800`-doc pool, `102` test queries) | Baseline (`all-distilroberta-v1`) | Finetuned | Change |
|---|---:|---:|---:|
| `Hit@1` | 0.275 | 0.598 | +32 pp |
| `Hit@3` | 0.392 | 0.775 | +38 pp |
| `Hit@10` | 0.529 | 0.892 | +36 pp |
| `MRR@10` | 0.351 | 0.694 | +0.34 |

Scope boundary: per-query side-by-side output is stored in [Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv](Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv) via Git LFS; note that `1_train_embedding.py` defaults `--base_model` to `intfloat/e5-base`, so pass `--base_model sentence-transformers/all-distilroberta-v1` to match the table above.

### Result 8: CPU GGUF LoRA dynamic loading and knowledge distillation

[GGUF-LoRA](GGUF-LoRA/) compares converting a Torch-merged model to GGUF against converting the base model (`Llama-3.2-3B-Instruct`, `q4_0`) and FP16 LoRA adapter (`f16_LoRA.gguf`) separately with `llama.cpp` and loading them together at inference. Separate conversion plus dynamic loading gives only `3%` higher perplexity than a merged GGUF while avoiding re-merging per adapter; 4-bit quantization lifted base CPU speed from `10.93` to `34.26` tokens/sec. With `llama-cli --threads 24 --ctx-size 1024 --batch-size 512 --ubatch-size 16` loading `ggml-model-q4_0.gguf` + `f16_LoRA.gguf`, logged timings were:

```text
llama_perf_context_print:        load time =     710.04 ms
llama_perf_context_print: prompt eval time =      86.86 ms /    14 tokens (    6.20 ms per token,   161.18 tokens per second)
llama_perf_context_print:        eval time =   25478.82 ms /   734 runs   (   34.71 ms per token,    28.81 tokens per second)
llama_perf_context_print:       total time =   25818.11 ms /   748 tokens
```

[Knowledge-Distillation](Knowledge-Distillation/) contrasts Quantization, Pruning, Distillation, and Fine-tuning in a 4-row table and runs a `20`-epoch TensorFlow teacher-student distillation script where loss drops from `1.1607104539871216` (Epoch 1) to `0.16305921971797943` (Epoch 20) and `Student Model Accuracy` reaches `0.78`. Scope boundary: `convert_lora_to_gguf.py` does not support LoRA adapters containing `embed_tokens` or `lm_head`; the distillation script is a small synthetic classification demo rather than an LLM distillation run.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, 19 `unittest` cases (step 1) | your machine, CPU only | under 1 second | no Azure charge |
| TinyLlama SFT, 1 epoch at each batch size 1, 2, 4 and 8 (result 1) | not recorded | 3.1, 2.2, 1.7 and 1.3 hours | no price: hardware not recorded |
| GaLore full fine-tuning of `Mistral-7B`, 5 runs (result 1) | 1 × H100 (NVIDIA H100 NVL in the `nvidia-smi` screenshots) | not recorded; the screenshots stop mid-run, for example run 1 at step 222 of 231 after 48 min 14 s | no price: VM size not recorded |
| SFT of the `Mistral-7B` DPO reference model, 300 steps on `HuggingFaceH4/ultrachat_200k` (result 2) | NVIDIA H100 NVL in the `nvidia-smi` screenshot | 1 h 13 min 56 s | no price: VM size not recorded |
| DPO training of `Mistral-7B` at batch sizes 4, 16 and 32 (result 2) | NVIDIA H100 NVL in the `nvidia-smi` screenshots, host `h100vm` | not recorded | no price: VM size not recorded |
| `Qwen2.5-72B-Instruct` QLoRA DPO, 10-step runs with DeepSpeed ZeRO-3 and Accelerate FSDP (result 2) | 2 × NVIDIA H100 NVL in the `nvidia-smi` screenshot of the DeepSpeed run, host `h1002gpu` | not recorded; the FSDP log ends at step 2 of 10 after 7 s | no price: VM size not recorded |
| `SmolLM-135M` full SFT and DPO, 4,000 steps each (result 3) | NVIDIA H100 NVL in the `nvidia-smi` screenshot | not recorded; the SFT screenshot stops at step 305 of 4,000 after 9 min 28 s | no price: VM size not recorded |
| Unsloth data preparation: mapping and tokenizing 939,343 examples (result 3) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | `Llama-3.1-8B`: 1 min 2 s; `phi-4`: 3 min 51 s (1 min 12 s mapping, 2 min 39 s tokenizing) | 0.12 USD and 0.45 USD |
| Unsloth full SFT, 2 epochs = 14,676 steps (result 3) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | not recorded: the logs end after 5 steps in 2 min 7 s (`Llama-3.1-8B`, 24.44 s per step) and 1 step in 58 s (`phi-4`, 58.87 s per step) | 6.98 USD per hour; the full run was not timed |
| Axolotl QLoRA fine-tuning of `Phi-3-mini-4k-instruct`, 63 steps (result 4) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | 822.4583 s (13 min 42 s) | 1.59 USD |
| Inference test of the Axolotl model in 4 scenarios (result 4) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | generation took 11.48 s, 45.78 s, 21.50 s and 95.35 s; scenario 4 also took 1.92 s to load the model | 0.34 USD for the 176.03 s timed |
| LLaMA-Factory LoRA+ fine-tuning of 4-bit `Llama-3-8B`, 222 steps (result 4, step 4) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | 246.2454 s of training; the whole command logged 8 min 5 s (07:22:21 to 07:30:26), 3 min 42 s of it downloading the 5.70 GB model | 0.48 USD for the training; 0.94 USD for the whole command |
| DenseMixer vs baseline A/B QLoRA runs (result 4) | 1 × A100 80GB PCIe, Azure `Standard_NC24ads_A100_v4` | not recorded | 3.673 USD per hour |
| EXAONE training data, 80 samples per domain from Azure OpenAI with `generate_training_data.py` (result 5) | Azure OpenAI | not recorded | Azure OpenAI charge, not recorded |
| EXAONE LoRA training, 4 adapters × 90 steps (result 5, step 2) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | 142.3 s to 144.8 s per adapter, 574.1 s for all 4 | 1.11 USD for all 4 |
| EXAONE Multi-LoRA serving and benchmark on vLLM, 140 requests (result 5, step 2) | 1 × H100 NVL 94 GB, Azure `NC40ads_H100_v5` | not recorded; the end-to-end latencies of the 140 requests add up to 83.1 s | 6.98 USD per hour |
| Q&A synthesis with GPT-4o and 3 GPT-3.5 SFT rounds on Azure OpenAI (result 6) | Azure OpenAI Service, no VM | not recorded | Azure OpenAI charge, not recorded |
| GPT-4o SFT reference job, 229,000 tokens, batch size 12 (result 6) | Azure OpenAI Service, no VM | 41 minutes; the job page shows 41 min 28 s | Azure OpenAI charge, not recorded |
| Sentence-embedding fine-tuning and retrieval evaluation (result 7, step 3) | GPU or CPU; hardware not recorded | not recorded | no price: hardware not recorded |
| GGUF conversion of the base model and the LoRA adapter (result 8) | 1 × A100 80GB PCIe, Azure `Standard_NC24ads_A100_v4` | not recorded | 3.673 USD per hour |
| 2 `llama.cpp` perplexity runs over 564 chunks, 24 threads, PPL 10.0486 and 10.3827 (result 8) | Azure `Standard_NC24ads_A100_v4`, on its CPU | 260,444.23 ms and 271,748.94 ms (4 min 20 s and 4 min 32 s) | 0.54 USD for both |
| `llama-cli` CPU inference test: 4-bit base + FP16 LoRA, 24 threads, 748 tokens (result 8) | Azure `Standard_NC24ads_A100_v4`, on its CPU | 25,818.11 ms total; 710.04 ms load time | 0.03 USD |
| Knowledge-distillation demo, 20 epochs in TensorFlow (result 8) | not recorded | not recorded | no price: hardware not recorded |

Where these come from: the offline-test time was measured on 8 December 2026, when 3 runs of `python -m unittest discover -s tests` with Python 3.13.17 on Windows each printed `Ran 19 tests` and `OK`; unittest reported 0.092 to 0.101 seconds, and each run finished in 0.227 to 0.234 seconds including interpreter start-up. The guide's times and GPUs are in its screenshots and logs in [docs/EXPLANATION.md](docs/EXPLANATION.md): the TinyLlama comparison table [images/ext_05.png](images/ext_05.png) in Part 1; the GaLore progress bars and `nvidia-smi` output in Part 5 ([images/ext_18.png](images/ext_18.png) shows `222/231 48:14`); in Part 6 the SFT progress bar `[300/300 1:13:56, Epoch 0/1]` in [images/ext_35.png](images/ext_35.png) and the `nvidia-smi` screenshots [images/ext_36.png](images/ext_36.png) and [images/ext_41.png](images/ext_41.png); in Part 8 the screenshot [images/1.png](images/1.png) and the log line `2/10 [00:07<00:26, 3.37s/it]`. The SmolLM GPU and progress bar are in [SmolLM-Full-Fine-Tuning/images/1.png](SmolLM-Full-Fine-Tuning/images/1.png) and [SmolLM-Full-Fine-Tuning/images/2.png](SmolLM-Full-Fine-Tuning/images/2.png). The Unsloth times are progress-bar readings in the logs of [Unsloth-Full-SFT/readme.md](Unsloth-Full-SFT/readme.md). The Axolotl training time is `train_runtime` in the training screenshot [trainingsteps.png](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/images/trainingsteps.png); the inference times and the LLaMA-Factory log are in [Fine-Tuning-Tools-Axolotl-LLaMA-Factory/README.MD](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/README.MD). The EXAONE times come from the training results table and the server metrics in [EXAONE-Multi-LoRA-on-Azure/README.md](EXAONE-Multi-LoRA-on-Azure/README.md). The 41 minutes come from the training time reference in [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md), whose job screenshot [images/1.png](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/1.png) shows the duration 41 min 28 s. The perplexity times are the `llama.cpp` outputs in [GGUF-LoRA/images/1.png](GGUF-LoRA/images/1.png) and [GGUF-LoRA/images/2.png](GGUF-LoRA/images/2.png), two screenshots that the chapter text does not embed, and the `llama-cli` times are the timings it printed in [GGUF-LoRA/readme.md](GGUF-LoRA/readme.md). The VM sizes come from the Running on Azure table of each chapter that has one; the guide and the SmolLM chapter show the GPU but not the VM size, and the sentence-embedding and knowledge-distillation chapters record neither hardware nor run times. Prices are Linux pay-as-you-go list prices from the Azure Retail Prices API, read on 8 December 2026: in East US, `Standard_NC40ads_H100_v5` (the full name of `NC40ads_H100_v5`) costs 6.98 USD per hour and `Standard_NC24ads_A100_v4` costs 3.673 USD per hour. No chapter records the region its VM ran in, so the table uses East US; the deployment checklist of the EXAONE chapter creates its VM in `koreacentral`, where `Standard_NC40ads_H100_v5` costs 9.423 USD per hour. Each cost covers only the time measured in its row: VM setup, model downloads and loading (except in the LLaMA-Factory whole-command figure), the time between runs, idle time, storage, network and Azure OpenAI charges are not included.

## Steps

These steps check out the hub, run the offline verification suite, and point to the runnable pipelines inside the chapter folders.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | sparse checkout this hub, pull Git LFS files, run offline tests | `git clone --filter=blob:none --sparse ...`, `python -m unittest discover -s tests -v` | under 1 minute |
| 2 | GPU VM (`NC40ads_H100_v5`) | train 4 EXAONE domain LoRAs and serve with vLLM Multi-LoRA | `bash scripts/train_all.sh`, `vllm serve ... --enable-lora --max-lora-rank 32` | ~143 s per adapter (train); serve startup not recorded |
| 3 | GPU VM or CPU | build corpus, fine-tune sentence embeddings, evaluate RAG retrieval | `python 1_train_embedding.py --base_model sentence-transformers/all-distilroberta-v1 --epochs 5 --bsz 8`, `python 0_build_corpus.py --size 800`, `python 2_eval_retrieval.py` | not recorded |
| 4 | GPU VM / CPU / Azure OpenAI | run standalone chapter workflows (LLaMA-Factory, Axolotl, Unsloth, DenseMixer, GGUF-LoRA, AOAI SFT) | see commands below and each chapter README | LLaMA-Factory 246 s; AOAI GPT-4o 41 min; others not recorded |

Prerequisites:

- **Offline tests (Step 1).** Python 3.10+ (standard library only; no GPU, Azure subscription, or network needed) and Git with Git LFS if you inspect images or `rag_compare_report.csv`.
- **EXAONE Multi-LoRA (Step 2).** Azure `NC40ads_H100_v5` (1 × H100 NVL 94GB) or A100 80GB VM, Python 3.11, CUDA 12.x, `peft>=0.15.0`, `datasets`, `accelerate`, `transformers==5.1.0` for training and `vllm==0.15.1` (`transformers==4.57.6`, `torch==2.9.1`) plus the 2 EXAONE patches for serving.
- **Sentence Embeddings RAG (Step 3).** Python 3.11 with `Fine-Tuning-Sentence-Embeddings/requirements.txt` (`torch>=2.1`, `sentence-transformers>=2.6`, `datasets`, `faiss-gpu`, `openai`, `python-dotenv`, `tqdm`).
- **Other chapters (Step 4).** `NC40ads_H100_v5` for Axolotl, LLaMA-Factory, and Unsloth; `Standard_NC24ads_A100_v4` for DenseMixer and GGUF conversion; Azure OpenAI Service access for [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/LLM-Fine-Tuning-and-Alignment
git lfs pull --include "Deep-Learning/LLM-Fine-Tuning-and-Alignment/**"
cd Deep-Learning/LLM-Fine-Tuning-and-Alignment
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 19 tests in <n>s

OK
```

### 2. Train and serve EXAONE Multi-LoRA adapters on vLLM

From `EXAONE-Multi-LoRA-on-Azure/`:

```bash
pip install -r requirements.txt
pip install transformers==5.1.0
bash scripts/train_all.sh /data/EXAONE-3.5-2.4B-Instruct
pip install transformers==4.57.6
vllm serve /data/EXAONE-3.5-2.4B-Instruct \
  --trust-remote-code \
  --port 8080 \
  --gpu-memory-utilization 0.5 \
  --enable-lora \
  --max-lora-rank 32 \
  --max-model-len 4096 \
  --lora-modules \
    medical=/data/exaone-lora-medical \
    legal=/data/exaone-lora-legal \
    customer_support=/data/exaone-lora-customer_support \
    code=/data/exaone-lora-code
python scripts/test_multi_lora.py
python scripts/benchmark_multi_lora.py
```

Expected: each of the 4 adapters trains 90 steps (~142–145 s on H100 NVL) to loss 0.025–0.033, `/v1/models` returns 5 models (base + 4 adapters), and `benchmark_multi_lora.py` prints sequential and concurrent throughput tables with 0 errors.

### 3. Fine-tune sentence embeddings and evaluate RAG retrieval

From `Fine-Tuning-Sentence-Embeddings/`:

```bash
pip install -r requirements.txt
python 1_train_embedding.py --base_model sentence-transformers/all-distilroberta-v1 --epochs 5 --bsz 8
python 0_build_corpus.py --size 800
python 2_eval_retrieval.py
python 3-rag_batch_eval.py
```

Expected from `2_eval_retrieval.py` / `3-rag_batch_eval.py` (800-doc corpus, 102 test queries):

```text
Overall Metrics
  Hit@1  : 0.275  →  0.598
  Hit@3  : 0.392  →  0.775
  Hit@10 : 0.529  →  0.892
  MRR@10 : 0.351  →  0.694
```

### 4. Run other chapter workflows

Follow the commands in each chapter README:

- **LLaMA-Factory LoRA+** ([Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/)): `llamafactory-cli train train_llama3.json` (expected on 4-bit Llama-3-8B: `222/222` steps in ~246 s, `train_loss = 0.7428`) and `llamafactory-cli chat chat_llama3.json`.
- **Axolotl QLoRA** ([Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/)): `accelerate launch -m axolotl.cli.train 1.yaml`.
- **Distributed 72B DPO** ([docs/EXPLANATION.md](docs/EXPLANATION.md) Part 8): `deepspeed fsdp+QLoRA_deepspeed.py` or `accelerate launch --config_file config_fsdp.yaml fsdp+QLoRA.py`.
- **CPU GGUF LoRA** ([GGUF-LoRA](GGUF-LoRA/)): `python llama.cpp/convert_hf_to_gguf.py ./SFT_LoRA_Merged/ --outtype f16 --outfile ./SFT_LoRA_Merged/FP16.gguf`, `python llama.cpp/convert_lora_to_gguf.py --outfile ./SFT_LoRA_Merged/f16_LoRA.gguf --outtype f16 ./Llama-3.2-3B-Instruct-UltraChat/`, then `llama-cli -m ../Llama-3.2-3B-Instruct/ggml-model-q4_0.gguf --lora ../SFT_LoRA_Merged/f16_LoRA.gguf --threads 24 --ctx-size 1024 --batch-size 512 --ubatch-size 16`.
- **DenseMixer / SmolLM / Unsloth / AOAI SFT / Distillation**: follow the embedded scripts and step logs in [DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/), [SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/), [Unsloth-Full-SFT](Unsloth-Full-SFT/), [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/), and [Knowledge-Distillation](Knowledge-Distillation/).

### If a step stops

| You see | Do |
|---|---|
| `ValueError: Unable to create tensor, you should probably activate truncation and/or padding` | Enable `padding=True` and `truncation=True` with an explicit `max_length` on the tokenizer ([docs/EXPLANATION.md](docs/EXPLANATION.md) Part 1) |
| `ImportError: cannot import name 'RopeParameters'` when serving EXAONE on `vllm==0.15.1` | Apply Patch 1 to `configuration_exaone.py` and Patch 2 to `modeling_exaone.py` documented in [EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) |
| `NotImplementedError: get_input_embeddings` when training EXAONE with PEFT + `transformers 5.x` | Monkey-patch `model.get_input_embeddings = lambda: model.transformer.wte` (included in `scripts/train_lora_sft.py` and `scripts/create_lora_adapters.py`) |
| `OSError: Address already in use` on port `8000` | Azure GPU VMs often bind JupyterHub to port `8000`; pass `--port 8080` to `vllm serve` |
| CUDA OOM during Multi-LoRA serving or full SFT | Lower `--gpu-memory-utilization` (start at `0.5`–`0.7`), keep `--max-lora-rank` at the largest adapter rank, enable `paged_adamw_8bit`, or reduce batch size with higher `gradient_accumulation_steps` |
| `ValueError: 可用独特负样本只有 <N> 条，不足以凑到 <size> 条` in `0_build_corpus.py` | Pass a smaller `--size` (for example `--size 800`) that fits the deduplicated negative pool |
| `convert_lora_to_gguf.py` rejects a LoRA adapter | Check whether the adapter includes `embed_tokens` or `lm_head`; `llama.cpp` conversion does not support those modules separately, so merge in PyTorch first and run `convert_hf_to_gguf.py` |
| Poor adapter quality or wrong adapter response in vLLM | Match the request `model` field to `--lora-modules` names and pass a Jinja chat template matching the adapter's training format ([Multi-LoRA-adapter](Multi-LoRA-adapter/)) |
| `rag_compare_report.csv` or an image file is ~130 bytes of `version https://git-lfs.github.com/spec/v1` | Run `git lfs pull --include "Deep-Learning/LLM-Fine-Tuning-and-Alignment/**"` |
