# Correctness, Training Semantics, and LLM Evaluation: Four Evidence Gates, Benchmark Contamination Detection, and LLM-as-Judge

[![Topic](https://img.shields.io/badge/topic-Correctness%20%C2%B7%20MTP%20%C2%B7%20RL%20%C2%B7%20Eval-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20H100%20NVL%20%C2%B7%204xA100%20%C2%B7%20ROCm-0078D4)](#results)
[![Date](https://img.shields.io/badge/work%20dates-2026--06%20to%202026--08-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-18%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

A running inference server, a finished training job, or a high benchmark score proves only that an execution path completed. Treating that execution check as proof of numerical equivalence, requested sampling semantics, Online RL convergence, uncontaminated evaluation, or linear multi-node scaling leads to silent regressions and invalid comparisons. This topic folder pairs the four-source correctness and evaluation audit with two companion chapters merged here on 7 December 2026 from standalone projects ([`Benchmark-Contamination-Detection/`](Benchmark-Contamination-Detection/) and [`LLM-Judgment/`](LLM-Judgment/)) to answer 3 questions:

1. Why does a running inference, training, or benchmark system not yet establish numerical equivalence, MTP sampling fidelity, Online RL boundaries, or cross-system scaling claims?
2. How does CoDeC (Contamination Detection via Context) measure whether an LLM memorized a benchmark, what did the 4-model × 5-benchmark H100 NVL experiment record, and where does the signal break down?
3. How does an LLM-as-Judge pairwise pipeline compare two models with Azure OpenAI GPT-4, what win rates did it record on `fka/awesome-chatgpt-prompts`, and what evaluation limits apply?

The answers are under [Results](#results). The full four-source guide (all 6 overview figures, 35 source-detail figures, tables, code citations, and derivations) lives in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); the two companion chapters stay intact in [`Benchmark-Contamination-Detection/`](Benchmark-Contamination-Detection/) and [`LLM-Judgment/`](LLM-Judgment/). To run the offline checks or reproduce the GPU scripts, follow [Steps](#steps) and [`docs/TESTING.md`](docs/TESTING.md).

<img src="images/m03_fig1_four_gates.png" width="900" alt="Four Gates: One Pass Cannot Certify the Next. Four boxes joined by arrows: 1 Configured (parser accepts setting), 2 Executed (process, request or job ends), 3 Semantic Match (target algorithm runs) and 4 Valid Conclusion (method and denominator fit). Below them, one example per gate: Config says INT8; Service returns tokens; Non-greedy path runs; A/B and denominator align. Footer: HTTP 200, Job Succeeded, nonempty output, and a polished report are only stage evidence.">

What the figure shows: the four-gate evidence model used throughout [`docs/EXPLANATION.md`](docs/EXPLANATION.md). Passing Gate 1 (configuration) or Gate 2 (execution) is only a prerequisite for Gate 3 (algorithmic semantics) and Gate 4 (valid conclusion). It is an original explanatory diagram by the author.

4 things to know before you start: the original work spans June to August 2026 (`Benchmark-Contamination-Detection/` and `LLM-Judgment/` earliest repository commit 15 June 2026; four-source guide first committed 28 August 2026; companion chapters merged here on 7 December 2026 with their files unchanged); [`docs/EXPLANATION.md`](docs/EXPLANATION.md) audits pinned public commits (`sammysun0711/sglang` `878fff156` and `b0f860b8`, `ROCm/aiter` `3f4ab482`, `microsoft/agent-lightning` `d2c4d1f`, Foundry Custom Code Training `2a73df5e`, with no matching MTP gate found on the upstream `sgl-project/sglang` default branch at audit time) plus illustrative arithmetic rather than product-specific scaling measurements; in [`Benchmark-Contamination-Detection/`](Benchmark-Contamination-Detection/), `data/codec_results.json` is stored via Git LFS (4,007 bytes, pointer in a lightweight checkout, full tables in the chapter README); and in [`LLM-Judgment/`](LLM-Judgment/), the pairwise win-rate output is preserved in the chapter screenshots while the experiment script is embedded in `LLM-Judgment/readme.md` and uses local `vllm` generation before calling Azure OpenAI `GPT-4` (`2024-02-15-preview`).

## Results

3 results, in the order of the work:

1. [Why a running system is not yet a valid conclusion across correctness, MTP, Online RL, and evaluation](#result-1-why-a-running-system-is-not-yet-a-valid-conclusion-across-correctness-mtp-online-rl-and-evaluation): SGLang `b0f860b8` assigns `ROCM_QUICK_REDUCE_QUANTIZATION=INT8` to enum value 1 while AITER `3f4ab482` maps 1 to the FP8 codec; commit `878fff156` (215 insertions, 1 deletion) adds an opt-in HIP non-greedy verifier that completed 499 tasks (366 pass, 133 fail, 73.35%, mean 79.10 steps); Foundry Custom Code Training finished 14 / 14 Online GRPO steps on Qwen3-14B (`4×A100 80GB PCIe`, 128 prompts × 3 samples, 5h41m, validation 0.05565 to 0.05726); and on 32 × 141 GB GPUs (4,512 GB), 1 EP32 shard of a 671B FP8 model (671 GB weights, 3,841 GB KV, 85%) gives 2.1× the arithmetic KV capacity of 4 replicas (2,684 GB weights, 1,828 GB KV, 41%, a 2,013 GB gap), exceeding 32 × 192 GB (6,144 GB) with 4 replicas (3,460 GB KV) by 11% despite 27% less total memory.
2. [Detecting benchmark contamination with CoDeC on Azure H100 NVL](#result-2-detecting-benchmark-contamination-with-codec-on-azure-h100-nvl): across 4 models × 5 benchmarks (20 runs in about 5 minutes on 1× H100 NVL 95 GB, up to 200 samples each), `Qwen2.5-3B-Instruct` scored 68.0% on GSM8K, 61.1% on AIME, and 56.1% on HumanEval versus 5.5% on GSM8K and 5.6% on AIME for `Gemma-3-4B-IT` (despite 62.8% official GSM8K 0-shot accuracy) and 43.3% on AIME for `Llama-3.2-3B-Instruct`; Wikitext-103 positive control scored 13.5% to 35.0% (all at or below 35.0%) and MMLU-Pro spread shrank to 17.5 points versus 62.5 on GSM8K, showing high CoDeC is neither sufficient (>99% on GPT-OSS 20B in the paper) nor necessary (5.5% on Gemma).
3. [Using Azure OpenAI GPT-4 as a pairwise judge to evaluate LLMs](#result-3-using-azure-openai-gpt-4-as-a-pairwise-judge-to-evaluate-llms): on `fka/awesome-chatgpt-prompts` with `vllm` generation (`max_model_len=1024`, `max_tokens=500`) and Azure OpenAI `GPT-4` (`2024-02-15-preview`, `timeout=30`), the chapter output screenshot records 169 valid judgments with `microsoft/Phi-3.5-mini-instruct` winning 143 (84.62%) and `HuggingFaceTB/SmolLM-135M-Instruct` winning 26 (15.38%).

Where they come from: Result 1 comes from the four-source guide first committed on 28 August 2026 in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (tracing `sammysun0711/sglang` commits `878fff156` and `b0f860b8`, `ROCm/aiter` `3f4ab482`, `microsoft/agent-lightning` `d2c4d1f`, and the public Foundry Custom Code Training commit `2a73df5e`). Result 2 comes from the Azure Korea Central `Standard_NC40ads_H100_v5` experiment (earliest repository commit 15 June 2026) in [`Benchmark-Contamination-Detection/README.md`](Benchmark-Contamination-Detection/README.md), [`Benchmark-Contamination-Detection/scripts/codec_experiment.py`](Benchmark-Contamination-Detection/scripts/codec_experiment.py), and [`Benchmark-Contamination-Detection/data/codec_results.json`](Benchmark-Contamination-Detection/data/codec_results.json) (citing Zawalski et al., 2025, arXiv:2510.27055). Result 3 comes from [`LLM-Judgment/`](LLM-Judgment/) (earliest repository commit 15 June 2026; code embedded in `LLM-Judgment/readme.md`, output screenshots in `LLM-Judgment/images/`). Offline checks are documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Why a running system is not yet a valid conclusion across correctness, MTP, Online RL, and evaluation

<img src="images/m03_fig6_benchmark_traps.png" width="900" alt="Three denominator traps in cross-system benchmarks: Normalization (32-GPU total divided by 4 compared against 8-GPU standalone), Extrapolation (assuming scaling efficiency eta equals 100% without multi-node measurement), and Weight Replication (4 replicas of 671B FP8 weights use 2,684 GB leaving 1,828 GB KV out of 4,512 GB, whereas 1 EP32 shard uses 671 GB leaving 3,841 GB KV).">

Denominator traps overview from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (Source #12). All four source audits in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) separate liveness from algorithmic fidelity and valid attribution:

| Source chapter (`docs/EXPLANATION.md`) | Gate failure audited | Verified code, run, or arithmetic evidence | Claim boundary |
|---|---|---|---|
| Source #3: Precision ledgers | Configuration label equated with end-to-end arithmetic | BF16 KV = 2 B vs FP8 = 1 B; `0.5002` vs `0.5000` (`0.0002` diff) flips Top-1 from Expert A to Expert B (`0.5001`); SGLang `b0f860b8` `QuickReduceRegime.INT8 = 1` dispatches AITER `3f4ab482` `QuickReduceQuantLevel.FP8 = 1` | Enum mapping is commit-bound; equal task scores do not establish bitwise tensor equality |
| Source #6: HIP MTP verification | Non-greedy request silently routed to `argmax` + `verify_tree_greedy` on `_is_hip` | Commit `878fff156` (2 files, 215 insertions, 1 deletion) adds opt-in `SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY = EnvBool(False)` for HIP + non-greedy + `tree_topk == 1`; one 499-task run recorded 366 pass, 133 fail, 73.35%, mean 79.10 steps (`trajectory`, `reward`, `results` = 499) | Proves complete fix-enabled execution only; no full-499 single-variable A/B control exists; upstream `sgl-project/sglang` default branch lacked the gate at audit time |
| Source #7: Online RL axes & Foundry | Online/Offline conflated with On/Off-policy and platform scope | `microsoft/agent-lightning` `d2c4d1f` core Algorithm Zoo exposes APO and VERL (Online GRPO) plus experimental `contrib/env_verl` `empo2_train_mode = "off-policy"`; Foundry Custom Code Training (`2a73df5e`) ran Qwen3-14B on 4×A100 80GB PCIe, 128 prompts × 3 samples, 14 / 14 steps, 5h41m, 4 validations (`0.05565`, `0.05242`, `0.05565`, `0.05726`) | Proves managed execution-path completion only; does not prove convergence, quality gain, or Agent Lightning usage in that repo |
| Source #12: Denominator traps | Multi-node share, linear `×N` extrapolation, and replicated weights compared as equal bases | 671B FP8 arithmetic: 32 × 141 GB (`4,512 GB`) with 4 replicas = `2,684 GB` weights / `1,828 GB` KV (41%) vs 1 EP32 shard = `671 GB` / `3,841 GB` KV (85%, 2.1×, `2,013 GB` gap); 32 × 192 GB (`6,144 GB`, +36% per GPU) 4 replicas = `3,460 GB` KV, so 32 × 141 GB EP32 has 27% less total memory yet 11% more KV | Arithmetic illustration based on public specs (decimal GB, non-weight runtime overhead omitted); not measured product performance for a specific product. |

### Result 2: Detecting benchmark contamination with CoDeC on Azure H100 NVL

<img src="Benchmark-Contamination-Detection/images/paper_figure1_logprob_comparison.png" width="900" alt="Figure 1 from Zawalski et al. (2025, arXiv:2510.27055, CC-BY 4.0): cumulative log-probability difference with context minus without context rises on unseen GSM8K data and drops on ArXiv training data.">

Original paper intuition from Zawalski et al. (2025, Figure 1, [arXiv:2510.27055](https://arxiv.org/abs/2510.27055), CC-BY 4.0), which reported 99.9% AUC across 40+ models (410M–56B) alongside an anomalous >99% false positive on heavily RLHF-tuned GPT-OSS 20B. Independent reproduction in [`Benchmark-Contamination-Detection/README.md`](Benchmark-Contamination-Detection/README.md) ran [`Benchmark-Contamination-Detection/scripts/codec_experiment.py`](Benchmark-Contamination-Detection/scripts/codec_experiment.py) on Azure `Standard_NC40ads_H100_v5` (Korea Central, 1× NVIDIA H100 NVL 95 GB, PyTorch 2.7, Transformers 5.7.0, BF16, seed 42, `num_context=1`, `skip_tokens=10`, up to 200 samples per benchmark; all 20 runs took about 5 minutes of GPU time):

| Model | Params | Wikitext | GSM8K | MMLU-Pro | HumanEval | AIME |
|---|---:|---:|---:|---:|---:|---:|
| `Qwen/Qwen2.5-3B-Instruct` | 3.1B | 21.0% | 68.0% | 41.5% | 56.1% | 61.1% |
| `microsoft/phi-2` | 2.8B | 13.5% | 20.5% | 26.2% | 16.5% | 20.0% |
| `google/gemma-3-4b-it` | 4.3B | 24.5% | 5.5% | 24.0% | 15.9% | 5.6% |
| `meta-llama/Llama-3.2-3B-Instruct` | 3.2B | 35.0% | 31.0% | 39.5% | 26.2% | 43.3% |

Abridged run log from [`Benchmark-Contamination-Detection/README.md`](Benchmark-Contamination-Detection/README.md):

```text
Device: cuda
GPU: NVIDIA H100 NVL
VRAM: 99.9 GB
Qwen/Qwen2.5-3B-Instruct:       wikipedia 21.0% (200, 41.0s) | gsm8k 68.0% (200, 12.5s) | mmlu_pro 41.5% (195, 15.7s) | humaneval 56.1% (164, 11.9s) | aime 61.1% (90, 8.5s)
microsoft/phi-2:                wikipedia 13.5% (200, 12.9s) | gsm8k 20.5% (200, 9.0s)  | mmlu_pro 26.2% (195, 8.7s)  | humaneval 16.5% (164, 8.7s)  | aime 20.0% (90, 5.2s)
google/gemma-3-4b-it:           wikipedia 24.5% (200, 18.9s) | gsm8k 5.5%  (200, 15.2s) | mmlu_pro 24.0% (196, 14.9s) | humaneval 15.9% (164, 13.8s) | aime 5.6%  (90, 8.5s)
meta-llama/Llama-3.2-3B-Instruct: wikipedia 35.0% (200, 11.4s) | gsm8k 31.0% (200, 9.0s)  | mmlu_pro 39.5% (195, 8.7s)  | humaneval 26.2% (164, 8.5s)  | aime 43.3% (90, 5.2s)
```

Limits: `Gemma-3-4B-IT` reaches 62.8% official GSM8K 0-shot accuracy ([Google Gemma 3 Model Card](https://ai.google.dev/gemma/docs/core/model_card_3)) and was trained on math text yet scores 5.5% CoDeC, so CoDeC measures exact token-sequence memorization rather than general math exposure. Wikitext-103 positive control scored 13.5%–35.0% (below the >80% contamination threshold and 60–80% gray zone) because passages span diverse topics, and MMLU-Pro compressed the Qwen-to-Gemma spread to 17.5 points versus 62.5 on GSM8K. Note also that `load_benchmark("gpqa")` in `scripts/codec_experiment.py` falls back to `TIGER-Lab/MMLU-Pro` (`test[:500]`) because GPQA is gated, and the chapter README table writes `2048 characters` while the script sets `max_length=2048` tokens.

### Result 3: Using Azure OpenAI GPT-4 as a pairwise judge to evaluate LLMs

<img src="LLM-Judgment/images/wx-f383bce18bd4.webp" width="900" alt="Code from LLM-Judgment that sets model_a to HuggingFaceTB/SmolLM-135M-Instruct and model_b to microsoft/Phi-3.5-mini-instruct, with Azure OpenAI GPT-4 as the judge, and loads fka/awesome-chatgpt-prompts with split train.">

<img src="LLM-Judgment/images/wx-9bf9dc20f12c.webp" width="900" alt="Output from LLM-Judgment: Model A wins: 26, Model B wins: 143, Total valid evaluations: 169, Model A win rate: 15.38%, Model B win rate: 84.62%, above the bar chart Model Comparison: Win Rates that plots the two rates.">

Screenshots saved in [`LLM-Judgment/`](LLM-Judgment/): the code that picks the two models and the dataset (`LLM-Judgment/images/wx-f383bce18bd4.webp`), and the printed result with its bar chart (`wx-9bf9dc20f12c.webp`). The chapter outlines 3 judge patterns (Pairwise Comparison, Single Evaluation, Reference-Based Evaluation) and 5 design steps, then evaluates `HuggingFaceTB/SmolLM-135M-Instruct` (Model A / `"0"`) against `microsoft/Phi-3.5-mini-instruct` (Model B / `"1"`) on `fka/awesome-chatgpt-prompts` (`split="train"`), generating answers locally with `vllm` (`gpu_memory_utilization=0.2`, `max_model_len=1024`, `temperature=0.0`, `top_p=0.95`, `max_tokens=500`) and calling Azure OpenAI `GPT-4` (`api_version="2024-02-15-preview"`, `temperature=0.0`, `max_tokens=1`, `timeout=30`) asynchronously. Transcribed output from the screenshot:

```text
Model A wins: 26
Model B wins: 143
Total valid evaluations: 169
Model A win rate: 15.38%
Model B win rate: 84.62%
```

Limits: the chapter header table states that no GPU VM is required because the judge runs via API, whereas the embedded script in `LLM-Judgment/readme.md` loads both candidate models locally with `vllm.LLM` on a GPU before calling Azure OpenAI. The script also keeps Model 0 / Model 1 in a fixed order without position swapping, `prompts[:total_prompts * 2]` does not double list length in Python slicing, exceptions return `"-1"` without logging error counts, and the original run date and wall-clock time were not recorded.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Coding Agent benchmark of 499 tasks with the HIP non-greedy fix enabled (Result 1, Source #6) | ROCm host running the `sammysun0711/sglang` fork on HIP; GPU model and VM size not recorded | not recorded | no price: VM size not recorded |
| Online GRPO training of Qwen3-14B, 14 / 14 steps (Result 1, Source #7) | Microsoft Foundry Custom Code Training job on a single node with 4 × A100 80GB PCIe | 5 h 41 min (Foundry job) | no price: the source records the GPUs but not the VM size |
| CoDeC contamination runs, 4 models × 5 benchmarks = 20 runs (Result 2, step 2) | 1 × NVIDIA H100 NVL 95 GB, Azure Standard_NC40ads_H100_v5, Korea Central | 248.2 s, about 4.1 minutes: the sum of the 20 per-run times (each loads one benchmark and scores it); the chapter puts all 20 runs at about 5 minutes of GPU time; model download and load times not recorded | 0.65 USD (248.2 s at 9.423 USD per hour, Korea Central) |
| LLM-as-Judge pairwise run: `vllm` generation, then Azure OpenAI `GPT-4` judging (Result 3, step 4) | a CUDA GPU for `vllm` (GPU model and VM size not recorded) and an Azure OpenAI `gpt-4` deployment | not recorded | no price: GPU VM size and GPT-4 token use not recorded |
| Offline tests (step 1) | your machine; timed on Windows with Python 3.13.17 | under 1 second: 0.16 to 0.25 s wall clock in each of 3 runs on 8 December 2026 | no Azure charge |

Where these come from: the 499-task benchmark and the Foundry job are described in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (Source #6 and Source #7). It records no time or hardware for the 499-task benchmark; the 5h41m job time and the 4 × A100 80GB PCIe node come from the public repository at commit `2a73df5e` that Source #7 cites. The CoDeC times are the 20 `time_seconds` values in [`Benchmark-Contamination-Detection/data/codec_results.json`](Benchmark-Contamination-Detection/data/codec_results.json), equal to the per-run times in the log of [`Benchmark-Contamination-Detection/README.md`](Benchmark-Contamination-Detection/README.md); the hardware and region come from that page's experiment setup. [`LLM-Judgment/`](LLM-Judgment/) records no run date, duration, GPU or token count. The offline tests were timed on 8 December 2026 by running `python -m unittest discover -s tests` 3 times. The hourly price is the Linux pay-as-you-go list price of Standard_NC40ads_H100_v5 in Korea Central from the Azure Retail Prices API, read on 8 December 2026. The cost excludes storage, network, model downloads and loading, VM setup and idle time, and Azure OpenAI tokens. Source #3 (code reading) and Source #12 (arithmetic) ran nothing, so they have no row.

## Steps

Follow these steps to verify all offline checks locally and, optionally, rerun the chapter experiments or inspect a live SGLang process.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get this folder and run the offline tests | `git sparse-checkout`, `python -m unittest discover -s tests -v` | seconds |
| 2 | CUDA GPU VM (optional) | run the CoDeC contamination experiment across 4 models × 5 benchmarks | `python3 -u scripts/codec_experiment.py --models ... --benchmarks ... --max-samples 200 --output data/codec_results.json` | about 5 minutes on 1× H100 NVL (excluding downloads) |
| 3 | ROCm / SGLang host (optional) | verify the HIP MTP non-greedy gate on a running model process | `tr '\0' '\n' < /proc/<MODEL_PID>/environ \| grep '^SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY='` | not recorded |
| 4 | CUDA GPU VM + Azure OpenAI (optional) | run the pairwise GPT-4 judge script embedded in `LLM-Judgment/readme.md` | save the code block from `LLM-Judgment/readme.md`, fill Azure OpenAI credentials, run with Python | not recorded |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, network, or third-party packages. Tested with Python 3.13 on Windows.
- **CoDeC experiment (Step 2).** A CUDA GPU (originally tested on Azure `Standard_NC40ads_H100_v5`, 1× NVIDIA H100 NVL 95 GB, Ubuntu 22.04 / 24.04) with `torch`, `transformers`, `datasets`, and `numpy` (originally PyTorch 2.7 and Transformers 5.7.0), plus `HF_TOKEN` for gated `google/gemma-3-4b-it` and `meta-llama/Llama-3.2-3B-Instruct`.
- **HIP MTP gate check (Step 3).** A Linux ROCm host running a `sammysun0711/sglang` revision at or after commit `878fff156` with `--speculative-algorithm EAGLE --speculative-eagle-topk 1 --enable-multi-layer-eagle`.
- **LLM-as-Judge script (Step 4).** A CUDA GPU with `vllm`, `torch`, `datasets`, `openai`, `aiohttp`, `nest_asyncio`, and `matplotlib`, plus an [Azure OpenAI Service](https://learn.microsoft.com/en-us/azure/ai-services/openai/) `gpt-4` deployment (`api_version="2024-02-15-preview"`).
- **Git LFS (optional).** Run `git lfs pull` if you need the raw 4,007-byte JSON payload of [`Benchmark-Contamination-Detection/data/codec_results.json`](Benchmark-Contamination-Detection/data/codec_results.json) instead of reading the tables in [`Benchmark-Contamination-Detection/README.md`](Benchmark-Contamination-Detection/README.md).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/Correctness-Training-And-Evaluation
cd DL-Algorithm-Insights/Correctness-Training-And-Evaluation
python -m unittest discover -s tests -v
```

Expected result:

```text
Ran 18 tests in <n>s

OK
```

### 2. Run the CoDeC contamination experiment on a CUDA GPU (optional)

```bash
cd Benchmark-Contamination-Detection
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
pip3 install torch transformers datasets numpy
export HF_TOKEN="<your-hf-token>"
python3 -u scripts/codec_experiment.py \
    --models "Qwen/Qwen2.5-3B-Instruct" "microsoft/phi-2" \
             "google/gemma-3-4b-it" "meta-llama/Llama-3.2-3B-Instruct" \
    --benchmarks wikipedia gsm8k mmlu_pro humaneval aime \
    --max-samples 200 \
    --output data/codec_results.json
```

Expected log lines from [`Benchmark-Contamination-Detection/README.md`](Benchmark-Contamination-Detection/README.md):

```text
Device: cuda
GPU: NVIDIA H100 NVL
Loading model: Qwen/Qwen2.5-3B-Instruct
  Benchmark: gsm8k
  CoDeC Score: 68.0% (200 samples, 12.5s)
```

### 3. Verify the HIP MTP non-greedy gate on a running SGLang server (optional)

```bash
export SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY=1
tr '\0' '\n' < /proc/<MODEL_PID>/environ | grep '^SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY='
git -C /path/to/sglang rev-parse HEAD
```

Expected output from the process environment check:

```text
SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY=1
```

### 4. Run the LLM-as-Judge pairwise script (optional)

Copy the Python script embedded in [`LLM-Judgment/`](LLM-Judgment/) (`LLM-Judgment/readme.md`), replace the placeholder `openai.api_base` and `openai.api_key` values with your Azure OpenAI `gpt-4` deployment credentials, and execute it on a GPU host with `vllm` installed. Expected summary lines match the chapter screenshot in [Result 3](#result-3-using-azure-openai-gpt-4-as-a-pairwise-judge-to-evaluate-llms).

### If a step stops

| You see | Do |
|---|---|
| `ValueError: Unknown benchmark: <name>` from `codec_experiment.py` | pass one of `wikipedia`, `gsm8k`, `mmlu_pro`, `humaneval`, `aime` (or `gpqa`, which loads `TIGER-Lab/MMLU-Pro`) |
| Hugging Face gated-repo authorization error for `google/gemma-3-4b-it` or `meta-llama/Llama-3.2-3B-Instruct` | accept the model license on Hugging Face and export `HF_TOKEN`, or pass only public models (`Qwen/Qwen2.5-3B-Instruct`, `microsoft/phi-2`) to `--models` |
| `Benchmark-Contamination-Detection/data/codec_results.json` begins with `version https://git-lfs.github.com/spec/v1` | run `git lfs pull` to download the 4,007-byte JSON, or use the full result tables in `Benchmark-Contamination-Detection/README.md` |
| `SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY` does not appear in `ps -ef \| grep sglang.launch_server` | environment gates are not CLI flags; check `/proc/<MODEL_PID>/environ` and verify `git rev-parse HEAD` includes commit `878fff156` |
| `LLM-Judgment` returns `"-1"` judgments or raises `ZeroDivisionError` on win-rate division | verify Azure OpenAI `api_base`, `api_key`, deployment name `gpt-4`, `api_version="2024-02-15-preview"`, and network access within the 30-second timeout |
| `LLM-Judgment` fails when initializing `vllm.LLM` | run candidate generation on a CUDA GPU host with `vllm` installed; only the `GPT-4` judging stage is API-only |
