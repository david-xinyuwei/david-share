# Speculative Decoding for Qwen3.8-27B on vLLM 0.28.0: MTP7, DFlash 2-7 and Draft Model Adaptation

[![vLLM](https://img.shields.io/badge/vLLM-0.28.0-0078D4.svg)](https://github.com/vllm-project/vllm/releases/tag/v0.28.0)
[![GPU](https://img.shields.io/badge/GPU-H100%20NVL-76B900.svg?logo=nvidia&logoColor=white)](#test-method)
[![Precision](https://img.shields.io/badge/Precision-BF16-008080.svg)](#test-method)
[![Test scope](https://img.shields.io/badge/Scope-64%20tasks%20repeated-D97706.svg)](#coverage-and-unexecuted-work)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)
[![Evidence CI](https://github.com/david-xinyuwei/david-share/actions/workflows/speculative-decoding-ci.yml/badge.svg?branch=master)](https://github.com/david-xinyuwei/david-share/actions/workflows/speculative-decoding-ci.yml)

Author: Xinyu Wei (魏新宇) · [English](README.md) | [中文](README_CN.md)

Inference comparison (2026-09-06) and continued training of the DFlash 2 draft model and selector (2026-09-09 to 2026-09-14) on one H100 NVL, with offline replay.

## Purpose

When deploying an open-weight model such as **Qwen3.8-27B**, deciding whether to enable speculative decoding — and whether to keep or retrain a draft model after domain fine-tuning — requires measured evidence on throughput, latency, answer scores, and post-fine-tuning behavior. On one NVIDIA H100 NVL running vLLM 0.28.0 in BF16, these experiments answer four questions:

1. On Qwen3.8-27B, what prerequisites separate native MTP7 from DFlash 2-7, and how much do output throughput, client latency, and code/math answer scores change over no speculation?
2. Does higher output token throughput always deliver correct answers faster?
3. After fine-tuning Qwen3.8-27B with LoRA, can the released DFlash 2 draft model still be reused, and when does continued training of the draft model and selector improve agreement and serving throughput?
4. When continued training helps, does the serving gain hold across repeated runs, disjoint prompt blocks, and concurrency up to 16, and does greedy speculative output stay byte-identical to autoregressive decoding?

See [Results](#results) for the measured answers and [Steps](#steps) to run the offline checks or reproduce serving and adaptation on your own GPU. Architecture diagrams, fixed settings, compatibility limits, and the file inventory are in [Architecture and Boundaries](#architecture-and-boundaries); offline test details are in [docs/TESTING.md](docs/TESTING.md).

<img src="experiments/20260906-qwen38/images/test-flow-en.png" width="900" alt="Inference comparison setup: a client sends the same requests to vLLM 0.28.0 on one H100 NVL, which serves Qwen3.8-27B as baseline, MTP or DFlash, one mode at a time; in DFlash mode the DFlash 2 draft model proposes candidates that the target verifies; the streamed responses are recorded, graded with EvalPlus and Math-Verify, and summarized per group.">

What the figure shows: the setup of the 2026-09-06 inference comparison behind questions 1 and 2. A client with fixed tasks, sampling settings and concurrency sends the same requests to one vLLM 0.28.0 server on one H100 NVL, which serves Qwen3.8-27B in one mode at a time: baseline, MTP or DFlash. Only in DFlash mode does the server load the DFlash 2 draft model; the target model verifies the candidate tokens it proposes. The streamed responses give the complete answers, output tokens and client-side timing; EvalPlus and Math-Verify grade the answers and count length stops, and the per-group records feed the performance and quality summaries. The fine-tuning and draft model training path of questions 3 and 4 has its own diagram under [Architecture and Test Setup](#architecture-and-test-setup). It is an original explanatory diagram.

Five things to know before you start:

1. **Dates and hardware.** The inference comparison (`qwen38-quality-20260906`) ran on 2026-09-06; draft model adaptation ran on 2026-09-09 through 2026-09-10, with setting B serving throughput re-tested on 2026-09-13 (Round 5) and swept across prompt blocks and concurrency up to 16 on 2026-09-14 (Round 6); the six serving commands were replayed verbatim on 2026-09-15. All measurements used one H100 NVL (95,830 MiB VRAM) with vLLM 0.28.0, torch 2.13.0, and transformers 5.17.0.
2. **Continued training, not from-scratch.** The selector objective is the author's implementation, not an official training recipe. Draft training starts from `incoai/Qwen3.8-27B-DFlash2`; **from-scratch training has not been demonstrated**.
3. **Unfinished and ungraded scope.** Stage F of the inference matrix (full 164 HumanEval+ and 500 MATH-500 datasets; 12 groups, 3,984 responses) was not run. Medical answer quality was not graded in the adaptation experiment.
4. **Prompt-block range and unverified thinking mode.** Setting B's serving gain over the released draft model across five disjoint 40-prompt blocks averages +6% to +9% (per-block +2.1% to +13.6%), positive in all 20 block×concurrency cells; quote this mean and range rather than block 0 alone. Concurrency was measured up to 16, where the released draft model's speedup drops from 1.81× at concurrency 1 to 1.36×. Adaptation gain under thinking mode is unverified: one attempt returned no text to the client (`CLIENT_RETRIEVED_NO_TEXT`) and is invalid.
5. **Greedy byte-identity gap on vLLM 0.28.0 BF16.** Greedy speculative decoding matched greedy autoregressive output on 20–24 of 40 prompts across the five blocks, and the divergence reproduced deterministically. The publisher's model card states that "greedy output matches the target model exactly"; that was not observed on this engine, and whether the cause is the algorithm or the engine's numeric path was not isolated.

## Results

Four results, in the order of the work:

1. [MTP7 vs DFlash 2-7 throughput, latency and scores](#result-1-mtp7-vs-dflash-2-7-throughput-latency-and-scores): at concurrency 1, 4 and 8, DFlash 2-7 reached 150.51 / 451.74 / 741.07 tok/s (2.82× / 2.38× / 2.58× over baseline) versus MTP7's 113.34 / 382.85 / 565.24 tok/s (2.12× / 2.01× / 1.96×); client TPOT fell from 18.567–20.845 ms to 8.011–10.041 ms (MTP7) and 5.875–7.892 ms (DFlash 2-7), while scores on the 32 code and 32 math tasks moved in both directions across 9 paired groups.
2. [Higher token throughput did not guarantee faster correct answers](#result-2-higher-token-throughput-did-not-guarantee-faster-correct-answers): at concurrency 4 with seed 20260908, DFlash 2-7 took 484.07 s versus MTP7's 450.87 s with 3 length-stopped code responses, yielding DFlash/MTP normal-correct delivery ratios of 0.8713 for code and 0.9635 for math.
3. [Fine-tuning adaptation depended on the setting, not on training loss](#result-3-fine-tuning-adaptation-depended-on-the-setting-not-on-training-loss): in English attention LoRA (setting A, 193 paired prompts), all 3 seeds lowered loss yet first-offset agreement stayed 0.840–0.848 versus 0.857 released and vLLM throughput at concurrency 1 did not rise (158.0 versus 162.2 tok/s); in Chinese all-module LoRA (setting B, 200 paired prompts), first-offset agreement rose from 0.677 to 0.707, joint-prefix acceptance length from 2.85 to 3.08, and vLLM throughput at concurrency 1 from 97.1 to 106.0 tok/s.
4. [Setting B's gain held across repeats, 5 prompt blocks and concurrency up to 16](#result-4-setting-bs-gain-held-across-repeats-5-prompt-blocks-and-concurrency-up-to-16): 4-repeat serving checks on 2026-09-13 showed +9.1% / +7.8% / +8.5% over released at concurrency 1, 4 and 8 with non-overlapping ranges; across 5 disjoint 40-prompt blocks on 2026-09-14 at concurrency 1, 4, 8 and 16, all 20 cells were positive with block means +7.7% / +8.1% / +6.1% / +9.2% and a single-block minimum of +2.1%, while greedy speculative output matched greedy autoregressive output on 20–24 of 40 prompts per block.

Where they come from: Results 1 and 2 come from the 2026-09-06 inference comparison on one H100 NVL (`qwen38-quality-20260906`), stored in [groups.json](experiments/20260906-qwen38/data/groups.json), [summary.json](experiments/20260906-qwen38/data/summary.json), [run.json](experiments/20260906-qwen38/evidence/run.json) and [request-examples.json](experiments/20260906-qwen38/evidence/request-examples.json). Results 3 and 4 come from the 2026-09-09 to 2026-09-14 draft model adaptation runs (Rounds 3–6) on the same H100 NVL, stored in [experiments/20260909-drafter-adaptation/data/summary.json](experiments/20260909-drafter-adaptation/data/summary.json), [results/](experiments/20260909-drafter-adaptation/results/), [logs/](experiments/20260909-drafter-adaptation/logs/) and [provenance.json](experiments/20260909-drafter-adaptation/evidence/provenance.json). All offline checks and recomputation rules are documented in [docs/TESTING.md](docs/TESTING.md).

### Result 1: MTP7 vs DFlash 2-7 throughput, latency and scores

This experiment asks whether changing the drafting route improves serving performance and changes answer scores while holding target weights, tasks and requests fixed. Inputs are 32 HumanEval+ tasks and 32 MATH-500 tasks, not free-form chat load.

A verbatim example from the actual `HumanEval/69` request:

> `search([4, 1, 2, 2, 3, 1]) == 2`

The `MATH-500/100` request begins "A hexagon is inscribed in a circle:". Both [full requests](experiments/20260906-qwen38/evidence/request-examples.json) retain problem statements, diagram descriptions, sampling settings and hashes. The comparison switches baseline, MTP7 and DFlash 2-7 without changing output budgets or grading methods.

#### Route Availability

| Your situation | Route | Prerequisite |
|---|---|---|
| The target checkpoint ships MTP weights | MTP | No extra weight file; enable the serving flag |
| Upstream published a matching DFlash 2 draft model | DFlash 2 | Download the roughly 3.8 GB draft model; architecture and tokenizer must match the target |
| Both are available | Test both | Run your own workload through each and read throughput and answer quality together |
| Neither is available | Do not enable speculative decoding yet | Training a new draft model is a separate project; see [What Training From Scratch Would Take](#what-training-from-scratch-would-take) |

Enabling a serving flag does not create missing MTP weights. A DFlash 2 draft model only fits the target it was published for; changing the target requires rechecking architecture, tokenizer, hidden size and output head. Full launch commands for all three routes are in [Steps](#steps).

#### Summary Comparison of the Two Routes

<!-- BEGIN DECISION_TABLE -->
| Comparison | MTP7 | DFlash 2-7 |
| --- | --- | --- |
| Output tok/s (concurrency 1 / 4 / 8) | 113.3 / 382.9 / 565.2 | 150.5 / 451.7 / 741.1 |
| Speedup over no speculation (concurrency 1 / 4 / 8) | 2.12× / 2.01× / 1.96× | 2.82× / 2.38× / 2.58× |
| Time per output token, ms (concurrency 1 / 4 / 8) | 8.01 / 8.55 / 10.04 | 5.87 / 6.74 / 7.89 |
| Code score across 9 paired groups | Reference | 2 higher / 2 lower / 5 tied |
| Math score across 9 paired groups | Reference | 6 higher / 2 lower / 1 tied |

Throughput and latency are medians across three seeds. Scores are compared per matched concurrency and seed; repeats are not independent tasks.
<!-- END DECISION_TABLE -->

**Speed reads directly; accuracy does not.** DFlash 2 produced higher throughput than MTP7 in all nine matched groups, so that direction is consistent. Answer scores moved in both directions with no systematic decline, but each dataset has only 32 distinct tasks repeated three times, which is not enough to establish non-inferiority. Treating the score differences as noise, or as quality regression, is equally unsupported today.

**Faster tokens do not mean faster correct answers.** In one concurrency-4 run, DFlash 2 emitted tokens faster yet finished the same task group more slowly, and its normal-stop correct-answer rate was also lower than MTP7's. The full data for this counterexample is in [Result 2](#result-2-higher-token-throughput-did-not-guarantee-faster-correct-answers).

In practice, treat DFlash 2 as a throughput candidate: retest answer quality on your own tasks and acceptance criteria before deploying, rather than citing the scores here as an acceptance result.

#### What the 2026-09-06 Run Shows

The same 32 code and 32 math tasks were run at three concurrency levels with three seeds each. Against MTP7, DFlash 2's code correct count is higher in 2 groups, lower in 2 and tied in 5; math is higher in 6, lower in 2 and tied in 1. The baseline's three code runs at concurrency 1 score 29, 31 and 30. This shows variation across repeats, not that a difference in another group is caused by sampling noise.

| Question | Observation |
|---|---|
| Was output throughput higher? | Yes. DFlash 2 exceeded MTP7 in all nine matched concurrency/seed pairs |
| Was non-decreasing accuracy proved? | No. Each dataset has 32 distinct tasks; three repeats measure variation, not 96 independent tasks |
| Were correct answers always delivered faster? | No. At concurrency 4 in the third run, DFlash 2 took longer for the same group and delivered fewer normal-stop-correct answers per second than MTP7 |
| Was the planned full dataset tested? | No. There were 1,920 completed responses out of 5,904 planned; the remaining 3,984 were not executed and are not counted as incorrect |

A throughput advantage does not replace accuracy, latency and error-rate acceptance on customer workloads.

#### Throughput and Answer Quality

Three routes used the same 32 HumanEval+ code tasks and 32 MATH-500 tasks at concurrency 1, 4 and 8, with three seeds each: 27 groups. **Repeating 32 tasks three times does not create 96 independent tasks per dataset.**

The baseline has no speculation; MTP7 and DFlash 2-7 each use seven draft tokens. Throughput and group wall time are separately summarized by their three-run medians. Triples in the score and length-stop tables are ordered by seed **20260906, 20260907, 20260908**. Each score is out of 32.

![Output throughput at concurrency 1, 4 and 8](images/throughput-en.png)

*Figure 1. Author's measurements. Bars show medians of three runs; whiskers show observed minima and maxima, not confidence intervals. The same 64 tasks are used throughout; throughput includes thinking tokens. Source: [group records](experiments/20260906-qwen38/data/groups.json).*

<!-- BEGIN RESULT_TABLE -->
#### Throughput and Group Duration

| Concurrency | Route | Output tok/s | Group wall (s) |
| --- | --- | --- | --- |
| 1 | Baseline | 53.40 | 3458.61 |
| 1 | MTP7 | 113.34 | 1591.09 |
| 1 | DFlash 2-7 | 150.51 | 1149.41 |
| 4 | Baseline | 190.08 | 1037.22 |
| 4 | MTP7 | 382.85 | 470.35 |
| 4 | DFlash 2-7 | 451.74 | 377.79 |
| 8 | Baseline | 287.72 | 577.44 |
| 8 | MTP7 | 565.24 | 308.08 |
| 8 | DFlash 2-7 | 741.07 | 249.68 |

#### Code and Math Scores

| Concurrency | Route | Code correct /32 | Math correct /32 |
| --- | --- | --- | --- |
| 1 | Baseline | 29, 31, 30 | 30, 30, 30 |
| 1 | MTP7 | 30, 31, 31 | 30, 28, 31 |
| 1 | DFlash 2-7 | 30, 31, 30 | 29, 32, 30 |
| 4 | Baseline | 31, 31, 31 | 30, 31, 30 |
| 4 | MTP7 | 30, 30, 31 | 29, 29, 29 |
| 4 | DFlash 2-7 | 31, 31, 29 | 31, 31, 30 |
| 8 | Baseline | 31, 31, 31 | 30, 29, 30 |
| 8 | MTP7 | 31, 31, 30 | 29, 29, 30 |
| 8 | DFlash 2-7 | 31, 31, 30 | 30, 31, 30 |

All answers marked correct by the graders stopped normally in the 2026-09-06 run, so raw-correct and normal-stop-correct counts coincide. Both fields remain in the data; duplicate columns are omitted here.

#### Length Stops Across the Three Runs

| Concurrency | Route | Code length stops | Math length stops |
| --- | --- | --- | --- |
| 1 | Baseline | 1, 1, 2 | 2, 1, 2 |
| 1 | MTP7 | 2, 1, 1 | 1, 2, 1 |
| 1 | DFlash 2-7 | 2, 1, 2 | 2, 0, 1 |
| 4 | Baseline | 1, 1, 1 | 1, 0, 2 |
| 4 | MTP7 | 2, 2, 1 | 2, 1, 2 |
| 4 | DFlash 2-7 | 1, 1, 3 | 1, 1, 1 |
| 8 | Baseline | 1, 1, 1 | 2, 2, 2 |
| 8 | MTP7 | 1, 1, 2 | 2, 1, 1 |
| 8 | DFlash 2-7 | 1, 1, 2 | 2, 1, 2 |

Length-stopped responses remain in each 32-task denominator.
<!-- END RESULT_TABLE -->

These tables correspond to the [saved summary](experiments/20260906-qwen38/data/summary.json). Throughput is server-confirmed output tokens divided by entire-group wall time, **including thinking, incorrect and length-stopped responses**. Timing runs from the first measured request dispatch to the last request's terminal event; it excludes model download, startup, warmup and grading. This is not raw GPU decode throughput.

![Correct answers by route on the same 32 code and 32 math tasks, three seeds, concurrency 1, 4 and 8](images/accuracy-alignment-en.png)

*Author's measurements, run `qwen38-quality-20260906`. Bars are the three-seed mean of the score table above; whiskers show the minimum and maximum seed. Rendered from the [saved summary](experiments/20260906-qwen38/data/summary.json) by [`tools/make_readme_figures.py`](tools/make_readme_figures.py); the dashed line is 32 = all correct. The baseline itself moves by 1–2 tasks between concurrency levels, which sets the noise floor for reading any route-to-route difference.*

### Result 2: Higher token throughput did not guarantee faster correct answers

<!-- BEGIN COUNTEREXAMPLE -->
**Observed counterexample: concurrency 4, seed 20260908. This table uses that individual run, not the three-run medians above.**

| Route | 2026-09-06 run group wall (s) | Normal-correct code /32 | Normal-correct math /32 |
| --- | --- | --- | --- |
| MTP7 | 450.87 | 31 | 29 |
| DFlash 2-7 | 484.07 | 29 | 30 |

DFlash 2 has 3 length-stopped code responses. Using each dataset's `normal_correct / entire group wall time`, the DFlash/MTP normal-correct answer-rate ratios are **0.8713 for code** and **0.9635 for math**. Both are below 1 despite the higher DFlash token rate in that run. This is not a causal diagnosis or evidence that every performance metric improved.
<!-- END COUNTEREXAMPLE -->

### Client Latency

TTFT is the wait for the first output token; TPOT is the average delivery interval per output token after the first; response time runs from request dispatch to the terminal event. All three are observed at the client, and lower is better.

Each configuration first computes the P50 of each of its three runs, then takes the median of those three P50 values. **Responses are not pooled into one percentile.** Missing or undefined values are not filled with zero.

<!-- BEGIN LATENCY_TABLE -->
#### Time to First Token (ms)

| Concurrency | Baseline | MTP7 | DFlash 2-7 |
| --- | --- | --- | --- |
| 1 | 82.727 | 75.127 | 80.286 |
| 4 | 104.008 | 110.259 | 115.994 |
| 8 | 106.598 | 124.699 | 124.781 |

#### Time per Output Token (ms/token)

| Concurrency | Baseline | MTP7 | DFlash 2-7 |
| --- | --- | --- | --- |
| 1 | 18.567 | 8.011 | 5.875 |
| 4 | 20.104 | 8.549 | 6.739 |
| 8 | 20.845 | 10.041 | 7.892 |

#### Response Time (s)

| Concurrency | Baseline | MTP7 | DFlash 2-7 |
| --- | --- | --- | --- |
| 1 | 16.359 | 6.236 | 6.185 |
| 4 | 19.035 | 8.661 | 5.237 |
| 8 | 18.457 | 9.915 | 7.742 |

Each metric in each configuration has 192 valid response observations and 0 missing observations. These are repeated responses, not independent tasks.
<!-- END LATENCY_TABLE -->

#### Exact Latency Definitions

TTFT is timed from request dispatch to the first non-empty generated `token_ids` event; empty role or usage events do not count as the first token. TPOT is `(last_token_time - first_token_time) / (completion_tokens - 1)`, defined only when more than one token was produced and the token-ID coverage check passed.

A speculative-decoding SSE chunk can carry several tokens, so these are client-side receive metrics, not GPU kernel times. Definitions are in the [configuration](experiments/20260906-qwen38/evidence/configuration.json); observations are in the [group records](experiments/20260906-qwen38/data/groups.json).

### Coverage and Unexecuted Work

The original plan has four stages. Performance and score tables in this report use only S. Compatibility and greedy diagnostics are not pooled into the formal subset comparison.

| Stage | Completed groups | Responses | Status |
|---|---:|---:|---|
| C: compatibility | 6 | 48 | Complete |
| G: greedy diagnostics | 36 | 144 | Complete |
| S: repeated subset | 27 | 1,728 | Complete |
| F: full datasets | 0 | 0 | Not run |

Totals are **69/81 groups and 1,920/5,904 responses**. The remaining 12 groups and 3,984 responses were not executed: neither removed from the plan nor marked incorrect. These results cover the completed work, not a pass for the entire plan.

F would run all three routes at concurrency 1 and 8 over all 164 HumanEval+ and 500 MATH-500 tasks, once per task, with seed 20260906. This stage was not executed. The measured subset is not a full-dataset score; the [coverage record](experiments/20260906-qwen38/evidence/run.json) preserves the original plan and unexecuted items.

#### Measured Duration by Stage

| Stage | Sum of group wall times (s) |
|---|---:|
| Compatibility (C) | 928.51 |
| Greedy diagnostics (G) | 387.09 |
| Repeated subset (S) | 27,800.41 |
| Full datasets (F) | 0, not run |

These sum measured group times from request dispatch to response completion, excluding model downloads, server startup, warmup and grading. Values are rounded to two decimals; exact values remain in [run evidence](experiments/20260906-qwen38/evidence/run.json). Complete describes execution, not perfect correctness.

### Result 3: Fine-tuning adaptation depended on the setting, not on training loss

**Does the released DFlash 2 draft model remain useful after target fine-tuning, and does retraining the draft model and selector help?** A draft model is trained against the target's hidden features, so fine-tuning the target can shift its predictions. This experiment compares English attention-only LoRA (setting A) and Chinese all-module LoRA (setting B) on one H100 NVL.

| Your fine-tuning | Recommended action | Measured basis |
|---|---|---|
| Any fine-tuning | **Test the released draft model first; do not retrain by default** | In setting A all three seeds lowered training loss, yet paired agreement did not improve |
| Light LoRA (attention projections only, low rank) | The released draft model is likely reusable | Setting A: rank 16, attention only, 1 epoch; retraining produced no measurable gain |
| Heavy LoRA (all projections, high rank, different language) | A single adaptation pass is worth trying | Setting B: rank 128, 7 projection modules, Chinese corpus; retraining raised first-offset agreement and serving throughput; serving throughput exceeds the released draft model on all 5 independent prompt blocks × concurrency 1/4/8/16, mean gain +6% to +9%, per-block +2% to +14% |
| Either way | Accept on your own held-out set and answer-quality criteria | This experiment measured agreement and throughput only, and did not grade answer quality |

**These two settings are not a clean intensity control.** Setting A is an English attention LoRA and setting B is a Chinese all-module LoRA, so language and parameters differ at the same time. The table is a starting point for selection, not evidence that heavier fine-tuning always requires adaptation. **Do not accept on training loss.** Setting A's loss fell while agreement and serving throughput did not improve.

#### Data and Training Flow

Both settings take a fixed split of 2,000 target-training questions and 200 held-out prompts from [medical-o1-reasoning-SFT](https://huggingface.co/datasets/FreedomIntelligence/medical-o1-reasoning-SFT). The first English held-out prompt begins verbatim:

> A 65-year-old woman presents to her family doctor to reestablish care since her retirement from her corporate job and loss of her employer-sponsored health insurance.

Full inputs are in the [English prompts](experiments/20260909-drafter-adaptation/inputs/round4/eval_prompts_en200.jsonl) and [Chinese prompts](experiments/20260909-drafter-adaptation/inputs/round4/eval_prompts_zh200.jsonl). They are public-dataset questions, not customer patient records. Medical answer quality was not graded here.

The target is `Qwen/Qwen3.8-27B` (revision `1d4bf0f2`) with a LoRA adapter. Setting A uses English data, rank 16, attention projections and one epoch. Setting B uses Chinese data, rank 128, all seven projection modules and two epochs.

Draft training starts from `incoai/Qwen3.8-27B-DFlash2` (revision `dedf8df6`), updating its five draft layers and selector while the target, embedding and output head remain frozen. The adapted target generates responses for 1,200 training questions. After the script's usable-length filtering, 1,160 English sequences and 1,199 Chinese sequences enter two epochs of training. This is continuation of released weights, not from-scratch training.

### Loss Functions and the Selector

Training has two stages. Target-LoRA loss and draft loss must not be presented as one curve.

- **Target LoRA:** `DomainDataset` in [finetune_target.py](experiments/20260909-drafter-adaptation/source/round4/finetune_target.py) masks prompt labels with `-100`. `out.loss` supervises only answer and end tokens while LoRA parameters are updated.
- **Draft backbone:** freeze the fine-tuned target, its embedding and output head. `anchor_loss()` computes cross-entropy over seven predicted positions per block, weighting earlier positions more heavily. The 2026-09-09 to 2026-09-10 training runs record `block=8` and `gamma=7.0`.
- **Selector:** `selector_loss()` trains on the backbone's top-k candidates using the true predecessor token and pairwise successor scores. A position contributes only if its true token is in the top-k set. Hidden states and logits are detached, so this objective updates only the selector; backbone loss still updates the draft backbone.

For predicted positions $k=1,\ldots,7$, the executed backbone objective is:

$$
w_k=\exp\left(-\frac{k-1}{7}\right),\qquad
L_{\mathrm{draft}}=\frac{\sum_{k=1}^{7}w_k\,\mathrm{CE}(z_k,y_k)}{\sum_{k=1}^{7}w_k}.
$$

The selector scores candidate $c$ as $s_{k,c}=z_{k,c}+\langle E_{\mathrm{prev}}(y_{k-1})\odot Ph_k,E_{\mathrm{next}}(c)\rangle$. Its cross-entropy is averaged over eligible positions with the same normalized weights $w_k$. A sample's objective averages $L_{\mathrm{draft}}+1.0\,L_{\mathrm{selector}}$ over its anchors. `selector_weight=1.0` is a recorded experiment parameter, not an upstream constant.

The following excerpt is verbatim from [train_drafter.py](experiments/20260909-drafter-adaptation/source/round4/train_drafter.py), not a standalone program:

```python
    per_token = nn.functional.cross_entropy(logits[0].float(), labels, reduction="none")
    backbone = (per_token * weights).sum() / weights.sum()
    if not train_selector:
        return backbone, None
    selector = selector_loss(drafter, hidden.detach(), logits.detach(), input_ids, anchor, block,
                             weights, autocast)
    return backbone, selector
```

Candidate rescoring uses these actual lines:

```python
        pairwise = torch.einsum("pr,pkr->pk", pred_emb * projected[0], succ_emb)
        scores = unary[0].float() + pairwise.float()                              # [B-1, k]
```

This is the author's selector objective, not the official DFlash 2 training recipe. The snapshot's module header retains an obsolete statement that the selector is not trained; the later `selector_loss()` implementation, `--train-selector` flag and saved arguments identify the executed behavior. Archived source is unchanged.

<img src="experiments/20260909-drafter-adaptation/images/training-architecture-en.png" width="900" alt="Re-adapting the DFlash 2 draft model: frozen fine-tuned target as teacher, trainable five-layer draft backbone and selector as student, two separate losses">

*Original architecture diagram of the executed training step. Teacher: the fine-tuned target with its LoRA merged, frozen; its hidden states from layers 5, 19, 33, 47 and 61 are concatenated and projected once, and its token embedding and output head are reused without updates. Student: the five draft layers continue from the released checkpoint and receive the teacher features in every layer's key and value; the selector re-ranks the backbone's top-k candidates and is trained on detached inputs, so the two losses never move each other's parameters. Labels are read from the [diagram source](experiments/20260909-drafter-adaptation/images/training-architecture.json), checked against [train_drafter.py](experiments/20260909-drafter-adaptation/source/round4/train_drafter.py); the figure is an explanation, not runtime evidence.*

### Training Logs and Code

All four draft-training runs preserve per-step backbone and selector losses. This table is generated from the full histories, comparing the first and last 10% of steps with `max(1, steps // 10)` as the window. Loss trends describe optimization, not held-out quality or serving performance.

![Backbone and selector losses from four draft-training runs](experiments/20260909-drafter-adaptation/images/training-loss-en.png)

*Author's measurements, 2026-09-09 through 2026-09-10, H100 NVL, two epochs. Three English runs have 2,320 steps each; the Chinese run has 2,398. Curves show consecutive 50-step means with the final partial group retained, not confidence intervals. Source and image hashes are in [loss-figures.json](experiments/20260909-drafter-adaptation/images/loss-figures.json); the [figure generator](tools/make_readme_figures.py) reads the complete histories. Absolute losses across languages and targets are not a ranking.*

<!-- BEGIN TRAINING_LOSS -->
| Training run | Steps / window | Backbone loss: first / last | Selector loss: first / last |
| --- | --- | --- | --- |
| [English seed 20260908](experiments/20260909-drafter-adaptation/results/round3/training/drafter_v3_history.json) | 2320 / 232 | 2.0278 / 1.5448 | 0.8209 / 0.6064 |
| [English seed 1](experiments/20260909-drafter-adaptation/results/round4/training/drafter_v3_seed1_history.json) | 2320 / 232 | 2.0318 / 1.5081 | 0.8103 / 0.5854 |
| [English seed 2](experiments/20260909-drafter-adaptation/results/round4/training/drafter_v3_seed2_history.json) | 2320 / 232 | 2.0126 / 1.5282 | 0.7989 / 0.6043 |
| [Chinese seed 20260908](experiments/20260909-drafter-adaptation/results/round4/training/drafter_zh_history.json) | 2398 / 239 | 3.2205 / 2.2704 | 1.4236 / 1.0523 |
<!-- END TRAINING_LOSS -->

Target LoRA has separate [English loss records](experiments/20260909-drafter-adaptation/results/round3/training/adapter_v2_summary.json) and [Chinese loss records](experiments/20260909-drafter-adaptation/results/round4/training/adapter_zh_summary.json). Readable [Round 3 logs](experiments/20260909-drafter-adaptation/logs/round3/) and [Round 4 logs](experiments/20260909-drafter-adaptation/logs/round4/) retain training metrics, stage/terminal markers and server counters. [provenance.json](experiments/20260909-drafter-adaptation/evidence/provenance.json) binds source hashes, retained line numbers and public-file hashes. These are explicitly excerpted public projections; full raw logs and orchestration scripts containing private paths remain in the author's archive.

### Held-Out and Serving Evaluation

**Same-text draft comparison:** both draft models read identical cached target answers. First-offset agreement checks the first prediction in each block; joint-prefix acceptance length is one plus the mean leading-correct run. The fixed eight-token anchor grid differs from runtime re-anchoring after rejection, so these are teacher-forced metrics. Only matching cache and text hashes permit a paired bootstrap.

**Runtime checks:** the HF reference decoder and vLLM each perform real drafting and verification. End-to-end acceptance, server accepted/drafted counters and client throughput remain separate measurements, none a substitute for answer grading.

<!-- BEGIN ADAPTATION_TABLE -->
#### First-Offset Agreement

| Setting / draft path | Released / adapted | 95% interval of difference | Paired prompts |
| --- | --- | --- | --- |
| A / seed 20260908 | 0.857 / 0.848 | -0.019, +0.002 | 193 |
| A / seed 1 | 0.857 / 0.845 | -0.024, +0.000 | 193 |
| A / seed 2 | 0.857 / 0.840 | -0.029, -0.005 | 193 |
| B / selector | 0.677 / 0.707 | +0.015, +0.044 | 200 |
| B / argmax | 0.685 / 0.718 | +0.019, +0.048 | 200 |

#### Joint-Prefix Acceptance Length

| Setting / draft path | Released / adapted | 95% interval of difference | Paired prompts |
| --- | --- | --- | --- |
| A / seed 20260908 | 4.33 / 4.33 | -0.056, +0.069 | 193 |
| A / seed 1 | 4.33 / 4.35 | -0.044, +0.088 | 193 |
| A / seed 2 | 4.33 / 4.35 | -0.042, +0.095 | 193 |
| B / selector | 2.85 / 3.08 | +0.163, +0.295 | 200 |
| B / argmax | 2.78 / 3.00 | +0.157, +0.274 | 200 |

Each language requested 200 prompts; the table shows evaluable pairs, with short-output exclusions retained in the records. A uses the selector. B's argmax row disables it on the same trained weights; this is not a training ablation. Five comparisons with two metrics give ten intervals, using 2,000 prompt-level bootstrap resamples without multiplicity correction.

#### vLLM Serving Measurements

Each fine-tuned target is served without speculation, with the released draft model and with the adapted draft model, once per route. Each concurrency level measures 40 prompts with `max_tokens=256`. A's serving run covers only seed 20260908; the other two seeds were not serving-tested.

| Metric | A / en | B / zh |
| --- | --- | --- |
| Throughput tok/s, concurrency 1 | 53.5 / 162.2 / 158.0 | 53.6 / 97.1 / 106.0 |
| Throughput tok/s, concurrency 4 | 184.7 / 490.0 / 485.3 | 194.5 / 323.6 / 349.4 |
| Server acceptance length | 4.19 / 4.06 | 2.39 / 2.61 |

Throughput cells list no speculation / released / adapted; acceptance cells list released / adapted. Acceptance is derived from cumulative logged accepted/drafted counts, including warmup and both concurrency levels, so its denominator differs. No serving-significance claim is made; answer quality was not graded.

#### Setting B Serving Re-test (Round 5)

On 2026-09-13 the three serving routes of setting B were re-run in a fresh VM session with a fresh vLLM install: same weights, same 40 prompts, same seed and engine flags. Each route started the server twice (pass A ordered no speculation → released → adapted, pass B reversed) and ran the client twice per server, giving four throughput observations per cell. The table reports means with raw ranges and makes no distributional assumption.

| Concurrency | No speculation | Released | Adapted | Adapted / released | Ranges overlap |
| --- | --- | --- | --- | --- | --- |
| 1 | 53.2 [53.0–53.6] | 96.6 [96.3–97.0] | 105.4 [105.1–105.8] | +9.1% | no |
| 4 | 194.4 [194.2–194.7] | 323.9 [323.5–324.4] | 349.1 [348.7–349.4] | +7.8% | no |
| 8 | 336.3 [335.5–337.5] | 531.9 [529.9–533.5] | 577.1 [575.3–578.5] | +8.5% | no |

Throughput in tok/s; each cell is mean [min–max] over 4 observations. The observations are timing repeats of the same deterministic greedy decode, so the ranges bound measurement jitter, not prompt-set sampling variance; the 40 prompts remain a single sample. Byte identity at concurrency 1 (by `text_sha256`): released and adapted draft models produce 40/40 identical outputs in every run; no-speculation and released speculative decoding agree on 21/40; the same route across the two server starts agrees on 40/40, 40/40, 40/40. Concurrency 4 and 8 counts are in `round5.text_identity` of the [summary](experiments/20260909-drafter-adaptation/data/summary.json).

#### Prompt-Set Variance and Higher Concurrency (Round 6)

Round 5's ranges cover timing jitter only. To see whether the gain survives a different prompt sample, on 2026-09-14 the same 200 held-out Chinese prompts were split in file order into 5 blocks of 40 (block 0 is the Round 4/5 set), each serving route started one server, and every block was measured once at concurrency 1/4/8/16. Each cell below is the adapted-over-released throughput gain on that block; the mean and minimum are computed from the five numbers with no distributional assumption.

| Concurrency | b0 | b1 | b2 | b3 | b4 | Mean | Min | All 5 positive |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | +9.0% | +9.4% | +8.9% | +5.3% | +6.0% | +7.7% | +5.3% | yes |
| 4 | +7.7% | +10.8% | +10.5% | +6.2% | +5.5% | +8.1% | +5.5% | yes |
| 8 | +8.7% | +2.1% | +8.6% | +3.9% | +7.0% | +6.1% | +2.1% | yes |
| 16 | +13.6% | +8.7% | +12.5% | +8.1% | +3.0% | +9.2% | +3.0% | yes |

| Route | c1 | c4 | c8 | c16 |
| --- | --- | --- | --- | --- |
| Released / no speculation | 1.81× | 1.68× | 1.53× | 1.36× |
| Adapted / no speculation | 1.96× | 1.81× | 1.62× | 1.49× |

The gain is positive in all 20 block×concurrency cells, but its size depends on the prompt block: block 0, the Round 4/5 set, sits at the high end, and other blocks drop to 2.1%. Quote the mean and per-block range rather than block 0 alone. The second table shows five-block mean speedups: the released draft model loses about 25% of its speedup from concurrency 1 to 16, and the adapted model's relative gain stays positive at 16. Concurrency 16 equals the engine's `max-num-seqs`. Block 0 deviates from the Round 5 four-run means by at most 0.66%. At concurrency 1 the byte-identical counts between no-speculation and released speculative decoding are 21/24/20/21/21 per block (40 prompts each), and between released and adapted 40/40/40/40/40.

A block-0 attempt with `enable_thinking=true` and `max_tokens=2048` (concurrency 4/8) was also made the same day. The server generated and billed roughly 130 tokens per response, but the client received empty `content` and zero `reasoning_content` characters for every response; the mode the model actually ran in cannot be confirmed, and any byte-identity count would compare empty strings. The files are published under [results/round6/vllm/](experiments/20260909-drafter-adaptation/results/round6/vllm/) but **support no conclusion about thinking mode**; the adaptation gain under thinking remains unverified.
<!-- END ADAPTATION_TABLE -->

![Fine-tuned target served three ways: autoregressive, released DFlash 2 and re-adapted DFlash 2, concurrency 1, 4 and 8](images/finetuned-throughput-en.png)

*Setting B, Round 5. The fine-tuned target (Qwen3.8-27B + Chinese all-module LoRA) served autoregressively, with the released draft model and with the re-adapted one, on the same 40 Chinese prompts; four observations per cell, whiskers show min–max timing jitter, numbers inside bars are the speedup over autoregressive. Rendered from the [adaptation summary](experiments/20260909-drafter-adaptation/data/summary.json).*

![Per-position hit rate and paired difference of the released and re-adapted draft models against the fine-tuned target](images/finetuned-alignment-en.png)

*Setting B, Round 4. Teacher-forced on byte-identical target text and positions, 200 sequences, selector path. Left: the fraction of draft tokens matching the target's argmax at each position; right: k=1 hit rate and joint-prefix acceptance length with the paired difference and its 95% prompt-level bootstrap interval. These describe drafting, not answer correctness. Rendered from the same summary.*

![Re-adapted DFlash 2 throughput gain over the released draft across five prompt blocks and four concurrency levels, and speedup versus concurrency](images/readapted-gain-en.png)

*Setting B, Round 6. Left: per-block gain of the re-adapted draft model over the released one, five disjoint 40-prompt blocks at concurrency 1, 4, 8 and 16, one run per cell, red line = mean. Right: the five-block mean speedup of each draft model over autoregressive decoding. Rendered from the [adaptation summary](experiments/20260909-drafter-adaptation/data/summary.json); no thinking-mode data is included.*

**Setting A:** paired measurements show no draft-agreement improvement across the three training seeds. Only seed 20260908 was compared in vLLM, with no observed throughput gain. There is no matching base-target measurement on these English prompts, so whether fine-tuning harmed the released draft model is not established.

**Setting B:** same-text pairing shows higher draft agreement and joint-prefix acceptance, alongside higher vLLM server counters and throughput. This is a joint-training result; the selector training contribution was not isolated. Round 5 re-ran the three serving routes four times each in a fresh session: the adapted draft model exceeds the released one by 9.1% / 7.8% / 8.5% at concurrency 1/4/8 with non-overlapping ranges at every level, within 0.25 percentage points of the single Round 4 measurements (+9.2% / +8.0%). The two sessions share weights, prompts, seed and engine flags, and deterministic greedy decoding forces them to agree, so this is cross-session reproducibility rather than independent replication. At concurrency 1 the two draft models produce byte-identical output on 40/40 prompts: every accepted token is the target model's own argmax, so the draft model changes the number of verification steps, not the output. Swapping draft models should not be expected to change answers. Round 6 then split the 200 prompts into 5 blocks and measured each once: the gain is positive in all 20 block×concurrency cells, but the 40 prompts used in Rounds 4/5 sit at the high end; the five-block mean is +6% to +9% and the lowest single block is +2.1%. **Quote this mean and range externally, not Round 5's +9%.**

The base-target comparison is a separate cross-text diagnostic. The released draft model scores 0.720 first-offset agreement and 3.24 joint-prefix length on base-target outputs. Those outputs differ from the fine-tuned target's, so this comparison does not define a paired recovery fraction. In the 40-output screen, base answers average 255 tokens with 39 reaching the 256-token cap; fine-tuned answers average 121. Token-level repeated 4-gram fractions are 0.064 and 0.017 respectively. These are confounders, not demonstrated causes of the agreement difference.

**The opposing result remains.** In setting B, one 40-prompt run of the HF reference path `dflash_generate` gives end-to-end acceptance length 3.12 for the released draft model and 2.91 for the adapted one, opposite to the paired measurements and vLLM results. None of the 40 completions is byte-identical across draft models. That prevents same-text pairing; it does not justify discarding the result.

There is also a cross-engine acceptance gap between HF and vLLM. Batching, precision and cache paths were not aligned between engines, and the cause remains uninvestigated.

**Scope:** one target family, one dataset family and one GPU. The author selected these settings; they are not calibrated retraining thresholds.

The Chinese fine-tuned target failed the token-repetition screen: 11 of 40 responses contain a 4-gram at least three times, against a two-response limit. After the pipeline stopped, the author found 38 repetition failures and 39 length stops on the base target, then continued with a quality warning. Both failing does not establish that the screen is invalid or either target's answers are acceptable. A later review of the per-response records ([gates/target_zh.json](experiments/20260909-drafter-adaptation/results/round4/gates/target_zh.json)) found the largest `max_4gram_count` among the 11 flagged responses is 4, the `repeat_4gram` median across 40 responses is 0.009 with a maximum of 0.088 (the maximum on the English target that Rounds 1–2 confirmed as degenerate is not recorded in this repository); the repeated units are Chinese medical stock phrases and parallel clauses such as "according to the patient's" and "the most likely". The `>= 3` limit is a bare constant introduced during the English experiments with no calibration record, and four tokens cover roughly 2–4 Chinese characters, so the rule does not transfer across languages. The author's judgement is that this failure was a screen false positive; that is a judgement about the repetition metric, still not an answer grade.

[Inputs and split manifests](experiments/20260909-drafter-adaptation/inputs/) are published and checked against run hashes. The dataset revision was not pinned; a new download must pass the hash checks. Round 3 regenerated target text per run and stored only marginal agreement, so no paired intervals are reported for it. Weights are not distributed; their hashes remain in [provenance.json](experiments/20260909-drafter-adaptation/evidence/provenance.json).

#### Reusable Training Practices

1. **Measure the released draft model first.** All three English seeds reduced loss without improving paired agreement. Only seed 20260908 was serving-tested, with no observed throughput gain. Lower loss alone does not justify replacement.
2. **Train against the target that will serve.** Generate responses and extract hidden features, embeddings and output-head predictions from the same adapted target, not a mixture of base and fine-tuned targets.
3. **Record both losses.** Preserve `history`, `selector_history`, `gamma` and `selector_weight`. Falling backbone loss does not prove useful selector ranking.
4. **Save, reload, then evaluate.** Retain the checkpoint reload check, same-text held-out comparisons and all three vLLM routes.
5. **Keep failures in the evidence.** Screen failures, the opposing HF result, short-text exclusions and ungraded outcomes remain visible. Backbone and selector were trained together, so the experiment does not isolate the selector's contribution to gains.

### Result 4: Setting B's gain held across repeats, 5 prompt blocks and concurrency up to 16

Two follow-up measurements on Setting B check whether the Round 4 serving gain survives session restarts, different prompt samples, and higher concurrency (tables and per-block plots are inside [Held-Out and Serving Evaluation](#held-out-and-serving-evaluation) above):

- **Cross-session repeats (Round 5, 2026-09-13):** Four observations per cell across two server starts (order reversed between passes A and B) on the same 40 Chinese prompts gave mean gains of +9.1% (concurrency 1), +7.8% (concurrency 4), and +8.5% (concurrency 8), with non-overlapping min–max ranges at every concurrency level. Released and adapted draft models produced 40/40 byte-identical outputs at concurrency 1, while no-speculation and released speculative decoding matched on 21/40.
- **Disjoint prompt blocks and concurrency up to 16 (Round 6, 2026-09-14):** Splitting all 200 held-out Chinese prompts into five 40-prompt blocks (b0–b4) and testing concurrency 1, 4, 8 and 16 produced positive adapted-over-released gains in all 20 cells, with five-block means of +7.7% / +8.1% / +6.1% / +9.2% and a single-block minimum of +2.1%. Five-block mean speedup over autoregressive decoding decayed from 1.81× (concurrency 1) to 1.36× (concurrency 16) for the released draft model and from 1.96× to 1.49× for the adapted draft model. At concurrency 1, greedy speculative output matched greedy autoregressive output on 21/24/20/21/21 of 40 prompts per block (20–24/40), while released and adapted draft models matched on 40/40 in every block.
- **Unverified thinking mode:** A block-0 attempt on 2026-09-14 with `enable_thinking=true` and `max_tokens=2048` returned empty `content` and zero `reasoning_content` characters to the client (`CLIENT_RETRIEVED_NO_TEXT`) and is retained in [results/round6/vllm/](experiments/20260909-drafter-adaptation/results/round6/vllm/) without supporting any thinking-mode conclusion.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Inference comparison, stages C, G and S (2026-09-06) | 1 × H100 NVL | 29,116.01 s (8.1 h) of measured group time: C 928.51 s, G 387.09 s, S 27,800.41 s; stage F not run | Not priced: VM size not recorded |
| Grading the 1,920 responses with EvalPlus and Math-Verify | Not recorded | Not recorded | Not priced |
| Data split from medical-o1-reasoning-SFT (Rounds 3 and 4) | 1 × H100 NVL | Setting A: 2 s; setting B and the English 200-prompt set: 9 s | Not priced: VM size not recorded |
| Target LoRA fine-tuning (Rounds 3 and 4) | 1 × H100 NVL | Setting A: 3,600.4 s (1.0 h, 250 optimizer steps); setting B: 7,561.1 s (2.1 h, 500 optimizer steps) | Not priced: VM size not recorded |
| Target screens and released draft model measurements (Rounds 3 and 4) | 1 × H100 NVL | Setting A: 23 min 8 s; setting B: 32 min 27 s | Not priced: VM size not recorded |
| Corpus generation, 1,200 responses from the fine-tuned target (Rounds 3 and 4) | 1 × H100 NVL | Setting A: 29 min 51 s; setting B: 32 min 38 s | Not priced: VM size not recorded |
| Draft model and selector training, two epochs (Rounds 3 and 4) | 1 × H100 NVL | Setting A seed 20260908: 23 min 31 s for 2,320 steps; setting B: 24 min 29 s for 2,398 steps; setting A seeds 1 and 2: 47 min 21 s for both runs | Not priced: VM size not recorded |
| Evaluation of the trained draft models (Rounds 3 and 4) | 1 × H100 NVL | Setting A: 29 min 2 s; setting B: 15 min 40 s; English 200-prompt comparison of the released draft model and the three seeds: 10 min 47 s | Not priced: VM size not recorded |
| Export, vLLM install and the three serving routes (Rounds 3 and 4) | 1 × H100 NVL | Setting A: 14 min 20 s for the install and the three routes; the merge and export before it has no end marker. Setting B: 13 min 50 s (export 36 s, install 3 min 40 s, three routes 9 min 34 s) | Not priced: VM size not recorded |
| Serving re-test and prompt-block sweep (Rounds 5 and 6, 2026-09-13 and 2026-09-14) | 1 × H100 NVL | Total not recorded; the client measurement windows add up to 1,066.03 s (17.8 min) in Round 5 and 1,565.38 s (26.1 min) in Round 6, server starts not included | Not priced: VM size not recorded |
| Replay of serving steps 3 to 5 (2026-09-15) | 1 × H100 NVL (95,830 MiB) | Install and download not recorded; `/v1/models` ready after 135 s, 96 s and 105 s; one request per route took 14 s, 6 s and 4 s (baseline, MTP7, DFlash 2-7) | Not priced: VM size not recorded |
| Offline tests (step 1) | Your machine, no GPU | Under 10 seconds: 14 tests in 6.5 s on 2026-12-09 (Windows, Python 3.13) | No Azure charge |
| Validators and refusal suites (step 2) | Your machine, no GPU | Under 2 minutes: the four CI commands took 110 s on 2026-12-09; the reaggregation command was not timed | No Azure charge |

Where these come from: the inference times are the `measured_group_wall_s` values in [run.json](experiments/20260906-qwen38/evidence/run.json), from each group's first request to its last response. Round 3 (setting A, 2026-09-09) and Round 4 (setting B and English seeds 1 and 2, 2026-09-09 to 2026-09-10) times are the gaps between consecutive UTC stage markers in [phase_a.log](experiments/20260909-drafter-adaptation/logs/round3/phase_a.log), [phase_b.log](experiments/20260909-drafter-adaptation/logs/round3/phase_b.log), [phase_c.log](experiments/20260909-drafter-adaptation/logs/round3/phase_c.log), [round4_initial.log](experiments/20260909-drafter-adaptation/logs/round4/round4_initial.log) and [round4.log](experiments/20260909-drafter-adaptation/logs/round4/round4.log); the fine-tuning times are `wall_clock_seconds` in [adapter_v2_summary.json](experiments/20260909-drafter-adaptation/results/round3/training/adapter_v2_summary.json) and [adapter_zh_summary.json](experiments/20260909-drafter-adaptation/results/round4/training/adapter_zh_summary.json). The Round 5 and Round 6 windows add up `wall_seconds` over every concurrency level in [results/round5/vllm/](experiments/20260909-drafter-adaptation/results/round5/vllm/) and [results/round6/vllm/](experiments/20260909-drafter-adaptation/results/round6/vllm/). The replay times are `ready_s` and `client_s` in [replay-summary.json](experiments/20260906-qwen38/evidence/readme-replay-20260915/replay-summary.json). The offline times were measured for this page on 2026-12-09. The records call the GPU host a VM but name neither its Azure VM size nor its region, so no row is priced; a price would come from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026). The times leave out model downloads, VM start and stop, idle time between logged stages (4 h 55 min between the two Round 4 logs, and the unmarked end of the Round 3 merge and export), storage and network.

## Architecture and Boundaries

### Test Method

The three routes keep the target model, precision, tasks, output budget and sampling fixed while switching speculative configuration. Settings come from the [saved configuration](experiments/20260906-qwen38/evidence/configuration.json); observed loading checks are in `activation` in the [run evidence](experiments/20260906-qwen38/evidence/run.json).

See [Architecture and Test Setup](#architecture-and-test-setup) for the client, inference service and graders. Client and server share one host. Timing covers request dispatch through streamed response completion, excluding model startup and offline grading.

| Setting | 2026-09-06 run |
|---|---|
| Hardware | One H100 NVL; tensor parallelism 1 |
| Target | Qwen3.8-27B, BF16 |
| MTP | Native weights in the target checkpoint; not separately trained or converted |
| DFlash 2 | incoai's Qwen3.8-27B-DFlash2, BF16 |
| Engine | vLLM 0.28.0; Model Runner V2 observed loading |
| Candidates | Baseline: 0; MTP7 and DFlash 2-7: 7 each |
| Output budget | At most 16,384 tokens per task, including thinking |
| Thinking | Enabled and preserved; `reasoning_effort="xhigh"` |
| Sampling | temperature 1.0, top_p 0.95, top_k 20 |
| Pairing | Concurrency 1, 4, 8; seeds 20260906, 20260907, 20260908 |

The 32 task IDs per dataset were selected by a frozen SHA-256 ordering rule, independently of answers and scores. Routes share per-task seeds, which does not imply aligned random draws at every token. Code was graded by the official EvalPlus tools; math by the official Math-Verify tool.

#### Pinned Versions, Full Parameters and Request Examples

These links identify the actual versions used, not current model repository heads:

| Component | Pinned record |
|---|---|
| Target | [Qwen3.8-27B checkpoint](https://huggingface.co/Qwen/Qwen3.8-27B/tree/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0) |
| DFlash 2 | [Qwen3.8-27B-DFlash2 checkpoint](https://huggingface.co/incoai/Qwen3.8-27B-DFlash2/tree/dedf8df68adfb1afeaf7b7480c0a0243108177b4), architecture `DFlash2DraftModel` |
| vLLM | [0.28.0 source](https://github.com/vllm-project/vllm/tree/2cf0a6915ce544dc493a0990f2ea38d81601128a) |
| EvalPlus | [Pinned source](https://github.com/evalplus/evalplus/tree/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e), official sanitize/evaluate CLI |
| Math-Verify | [Pinned source](https://github.com/huggingface/Math-Verify/tree/ba3d3aaff23b3f4cac7a14672b4f6e293d97c98b), official `evaluate_model_outputs.py` |

Remaining settings: `min_p=0.0`, `presence_penalty=0.0`, `repetition_penalty=1.0`. The template sets `enable_thinking=true` and `preserve_thinking=true`. Scheduling limits are `max_model_len=32768`, `max_num_seqs=16`, `max_num_batched_tokens=16384`.

Client and server run on the same machine, with closed-loop fixed-concurrency dispatch over loopback in the frozen request order. Equal client concurrency does not imply identical GPU batch shapes. Archived route labels are `baseline`, `mtp7`, `dflash2_7`; the base configuration seed is 20260906.

[Request examples](experiments/20260906-qwen38/evidence/request-examples.json) retain prompts, full payloads and hashes for `HumanEval/69` and `MATH-500/100` from the first baseline group. `raw_correct` records official correct verdicts; `normal_correct` also requires `finish_reason=stop`. They happen to agree in the 2026-09-06 S stage. Offline analysis uses saved grades and does not regrade answers.

### Architecture and Test Setup

The client and inference service share one host and communicate over loopback. Only one server mode runs at a time: baseline, MTP or DFlash. Switching modes keeps the client API unchanged. Client-side timing and grading of complete answers are separate from model inference.

<img src="experiments/20260906-qwen38/images/test-flow-en.png" width="420" alt="Test flow: client, inference service, draft model, records, grading and summaries">

*Original test-flow diagram based on the executed [runner](experiments/20260906-qwen38/source/campaign_runner.py), [stream timing](experiments/20260906-qwen38/source/stream_metrics.py) and [grader integration](experiments/20260906-qwen38/source/scoring.py); source in [test-flow-en.mmd](experiments/20260906-qwen38/images/test-flow-en.mmd). It separates inference, client measurements and grading; the three server modes do not run simultaneously.*

Draft Model adaptation follows a separate training path. Its stages also run on one GPU, without keeping the inference server resident during training:

<img src="experiments/20260909-drafter-adaptation/images/training-flow-en.png" width="420" alt="Draft Model-adaptation data and model flow">

*Original training-flow diagram based on [target training](experiments/20260909-drafter-adaptation/source/round4/finetune_target.py), [corpus generation](experiments/20260909-drafter-adaptation/source/round4/generate_responses.py), [draft training](experiments/20260909-drafter-adaptation/source/round4/train_drafter.py) and [paired measurement](experiments/20260909-drafter-adaptation/source/round4/analyze_predictability.py). The same figure generator renders the [diagram source](experiments/20260909-drafter-adaptation/images/training-flow.json). Training, save/reload and outcome evaluation are separate checks; the diagram is not runtime proof.*

### What This Repository Delivers

| Goal | Provided assets | Practical benefit |
|---|---|---|
| Start all three inference routes | Pinned weights, complete launch commands and identical request examples | Avoid assembling MTP, DFlash and client settings from scratch |
| Select a route for further evaluation | Throughput, latency, correct counts and length stops on the same tasks | Compare speed and quality together, including cases where faster tokens do not deliver correct answers sooner |
| Adapt a draft model | Target LoRA, self-generated corpus, draft training, checkpoint reload and serving export | Compare keeping the released draft model with retraining instead of assuming retraining is necessary |
| Train the selector | `selector_loss()`, `--train-selector`, training histories and executed code | Understand candidate rescoring and gradient boundaries without attributing joint-training gains to one component |
| Reuse the training method | Fixed splits, frozen targets, same-text pairing, separate loss histories and serving rechecks | Do not replace answer-quality acceptance with lower training loss or higher draft agreement |
| Check the selection evidence | Per-group records, grader integration, analysis and tests | Trace the reported numbers and design acceptance tests for your own workload |

This is a deployment reference and test evidence, not a production-validated hosted service. Preparation and scheduling for the full 27-group experiment do not yet have a standalone public entry point; see [Reproduction Scope](#reproduction-scope).

MTP, DFlash and the released checkpoints are upstream work. This repository contributes training and measurement implementations, controlled comparisons and traceable evidence. Customers supply compatible hardware, workload data and answer-quality criteria. Trained weights are not redistributed; code and loss histories are inspectable.

### Compatibility and Limits

**Does modifying the target require retraining its draft model? Not automatically.** The published checkpoint used here is `incoai/Qwen3.8-27B-DFlash2`, intended for `Qwen/Qwen3.8-27B`. Reuse with another target needs compatible architecture, tokenizer, hidden features and output head, followed by workload-specific evaluation. A shared family name does not establish compatibility; fine-tuning alone does not establish incompatibility.

Native MTP likewise needs compatible model architecture, MTP weights and engine support. Enabling a serving flag is not a method for creating missing MTP weights.

**DFlash: Block Diffusion for Flash Speculative Decoding** uses a small block-diffusion model to draft several tokens in parallel, conditioned on the target's hidden features. For adaptation, the teacher is the exact target that will serve requests, including any adapter. The starting student is an existing draft checkpoint. Prompts come from the intended workload; the teacher generates responses, and its parameters remain frozen while the draft parameters are updated. This is continuation training, not training a draft model from scratch.

The following describes the [DFlash paper, Sections 4.2 and A.1](https://arxiv.org/html/2602.06036v2#S4.SS2), not a reproduction of the complete DFlash 2 training recipe.

- **Training responses:** The paper uses about 800K samples from Nemotron Post-Training V2 and CodeAlpaca, with target-generated responses. That is its experimental scale, not a demonstrated minimum for every adaptation.
- **Conditioning:** Hidden states from five target layers, sampled between the second and the third-to-last layer, are concatenated, projected once, and injected into the key and value entries of every draft layer.
- **Block construction:** Anchor tokens are sampled at random from the response; the remaining positions of each block are masked and predicted in parallel.
- **Loss:** Cross-entropy is weighted by `exp(-(k-1)/gamma)` over the position `k` inside a block, because an error early in a block invalidates every later position.
- **Shared parameters:** The target, its token embedding and its language-model head remain frozen; training updates the draft model rather than the target.

Fine-tuning can change the target's features and token predictions. Which parameters change depends on the tuning recipe; an adapter does not necessarily update the embedding or output-head weights. These dependencies motivate a comparison, not a conclusion that the released draft model must fail or that adaptation must improve it.

**Measure three different outcomes.** Draft-token agreement measures how well the draft predicts the target; answer quality measures whether the final response solves the task; throughput and latency measure the actual service. A lower training loss or higher draft agreement cannot substitute for graded answers and faster serving. Speculative decoding's theoretical output-distribution guarantee assumes a correct verification and sampling implementation. It is not evidence that a particular engine, precision or cache path preserves answers.

The paper provides one adaptation example: [Section 5.4, Table 4](https://arxiv.org/html/2602.06036v2#S5.SS4) adapts a Qwen3.5-27B DFlash draft model using 1.6K LongAlign-10K samples for three epochs. On HotpotQA at 16K context, acceptance length changes from 3.61 to 6.05. This is the authors' long-context result, not this repository's Qwen3.8-27B fine-tuned-target result or a general time/cost guarantee.

| Situation | What to establish before adoption |
|---|---|
| Target with an intended released draft model | Compare no speculation and the released draft model under the same workload, concurrency and output-quality criteria |
| Fine-tuned target with a compatible released draft model | Test the released draft model first. If adapting it, compare both draft checkpoints against the same frozen target; save and reload the adapted checkpoint before evaluation |
| No compatible draft checkpoint | Treat training a new draft model as a separate project. An existing-checkpoint adaptation result does not demonstrate from-scratch training capability |

The repository keeps inference-comparison and draft model-adaptation evidence separately. Continuation training was executed and evaluated for the recorded target and data settings, not validated as a universal recipe. Offline checks verify saved records; they do not certify training or answer quality in a fresh environment.

#### How MTP and DFlash Differ

Speculative decoding uses a smaller draft model to propose candidates, then asks the target model to verify them. The target still controls which tokens enter the output.

| Aspect | MTP7 (2026-09-06 run) | DFlash 2-7 (2026-09-06 run) |
|---|---|---|
| Draft weights | MTP weights shipped in the Qwen3.8 checkpoint | A DFlash 2 checkpoint trained for the target |
| Candidate production | Sequential draft steps in the tested vLLM path | Block diffusion to draft a block in parallel |
| Candidates per cycle | 7 tokens | 7 tokens |
| Verification | The same Qwen3.8 target model | The same Qwen3.8 target model |

Seven is a candidate count, not network depth. One forward pass still traverses the draft model's layers. Whether MTP weights are published separately depends on the model; the 2026-09-06 packaging is not a universal definition of MTP.

The benefit depends on drafting and verification time per cycle, and how many tokens that cycle actually advances. More candidates need not be faster; acceptance rate is not answer accuracy. Algorithmic distribution guarantees also require a correct engine implementation and do not replace deployment quality tests.

See the [DFlash paper](https://arxiv.org/abs/2602.06036) and [pinned vLLM source](https://github.com/vllm-project/vllm/tree/2cf0a6915ce544dc493a0990f2ea38d81601128a) for mechanism context, and the [recorded configuration](experiments/20260906-qwen38/evidence/configuration.json) for the 2026-09-06 settings.

#### Scope of the Conclusion

- Results describe this fixed configuration and subset; they do not prove statistical significance, distribution equivalence or formal noninferiority.
- Throughput, client latency and correct-answer delivery measure different things. They are not interchangeable and do not establish isolated GPU-kernel performance.

#### What Training From Scratch Would Take

This repository has **not** trained a DFlash draft model from scratch. Everything above starts from the released checkpoint. The only random-initialization run was a CPU canary on a toy configuration (hidden size 128, vocabulary 512), using [`stage0_gradient_canary.py`](experiments/20260909-drafter-adaptation/source/round4/stage0_gradient_canary.py): 30 steps in the author's single run; its loss values were not recorded because the log was not archived. It shows that gradients reach the draft layers, the fused target-feature projection and the norms while the frozen target receives none. It does not show that a real-size draft model converges, and it is not evidence of from-scratch capability.

The paper's recipe ([Section 5 and Appendix A.1](https://arxiv.org/html/2602.06036v2#A1.SS1)): about 800K prompts from Nemotron Post-Training V2 and CodeAlpaca with responses regenerated by the target; 6 epochs, AdamW at 6e-4, cosine schedule with 4% warmup, sequences up to 3,072 tokens, and 512 anchor positions per sequence trained jointly through one sparse attention mask. The paper's ablations use 100K samples and reach roughly three quarters of the full-data speedup (Qwen3-4B on MATH-500: 4.71× versus 6.09×). The paper names H200 GPUs but not the GPU count or training hours.

What the code in this repository lacks for that recipe, in order of cost:

1. `dflash` 0.1.0 constructs `GroupedDynamicCausalConv.base_kernel` with `torch.empty`. Built from a config instead of a checkpoint, the first forward pass is NaN. The canary initializes it as an identity tap; that fix has not been exercised at real size.
2. `train_drafter.py` processes 8 anchors per sequence, one block per forward pass. The paper's 512 anchors through one sparse-attention pass is about 64× more draft supervision per target forward. On this loop, paper-scale training would cost thousands of GPU-hours.
3. The DFlash 2 candidate-selector objective is the author's construction and has only run from released weights. A from-scratch pilot should target the paper's DFlash architecture without the selector, for which z-lab publishes reference checkpoints to compare against.
4. `generate_responses.py` uses Hugging Face `generate` at batch 8; its output tokens per second on the 27B target were not recorded. Paper-scale data needs a serving engine.
5. Single GPU only; no data-parallel training.

Order-of-magnitude estimates, extrapolated from the measured 0.61 s per training step and the vLLM throughput above, and assuming items 1–5 are done first:

| Run | Target | Data | GPUs | Time |
|---|---|---|---|---|
| Smallest defensible from-scratch pilot | Qwen3-8B, compared against z-lab's public DFlash checkpoint | 100K prompts, self-generated responses, 6 epochs | 1–2 H100-class | About half a day to one day of generation, then two to four days of training on one GPU |
| Paper scale | Qwen3-8B | 800K prompts, 6 epochs | About 8 | Three to four days |
| Paper scale | Qwen3.8-27B | 800K prompts, 6 epochs | At least 8, each with more than 94 GiB (the paper used H200) | About 1.5 days of generation on 4 GPUs, then about a week of training; one 94 GiB GPU already peaked at 86 GiB at sequence length 1,024 |

These are estimates, not measurements. The defensible statement today: the adaptation path is measured; the training objective is implemented and shown to raise paired draft agreement; from-scratch training at real size has not been demonstrated.

### Tools and Evidence

| Path | Contents |
|---|---|
| [`docs/`](docs/) | Offline verification guide ([TESTING.md](docs/TESTING.md) and [TESTING_CN.md](docs/TESTING_CN.md)) |
| [`tests/`](tests/) | Top-level standard-library offline suite ([test_offline.py](tests/test_offline.py)) checking pure helpers, data hashes, README result parity and both experiment validators |
| [`experiments/20260906-qwen38/`](experiments/20260906-qwen38/) | The 2026-09-06 inference comparison: group records, summary, evidence, executed source snapshots, analyzer, validator, tests and the test-flow diagram |
| [`experiments/20260909-drafter-adaptation/`](experiments/20260909-drafter-adaptation/) | The draft model-adaptation experiment: exported per-request results for both drift regimes, executed script snapshots, provenance hashes, analyzer, validator and tests |
| [`images/`](images/) | Result figures for both READMEs: bilingual throughput, accuracy-alignment, fine-tuned-throughput, fine-tuned-alignment and re-adapted-gain figures with their [hash record](images/result-figures.json) |
| [`tools/make_readme_figures.py`](tools/make_readme_figures.py) | Regenerates every figure above from the two published summaries (`--results-only`, `--adaptation-only`); needs a CJK font and [the pinned Matplotlib](experiments/20260906-qwen38/requirements-figures.txt) |
| [`LICENSE`](LICENSE) | License covering this directory |

#### Evidence and Code

| Entry | What to verify |
|---|---|
| [Runner](experiments/20260906-qwen38/source/campaign_runner.py) | The dispatch, timing and campaign-control code used in the 2026-09-06 run |
| [Grader integration](experiments/20260906-qwen38/source/scoring.py), [stream timing](experiments/20260906-qwen38/source/stream_metrics.py) | Response/grade binding, token accounting and latency calculation |
| [Configuration](experiments/20260906-qwen38/evidence/configuration.json), [requests](experiments/20260906-qwen38/evidence/request-examples.json) | Fixed settings and two hashed actual payloads |
| [Experiment record](experiments/20260906-qwen38/evidence/run.json) | Coverage, activation checks, measured durations and source-member hashes |
| [Groups](experiments/20260906-qwen38/data/groups.json), [summary](experiments/20260906-qwen38/data/summary.json) | Task IDs, saved scores, timing, counters and matched comparisons |
| [Analyzer](experiments/20260906-qwen38/analyze_results.py), [validator](experiments/20260906-qwen38/validate_report.py), [tests](experiments/20260906-qwen38/test_report.py) | Reaggregation and checks that this document's tables, links, badges and evidence agree |
| [Adaptation results](experiments/20260909-drafter-adaptation/results/), [summary](experiments/20260909-drafter-adaptation/data/summary.json), [provenance](experiments/20260909-drafter-adaptation/evidence/provenance.json), [scripts](experiments/20260909-drafter-adaptation/source/) | Per-request draft model agreement, acceptance and vLLM records for both regimes; weight, data and log hashes; the training and measurement scripts as executed |

These are snapshots of the executed source, not a complete fresh-GPU installation bundle. **Complete raw answers and SSE streams remain privately archived by the author and are not redistributed here.** The public files exclude infrastructure locators and credentials. Archive and member hashes describe provenance, not independent proof of runtime behavior.

#### Official Sources

- [Classical speculative decoding](https://proceedings.mlr.press/v202/leviathan23a.html)
- [DFlash paper](https://arxiv.org/abs/2602.06036) and [project source](https://github.com/z-lab/dflash)
- [vLLM 0.28.0](https://github.com/vllm-project/vllm/releases/tag/v0.28.0)
- [EvalPlus](https://github.com/evalplus/evalplus) and [MATH-500 provenance](https://github.com/openai/prm800k#math-splits)

## Steps

These steps verify every published number offline on any machine and reproduce the three serving routes or draft model adaptation on an H100 NVL.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse checkout and run top-level offline tests | `git clone --filter=blob:none --sparse ...`, `python -m unittest discover -s tests -v` | tests under 10 s; checkout not recorded |
| 2 | your machine | run both experiment validators, refusal suites and summary reaggregation | `validate_report.py`, `unittest discover`, `analyze_results.py --groups` | not recorded |
| 3 | H100 NVL host | create Python 3.12 serving venv and download pinned weights (~59.4 GB) | `pip install vllm==0.28.0 torch==2.13.0 transformers==5.17.0`, `hf download` | not recorded |
| 4 | H100 NVL server terminal | launch one vLLM route at a time (baseline, MTP7 or DFlash 2-7) | `python -I -B -m vllm.entrypoints.openai.api_server "${COMMON[@]}" ...` | 96 s to 135 s to `/v1/models` ready (2026-09-15 replay) |
| 5 | H100 NVL client terminal | send recorded `request-examples.json` payload over SSE | `curl --fail-with-body ... http://127.0.0.1:18080/v1/chat/completions` | 4 s to 14 s for 1 request per route (2026-09-15 replay) |
| 6 | H100 NVL host | fine-tune target LoRA, generate corpus, train draft model and selector, reload and evaluate | `finetune_target.py`, `generate_responses.py`, `train_drafter.py`, `analyze_predictability.py` | 0.61 s per draft-training step (2,320–2,398 steps); stage times in [Time and cost](#time-and-cost) |
| 7 | H100 NVL host | export vLLM draft + merged target, serve each route and benchmark | `export_drafter_for_vllm.py`, `vllm.entrypoints.openai.api_server`, `vllm_client_bench.py` | 13 min 50 s for setting B; see [Time and cost](#time-and-cost) |

Prerequisites:

- **Offline replay (steps 1–2):** Python 3.10 or newer with standard library only; no GPU, network, credentials or third-party packages required.
- **Inference serving (steps 3–5):** Linux x86_64, Bash, Python 3.12, CUDA-13-compatible NVIDIA driver, one H100 NVL (95 GB class; tested on 95,830 MiB), and tens of GB of disk space for the 55.56 GB [target checkpoint](https://huggingface.co/api/models/Qwen/Qwen3.8-27B/tree/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0) and 3.85 GB [draft checkpoint](https://huggingface.co/api/models/incoai/Qwen3.8-27B-DFlash2/tree/dedf8df68adfb1afeaf7b7480c0a0243108177b4).
- **Draft model adaptation (steps 6–7):** Same H100 NVL class GPU (float32 draft master weights peaked at about 86 GiB; 80 GB GPUs are not validated), plus disk space for the base model, draft, trained checkpoints and an additional merged target of roughly 52 GB (the estimate in [`finetune_target.py`](experiments/20260909-drafter-adaptation/source/round4/finetune_target.py)).

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Speculative-Decoding
cd Deep-Learning/Speculative-Decoding

python -m unittest discover -s tests -v
```

The offline test suite needs no GPU or network access and ends with:

```text
Ran 14 tests in <n>s

OK
```

See [docs/TESTING.md](docs/TESTING.md) for what each test class asserts and [tests/test_offline.py](tests/test_offline.py) for the test code.

### Tests and Offline Replay

Every check below is offline: it reads saved records and this document. None of them starts a server, sends a request or regrades an answer.

| Check | Command | Accepted when |
|---|---|---|
| Report and evidence consistency | `validate_report.py` | Prints `REPORT_GATE=PASS` with one `RULE ... PASS` line per rule and exits 0 |
| Drift and refusal tests | `unittest discover` | All tests pass; each injected defect (changed table value, altered request, edited image, stale source, forged validation record, missing badge, collapsed section, nested Markdown) is rejected with its own error |
| Independent reaggregation | `analyze_results.py --groups` | The regenerated `summary.json` equals the published one |
| Adaptation summary and table | `experiments/20260909-drafter-adaptation/validate_report.py` | Recomputes every adaptation number from per-request records, requires the paired bootstrap to run only on byte-identical target text, scans for private identifiers and prints `ADAPTATION_GATE=PASS` |

Prerequisites: Python 3.10+ and its standard library, run from `Deep-Learning/Speculative-Decoding`. No GPU, network, credentials or extra packages are needed. The dedicated CI runs these checks on Windows and Linux with Python 3.10 and 3.12.

Not covered by these tests: fresh inference, official regrading, GPU-kernel behavior, and the figure generator, which needs Matplotlib and a CJK font and is therefore run manually.

```bash
python experiments/20260906-qwen38/validate_report.py
python -m unittest discover -s experiments/20260906-qwen38 -p "test_*.py"
python experiments/20260909-drafter-adaptation/validate_report.py
python -m unittest discover -s experiments/20260909-drafter-adaptation -p "test_*.py"
```

Validation should print `REPORT_GATE=PASS` and `ADAPTATION_GATE=PASS`, all tests should pass, and every command should exit with code 0. They check that this document's tables, saved scores and file hashes agree.

To independently check summary values from the per-group records:

```bash
python experiments/20260906-qwen38/analyze_results.py --groups experiments/20260906-qwen38/data/groups.json --output experiments/20260906-qwen38/regenerated
```

Compare `summary.json` in the output directory with the [published summary](experiments/20260906-qwen38/data/summary.json). The program only reads saved grades, counts and timing; it does not execute generated answers.

### Inference Serving and Requests

#### 1. Distinguish Target And Draft Weights

The roughly 3.8 GB file is the **DFlash 2 draft model, not the complete Qwen3.8-27B target or its MTP weights**. Do not pass it as `--model` with `method=mtp`. All three routes load the complete target checkpoint:

| Route | Target | Speculative configuration |
|---|---|---|
| Baseline | Qwen3.8-27B | Omit `--speculative-config` |
| MTP7 | Same target checkpoint, using its native MTP weights | `method="mtp"`, without a separate draft model |
| DFlash 2-7 | Same target plus the matched DFlash 2 draft | `method="dflash"`, with `model` pointing to the draft directory |

The archive records 18 target `.safetensors` files totaling 55,563,006,776 bytes (about 55.56 GB), and one draft weight file of 3,848,817,896 bytes (about 3.85 GB / 3.58 GiB), matching the Hugging Face file listings of the [target](https://huggingface.co/api/models/Qwen/Qwen3.8-27B/tree/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0) and [draft](https://huggingface.co/api/models/incoai/Qwen3.8-27B-DFlash2/tree/dedf8df68adfb1afeaf7b7480c0a0243108177b4) at the pinned revisions. These are disk weight sizes, not total inference VRAM. **DFlash 2 is the checkpoint name; this vLLM version still uses `dflash`, not `dflash2` or `draft_model`, as the method.**

The commands use Linux x86_64, Bash and Python 3.12. The measured hardware was one H100 NVL, with a CUDA-13-compatible NVIDIA driver and enough VRAM for target, draft, KV cache and workspace. Capacity and numerical behavior on other GPUs need separate validation.

#### 2. Prepare Pinned Versions

Run every command below from `Deep-Learning/Speculative-Decoding` in this repository. Create the environment only for a first installation; activate an existing verified environment with the same versions instead of rebuilding it. Downloads require tens of GB of disk space.

```bash
python3 -m venv "$HOME/.venvs/qwen38-specdec"
source "$HOME/.venvs/qwen38-specdec/bin/activate"
python -m pip install 'vllm==0.28.0' 'torch==2.13.0' 'transformers==5.17.0'
python -m pip check

export MODEL_ROOT="$HOME/models/qwen38"
hf download Qwen/Qwen3.8-27B \
	--revision 1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0 \
	--local-dir "$MODEL_ROOT/target"
hf download incoai/Qwen3.8-27B-DFlash2 \
	--revision dedf8df68adfb1afeaf7b7480c0a0243108177b4 \
	--local-dir "$MODEL_ROOT/draft"
```

The directories must contain configuration, all weight shards and the target tokenizer, not a single shard alone. Key package versions come from the recorded installation; future resolution of all transitive dependencies is not guaranteed to reproduce identical environment bytes.

#### 3. Set Shared Server Parameters

Run once in the server terminal. All routes use this Bash array. Keep `dflash` out of the target's local path to avoid confusing path-based model identification with its actual role. Each launch writes logs to a separate directory under `$HOME/specdec-runs/`, preserving previous results.

```bash
set -euo pipefail
export VLLM_USE_V2_MODEL_RUNNER=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export RUN_DIR="$HOME/specdec-runs/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$RUN_DIR"

COMMON=(
	--model "$MODEL_ROOT/target"
	--served-model-name Qwen/Qwen3.8-27B
	--dtype bfloat16 --tensor-parallel-size 1
	--max-model-len 32768
	--max-num-seqs 16 --max-num-batched-tokens 16384
	--gpu-memory-utilization 0.9
	--no-enable-prefix-caching --kv-cache-dtype auto
	--attention-backend FLASH_ATTN --mamba-ssm-cache-dtype float32
	--reasoning-parser qwen3 --stream-interval 1
	--generation-config vllm --seed 20260906
	--limit-mm-per-prompt '{"image":0,"video":0,"audio":0}'
	--host 127.0.0.1 --port 18080
)
```

The target and KV cache use BF16, while the Mamba SSM cache is fixed to FP32. `max-num-seqs=16` is the server scheduler limit, not a requirement to send 16 concurrent client requests. `generation-config=vllm` prevents model-directory generation defaults from replacing explicit experiment settings.

#### 4. Start One Route

**Run only one route on this GPU and port at a time.** Finish a route, press `Ctrl+C` in its server terminal and use `nvidia-smi` to confirm that service has exited before starting the next one.

Baseline without speculation:

```bash
python -I -B -m vllm.entrypoints.openai.api_server "${COMMON[@]}" \
	2>&1 | tee "$RUN_DIR/baseline-server.log"
```

MTP7 using weights in the target checkpoint:

```bash
python -I -B -m vllm.entrypoints.openai.api_server "${COMMON[@]}" \
	--speculative-config '{"method":"mtp","num_speculative_tokens":7,"rejection_sample_method":"standard"}' \
	2>&1 | tee "$RUN_DIR/mtp7-server.log"
```

DFlash 2-7 with its additional draft checkpoint:

```bash
python -I -B -m vllm.entrypoints.openai.api_server "${COMMON[@]}" \
	--speculative-config "{\"method\":\"dflash\",\"model\":\"$MODEL_ROOT/draft\",\"num_speculative_tokens\":7,\"rejection_sample_method\":\"standard\"}" \
	2>&1 | tee "$RUN_DIR/dflash2_7-server.log"
```

In another terminal on the same host, check that `curl --fail http://127.0.0.1:18080/v1/models` returns `Qwen/Qwen3.8-27B`. Also inspect the startup log for the actual mode, V2 runner and precision; DFlash must load `DFlash2DraftModel`. Readiness proves loading only; send the real request below next.

#### 5. Configure Client Requests And Sampling

The client always calls the same `/v1/chat/completions` endpoint and `model` name. **MTP/DFlash selection is server-side, not a client switch.** There is no Web search or RAG in this experiment. Client settings mean sampling, thinking, output budget and request concurrency. `top_k=20` controls output sampling, not the server's seven draft tokens per cycle.

| Client setting | Recorded value |
|---|---|
| Sampling | `temperature=1.0`, `top_p=0.95`, `top_k=20`, `min_p=0.0` |
| Penalties | `presence_penalty=0.0`, `repetition_penalty=1.0` |
| Thinking | `reasoning_effort="xhigh"`; template enables and preserves thinking |
| Output limit | `max_completion_tokens=16384`, including thinking |
| Stream accounting | `stream=true`, `include_usage=true`, `return_token_ids=true`, `include_reasoning=true`, `stream_interval=1` |
| Client concurrency | The measured subset uses 1, 4 and 8; base seeds 20260906, 20260907 and 20260908 |

The actual per-task seed is `int(SHA256(f"{base_seed}|{task_id}")[:8], 16) % 2147483647`, not the base seed copied to every task. [Request examples](experiments/20260906-qwen38/evidence/request-examples.json) contain the full recorded JSON. Send one directly without reconstructing its prompt or parameters.

In the client terminal, enter the same `Deep-Learning/Speculative-Decoding` directory and activate the same Python environment, then run:

```bash
set -euo pipefail
source "$HOME/.venvs/qwen38-specdec/bin/activate"
CLIENT_RUN="$HOME/specdec-runs/client-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$CLIENT_RUN"
python -c 'import json; from pathlib import Path; samples=json.loads(Path("experiments/20260906-qwen38/evidence/request-examples.json").read_text(encoding="utf-8")); print(json.dumps(samples[0]["request"], ensure_ascii=False))' \
	> "$CLIENT_RUN/request.json"
curl --fail-with-body --no-buffer --connect-timeout 10 --max-time 600 \
	http://127.0.0.1:18080/v1/chat/completions \
	-H 'Content-Type: application/json' \
	--data-binary @"$CLIENT_RUN/request.json" \
	| tee "$CLIENT_RUN/response.sse"
```

`samples[0]` is the code task; use `samples[1]` for the math task. Inspect the complete SSE for generated `token_ids`, final `usage`, `finish_reason` and `[DONE]`. A `length` finish reason means the output limit was reached, not a normally completed answer. Use the same request JSON on all three routes. The curl timeout and recording here are for request reproduction only, not the performance measurement in the tables above.

#### Reproduction Scope

Commands are transcribed from the recorded installation, actual launch arguments and `server_command` in the [measurement source](experiments/20260906-qwen38/source/campaign_runner.py), with local paths replaced by environment variables. **Their scope is starting the three server modes and sending a request, not running the full performance and quality evaluation.** A new installation still needs model-loading and request checks; existing scores are not acceptance results for that environment.

**Verbatim replay on 2026-09-15.** The six code blocks above were executed once, as written and in order, in a clean `$HOME` (Python 3.12.3, H100 NVL 95 GB): `pip check` reported no conflicts after installation, and the installed versions were exactly vLLM 0.28.0, torch 2.13.0 and transformers 5.17.0; both weights were downloaded at the pinned revisions from the table above (32 + 5 files; the `config.json` SHA-256 values are recorded in the evidence directory); each of the three routes was launched once and `/v1/models` became ready after 135 s, 96 s and 105 s; one streamed request with `samples[0]` per route produced 772, 663 and 520 tokens, all with `finish_reason=stop` and a `[DONE]` marker. Per-block SHA-256 values, environment snapshots, `/v1/models` responses and the three complete SSE responses are in [readme-replay-20260915](experiments/20260906-qwen38/evidence/readme-replay-20260915/). The replay only shows that these commands complete one round in that environment; it produces no performance numbers, and the command blocks under "Reproducing the Adaptation" below were not replayed the same way.

Reproducing the score table additionally requires the same 64 tasks, 27 groups, frozen ordering, closed-loop concurrency, original measurement logic and EvalPlus/Math-Verify grading. The full preparation steps, task inputs and scheduling configuration required by `campaign_runner.py` are not yet packaged as a standalone public entry point, so the settings on this page cannot be passed directly to `--stage all`. Available files provide startup/request guidance and offline replay, not a standalone installer for the full 27-group experiment. Official method references: [MTP](https://github.com/vllm-project/vllm/blob/v0.28.0/docs/features/speculative_decoding/mtp.md), [pinned speculative configuration source](https://github.com/vllm-project/vllm/blob/2cf0a6915ce544dc493a0990f2ea38d81601128a/vllm/config/speculative.py).

### Reproducing the Adaptation

These steps reconstruct the executed scripts and arguments using a new user-owned run directory. Executed snapshots are in [source/round4/](experiments/20260909-drafter-adaptation/source/round4/). This documentation check did not rerun GPU training; a fresh environment still requires stage-by-stage validation.

**Environment:** Linux x86_64, Bash, Python 3.12 and a CUDA-13-compatible driver. The measured H100 NVL reported 95,830 MiB available, with about 86 GiB peak allocation for float32 draft master weights. **An 80 GB GPU is not validated for this recipe.** Disk must hold the base model, draft, trained checkpoints and another merged target of roughly 52 GB (the estimate in [`finetune_target.py`](experiments/20260909-drafter-adaptation/source/round4/finetune_target.py)), not just the downloads.

#### 1. Select the Setting and Prepare Environments

Start in this repository's `Deep-Learning/Speculative-Decoding` directory. `zh` selects Chinese all-module LoRA; `en` selects English attention-only LoRA. Use a new output directory per run and reuse the model-download directory.

```bash
set -euo pipefail
export ADAPT_LANGUAGE=zh
export ADAPT_EVIDENCE="$PWD/experiments/20260909-drafter-adaptation"
export ADAPT_SOURCE="$ADAPT_EVIDENCE/source/round4"
export ADAPT_RUN="$(mktemp -d "$HOME/drafter-adaptation.XXXXXXXX")"
export MODEL_ROOT="$HOME/models/qwen38"
export TRAIN_PYTHON="$HOME/.venvs/qwen38-drafter/bin/python"
export SERVE_PYTHON="$HOME/.venvs/qwen38-specdec/bin/python"
mkdir -p "$ADAPT_RUN"/{data,cache,out,served,results,logs}
printf 'export ADAPT_RUN=%q\nexport ADAPT_SOURCE=%q\n' "$ADAPT_RUN" "$ADAPT_SOURCE"
printf 'export TRAIN_PYTHON=%q\n' "$TRAIN_PYTHON"
```

Run this environment block only for a first installation. For existing environments with these versions, set the two Python paths and skip installation; do not rebuild environments per run.

```bash
python3.12 -m venv "$HOME/.venvs/qwen38-drafter"
"$TRAIN_PYTHON" -m pip install \
	torch==2.13.0 transformers==5.17.0 peft==0.20.0 \
	dflash==0.1.0 datasets huggingface_hub
python3.12 -m venv "$HOME/.venvs/qwen38-specdec"
"$SERVE_PYTHON" -m pip install \
	vllm==0.28.0 torch==2.13.0 transformers==5.17.0
"$TRAIN_PYTHON" -m pip check
"$SERVE_PYTHON" -m pip check
```

Both `pip check` commands must exit 0. These pins cover key packages, not all transitive dependencies.

#### 2. Obtain Pinned Weights and Data

```bash
"$(dirname "$TRAIN_PYTHON")/hf" download Qwen/Qwen3.8-27B \
	--revision 1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0 \
	--local-dir "$MODEL_ROOT/target"
"$(dirname "$TRAIN_PYTHON")/hf" download incoai/Qwen3.8-27B-DFlash2 \
	--revision dedf8df68adfb1afeaf7b7480c0a0243108177b4 \
	--local-dir "$MODEL_ROOT/draft"
"$TRAIN_PYTHON" "$ADAPT_SOURCE/prepare_domain_data.py" \
	--dataset FreedomIntelligence/medical-o1-reasoning-SFT --config "$ADAPT_LANGUAGE" \
	--question-field Question --response-field Response --instruction-field "" \
	--train-size 2000 --eval-size 200 --seed 20260909 --max-output-chars 1000000 \
	--out-dir "$ADAPT_RUN/data" 2>&1 | tee "$ADAPT_RUN/logs/prepare-data.log"
```

Outputs are 2,000 training questions, 200 held-out prompts and a split manifest. The dataset revision was not pinned at download time. Check train/eval hashes before training; matching row counts alone do not establish comparability.

```bash
"$TRAIN_PYTHON" - <<'PY'
import json, os
from pathlib import Path
run = Path(os.environ["ADAPT_RUN"])
evidence = Path(os.environ["ADAPT_EVIDENCE"])
language = os.environ["ADAPT_LANGUAGE"]
current = json.loads((run / "data/split_manifest.json").read_text())
recorded = json.loads((evidence / f"inputs/round4/split_manifest_{language}.json").read_text())
for field in ("train_sha256", "eval_sha256", "seed", "train_rows", "eval_rows"):
		assert current[field] == recorded[field], f"SPLIT_MISMATCH:{field}"
print("SPLIT_HASH_MATCH=PASS")
PY
```

#### 3. Fine-Tune the Target

The settings use different LoRA recipes. Data splitting uses seed `20260909`; target training uses `20260908`.

```bash
case "$ADAPT_LANGUAGE" in
	en) ADAPTER_ARGS=(--epochs 1 --lr 5e-5 --lora-rank 16 --lora-alpha 32
									 --target-modules attention) ;;
	zh) ADAPTER_ARGS=(--epochs 2 --lr 1e-4 --lora-rank 128 --lora-alpha 256
									 --target-modules all) ;;
	*) exit 2 ;;
esac
"$TRAIN_PYTHON" "$ADAPT_SOURCE/finetune_target.py" \
	--target "$MODEL_ROOT/target" --data "$ADAPT_RUN/data/train.jsonl" \
	--output "$ADAPT_RUN/out/adapter" --grad-accum 8 --max-length 1024 \
	--seed 20260908 "${ADAPTER_ARGS[@]}" \
	2>&1 | tee "$ADAPT_RUN/logs/target-training.log"
```

Check `FINETUNE_TARGET=PASS`, the adapter weights and `out/adapter/training_summary.json`. The summary preserves actual sample counts, dropped long samples, logged losses and memory. Split size is not necessarily training size.

#### 4. Screen Target Outputs and Record the Released Draft Model

The screen is a heuristic, not answer grading. The archived Chinese run returned `DEGENERATION_GATE=FAIL` here. Inspect failures before deciding whether to continue solely as a drafting study; do not silently ignore them or label quality as passing.

```bash
"$TRAIN_PYTHON" "$ADAPT_SOURCE/check_degeneration.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--prompts "$ADAPT_RUN/data/eval_prompts.jsonl" --limit 40 \
	--max-new-tokens 256 --repetition-unit token --label target \
	--output "$ADAPT_RUN/results/degeneration.json" \
	2>&1 | tee "$ADAPT_RUN/logs/target-screen.log"
```

After the screen passes, or after explicitly accepting an ungraded-answer research boundary, record the released draft model and cache the target responses that both draft models will share.

```bash
"$TRAIN_PYTHON" "$ADAPT_SOURCE/analyze_predictability.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--prompts "$ADAPT_RUN/data/eval_prompts.jsonl" --cache "$ADAPT_RUN/cache/target.pt" \
	--drafter "$MODEL_ROOT/draft" --draft-path selector --label released \
	--output "$ADAPT_RUN/results/pred-released.json" \
	2>&1 | tee "$ADAPT_RUN/logs/agreement-released.log"
```

#### 5. Generate Responses and Train the Draft Model and Selector

Questions come from the training split; the adapted target generates their responses. Do not replace these responses with dataset reference answers or include held-out prompts in draft training.

```bash
"$TRAIN_PYTHON" "$ADAPT_SOURCE/generate_responses.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--prompts "$ADAPT_RUN/data/train.jsonl" --output "$ADAPT_RUN/data/corpus.jsonl" \
	--limit 1200 --max-new-tokens 320 --batch-size 8 \
	2>&1 | tee "$ADAPT_RUN/logs/corpus.log"
```

Check `requested`, `written` and the hash in the adjacent `.manifest.json`. Empty responses can be skipped, so requested count is not automatically the usable corpus count.

```bash
"$TRAIN_PYTHON" "$ADAPT_SOURCE/train_drafter.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--drafter "$MODEL_ROOT/draft" --data "$ADAPT_RUN/data/corpus.jsonl" \
	--output "$ADAPT_RUN/out/drafter" --epochs 2 --limit 1200 \
	--anchors-per-sequence 8 --block 8 --max-length 1024 --gamma 7 \
	--lr 1e-4 --weight-decay 0.0 --warmup-fraction 0.05 --drafter-dtype float32 \
	--train-selector --selector-weight 1.0 --seed 20260908 \
	2>&1 | tee "$ADAPT_RUN/logs/drafter-training.log"
```

Check `TRAIN=PASS`; `checkpoint_reloads=true` records a save/reload weight-equality check. `out/drafter/training-history.json` stores `history` and `selector_history` separately. Lower loss does not replace held-out and serving checks. The other English training seeds are `1` and `2`; use separate output directories instead of overwriting this checkpoint.

#### 6. Evaluate Reloaded Draft Weights

Both draft models consume the same `target.pt`. Check cache and per-prompt text hashes before interpreting paired differences. Save HF end-to-end acceptance separately.

```bash
"$TRAIN_PYTHON" "$ADAPT_SOURCE/analyze_predictability.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--prompts "$ADAPT_RUN/data/eval_prompts.jsonl" --cache "$ADAPT_RUN/cache/target.pt" \
	--drafter "$ADAPT_RUN/out/drafter" --draft-path selector --label ours \
	--output "$ADAPT_RUN/results/pred-ours.json" \
	2>&1 | tee "$ADAPT_RUN/logs/agreement-ours.log"
"$TRAIN_PYTHON" "$ADAPT_SOURCE/measure_acceptance.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--prompts "$ADAPT_RUN/data/eval_prompts.jsonl" --limit 40 --max-new-tokens 256 \
	--drafter "$MODEL_ROOT/draft" --output "$ADAPT_RUN/results/acc-released.json" \
	--label released 2>&1 | tee "$ADAPT_RUN/logs/acceptance-released.log"
"$TRAIN_PYTHON" "$ADAPT_SOURCE/measure_acceptance.py" \
	--target "$MODEL_ROOT/target" --adapter "$ADAPT_RUN/out/adapter" \
	--prompts "$ADAPT_RUN/data/eval_prompts.jsonl" --limit 40 --max-new-tokens 256 \
	--drafter "$ADAPT_RUN/out/drafter" --output "$ADAPT_RUN/results/acc-ours.json" \
	--label ours 2>&1 | tee "$ADAPT_RUN/logs/acceptance-ours.log"
```

#### 7. Export Serving Weights Without Overwriting the Base

The draft exporter converts the weight-key layout. Save the merged target in a new directory; keep the downloaded base unchanged.

```bash
"$TRAIN_PYTHON" "$ADAPT_SOURCE/export_drafter_for_vllm.py" \
	--source "$ADAPT_RUN/out/drafter" --reference "$MODEL_ROOT/draft" \
	--output "$ADAPT_RUN/served/draft" 2>&1 | tee "$ADAPT_RUN/logs/export-draft.log"
"$TRAIN_PYTHON" - <<'PY'
import os, torch
from pathlib import Path
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
run = Path(os.environ["ADAPT_RUN"])
base = Path(os.environ["MODEL_ROOT"]) / "target"
tokenizer = AutoTokenizer.from_pretrained(base)
model = AutoModelForCausalLM.from_pretrained(base, dtype=torch.bfloat16, device_map="cuda")
model = PeftModel.from_pretrained(model, run / "out/adapter").merge_and_unload()
model.save_pretrained(run / "served/target", safe_serialization=True, max_shard_size="5GB")
tokenizer.save_pretrained(run / "served/target")
print("MERGED_TARGET_SAVED")
PY
```

Check `EXPORT_DRAFTER=PASS` and the merged-target directory. Subsequent steps still need to verify actual loading and requests.

#### 8. Server Terminal: Start One Route at a Time

After training exits, set the parameters shared by all three routes. Keep the server in the foreground; **do not append the client command after the blocking server command**.

```bash
export VLLM_USE_V2_MODEL_RUNNER=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
ADAPT_SERVER_ARGS=(
	--model "$ADAPT_RUN/served/target" --served-model-name Qwen/Qwen3.8-27B
	--dtype bfloat16 --tensor-parallel-size 1 --max-model-len 8192
	--max-num-seqs 16 --max-num-batched-tokens 16384 --gpu-memory-utilization 0.9
	--no-enable-prefix-caching --kv-cache-dtype auto --attention-backend FLASH_ATTN
	--mamba-ssm-cache-dtype float32 --reasoning-parser qwen3 --generation-config vllm
	--seed 20260909 --limit-mm-per-prompt '{"image":0,"video":0,"audio":0}'
	--host 127.0.0.1 --port 18080
)
```

Baseline: the same fine-tuned target without a draft model.

```bash
"$SERVE_PYTHON" -m vllm.entrypoints.openai.api_server "${ADAPT_SERVER_ARGS[@]}" \
	2>&1 | tee "$ADAPT_RUN/logs/server-baseline.log"
```

Released draft model: finish baseline client measurements and stop its server before running this block.

```bash
"$SERVE_PYTHON" -m vllm.entrypoints.openai.api_server "${ADAPT_SERVER_ARGS[@]}" \
	--speculative-config "{\"method\":\"dflash\",\"model\":\"$MODEL_ROOT/draft\",
		\"num_speculative_tokens\":7,\"rejection_sample_method\":\"standard\"}" \
	2>&1 | tee "$ADAPT_RUN/logs/server-released.log"
```

Adapted draft model: stop the released-draft model server before running this block.

```bash
"$SERVE_PYTHON" -m vllm.entrypoints.openai.api_server "${ADAPT_SERVER_ARGS[@]}" \
	--speculative-config "{\"method\":\"dflash\",\"model\":\"$ADAPT_RUN/served/draft\",
		\"num_speculative_tokens\":7,\"rejection_sample_method\":\"standard\"}" \
	2>&1 | tee "$ADAPT_RUN/logs/server-ours.log"
```

#### 9. Client Terminal: Check the Service and Measure

Open another Bash terminal on the same host and execute the three `export` statements printed in step 1. They identify this exact run. Run the client once per active server, selecting `baseline`, `released` and `ours` for `ROUTE`; the files remain separate.

```bash
set -euo pipefail
export ROUTE=baseline
curl --fail http://127.0.0.1:18080/v1/models
"$TRAIN_PYTHON" "$ADAPT_SOURCE/vllm_client_bench.py" \
	--prompts "$ADAPT_RUN/data/eval_prompts.jsonl" --limit 40 --max-tokens 256 \
	--concurrency 1 4 --warmup 2 --label "$ROUTE" \
	--output "$ADAPT_RUN/results/vllm-$ROUTE.json" \
	2>&1 | tee "$ADAPT_RUN/logs/client-$ROUTE.log"
```

The model list must include `Qwen/Qwen3.8-27B`; draft-serving logs must show `DFlash2DraftModel`. The client must finish both concurrency levels and print `VLLM_CLIENT_BENCH=PASS`. Compare token counts, group duration, output limits and sampling in the three JSON files. Check server accepted/drafted counters separately from teacher-forced measurements.

#### 10. Stop Services and Retain Run Evidence

After each route, press `Ctrl+C` in the server terminal and confirm its process exited with `nvidia-smi` before starting the next. Retain `logs/`, `results/`, split and corpus manifests, both checkpoints and training histories. On a cloud host, also stop the billable resource when finished.

The repository's offline checks validate published evidence, not this new run. A hardware, dependency or data change requires new evaluation records; a paired bootstrap does not guarantee unchanged results across environments.

### If a step stops

| You see | Do |
|---|---|
| `REPORT_DATA_DRIFT` from `validate_report.py` | A generated table block in `README.md` or `README_CN.md` diverges from recomputed `data/summary.json`; restore the unmodified README block or verify the underlying data file |
| `PUBLISHED_FILE_HASH_OR_SET_MISMATCH` or `EXECUTED_SOURCE_CHANGED` | A tracked file under `experiments/` was modified or removed relative to `evidence/files.json` or `evidence/run.json`; restore the published file from git |
| `SPLIT_MISMATCH` in adaptation step 2 | `FreedomIntelligence/medical-o1-reasoning-SFT` changed upstream (its revision was not pinned); inspect `data/split_manifest.json` against `inputs/round4/split_manifest_{en,zh}.json` before training |
| `DEGENERATION_GATE=FAIL` in adaptation step 4 | Inspect `results/degeneration.json` (`max_4gram_count`, `repeat_4gram` and length-cap rate) before deciding whether to proceed under an ungraded drafting-study boundary |
| `EXPORT_KEY_MISMATCH` in adaptation step 7 | The exported draft state-dict keys do not match `incoai/Qwen3.8-27B-DFlash2`; verify `out/drafter` and the reference checkpoint directory passed to `export_drafter_for_vllm.py` |
| `CACHE_MISMATCH` or `NOT_PAIRED` during agreement checks | Target completions or `cache/target.pt` hashes differ across draft evaluations; rerun both draft models against the same cached `target.pt` |
| `CLIENT_RETRIEVED_NO_TEXT` with `enable_thinking=true` | Client received empty `content` and zero `reasoning_content` characters despite billed server tokens (observed in Round 6 block 0); do not draw thinking-mode conclusions from those records |
| CUDA OOM on an 80 GB GPU during draft training | Float32 draft master weights peaked at about 86 GiB on a 95,830 MiB H100 NVL; use a 95 GB+ GPU (80 GB GPUs are not validated for this recipe) |
| Server fails to load weights or rejects `--speculative-config` | Load the full 55.56 GB [target checkpoint](https://huggingface.co/api/models/Qwen/Qwen3.8-27B/tree/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0) as `--model` (never the 3.85 GB [draft directory](https://huggingface.co/api/models/incoai/Qwen3.8-27B-DFlash2/tree/dedf8df68adfb1afeaf7b7480c0a0243108177b4) with `method=mtp`), and use `"method":"dflash"` (not `"dflash2"` or `"draft_model"`) on vLLM 0.28.0 |
| `NO_CJK_FONT` when running `tools/make_readme_figures.py` | Install one of Microsoft YaHei, Noto Sans CJK SC, Source Han Sans SC, PingFang SC or SimHei, or pass `--font-file <path>` |
