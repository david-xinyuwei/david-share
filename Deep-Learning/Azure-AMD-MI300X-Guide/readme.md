# Azure AMD MI300X Guide: Open-Model Deployment, H200 Comparison, Inference Optimization, and Host-Driver Regression

[![Hardware](https://img.shields.io/badge/Hardware-Azure%20ND%20MI300X%20v5%20%C2%B7%208x192GB-0078D4)](#purpose)
[![Chapters](https://img.shields.io/badge/Chapters-4%20MI300X%20studies-0078D4)](#results)
[![Dates](https://img.shields.io/badge/Work%20dates-2025--04%20to%202026--10-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/Offline%20tests-15%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Running open-weight models on Azure `Standard_ND96isr_MI300X_v5` (8 × AMD Instinct MI300X, 192 GB HBM3 per GPU, 1,536 GB node total) requires answering four operational questions in sequence: how to prepare the VM and serve large models, when MI300X beats or trails NVIDIA H200, how much throughput three-layer inference tuning recovers on MI300X, and how to isolate a host-driver collective regression. This topic folder consolidates the original MI300X deployment guide and three merged chapters to answer those four questions in one place:

1. How do you configure NVMe RAID0, Docker, and ROCm on Azure `Standard_ND96isr_MI300X_v5` and deploy and benchmark DeepSeek R1 671B (SGLang), Qwen3-235B-A22B, Qwen 2.5 72B, and Qwen 2.5 VL 7B (vLLM)? See the full migrated guide in [`docs/GUIDE.md`](docs/GUIDE.md).
2. On dense models (Llama 8B–405B) versus large MoE models (DeepSeek-R1 671B), where does AMD MI300X lead or lag NVIDIA H200, and which part comes from hardware versus software? See [`MI300X-vs-H200-Inference-Benchmark/`](MI300X-vs-H200-Inference-Benchmark/).
3. What throughput gains are measured on ND MI300X v5 when optimizing MiMo-V2.5-Pro across serving framework, kernels, and 1P1D disaggregation, and what does the independent two-node RCCL check deliver? See [`LLM-Inference-Optimization-on-Azure-GPU-VMs/`](LLM-Inference-Optimization-on-Azure-GPU-VMs/).
4. Why did eight-GPU AllReduce bandwidth drop from about 315 GB/s to 42 GB/s after upgrading the VM operating system AMDGPU kernel driver (`6.12.12` to `6.16.13`) together with ROCm/RCCL, while upgrading only container userspace on the old driver did not reproduce the drop? See [`MI300X-ROCm-Host-Driver-AllReduce-Regression/`](MI300X-ROCm-Host-Driver-AllReduce-Regression/).

See [Results](#results) for the measured numbers across all four tracks, and [Steps](#steps) to run the offline checks and reproduction commands. Full deployment commands and logs moved from the old root page stay verbatim in [`docs/GUIDE.md`](docs/GUIDE.md), and offline verification coverage is documented in [`docs/TESTING.md`](docs/TESTING.md). For separate MI300X BF16 and MXFP4 large-MoE precision probes, see [`Large-MoE-Precision-and-Deployment-Guide`](../Large-MoE-Precision-and-Deployment-Guide/).

<img src="LLM-Inference-Optimization-on-Azure-GPU-VMs/images/test-topology-en.png" width="900" alt="Two-node Azure ND MI300X v5 1P1D serving topology: VM A hosts the TP8 prefill server, router, and benchmark client; VM B hosts the TP8 decode server; KV cache transfers over eight InfiniBand ports via Mooncake RDMA.">

What the figure shows: the two-node Azure ND MI300X v5 1P1D serving and measurement topology used in Chapter 2 (VM A running the TP8 prefill server, router, and benchmark client; VM B running the TP8 decode server; Mooncake RDMA transferring KV cache over eight InfiniBand ports). It is an original explanatory diagram drawn by the author via [`tools/draw_diagrams.py`](LLM-Inference-Optimization-on-Azure-GPU-VMs/tools/draw_diagrams.py) (ledger: [`images/SOURCES.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/images/SOURCES.json)), not live runtime telemetry.

4 things to know before you start:

- **Merged chapters and dates:** `MI300X-vs-H200-Inference-Benchmark/`, `LLM-Inference-Optimization-on-Azure-GPU-VMs/`, and `MI300X-ROCm-Host-Driver-AllReduce-Regression/` were standalone projects until 2026-12-07 and keep their own READMEs, scripts, evidence, and commit dates. Recorded work spans 2025-04-01 for the root guide's one dated container log ([docs/GUIDE.md](docs/GUIDE.md); other run dates not recorded; oldest visible repository commit 2026-06-15), 2026-04-27 for the MI300X vs H200 comparison, 2026-09-27 to 2026-10-17 for the MiMo-V2.5-Pro optimization and RCCL runs (dates of commits `13de5572` and `28a790fa`, which added their evidence; the run dates were not recorded), and 2026-10-12 for the host-driver AllReduce regression case.
- **Version snapshot:** Container tags in [`docs/GUIDE.md`](docs/GUIDE.md) (`ubuntu-hpc:2204-rocm:22.04.2025030701`, `rocm/sgl-dev:upstream_20250312_v1`, `rocm/vllm-dev:nightly_main_20250423`) and the Azure dense benchmark data in Chapter 1 (`ROCm 6.8.5`) reflect the software stacks at their recorded dates; re-benchmark on current ROCm, SGLang, and vLLM releases before sizing production workloads.
- **Measurement boundaries:** Tracks 1, 3, and 4 report direct measurements on Azure `Standard_ND96isr_MI300X_v5` (Track 3 compares MI300X against MI300X only, and its recorded throughput runs used fixed MTP acceptance 3, FP8 KV, and INT8 Quick Reduce). Track 2 synthesizes public Azure AI Benchmarking Guide, dstack third-party, and AMD data, where MoE runs compare asymmetric engines (vLLM on MI300X vs TRT-LLM on H200).
- **Driver regression safety:** Track 4 is a reproducible investigation case for AMDGPU `6.16.13` (AMDGPU 30.30.4), not a production upgrade recommendation; physical-host GIM/firmware state was not captured and driver-only rollback restoration has not yet been tested.

## Results

4 results, in the order of the work:

1. [Azure ND MI300X v5 setup and open-model benchmarks](#result-1-azure-nd-mi300x-v5-setup-and-open-model-benchmarks): on 8 × MI300X, DeepSeek R1 671B on SGLang reached `2771.4` tok/s (Focused, 300 concurrent, avg TTFT `2031.1` ms), `2351.2` tok/s (Analysis), and `1652.3` tok/s (Reasoning); Qwen3-235B-A22B on vLLM reached `3554.4601` output tok/s (`5428.2653` total tok/s, avg TTFT `1.4027` s at 256 concurrent); Qwen 2.5 VL 7B averaged `6.52` s single-GPU latency (1024/1024).
2. [MI300X vs H200 on dense and MoE inference](#result-2-mi300x-vs-h200-on-dense-and-moe-inference): H200 led MI300X on dense Llama 8B–405B, with MI300X throughput `24%` to `39%` below H200 (Azure vLLM FP8, backed by `480.9` vs `316.8` GB/s 8 GB AllReduce, `+52%`), whereas MI300X led online DeepSeek-R1 671B serving at `4,574` vs `4,176` tok/s (`+10%`, dstack vLLM vs TRT-LLM) using `1,536` vs `1,128` GB node HBM (`+36%`).
3. [Three-layer optimization for MiMo-V2.5-Pro and two-node RCCL](#result-3-three-layer-optimization-for-mimo-v25-pro-and-two-node-rccl): on ND MI300X v5, CK FP8 GEMM + unified verify raised 64K/1K batch-16 decode from `743` to `934` tok/s (`+25.65%`, A/B N=2), a shape-tuned fused-MoE table raised 1P1D 8K prefill from `16,716` to `20,781` tok/s (`+24.32%`) and 8K/1K C=128 decode from `2,209` to `2,487` tok/s (`+12.56%`), and two-node RCCL averaged `354.57` GB/s on host (16 GiB `361.31` GB/s) and `359.24` GB/s in Moby container (16 GiB `364.28` GB/s).
4. [Native host-driver upgrade AllReduce regression](#result-4-native-host-driver-upgrade-allreduce-regression): upgrading VM AMDGPU `6.12.12` (ROCm `6.4.4`, RCCL `2.22.3`) to `6.16.13` (ROCm `7.2.4`, RCCL `2.27.7`) cut 1 GiB out-of-place 8-GPU AllReduce `busbw` from `314.60` to `41.78` GB/s (`86.72%` decrease, 1 process) and `314.81` to `41.74` GB/s (`86.74%` decrease, 8 MPI processes), while the ROCm `7.2.4` / RCCL `2.27.7` container on old driver `6.12.12` stayed at `321.67` GB/s (`37.44` GB/s for the old-userspace container on `6.16.13`).

Where they come from: Result 1 comes from `Standard_ND96isr_MI300X_v5` runs in Azure `westus` recorded in [`docs/GUIDE.md`](docs/GUIDE.md), whose one dated log is from 2025-04-01; the other run dates are not recorded (first visible repository commit 2026-06-15). Result 2 comes from the 2026-04-27 synthesis of Azure AI Benchmarking Guide, dstack, and AMD public data in [`MI300X-vs-H200-Inference-Benchmark/README.md`](MI300X-vs-H200-Inference-Benchmark/README.md). Result 3 comes from ND MI300X v5 runs whose evidence was committed from 2026-09-27 (`13de5572`) to 2026-10-17 (`28a790fa`), in [`LLM-Inference-Optimization-on-Azure-GPU-VMs/README.md`](LLM-Inference-Optimization-on-Azure-GPU-VMs/README.md), [`evidence/measurements.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/measurements.json), [`evidence/raw/ab-64k-bs16.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/raw/ab-64k-bs16.json), and [`evidence/rccl/runs.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/rccl/runs.json). Result 4 comes from the 2026-10-12 `westus` native driver investigation in [`MI300X-ROCm-Host-Driver-AllReduce-Regression/README.md`](MI300X-ROCm-Host-Driver-AllReduce-Regression/README.md), [`data/native-summary.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/native-summary.json), [`data/comparison.csv`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/comparison.csv), and [`data/kernel-symptom-counts.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/kernel-symptom-counts.json).

### Result 1: Azure ND MI300X v5 setup and open-model benchmarks

On `Standard_ND96isr_MI300X_v5` (`ubuntu-hpc:2204-rocm:22.04.2025030701`, 8-disk NVMe RAID0 `/mnt/resource_nvme`, Docker `28.1.1`), [`docs/GUIDE.md`](docs/GUIDE.md) records end-to-end serving and stress-test measurements across four open models:

| Model and engine | Benchmark workload and concurrency | Output or total throughput | Latency / TTFT | Scope note |
|---|---|---|---|---|
| DeepSeek R1 671B (SGLang, TP=8) | Custom dialogue script, 300 concurrent (Focused / Analysis / Reasoning) | `2771.4` / `2351.2` / `1652.3` total tok/s | Avg TTFT `2031.1` / `1055.4` / `1075.9` ms | `rocm/sgl-dev:upstream_20250312_v1`; 300 completed per scenario |
| DeepSeek R1 671B (SGLang, TP=8) | EvalScope `longalpaca`, 300 concurrent (2000 reqs 150 out / 400 reqs 1024 out) | `157.1702` / `802.8203` output tok/s (`8428.545` / `6399.2207` total) | Avg TTFT `192.1444` / `177.9161` s | Avg input `7894.0285` / `7138.2275` tokens; 0 failed |
| Qwen3-235B-A22B (vLLM, TP=8, FP16) | EvalScope random, 256 concurrent, 1024 requests (64 in / 64–128 out) | `3554.4601` output tok/s (`5428.2653` total, `27.8689` req/s) | Avg TTFT `1.4027` s, avg TPOT `0.0604` s | `rocm/vllm-dev:nightly_main_20250423`; single thinking test `43.2` tok/s |
| Qwen 2.5 72B Instruct (vLLM V1, TP=8, BF16) | EvalScope `longalpaca`, 300 concurrent, 2000 requests (1024 out) | `934.5808` output tok/s (`8392.5007` total) | Avg TTFT `128.5064` s | Custom build `vllm:rocm6.3.1_v1` (823.5 s); custom script up to `253.7` tok/s |
| Qwen 2.5 VL 7B (vLLM, TP=1, FP16) | `benchmark_latency.py`, batch 1, 1024 in / 1024 out | Prompt `204.8` tok/s, generation `156.6` tok/s | Avg latency `6.52` s (p99 `6.53` s) | Single MI300X card (`rocm/vllm-dev:main`, `vLLM 0.7.4.dev388`) |

Recorded SGLang DeepSeek R1 671B startup and Focused 300-concurrency output from [`docs/GUIDE.md`](docs/GUIDE.md):

```text
[2025-04-01 03:42:15] The server is fired up and ready to roll!
==== DeepSeek-R1 Benchmark ====
Scenario        : focused
Completed req   : 300
TTFT ms         : avg=2031.1 | p50=2030.8 | p90=2038.1 | p99=2042.3
Total tokens/s  : 2771.4
```

Limits: `--enable-torch-compile` was unsupported in that SGLang container; raw EvalScope C3 output files (`results1.txt`, `results2.txt`) and low-concurrency screenshots (`images/2.jpg`–`4.jpg`) are not included in the repository.

### Result 2: MI300X vs H200 on dense and MoE inference

[`MI300X-vs-H200-Inference-Benchmark/README.md`](MI300X-vs-H200-Inference-Benchmark/README.md) (2026-04-27) contrasts hardware specifications, microbenchmarks, dense Llama 8B–405B throughput, and DeepSeek-R1 671B MoE serving:

| Comparison dimension | AMD MI300X (8× node) | NVIDIA H200 (8× node) | Relative difference | Source and condition |
|---|---|---|---|---|
| HBM capacity and bandwidth | `1,536` GB (`192` GB/GPU), `5.3` TB/s | `1,128` GB (`141` GB/GPU), `4.8` TB/s | MI300X `+36%` capacity, `+10%` bandwidth | Vendor datasheets |
| AllReduce 8 GB and FP8 GEMM 4K | `316.8` GB/s, `1,085` TF | `480.9` GB/s, `1,249` TF | H200 `+52%` AllReduce, higher GEMM utilization | Azure AI Benchmarking Guide |
| Dense Llama 8B–405B (vLLM FP8) | Lower across all 12 ISL/OSL points (e.g., 405B 2048/2048: `1,840` tok/s) | Higher across all 12 points (e.g., 405B 2048/2048: `3,014` tok/s) | MI300X `-24%` to `-39%` relative to H200 | Azure AI Benchmarking Guide (MI300X ROCm 6.8.5 vs H200 CUDA 12.8) |
| MoE DeepSeek-R1 671B FP8 online serving | `4,574` tok/s (vLLM) | `4,176` tok/s (TRT-LLM) | MI300X `+10%` | dstack third-party (3,200 in / 800 out; offline max H200 `6,311` tok/s SGLang) |
| Azure list-price context (2026) | ~$27/hr (`169` tok/s/$ on R1 online) | ~$36/hr (`116` tok/s/$ on R1 online) | MI300X `+46%` cost-performance on R1 online | Regional/commitment pricing varies |

Limits: Chapter 1 aggregates published benchmarks rather than newly measured runs in this folder; the Azure MI300X dense dataset (`ROCm 6.8.5`) was older than the H200 dataset, and the dstack MoE comparison used different inference engines (`vLLM` vs `TRT-LLM`).

### Result 3: Three-layer optimization for MiMo-V2.5-Pro and two-node RCCL

[`LLM-Inference-Optimization-on-Azure-GPU-VMs/README.md`](LLM-Inference-Optimization-on-Azure-GPU-VMs/README.md) isolates serving-framework, kernel, and PD-disaggregation changes for MiMo-V2.5-Pro on ND MI300X v5, alongside an independent two-node RCCL communication benchmark:

| Experiment and workload | Before -> after (or route) | Change or measured value | Evidence file and boundary |
|---|---|---|---|
| CK FP8 GEMM + unified verify (64K/1K decode, batch 16, 1 VM) | `743` -> `934` tok/s (exact means `743.12` -> `933.75`) | `+25.65%` (implied TPOT `21.53` -> `17.14` ms) | [`ab-64k-bs16.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/raw/ab-64k-bs16.json); two switches together, A/B N=2, fixed MTP 3 |
| Shape-tuned fused-MoE table (8K prefill, C=4, 1P1D) | `16,716` -> `20,781` tok/s | `+24.32%` (TTFT `-15.15%`) | [`measurements.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/measurements.json); stage pair N=1 (`sammysun0711/aiter@d725746`) |
| Shape-tuned fused-MoE table (8K/1K decode, C=128, 1P1D) | `2,209` -> `2,487` tok/s | `+12.56%` | [`measurements.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/measurements.json); stage pair N=1, FP8 KV + INT8 Quick Reduce active |
| Two-node RCCL AllReduce (16 GPUs, 1 GiB–16 GiB, `-c 0`) | Host ROCm `6.4.4` / RCCL `2.22.3` vs Moby ROCm `7.2.0` / RCCL `2.27.7` | Host `354.57` GB/s avg (`361.31` at 16 GiB); Moby `359.24` GB/s avg (`364.28` at 16 GiB) | [`evidence/rccl/runs.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/rccl/runs.json); separate `-c 1` check: `345.307` GB/s PASS, no-IB socket fallback `11.3114` GB/s |

Limits: Every throughput percentage compares MI300X with MI300X; gains measured on different stacks do not multiply. Accuracy with FP8 KV enabled, long-term stability, and GPU execution of the repackaged serving and RCCL Dockerfiles are not measured in this chapter.

### Result 4: Native host-driver upgrade AllReduce regression

On one Azure `Standard_ND96isr_MI300X_v5` VM in `westus` (Ubuntu 24.04, kernel `6.8.0-1067-azure`, Open MPI `4.1.7rc1`, 8 VF GPUs `SPX / NPS1`, `rccl-tests` commit `1284e5da11f7904e8a6efd902b9de52253785bd0`), [`MI300X-ROCm-Host-Driver-AllReduce-Regression/README.md`](MI300X-ROCm-Host-Driver-AllReduce-Regression/README.md) compares 1 GiB out-of-place AllReduce `busbw` across four VM/container driver combinations (all `#wrong = 0`):

| Configuration | VM userspace | Container userspace | Test location | Loaded AMDGPU driver | 1 GiB `busbw` (GB/s) |
|---|---|---|---|---|---:|
| 1 (Native baseline) | ROCm `6.4.4` / RCCL `2.22.3` | None | Native VM OS | `6.12.12` (VM) | `314.60` (1 proc) / `314.81` (8 MPI) |
| 2 (Container control) | ROCm `6.4.4` / RCCL `2.22.3` | ROCm `7.2.4` / RCCL `2.27.7` | Container | `6.12.12` (shared VM) | `321.67` (median of 3 runs) |
| 3 (Native upgraded) | ROCm `7.2.4` / RCCL `2.27.7` | None | Native VM OS (rebooted) | `6.16.13` (VM) | `41.78` (`-86.72%`) / `41.74` (`-86.74%`) |
| 4 (Driver isolation) | ROCm `7.2.4` / RCCL `2.27.7` | ROCm `6.4.4` / RCCL `2.22.3` | Container | `6.16.13` (shared VM) | `37.44` (1 diagnostic run) |

Correlated kernel boot symptoms appeared only after activating AMDGPU `6.16.13` (`0/0/0` in old boot vs `4 / 4 / 8` occurrences in new boot per [`kernel-symptom-counts.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/kernel-symptom-counts.json)):

```text
psp gfx command INVOKE_CMD(0x3) failed and response status is (0xFFFF000F)
index 8 is out of range for type 'xgmi_connected_port_num [8]'
psp_xgmi_get_topology_info
amdgpu_xgmi_add_device
```

Limits: All four combinations sit inside AMD's published compatibility matrix; physical-host GIM/firmware versions were not captured, the exact kernel-code root cause is open, and driver-only rollback (A/B/A restoration) remains untested.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Step 1: the 15 hub offline tests | Local PC (Windows, Python 3.13), no GPU or network | under 1 second (0.26 s) | no Azure charge |
| Step 2: the chapter offline suites (110 and 17 unit tests plus 6 checks) | Local PC (Windows, Python 3.13), no GPU or network | under 20 seconds (15.7 s) | no Azure charge |
| Result 1: VM setup, the four model launches, the custom dialogue scripts and the Qwen 2.5 VL 7B latency run | 1 × `Standard_ND96isr_MI300X_v5` (8 × MI300X), Spot priority, `westus` | not recorded | 62.853 USD per hour (West US) |
| Result 1: DeepSeek R1 671B, 3 EvalScope `longalpaca` runs | same VM | 2,815.5 s (46.9 minutes) | 49.16 USD |
| Result 1: Qwen3-235B-A22B, 1 EvalScope `random` run and 1 thinking-mode request | same VM | 187.1 s (36.7 s + 150.4 s) | 3.27 USD |
| Result 1: Qwen 2.5 72B, build of the `vllm:rocm6.3.1_v1` image | same VM | 823.5 s (13.7 minutes) | 14.38 USD |
| Result 1: Qwen 2.5 72B, 3 EvalScope `longalpaca` runs | same VM | 5,577.7 s (93.0 minutes) | 97.38 USD |
| Result 2: MI300X vs H200 comparison | no run in this folder; published data | not recorded | no Azure charge |
| Result 3: CK FP8 GEMM + unified verify A/B, 64K/1K decode at batch 16 | 1 × Azure ND MI300X v5 VM (8 × MI300X); region not recorded | not recorded | 48.00 USD per hour (East US 2) |
| Result 3: tuned fused-MoE stage pair, 1P1D, before and after (decode C=16 to C=128, prefill 8K to 256K at C=4) | 2 × Azure ND MI300X v5 VM; region not recorded | 1,468.7 s (24.5 minutes) of logged benchmark time | 39.17 USD for the two VMs (East US 2) |
| Result 3: two-node RCCL AllReduce, host and Moby container | 2 × `Standard_ND96isr_MI300X_v5`; region not recorded | not recorded | 96.00 USD per hour for the two VMs (East US 2) |
| Result 4: Configuration 2 container control and the ROCm 6.4.4 image on driver 6.12.12, 6 runs | 1 × `Standard_ND96isr_MI300X_v5`, `westus` | 196 s (11:08:15 to 11:11:31) | 3.42 USD |
| Result 4: Configuration 1 native baseline, 6 runs | same VM | 239 s (14:05:00 to 14:08:59) | 4.17 USD |
| Result 4: driver and ROCm upgrade, reboot and preparation of the upgraded runs | same VM | 1,968 s (32.8 minutes, 14:08:59 to 14:41:47) | 34.36 USD |
| Result 4: Configuration 3 native upgraded, 6 runs | same VM | 299 s (14:41:47 to 14:46:46) | 5.22 USD |
| Result 4: Configuration 4 driver isolation and the ROCm 7.2.4 image on driver 6.16.13, 2 runs | same VM | 62 s (14:47:35 to 14:48:37) | 1.08 USD |

Where these come from: Step 1 and Step 2 were run on 9 December 2026 with Python 3.13.17 on Windows; the times are the wall time of the commands listed in [Steps](#steps). Result 1 times are the `Time taken for tests (s)` lines of the 7 EvalScope summaries, the `TIME_TOTAL` line of the thinking-mode request and the `Building 823.5s` line in [`docs/GUIDE.md`](docs/GUIDE.md); GUIDE.md gives the DeepSeek R1 launch as approximately 5 minutes without a log, so the launch is not priced. The Result 3 stage-pair time is the sum of the `Benchmark duration (s)` lines in the 9 raw logs that [`evidence/runs.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/runs.json) lists for the two stages (757.9 s before, 710.8 s after); the chapter names the VM series but no region, and `Standard_ND96isr_MI300X_v5` has no East US list price, so the East US 2 price is used. The A/B and RCCL logs record throughput and bandwidth, not run time. Result 4 times are the `start_time` and `end_time` fields of the 20 run files listed in [`data/evidence-manifest.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/evidence-manifest.json), all dated 2026-10-12 (time zone not recorded); the 2 hours 53 minutes between the container-control runs and the native baseline are not described in the chapter and are not priced. Prices are Linux pay-as-you-go list prices from the Azure Retail Prices API, read on 8 December 2026: `Standard_ND96isr_MI300X_v5` costs 62.853 USD per hour in West US and 48.00 USD per hour in East US 2. The ~$27/hr in Result 2 is Chapter 1's 2026 pricing context, not a price from this API. The GUIDE.md VM was created with `--priority Spot --max-price -1`, which is never charged more than the pay-as-you-go price; no Spot price is recorded, so the Result 1 costs are an upper bound. The figures do not include storage (OS disk, NVMe data, snapshot), network, image and model downloads, or VM time between the recorded runs.

## Steps

Start by pulling this topic folder and running the offline test suites on CPU before provisioning any Azure MI300X GPU VM.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Local PC | Sparse-checkout this topic folder and run the 15 hub offline tests | `git clone --filter=blob:none --sparse ...`, `python -m unittest discover -s tests -v` | under 10 seconds |
| 2 | Local PC | Run Chapter 2 and Chapter 3 offline evidence and unit-test suites | `python tools/build_evidence.py --check`, `python tools/verify_case.py --check` | under 20 seconds |
| 3 | Azure ND MI300X v5 VM | Prepare NVMe RAID0, Docker, ROCm and deploy DeepSeek R1 671B / Qwen3-235B-A22B / Qwen 2.5 | `az vm create ...`, `docker run ...` (see [`docs/GUIDE.md`](docs/GUIDE.md)) | ~5 minutes for DeepSeek R1 launch; VM setup not recorded |
| 4 | 1 or 2 Azure ND MI300X v5 VMs | Build pinned MiMo-V2.5-Pro stack, render launch profiles, or run two-node RCCL | `python3 tools/render_launch.py ...`, `bash docker/run-role.sh ...` | not recorded |
| 5 | Disposable Azure ND MI300X v5 VM | Run Configuration 2 container control or reproduce the native AMDGPU `6.12.12` -> `6.16.13` upgrade | `sudo -E bash scripts/run_container.sh ...`, `sudo -E bash scripts/run_native.sh before ...` | not recorded (GPU init took several minutes after reboot) |

Prerequisites:

- **Offline checks (Steps 1–2):** Python 3.10+ (standard library only for the hub tests and Chapter 3; Chapter 2 CI runs on Linux and Windows with Python 3.10/3.12, skipping 5 bash checks on Windows) and Git. No Azure login, secrets, or GPU required.
- **Model deployment and optimization (Steps 3–4):** One `Standard_ND96isr_MI300X_v5` VM for single-node serving (two VMs with 8 active InfiniBand ports for 1P1D or two-node RCCL), Azure CLI, Docker with BuildKit, and access to Hugging Face model weights (`HUGGING_FACE_HUB_TOKEN` when gated).
- **Host-driver regression case (Step 5):** A disposable Ubuntu 24.04 `Standard_ND96isr_MI300X_v5` VM starting on AMDGPU `6.12.12` / ROCm `6.4.4` / RCCL `2.22.3`, an Azure OS-disk snapshot (`Succeeded`) before installing AMDGPU `6.16.13`, and verified SSH recovery access.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Azure-AMD-MI300X-Guide Deep-Learning/Large-MoE-Precision-and-Deployment-Guide
cd Deep-Learning/Azure-AMD-MI300X-Guide
python -m unittest discover -s tests -v
```

Expected output (verified with Python 3.13 on Windows, no GPU or network):

```text
Ran 15 tests in 0.05s

OK
```

### 2. Run the chapter offline verification suites

```bash
cd LLM-Inference-Optimization-on-Azure-GPU-VMs
python -m unittest discover -s tests -v
python tools/build_evidence.py --check
python tools/build_readme.py --check
python tools/draw_diagrams.py --check
python tools/check_repo.py
python tools/render_launch.py --list

cd ../MI300X-ROCm-Host-Driver-AllReduce-Regression
python tools/verify_case.py --check
python -m unittest discover -s tests -v
```

Expected key summary lines:

```text
Ran 110 tests ... OK (skipped=5 on Windows)
PASS evidence/measurements.json is current
PASS 49 generated blocks are current across 12 README and docs pages
PASS 6 images match images/SOURCES.json
PASS README and docs/ structure, execution paths, links, bilingual numbers and public-content guards
PASS: 12 native runs / 264 phase measurements / 44 comparison rows / bilingual tables
Ran 17 tests ... OK
```

### 3. Deploy and benchmark open models on ND MI300X v5

Follow [`docs/GUIDE.md`](docs/GUIDE.md) for the complete NVMe RAID0 (`/dev/md128` -> `/mnt/resource_nvme`), Docker `data-root`, and multi-model commands. Core VM creation and SGLang DeepSeek R1 671B launch commands copied from [`docs/GUIDE.md`](docs/GUIDE.md):

```bash
az vm create --name <VMNAME> --resource-group <RESOURCE_GROUP_NAME> --location <REGION> \
  --image microsoft-dsvm:ubuntu-hpc:2204-rocm:22.04.2025030701 \
  --size Standard_ND96isr_MI300X_v5 --security-type Standard \
  --priority Spot --max-price -1 --eviction-policy Deallocate \
  --os-disk-size-gb 256 --os-disk-delete-option Delete \
  --admin-username azureadmin --authentication-type password --admin-password <YOUR_PASSWORD>

docker pull rocm/sgl-dev:upstream_20250312_v1
docker run \
  --device=/dev/kfd --device=/dev/dri --security-opt seccomp=unconfined \
  --cap-add=SYS_PTRACE --group-add video --privileged \
  --shm-size 128g --ipc=host -p 30000:30000 \
  -v /mnt/resource_nvme:/mnt/resource_nvme -e HF_HOME=/mnt/resource_nvme/hf_cache \
  -e HSA_NO_SCRATCH_RECLAIM=1 -e GPU_FORCE_BLIT_COPY_SIZE=64 -e DEBUG_HIP_BLOCK_SYN=1024 \
  rocm/sgl-dev:upstream_20250312_v1 \
  python3 -m sglang.launch_server --model deepseek-ai/DeepSeek-R1 --tp 8 --trust-remote-code --chunked-prefill-size 131072 --host 0.0.0.0
```

Expected readiness output (about 5 minutes to load weights, followed by `curl http://localhost:30000/get_model_info`):

```text
The server is fired up and ready to roll!
{"model_path":"deepseek-ai/DeepSeek-R1","tokenizer_path":"deepseek-ai/DeepSeek-R1","is_generation":true}
```

### 4. Follow the optimization or host-driver regression chapters

For MiMo-V2.5-Pro serving profiles and optional two-node RCCL checks, follow [`LLM-Inference-Optimization-on-Azure-GPU-VMs/README.md`](LLM-Inference-Optimization-on-Azure-GPU-VMs/README.md). For the native host-driver regression investigation (run Configuration 2 container control before any VM driver upgrade), follow [`MI300X-ROCm-Host-Driver-AllReduce-Regression/README.md`](MI300X-ROCm-Host-Driver-AllReduce-Regression/README.md):

```bash
# Chapter 2: render single-VM serving script (run inside LLM-Inference-Optimization-on-Azure-GPU-VMs/)
mkdir -p run
python3 tools/render_launch.py --profile rocm-mi300x-single --role server > run/server.sh
bash docker/run-role.sh server run/server.sh

# Chapter 3: run Configuration 2 container control first, then native baseline (inside MI300X-ROCm-Host-Driver-AllReduce-Regression/)
sudo -E bash scripts/run_container.sh "$PWD/local-runs/container-control"
sudo -E bash scripts/run_native.sh before "$PWD/local-runs/native-ab"
```

Expected success markers recorded in the chapters: `READY` plus valid `/server_info` for Chapter 2 serving; `CONFIGURATION_2_CONTAINER_TEST_PASS_VM_DRIVER_UNCHANGED` and `NATIVE_PHASE_BENCHMARK_PASS` for Chapter 3.

### If a step stops

| You see | Do |
|---|---|
| `Cannot connect to the Docker daemon` | Run `systemctl enable --now docker` on the VM host. |
| `docker: unknown server OS:` | You ran `docker` inside a container; run `exit` back to the host first. |
| `rocm-smi: command not found` | Complete ROCm 6.3 installation on the VM and reboot. |
| `ModuleNotFoundError: qwen2_5_vl` | Install `pip install -U 'vllm[rocm]' flash-attn-rocm`. |
| `401/404` model download failure | Export `HUGGING_FACE_HUB_TOKEN` and verify the Hugging Face model repository spelling. |
| `RuntimeError: ... backend not supported` (flash-attn) | Run `pip install --force-reinstall flash-attn-rocm==2.5.6 xformers`, or temporarily `export VLLM_ATTEN_BACKEND=torch`. |
| GPU OOM during benchmark | Lower `--batch-size` or reduce `--gpu-memory-utilization`. |
| `--enable-torch-compile` fails on SGLang MI300X | Remove `--enable-torch-compile`; it was not supported in the recorded April 2025 MI300X SGLang image. |
| Chapter 2 container exits before `READY` or RCCL `check` shows ~11.31 GB/s Socket fallback | Inspect container logs instead of waiting indefinitely; for RCCL, confirm `ibv_devinfo -l`, valid GID from `show_gids`, and IB device mapping. |
| Chapter 3 OS-disk snapshot fails, or AllReduce drops to ~42 GB/s with `psp_xgmi_get_topology_info` / `INVOKE_CMD(0x3) failed` | Do not install the new driver if the snapshot fails; if low bandwidth occurs, capture `/sys/module/amdgpu/version`, `ldd` / `librccl.so.1`, `journalctl -k -b`, and a separate `NCCL_DEBUG=INFO` run before changing versions, and do not deallocate a Spot GPU VM merely to reboot it. |
