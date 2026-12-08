# LLM RL Training and Reasoning Enhancement: PPO, GRPO, GSPO, Precision Mismatch, and Budget Forcing

[![Models](https://img.shields.io/badge/models-Qwen2.5--Coder--7B%20%C2%B7%20Qwen3--4B%20%C2%B7%20Phi--4%20%C2%B7%20Qwen2.5--7B-0078D4)](#purpose)
[![Methods](https://img.shields.io/badge/methods-PPO%20%C2%B7%20GRPO%20%C2%B7%20GSPO%20%C2%B7%20Budget%20Forcing-0078D4)](#results)
[![Hardware](https://img.shields.io/badge/hardware-H100%2080GB%20%C2%B7%20A100%2080GB%20%2F%2040GB-0078D4)](#steps)
[![Dates](https://img.shields.io/badge/dates-2025--02%20to%202026--12-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-19%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Teams adding multi-step reasoning or verifiable code generation to open-weight language models face 5 practical questions: which RL training and reward design fits the task, whether compiler-backed GRPO trains a small code model to pass syntax checks, what single-GPU SFT and GRPO runs produce on math and reasoning tasks, why BF16 causes reward collapse across separate rollout and training engines, and what inference-time Budget Forcing changes in practice. This folder consolidates the full technical guide ([`docs/EXPLANATION.md`](docs/EXPLANATION.md)), the runnable embedded C++ SFT + GRPO scripts under `scripts/`, and two previously separate projects merged into this folder on 7 December 2026: [`BF16-FP16-RL/`](BF16-FP16-RL/) (BF16 vs FP16 in RL pipelines) and [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/) (s1K LoRA fine-tuning and vLLM Budget Forcing). This folder is also the companion reference cited in *Edge-Side AI: Training, Optimizing and Deploying Small Models* (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026), §3.2.2 (printed path `Deep-Learning/SLM-DeepSeek-R1`, mapped here with all original paths preserved).

1. How do PPO, GRPO, DeepSeek-R1, DeepSeekMath-V2, and GSPO differ in how they assign rewards and stabilize policy updates?
2. Does two-stage SFT + GRPO with compiler-based rewards train `Qwen/Qwen2.5-Coder-7B` (`scripts/embedded_grpo_train.py`) to emit syntax-valid STM32 C code?
3. What do the `unsloth/Qwen3-4B-Base` math SFT + GRPO run and the book-cited `microsoft/phi-4` and `google/gemma-3-270m` runs produce on single-GPU machines?
4. Why does BF16 cause reward collapse when RL rollout and training use different engines, and how much does FP16 reduce the divergence ([`BF16-FP16-RL/`](BF16-FP16-RL/))?
5. How do s1K LoRA fine-tuning and vLLM Budget Forcing behave on a single NVIDIA A100 40 GB ([`Budget-Forcing-Inference/`](Budget-Forcing-Inference/))?

The answers are under [Results](#results). The full mechanism breakdown, formulas, prompt templates, inline Qwen3 / Phi-4 / Gemma 3 code, and Test-time Compute Scaling notes are in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); offline checks and coverage limits are in [`docs/TESTING.md`](docs/TESTING.md); chapter-level guides stay intact in [`BF16-FP16-RL/`](BF16-FP16-RL/) and [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/). To run the offline checks or reproduce the scripts on your own GPU VM, follow [Steps](#steps).

<img src="images/1.png" width="900" alt="Comparison diagram of three RL reasoning training modes: Direct RL scores only the final answer; Multi-Step RL with Outcome Reward Model generates intermediate steps and scores only the final answer; Multi-Step RL with Process Reward Model scores each intermediate step plus the final answer.">

What the figure shows: the 3 RL reasoning training modes explained in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) Part 1 — Direct RL (reward on the final answer only), Multi-Step RL with Outcome Reward Model (ORM, step-by-step reasoning rewarded only on the final answer, used by DeepSeek-R1), and Multi-Step RL with Process Reward Model (PRM, step-level plus final reward). Author's explanatory diagram.

4 things to know before you start:

- **Dates and package snapshot.** Recorded runs span February 2025 to December 2025 (`requirements.txt` pins `torch==2.7.0`, `transformers==4.52.4`, `trl==0.19.0`, `unsloth==2025.6.3`, `vllm==0.9.1`). As of 30 July 2025, Unsloth supported `TRL 0.19.1`, whereas GSPO's `importance_sampling_level="sequence"` requires `TRL >= 0.20`.
- **Measured runs vs cited papers.** Results 2, 3, and 5 report single-GPU training and inference outputs recorded in this repository; DeepSeekMath-V2 competition scores, GSPO training curves, and the BF16 vs FP16 KL measurements in Result 1 and Result 4 come from the cited papers ([DeepSeekMath-V2](https://github.com/deepseek-ai/DeepSeek-Math-V2), Qwen GSPO, and [arXiv:2510.26788](https://arxiv.org/abs/2510.26788)).
- **Hardware and offline scope.** Training scripts require Linux with a 40–80 GB CUDA GPU and external compilers (`clang`, `arm-none-eabi-gcc`, `cppcheck`). The 19 unit tests under `tests/` use only the Python standard library and do not invoke a GPU or network.
- **Unmodified legacy discrepancies.** `scripts/run_train.sh` passes `--no-use_syntax_only` in `full_compile` mode while `scripts/embedded_grpo_train.py` defines `--use_syntax_only` with `action="store_true"`; in [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb), Cell 7 source was edited to `microsoft/phi-4` while its saved output comes from `Qwen/Qwen2.5-7B-Instruct`. Both files are preserved untouched and noted under [Results](#results) and [If a step stops](#if-a-step-stops).

## Results

5 results, in the order of the work:

1. [PPO, GRPO, DeepSeek-R1, DeepSeekMath-V2, and GSPO reward mechanisms](#result-1-ppo-grpo-deepseek-r1-deepseekmath-v2-and-gspo-reward-mechanisms): GRPO drops the critic via group-relative advantage (4-sample worked mean `0.625`, std `0.148`); DeepSeekMath-V2 reports `83.3%` on IMO 2025, `73.8%` on CMO 2024, and `98.3%` (`118/120`) on Putnam 2024; GSPO moves clipping to sequence level for MoE (`TRL >= 0.20`).
2. [Embedded C++ SFT and GRPO on Qwen2.5-Coder-7B](#result-2-embedded-c-sft-and-grpo-on-qwen25-coder-7b): on 1 NVIDIA H100 `80GB`, SFT loss fell `98%` from `1.36` to `0.03` in `44` seconds; `50` GRPO steps ran in `333` seconds, lifting total reward `122%` from `1.75` to `3.88` (peak `4.95` at step `40`, KL `0.39`), and `scripts/embedded_infer.py` passed `clang` syntax checking.
3. [Qwen3-4B math GRPO, Phi-4 reasoning SFT, and Gemma 3 270M runs](#result-3-qwen3-4b-math-grpo-phi-4-reasoning-sft-and-gemma-3-270m-runs): `unsloth/Qwen3-4B-Base` SFT loss dropped from `5.049` to `4.0272` (perplexity `156` to `56`, `41927MiB` on A100 `80GB`) and answered `19` in `<SOLUTION>`; `microsoft/phi-4` LoRA SFT on `30,000` `dolphin-r1` rows ran `422` steps in `4` hours (`72149MiB` on H100); `google/gemma-3-270m` EN-to-FR BLEU rose from `2.23` to about `18` (peak at epoch `3`).
4. [BF16 vs FP16 training-inference mismatch in RL](#result-4-bf16-vs-fp16-training-inference-mismatch-in-rl): switching RL rollout and training from BF16 (7-bit mantissa, `128` divisions) to FP16 (10-bit mantissa, `1024` divisions) cuts per-token KL divergence `24×` from `7.64` to `0.32` and removes reward collapse seen at `150–600` steps across `1,460` MATH problems and AIME 2024.
5. [s1K LoRA fine-tuning and vLLM Budget Forcing on A100 40 GB](#result-5-s1k-lora-fine-tuning-and-vllm-budget-forcing-on-a100-40-gb): `Qwen/Qwen2.5-7B-Instruct` LoRA SFT on `1,000` `simplescaling/s1K_tokenized` rows ran `155` steps (`40,370,176` trainable parameters) in `170.49` minutes with `37.047 GB` (`93.655%`) peak memory on A100-SXM4-40GB; vLLM `0.7.2` Budget Forcing (`MAX_TOKENS_THINKING = 20000`, `2` `"Wait"` insertions) extended the think chain twice on `"How many r in raspberry?"` yet still answered `2` `r`s.

Where they come from: Results 1 to 3 come from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (recorded on 23 June 2025 for the A100 `80GB` Qwen3-4B run, 30 July 2025 for the GSPO TRL check, 13 December 2025 for the DeepSeekMath-V2 notes, and unrecorded dates for the H100 embedded C++, Phi-4, and Gemma 3 runs) together with [`scripts/embedded_grpo_train.py`](scripts/embedded_grpo_train.py), [`scripts/embedded_infer.py`](scripts/embedded_infer.py), and [`scripts/run_train.sh`](scripts/run_train.sh). Result 4 comes from [`BF16-FP16-RL/`](BF16-FP16-RL/) based on Qi et al., [arXiv:2510.26788](https://arxiv.org/abs/2510.26788) (October 2025). Result 5 comes from [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/) and the saved outputs of [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) (logged on `02-11` with `vllm 0.7.2`, `transformers 4.48.3`, and `torch 2.5.1+cu124`; year not printed in the notebook output).

### Result 1: PPO, GRPO, DeepSeek-R1, DeepSeekMath-V2, and GSPO reward mechanisms

| Method | Reward signal | Policy update and architecture | Scope and limits |
|---|---|---|---|
| PPO / RLHF | Trained Reward Model | 4 roles: Actor, Critic (Value), Reference, Reward Model | High VRAM for critic + reward networks; prone to reward hacking |
| GRPO (DeepSeek-R1) | Rule-based outcome + format rewards | No critic; group-relative advantage $A_i = (r_i - \bar{r}) / \sigma(r)$ + KL penalty across `G` rollouts; 4-stage pipeline (`SFT-1` -> `RL-1` -> `SFT-2` -> `RL-2/RLHF`) | Token-level ratio clipping loses stability on MoE when expert routing shifts |
| DeepSeekMath-V2 | Trained proof Verifier + Meta-Verifier | Verifier-generator co-evolution for proofs without short numeric answers; published scores: IMO 2025 `83.3%` (P1–P5), CMO 2024 `73.8%`, Putnam 2024 `98.3%` (`118/120` vs human high `90`) | Training code and data not open-sourced; high inference cost (~`5000` calls/problem) |
| GSPO (Qwen team) | Sequence-level outcome reward | Sequence-level importance ratio and clipping; removes Routing Replay for MoE | Requires `TRL >= 0.20` (as of 30 July 2025 Unsloth supported `TRL 0.19.1`); limited gain on Dense models |

In the Part 4 GRPO worked example of [`docs/EXPLANATION.md`](docs/EXPLANATION.md), 4 completions with rewards `[0.6, 0.8, 0.4, 0.7]` yield mean `0.625`, standard deviation `0.148`, and relative advantages `[-0.169, 1.182, -1.519, 0.507]` (verified numerically by `tests/test_offline.py`).

<img src="images/gspo_experiment_results.png" width="900" alt="Four-panel training compute chart from the Qwen GSPO paper comparing GSPO in red against GRPO in blue across Training Reward, AIME 2024 Pass@1, LiveCodeBench Pass@1, and CodeForces Elo Rating, showing higher GSPO curves as compute increases.">

Figure from the Qwen GSPO paper included in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) Part 9: GSPO (red) attains higher training reward and benchmark scores than GRPO (blue) on MoE training as compute scales.

### Result 2: Embedded C++ SFT and GRPO on Qwen2.5-Coder-7B

On 1 NVIDIA H100 `80GB` using Unsloth (`2025.6.3`) and TRL (`0.19.0`, `GRPOTrainer`), `scripts/embedded_grpo_train.py` trains `Qwen/Qwen2.5-Coder-7B` (`lora_rank=16`, `max_seq_len=2048`, `num_gen=4`) on `8` STM32/FreeRTOS C tasks repeated `50` times (`400` SFT rows) and `18` task prompts repeated `20` times (`360` GRPO rows).

| Phase and metric | Initial (step 10) | Peak / Final (step 40 or 50) | Duration and notes |
|---|---|---|---|
| SFT loss | `1.36` | `0.03` at step `50` (`-98%`) | `44` seconds (`0.56` at step `20`, `0.14` at step `30`, `0.07` at step `40`) |
| GRPO total reward | `1.75` (format `1.75`, syntax `0.0`) | `4.95` peak at step `40`; `3.88` at step `50` (`+122%`) | `333` seconds for `50` steps (~`6` minutes total) |
| GRPO syntax reward | `0.0` | `1.45` at step `40`; `0.38` at step `50` | Fast mode uses `clang -fsyntax-only` against `STM32_STUB_HEADERS` |
| Final KL divergence | not recorded | `0.39` | Within normal range per Part 5 log |

Recorded inference output from [`scripts/embedded_infer.py`](scripts/embedded_infer.py) (`docs/EXPLANATION.md` Part 5):

```text
Task: Initialize GPIO PA5 as output for LED control

Generated code:
void GPIO_Init(void) {
    __HAL_RCC_GPIOA_CLK_ENABLE();
    GPIO_InitTypeDef GPIO_InitStruct = {0};
    GPIO_InitStruct.Pin = GPIO_PIN_5;
    GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
    GPIO_InitStruct.Pull = GPIO_NOPULL;
    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);
}

Syntax check: PASSED
```

Limits: the dataset repeats `8` built-in embedded templates, and default fast mode checks syntax only (`clang -fsyntax-only`) rather than cross-compiling (`arm-none-eabi-gcc`) or executing on STM32 hardware.

### Result 3: Qwen3-4B math GRPO, Phi-4 reasoning SFT, and Gemma 3 270M runs

| Model | Stage and dataset | Hardware and VRAM | Duration | Measured outcome |
|---|---|---|---|---|
| `unsloth/Qwen3-4B-Base` | SFT (`unsloth/OpenMathReasoning-mini` `cot`, `2.2k` samples, `280` steps) + GRPO (`open-r1/DAPO-Math-17k-Processed`) | 1 NVIDIA A100 `80GB` PCIe (`41927MiB` / `81920MiB`, `291W / 300W`, 23 June 2025) | not recorded | SFT loss `5.049` (`epoch 0.04`) to `4.0272` (`epoch 0.92`, perplexity `156` to `56`, ~`64%` drop); parsed `<SOLUTION>19</SOLUTION>` on inference test |
| `microsoft/phi-4` (book §3.2.2) | LoRA SFT (`r=16`, `30,000` rows from `cognitivecomputations/dolphin-r1` `reasoning-deepseek`, `90/10` split) | 1 NVIDIA H100 (`72149MiB` VRAM) | ~`4` hours (`422` steps, `3:55:39`) | Training loss `1.043900` (step `25`) to `0.726600` (step `400`); validation loss `0.766622` (step `200`) to `0.735911` (step `400`); solved 5L/6L water-jug and Monty Hall prompts inside `<think>` tags |
| `microsoft/phi-4` | 4-bit GRPO (`10,000` rows from `dolphin-r1`, format + `<aha>` rewards) | Single GPU (model not printed) | `8:39:54` (`250` steps) | Reward `0.318750` at step `5`, ranging from `0.260417` (step `35`) to `0.412500` (step `105`), and `0.331250` at step `115` (step `115` of `250` shown); emitted `<reasoning>`, `<answer>`, and `<aha>` blocks |
| `google/gemma-3-270m` | Full fine-tuning (`Helsinki-NLP/opus-100` / `news_commentary`, EN to FR) | `6–12` GB VRAM (RTX 4090) | several hours | BLEU rose from `2.23` to about `18` (up to `30`); Base beat Instruct and peaked at epoch `3` (about `11` vs `9.5` on evaluation chart) before overfitting at epoch `4` and degrading FR to EN |

<img src="images/deepseek_r1_training.png" width="900" alt="Jupyter training log screenshot of Phi-4 LoRA fine-tuning on 30,000 dolphin-r1 rows showing 422 steps completed in 3 hours 55 minutes 39 seconds, with training loss dropping from 1.043900 at step 25 to 0.726600 at step 400 and validation loss 0.766622 at step 200 and 0.735911 at step 400.">

Author's Jupyter training screenshot from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) Part 12 (book §3.2.2): `microsoft/phi-4` LoRA SFT completed `422` steps in `3:55:39`.

Excerpt of the recorded `unsloth/Qwen3-4B-Base` inference run (`docs/EXPLANATION.md` Part 7, `mini_infer.py` printed inline in that page):

```text
(grpo-env) root@a100vm:~# python mini_infer.py \
    --model_dir outputs/qwen3_grpo_f16 \
    --prompt "How many positive integers < 100 are divisible by 6 or 15?"
...
Total = 16 + 6 - 3
Total = 19
So, there are 19 positive integers less than 100 that are divisible by 6 or 15.<end_working_out><SOLUTION>19</SOLUTION>
Parsed answer: 19
```

Limits: the `Qwen3-4B`, `Phi-4`, and `Gemma 3 270M` scripts live inline inside [`docs/EXPLANATION.md`](docs/EXPLANATION.md) Parts 7, 8, and 12 (not as standalone files under `scripts/`), and the repo does not include a held-out benchmark accuracy suite for those checkpoints.

### Result 4: BF16 vs FP16 training-inference mismatch in RL

In [`BF16-FP16-RL/`](BF16-FP16-RL/) (based on Qi et al., [arXiv:2510.26788](https://arxiv.org/abs/2510.26788), October 2025; tested on NVIDIA A100 GPUs with VeRL, Oat, DeepSpeed, and vLLM on `1,460` MATH problems and AIME 2024), BF16's 7-bit mantissa (`128` divisions, relative precision $2^{-7} \approx 0.008$) rounds close policy logits (`10.231`, `10.237`, `10.225`) to identical values (`10.234`), compounding divergence between rollout (vLLM) and training (PyTorch FSDP) engines.

| Metric | BF16 (7-bit mantissa) | FP16 (10-bit mantissa) | Difference |
|---|---|---|---|
| Mantissa divisions and precision | `128` (`2^-7 ≈ 0.008`) | `1024` (`2^-10 ≈ 0.001`) | `8×` finer density |
| Per-token KL divergence (rollout vs training) | `7.64` | `0.32` | `24×` lower KL |
| Cumulative KL at `1000` tokens | ~`7640` | ~`320` | `24×` lower drift |
| Training stability and speed | Collapses at `150–600` steps | Stable convergence (`1.5–2×` faster) | Avoids `3×` compute cost of FP32 inference |

<img src="BF16-FP16-RL/images/1.jpg" width="900" alt="Three-panel training curve figure from arXiv:2510.26788 comparing BF16 in blue against FP16 in orange on DeepSeek-R1-Distill-Qwen-1.5B GRPO with VeRL, DeepSeek-R1-Distill-Qwen-1.5B GRPO with Oat on AIME24, and Qwen2.5-32B-Instruct GSPO with VeRL, showing BF16 collapsing or stagnating while FP16 climbs steadily.">

Figure from [arXiv:2510.26788](https://arxiv.org/abs/2510.26788) in [`BF16-FP16-RL/`](BF16-FP16-RL/): FP16 (orange) avoids the reward collapse seen under BF16 (blue) across GRPO (VeRL, Oat) and GSPO (VeRL).

Scope limit: this recommendation applies to RL pipelines. For pre-trained LLMs trained in BF16, [`BF16-FP16-RL/`](BF16-FP16-RL/) documents a Gemma 3 inference case where direct FP16 (`8.322 GB`) fails completely (only EOS tokens) due to exceeding FP16's `±65,504` range, whereas BF16 (`8.254 GB`), AMP FP16-to-FP32 (`11.029 GB`), and FP32 (`16.426 GB`) stay stable.

### Result 5: s1K LoRA fine-tuning and vLLM Budget Forcing on A100 40 GB

[`Budget-Forcing-Inference/`](Budget-Forcing-Inference/) explains and runs the [s1](https://github.com/simplescaling/s1) Budget Forcing loop—intercepting stop tokens with `"Wait"` and feeding the partial reasoning back into vLLM—using [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb).

| Stage | Configuration | Measured output (saved notebook) |
|---|---|---|
| LoRA SFT (Cell 5) | `Qwen/Qwen2.5-7B-Instruct`, `simplescaling/s1K_tokenized` (`1,000` rows), LoRA `r=16`, `batch_size=1`, `grad_accum=32`, `bf16=True`, `max_seq_length=32000`, `5` epochs | 1 NVIDIA A100-SXM4-40GB (`39.557 GB`); `155` steps, `40,370,176` trainable params; `10229.2039` s (`170.49` min); peak memory `37.047 GB` (`93.655%`); loss `0.458100` (step `5`) to `0.484100` (step `155`) |
| vLLM engine init (Cell 7) | vLLM `0.7.2`, `Qwen/Qwen2.5-7B-Instruct`, `dtype=torch.bfloat16`, `max_seq_len=32768`, `gpu_memory_utilization=0.90` | Weights `14.2487 GB` (`14.25 GiB`), KV cache `16.91 GiB` (`19785` CUDA blocks), CUDA graph capture `33` s, total init `41.35` s |
| Budget Forcing loop (Cell 7) | `MAX_TOKENS_THINKING = 20000`, `NUM_IGNORE = 2`, `ignore_str = "Wait"`, `temperature = 0.0` | Intercepted stop token twice on `"How many r in raspberry?"`; extended think trace twice, but output still stated `2` `"r"`s |

Saved Cell 7 stdout from [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb):

```text
With budget forcing:
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
How many r in raspberry?<|im_end|>
<|im_start|>assistant
<|im_start|>think
Raspberry has two "r"s. The word is spelled "raspberry" with the first "r" and the second "r" right after it.Wait, let me double-check the spelling just to be sure.

Raspberry is indeed spelled with two "r"s: "raspberry."Wait, I see the spelling is correct. The word "raspberry" has two "r"s.
```

This matches the limitation stated in [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/): Budget Forcing prevents premature stopping and exposes intermediate reasoning, but cannot fix a reasoning or spelling error that the model weights already hold. Note on notebook consistency: Cell 4 names the output directory `./s1-LoRA-Qwen2.5-14B-Instruct/` even when Cell 5 trains `Qwen/Qwen2.5-7B-Instruct`, and Cell 7 source was later edited to `microsoft/phi-4` with `"9.11 and 9.9, which is bigger?"` while its saved output remains from the `Qwen/Qwen2.5-7B-Instruct` run above.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, 19 `unittest` cases (step 1) | your machine, CPU only | under 1 second | no Azure charge |
| Embedded C++ SFT on `Qwen/Qwen2.5-Coder-7B`, Result 2 (step 3) | 1 × NVIDIA H100 80GB | 44 seconds | no price: VM size not recorded |
| Embedded C++ GRPO, 50 steps, Result 2 (step 3) | 1 × NVIDIA H100 80GB | 333 seconds | no price: VM size not recorded |
| Syntax-checked inference with `scripts/embedded_infer.py`, Result 2 (step 3) | 1 × NVIDIA H100 80GB | not recorded | no price: VM size not recorded |
| `unsloth/Qwen3-4B-Base` math SFT + GRPO, Result 3 | 1 × NVIDIA A100 80GB PCIe, host `a100vm` | not recorded | no price: VM size not recorded |
| `unsloth/Qwen3-4B-Base` inference test with `mini_infer.py`, Result 3 | 1 × NVIDIA A100 80GB PCIe, host `a100vm` | not recorded | no price: VM size not recorded |
| `microsoft/phi-4` LoRA SFT, 422 steps, Result 3 | 1 × NVIDIA H100 NVL, host `h100vm` | 3 h 55 min 39 s | no price: VM size not recorded |
| `microsoft/phi-4` 4-bit GRPO, 250 steps, Result 3 | single GPU, model not printed | 8 h 39 min 54 s | no price: VM size not recorded |
| `google/gemma-3-270m` full fine-tuning, Result 3 | RTX 4090 | not recorded | no price: VM size not recorded |
| s1K LoRA SFT on `Qwen/Qwen2.5-7B-Instruct`, 155 steps, Result 5 (step 4) | 1 × NVIDIA A100-SXM4-40GB, Google Colab | 10229.2039 seconds (170.49 minutes) | no Azure price: ran on Google Colab |
| vLLM engine start-up (profile, KV cache, warm-up), Result 5 (step 4) | 1 × NVIDIA A100-SXM4-40GB, Google Colab | 41.35 seconds | no Azure price: ran on Google Colab |
| Budget Forcing generation, 4 vLLM calls, Result 5 (step 4) | 1 × NVIDIA A100-SXM4-40GB, Google Colab | under 1 second per call | no Azure price: ran on Google Colab |

Where these come from: the offline-test time was measured on 8 December 2026, when 3 runs of `python -m unittest discover -s tests` with Python 3.13.17 on Windows each reported `Ran 19 tests` and `OK` within 0.1 seconds and finished within 0.3 seconds, interpreter start-up included. The embedded C++ times and GPU come from Part 5 of [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (`SFT duration: 44 seconds`, `GRPO duration: 333 seconds (50 steps)`); the Qwen3-4B GPU and host come from the `nvidia-smi` output and shell prompts in Part 7, whose logs record no wall-clock time. The Phi-4 times are the last progress-bar readings in the training screenshots [`images/deepseek_r1_training.png`](images/deepseek_r1_training.png) (`422/422 3:55:39`) and [`images/phi4_training_result.png`](images/phi4_training_result.png) (`250/250 8:39:54`); the H100 NVL and host `h100vm` come from [`images/deepseek_r1_gpu.png`](images/deepseek_r1_gpu.png). Part 12 describes the Gemma 3 270M run only as "several hours on RTX 4090". The s1K and Budget Forcing times are saved outputs of [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb): Cell 5 prints `10229.2039 seconds used for training`, and Cell 7 prints `init engine (profile, create kv cache, warmup model) took 41.35 seconds` and 4 `Processed prompts` progress bars, each with an elapsed time of `00:00`; the notebook metadata (`"colab": {"gpuType": "A100"}`) shows that it ran on Google Colab. No row is priced: the runs record a GPU model or Google Colab but no Azure VM size, so the list prices read from the Azure Retail Prices API (Linux pay-as-you-go, 8 December 2026) do not apply. Results 1 and 4 record no run times, so they have no rows. Each time covers only the stage in its row; environment setup (step 2), model and dataset downloads from Hugging Face, storage, network and idle machine time are not included.

## Steps

Follow these steps to verify the repository offline and reproduce the runnable embedded C++ SFT + GRPO scripts or the Budget Forcing notebook on a Linux CUDA machine.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git clone` (sparse) and `python -m unittest discover -s tests -v` | seconds |
| 2 | Linux GPU VM | install system C toolchains and Python dependencies | `apt-get install -y clang cppcheck gcc-arm-none-eabi` and `pip install -r requirements.txt` | not recorded |
| 3 | Linux GPU VM | run embedded C++ SFT + GRPO training and syntax-checked inference | `cd scripts && ./run_train.sh test` (or `full`), then `python embedded_infer.py --model_dir outputs_embedded/embedded_coder_final --task "..."` | ~`6` minutes for `50` SFT + `50` GRPO steps on H100 `80GB` (`44` s SFT + `333` s GRPO) |
| 4 | Linux GPU VM (optional) | run s1K LoRA SFT + vLLM Budget Forcing or apply FP16 RL precision | `cd Budget-Forcing-Inference && pip install -r requirements.txt` and run the notebook; see [`BF16-FP16-RL/`](BF16-FP16-RL/) for FP16 AMP | `170.49` minutes for `5`-epoch s1K LoRA SFT on A100 `40 GB`; `41.35` s vLLM init |

Prerequisites:

- **Hardware.** Step 1 needs only a CPU. Step 3 was run on 1 NVIDIA H100 `80GB` (`80 GB` VRAM recommended; A100 `80GB` was used for the Qwen3-4B run). Step 4 was run on 1 NVIDIA A100-SXM4-40GB (`37.047 GB` peak reserved).
- **OS and toolchain.** Linux (`apt-get`) with `clang`, `cppcheck`, and `gcc-arm-none-eabi` for Steps 2–3. Offline tests in Step 1 run on Windows, Linux, or macOS.
- **Python and packages.** Step 1 uses the Python 3 standard library only. Steps 2–3 use [`requirements.txt`](requirements.txt) (pinned `torch==2.7.0`, `transformers==4.52.4`, `trl==0.19.0`, `peft==0.15.2`, `unsloth==2025.6.3`, `vllm==0.9.1`). Step 4 uses `Budget-Forcing-Inference/requirements.txt` (notebook tested with `torch 2.5.1+cu124`, `transformers 4.48.3`, `trl 0.14.0`, `vllm 0.7.2`, `flash_attn 2.7.4.post1`).
- **Hugging Face access.** Steps 3–4 download base models (`Qwen/Qwen2.5-Coder-7B`, `Qwen/Qwen2.5-7B-Instruct`, or `microsoft/phi-4`) and datasets (`simplescaling/s1K_tokenized`) from Hugging Face; set `HF_TOKEN` if a model is gated.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/LLM-RL-Training-and-Reasoning
cd Deep-Learning/LLM-RL-Training-and-Reasoning

python -m unittest discover -s tests -v
```

The offline tests need no GPU, compiler, or network access and end with:

```text
Ran 19 tests in <n>s

OK
```

### 2. Install dependencies for embedded C++ SFT + GRPO

```bash
apt-get install -y clang cppcheck gcc-arm-none-eabi
pip install -r requirements.txt
```

Confirm `which clang`, `which cppcheck`, and `which arm-none-eabi-gcc` each return a path before launching training.

### 3. Run embedded C++ SFT + GRPO training and inference

Run from `scripts/` so [`scripts/embedded_infer.py`](scripts/embedded_infer.py) can import `STM32_STUB_HEADERS` from [`scripts/embedded_grpo_train.py`](scripts/embedded_grpo_train.py) and [`scripts/run_train.sh`](scripts/run_train.sh) finds `embedded_grpo_train.py`:

```bash
cd scripts
./run_train.sh test
./run_train.sh full
python embedded_infer.py \
    --model_dir outputs_embedded/embedded_coder_final \
    --task "Initialize GPIO PA5 as output for LED"
```

`./run_train.sh test` runs `10` GRPO steps (`--batch_size 1 --num_gen 2`); `./run_train.sh full` runs `2` SFT epochs plus `500` GRPO steps (`--batch_size 2 --num_gen 4`) and saves merged 16-bit weights to `outputs_embedded/embedded_coder_final`. Expect `Syntax check: PASSED` from `embedded_infer.py` when `clang` validates the extracted code against `STM32_STUB_HEADERS`.

### 4. Run the merged chapter workflows

For s1K LoRA SFT and vLLM Budget Forcing, install the chapter requirements and run [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) on a Linux GPU with at least `40 GB` VRAM:

```bash
cd Budget-Forcing-Inference
pip install -r requirements.txt
```

To apply FP16 end-to-end in an RL pipeline (training + vLLM rollout) and monitor rollout-vs-training KL divergence (`assert kl_div < 1.0`), follow the PyTorch AMP and debugging checklist in [`BF16-FP16-RL/`](BF16-FP16-RL/).

### If a step stops

| You see | Do |
|---|---|
| `fatal error: 'stm32f4xx_hal.h' file not found` | Prepend `STM32_STUB_HEADERS` from [`scripts/embedded_grpo_train.py`](scripts/embedded_grpo_train.py); `check_syntax`, `check_compile`, and `scripts/embedded_infer.py` do this automatically when run from `scripts/`. |
| `error: use of undeclared identifier 'GPIO_PIN_RESET'` | Confirm `#define GPIO_PIN_RESET 0` and `#define GPIO_PIN_SET 1` exist in `STM32_STUB_HEADERS` (`scripts/embedded_grpo_train.py` lines 149–150). |
| `Could not run syntax check:` in `scripts/embedded_infer.py` | Install `clang` (`apt-get install -y clang`) and verify `which clang`. |
| `Unknown mode:` from `scripts/run_train.sh` | Pass one of `test`, `sft`, `grpo`, `full`, or `full_compile`. |
| `unrecognized arguments: --no-use_syntax_only` when running `./run_train.sh full_compile` | `scripts/embedded_grpo_train.py` registers `--use_syntax_only` with `action="store_true", default=True` rather than `BooleanOptionalAction`; run `embedded_grpo_train.py` directly (in fast syntax mode) or adjust the flag definition in a local copy before running full cross-compile mode. |
| `use_cache=True is incompatible with gradient checkpointing` in the s1K notebook | Expected informational warning; `SFTTrainer` switches `use_cache=False` automatically. |
| Model trained in BF16 outputs only EOS tokens or `NaN`/`Inf` in FP16 inference | Use native BF16 on A100 / H100 / RTX 40xx, or AMP (`float16` weights with `float32` autocast) on V100 / RTX 30xx (see [`BF16-FP16-RL/`](BF16-FP16-RL/)). |
| `importance_sampling_level="sequence"` rejected by `TRL` for GSPO | Upgrade to `TRL >= 0.20`; the pinned `requirements.txt` uses `trl==0.19.0`. |
| `gcsfs ... requires fsspec==2024.10.0` during notebook `pip install` | Preinstalled Colab package conflict recorded in Cell 2 output; does not affect standalone Linux environments. |
