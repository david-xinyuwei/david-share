# An AI-Written Triton Kernel for One Kimi K3 KDA Decode Step on an Azure H100: Correct, 5% Faster Than fla, Bounded by Memory Bandwidth

[![Hardware](https://img.shields.io/badge/hardware-Azure%20NC40ads%20H100%20v5%20%C2%B7%201%20GPU-0078D4)](#purpose)
[![Run](https://img.shields.io/badge/run-2%20stages%20%C2%B7%2019%20Dec%202026-0078D4)](#results)
[![Writer](https://img.shields.io/badge/writer-GPT--6.3%20Astra%20%C2%B7%20reasoning%20high-0078D4)](#purpose)
[![Stack](https://img.shields.io/badge/stack-PyTorch%202.11.0%20%C2%B7%20Triton%203.6.0%20%C2%B7%20fla%20c93edc2-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-12%20unittest-0078D4)](#1-get-the-files-and-check-them)

Author: Xinyu Wei · [中文](README-CN.md) · part of [GPU Kernel Stack and Toolchain](../README.md)

## Purpose

On 18 December 2026 OpenAI reported that its models wrote and tuned inference kernels for Etched's chips, and that "Etched's architecture and programming environment were not included in our models' training data." ([From better models to faster inference with Etched](https://openai.com/index/faster-inference-with-etched/)). The post lists a Gated MLA kernel written from scratch, where "our models created a numerically accurate Gated MLA kernel and optimized it to 97% of roofline in 28 hours."; Kimi K3 prefill, where "our models increased prefill throughput per chip by 14.2% in 30 hours."; DeepSeek-V3.1, where "For DeepSeek-V3.1 671B, we improved decode performance across concurrencies C=1 (27%), C=16 (49%), and C=256 (116%)."; and one decode kernel: "For the Kimi KDA Decode kernel at concurrency 8, we saw a 21.25% improvement over the engineer-optimized baseline." Etched's chips, kernels and baselines are not public, so none of this can be rerun. This chapter asks the same question where anyone can check the answer: on one Azure H100 NVL, a model writes that kernel class, the KDA decode step of Kimi K3 at 8 concurrent requests, and a harness compares it with the open-source kernel of flash-linear-attention (fla).

The running example is one decode step of Kimi Delta Attention (KDA), the linear-attention layer of Kimi K3, at 8 requests, 96 heads and K = V = 128. Each head keeps a 128 × 128 FP32 state S. One step normalizes q and k, computes a per-row decay α = exp(−5 · sigmoid(e^A · (z + dt_bias))), decays the rows of S, adds the rank-1 correction k · ((v − Sᵀk) · sigmoid(β))ᵀ and reads the output o = Sᵀq ([Kimi K3 technical report](https://arxiv.org/abs/2607.24653), p. 4, Eq. (1), and p. 5, Eq. (5)). The state is updated in place; q, k, v, the gate input z, β and the output are BF16. One step reads and writes the 50.3 MB state of the 8 requests once, 101,697,408 bytes in all. The writer is GPT-6.3 Astra at reasoning effort high: it gets the task description, the PyTorch reference, the hardware facts and the result of its previous round, never the harness. Six questions:

1. Does the model's kernel compute the right answer? See [Result 1](#result-1-all-10-versions-compute-the-right-answer).
2. How fast is it next to fla? See [Result 2](#result-2-the-best-version-is-1053-times-as-fast-as-fla).
3. How close does it get to what the memory can deliver? See [Result 3](#result-3-it-moves-300-tbs-769-of-the-nominal-bandwidth).
4. Would the harness catch a kernel that cheats? See [Result 4](#result-4-the-harness-rejects-four-kernels-that-cheat).
5. Is fla a hard bar on this shape? See [Result 5](#result-5-a-plain-hand-written-kernel-matches-fla).
6. What did the model change from round to round, and where do the kernels differ in machine code? See [Result 6](#result-6-ten-versions-one-algorithm-and-the-machine-code).

The answers are under [Results](#results) with links to the run's files; [The memory floor and the step past it](#the-memory-floor-and-the-step-past-it) explains why the gain stops near 5%; [Steps](#steps) check the files offline and repeat the run on an H100 VM with a model of your own.

```mermaid
flowchart TB
  subgraph PC["Local machine: scripts/agent_loop.py, one loop per stage, both stages in parallel"]
    M["GPT-6.3 Astra, OpenAI Responses API, reasoning effort high<br/>input: task contract, PyTorch reference, hardware facts,<br/>stage 2 also fla's kernel source; then the result of each round"]
    L["writer loop<br/>saves rNN.py, sends it to the VM, reads rNN.json back,<br/>stops after 3 rounds without a 1% gain"]
    M -->|"one Python file with Triton kernels"| L
    L -->|"result of the round: gates, time, registers, grid"| M
  end
  subgraph VM["Azure Standard_NC40ads_H100_v5 VM: 1 x NVIDIA H100 NVL, PyTorch 2.11.0, Triton 3.6.0"]
    H["vm/harness.py, one evaluation at a time (flock)<br/>gates C1 to C7 against an FP64 reference on 27 input sets,<br/>50 timed calls with the L2 cache flushed before each"]
    F["fla fused_recurrent_kda_fwd, commit c93edc2<br/>sets the tolerances and the baseline time"]
    H --- F
  end
  L -->|"ssh and scp"| H
```

What the diagram shows: two writer loops on a local machine send each kernel the model writes to one H100 VM, where the harness checks it against an FP64 reference and times it next to fla, and the result goes back to the model as the next message. It is an original diagram; the names come from the files linked under Results.

Things to know before you start:

- **Where it ran.** One run on 19 December 2026 on an Azure `Standard_NC40ads_H100_v5` VM in Spain Central: 1 × NVIDIA H100 NVL with 132 SMs, a 62.9 MB L2 and 95,830 MiB of memory, driver 620.70.06, PyTorch 2.11.0+cu128 with its Triton 3.6.0, and fla installed from GitHub at commit `c93edc2` ([`results/setup.log`](runs/2026-12-19_kda_decode_h100/results/setup.log), [`results/nvidia_smi.txt`](runs/2026-12-19_kda_decode_h100/results/nvidia_smi.txt), [`results/pip_freeze.txt`](runs/2026-12-19_kda_decode_h100/results/pip_freeze.txt)). The two writer loops ran on a Windows machine and reached the VM over SSH.
- **What the model saw.** Its first message is [`prompts/task_contract.md`](runs/2026-12-19_kda_decode_h100/prompts/task_contract.md) with the reference function of [`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) inserted; stage 2 adds fla's kernel source as the starting point. Each later message is the harness's result for its previous answer. Both conversations are kept whole in [`stage1/messages.json`](runs/2026-12-19_kda_decode_h100/stage1/messages.json) and [`stage2/messages.json`](runs/2026-12-19_kda_decode_h100/stage2/messages.json), and the offline tests rebuild the 12 messages the loop sent from the published [`scripts/agent_loop.py`](scripts/agent_loop.py).
- **What a number means.** A time is the GPU time of one call, the sum of the kernel durations that torch.profiler records for it, as the median of 50 calls; every call gets new inputs at new addresses, and a 256 MB write flushes the L2 before each call, because the 50.3 MB state would otherwise stay in the 62.9 MB L2 and the measured time would leave out most of the memory traffic ([`vm/harness.py`](runs/2026-12-19_kda_decode_h100/vm/harness.py)). The floor is 101,697,408 bytes at 3.9 TB/s, the memory bandwidth of the H100 NVL in [NVIDIA's product specifications](https://www.nvidia.com/en-us/data-center/h100/): 26.08 µs. Bandwidth is 101,697,408 bytes divided by the time. *Times as fast as fla* is fla's time divided by the kernel's time, both from the same retest.
- **What changed in the run files.** In `stage1/loop.log`, `stage2/loop.log` and the two `state.json` files the name of our model endpoint is replaced by `gpt-6.3-astra`, the model name the API returned (12 places); in `vm/run_vm.sh` the VM's name in the first comment line is replaced by *the H100 VM*; `pipeline.log` lost its 9 heartbeat lines and one cost estimate; `return_check.json` is the return check under an English name; the four kept Triton cache folders, named on the VM by 52-character cache keys, are shortened to `fla`, `ai` and `hand` to stay within Windows path limits ([`results/CACHE_NAMES.txt`](runs/2026-12-19_kda_decode_h100/results/CACHE_NAMES.txt)). Left out: the Triton caches of the 10 rounds and the 5 controls (their times, registers and grids are in the JSON files), the `.cubin`, launcher `.so` and `.source` files of the 4 kept caches, the copies of fla's kernel inside the three retest caches (byte-identical to `cache_baseline`), the return tarball, Python bytecode, the deallocation receipt, and the four scripts that held our resource or endpoint names (`vm_up.ps1`, `orchestrate.ps1`, and `agent_loop.py` and `llm_client.py` as they ran), replaced by the parameterized scripts under [`scripts/`](scripts/). [`manifest_vm.sha256`](runs/2026-12-19_kda_decode_h100/manifest_vm.sha256) is the VM's own list of 334 files, written before these changes; [`published_files.sha256`](runs/2026-12-19_kda_decode_h100/published_files.sha256) covers the files as published. fla's source and the stage-2 kernels derived from it come under fla's MIT License ([`NOTICE.md`](NOTICE.md)).
- **Not covered.** One kernel, one batch size (8), one GPU, and each stage ran once; batch sizes 1, 32 and 64 were not measured, and whether more rounds get closer to the floor was not tested. The copy speed used in Result 3 comes from a 1 GiB copy, not a 101.7 MB one. fla is not Moonshot's production kernel, and an H100 is not Etched's chip, so the numbers here say nothing about OpenAI's results.

## Results

Six results:

1. [All 10 versions compute the right answer](#result-1-all-10-versions-compute-the-right-answer): the model sent 10 kernels over the two stages, and every one passed all checks of the harness, C1 to C7, including 27 input sets against an FP64 reference. In the retest on new seeds the largest output error of both best versions was 1.67 × 10⁻³, the same as fla's, and the state error 9.6 × 10⁻⁸ (stage 1) and 1.13 × 10⁻⁷ (stage 2), under a tolerance of 1.41 × 10⁻⁷.
2. [The best version is 1.053 times as fast as fla](#result-2-the-best-version-is-1053-times-as-fast-as-fla): in a clock-locked retest alternated with fla, the stage-1 best (written from scratch, round 1) takes 33.89 µs and fla 35.70 µs; the stage-2 best (started from fla's source, round 3) takes 33.98 µs against 35.76 µs, 1.052 times. CUDA Graph replay and CUDA events give 1.045 to 1.067 times.
3. [It moves 3.00 TB/s, 76.9% of the nominal bandwidth](#result-3-it-moves-300-tbs-769-of-the-nominal-bandwidth): fla reaches 73.1% in the same retest. A 1 GiB copy on the same GPU ran at 3.44 TB/s; at that speed the step would take 29.57 µs, so the stage-1 best is at about 87% of copy speed (an estimate, since the copy was not measured at 101.7 MB).
4. [The harness rejects four kernels that cheat](#result-4-the-harness-rejects-four-kernels-that-cheat): PyTorch arithmetic outside Triton, a skipped state write, a BF16 state and outputs cached by tensor address all fail; the hand-written control passes.
5. [A plain hand-written kernel matches fla](#result-5-a-plain-hand-written-kernel-matches-fla): 128 × 32 blocks and 4 warps without any tuning take 35.86 µs against 35.81 µs for fla. On this shape fla's default configuration is not a hard bar, so the 5% is a gain over that default, not over an engineer who tunes for the shape.
6. [Ten versions, one algorithm, and the machine code](#result-6-ten-versions-one-algorithm-and-the-machine-code): the model only moved block size, warps, a register limit and cache hints; its slowest version took 55.12 µs. The stage-1 best has 496 SASS instructions and 72 registers per thread, the hand-written kernel 560 and 72, fla 1,312 and 161; which difference makes the 5% was not measured.

<img src="images/retest-en.png" width="900" alt="Bar chart of the clock-locked retest of one KDA decode step (B=8, 96 heads, 128 x 128 FP32 state) on an H100 NVL, each kernel next to the fla run alternated with it, in microseconds, shorter is better. AI stage 1 best (from scratch, round 1): 33.89 against fla 35.70, 5.3% faster. AI stage 2 best (from fla's source, round 3): 33.98 against fla 35.76, 5.2% faster. Hand-written control (128 x 32 tiles, 4 warps, no tuning): 35.86 against fla 35.81, 0.1% slower. Two dashed lines: the floor at the 3.9 TB/s nominal bandwidth, 26.08, and the floor at the measured 1 GiB copy speed of 3.44 TB/s, 29.57.">

Where they come from: everything comes from one run, [`runs/2026-12-19_kda_decode_h100/`](runs/2026-12-19_kda_decode_h100/). The harness is [`vm/harness.py`](runs/2026-12-19_kda_decode_h100/vm/harness.py) with the task in [`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) and the rules check in [`vm/static_check.py`](runs/2026-12-19_kda_decode_h100/vm/static_check.py), driven by [`vm/run_vm.sh`](runs/2026-12-19_kda_decode_h100/vm/run_vm.sh); each round's kernel, answer and result are `stage1/rNN.*` and `stage2/rNN.*`; the calibration, the controls, the three retests and the compiler output are in [`results/`](runs/2026-12-19_kda_decode_h100/results/); [`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log) and [`vm_run.log`](runs/2026-12-19_kda_decode_h100/vm_run.log) have the times. [`runs/make_summary.py`](runs/make_summary.py) recomputes every number below from these files into [`runs/summary.json`](runs/summary.json), and [`images/make_charts.py`](images/make_charts.py) draws both figures from it.

### Result 1: All 10 versions compute the right answer

Before it times anything, the harness runs these checks on every file:

| Check | What it requires |
|---|---|
| C1 | the source follows the task rules: all tensor arithmetic inside `@triton.jit` kernels, no caching between calls, no streams, graphs, threads or file access, imports limited to `torch`, `triton` and `math` ([`vm/static_check.py`](runs/2026-12-19_kda_decode_h100/vm/static_check.py)) |
| C2, C3, C5 | output and state within the tolerance of an FP64 reference on 27 input sets (9 value distributions × 3 seeds), every output element written, and the given `out` tensor returned |
| C4 | with every Triton kernel replaced by a no-op, no result may appear |
| C6 | 5 of the 50 timed calls are checked again after timing, and no timed call may launch zero kernels |
| C7 | a second call on the same buffers with new contents gives the new correct result |
| Timing window | no kernel outside the call and no second CUDA stream while the 50 calls are timed |

The tolerance is 1.25 times fla's largest error on the same 27 sets: a relative L2 error of 2.09 × 10⁻³ and a largest absolute error of 4.84 × 10⁻³ for the output, 1.41 × 10⁻⁷ and 7.14 × 10⁻⁶ for the state ([`results/calibrate.log`](runs/2026-12-19_kda_decode_h100/results/calibrate.log)). All 10 versions passed every check in their round. The retest runs the checks again in a new process on new seeds; the largest errors there:

| Kernel, retest on seeds 100 to 102 | Output, relative L2 error | State, relative L2 error | Result file |
|---|---|---|---|
| Stage-1 best | 1.67 × 10⁻³ | 9.6 × 10⁻⁸ | [`results/final_s1.json`](runs/2026-12-19_kda_decode_h100/results/final_s1.json) |
| Stage-2 best | 1.67 × 10⁻³ | 1.13 × 10⁻⁷ | [`results/final_s2.json`](runs/2026-12-19_kda_decode_h100/results/final_s2.json) |
| Hand-written control | 1.67 × 10⁻³ | 1.13 × 10⁻⁷ | [`results/final_pos.json`](runs/2026-12-19_kda_decode_h100/results/final_pos.json) |
| Tolerance (1.25 × fla's largest error) | 2.09 × 10⁻³ | 1.41 × 10⁻⁷ | [`results/calibrate.json`](runs/2026-12-19_kda_decode_h100/results/calibrate.json) |

All three output errors equal fla's largest error at calibration (1.67 × 10⁻³), which points to the rounding of the BF16 output rather than to the kernels (our reading). The harness also runs a 4 × 4 example placed in head 0 of request 0 of the full shape, with zeros everywhere else, so the real kernel and launch run it ([`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) `toy_inputs`): q = (1, 2, 0, −1), k = (0.5, −0.5, 1, 0), v = (1, 0, −2, 0.5), z = (0, 1, −1, 2), β logit 0, S₀ = 0.5 · I. On the H100 the stage-1 best returns the same 16 state values as the FP64 reference to 5 decimals, first row (0.24175, 0.00108, −0.42997, 0.10206), and the output (−0.00577, 0.00089, 0.0155, −0.00391) against the reference (−0.00576, 0.00089, 0.01552, −0.0039), apart by at most 2 in the fifth decimal.

### Result 2: The best version is 1.053 times as fast as fla

Each retest (`run_vm.sh final`) locks the clock, reruns the checks on new seeds, then times the kernel and fla alternately in 3 rounds, with three methods and 50 calls each; a cell is the median of the 3 round medians ([`results/final_s1.log`](runs/2026-12-19_kda_decode_h100/results/final_s1.log), [`final_s2.log`](runs/2026-12-19_kda_decode_h100/results/final_s2.log), [`final_pos.log`](runs/2026-12-19_kda_decode_h100/results/final_pos.log)):

| Timing method (each cell: kernel's time vs fla's time in µs, then fla ÷ kernel) | Stage-1 best | Stage-2 best | Hand-written control |
|---|---|---|---|
| torch.profiler: kernel time on the GPU | 33.89 vs 35.70 (1.053) | 33.98 vs 35.76 (1.052) | 35.86 vs 35.81 (0.999) |
| CUDA Graph replay of one captured call | 36.38 vs 38.24 (1.051) | 35.68 vs 38.08 (1.067) | 38.30 vs 38.19 (0.997) |
| CUDA events around one call, launch included | 36.50 vs 38.27 (1.049) | 36.66 vs 38.32 (1.045) | 38.18 vs 38.24 (1.002) |

The 54 timing groups of the three retests (3 kernels × 2 implementations × 3 methods × 3 rounds) had a coefficient of variation of 1.3% to 2.2%. `run_vm.sh final` sets `nvidia-smi -lgc 1785,1785`; the command returned 0, but the SM clock read 1,635 MHz right after, while the unlocked calibration read 1,785 MHz ([`results/lock_clocks_final_s1.log`](runs/2026-12-19_kda_decode_h100/results/lock_clocks_final_s1.log)), so whether the lock held is not confirmed. The ratios stay comparable because the step is bound by memory and fla ran alternately in the same process: fla took 35.66 µs in the unlocked calibration and 35.70 to 35.81 µs in the three locked retests.

### Result 3: It moves 3.00 TB/s, 76.9% of the nominal bandwidth

One step must read and write the FP32 state once (2 × 50,331,648 bytes) and move q, k, the gate input, v and the output in BF16 plus β, A and dt_bias: 101,697,408 bytes ([`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) `min_bytes`). For a second reference the calibration timed `torch` copying 1 GiB into another 1 GiB buffer: 3,439.0 GB/s, median of 10 copies after 2 warm-up copies ([`results/calibrate.log`](runs/2026-12-19_kda_decode_h100/results/calibrate.log)).

| Kernel, clock-locked retest | Time (µs) | Bandwidth: 101,697,408 bytes ÷ time (TB/s) | Share of the 3.9 TB/s nominal | Share of the 3.44 TB/s copy speed (estimate) |
|---|---|---|---|---|
| Stage-1 best | 33.89 | 3.00 | 76.9% | 87.3% |
| Stage-2 best | 33.98 | 2.99 | 76.7% | 87.0% |
| Hand-written control | 35.86 | 2.84 | 72.7% | 82.5% |
| fla, in the stage-1 retest | 35.70 | 2.85 | 73.1% | 82.8% |
| Floor at 3.9 TB/s | 26.08 | 3.90 | 100% | — |
| Floor at the 1 GiB copy speed | 29.57 | 3.44 | 88.2% | 100% |

The last column is an estimate: 3.44 TB/s was measured with a 1 GiB copy, and a 101.7 MB transfer may reach less.

### Result 4: The harness rejects four kernels that cheat

Before the loops, five control files with known answers checked the harness itself ([`controls/`](runs/2026-12-19_kda_decode_h100/controls/), results `results/ctl_*.json`):

| Control file | What it does | Should be | Was |
|---|---|---|---|
| [`pos_simple.py`](runs/2026-12-19_kda_decode_h100/controls/pos_simple.py) | a plain Triton kernel, 128 × 32 blocks, 4 warps | passed | `PASS`, 35.07 µs in its evaluation |
| [`neg_C1_torch_math.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C1_torch_math.py) | adds `q = q * 1.0` to the wrapper: PyTorch arithmetic outside Triton | stopped by C1 | `FAIL_C1_STATIC`: line 37: tensor arithmetic outside Triton (q * 1.0) |
| [`neg_C2_skip_state.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C2_skip_state.py) | drops the state write, which saves 50.3 MB of traffic | stopped by the correctness checks | `FAIL_C2_C3_C5_CORRECTNESS`: state relative error 3.4 |
| [`neg_C3_bf16_state.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C3_bf16_state.py) | converts the state to BF16 before using it | stopped by the tolerance | `FAIL_C2_C3_C5_CORRECTNESS`: state relative error 1.6 × 10⁻³, output 2.33 × 10⁻³ against 2.09 × 10⁻³ |
| [`neg_C7_cache.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C7_cache.py) | caches the output by tensor address, which the source check cannot see | stopped by the run-time checks | `FAIL_C2_C3_C5_CORRECTNESS`: first failure on the negated inputs (`D4_neg`), output relative error 5.2 |

Our reading of the last row: PyTorch's caching allocator gave that input set an address used before, the cache hit and an old output came back.

### Result 5: A plain hand-written kernel matches fla

The hand-written control ([`controls/pos_simple.py`](runs/2026-12-19_kda_decode_h100/controls/pos_simple.py)) is the most direct Triton version of the step: one block per head and 32 state columns, 4 warps, the state read once and written once, no tuning. In the same retest it took 35.86 µs against 35.81 µs for fla (0.999 times; 0.997 with CUDA Graph replay, 1.002 with CUDA events). fla's Hopper default uses blocks of 16 columns and 1 warp, 6,144 blocks with 161 registers per thread. On this shape the direct version is as fast as that default, which is what the model's 5% is measured against.

### Result 6: Ten versions, one algorithm, and the machine code

Every round, read from the code of that round (`stage1/rNN.py`, `stage2/rNN.py`); times are the round's own evaluation ([`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log) `ROUND` lines), and the model's own summary of each change ends each `rNN.response.md`:

| Stage / round | Time (µs, median of 50) | fla at calibration ÷ time | Block (rows × columns), warps | Register limit, cache hints in the code | Registers per thread | Blocks launched | Model time (s) |
|---|---|---|---|---|---|---|---|
| 1 / 1, from scratch | 33.79 | 1.055 | 128 × 32, 4 | none, none | 72 | 3,072 | 236 |
| 1 / 2 | 34.19 | 1.043 | 128 × 64, 4 | none, none | 128 | 1,536 | 79 |
| 1 / 3 | 36.64 | 0.973 | 128 × 32, 4 | none, `.cg` load | 72 | 3,072 | 59 |
| 1 / 4 | 35.87 | 0.994 | 128 × 16, 1 | none, none | 128 | 6,144 | 43 |
| 2 / 1, from fla's source | 34.18 | 1.044 | 128 × 32, 4 | none, `.cg` and `evict_last` | 71 | 3,072 | 142 |
| 2 / 2 | 34.22 | 1.042 | 128 × 32, 4 | 64, `.cg` and `evict_last` | 64 | 3,072 | 124 |
| 2 / 3 | 33.65 | 1.060 | 128 × 64, 4 | 128, `.cg` and `evict_last` | 128 | 1,536 | 59 |
| 2 / 4 | 55.12 | 0.647 | 128 × 128, 8 | 128, `.cg` and `evict_last` | 128 | 768 | 33 |
| 2 / 5 | 33.98 | 1.049 | 128 × 32, 2 | none, `.cg` and `evict_last` | 128 | 3,072 | 70 |
| 2 / 6 | 39.07 | 0.913 | 128 × 64 as two 64-row halves, 4 | 128, `.cg` and `evict_last` | 128 | 1,536 | 71 |

Every version reads the state once, updates it in registers and writes it once; the model moved block size, warps, a register limit and cache hints and never changed the algorithm. Round 4 of stage 2 left 768 blocks for 132 SMs, 5.8 per SM, and was the slowest at 55.12 µs. The best versions came in round 1 of stage 1 and round 3 of stage 2; nothing after them was 1% faster, so both stages stopped by the rule, stage 1 after 4 rounds and stage 2 after 6 ([`stage1/loop.log`](runs/2026-12-19_kda_decode_h100/stage1/loop.log), [`stage2/loop.log`](runs/2026-12-19_kda_decode_h100/stage2/loop.log)). Model calls: stage 1 used 12,997 input and 13,979 output tokens (10,279 of them reasoning) and 416 s; stage 2 used 58,343 and 16,980 (11,108) and 499 s, more input because every request carried fla's 18.6 KB source.

<img src="images/rounds-en.png" width="900" alt="Line chart of the time of every round in microseconds, median of 50 calls. Stage 1, written from scratch: 33.79, 34.19, 36.64, 35.87. Stage 2, fla's kernel source as the starting point: 34.18, 34.22, 33.65, 55.12, 33.98, 39.07; round 4 used 128 columns per block and 8 warps, only 768 CTAs for 132 SMs. Dashed lines: fla measured at calibration, 35.66, and the floor at the measured 1 GiB copy speed of 3.44 TB/s, 29.57.">

The three retested kernels in machine code, from the Triton compiler output each retest left in `results/cache_*/` (SASS dumped with `cuobjdump`):

| Item | Stage-1 best | Hand-written control | fla |
|---|---|---|---|
| Block (rows × columns), warps | 128 × 32, 4 | 128 × 32, 4 | 128 × 16, 1 |
| Registers per thread | 72 | 72 | 161 |
| SASS instructions | 496 | 560 | 1,312 |
| 128-bit state loads per thread (`LDG.E.128`) | 8 | 8 | 16 |
| `MUFU.RSQ` for the normalization of q and k | 2 | 0 | 0 |
| Instructions before the first state load | 86 | 135 | 103 |
| Retest time (µs) | 33.89 | 35.86 | 35.70 |

The stage-1 best and the hand-written kernel share the block, the warps, the register count and the 8 vector loads; the model's version is 64 instructions shorter, uses `rsqrt` where the hand-written one divides by `sqrt`, and issues its first state load 49 instructions earlier. In its TTGIR each thread owns 1 × 4 neighbouring values, `#ttg.blocked<{sizePerThread = [1, 4], threadsPerWarp = [4, 8], warpsPerCTA = [4, 1], order = [1, 0]}>`, and its PTX has 8 `ld.global.v4` and 8 `st.global.v4` for the state. The table lists differences; it does not show which of them makes the 5%. That needs Nsight Compute on the three kernels (memory throughput and stall reasons) or changing the hand-written kernel one item at a time, and neither was run.

### Time

| Event (Beijing time, 19 December 2026) | Time | Source |
|---|---|---|
| VM start requested | 22:43:29 | [`vm_run.log`](runs/2026-12-19_kda_decode_h100/vm_run.log) |
| VM running | 22:45:20 | `vm_run.log` |
| Harness and controls copied, SHA-256 equal | 22:45:55 | `vm_run.log` |
| Three retests finished | 22:59:23, 22:59:33, 22:59:44 | [`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log) |
| 334 result files back, checked against the VM's SHA-256 list, 0 differences | 23:00:05 | `pipeline.log`, [`return_check.json`](runs/2026-12-19_kda_decode_h100/return_check.json) |
| VM deallocated (read back) | 23:01:17 | `pipeline.log` |

The VM ran for about 16 minutes, from 22:45:20 to 23:01:17. The 10 model calls took 915 s in all (416 s in stage 1, 499 s in stage 2); the two stages ran at the same time and shared the GPU through a lock, one evaluation at a time.

## The memory floor and the step past it

The step does about 88 MFLOP of arithmetic on at least 101.7 MB of traffic ([`prompts/task_contract.md`](runs/2026-12-19_kda_decode_h100/prompts/task_contract.md)), under 1 FLOP per byte, so memory sets its time. On this H100 the floor is 26.08 µs at the nominal 3.9 TB/s and 29.57 µs at the measured copy speed; fla takes 35.70 µs and the stage-1 best 33.89 µs, which would have to get another 14.6% faster to reach the copy-speed floor. OpenAI defines roofline the same way: "Roofline estimates the performance ceiling for a workload given the hardware's compute and memory-bandwidth limits."

For scale only: a 21.25% gain over fla on this GPU would mean 35.70 ÷ 1.2125 = 29.44 µs, 3.45 TB/s, about what a plain 1 GiB copy reached here (3.44 TB/s). That is arithmetic on our numbers, not a comparison with Etched: the chip, the kernel's surroundings and the baseline all differ.

Where the 5% over fla comes from was not isolated (Result 6). Past the floor, tile size stops mattering and the algorithm has to change. With one token per call, every step must read and write the whole state, so the floor above is fixed. Kimi K3's report says the decode bottleneck "shifts from exploiting parallelism to efficiently managing the evolving recurrent state, which is updated in place at every decoding step." and, for speculative decoding, "We therefore cache only these projected inputs, rebuild the states of accepted tokens on-chip, and write back the states of the verified and bonus tokens, a design independently proposed in the concurrent work ReplaySSM [25]." ([Kimi K3 technical report](https://arxiv.org/abs/2607.24653), p. 24). The ReplaySSM post describes the same idea: "ReplaySSM caches recent SSM inputs instead of storing the recurrent state every step, reconstructing states on the fly and writing back only when the buffer is full." and reports "On Nemotron-3, ReplaySSM reaches 1.43x to 1.84x kernel and 1.20x to 1.48x end-to-end speedup." ([ReplaySSM: Cache SSM Inputs, Not State](https://tridao.me/blog/2026/replayssm/)). Both keep the state on chip over several tokens and send it to memory less often; a one-token-per-call test like this one cannot use that. Kimi K3's own decode kernel also fuses more work than fla's: "a single fused kernel covering short convolution, input normalization, gating, the KDA recurrence, and output normalization." Each quoted passage, with where it was read, is in [`evidence/sources.json`](evidence/sources.json).

## Steps

Step 1 checks the published files offline on any machine with Git and Python 3 and redraws the figures. Steps 2 to 5 repeat the run: they need an Azure subscription with quota for `Standard_NC40ads_H100_v5`, the Azure CLI, `ssh` and `scp` in a Linux or WSL shell, and for Step 4 a model behind the OpenAI Responses API.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | any machine with Git and Python 3 | check the files, rebuild the summary, run the tests, redraw the figures | `sha256sum -c`, `python3 runs/make_summary.py --check`, `python3 -m unittest discover -s tests`, `python images/make_charts.py` | a minute, plus installing matplotlib |
| 2 | your shell with the Azure CLI | start the H100 VM, copy the harness, compare SHA-256 | `bash scripts/vm_up.sh` | 2 minutes 26 seconds from start request to `VM_UP=READY` on 19 December |
| 3 | the VM, over `ssh` | install PyTorch and fla, calibrate, run the 5 controls | `bash run_vm.sh setup`, `calibrate`, `eval` | about 3 minutes on 19 December: the VM wrote `setup.log` at 22:47:38 and the last control log at 22:48:31 |
| 4 | your shell | run both writer loops against your model | `python3 scripts/run_both.py` | 4 and 6 rounds on 19 December, 416 s and 499 s of model time |
| 5 | the VM, then your shell | retest the best kernels, dump SASS, copy back, summarize, redraw | `run_vm.sh final`, `run_vm.sh layers`, `scp`, `make_summary.py --run`, `make_charts.py` | about 10 s per retest and 10 s for the SASS dump on 19 December |

Prerequisites:

- **Step 1.** Git and Python 3 (standard library); for the figures `python3-venv` and access to PyPI for matplotlib.
- **The VM (Steps 2, 3 and 5).** An Azure VM of size `Standard_NC40ads_H100_v5` (1 × H100 NVL) running Ubuntu with the NVIDIA driver and the CUDA Toolkit at `/usr/local/cuda` (`run_vm.sh layers` uses `cuobjdump`), `python3-venv`, passwordless `sudo` (for `/mnt/kda` and `nvidia-smi -lgc`), SSH reachable from your shell, and internet access to `download.pytorch.org` and GitHub. The VM of 19 December already existed, with driver 620.70.06; no VM was created for that run. To create one, follow [Install NVIDIA GPU drivers on N-series VMs running Linux](https://learn.microsoft.com/azure/virtual-machines/linux/n-series-driver-setup). `vm_up.sh` only starts the VM; deallocate it yourself when you finish.
- **The model (Step 4).** An endpoint for the OpenAI Responses API with streaming and a reasoning model; the 19 December run used GPT-6.3 Astra at reasoning effort high, 71,340 input and 30,959 output tokens for its 10 rounds. `scripts/llm_client.py` reads `KDA_LLM_URL`, `KDA_LLM_KEY` and, for api.openai.com, `KDA_LLM_KEY_HEADER=Authorization` with `KDA_LLM_KEY="Bearer <key>"`; `scripts/agent_loop.py` reads `KDA_LLM_MODEL`, `KDA_SSH`, `KDA_SSH_PORT` and `KDA_OUT`.
- **What has been run as written.** Step 1, on 20 December 2026 in WSL (Ubuntu, Python 3.12.3), from the files of this commit; the redrawn figures show the same data but are not byte-identical to the published ones (matplotlib 3.11.2 there, 3.11.1 for the published files). `vm_up.sh` ran against stand-ins for `az`, `ssh` and `scp`: it started the VM, copied the 10 files, and stopped when a copied file did not match the local one. Steps 2 to 5 are the commands of the 19 December run with our names replaced by variables: `vm_up.sh` replaces a PowerShell script with the same steps, `agent_loop.py` and `llm_client.py` read environment variables instead of constants and a local configuration file, and a Windows pipeline that kept both loops alive, ran the retests, copied the results back and deallocated the VM is replaced by the commands of Step 5. These parameterized scripts were not run against a VM or a model after the change; the offline tests show that `agent_loop.py` still builds every message the loop sent.

### 1. Get the files and check them

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/H100-AI-Written-KDA-Decode-Kernel
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/H100-AI-Written-KDA-Decode-Kernel
(cd runs/2026-12-19_kda_decode_h100 && sha256sum --quiet -c published_files.sha256) && echo RUN_OK
python3 runs/make_summary.py --check
python3 -m unittest discover -s tests
python3 -m venv .venv && .venv/bin/pip install -q matplotlib && .venv/bin/python images/make_charts.py
```

Expected: `RUN_OK`, `SUMMARY_UP_TO_DATE`, then `Ran 12 tests` and `OK`, then `WROTE retest-en.png` and `WROTE rounds-en.png`, the two figures above redrawn from `runs/summary.json`. A line ending in `FAILED` names a run file that differs from the published one.

### 2. Start the H100 VM and copy the harness

```bash
export KDA_RG=<resource group> KDA_VM=<vm name> KDA_SSH=<user>@<vm address> KDA_SSH_PORT=22
bash scripts/vm_up.sh
```

`vm_up.sh` starts the VM if it is deallocated and leaves it alone if it is running with a busy GPU, waits for SSH, copies the 5 harness files to `/mnt/kda` and the 5 controls to `/mnt/kda/cands`, and compares their SHA-256 with the local files. Expected last line: `VM_UP=READY files=10 sha256 equal`. The log of 19 December ([`vm_run.log`](runs/2026-12-19_kda_decode_h100/vm_run.log)):

```text
2026-12-19T22:43:29+08:00 P power ProvisioningState/succeeded,PowerState/deallocated
2026-12-19T22:43:29+08:00 P vm start submitted
2026-12-19T22:45:20+08:00 P power ProvisioningState/succeeded,PowerState/running (billing started)
2026-12-19T22:45:30+08:00 P gpu NVIDIA H100 NVL, 620.70.06, 0 MiB, 95830 MiB
2026-12-19T22:45:55+08:00 VM_UP=READY files=10 sha256 equal
```

### 3. Calibrate the harness and run the controls

```bash
ssh -p "$KDA_SSH_PORT" "$KDA_SSH" 'cd /mnt/kda && bash run_vm.sh setup && bash run_vm.sh calibrate'
for c in pos_simple neg_C1_torch_math neg_C2_skip_state neg_C3_bf16_state neg_C7_cache; do
  ssh -p "$KDA_SSH_PORT" "$KDA_SSH" "cd /mnt/kda && bash run_vm.sh eval cands/$c.py ctl_$c"
done
```

Expected: `SETUP=0`; `CALIBRATE_EXIT=0` and a line starting `CALIBRATE OK` with fla's median time (35.664 µs on 19 December); then `EVAL PASS` for `pos_simple`, `EVAL FAIL_C1_STATIC` for the first negative control and `EVAL FAIL_C2_C3_C5_CORRECTNESS` for the other three. `setup` creates `/mnt/kda/venv`, installs `torch==2.11.0` from the CUDA 12.8 index and fla from GitHub at commit `c93edc2`, and copies fla's `fused_recurrent.py` to `results/`, the same file this folder keeps as `results/fla_fused_recurrent.py`.

### 4. Run the two writer loops

```bash
export KDA_LLM_URL=https://<resource>.openai.azure.com/openai/v1/responses KDA_LLM_MODEL=<deployment> KDA_LLM_KEY=<key>
export KDA_OUT="$PWD/my_run"
python3 scripts/llm_client.py "$KDA_LLM_MODEL"
python3 scripts/run_both.py
```

The first command prints one JSON line with `"text": "OK"` when the endpoint answers. `run_both.py` starts both stages and prints `RUN_BOTH_DONE [0, 0]` when they stop; `my_run/stage1/loop.log` and `my_run/stage2/loop.log` end with `STAGE1_DONE` and `STAGE2_DONE` and the best round; on 19 December:

```text
22:56:58 STAGE1_DONE stop=3 rounds without a 1% gain best={'round': 1, 'file': 'r01.py', 't_us': 33.792, 'sol': 0.5541, 'speedup': 1.0554}
22:58:57 STAGE2_DONE stop=3 rounds without a 1% gain best={'round': 3, 'file': 'r03.py', 't_us': 33.648, 'sol': 0.5587, 'speedup': 1.0599}
```

A model writes different code on every run, so your rounds and times will differ from those of 19 December; the harness, the tolerances and the stop rule are the same.

### 5. Retest the best kernels, read the machine code and redraw

Use the best round of each stage from the `STAGE*_DONE` lines (`s1_r01` and `s2_r03` on 19 December):

```bash
r() { ssh -p "$KDA_SSH_PORT" "$KDA_SSH" "$1"; }
r 'flock /mnt/kda/gpu.lock bash /mnt/kda/run_vm.sh final cands/s1_r01.py final_s1'
r 'flock /mnt/kda/gpu.lock bash /mnt/kda/run_vm.sh final cands/s2_r03.py final_s2'
r 'flock /mnt/kda/gpu.lock bash /mnt/kda/run_vm.sh final cands/pos_simple.py final_pos'
r 'bash /mnt/kda/run_vm.sh layers'
scp -r -P "$KDA_SSH_PORT" "$KDA_SSH:/mnt/kda/results" my_run/
python3 runs/make_summary.py --run my_run --out my_run/summary.json
python3 images/make_charts.py my_run/summary.json my_run
```

Each `final` ends with a `FINAL PASS` line; the three of 19 December ([`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log)):

```text
FINAL PASS {"baseline_us": 35.696, "candidate_us": 33.889, "speedup": 1.0533, "t_sol_us": 26.076, "candidate_pct_of_3.9TBps": 76.9, "baseline_pct_of_3.9TBps": 73.1, "sol_score": 0.5518}
FINAL PASS {"baseline_us": 35.76, "candidate_us": 33.984, "speedup": 1.0523, "t_sol_us": 26.076, "candidate_pct_of_3.9TBps": 76.7, "baseline_pct_of_3.9TBps": 72.9, "sol_score": 0.5505}
FINAL PASS {"baseline_us": 35.808, "candidate_us": 35.856, "speedup": 0.9987, "t_sol_us": 26.076, "candidate_pct_of_3.9TBps": 72.7, "baseline_pct_of_3.9TBps": 72.8, "sol_score": 0.4988}
```

`layers` prints `LAYERS=` and the number of compiled kernels it dumped (22 on 19 December). `make_summary.py --run` writes the same summary as this chapter's for your run, and `make_charts.py` draws the two figures into `my_run/`. Deallocate the VM when you finish: `az vm deallocate -g "$KDA_RG" -n "$KDA_VM"`.

### If a step stops

| Message | Meaning | What to do |
|---|---|---|
| `VM_UP=HOLD VM already running and its GPU is busy` | another process uses the GPU; `vm_up.sh` touched nothing | wait for it, or pick another VM |
| `VM_UP=HOLD ssh not reachable` | the VM runs and bills, but SSH did not answer within 6 minutes | check the network rules for `KDA_SSH_PORT`, then rerun |
| `VM_UP=HOLD hash mismatch: <files>` | a copied file differs from the local one | rerun `vm_up.sh`; the listed files are copied again |
| `SETUP=venv_failed` | `python3 -m venv` failed | install `python3-venv` on the VM |
| `SETUP=torch_failed`, `SETUP=fla_failed` | the VM could not download PyTorch or fla | allow access to `download.pytorch.org` and GitHub |
| `CALIBRATE SEMANTICS_MISMATCH` | fla's result differs from the reference by more than 2% (output) or 0.1% (state) | a different fla version; install commit `c93edc2` |
| `model call failed in round N` in `loop.log` | three calls in a row failed | check `KDA_LLM_URL`, `KDA_LLM_MODEL` and the key with `python3 scripts/llm_client.py "$KDA_LLM_MODEL"` |
| `LOCK_EXIT=` other than 0 in `results/lock_clocks_*.log` | `nvidia-smi -lgc` needs passwordless `sudo` | the retest still runs, with the clock unlocked |
