# Kev 0.8B and 4B Decision Model on Snapdragon X Elite: Business Fine-Tuning, Calibration, and On-Device Inference Optimization

[![Model](https://img.shields.io/badge/model-Kev%200.8B%20%C2%B7%204B%20on%20Qwen3.5-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Snapdragon%20X%20Elite%20%C2%B7%20H100%20NVL%20%C2%B7%20llama.cpp%20b11935-0078D4)](#results)
[![Dates](https://img.shields.io/badge/measured-2026--10--27%20to%202026--11--03-0078D4)](#results)
[![Artifact](https://img.shields.io/badge/delivered-0.8B%20Round--2%20C%20Q8__0%20%C2%B7%20775%20MiB-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-70%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

Dedicated decision models do not generate free text: they pick an answer from supplied options and return probabilities in a single forward pass, which suits support-ticket routing, triage, and local assistant tool selection. For edge devices, offline scenarios, or data that cannot leave the laptop, an open-weight decision model must run locally on CPU memory without cloud-model calls and accept business-rule fine-tuning when policies change. Between 27 October 2026 and 3 November 2026, this project fine-tuned open-weight [Kev](https://github.com/jaredpalmer/kev) (0.8B and 4B on Qwen3.5-Base) on simulated Contoso PC support and assistant data on an Azure `Standard_NC40ads_H100_v5` VM (1× NVIDIA H100 NVL), calibrated temperature, exported GGUF artifacts, and validated on-device inference with [llama.cpp b11935](https://github.com/ggml-org/llama.cpp/releases/tag/b11935) across a Snapdragon X Elite laptop and AMD EPYC 7763 x86-64 VMs to answer five questions:

1. Does business-data fine-tuning improve open-weight Kev (0.8B and 4B) over the released model and policy prompting, while keeping general capability within the 2-point threshold?
2. Does the calibrated 0.8B GGUF (`Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf`, 775 MiB) run offline on a Snapdragon X Elite laptop CPU for single-question decisions, and what are its accuracy, latency, memory, and calibration?
3. Does the same GGUF run unchanged on an x86-64 CPU, and how do quantization (`Q8_0` vs `Q4_K_M`), context/batch settings, and compute backend (CPU vs Adreno OpenCL) change agreement, latency, and memory?
4. Under concurrent single-question requests on a cloud x86-64 VM, how do memory and throughput scale, and does processing speed or memory reach its limit first?
5. When tickets carry 3,034–8,052-token histories that govern the answer, what accuracy, refusal rate, and latency does 0.8B round-2 C achieve under `-c 8192`?

The answers are under [Results](#results). Model selection and weight composition are under [Model Choice and Composition](#model-choice-and-composition). The complete archived report and full tables are in [docs/RESULTS.md](docs/RESULTS.md), offline test coverage is in [docs/TESTING.md](docs/TESTING.md), and bilingual deep-dive guides stay in [文档/](文档/). To run offline checks or reproduce local inference and training, follow [Steps](#steps).

<img src="images/training-en.png" width="900" alt="Workflow diagram with two lanes: the customer laptop prepares training, calibration, and development splits and runs the quantized GGUF; the Azure training host (1x H100 NVL) loads released Kev 0.8B or 4B, runs step 1 supervised fine-tuning (LoRA r16 + pointer head), step 2 temperature calibration, development review with human feedback, step 3 CPU GGUF export, and step 4 CPU quantization to Q8_0 or Q4_K_M before returning the file to the laptop.">

What the figure shows: training, calibration, and GGUF export run on the cloud GPU host (steps 3–4 use CPU only), while everyday inference runs on the laptop CPU with no cloud-model calls. Author's original explanatory diagram (sources and hashes in [images/provenance.json](images/provenance.json); Chinese diagram: [images/training.png](images/training.png)).

Five things to know before you start:

- **Dates and package snapshot.** Measurements ran from 27 October 2026 to 3 November 2026 (as of 3 November 2026): Kev commit `2074cc44256200bb37540103fa4572901faa10f3`, `Python 3.13`, `flash-linear-attention==0.5.2`, `triton==3.7.1`, `causal_conv1d==1.7.0`, CUDA 12.8 on Ubuntu 24.04 (`Standard_NC40ads_H100_v5`), and `llama.cpp b11935` on Windows 11 ARM64 (Snapdragon X Elite X1E80100, 12 cores, 64 GB RAM) and x86-64 (AMD EPYC 7763, 64 GiB RAM). The Azure region of the x86-64 VMs was not recorded; Spain Central was recorded only for the H100 NVL list price lookup (USD 9.07/h on 27 October 2026).
- **Simulated data and non-blind iteration.** All business records are simulated Contoso PC support and assistant cases ([data/contoso/final/manifest.json](data/contoso/final/manifest.json)) with policy-computed labels. Test-set errors informed the FT-cf and round-2 C iterations, so these scores are not independent blind customer acceptance.
- **Single-question vs three-question scope.** Single-question Snapdragon results cover 1 of 7 configurations (delivered 0.8B round-2 C `Q8_0`, 2,949 requests on 3 November 2026); the other 6 configurations remain historical three-question measurements from 27 October 2026 and are not mixed into single-question timings.
- **Large weights stay outside Git.** Fine-tuned checkpoints and GGUF files exceed GitHub's 100 MB limit and are excluded; reproduce them via [Steps 3–5](#3-set-up-the-gpu-host-and-verify-the-public-baseline). Offline verification needs only Python and runs 70 tests.
- **Preview and untested boundaries.** As of 3 November 2026, Microsoft-Decision-1 is Preview in Microsoft Foundry and was not tested here. Training used a single seed (`seed=1`); 4B had no round-2 C run; Hexagon NPU, Snapdragon single-question concurrency, and sustained battery/thermal runs were not tested.

## Results

Five results, in the order of the work:

1. [Business fine-tuning raises accuracy and keeps general capability](#result-1-business-fine-tuning-raises-accuracy-and-keeps-general-capability): 0.8B round-2 C reaches `96.3%` in-distribution support (`+51.6` pp over released `44.7%`), `100.0%` in-distribution assistant, `88.4%` out-of-distribution support, `97.3%` out-of-distribution assistant, and `65.2%` (`+0.5` pp) on 656 public transfer-v4 questions; 4B FT-cf reaches `95.9%` / `99.8%` / `91.4%` / `98.8%`.
2. [Delivered GGUF runs single-question inference on Snapdragon X Elite](#result-2-delivered-gguf-runs-single-question-inference-on-snapdragon-x-elite): across 2,949 single-question requests (`0` errors), 0.8B round-2 C `Q8_0` reaches `97.06%` / `99.58%` in-distribution and `88.72%` / `96.95%` out-of-distribution accuracy, `386.34`–`635.37` ms median latency, `2,585` MiB whole-run peak working set, and `0.007`–`0.047` ECE.
3. [Same GGUF runs unchanged on x86-64 with measured optimization levers](#result-3-same-gguf-runs-unchanged-on-x86-64-with-measured-optimization-levers): the identical 775 MiB file agrees on `982/987` questions (`99.5%`) between Snapdragon (`96.9%` / `99.6%`) and AMD EPYC 7763 (`96.5%` / `99.8%`); lean `-c 2048 -b 512 -ub 512` cuts Snapdragon commit charge from `5,014` to `2,119` MiB with `987/987` identical answers, while Adreno OpenCL slows 0.8B FT from `669` to `1,035` ms and raises peak memory to `4,105` MiB.
4. [Cloud x86-64 concurrency hits speed before memory](#result-4-cloud-x86-64-concurrency-hits-speed-before-memory): on `Standard_D16as_v5` (`8` threads, 384 single-question requests/tier), concurrency 1–16 passes (`384/384`), throughput stays flat at `0.919`–`0.930` requests/s, median latency rises from `0.92` s to `26.20` s, peak working set rises from `1,674` to `6,906` MiB (`2,238` MiB at concurrency 4), and concurrency 32 hits `9` timeouts (`375/384`) with `29,011` MiB RAM still free.
5. [Long-history tickets under an 8192 window drop in accuracy with 7 refusals](#result-5-long-history-tickets-under-an-8192-window-drop-in-accuracy-with-7-refusals): of 160 simulated long-history tickets on x86-64 (`-c 8192`), `7` are refused (`2` HTTP `400`, `5` HTTP `500`); the remaining 153 records score `206/459` (`44.9%`, vs `63.1%` without history and `84.0%` in training format) at `26,395` ms median latency and `5,060` MiB peak working set.

Where they come from: Result 1 comes from the 27 October 2026 round-1 H100 NVL runs ([验证结果/微调评测_20261027-220226/summary/summary.json](验证结果/微调评测_20261027-220226/summary/summary.json)) and the 1 November 2026 round-2 runs ([验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json](验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json)). Result 2 comes from the 3 November 2026 Snapdragon single-question evaluation ([验证结果/单题端侧评测_骁龙_20261103-111934/公开](验证结果/单题端侧评测_骁龙_20261103-111934/公开)). Result 3 comes from the 27 October 2026 to 2 November 2026 Snapdragon and x86-64 runs ([验证结果/端侧引擎_20261027-124700](验证结果/端侧引擎_20261027-124700), [验证结果/端侧引擎_骁龙第二轮C_20261101-203702](验证结果/端侧引擎_骁龙第二轮C_20261101-203702), [验证结果/端侧引擎_x64第二轮C_20261101-171344](验证结果/端侧引擎_x64第二轮C_20261101-171344), [验证结果/单题接口验收_20261102-161257](验证结果/单题接口验收_20261102-161257)). Result 4 comes from the 3 November 2026 Azure x64 concurrency campaign ([验证结果/云机单题并发容量_20261103-130933/公开](验证结果/云机单题并发容量_20261103-130933/公开)). Result 5 comes from the 1 November 2026 x64 long-history campaign ([验证结果/端侧引擎_x64长输入真题_20261101-224312/summary/long_numbers.json](验证结果/端侧引擎_x64长输入真题_20261101-224312/summary/long_numbers.json)). Full tables and archived prose are in [docs/RESULTS.md](docs/RESULTS.md); bilingual guides and logs are in [文档/](文档/); offline verification is in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Business fine-tuning raises accuracy and keeps general capability

All rows below fix the H100 NVL / PyTorch evaluation path (`kev.benchmark`) and compare recipes on the exact same Contoso PC support and assistant questions. Out-of-distribution sets change both the message generator and field distribution.

| Parameter scale | Test set (questions) | GPU accuracy: released | GPU accuracy: FT-cf<br>3,832 business records, 2 epochs | GPU accuracy: C<br>4,038 business records, 4 epochs | Final recipe gain over released (percentage points) |
|---|---|---|---|---|---|
| 0.8B | Support: in-distribution (510 questions) | 44.7% | 86.9% | **96.3%** | +51.6 |
| 0.8B | Assistant: in-distribution (477 questions) | 67.1% | 97.5% | **100.0%** | +32.9 |
| 0.8B | Support: out-of-distribution (1,011 questions) | 43.0% | 82.5% | **88.4%** | +45.4 |
| 0.8B | Assistant: out-of-distribution (951 questions) | 65.7% | 94.4% | **97.3%** | +31.5 |
| 4B | Support: in-distribution (510 questions) | 60.8% | 95.9% | Not run | +35.1 |
| 4B | Assistant: in-distribution (477 questions) | 81.8% | 99.8% | Not run | +18.0 |
| 4B | Support: out-of-distribution (1,011 questions) | 60.7% | 91.4% | Not run | +30.7 |
| 4B | Assistant: out-of-distribution (951 questions) | 81.9% | 98.8% | Not run | +16.9 |

Released means no business fine-tuning. FT-cf uses 3,832 business records for 2 epochs; round-2 C adds 206 targeted region/onsite variants and uses 4,038 records for 4 epochs. Both mix in 1,000 Kev replay records and train independently from the same released checkpoint (`jaredpalmer/kev-{0.8b,4b}@v1.0`); C does not continue from FT-cf. Policy prompting alone (`B0-policy`) trails fine-tuning by 10.5–30.2 points and drops below released on 0.8B out-of-distribution assistant (`63.6%` vs `65.7%`).

#### Training resources and general-capability retention

- **General capability (656 public transfer-v4 questions, forgetting threshold >2 pp drop):** 0.8B released `64.8%`, FT `64.8%`, FT-cf `64.8%`, round-2 C `65.2%` (`+0.5` pp); 4B released `81.7%`, FT `80.9%` (`-0.8` pp), FT-cf `82.6%` (`+0.9` pp). Public-task Brier worsens after business calibration (0.8B `0.430` → `0.560` FT / `0.574` FT-cf), so mixed workloads should calibrate on mixed data.
- **Training time, GPU peak, and temperature:** on 1× H100 NVL, 0.8B round-2 C takes 22 min 42 s (`2,520` steps, `20,152` records seen), `7,475` MiB `nvidia-smi` peak (`5,311` MiB PyTorch allocation peak), calibrated `T = 2.83` (calibration ECE `0.025` → `0.010` on 984 questions); 0.8B FT-cf takes `11.6` min (`7,573` MiB peak, `T = 1.15`); 4B FT-cf takes `20.1` min (`26,215` MiB peak, `T = 2.35`). At USD 9.07/h list price (Spain Central, 27 October 2026), one training run costs about USD 1.8–4.1 for 0.8B and USD 2.4–3.0 for 4B.
- **Limits:** single seed (`seed=1`); 4B had no round-2 C run; out-of-distribution battery-cycle variants remain at `47.6%` for 0.8B C and only `10/26` out-of-distribution onsite positives are correct.

### Result 2: Delivered GGUF runs single-question inference on Snapdragon X Elite

**Each request answers exactly one question.** The table below includes only the individually verified single-question results received on 3 November 2026: 1/7 configurations (`r2c-kev-0.8b-Q8_0-cpu`), 4/28 combinations, and 2,949 measured requests with 0 request errors. Fixed conditions: Snapdragon X Elite X1E80100 CPU (12 threads), `llama.cpp b11935`, concurrency 1, two warm-ups per dataset, `-c 8192 -b 2048 -ub 2048 --cache-ram 0`. Latency is client send to complete JSON receipt in milliseconds, excluding loading (`2.3` s readiness wait) and warm-ups.

| Model (0.8B, Snapdragon X Elite CPU, default settings) | Test set (questions) | Single-question accuracy (%, failures included) | Median latency per question (ms, 1 question per request) | Peak process working set, whole run (MiB) | Calibration error ECE (0-1, lower is better) | Valid-probability coverage (%) |
|---|---|---|---|---|---|---|
| Round-2 C, Q8_0 (delivered) | Support: in-distribution (510 questions) | 97.06% | 386.34 | 2,585 | 0.034 | 100.0% |
| Round-2 C, Q8_0 (delivered) | Assistant: in-distribution (477 questions) | 99.58% | 409.32 | 2,585 | 0.007 | 100.0% |
| Round-2 C, Q8_0 (delivered) | Support: out-of-distribution (1,011 questions) | 88.72% | 635.37 | 2,585 | 0.047 | 100.0% |
| Round-2 C, Q8_0 (delivered) | Assistant: out-of-distribution (951 questions) | 96.95% | 448.31 | 2,585 | 0.007 | 100.0% |

<img src="images/inference-en.png" width="900" alt="On-device inference diagram: the business application sends unlabeled message, device fields, and questions to llama-server on the Snapdragon X Elite laptop CPU, which loads the fine-tuned GGUF with embedded temperature and returns structured answers and probabilities to the application, with no cloud-model request.">

What the figure shows: routine decisions run locally through `POST /v1/systemone` on `llama-server`; the application owns downstream actions and no cloud model is called. Author's original explanatory diagram ([images/provenance.json](images/provenance.json); Chinese diagram: [images/inference.png](images/inference.png)).

#### Memory and concurrency scope

One `llama-server` process handled all 2,949 sequential requests; `2,585` MiB (`5,125` MiB private commit) is the whole-run peak working set across loading, warm-up, resident weights, and runtime buffers, repeated across the four dataset rows. It is not incremental memory per request or a concurrency limit. The remaining 6 of 7 laptop configurations have not been received in single-question mode and are not filled from the 27 October 2026 three-question runs (full historical three-question matrices stay in [docs/RESULTS.md](docs/RESULTS.md) and [文档/](文档/)).

### Result 3: Same GGUF runs unchanged on x86-64 with measured optimization levers

#### Cross-architecture agreement and real single-question examples

Loading the identical `Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf` (774.8 MiB, SHA-256 `c427ed7a8e797e1f6b6a838a80d4c32d8735b85dfa742f2dafba89307808ad05`) with `llama.cpp b11935` x64 CPU on an AMD EPYC 7763 Azure VM (8 threads) on 1 November 2026 gave `96.5%` support and `99.8%` assistant accuracy (three-question batch mode; PyTorch agreement `99.0%` / `99.8%`; peak working set `1,552` MiB; commit `4,253` MiB; median `1,260` / `1,430` ms), compared with `96.9%` / `99.6%` on Snapdragon (PyTorch agreement `98.6%` / `99.6%`; peak `2,314` MiB; commit `5,014` MiB; median `635` / `905` ms). The two architectures agreed on `982/987` questions (`99.5%`), and repeated runs on the same machine matched on all `987/987` answers and probabilities.

Three unmodified single-question calls from the 2 November 2026 x86-64 interface check ([验证结果/单题接口验收_20261102-161257](验证结果/单题接口验收_20261102-161257)) illustrate real responses, including one wrong prediction (single observations, not Snapdragon medians):

```text
Example 1 (test_support row 0, queue):   pred=sales_ops (p=0.999)     label=sales_ops    ok=true   latency=1.302s  input_tokens=218  output_tokens=0
Example 2 (test_assistant row 0, tool):  pred=support_chat (p=1.000)  label=support_chat ok=true   latency=1.708s  input_tokens=268  output_tokens=0
Example 3 (ood_support row 0, queue):    pred=sales_ops (p=0.857)     label=damage_claim ok=false  latency=1.831s  input_tokens=295  output_tokens=0
```

#### Quantization, context length and compute backend levers

Measured on three-question batch runs (27 October 2026 and 1 November 2026; not comparable to single-question timings):

- **Context and batch size (`-c 8192 -b 2048 -ub 2048` → `-c 2048 -b 512 -ub 512`):** on Snapdragon 0.8B C `Q8_0`, commit charge drops from `5,014` to `2,119` MiB and peak working set from `2,314` to `2,196` MiB while all `987/987` answers stay identical; support median changes from `635` to `851` ms. On x86-64, commit drops from `4,253` to `1,360` MiB with `987/987` identical answers (`1,260` → `1,238` ms).
- **Weight quantization (`Q8_0` vs custom `Q4_K_M`):** on Snapdragon 0.8B FT, file size drops from `775` to `528` MiB and peak working set from `2,314` to `1,819` MiB, while PyTorch agreement drops from `99.2%` / `99.6%` to `94.9%` / `97.9%` and support median moves from `669` to `812` ms. On Snapdragon 4B FT-cf, file size drops from `4,276` to `2,893` MiB and peak memory from `9,609` to `6,842` MiB (`96.1%` / `99.8%` → `95.3%` / `99.6%`). On x86-64 0.8B C, `Q4_K_M` lowers accuracy (`95.3%` vs `96.5%`) without reducing process working set (`1,583` vs `1,552` MiB).
- **Compute backend (CPU vs Adreno OpenCL `-ngl 99`):** on Snapdragon 0.8B FT `Q8_0`, Adreno OpenCL is slower (`1,035` vs `669` ms support median), uses higher process working set (`4,105` vs `2,314` MiB plus about `3,400` MiB shared GPU memory), and lowers PyTorch agreement (`97.6%` / `99.0%` vs `99.2%` / `99.6%`). Hexagon NPU was not tested because Windows driver test-signing was disabled.

### Result 4: Cloud x86-64 concurrency hits speed before memory

On 3 November 2026, the delivered `Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf` ran on an Azure `Standard_D16as_v5` VM (AMD EPYC 7763, 16 logical processors, ~64 GiB RAM, Windows 11 Pro, `llama.cpp b11935` x64 CPU, 8 threads). Each tier kept `N` single-question requests in flight across `N` server slots of `8,192` tokens each (`-c 8192×N`), sending the same 384 single-question requests (first 32 records of each of the four test sets) with a 180 s client timeout.

| Requests in flight (= server slots, 8,192 tokens per slot) | Successful / total requests | Correct / total requests (same 384 questions; failures count as wrong) | Median latency (s, successful requests) | p95 latency (s, successful requests, nearest rank) | Throughput (successful requests/s, wall clock) | Peak process working set, whole run (MiB) | Peak private commit (MiB, sampled every 0.5 s) | Lowest available physical memory on the VM (MiB, other processes included) |
|---|---|---|---|---|---|---|---|---|
| 1 | 384 / 384 | 360 / 384 | 0.92 | 1.85 | 0.923 | 1,674 | 4,263 | 32,845 |
| 2 | 384 / 384 | 360 / 384 | 2.32 | 2.81 | 0.929 | 1,790 | 4,378 | 33,750 |
| 4 | 384 / 384 | 360 / 384 | 4.21 | 5.30 | 0.930 | 2,238 | 4,827 | 33,467 |
| 8 | 384 / 384 | 360 / 384 | 8.48 | 10.83 | 0.925 | 3,756 | 6,349 | 32,101 |
| 16 | 384 / 384 | 360 / 384 | 16.57 | 20.04 | 0.927 | 5,033 | 7,648 | 30,893 |
| 32 | 375 / 384 | 353 / 384 | 26.20 | 41.08 | 0.919 | 6,906 | 9,505 | 29,011 |

#### Concurrency limits and Snapdragon three-question check

- **Speed saturates before memory:** throughput stays at `0.919`–`0.930` requests/s across all tiers while median latency grows from `0.92` s to `26.20` s. Peak working set grows with slots from `1,674` to `6,906` MiB (`2,238` MiB at concurrency 4 is the highest tested tier within `3` GiB; tiers 5–7 were not tested).
- **Failures at concurrency 32:** `9` requests hit the `180` s client timeout with no out-of-memory error in `server.log` and at least `29,011` MiB physical RAM (`33,760` MiB commit headroom) still free. Concurrency `16` is a measured error-free lower bound; tiers `64`, `128`, and `256` stopped per protocol after the first failing tier.
- **Snapdragon check (three-question mode, 1 November 2026):** across five tiers (1–8 in flight, 4 or 8 slots) on Snapdragon with 0.8B C `Q8_0`, concurrent throughput stayed at `0.85`–`0.97` requests/s vs `1.15` requests/s sequential estimate while support median rose from `624` ms to `7,959` ms (4 slots) or `5,619` ms (8 slots). Cloud x64 figures do not convert to Snapdragon.

### Result 5: Long-history tickets under an 8192 window drop in accuracy with 7 refusals

On 1 November 2026, 160 simulated long-history support tickets (`case_history` 5,350–30,379 characters, 3,034–8,052 mean tokens per question, median 4,869, three questions per request, governed by history clauses H1/H2/H3) ran on x86-64 with 0.8B round-2 C `Q8_0` and `-c 8192` (4 slots). Two controls tested the same 160 tickets without history (`longshort`, clauses kept) and without history or clauses (`longplain`, training format):

```text
long_test_support (160 records, -c 8192):
  refused: 7 records (2x HTTP 400 "request (... tokens) exceeds the available context size (8192 tokens)",
                      5x HTTP 500 "Context size has been exceeded")
  scored:  153 records / 459 questions -> 206/459 correct (44.9%)
           queue 26.1% (40/153), onsite_eligible 77.1% (118/153), urgency 31.4% (48/153)
           H1/H2 controls: 0/53 (0.0%); median latency 26,395 ms (p90 37,560 ms); peak WS 5,060 MiB; 146 KV purges
longshort control (160 records / 480 questions): 303/480 correct (63.1%), median 2,578 ms, peak WS 1,722 MiB
longplain control (160 records / 480 questions): 403/480 correct (84.0%), median 1,338 ms, peak WS 1,403 MiB
```

Limits: the largest successful request carried `24,155` input tokens across three questions (~`8,052` per question). Larger `-c` settings, single-question long inputs, Snapdragon, and 4B were not tested; this establishes low accuracy and `-c 8192` refusals for 0.8B C on this simulated long-history task, not an absolute model context ceiling.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, 70 `unittest` cases (step 1) | your machine, CPU only | under 30 seconds | no Azure charge |
| Simulated Contoso data: messages from two generator models, long histories from `gpt-5.4` | an OpenAI-compatible endpoint; the machine and the endpoint are not recorded | not recorded | no price: token counts are recorded, token prices are not |
| GPU host setup, `remote_setup.sh` (step 3), 27 October 2026 | Azure `Standard_NC40ads_H100_v5`, 1 × H100 NVL (95,830 MiB) | 11 seconds on an environment that already existed; a setup from scratch was not timed | 0.03 USD (Spain Central) |
| Public transfer-v4 baseline, released Kev-0.8B and Kev-4B on 656 questions (step 3) | the same VM | 3 min 8 s, of which the two benchmarks took 85 s and 103 s | 0.47 USD (Spain Central) |
| Round-1 training: 0.8B FT, 0.8B FT-cf, 4B FT, 4B FT-cf (Result 1) | the same VM | 1,614 s, 698 s, 940 s and 1,207 s, 74.3 minutes in total | 4.07, 1.76, 2.37 and 3.04 USD, 11.24 USD in total (Spain Central) |
| Whole round-1 session on 27 October 2026: setup, baselines, both sizes and recipes, calibration, evaluation, GGUF conversion and memory probes | the same VM | 2 h 53 min of VM time | 26.16 USD (Spain Central) |
| Round-2 training of the 0.8B arms A, B and C, 1 November 2026 (Result 1; C is step 4) | Azure `Standard_NC40ads_H100_v5`, 1 × H100 NVL | 855 s, 1,318 s and 1,362 s | 2.16, 3.32 and 3.43 USD (Spain Central) |
| Round-2 C export to GGUF (step 4) | the same VM, CPU only | BF16 conversion not recorded; quantization 1.81 s to `Q8_0` and 2.45 s to `Q4_K_M` | 0.01 USD for the quantization (Spain Central) |
| Laptop runs with three questions per request, 11 configurations, 27 October 2026 (Result 3) | Snapdragon X Elite X1E80100 laptop, CPU and Adreno GPU | not recorded | no Azure charge |
| Local trial, 3 requests (step 2), 28 and 30 October 2026 | the Snapdragon X Elite laptop; an Azure VM with AMD EPYC 7763 | 617–784 ms per request on the laptop, 1,633–1,823 ms on the VM | no Azure charge on the laptop; no price on the VM: size not recorded |
| Laptop runs of round-2 C: default settings twice, lean settings and 5 concurrency tiers, 1 November 2026 (Results 3 and 4) | Snapdragon X Elite X1E80100 laptop, CPU | 254.5–393.7 seconds per run | no Azure charge |
| Single-question laptop evaluation, 2,949 requests, 3 November 2026 (step 5; Result 2) | Snapdragon X Elite X1E80100 laptop, CPU, 12 threads | 1,787.3 seconds (29.8 minutes), including 2 warm-ups per test set | no Azure charge |
| x86-64 runs with three questions per request: FT-cf (two runs and five concurrency tiers) and round-2 C (two default runs, lean settings, `Q4_K_M`), 30 October to 1 November 2026 (Result 3) | Azure VM, AMD EPYC 7763, 8 cores / 16 threads, 64 GB; size and region not recorded | 348.6–463.9 seconds per run where `run.json` records it; the two runs of 30 October record none | no price: VM size not recorded |
| x86-64 long-history test, 160 tickets and two controls, 1 November 2026 (Result 5) | an Azure VM with the same description | 4,413.7 seconds (73.6 minutes) with history; 424.1 and 218.5 seconds for the controls; an earlier FT-cf run on 8k-token inputs took 1,773.3 seconds | no price: VM size not recorded |
| Single-question interface check, 3 requests, 2 November 2026 (Result 3) | an x86-64 machine; size not recorded | 1.302, 1.708 and 1.831 seconds per request | no price: machine size not recorded |
| Cloud x86-64 concurrency, 6 tiers of 384 single-question requests, 3 November 2026 (step 6; Result 4) | Azure `Standard_D16as_v5`, AMD EPYC 7763, 16 logical processors; region not recorded | 41 min 45 s from the start of the first tier to the end of the last | no price: the list price of `Standard_D16as_v5` was not read |

Where these come from: the offline-test time is the `Ran 70 tests in 28.571s` line printed by `python -m unittest discover -s tests` on 8 December 2026. The token counts are in the `*.usage.json` files under [data/contoso](data/contoso) and [data/pilot](data/pilot). The setup and baseline times are the `SETUP_START`, `SETUP_DONE`, `BENCH_START` and `PUBLIC_BASELINE_DONE` lines of [setup.log](验证结果/公开基线复现_20261027-123403/logs/setup.log) and [public_baseline.log](验证结果/公开基线复现_20261027-123403/logs/public_baseline.log); setup.log shows packages being uninstalled, so the environment already existed. The round-1 training times are the `wall_s` values of the `TRAIN_DONE` and `TRAIN_CF_DONE` lines in the status files of [0.8B](验证结果/微调评测_20261027-220226/runs/0.8b) and [4B](验证结果/微调评测_20261027-220226/runs/4b). The 2 h 53 min is the VM time stated in section 4.1 of the first-round report ([English](文档/Finetuning-and-On-Device-Validation-Report.md), [Chinese](文档/微调与端侧验证报告_20261027-130700.md)); the logs run from 19:29:05 to 22:03:37 UTC, before the GGUF conversion. The round-2 times are `training.*.wall_s` in [round2_summary.json](验证结果/第二轮微调评测_20261101-101948/summary/round2_summary.json). The quantization times are the `quantize time` lines of [quantize-Q8_0.log](验证结果/第二轮微调评测_20261101-101948/gguf/0.8b-r2C/quantize-Q8_0.log) and [quantize-Q4_K_M.log](验证结果/第二轮微调评测_20261101-101948/gguf/0.8b-r2C/quantize-Q4_K_M.log); [convert.log](验证结果/第二轮微调评测_20261101-101948/gguf/0.8b-r2C/convert.log) records no time. The device-run times are `wall_seconds_incl_warmup` in the `run.json` of each run; the machine is described by the folder's `machine.json` where it has one, otherwise by `device_info.txt` or `run.json`: [Snapdragon, 27 October](验证结果/端侧引擎_20261027-124700) (these `run.json` files record no time), [x86-64 FT-cf](验证结果/端侧引擎_x64_20261030-234858), [x86-64 concurrency](验证结果/端侧引擎_x64并发_20261031-013937), [x86-64 round-2 C](验证结果/端侧引擎_x64第二轮C_20261101-171344), [x86-64 long history](验证结果/端侧引擎_x64长输入真题_20261101-224312), [x86-64 8k-token inputs](验证结果/端侧引擎_x64长输入_20261101-101318), [Snapdragon round-2 C](验证结果/端侧引擎_骁龙第二轮C_20261101-203702), [Snapdragon concurrency](验证结果/端侧引擎_骁龙并发第二轮C_20261101-225349) and [single-question evaluation](验证结果/单题端侧评测_骁龙_20261103-111934/公开/r2c-kev-0.8b-Q8_0-cpu/run.json). The local-trial times are `client_latency_ms` in [本机试用_20261028-201046](验证结果/本机试用_20261028-201046) and [本机试用_x64_20261030-135532](验证结果/本机试用_x64_20261030-135532/environment.public.json), and the interface-check times are `latency_ms` in [单题接口验收_20261102-161257](验证结果/单题接口验收_20261102-161257). The concurrency time runs from `started_utc` of the first tier to `finished_utc` of the last tier in the `result.json` files under [云机单题并发容量_20261103-130933/公开](验证结果/云机单题并发容量_20261103-130933/公开), whose [machine.json](验证结果/云机单题并发容量_20261103-130933/公开/machine.json) names the VM size. Prices are Azure Retail Prices API list prices, Linux pay-as-you-go, read on 8 December 2026: `Standard_NC40ads_H100_v5` costs 9.074 USD per hour in Spain Central, the region of the project's own price lookup (9.07 USD per hour on 27 October 2026). The figures leave out disks and storage, network traffic, VM time between the recorded stages (except inside the 2 h 53 min session), the generator-model tokens and the laptop.

## Model Choice and Composition

### Why Kev 0.8B and 4B

Kev provides Apache-2.0 open weights that accept labeled JSONL fine-tuning and export directly to `llama.cpp`. Producer transfer-v4 figures below come from [Jared Palmer / Kev](https://github.com/jaredpalmer/kev/blob/2074cc44256200bb37540103fa4572901faa10f3/README.md) (commit `2074cc44`) and are not this project's Contoso task scores; full selection analysis is in [docs/RESULTS.md](docs/RESULTS.md) and [文档/](文档/).

<img src="images/kev-leaderboard.png" width="900" alt="Unmodified producer chart from Jared Palmer / Kev at commit 2074cc44 showing transfer-v4 development accuracy: Jev 85.7%, Kev-27B 85.1%, Kev-9B 82.0%, Kev-4B 81.7%, and Kev-0.8B 64.8% across source tasks.">

What the figure shows: producer-reported transfer-v4 development accuracy across Jev and the Kev family (unchanged figure from [jaredpalmer/kev](https://github.com/jaredpalmer/kev/blob/2074cc44256200bb37540103fa4572901faa10f3/README.md), Apache-2.0, recorded in [images/provenance.json](images/provenance.json)).

| Model | Nominal base-model parameter scale | transfer-v4 development accuracy (author's evaluation) | Training state limit (tokens) | Validated input length (tokens) | Weights and this project's scope |
|---|---|---|---|---|---|
| Microsoft-Decision-1 | 9B (Qwen3.5-9B, post-trained by Microsoft) | Not evaluated on this suite | Not disclosed | Product commitment: 32,768 per request | Hosted in Microsoft Foundry, Preview; not tested in this project |
| Jev | Not disclosed by the author | 85.7% | Not disclosed | Not disclosed | TypeSafe hosted API; not tested in this project |
| Kev-27B | 27B | 85.1% | 32,768 | 65,536 | Open weights; not deployed in this project |
| Kev-9B | 9B | 82.0% | 7,552 | 8,192 | Open weights; not deployed in this project |
| Kev-4B | 4B | 81.7% | 7,552 | 8,192 | Open weights; fine-tuned and deployed on-device in this project |
| Kev-0.8B | 0.8B | 64.8% | 7,552 | 8,192 | Open weights; fine-tuned and deployed on-device in this project |

### What fine-tuning updates and packages into GGUF

Running `jaredpalmer/kev-0.8b@v1.0` consists of a **frozen Qwen3.5-0.8B-Base backbone** (`--base`, `--base_revision`), **Kev's rank-16 LoRA adapters** (`lora=16`, `full_ft=0`), and **Kev's 256-dim pointer head** (two linear layers scoring each option's `</opt>` hidden state against `<decide>`). Passing `--init_from jaredpalmer/kev-0.8b@v1.0` continues training those existing LoRA and pointer-head weights (`11.3M` trainable parameters on 0.8B; `33.8M` on 4B) without stacking a second adapter ([training_config.json](验证结果/第二轮微调评测_20261101-101948/runs/0.8b/r2-C/training_config.json), [Kev `Checkpoint.warm_start()`](https://github.com/jaredpalmer/kev/blob/2074cc44256200bb37540103fa4572901faa10f3/kev/checkpoint.py)). Temperature calibration then freezes all weights and fits one scalar `T` on `calib.jsonl` (`T = 2.83` for round-2 C). GGUF export merges LoRA into the backbone and packs the pointer head, tokenizer, and `qwen35.decision.temperature.{choice,score,noul}` into one self-contained file.

## Steps

These steps run the offline verification suite, invoke an existing fine-tuned GGUF locally, or reproduce the full H100 training, GGUF export, and on-device evaluation pipeline. Run local commands from the project root `Deep-Learning/AIPC-Decision-Model-Finetune`.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run all 70 offline tests | `git sparse-checkout`, `python -m unittest discover -s tests` | 28 to 30 seconds for tests ([measured](docs/TESTING.md#offline-tests)) |
| 2 | your machine (Windows ARM64/x64) | start `llama-server` and send one `/v1/systemone` request | `llama-server.exe`, `python -B scripts\systemone_client.py --request ...` | ~2.3–4.6 s load; <1 s per request on Snapdragon, 1.6–1.8 s on x64 |
| 3 | Linux GPU host (1× H100 NVL) | install Kev commit `2074cc44` and verify public transfer-v4 baseline | `bash scripts/remote_setup.sh`, `bash scripts/remote_public_baseline.sh` | baselines 3 min 8 s; a setup from scratch was not timed |
| 4 | your machine → GPU host | upload data, train/calibrate round-2 C, export and quantize GGUF | `scp`, `bash scripts/remote_round2.sh 0.8b C`, `bash scripts/remote_export_round2.sh 0.8b C` | 22 min 42 s training (export not recorded) |
| 5 | your machine (Snapdragon / x64) | pull verified GGUF and run single-question evaluation | `.\scripts\pull_gguf.ps1 -Size 0.8b-r2C -Only Q8_0`, `pwsh -File scripts\run_engine_eval.ps1 ...` | ~30 minutes for all 4 sets on Snapdragon |
| 6 | optional (Windows x64 / local) | run single-question concurrency sweep or browser trial UI | `python scripts\run_concurrency_capacity.py ...`, `python -B scripts\try_ui.py --start-server` | ~42 minutes (6 tiers on x64); interactive for UI |

Prerequisites:

- **Offline tests (Step 1).** Python 3.11+ (tested on Python 3.13); optional `pip install -r requirements-docs.txt` (`Pillow==12.3.0`, `markdown-it-py==4.2.0`) for Markdown table tests, plus Git Bash and PowerShell 7 for shell failure-path tests.
- **Local inference (Steps 2, 5, 6).** Windows 11 ARM64 (Snapdragon X Elite) or Windows x86-64, PowerShell 7, Python 3.11+, and [llama.cpp b11935](https://github.com/ggml-org/llama.cpp/releases/tag/b11935): `llama-b11935-bin-win-cpu-arm64.zip` (SHA-256 `fe9db0136dd8f7e39240c90cd1c1107ff59a8ef27c5517472e9d2c4c0dc9511f`) extracted to `C:\Tools\llama.cpp\b11935-cpu\`, or `llama-b11935-bin-win-cpu-x64.zip` (SHA-256 `d13e3d617a724eef10a533b18d1178b5292f7f1395965adf4e83b1ab4e9fc4b6`) for x64. A fine-tuned GGUF (`Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf`, 775 MiB) is produced by Step 4.
- **GPU training host (Steps 3–4).** Ubuntu 24.04 with an NVIDIA GPU supporting `bf16` (tested on Azure `Standard_NC40ads_H100_v5`, 1× H100 NVL, driver 615.71.10, CUDA 12.8), ~50 GB free on `/mnt`, GitHub and Hugging Face access, and key-based SSH (`$SSH_TARGET`, `$SSH_PORT`). The VM bills by the hour until deallocated; scripts never deallocate it automatically.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/AIPC-Decision-Model-Finetune
cd Deep-Learning/AIPC-Decision-Model-Finetune

python -m unittest discover -s tests
```

Expected output (with `requirements-docs.txt`, Bash, and PowerShell 7 available):

```text
Ran 70 tests in <n>s

OK
```

### 2. Try an existing fine-tuned GGUF locally

Start `llama-server` in one PowerShell 7 terminal (replace `$Engine` and `$Model` with your paths):

```powershell
$Engine = 'C:\Tools\llama.cpp\b11935-cpu\llama-server.exe'
$Model = 'C:\Tools\models\contoso-kev\Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf'
if (-not (Test-Path -LiteralPath $Engine)) { throw 'llama-server not found' }
if (-not (Test-Path -LiteralPath $Model)) { throw 'fine-tuned GGUF not found' }
& $Engine -m $Model --alias contoso-kev-0.8b-r2c --host 127.0.0.1 --port 8080 `
    -c 8192 -b 2048 -ub 2048 -ngl 0 --cache-ram 0 --offline
```

In a second PowerShell 7 terminal at the project root, check health and send one unlabeled request:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8080/health
$Run = Join-Path '验证结果' ('本机试用_' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
python -B scripts\systemone_client.py --url http://127.0.0.1:8080/v1/systemone `
    --request data\contoso\examples\support.json --out "$Run\support-us"
```

Expected server log markers and client output structure (from the 28 October 2026 and 3 November 2026 runs):

```text
init: decision model type: kev
load_model: initializing, n_slots = 4, n_ctx_slot = 8192, kv_unified = 'true'
# client writes $Run\support-us\result.json with keys: captured_utc, url, input_sha256, request, client_latency_ms, response (usage.output_tokens = 0)
```

### 3. Set up the GPU host and verify the public baseline

Copy `scripts/` to the Linux GPU host and run inside its Bash shell:

```bash
bash scripts/remote_setup.sh
bash scripts/remote_public_baseline.sh
```

Expected completion lines (from [scripts/remote_setup.sh](scripts/remote_setup.sh) and the 27 October 2026 baseline run):

```text
triton 3.7.1 fla 0.5.2
SETUP_DONE <timestamp> kev_commit=2074cc44256200bb37540103fa4572901faa10f3
# transfer-v4 dev (656 questions): Kev-0.8B acc=0.6479, Kev-4B acc=0.8171
```

### 4. Upload data, train, calibrate and export round-2 C

Upload the manifest-verified JSONL files from PowerShell 7 at the project root:

```powershell
$files = @((Get-ChildItem -LiteralPath data\contoso\final -Filter *.jsonl).FullName) + (Resolve-Path -LiteralPath data\contoso\final\manifest.json).Path
ssh -n -p $SSH_PORT $SSH_TARGET "mkdir -p /mnt/aipc/data/contoso"
scp -P $SSH_PORT $files "${SSH_TARGET}:/mnt/aipc/data/contoso/"
ssh -n -p $SSH_PORT $SSH_TARGET "cd /mnt/aipc/data/contoso && sha256sum *.jsonl"
```

Verify every hash matches [data/contoso/final/manifest.json](data/contoso/final/manifest.json), then train, calibrate, evaluate, and export 0.8B round-2 C on the GPU host (add `bash scripts/remote_pipeline_v2.sh 0.8b` first if `b0-*` comparison baselines are not yet on the host; full round-1 commands stay in [docs/RESULTS.md](docs/RESULTS.md)):

```bash
bash scripts/remote_round2.sh 0.8b C
bash scripts/remote_llama_prep.sh
bash scripts/remote_export_round2.sh 0.8b C
```

Expected status markers in `~/remote-workspaces/aipc-decision/state/round2-0.8b-C.status` and `/mnt/aipc/gguf/0.8b-r2C/`:

```text
TRAIN_DONE arm=C wall_s=<seconds> peak_gpu_mib=<mib> epochs=4 <timestamp>
CALIBRATED arm=C ...
ROUND2_DONE arm=C <timestamp>
# /mnt/aipc/gguf/0.8b-r2C/ contains Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf, metadata.txt, gguf.sha256
```

### 5. Pull the GGUF and run single-question laptop evaluation

From PowerShell 7 at the project root (set `$SSH_TARGET` and `$SSH_PORT`, and stop any manual Step 2 server on port 8118):

```powershell
.\scripts\pull_gguf.ps1 -Size 0.8b-r2C -Only Q8_0 -SshTarget $SSH_TARGET -SshPort $SSH_PORT
$Run = Join-Path '验证结果' ('单题端侧评测_骁龙_' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\run_engine_eval.ps1 `
    -Model C:\Tools\models\contoso-kev\Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf `
    -Label r2c-kev-0.8b-Q8_0-cpu -SingleQuestion -OutRoot $Run -Port 8118
```

Expected completion lines (from [scripts/pull_gguf.ps1](scripts/pull_gguf.ps1) and [scripts/run_engine_eval.ps1](scripts/run_engine_eval.ps1)):

```text
Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf  sha256 <16-hex>  OK
__PULL_GGUF_DONE__ 0.8b-r2C
test_support: acc=<n> p50=<ms> ms p90=<ms> ms
__ENGINE_EVAL_DONE__ r2c-kev-0.8b-Q8_0-cpu
```

### 6. Optional: cloud x86-64 concurrency test and local browser trial

Run the single-question concurrency capacity test on a Windows x64 host or launch the local browser trial UI (`http://127.0.0.1:8090`, Ctrl+C stops both UI and server):

```powershell
python scripts\run_concurrency_capacity.py --engine C:\Tools\llama.cpp\b11935-cpu-x64\llama-server.exe `
    --model C:\Tools\models\contoso-kev\Contoso-Kev-0.8B-FTcf-R2C-Q8_0.gguf `
    --data data\contoso\final --out 验证结果\云机单题并发容量_新运行

python -B scripts\try_ui.py --start-server
```

### If a step stops

| You see | Do |
|---|---|
| `engine output already exists: <path>` or `FileExistsError` | pass a new timestamped `-OutRoot` or `--out` path; the scripts refuse to overwrite earlier evidence |
| `port <Port> is still in use after 60 s` | inspect the owning process with `Get-NetTCPConnection -LocalPort <Port> -State Listen` and stop your earlier `llama-server`, or choose another `-Port` |
| `llama-server exited with code <code>; see <log>` or `not healthy after 900 s` | open the named log; confirm the `b11935` binary matches CPU architecture (ARM64 vs x64) and the GGUF path exists |
| `The endpoint did not return an answer for every requested question` | confirm `llama-server` logged `decision model type: kev` (requires `llama.cpp b11935` and a Kev GGUF, not a plain chat model) |
| `triton` import fails on `fla 0.5.2` autotune key `"BT"` | always invoke `/mnt/aipc/kev/.venv/bin/python` directly; never use `uv run`, which downgrades `triton` to 3.4 |
| `MISSING_DATA <path>` or `MISSING_COMPARISON_INPUT` | upload all `data/contoso/final/*.jsonl` files and confirm `b0-*` evaluation folders exist before running `remote_round2.sh` |
| `NOT_CALIBRATED` or `CONVERT_FAILED` or `QUANT_FAILED` | check the matching `.status`, `convert.log`, or `quantize-*.log`; rerun calibration before export rather than shipping an uncalibrated file |
| `pass -SshTarget user@host or set $env:AIPC_SSH_TARGET` | pass `-SshTarget` and `-SshPort` explicitly or set `AIPC_SSH_TARGET` and `AIPC_SSH_PORT` |
| `<n> GGUF file(s) failed the SHA-256 check` or `no gguf.sha256 for <Size>` | finish Step 4 export on the GPU host and re-run `scripts\pull_gguf.ps1` so corrupted chunks re-download |
| `no PyTorch rows for <w> under <TorchPrefix>` or `parity comparison failed` | for single-question mode keep default `-SingleQuestion`; for historical three-question replay (`-SingleQuestion:$false`), point `-TorchPrefix` to a folder holding `rows.json` |
| `400 request (... tokens) exceeds the available context size (8192 tokens)` or `500 Context size has been exceeded` | input plus options exceeded the configured `-c 8192` slot window; shorten or pre-extract the ticket history before calling 0.8B |
