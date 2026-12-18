# Why an Azure MI300X Runs a Large Matrix Multiply at About Half Its Datasheet Peak: the 750 W Cap Sets the Clock

[![Hardware](https://img.shields.io/badge/hardware-Azure%20ND96isr%20MI300X%20v5%20%C2%B7%201%20GPU-0078D4)](#purpose)
[![Run](https://img.shields.io/badge/run-1%20%C2%B7%2017%20Dec%202026-0078D4)](#results)
[![Stack](https://img.shields.io/badge/stack-ROCm%207.2.4%20%C2%B7%20hipBLASLt%20dabb6df2b9-0078D4)](#steps)

Author: Xinyu Wei · [中文](README-CN.md) · part of [GPU Kernel Stack and Toolchain](../README.md)

Other channels: [WeChat Channels (视频号) 大魏聊科技](../../../README.md#video-explainers-in-chinese-视频号), Chinese video 「AMD GPU为何只跑到峰值算力的一半」 · [WeChat Official Account (公众号) article](https://mp.weixin.qq.com/s/3nukYZRam0YXiuLGjm6PLg), Chinese · [LinkedIn post](https://www.linkedin.com/feed/update/urn:li:share:7539342051327291392/)

## Purpose

A datasheet peak multiplies three numbers: the highest boost clock, the number of compute units and the operations each unit can do per clock. For an AMD Instinct MI300X that is 2,100 MHz × 304 × 2,048 = 1,307.4 TFLOPS of dense BF16. AMD's two blog posts on Max-Achievable FLOPs (MAF), [Part 1](https://rocm.blogs.amd.com/software-tools-optimization/Understanding_Peak_and_Max-Achievable_FLOPS/README.html) (14 February 2025) and [Part 2](https://rocm.blogs.amd.com/software-tools-optimization/measuring-max-achievable-flops-part2/README.html) (28 February 2025), explain that a GPU does not hold that clock under a heavy matrix multiply, and Part 2 publishes the `hipblaslt-bench` commands that measure what it does reach. This chapter runs AMD's commands on one Azure MI300X, reads the clock of each of its 8 accelerator dies (XCDs) and the socket power while the multiply runs, and splits the gap between the datasheet peak and the measured result.

The running example is AMD's BF16 command: `C = A × B` with M = 4,096, N = 4,864 and K = 32,896, which reaches 697.0 TFLOPS, 53.3% of 1,307.4. Five questions:

1. What do AMD's MAF commands reach on an Azure MI300X? See [Result 1](#result-1-amds-maf-commands-reach-about-half-the-datasheet-peak).
2. What clock does the GPU run at during the multiply, and how much of the gap does it explain? See [Result 2](#result-2-under-load-the-clock-is-about-1200-mhz-and-at-that-clock-the-multiply-uses-942).
3. What holds the clock down? See [Result 3](#result-3-the-750-w-power-cap-sets-the-clock).
4. Does the input data change the clock? See [Result 4](#result-4-all-zero-input-runs-at-1672-mhz-under-the-same-750-w).
5. Which kernel ran, and how does it cover the 304 compute units? See [Result 5](#result-5-hipblaslts-kernels-cut-the-output-into-exactly-304-tiles).

The answers are under [Results](#results) with links to the run's files; [Steps](#steps) check the files, rebuild `hipblaslt-bench` and repeat the run on an MI300X VM.

```mermaid
flowchart TB
  subgraph VM["Azure Standard_ND96isr_MI300X_v5 Spot VM, West US: GPU 0 of 8"]
    subgraph CT["container rocm/dev-ubuntu-24.04:7.2.4-complete"]
      B["hipblaslt-bench built from rocm-libraries tag rocm-7.2.4<br/>running AMD's MAF commands (Part 2, Appendix B)"]
      L["libhipblaslt.so.1 of the image<br/>picks one kernel for the shape"]
      B --> L
    end
    G["AMD Instinct MI300X VF<br/>8 XCDs, 304 compute units"]
    S["amd-smi on the host<br/>clock of each XCD, socket power, activity"]
    L -->|"GEMM kernel"| G
    B -.->|"HIPBLASLT_BENCH_FREQ=1: clock of each XCD every 50 ms"| G
    S -.->|"about every 0.13 s"| G
  end
```

What the diagram shows: the benchmark sends one matrix multiply to GPU 0 through the image's hipBLASLt library, and two readers watch the clocks: the benchmark itself during its timed loop, and `amd-smi` on the host around every step. It is an original diagram; the names come from the run files linked under Results.

Things to know before you start:

- **Where it ran.** One run on 17 December 2026 on an Azure `Standard_ND96isr_MI300X_v5` Spot VM in West US; only GPU 0 was used, which reports itself as `AMD Instinct MI300X VF`, gfx942, 304 compute units, 2,100 MHz maximum clock ([`env/rocminfo_gpu0.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/rocminfo_gpu0.txt)). Container `rocm/dev-ubuntu-24.04:7.2.4-complete`, checked against digest `sha256:92f309c51b52cef8762867848f1529dee821624f23cd5df38455e819538f762f` ([`env/image_digest.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/image_digest.txt)). Neither the hipBLASLt package nor the image ships `hipblaslt-bench`, so it was built from the [`rocm-7.2.4`](https://github.com/ROCm/rocm-libraries/tree/rocm-7.2.4) tag of `ROCm/rocm-libraries` (commit `dabb6df2b988f8eabed1e2fecefaaf4e818bc7ef`), host code only: it loads the image's own `libhipblaslt.so.1` and the image's GPU kernels ([`env/bench_ldd.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/bench_ldd.txt)). The run started the VM, copied the results back with a SHA-256 check and deallocated the VM ([`runs/runs.json`](runs/runs.json)).
- **What is AMD's and what is ours.** The benchmark commands, the operations-per-clock table and the clock reading belong to AMD's `hipblaslt-bench` (MIT license). The zero-input run of the BF16 shape, the per-XCD clock run, the `amd-smi` sampling, the split of the gap and the kernel read-out are ours. Nothing here states AMD's position.
- **What a number means.** TFLOPS is `2 × M × N × K` divided by the GPU time per call, the benchmark's `hipblaslt-Gflops` column divided by 1,000 ([`flops.hpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/include/flops.hpp) lines 37–40). The clock in Results 1, 2 and 4 is the benchmark's `lowest_median_freq`: during the timed loop it reads each XCD's clock every 50 ms, takes the median of each XCD and reports the lowest of the eight ([`efficiency_monitor.cpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/src/efficiency_monitor.cpp) lines 181–226 and 368–401). The peak at a clock is that clock × 304 × 2,048 operations (4,096 for FP8), the per-clock counts the benchmark uses for gfx942 ([`argument_model.cpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/src/argument_model.cpp) lines 30–44). Result 3 reads a different clock: the mean of the 8 XCD clocks that `amd-smi` samples from the host. Each precision ran 3 times; the tables quote the run with the median TFLOPS, and its clock is from the same run.
- **What changed in the run files.** The VM's host name is replaced by `mi300x-vm` in `progress.log` and `logs/host_env.log`; in `logs/host_env.log` the 8 GPU UUIDs are replaced by `<gpu-uuid-0>` to `<gpu-uuid-7>` and the ASIC serial by `<removed>`. Left out: the benchmark binary and the 4 runtime libraries bundled with it (Step 2 rebuilds them), and copies of AMD's blog pages and of the hipBLASLt source files (linked instead). `SHA256SUMS.txt` is the VM's own list, written before these changes; `published_files.sha256` covers the files as published. `local/` holds what ran on the local machine: the build script and its logs, and `maf_calc.py` with its output.
- **Not covered.** One GPU on one Spot VM. Each benchmark ran for 1.4 to 11.5 s, so long runs and temperature were not studied. The hipBLASLt build differs from AMD's (ROCm 7.2.4 and `dabb6df2b9` here, ROCm 6.2.2 and `db8e93b4fd6` in Part 2), and the difference in Result 1 was not separated. Why FP8 reaches only 83.6% at its measured clock was not measured. No other GPU was measured.

## Results

Five results:

1. [AMD's MAF commands reach about half the datasheet peak](#result-1-amds-maf-commands-reach-about-half-the-datasheet-peak): BF16 697.0, FP16 653.0 and FP8 1,270.5 TFLOPS, which is 53.3%, 49.9% and 48.6% of 1,307.4, 1,307.4 and 2,614.9; within 1.6% of the results AMD published for the same commands.
2. [Under load the clock is about 1,200 MHz, and at that clock the multiply uses 94.2%](#result-2-under-load-the-clock-is-about-1200-mhz-and-at-that-clock-the-multiply-uses-942): the lowest median XCD clock was 1,189 MHz for BF16, 1,114 for FP16 and 1,221 for FP8; at those clocks the peaks are 740.3, 693.6 and 1,520.4 TFLOPS, and the multiply reaches 94.2%, 94.2% and 83.6% of them. Of the 46.7% BF16 loses against the datasheet peak, the clock accounts for 43.4 points and everything else for 3.3.
3. [The 750 W power cap sets the clock](#result-3-the-750-w-power-cap-sets-the-clock): in all 24 sampled runs the median socket power under load was 741.5 to 750.0 W, against a cap of 750.0 W; in a 9.2 s BF16 run the 8 XCDs averaged 1,215.6 MHz at 750.0 W, while just before the load they ran at 1,993.6 MHz and 225 W.
4. [All-zero input runs at 1,672 MHz under the same 750 W](#result-4-all-zero-input-runs-at-1672-mhz-under-the-same-750-w): the same BF16 multiply on all-zero input reaches 988.3 TFLOPS, 41.8% more, at a 40.6% higher clock; FP8 at 4,096 × 4,096 × 4,096 goes from 1,186 to 1,691 MHz (+42.6%; AMD measured 1,188 to 1,792, +50.8%).
5. [hipBLASLt's kernels cut the output into exactly 304 tiles](#result-5-hipblaslts-kernels-cut-the-output-into-exactly-304-tiles): BF16 and FP16 run a `MT512x128x64` kernel (8 × 38 = 304 tiles of `C`), FP8 a `MT256x192x128` kernel (16 × 19 = 304), one tile for each compute unit.

What this means for MFU (model FLOPS utilization): Part 1 says "Traditionally MFU has been computed using Peak FLOPs in the denominator, but AMD recommends replacing this with MAF as this is a more achievable target." On this VM the datasheet denominator for BF16 is 1,307.4 TFLOPS and the measured MAF is 697.0 TFLOPS, so the same model scores almost twice as high against MAF.

<img src="images/peak-clock-power.png" width="900" alt="Two charts. Left: bars for BF16, FP16 and FP8 on one Azure MI300X. BF16: peak at 2,100 MHz 1,307.4 TFLOPS, peak at the measured clock of 1,189 MHz 740.3, measured 697.0, which is 53.3% of the datasheet peak and 94.2% at that clock. FP16: 1,307.4, 693.6 and 653.0 at 1,114 MHz, 49.9% and 94.2%. FP8: 2,614.9, 1,520.4 and 1,270.5 at 1,221 MHz, 48.6% and 83.6%. Right: mean clock of the 8 XCDs and socket power over about 9 seconds of the BF16 multiply. With real data the clock jumps near 2,000 MHz, then settles at about 1,215 MHz once power reaches the 750 W cap; with all-zero input it settles near 1,697 MHz at the same 750 W.">

Where they come from: every result comes from one run, [`runs/2026-12-17_maf_hipblaslt_bench/`](runs/2026-12-17_maf_hipblaslt_bench/): the VM script is [`src/run_vm.sh`](runs/2026-12-17_maf_hipblaslt_bench/src/run_vm.sh), the benchmark cases are in [`src/maf_bench.sh`](runs/2026-12-17_maf_hipblaslt_bench/src/maf_bench.sh), raw benchmark output is in [`logs/`](runs/2026-12-17_maf_hipblaslt_bench/logs/), `amd-smi` samples in [`smi/`](runs/2026-12-17_maf_hipblaslt_bench/smi/), exit codes in [`steps.tsv`](runs/2026-12-17_maf_hipblaslt_bench/steps.tsv), and the kernel read-out of Result 5 in [`kernel_info/`](runs/2026-12-17_maf_hipblaslt_bench/kernel_info/). [`runs/make_summary.py`](runs/make_summary.py) recomputes every number below from these files into [`runs/summary.json`](runs/summary.json).

### Result 1: AMD's MAF commands reach about half the datasheet peak

[`src/maf_bench.sh`](runs/2026-12-17_maf_hipblaslt_bench/src/maf_bench.sh) holds AMD's three Appendix B commands unchanged. The BF16 command and its result line ([`logs/bf16_3.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_3.log); the header and value lines are cut to the columns used here):

```text
$ HIPBLASLT_BENCH_FREQ=1 /work/bin/hipblaslt-bench -m 4096 -n 4864 -k 32896 --alpha 1 --beta 0 --transA N --transB N --initialization trig_float --iters 431 --cold_iters 87 --a_type bf16_r --b_type bf16_r --c_type bf16_r --d_type bf16_r --compute_type f32_r --function matmul --rotating 512 --use_gpu_timer
hipBLASLt git version: dabb6df2b9
Device ID 0 : AMD Instinct MI300X VF gfx942:sramecc+:xnack-
...,lowest_avg_freq,lowest_median_freq,avg_MCLK,median_MCLK,hipblaslt-Gflops,efficiency,hipblaslt-GB/s,us
...,1206,1189,940,900,697029,92.8325,311.682,1880.51
```

One call takes 1,880.51 µs and does `2 × 4,096 × 4,864 × 32,896` operations, 697,029 GFLOPS. All three precisions:

| Precision, M × N × K | TFLOPS, runs 1, 2, 3 | Median | Datasheet peak at 2,100 MHz | Median as share of that peak | AMD's result for the same command (Part 2) |
|---|---|---|---|---|---|
| BF16, 4,096 × 4,864 × 32,896 | 699.5, 695.7, 697.0 | 697.0 | 1,307.4 TFLOPS | 53.3% | 708 TFLOPS at 1,207 MHz |
| FP16, 4,096 × 4,864 × 32,896 | 651.0, 653.0, 653.5 | 653.0 | 1,307.4 TFLOPS | 49.9% | 654 TFLOPS at 1,115 MHz |
| FP8, 4,096 × 3,648 × 32,896 | 1,271.3, 1,270.5, 1,270.2 | 1,270.5 | 2,614.9 TFLOPS | 48.6% | 1,273 TFLOPS at 1,230 MHz |

The three runs of each precision differ by at most 0.5%. Against AMD's table, BF16 is 1.6% lower at a 1.5% lower clock, FP16 0.2% lower (clock 0.1% lower) and FP8 0.2% lower (clock 0.7% lower). AMD measured with ROCm 6.2.2 and hipBLASLt `db8e93b4fd6` on its own servers; what makes BF16 1.6% lower here was not separated.

### Result 2: Under load the clock is about 1,200 MHz, and at that clock the multiply uses 94.2%

The same three runs, with the clock each reported:

| Precision | Clock in MHz, runs 1, 2, 3 | Clock of the median run | Peak at that clock | Median as share of it | Lost to the clock | Lost elsewhere |
|---|---|---|---|---|---|---|
| BF16 | 1,193, 1,187, 1,189 | 1,189 MHz | 740.3 TFLOPS | 94.2% | 43.4 points | 3.3 points |
| FP16 | 1,111, 1,114, 1,116 | 1,114 MHz | 693.6 TFLOPS | 94.2% | 47.0 points | 3.1 points |
| FP8 | 1,222, 1,221, 1,219 | 1,221 MHz | 1,520.4 TFLOPS | 83.6% | 41.9 points | 9.6 points |

"Lost to the clock" is `1 − clock ÷ 2,100`; "lost elsewhere" is `(peak at the clock − measured) ÷ datasheet peak`, which covers the kernel, memory traffic and everything that is not the clock. For BF16: `1 − 1,189 ÷ 2,100 = 43.4%`, `(740.3 − 697.0) ÷ 1,307.4 = 3.3%`, and `53.3 + 43.4 + 3.3 = 100`. [`local/maf_calc.py`](runs/2026-12-17_maf_hipblaslt_bench/local/maf_calc.py) computes these peaks from the three median logs ([`local/maf_calc_local.log`](runs/2026-12-17_maf_hipblaslt_bench/local/maf_calc_local.log)). Footnote [2] of Part 2 does the same arithmetic on AMD's own run: 708 TFLOPS at 1,207 MHz against a peak of 751 at that clock, 94%. The footnote writes 4,096 operations per clock, but 751 is `1,207 × 304 × 2,048`, the count the benchmark itself uses for BF16.

The clock of each XCD, from one more BF16 run with `HIPBLASLT_BENCH_FREQ_ALL=1` ([`logs/bf16_xcd.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_xcd.log), 693.3 TFLOPS):

| XCD | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Median clock (MHz) | 1,242 | 1,198 | 1,258.5 | 1,202 | 1,251 | 1,209 | 1,247.5 | 1,185 |

XCD 7 is the slowest, 73.5 MHz below XCD 2. The benchmark reports the lowest of the eight medians as the clock of the GPU; that the slowest XCD bounds the whole multiply is our reading, since the 8 XCDs were not timed separately. The benchmark's own `efficiency` column for the BF16 run above is 92.8325, below 94.2%, because its denominator uses the lowest average clock (1,206 MHz) rather than the lowest median ([`argument_model.cpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/src/argument_model.cpp) lines 60–80).

### Result 3: The 750 W power cap sets the clock

On the host, `amd-smi metric -g 0 -c -p -u` sampled GPU 0 in a loop from 2 s before each benchmark to 2 s after it, about every 0.13 s ([`smi/`](runs/2026-12-17_maf_hipblaslt_bench/smi/)). The cap is in [`logs/host_env.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/host_env.log): `GPU[0] : Max Graphics Package Power (W): 750.0`. One BF16 run with 10 times the iterations lasted 9.2 s ([`smi/bf16_long.txt`](runs/2026-12-17_maf_hipblaslt_bench/smi/bf16_long.txt)):

| Moment of the 9.2 s BF16 run | Mean clock of the 8 XCDs | Socket power | GFX activity |
|---|---|---|---|
| Idle, before and after the benchmark (median) | — | 191.0 W | 2% or less |
| 0.46 s after start, before the multiply loads the GPU | 1,993.6 MHz | 225 W | 2% |
| Under load, 61 samples at 90% activity or more (median) | 1,215.6 MHz (range 1,211.5 to 1,245.0) | 750.0 W | 90% or more |

The clock reached almost 2,000 MHz while the GPU was nearly idle. From 0.85 s on, with activity at 90% or more, the median power was 750.0 W and the clock stayed near 1,215 MHz until the multiply ended. The other runs look the same: in all 24 sampled benchmark runs, the median power of the samples at 90% activity or more was between 741.5 and 750.0 W, and the highest single sample was 751 W. Part 1 describes the mechanism: "Modern GPUs have sophisticated power management algorithms which detect the power consumption of the device - raising the clock rate to the Boost clock when possible and lowering it in the dense compute phases." This run shows its outcome on this VM, power at the cap and the clock near 1,200 MHz; Result 4 changes only the input data to see the other side of the trade.

`amd-smi` averages the 8 XCDs (1,215.6 MHz), while the benchmark reports the slowest one (1,189 MHz in Result 2); both read the same clocks in different ways.

### Result 4: All-zero input runs at 1,672 MHz under the same 750 W

The BF16 command with `--initialization trig_float` replaced by `--initialization zero`, three times ([`logs/bf16_zero_1.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_zero_1.log) to `_3.log`):

| BF16 input | TFLOPS, runs 1, 2, 3 | Clock in MHz, runs 1, 2, 3 | Peak at the median run's clock | Median as share of it |
|---|---|---|---|---|
| `trig_float` (AMD's command) | 699.5, 695.7, 697.0 | 1,193, 1,187, 1,189 | 740.3 TFLOPS | 94.2% |
| all zero | 988.3, 987.4, 988.7 | 1,672, 1,671, 1,673 | 1,041.0 TFLOPS | 94.9% |

All-zero input is 41.8% faster at a 40.6% higher clock, while the share of the peak at the clock hardly moves. A 6.6 s all-zero run ([`smi/bf16_zero_long.txt`](runs/2026-12-17_maf_hipblaslt_bench/smi/bf16_zero_long.txt)) also sat at 750.0 W (median under load), with the 8 XCDs averaging 1,697.1 MHz. Part 2's footnote [1] reports the same effect for FP8 at 4,096 × 4,096 × 4,096; the same shape here:

| FP8, 4,096 × 4,096 × 4,096 | Clock with `trig_float` (MHz) | Clock with all zero (MHz) | Change |
|---|---|---|---|
| This run, 3 runs each | 1,185, 1,186, 1,187 (median 1,186) | 1,691, 1,691, 1,691 | +42.6% |
| AMD, footnote [1] | 1,188 | 1,792 | +50.8% |

At the same power, zeros allow a much higher clock. Part 1 lists this among the reasons a GEMM falls short of the peak: "Data initialization – zeros or constant values consume less power than numbers with variation in exponents and toggle rates." A benchmark that feeds zeros or constants therefore overstates what the same GPU does on real data.

### Result 5: hipBLASLt's kernels cut the output into exactly 304 tiles

[`kernel_info/src/run_kinfo.sh`](runs/2026-12-17_maf_hipblaslt_bench/kernel_info/src/run_kinfo.sh) ran the three Appendix B commands again with `--print_kernel_info` added. The BF16 kernel ([`kernel_info/logs_k/kinfo_bf16.log`](runs/2026-12-17_maf_hipblaslt_bench/kernel_info/logs_k/kinfo_bf16.log), name cut after the first fields):

```text
    --Solution index: 205243
    --kernel name:    Cijk_Ailk_Bljk_BBS_BH_UserArgs_MT512x128x64_MI16x16x1_SN_LDSB0_...
```

| Precision | Solution index | `MT` in the kernel name (M × N × K) | Tiles of `C` |
|---|---|---|---|
| BF16 | 205243 | 512 × 128 × 64 | 4,096 ÷ 512 = 8 by 4,864 ÷ 128 = 38: 304 |
| FP16 | 353009 | 512 × 128 × 64 | 8 by 38: 304 |
| FP8 | 293028 | 256 × 192 × 128 | 4,096 ÷ 256 = 16 by 3,648 ÷ 192 = 19: 304 |

AMD's MAF shapes therefore give each of the 304 compute units one tile of the output. Reading `MT` as the macro tile (the block of `C` one workgroup computes, with the K step) follows the Tensile kernel naming; we did not read the kernel source.

### Time and cost

| Run (date, Beijing time) | What ran | VM time, running to deallocated | Cost at Spot list price |
|---|---|---|---|
| 17 December, 18:16:56–18:29:54 | Results 1 to 5 (the kernel read-out of Result 5 at 18:27:25–18:27:30) | 12.97 minutes | 2.87 USD |

Price: 13.287124 USD per hour for `ND96isrMI300Xv5 Spot` in West US, from the Azure Retail Prices API on 17 December 2026 ([`runs/price_20261217.txt`](runs/price_20261217.txt)); the cost is VM time × price, not a billing record. Times and checksums are in [`runs/runs.json`](runs/runs.json). Building `hipblaslt-bench` took 197 s on a local machine ([`local/build_logs/build.log`](runs/2026-12-17_maf_hipblaslt_bench/local/build_logs/build.log)) and used no Azure resource.

## Steps

Step 1 runs on any machine with Git and Python 3. Step 2 needs an x86_64 Linux machine with Docker and internet access to GitHub, Docker Hub and the Ubuntu and ROCm package mirrors; no GPU. Step 3 needs an Azure `Standard_ND96isr_MI300X_v5` VM (or another host with 8 MI300X GPUs, the ROCm driver and `amd-smi`), Docker and passwordless `sudo`; Step 2 can run on that VM too.

### 1. Get the files and check them

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-Max-Achievable-FLOPS
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-Max-Achievable-FLOPS
(cd runs/2026-12-17_maf_hipblaslt_bench && sha256sum --quiet -c published_files.sha256) && echo RUN_OK
python3 runs/make_summary.py --check
R=runs/2026-12-17_maf_hipblaslt_bench
python3 $R/local/maf_calc.py $R/logs/bf16_3.log $R/logs/fp16_2.log $R/logs/fp8_2.log
python3 -m venv .venv && .venv/bin/pip install -q matplotlib && .venv/bin/python images/make_chart.py
```

Expected: `RUN_OK`, `SUMMARY_UP_TO_DATE`, then the peaks of Results 1 and 2 (the first lines):

```text
runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_3.log: bf16_r 4096x4864x32896, 1880.5 us, 697.0 TFLOPS, clock 1189 MHz
  peak at 2100 MHz = 1307.4 TFLOPS -> 53.3%
  peak at 1189 MHz = 740.3 TFLOPS -> 94.2%
```

and `WROTE peak-clock-power.png`, the chart above redrawn from `logs/*.log` and `smi/*.txt`. A line ending in `FAILED` names a file that differs from the published one.

### 2. Build hipblaslt-bench

```bash
bash runs/2026-12-17_maf_hipblaslt_bench/local/build_host.sh ~/maf_build
```

[`local/build_host.sh`](runs/2026-12-17_maf_hipblaslt_bench/local/build_host.sh) clones the `rocm-7.2.4` tag of `ROCm/rocm-libraries` sparsely (`projects/hipblaslt`, `shared`, `cmake`), compiles the host library and the benchmark client inside the run's image with [`local/build_bench.sh`](runs/2026-12-17_maf_hipblaslt_bench/local/build_bench.sh), and bundles the benchmark with `liblapack.so.3`, `libblas.so.3`, `libgfortran.so.5` and `libquadmath.so.0`, which the image lacks. Expected: `BUILD_SECONDS=` with the compile time (197 s for this run), `help rc=0`, the SHA-256 of the bundled files and `BUNDLE_OK`. Compare those SHA-256 lines with [`env/programs_sha256.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/programs_sha256.txt), the files this run used; a second build on the same day gave the same hashes for the benchmark and all four libraries. The output is `~/maf_build/bundle/hipblaslt-bench` and `~/maf_build/bundle/lib/`; this run's library versions are in [`local/bundle_lib_PACKAGES.txt`](runs/2026-12-17_maf_hipblaslt_bench/local/bundle_lib_PACKAGES.txt).

### 3. Repeat the run on an MI300X VM

```bash
sudo mkdir -p /mnt/maf/src /mnt/maf/bin && sudo chown -R "$USER" /mnt/maf
cp runs/2026-12-17_maf_hipblaslt_bench/src/*.sh runs/2026-12-17_maf_hipblaslt_bench/kernel_info/src/run_kinfo.sh /mnt/maf/src/
cp -r ~/maf_build/bundle/* /mnt/maf/bin/
bash /mnt/maf/src/run_vm.sh
tail -n 1 /mnt/maf/progress.log
column -t -s $'\t' /mnt/maf/steps.tsv
bash /mnt/maf/src/run_kinfo.sh
grep -h -- '--kernel name' /mnt/maf/logs_k/kinfo_*.log | cut -c 1-80
```

Expected: the last line of `progress.log` ends with `ALL_DONE core=PASS`, every row of `steps.tsv` has rc 0, `/mnt/maf/logs/` holds one benchmark log per step to compare with this folder, and the three kernel names start as in Result 5. The script waits until 8 gfx942 GPUs are visible and the VM has been up for 240 s, pulls the image (206.3 s here) and checks its digest, and runs the 24 benchmark steps in under 3 minutes. Another VM may run at a slightly different clock; compare the clock with the TFLOPS before reading a difference as a regression.

### If a step stops

- `wait_gpus` rc 1: fewer than 8 gfx942 GPUs were visible within 900 s; check `rocminfo` on the host.
- `DIGEST_MISMATCH` in `progress.log`: the pulled image is not the one this run used.
- `NOFREQ` in `progress.log`: the benchmark could not read the clock inside the container; the script then runs without `HIPBLASLT_BENCH_FREQ`, and only the `amd-smi` clocks remain.
- A benchmark step with rc 99: its log has no result line; read `logs/<step>.log`.
