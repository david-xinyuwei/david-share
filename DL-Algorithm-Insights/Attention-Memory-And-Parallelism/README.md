# Attention, KV-Cache Layout, and Parallelism: 5D Layout, CSA/HCA, Gated DeltaNet, and TP/DP/EP

[![Topic](https://img.shields.io/badge/topic-Attention%20%C2%B7%20KV%20Cache%20%C2%B7%20Parallelism-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20H100%20NVL%2095%20GB%20%C2%B7%20SGLang%20ROCm-0078D4)](#results)
[![Date](https://img.shields.io/badge/work%20dates-2026--03%20to%202026--08-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Large-model inference teams often collapse numeric precision, memory paging, physical in-page layout, Attention compute kernels, sequence compression, linear-attention replacements, and Tensor/Data/Expert Parallelism (TP/DP/EP) into one undifferentiated stack. Mixing those boundaries causes silent layout corruption, invalid startup shapes, or wrong architecture trade-offs at long context. This topic folder brings together the complete five-source architecture guide and three companion chapter folders (merged on 7 December 2026 from standalone projects: [`KV-Cache-5D-Layout/`](KV-Cache-5D-Layout/), [`Long-Context-Efficient-Attention/`](Long-Context-Efficient-Attention/), and [`Gated-DeltaNet-Linear-Attention/`](Gated-DeltaNet-Linear-Attention/)) to answer four questions:

1. How do KV-cache precision, PagedAttention, physical layout, FlashAttention, layout DSLs, and TP/DP/EP parallelism compose without conflicting on a 32-GPU topology?
2. What does SGLang's `SHUFFLE 5D` KV-cache layout physically rearrange, and why does a Target worker use 5D while a speculative Draft worker stays on NHD?
3. How much KV cache and forward latency do DeepSeek-V4's Compressed Sparse Attention (CSA) and Heavily Compressed Attention (HCA) save at long context on an H100 GPU?
4. At what sequence length does Gated DeltaNet's $O(n)$ linear attention beat FlashAttention on an H100 GPU, and where does it hit memory or kernel limits?

The answers are under [Results](#results). The full five-source mechanism guide (all 6 overview figures, 49 source-detail figures, tables, and derivations) lives in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); each standalone chapter remains intact in [`KV-Cache-5D-Layout/`](KV-Cache-5D-Layout/), [`Long-Context-Efficient-Attention/`](Long-Context-Efficient-Attention/), and [`Gated-DeltaNet-Linear-Attention/`](Gated-DeltaNet-Linear-Attention/). To run the offline checks or reproduce the chapter scripts, follow [Steps](#steps) and [`docs/TESTING.md`](docs/TESTING.md).

<img src="images/m02_fig1_five_axes.png" width="900" alt="Five orthogonal axes of Attention optimization: 1. Precision (FP8 / BF16), 2. Paging (PagedAttention), 3. In-Page Layout (NHD vs SHUFFLE 5D), 4. Compute Kernel (FlashAttention / AITER / FlyDSL), and 5. Parallelism (TP / DP / EP). Precision, paging, layout, kernel, and parallelism compose independently.">

What the figure shows: the five orthogonal design axes separated in [`docs/EXPLANATION.md`](docs/EXPLANATION.md). Precision sets bytes per value, PagedAttention manages logical-to-physical page tables, in-page layout orders bytes inside each page, compute kernels read that contract, and TP/DP/EP partition work, requests, and experts across GPUs. It is an original explanatory diagram by the author.

Four things to know before you start: the original work spans March to August 2026 (Gated DeltaNet H100 measurements on 1 March 2026, CSA/HCA H100 measurements in May 2026, `KV-Cache-5D-Layout` first committed on 14 August 2026, and the five-source guide first committed on 28 August 2026) and the three chapter folders were merged here on 7 December 2026 with their original files unchanged; [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and [`KV-Cache-5D-Layout/`](KV-Cache-5D-Layout/) report deterministic arithmetic and public source inspection (SGLang commit `878fff156`, MiMo-V2.5-Pro `config.json`, SGLang PR `#23808`) rather than new end-to-end benchmarks; the CSA/HCA and Gated DeltaNet H100 scripts use random tensors to measure scaling and kernel latency, not model accuracy; and the raw benchmark JSON files inside the two GPU benchmark chapters are stored via Git LFS (pointers in a lightweight checkout, while full tables are recorded in each chapter's README).

## Results

Four results, in the order of the work:

1. [Five orthogonal axes, MiMo-V2.5-Pro padding math, and TP8 DP4 EP32](#result-1-five-orthogonal-axes-mimo-v25-pro-padding-math-and-tp8-dp4-ep32): FP8 halves an illustrative 32-layer 128K KV cache from 16 GiB to 8 GiB; removing V zero-padding on MiMo-V2.5-Pro `K=192 / V=128` cuts combined K+V width by 16.67%; TP8 produces 3,392 fused-QKV rows per rank and `[216, 48]` FP8 scales versus `[212, 48]` when flattened, so 32 GPUs scale as 4 TP8 Attention groups plus 1 EP32 pool of 384 experts (12 experts per rank).
2. [SGLang SHUFFLE 5D layout and Target versus Draft contract](#result-2-sglang-shuffle-5d-layout-and-target-versus-draft-contract): `X = 16 / bytes per element` gives 16 for FP8 and 8 for BF16; for `page_size=64` and `head_dim=192` in FP8, K is `[B, H, 12, 64, 16]` and V is `[B, H, 4, 192, 16]`, preserving element count while changing address order so an NHD Draft reading 5D addresses silently mixes token 1 into token 0.
3. [DeepSeek-V4 CSA and HCA benchmark on Azure H100](#result-3-deepseek-v4-csa-and-hca-benchmark-on-azure-h100): at 128K tokens on an H100 NVL 95 GB GPU, standalone PyTorch CSA (`m=4`, `top-k=64`) ran in 0.93 ms versus 73.4 ms for standard MHA (78.9× faster, 64× smaller KV cache) and HCA (`m'=64`) ran in 2.67 ms (27.5× faster, 1024× smaller KV cache), with CSA crossing over MHA near 8K tokens and HCA between 1K and 4K tokens; whole-model paper figures report ~93% (V4-Flash) and ~90% (V4-Pro) KV-cache savings over V3.2.
4. [Gated DeltaNet versus FlashAttention kernel benchmark on Azure H100](#result-4-gated-deltanet-versus-flashattention-kernel-benchmark-on-azure-h100): on an H100 NVL 95 GB GPU (`heads=16`, `head_dim=128`, BF16), GDN Chunk crossed FlashAttention between 8K and 16K tokens, reaching 3.357 ms versus 7.133 ms at 16,384 (2.1x faster) and 6.786 ms versus 35.656 ms at 32,768 (5.3x faster) at 4x peak forward memory (2,115.0 MB versus 514.0 MB), while `fla 0.4.1` failed with `Triton Error` at 65,536 tokens and above.

Where they come from: Result 1 comes from the five-source guide first committed on 28 August 2026 in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (tracing SGLang commit `878fff156`, MiMo-V2.5-Pro `config.json`, and SGLang PR `#23808`). Result 2 comes from [`KV-Cache-5D-Layout/README.md`](KV-Cache-5D-Layout/README.md) (first committed on 14 August 2026) and [`KV-Cache-5D-Layout/scripts/make_figures.py`](KV-Cache-5D-Layout/scripts/make_figures.py). Result 3 comes from the May 2026 Azure Korea Central `Standard_NC40ads_H100_v5` run recorded in [`Long-Context-Efficient-Attention/README.md`](Long-Context-Efficient-Attention/README.md) and [`Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py`](Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py). Result 4 comes from the 1 March 2026 Azure `Standard_NC40ads_H100_v5` run recorded in [`Gated-DeltaNet-Linear-Attention/README.md`](Gated-DeltaNet-Linear-Attention/README.md) and [`Gated-DeltaNet-Linear-Attention/scripts/gdn_kernel_benchmark.py`](Gated-DeltaNet-Linear-Attention/scripts/gdn_kernel_benchmark.py). Offline verification details are in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Five orthogonal axes, MiMo-V2.5-Pro padding math, and TP8 DP4 EP32

<img src="images/m02_fig5_tp8_dp4_ep32.png" width="900" alt="Overlapping TP8, DP4, and EP32 communication groups across 32 GPUs: four DP groups (DP0 to DP3) each run Attention TP8 on 8 GPUs, while all 32 GPUs form one EP32 domain holding 384 routed experts at 12 experts per rank.">

Overlapping communication groups on 32 GPUs from [`docs/EXPLANATION.md`](docs/EXPLANATION.md): four DP groups each keep a complete TP8 Attention path (16 Q heads, 1 K head, and 1 V head per rank), while one EP32 domain holds all 384 routed experts (12 experts per rank).

| Axis and worked derivation (`docs/EXPLANATION.md`) | Key inputs | Derived value or contract | Scope and limit |
|---|---|---|---|
| KV-cache precision (Source #1) | 32 layers, 128K tokens, 8 KV heads, `head_dim=128` | BF16: 16 GiB; FP8: 8 GiB | Illustrative arithmetic; FP8 halves bytes, 5D layout does not |
| PagedAttention + FlashAttention (Source #4) | AITER `pa_decode_gluon` vs FlashInfer | Page-table addressing fuses with tiled online Softmax inside one kernel | AITER (ROCm) and FlashInfer (NVIDIA) are operator libraries, not separate Attention algorithms |
| TP vs EP communication teaching model (Source #5) | Ring AllReduce `2A(P-1)/P`; 5-assumption layer model `EP/TP = k/2` | Per-rank AllReduce: 1.75 A (P=8), 1.875 A (P=16); crossover at `k = 2` | Teaching model only; real cost depends on overlap, FP8 dispatch, and hot ranks |
| Asymmetric K/V padding (Source #13, MiMo-V2.5-Pro) | `K = 192`, `V = 128` padded to `192 / 192` | V padded is 1.5× native (33.33% of 192); K+V 384 vs 320 saves 16.67% width | Deterministic shape arithmetic; not an end-to-end speedup claim; no CuTe DSL measurement claimed |
| MiMo-V2.5-Pro `TP8 / DP4 / EP32` (Source #14) | 70 layers (10 Global + 60 SWA), 128 Q / 8 KV, 384 experts, top-8 | TP8 fused-QKV = 3,392 rows/rank; FP8 scale `[216, 48]` vs flattened `[212, 48]`; EP32 = 12 experts/rank | Scoped to public FP8 fused-QKV checkpoint and SGLang PR `#23808`; direct `--tp 16` fails startup |

### Result 2: SGLang SHUFFLE 5D layout and Target versus Draft contract

<img src="KV-Cache-5D-Layout/images/fig2-nhd-vs-5d.png" width="900" alt="Minimal 16-element comparison of NHD and 5D memory addresses for 4 tokens, head_dim 4, and vector width X=2: NHD writes t0d0 t0d1 t0d2 t0d3 consecutively, whereas 5D writes d0 and d1 for all four tokens at addresses 0 to 7 and d2 and d3 at addresses 8 to 15.">

Minimal address layout (`T=4`, `D=4`, `X=2`, 16 elements) from [`KV-Cache-5D-Layout/README.md`](KV-Cache-5D-Layout/README.md). In SGLang commit `878fff156` (`SGLANG_AITER_KV_CACHE_LAYOUT=vectorized_5d`), `X = 16 / bytes per element` equals 16 for FP8 and 8 for BF16/FP16. For `page_size=64` and `head_dim=192` in FP8, K uses `[B, H, 12, 64, 16]` (`192 / 16 = 12`) and V uses `[B, H, 4, 192, 16]` (`64 / 16 = 4`). Reading a 5D buffer as NHD raises no error and silently corrupts Attention:

```text
5D addresses 0..3:        t0d0  t0d1  t1d0  t1d1
NHD reader expects 0..3:  t0d0  t0d1  t0d2  t0d3
```

Because Multi-layer EAGLE Draft Extend expects NHD, SGLang keeps the Target worker on AITER `SHUFFLE 5D` and overrides the speculative Draft worker to NHD. Scoped to SGLang commit `878fff156` on ROCm/AITER; not a cross-framework standard.

### Result 3: DeepSeek-V4 CSA and HCA benchmark on Azure H100

<img src="Long-Context-Efficient-Attention/images/benchmark_forward_time.png" width="900" alt="Forward pass latency in milliseconds across sequence lengths from 1K to 128K on an Azure H100 NVL GPU: standard MHA rises from 0.12 ms to 73.4 ms, while CSA stays between 0.28 ms and 0.93 ms and HCA stays between 0.18 ms and 2.67 ms.">

Standalone PyTorch benchmark from May 2026 on Azure `Standard_NC40ads_H100_v5` (1× NVIDIA H100 NVL 95 GB, Korea Central, PyTorch 2.7, BF16, `dim=512`, `heads=8`, CSA `m=4`, `top-k=64`, HCA `m'=64`, warmup 3 + median of 10 runs, baseline `F.scaled_dot_product_attention` using FlashAttention 2; full chapter in [`Long-Context-Efficient-Attention/README.md`](Long-Context-Efficient-Attention/README.md)):

| Sequence length | Standard MHA KV | CSA KV (`m=4`, `k=64`) | HCA KV (`m'=64`) | Standard MHA time | CSA time | HCA time | CSA speedup | HCA speedup |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1K | 2.1 MB | 0.03 MB | 0.00 MB | 0.12 ms | 0.28 ms | 0.18 ms | 0.4× | 0.7× |
| 4K | 8.4 MB | 0.13 MB | 0.01 MB | 0.22 ms | 0.28 ms | 0.18 ms | 0.8× | 1.2× |
| 16K | 33.6 MB | 0.52 MB | 0.03 MB | 1.37 ms | 0.28 ms | 0.20 ms | 4.9× | 6.9× |
| 32K | 67.1 MB | 1.05 MB | 0.07 MB | 4.61 ms | 0.36 ms | 0.34 ms | 12.8× | 13.6× |
| 64K | 134 MB | 2.10 MB | 0.13 MB | 18.5 ms | 0.58 ms | 0.87 ms | 32.0× | 21.3× |
| 128K | 268 MB | 4.19 MB | 0.26 MB | 73.4 ms | 0.93 ms | 2.67 ms | 78.9× | 27.5× |

Limits: the 64× standalone CSA KV reduction decomposes into 4× block compression (CSA-specific), 8× MQA head sharing, and 2× merged K+V storage; random weights validate scaling only and omit DeepSeek-V4's sliding-window branch and overlapped compressor. At 1M tokens, theoretical KV entries drop from 1,000,000 (MHA) to 250,000 (CSA, `m=4`) and 15,625 (HCA, `m'=64`). Whole-model DeepSeek-V4 Technical Report Figure 1 reports ~93% KV-cache savings and 10% FLOPs for V4-Flash (~90% KV savings, 27% FLOPs for V4-Pro) relative to V3.2; public `inference/model.py` defaults (`window_size=128`, `index_topk=512`, `compress_ratios=(0, 0, 4, 128, 4, 128, 4, 0)`) differ from the standalone probe parameters.

### Result 4: Gated DeltaNet versus FlashAttention kernel benchmark on Azure H100

Independent kernel benchmark from 1 March 2026 on Azure `Standard_NC40ads_H100_v5` (NVIDIA H100 NVL 95 GB, PyTorch `2.9.1+cu128`, `flash-attn 2.8.3`, `fla 0.4.1`, `triton 3.5.1`, `batch=1`, `heads=16`, `head_dim=128`, BF16, 5 warmup + 20 timed iterations; full chapter in [`Gated-DeltaNet-Linear-Attention/README.md`](Gated-DeltaNet-Linear-Attention/README.md)):

| Sequence length | FlashAttention latency (ms) | GDN Chunk latency (ms) | GDN FusedRecurrent latency (ms) | GDN Chunk / FA ratio | FlashAttention peak memory (MB) | GDN Chunk peak memory (MB) | GDN FusedRecurrent peak memory (MB) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,024 | 0.078 | 0.306 | 0.279 | 3.92x | 16.1 | 66.1 | 20.1 |
| 4,096 | 0.388 | 0.515 | 0.976 | 1.33x | 64.3 | 264.4 | 80.2 |
| 16,384 | 7.133 | 3.357 | 7.705 | 0.47x (2.1x faster) | 257.0 | 1,057.5 | 321.0 |
| 32,768 | 35.656 | 6.786 | 15.571 | 0.19x (5.3x faster) | 514.0 | 2,115.0 | 642.0 |
| 65,536 | 148.629 | Triton Error | Triton Error | — | 1,028.0 | — | — |
| 131,072 | 623.789 | Triton Error | Triton Error | — | 2,056.0 | — | — |

Limits: GDN Chunk trades roughly 4x higher forward-pass activation memory (storing chunk states) for constant $O(1)$ per-layer state during autoregressive serving, and `fla 0.4.1` Triton kernels failed at 65,536 tokens and above with `head_dim=128`. External benchmarks cited in the chapter remain attributed to their authors: the ICLR 2025 paper (1.3B parameters, 100B tokens) reports +3.5% average zero-shot accuracy over Mamba (+5.8% with SWA hybrid), and the Qwen3.5 blog reports 19.0x throughput at 256K versus Qwen3-Max with ~75% KV-cache reduction across its 48 GDN + 16 Attention hybrid layers.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine; measured on Windows with Python 3.13.17 | under 1 second: 0.19 to 0.21 seconds per run, 3 runs on 8 December 2026 | no Azure charge |
| Redraw the 5 diagrams in `KV-Cache-5D-Layout/` (step 2) | your machine | not recorded | no Azure charge |
| CSA + HCA standalone benchmark (step 3), May 2026 | Azure `Standard_NC40ads_H100_v5` (1 × NVIDIA H100 NVL 95 GB), Korea Central | not recorded | 9.423 USD per hour (Korea Central) |
| Gated DeltaNet vs FlashAttention kernel benchmark (step 4), 1 March 2026 | Azure `Standard_NC40ads_H100_v5` (1 × NVIDIA H100 NVL 95 GB); region not recorded | not recorded | 6.98 USD per hour (East US, because the region of the run is not recorded) |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` three times; unittest reported 0.050 to 0.059 seconds for the 20 tests, and the times in the table include starting Python. Neither benchmark chapter records how long its run took. [`Long-Context-Efficient-Attention/README.md`](Long-Context-Efficient-Attention/README.md) records the date, the VM size and the region, and its raw [`csa_benchmark_results.json`](Long-Context-Efficient-Attention/data/csa_benchmark_results.json) has no timestamp. [`Gated-DeltaNet-Linear-Attention/README.md`](Gated-DeltaNet-Linear-Attention/README.md) records the date and the VM size but not the region, and its [`benchmark_results.json`](Gated-DeltaNet-Linear-Attention/results/benchmark_results.json) holds one timestamp (`2026-03-01T11:49:28`), written when the results are saved, and no start time. That chapter also quotes about 3.37 USD per hour for East US without a date and estimates 8 hours of benchmarking; the 8 hours is an estimate, not a measured time. Prices are Linux pay-as-you-go list prices from the Azure Retail Prices API, read on 8 December 2026. They cover the VM only, not the OS disk, network, setup or idle time. Results 1 and 2 come from arithmetic and source reading, not from a run, so they have no row.

## Steps

Follow these steps to verify all offline checks locally and, optionally, rerun any chapter's figure or CUDA benchmark script.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git sparse-checkout`, `python -m unittest discover -s tests -v` | tests: under 1 second ([measured](docs/TESTING.md#offline-tests)); checkout: not recorded |
| 2 | your machine (optional) | redraw the 5 diagrams in `KV-Cache-5D-Layout/` | `python scripts/make_figures.py` | not recorded |
| 3 | CUDA GPU VM (optional) | rerun the CSA + HCA standalone benchmark and diagrams | `python3 -u scripts/standalone_csa_benchmark.py --output data/csa_benchmark_results.json` | not recorded |
| 4 | CUDA GPU VM (optional) | rerun the Gated DeltaNet vs FlashAttention kernel benchmark | `python3 scripts/gdn_kernel_benchmark.py --output results/benchmark_results.json` | not recorded |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, network, or third-party packages. Tested with Python 3.13 on Windows ([docs/TESTING.md](docs/TESTING.md#offline-tests)).
- **5D figure redraw (Step 2).** `matplotlib>=3.7` from [`KV-Cache-5D-Layout/requirements.txt`](KV-Cache-5D-Layout/requirements.txt).
- **CSA + HCA benchmark (Step 3).** A CUDA GPU (originally tested on Azure `Standard_NC40ads_H100_v5`, 1× NVIDIA H100 NVL 95 GB) with `torch==2.7.0` and `pillow>=10.4.0` from [`Long-Context-Efficient-Attention/requirements.txt`](Long-Context-Efficient-Attention/requirements.txt).
- **Gated DeltaNet benchmark (Step 4).** A CUDA GPU (originally tested on Azure `Standard_NC40ads_H100_v5`, 1× NVIDIA H100 NVL 95 GB) with `torch`, `flash-attn`, `fla`, and `triton` from [`Gated-DeltaNet-Linear-Attention/requirements.txt`](Gated-DeltaNet-Linear-Attention/requirements.txt) (originally PyTorch `2.9.1+cu128`, `flash-attn 2.8.3`, `fla 0.4.1`, `triton 3.5.1`).
- **Git LFS (optional).** Run `git lfs pull` if you need the raw JSON payloads of `Long-Context-Efficient-Attention/data/csa_benchmark_results.json` and `Gated-DeltaNet-Linear-Attention/results/benchmark_results.json` instead of reading the tables in each chapter README.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/Attention-Memory-And-Parallelism
cd DL-Algorithm-Insights/Attention-Memory-And-Parallelism

python -m unittest discover -s tests -v
```

The last command needs no GPU or external package and ends with:

```text
Ran 20 tests in <n>s

OK
```

### 2. Redraw the 5D KV-cache diagrams (optional)

```bash
cd KV-Cache-5D-Layout
pip install -r requirements.txt
python scripts/make_figures.py
```

The script writes 5 PNG files to `KV-Cache-5D-Layout/images/` and prints their sizes, ending with `done`.

### 3. Run the CSA + HCA standalone benchmark on a CUDA GPU (optional)

```bash
cd Long-Context-Efficient-Attention
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -u scripts/standalone_csa_benchmark.py --output data/csa_benchmark_results.json
python3 scripts/generate_csa_diagrams.py
```

The benchmark logs each sequence length (`1,024` through `131,072`), prints compression ratios and speedups versus Standard MHA, and ends with `Results saved to data/csa_benchmark_results.json`.

### 4. Run the Gated DeltaNet vs FlashAttention kernel benchmark on a CUDA GPU (optional)

```bash
cd Gated-DeltaNet-Linear-Attention
pip install -r requirements.txt
python3 scripts/gdn_kernel_benchmark.py --output results/benchmark_results.json
```

Pass `--output results/benchmark_results.json` explicitly because the script's built-in default path is `/root/gdn-benchmark/results/benchmark_results.json`. The script prints `BENCHMARK SUMMARY` and `MEMORY COMPARISON (Peak MB)` tables and saves the JSON output.

### If a step stops

| You see | Do |
|---|---|
| `RuntimeError: This benchmark requires a CUDA GPU. CPU execution is not supported` | run `Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py` on a CUDA GPU host rather than CPU |
| `OOM at seq_len=<seq_len>` in `standalone_csa_benchmark.py` | pass a shorter list via `--seq-lens 1024 4096 16384 32768` or run on a GPU with more memory; the recorded run of all six lengths, 1K to 128K, used an H100 NVL 95 GB ([Long-Context-Efficient-Attention/README.md](Long-Context-Efficient-Attention/README.md)) |
| `[SKIP] flash-attn not installed` or `[SKIP] fla library not installed or API changed` | install `flash-attn`, `fla`, and `triton` in the active CUDA Python environment before rerunning `gdn_kernel_benchmark.py` |
| `[ERROR] GDN kernel call failed:` or `Triton Error` at `seq_len` 65,536 or 131,072 | expected with `fla 0.4.1` and `head_dim=128`; limit `--seq-lens 1024 4096 16384 32768` or test a newer `fla` / `triton` release |
| `FileNotFoundError` saving `/root/gdn-benchmark/results/benchmark_results.json` | pass `--output results/benchmark_results.json` on the command line |
| `version https://git-lfs.github.com/spec/v1` inside the benchmark JSON files | run `git lfs pull` to download the LFS objects, or read the full measured tables in each chapter README |
