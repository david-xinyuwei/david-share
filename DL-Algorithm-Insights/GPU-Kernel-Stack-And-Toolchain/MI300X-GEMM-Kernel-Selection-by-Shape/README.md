# Which Kernel Runs One FP8 Matrix Multiply on an Azure MI300X: aiter Picks by Shape, Measured from One Call to a Whole Model

[![Hardware](https://img.shields.io/badge/hardware-Azure%20ND96isr%20MI300X%20v5%20%C2%B7%201%20GPU-0078D4)](#purpose)
[![Runs](https://img.shields.io/badge/runs-2%20%C2%B7%2014%20Dec%202026-0078D4)](#results)
[![Stack](https://img.shields.io/badge/stack-ROCm%207.2%20%C2%B7%20aiter%2009497204%20%C2%B7%20SGLang%2091375a40-0078D4)](#steps)

Author: Xinyu Wei · [中文](README-CN.md) · part of [GPU Kernel Stack and Toolchain](../README.md)

Other channels: [WeChat Channels (视频号) 大魏聊科技](../../../README.md#video-explainers-in-chinese-视频号), Chinese video 「MI300X矩阵乘按形状选kernel实测」 · [WeChat Official Account (公众号) article](https://mp.weixin.qq.com/s/D_6jyf-sb_j2NdI4nnhspQ), Chinese · [LinkedIn post](https://www.linkedin.com/feed/update/urn:li:share:7538808884795203584/)

## Purpose

In a block-FP8 model served on an AMD Instinct MI300X, every linear layer is a block-scaled FP8 matrix multiply, and AMD's operator library aiter picks the kernel for each one by looking up the shape (M, N, K) in a tuned table. When the table has no row for the GPU, aiter uses one default kernel for every shape. This chapter measures, on one Azure MI300X, what that default costs, what aiter's own tuner wins back, and whether the gain survives inside a whole model served by SGLang.

The running example is `y = x · Wᵀ` with `N = 4,096` and `K = 2,048`, the fused QKV projection of one Qwen3-1.7B layer. Inputs are FP8 with one scale per 128 × 128 block of `W` and one per 128 values of each row of `x`; the output is BF16. Every entry of `W` is 1 and the `b`-th group of 128 values in each row of `x` is `b + 1`, so every output is `128 × (1 + 2 + … + 16) = 17,408`. `M`, the number of tokens in the batch, is 1, 1,024, 4,096 and 16,384. Six questions:

1. Without a tuned table, which kernel runs, and is the answer right? See [Result 1](#result-1-without-a-tuned-table-every-m-runs-one-default-ck-kernel).
2. What does aiter's tuner try, what wins, and how long does it take? See [Result 2](#result-2-the-tuner-tries-135-kernels-per-shape-and-picks-four-different-winners).
3. How much faster is the multiply with the tuned table? See [Result 3](#result-3-with-the-tuned-table-the-multiply-is-121-to-161-faster).
4. Does the way a kernel is timed change which one wins? See [Result 4](#result-4-at-m--1-the-timing-method-decides-the-winner).
5. How do other ways to run the same multiply compare? See [Result 5](#result-5-ck-against-sglangs-triton-kernel-pytorch-torchcompile-and-bf16).
6. Does the gain survive in a whole model? See [Result 6](#result-6-in-qwen3-17b-fp8-the-table-makes-decode-156-faster-and-prefill-14-slower).

The answers are under [Results](#results) with links to each run's files; [Steps](#steps) check the files and repeat both runs on an MI300X VM.

```mermaid
flowchart LR
  subgraph VM["Azure Standard_ND96isr_MI300X_v5 Spot VM, West US: GPU 0 of 8"]
    subgraph CT["container lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213"]
      EX["our scripts: example_17408.py, ab_graph.py,<br/>timing_methods.py, torch_paths.py"] --> OP["aiter entry<br/>gemm_a8w8_blockscale_bpreshuffle"]
      SG["SGLang server<br/>Qwen3-1.7B-FP8"] --> OP
      TU["aiter tuner<br/>gemm_a8w8_blockscale_tune.py"] -->|writes| TB[("tuned table<br/>tuned_all.csv")]
      TB --> LK{"row for gfx942,<br/>304 CUs, M, N, K?"}
      OP --> LK
      LK -->|no| DEF["default CK 64×64×128"]
      LK -->|yes| WIN["tuned winner:<br/>CK, CKTile, ASM or Opus"]
    end
    DEF --> GPU["AMD Instinct MI300X VF<br/>gfx942, 304 compute units"]
    WIN --> GPU
  end
```

What the diagram shows: every path in the two runs reaches the GPU through the same aiter entry, and the table lookup decides between the default kernel and a tuned one. It is an original diagram; names come from the run files linked under Results.

Things to know before you start:

- **Where it ran.** Two runs on 14 December 2026 on one Azure `Standard_ND96isr_MI300X_v5` Spot VM in West US; only GPU 0 was used, which reports itself as `AMD Instinct MI300X VF`, gfx942, 304 compute units ([`env/device.txt`](runs/2026-12-14_kernel_selection_by_shape/env/device.txt)). Container `lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213`, checked against digest `sha256:44fdf7c5890b946786ed00b5647d190a28131f58296e02ee983e103b5f2d7b89` ([`env/image_digest.txt`](runs/2026-12-14_kernel_selection_by_shape/env/image_digest.txt)), with `torch 2.11.0+rocm7.2`, aiter at commit [`09497204a230a265b419f27965563ed5325c9562`](https://github.com/ROCm/aiter/tree/09497204a230a265b419f27965563ed5325c9562) and SGLang at commit [`91375a40bad297c9d15158ff90e2659456a401df`](https://github.com/sgl-project/sglang/tree/91375a40bad297c9d15158ff90e2659456a401df). Each run started the VM, copied the results back with a SHA-256 check and deallocated the VM ([`runs/runs.json`](runs/runs.json)).
- **What is ours and what is not.** The kernels, the tuner and the lookup belong to aiter (MIT license); the server belongs to SGLang (Apache-2.0). The four shapes and the paired timing of Result 3 follow the way AMD engineers tune and time these kernels, which can be read in aiter's public repository: the shapes in its [tuned table for Qwen3.5-397B](https://github.com/ROCm/aiter/blob/09497204a230a265b419f27965563ed5325c9562/aiter/configs/model_configs/a8w8_blockscale_bpreshuffle_tuned_gemm_qwen3.5_397b.csv), the timing in [this test script](https://github.com/ROCm/aiter/blob/a3ecc8942622c446c818797685d0bba8dd9004f1/op_tests/multigpu_tests/bench_fused_ar_rms_gemma.py#L25-L28). We wrote the scripts and measured every number here; the 17,408 example, the six-path comparison, the whole-model client and the one-line fix in Result 6 are ours. [`NOTICE.md`](NOTICE.md) lists what belongs to others and under which license. Nothing here states AMD's position.
- **What a number means.** Result 3 records each kernel 30 times into a HIP graph, replays the default and the tuned graph in turn for 7 rounds, and reports the median time per call; the speed-up is the median of the 7 paired ratios. The error share is the fraction of outputs outside `atol = rtol = 0.01` against the PyTorch reference (the default of aiter's `checkAllclose`). Result 4 compares four timing methods on the same kernels.
- **Some program output is in Chinese.** The runs were made for a Chinese video, and several scripts print Chinese labels; the tables here translate what they quote.
- **What changed in the run files.** The VM's host name is replaced by `mi300x-vm` in `progress.log` and `logs/host_env.log` of both runs. Left out: the Python package lists, SGLang's `--help` dump, the SGLang server logs, copies of upstream source files, profiler traces and the compiled code objects (380 MB); the 8 disassemblies of Result 2 are kept. `SHA256SUMS.txt` in each run folder is the VM's own list, written before these changes; `published_files.sha256` covers the files as published.
- **Not covered.** Other N and K for the single multiply, occupancy and cache counters, other GPUs, several GPUs, and serving throughput under load. The whole-model numbers are one batch of one request.

## Results

Six results, in the order of the work:

1. [Without a tuned table, every M runs one default CK kernel](#result-1-without-a-tuned-table-every-m-runs-one-default-ck-kernel): aiter's shipped tables have no row for gfx942 with 304 compute units, so all four shapes print `not found tuned config` and launch the CK 64×64×128 kernel; every output is 17,408.
2. [The tuner tries 135 kernels per shape and picks four different winners](#result-2-the-tuner-tries-135-kernels-per-shape-and-picks-four-different-winners): 18 CK, 80 CKTile, 36 ASM (6 kernels × 6 split-K settings) and 1 Opus kernel; all 540 pass; the winners are CKTile 16×64×512 (M = 1), ASM 128×128 (M = 1,024) and Opus 128×128×128 (M = 4,096 and 16,384); the tuner step took 1,073.1 s, 984.2 s of it compiling one module. All 8 kernels that ran use the same MFMA instruction.
3. [With the tuned table the multiply is 1.21× to 1.61× faster](#result-3-with-the-tuned-table-the-multiply-is-121-to-161-faster): 9.16 → 5.70 µs at M = 1, 31.15 → 23.58 µs at 1,024, 100.70 → 82.41 µs at 4,096 and 380.46 → 301.37 µs at 16,384.
4. [At M = 1 the timing method decides the winner](#result-4-at-m--1-the-timing-method-decides-the-winner): with the tuner's 101 rotating inputs CKTile wins (7.26 against 7.62 µs); with one input CK 16×64×256 wins (4.84 against 6.35 µs). The 101 inputs take about 848 MB, more than the GPU's 256 MB last-level cache.
5. [CK against SGLang's Triton kernel, PyTorch, torch.compile and BF16](#result-5-ck-against-sglangs-triton-kernel-pytorch-torchcompile-and-bf16): aiter's default CK kernel is 1.80× to 1.99× faster than SGLang's Triton kernel and 6.55× to 10.88× faster than PyTorch reference code; unquantized BF16 is faster at M = 1 (7.45 against 9.38 µs) and slower at M = 16,384 (365.90 against 327.10 µs).
6. [In Qwen3-1.7B-FP8, the table makes decode 1.56× faster and prefill 14% slower](#result-6-in-qwen3-17b-fp8-the-table-makes-decode-156-faster-and-prefill-14-slower): as shipped, the server does not start with aiter on (`Weights and activations should have the same dtype!`); after a one-line fix, decode takes 3.055 ms per token with the default kernels and 1.953 ms with the table, and a 1,024-token prefill takes 31.57 ms and 36.06 ms.

Where they come from: Results 1 to 3 come from the first run, [`runs/2026-12-14_kernel_selection_by_shape/`](runs/2026-12-14_kernel_selection_by_shape/): scripts in [`src/`](runs/2026-12-14_kernel_selection_by_shape/src/) exactly as they ran (the VM script is [`src/run_vm.sh`](runs/2026-12-14_kernel_selection_by_shape/src/run_vm.sh)), raw output in [`logs/`](runs/2026-12-14_kernel_selection_by_shape/logs/) and [`out/`](runs/2026-12-14_kernel_selection_by_shape/out/), exit codes in [`steps.tsv`](runs/2026-12-14_kernel_selection_by_shape/steps.tsv) and the disassemblies in [`analysis/isa/`](runs/2026-12-14_kernel_selection_by_shape/analysis/isa/). Results 4 to 6 come from the second run that evening, [`runs/2026-12-14_timing_paths_whole_model/`](runs/2026-12-14_timing_paths_whole_model/), laid out the same way; its `steps.tsv` keeps all three passes of that run, and the last row of a step is the one that counts.

### Result 1: Without a tuned table, every M runs one default CK kernel

[`src/example_17408.py`](runs/2026-12-14_kernel_selection_by_shape/src/example_17408.py) builds the example, quantizes it block by block, reorders the weights with aiter's `shuffle_weight`, calls aiter's production entry `gemm_a8w8_blockscale_bpreshuffle` and records which kernel ran with `torch.profiler`. With `AITER_LOG_TUNED_CONFIG=1`, aiter prints its lookup. Output for M = 1 ([`logs/ex_default_1.log`](runs/2026-12-14_kernel_selection_by_shape/logs/ex_default_1.log), long lines cut):

```text
[aiter] shape is M:1, N:4096, K:2048, not found tuned config in /tmp/aiter_configs/a8w8_blockscale_bpreshuffle_tuned_gemm.csv, will use default config!
M=1 N=4096 K=2048  device=AMD Instinct MI300X VF  CU=304
xq[0,0]=240  x_scale[0,:3]=[0.004167, 0.008333, 0.0125]
wq[0,0]=240  w_scale[0,0]=0.004167
kernel: void ck::kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffle<...>
y[0,5]=17408  all 17408: True
```

FP8 on the MI300X is `float8_e4m3fnuz`, whose largest value is 240, so each block's largest value becomes 240 and its scale is that value divided by 240: the first group of `x` (all 1) gets 1/240 = 0.004167, the second (all 2) gets 0.008333. The same lookup fails for every M:

| M (tokens) | aiter lookup | Kernel that ran | Workgroups × threads | Every output 17,408 |
|---|---|---|---|---|
| 1 | not found | default CK, tile 64×64×128 | 64 × 256 | yes |
| 1,024 | not found | same kernel | 1,024 × 256 | yes |
| 4,096 | not found | same kernel | 4,096 × 256 | yes |
| 16,384 | not found | same kernel | 16,384 × 256 | yes |

The lookup lines are in `logs/ex_default_<M>.log`; the workgroup counts are the `grid` and `block` fields of `kernels_default` in [`out/ab_all.json`](runs/2026-12-14_kernel_selection_by_shape/out/ab_all.json). The kernel is the "default heuristic kernel" named in aiter's [`gemm_a8w8_blockscale_bpreshuffle.cu`](https://github.com/ROCm/aiter/blob/09497204a230a265b419f27965563ed5325c9562/csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu). At M = 1 its 64-row tile computes 64 rows to use one.

### Result 2: The tuner tries 135 kernels per shape and picks four different winners

The tuner is aiter's own script, run on GPU 0 with every kernel family it has for gfx942 ([`src/run_vm.sh`](runs/2026-12-14_kernel_selection_by_shape/src/run_vm.sh), step `tune`):

```bash
python3 csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py -i /work/src/untuned.csv \
  -o /work/out/tune/tuned_all.csv -o2 /work/out/tune/profile_all.csv \
  --preshuffle --libtype all -k --mp 1 --shape_grouped -v
```

| M (tokens) | Candidates: CK / CKTile / ASM / Opus | Passed the tuner's check | Winner | Tuner's time for the winner |
|---|---|---|---|---|
| 1 | 18 / 80 / 36 / 1 | 135 of 135 | CKTile 16×64×512 | 7.08 µs |
| 1,024 | 18 / 80 / 36 / 1 | 135 of 135 | ASM 128×128, split-K 1 | 27.61 µs |
| 4,096 | 18 / 80 / 36 / 1 | 135 of 135 | Opus 128×128×128 | 89.94 µs |
| 16,384 | 18 / 80 / 36 / 1 | 135 of 135 | Opus 128×128×128 | 319.05 µs |

The counts are in [`logs/derive.log`](runs/2026-12-14_kernel_selection_by_shape/logs/derive.log), the winners in [`out/tune/tuned_all.csv`](runs/2026-12-14_kernel_selection_by_shape/out/tune/tuned_all.csv) and every candidate's time in [`out/tune/profile_all.csv`](runs/2026-12-14_kernel_selection_by_shape/out/tune/profile_all.csv). The 36 ASM candidates are 6 kernels, each with 6 split-K settings.

Time: the `tune` step took 1,073.1 s ([`steps.tsv`](runs/2026-12-14_kernel_selection_by_shape/steps.tsv)), and [`logs/tune.log`](runs/2026-12-14_kernel_selection_by_shape/logs/tune.log) shows where it went: `finish build [module_gemm_a8w8_blockscale_bpreshuffle_tune], cost 984.2s`. The tuner compiled that module inside its worker process, with one compile job, as the comment on the `prebuild_ck` step of the second run's `run_vm.sh` records. In the second run the same module was built before tuning with `AITER_MAX_JOBS=72` and took 74.2 s ([`prebuild_ck.log`](runs/2026-12-14_timing_paths_whole_model/logs/prebuild_ck.log)), and tuning the 8 shapes of one Qwen3-1.7B layer took 128.58 s ([`tune_model.log`](runs/2026-12-14_timing_paths_whole_model/logs/tune_model.log)).

The kernels differ in tile shape, not in the instruction that multiplies. The code objects of the 8 kernels that ran in this run were disassembled with `llvm-objdump`; every one uses `v_mfma_f32_16x16x32_fp8_fp8` and no other MFMA instruction ([`analysis/isa/`](runs/2026-12-14_kernel_selection_by_shape/analysis/isa/), counts in [`excerpts.log`](runs/2026-12-14_kernel_selection_by_shape/analysis/isa/excerpts.log)):

| Kernel | Disassembly | MFMA instructions in the code |
|---|---|---|
| default CK 64×64×128, two variants in one code object | `dis_ck_default.s`, `dis_ck_default_m1.s` | 64 and 64 |
| CK 16×64×256 | `dis_ck_16x64x256.s` | 32 |
| CKTile 16×64×512 | `dis_cktile_16x64x512.s` | 64 |
| ASM 128×128 | `dis_asm_128x128.s` | 384 |
| CK 64×256×128 | `dis_ck_64x256x128.s` | 256 |
| CK 64×128×128 | `dis_ck_64x128x128.s` | 128 |
| Opus 128×128×128 | `dis_opus_128x128x128.s` | 96 |

CK 16×64×256, CK 64×256×128 and CK 64×128×128 ran in a second comparison that allowed only CK and ASM kernels ([`out/tune/tuned_ckasm.csv`](runs/2026-12-14_kernel_selection_by_shape/out/tune/tuned_ckasm.csv), [`out/ab_ckasm.json`](runs/2026-12-14_kernel_selection_by_shape/out/ab_ckasm.json)).

### Result 3: With the tuned table the multiply is 1.21× to 1.61× faster

[`src/ab_graph.py`](runs/2026-12-14_kernel_selection_by_shape/src/ab_graph.py) uses the tuner's own random data (seed 0), records 30 calls of the default kernel into one HIP graph and 30 calls with the tuned table into another, and replays them in turn for 7 rounds. Only the multiply is timed: quantization and weight reordering happen before the graphs. Results ([`out/ab_all.json`](runs/2026-12-14_kernel_selection_by_shape/out/ab_all.json)):

| M (tokens) | Default CK, µs per call | Tuned table, µs per call | Tuned kernel | Speed-up (median of 7 paired ratios) | Outputs outside tolerance, default / tuned |
|---|---|---|---|---|---|
| 1 | 9.16 | 5.70 | CKTile 16×64×512 | 1.61× | 0% / 0% |
| 1,024 | 31.15 | 23.58 | ASM 128×128 | 1.32× | 0% / 0% |
| 4,096 | 100.70 | 82.41 | Opus 128×128×128 | 1.21× | 0% / 0.23% |
| 16,384 | 380.46 | 301.37 | Opus 128×128×128 | 1.26× | 0% / 0.27% |

The Opus kernel leaves 0.23% and 0.27% of the outputs outside the 0.01 tolerance; the tuner's own check records 0.0021 and 0.0028 for it (`errRatio` in `tuned_all.csv`) and accepted it. With the table, aiter's log names the tuned row it found, for example `found padded_M: 1, N:4096, K:2048 is tuned on cu_num = 304` in [`logs/ex_table_1.log`](runs/2026-12-14_kernel_selection_by_shape/logs/ex_table_1.log), and the example still prints 17,408 for all four M.

### Result 4: At M = 1 the timing method decides the winner

The tuner's 7.08 µs for CKTile and Result 3's 5.70 µs differ, and at M = 1 the order of two kernels flips between them: CKTile 16×64×512 beats CK 16×64×256 in the tuner (7.08 against 7.56 µs, [`derive.log`](runs/2026-12-14_kernel_selection_by_shape/logs/derive.log)), while the CK kernel ran at 4.11 µs in the CK/ASM comparison. [`src/timing_methods.py`](runs/2026-12-14_timing_paths_whole_model/src/timing_methods.py) times the same kernels four ways, three passes each:

- **A**, the tuner as it runs: `torch.profiler`, 101 calls, each on its own copy of the inputs.
- **B**, the same function with one copy of the inputs for every call.
- **C**, a HIP graph of 30 calls on one copy, as in Result 3.
- **D**, a HIP graph of 101 calls that rotate through 101 copies.

Median of the three passes, µs per call ([`logs/timing_methods.log`](runs/2026-12-14_timing_paths_whole_model/logs/timing_methods.log), [`out/timing_methods.json`](runs/2026-12-14_timing_paths_whole_model/out/timing_methods.json)):

| Kernel (M) | A: tuner, 101 copies | B: one copy | C: HIP graph, one copy | D: HIP graph, 101 copies |
|---|---|---|---|---|
| default CK 64×64×128 (M = 1) | 13.67 | 10.06 | 9.21 | 12.37 |
| CK 16×64×256 (M = 1) | 7.62 | 4.84 | 4.16 | 6.43 |
| CKTile 16×64×512 (M = 1) | 7.26 | 6.35 | 5.75 | 6.53 |
| default CK 64×64×128 (M = 16,384) | 401.82 | 390.84 | 382.20 | 391.67 |
| Opus 128×128×128 (M = 16,384) | 322.99 | 308.39 | 302.14 | 320.28 |

Only method A puts CKTile ahead. Going from A to B removes only the rotation of inputs, and CK 16×64×256 gains 2.78 µs while CKTile gains 0.91 µs. One copy of the inputs and output takes 8,400,960 bytes at M = 1, so A's 101 copies take about 848 MB, more than the MI300X's 256 MB last-level cache ([AMD specifications](https://www.amd.com/en/products/accelerators/instinct/mi300/mi300x.html)); with one copy, the weights stay in that cache between calls. Which of the two kernels is faster at M = 1 therefore depends on whether the weights are already in cache. At M = 16,384 all four methods keep the same order. In a model, each layer reads its own weights; that this is closer to A and D than to B and C is our inference, not a measurement.

### Result 5: CK against SGLang's Triton kernel, PyTorch, torch.compile and BF16

[`src/torch_paths.py`](runs/2026-12-14_timing_paths_whole_model/src/torch_paths.py) runs the example six ways, checks that every output is 17,408 and times each in a HIP graph (30 calls, 7 rounds, median), so the times are comparable within this table only ([`logs/torch_paths.log`](runs/2026-12-14_timing_paths_whole_model/logs/torch_paths.log), [`out/torch_paths.json`](runs/2026-12-14_timing_paths_whole_model/out/torch_paths.json)):

| Path | Kernels per call | M = 1, µs | M = 1,024, µs | M = 4,096, µs | M = 16,384, µs |
|---|---|---|---|---|---|
| aiter CK, default kernel (FP8) | 1 | 9.38 | 26.75 | 83.98 | 327.10 |
| SGLang Triton `w8a8_block_fp8_matmul_triton` (FP8, default config) | 1 | 17.12 | 48.08 | 169.71 | 596.26 |
| PyTorch eager: the tuner's reference `run_torch` (scales applied in FP32, then `F.linear`) | 8 | 102.12 | 230.83 | 626.25 | 2136.83 |
| `torch.compile` of the same `run_torch` | 4 | 44.23 | 149.09 | 517.37 | 1945.86 |
| BF16 `F.linear`, no quantization (hipBLASLt) | 1 | 7.45 | 33.91 | 86.10 | 365.90 |
| BF16 `F.linear` with `torch.compile(mode="max-autotune-no-cudagraphs")` | 1 | 6.50 | 34.10 | 90.66 | 368.56 |

Every path printed `y[0,5]=17408` and `全是 17408: True` ("all 17,408: True") for every M. The script prints each time as a multiple of the CK time: SGLang's Triton kernel takes 1.80 to 1.99 times as long, PyTorch eager 6.55 to 10.88 times and `torch.compile` 4.71 to 6.16 times. `torch.compile` could not add CK kernels to its choices: Inductor's CK backend found `ck4inductor` but reported `CK library path .../gemm_universal does not exist` ([`logs/torch_ck_probe.log`](runs/2026-12-14_timing_paths_whole_model/logs/torch_ck_probe.log)).

### Result 6: In Qwen3-1.7B-FP8, the table makes decode 1.56× faster and prefill 14% slower

The model is `Qwen/Qwen3-1.7B-FP8` at revision `1641e6c1b620b7ed7e8711b443990429a23b1b99`, block FP8 128 × 128, served by SGLang on GPU 0 ([`src/get_model.py`](runs/2026-12-14_timing_paths_whole_model/src/get_model.py), [`src/e2e_server.sh`](runs/2026-12-14_timing_paths_whole_model/src/e2e_server.sh)). One layer has four multiply shapes, N × K = 4,096 × 2,048 (QKV, the running example), 2,048 × 2,048 (output projection), 12,288 × 2,048 (gate and up) and 2,048 × 6,144 (down). The tuner tuned these at M = 1 (decode of one request) and M = 1,024 (a 1,024-token prefill), 8 rows in [`out/tune/tuned_model.csv`](runs/2026-12-14_timing_paths_whole_model/out/tune/tuned_model.csv).

**As shipped, the server does not start with aiter on.** All three aiter runs stopped while recording the decode HIP graph ([`logs/e2e_aiter_default.log`](runs/2026-12-14_timing_paths_whole_model/logs/e2e_aiter_default.log)):

```text
Exception: Capture cuda graph failed: gemm_a8w8_blockscale_bpreshuffle failed for shape M=512, N=2048, K=6144, dtype=torch.bfloat16, config=None: Weights and activations should have the same dtype!
```

The message comes from the first `TORCH_CHECK` of [aiter's `gemm_a8w8_blockscale_bpreshuffle.cu`](https://github.com/ROCm/aiter/blob/09497204a230a265b419f27965563ed5325c9562/csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu#L72), which requires the activations and the weights to have the same FP8 type. N = 2,048, K = 6,144 is the down projection; in decode with aiter on, SGLang quantizes its input with `silu_mul_fp8_group_quant`, whose [line 54](https://github.com/sgl-project/sglang/blob/91375a40bad297c9d15158ff90e2659456a401df/python/sglang/kernels/ops/activation/silu_mul_fp8_group_quant.py#L54) fixes the type to `torch.float8_e4m3fn`, while the weights on the MI300X are `float8_e4m3fnuz`. The SGLang Triton backend started and ran ([`logs/e2e_triton.log`](runs/2026-12-14_timing_paths_whole_model/logs/e2e_triton.log)). [`src/patch_fusion_dtype.sh`](runs/2026-12-14_timing_paths_whole_model/src/patch_fusion_dtype.sh) changed that one line inside the container ([`logs/patch_fusion_dtype.log`](runs/2026-12-14_timing_paths_whole_model/logs/patch_fusion_dtype.log)):

```diff
-    dtype = torch.float8_e4m3fn
+    dtype = torch.float8_e4m3fnuz if "gfx94" in torch.cuda.get_device_properties(x.device).gcnArchName else torch.float8_e4m3fn
```

**After the fix**, [`src/e2e_client.py`](runs/2026-12-14_timing_paths_whole_model/src/e2e_client.py) measured each server with the same requests: a 1,024-token prompt with one output token (median of 5) and decode time per token, `(time for 257 tokens − time for 1 token) ÷ 256` (median of 5) ([`out/e2e/`](runs/2026-12-14_timing_paths_whole_model/out/e2e/)):

| Server | Decode, ms per token | Prefill of 1,024 tokens, ms |
|---|---|---|
| SGLang Triton backend (`--fp8-gemm-backend triton`) | 5.126 | 33.65 |
| aiter, default kernels | 3.055 | 31.57 |
| aiter with the tuned table | 1.953 | 36.06 |
| aiter, default kernels, again | 3.059 | 31.24 |

With the table, decode is 1.56 times as fast (3.055 ÷ 1.953) and prefill takes 14% longer (36.06 ÷ 31.57). Why prefill got slower was not measured: the server's `/start_profile` returned `HTTP Error 403: Forbidden`, so there is no kernel-level record. The table only has M = 1 and M = 1,024; aiter's lookup log of the table run counts `found 8  not found 212`; the misses are other values of M (for example 12, 104 and 112), which used the default kernel ([`logs/e2e_aiter_table_fix.log`](runs/2026-12-14_timing_paths_whole_model/logs/e2e_aiter_table_fix.log)).

The greedy outputs of the three prompts (`The capital of France is`, a Chinese sentence asking what matrix multiplication is, and `def fibonacci(n):`) are in the same JSON files. The code prompt gives the same 64 tokens in all four runs, and the two runs with the default kernels give identical text for all three prompts. The other two prompts change wording between the default kernels and the table (`Paris. The capital of Spain is Madrid.` against `Paris. The capital of the United States is Washington, D.C.`).

One tuned row returns some outputs one BF16 step low. For M = 1, N = 2,048, K = 6,144 the tuner picked ASM 32×128 with split-K 8. Every output should be 150,528, and BF16 values between 131,072 and 262,144 are 1,024 apart. In five calls with this row, 1,408, 0, 1,024, 128 and 544 of the 2,048 outputs were 149,504; with split-K 1 for the same kernel, all 2,048 were 150,528 in all five ([`logs/splitk_probe.log`](runs/2026-12-14_timing_paths_whole_model/logs/splitk_probe.log), [`logs/table_check.log`](runs/2026-12-14_timing_paths_whole_model/logs/table_check.log)). The low outputs are 0.68% below the exact value. That the 8 partial sums are added in an order that changes from call to call is our inference; the kernel's code was not read.

### Time and cost

| Run (date, Beijing time) | What ran | VM time, running to deallocated | Cost at Spot list price |
|---|---|---|---|
| 14 December, 18:24:59–19:02:23 | Results 1 to 3 | 37.4 minutes | 8.28 USD |
| 14 December, 22:31:00–23:07:44, three passes | Results 4 to 6 | 36.73 minutes | 8.13 USD |

Price: 13.287124 USD per hour for `ND96isrMI300Xv5 Spot` in West US, from the Azure Retail Prices API on 14 December 2026 ([`runs/price_20261214.txt`](runs/price_20261214.txt)); the cost is VM time × price, not a billing record. Times and checksums are in [`runs/runs.json`](runs/runs.json).

## Steps

Step 1 runs on any machine with Git and Python 3. Steps 2 and 3 need an Azure `Standard_ND96isr_MI300X_v5` VM (or another host with 8 MI300X GPUs and the ROCm driver), Docker and passwordless `sudo`; each runs one VM script exactly as it ran here.

### 1. Get the files and check them

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-GEMM-Kernel-Selection-by-Shape
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-GEMM-Kernel-Selection-by-Shape
(cd runs/2026-12-14_kernel_selection_by_shape && sha256sum --quiet -c published_files.sha256) && echo RUN1_OK
(cd runs/2026-12-14_timing_paths_whole_model && sha256sum --quiet -c published_files.sha256) && echo RUN2_OK
python3 -m pip install matplotlib
python3 images/make_chart.py
```

Expected: `RUN1_OK`, `RUN2_OK` and `WROTE tuned-table-vs-default.png`; the chart is redrawn from `out/ab_all.json` and `out/e2e/*.json`:

<img src="images/tuned-table-vs-default.png" width="900" alt="Three bar charts. Left: speed-up of aiter's tuned table over the default CK kernel for one FP8 multiply with N 4,096 and K 2,048: 1.61 times at M 1 (9.16 to 5.70 microseconds, CKTile 16x64x512), 1.32 times at M 1,024 (31.15 to 23.58, ASM 128x128), 1.21 times at M 4,096 (100.70 to 82.41, Opus 128x128x128), 1.26 times at M 16,384 (380.46 to 301.37, Opus). Middle: Qwen3-1.7B-FP8 decode milliseconds per token: SGLang Triton 5.126, aiter default 3.055, aiter with the tuned table 1.953. Right: prefill of 1,024 tokens in milliseconds: 33.65, 31.57 and 36.06.">

A line ending in `FAILED` names a file that differs from the published one.

### 2. Repeat the first run (Results 1 to 3)

```bash
sudo mkdir -p /mnt/gemm-shape && sudo chown "$USER" /mnt/gemm-shape
cp -r runs/2026-12-14_kernel_selection_by_shape/src /mnt/gemm-shape/
bash /mnt/gemm-shape/src/run_vm.sh
tail -n 1 /mnt/gemm-shape/progress.log
column -t -s $'\t' /mnt/gemm-shape/steps.tsv
```

Expected: the last line of `progress.log` ends with `ALL_DONE core=PASS`, every row of `steps.tsv` has rc 0, and `/mnt/gemm-shape/out/` holds `ab_all.json` and `tune/tuned_all.csv` to compare with this folder. The script pulls the image (281.4 s here) and checks its digest, waits until 8 gfx942 GPUs are visible, and runs the tuner (1,073.1 s here). A different digest stops it with `DIGEST_MISMATCH` in `progress.log`. On another VM the tuner may pick other winners when two candidates are close; compare with Result 4 before reading that as a regression.

### 3. Repeat the second run (Results 4 to 6)

```bash
sudo mkdir -p /mnt/gemm-r2 && sudo chown "$USER" /mnt/gemm-r2
cp -r runs/2026-12-14_timing_paths_whole_model/src /mnt/gemm-r2/
bash /mnt/gemm-r2/src/run_vm.sh
tail -n 1 /mnt/gemm-r2/progress.log
column -t -s $'\t' /mnt/gemm-r2/steps.tsv
```

Expected: the as-shipped steps `e2e_aiter_default`, `e2e_aiter_table` and `e2e_aiter_default2` end with rc 1 and the dtype error of Result 6; then `patch_fusion_dtype` and the three `_fix` steps end with rc 0. The last line ends with `ALL_DONE core=PASS_WITH_FIX_EXCEPT_table_check`, or `core=PASS_WITH_FIX` when the split-K 8 row happens to return exact outputs in `table_check`. The model download needs access to Hugging Face; `get_model.py` checks the two model files against SHA-256 values and prints `MODEL_OK`.

### If a step stops

- `wait_gpus` rc 1: fewer than 8 gfx942 GPUs were visible within 900 s; check `rocminfo` on the host.
- A step that ends with `not present in the compiled registry`: the tuned table names a kernel the installed aiter module lacks; the script rebuilds it once with `AITER_REBUILD=1` (`rebuild_if_needed` in `run_vm.sh`).
- `e2e_*` rc 1 after the fix: read the matching `logs/e2e_<name>.log`; the server log is `logs/e2e_<name>_server.log` on the VM.
