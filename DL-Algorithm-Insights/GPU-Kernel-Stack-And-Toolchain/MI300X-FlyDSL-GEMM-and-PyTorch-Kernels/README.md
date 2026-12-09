# One Matrix Multiply on an Azure MI300X: FlyDSL GEMM v0 to v2, the hipBLASLt Kernel Behind PyTorch, a Decoder Layer and the Registers, Measured

[![Hardware](https://img.shields.io/badge/hardware-Azure%20ND96isr%20MI300X%20v5%20%C2%B7%208%C3%97%20MI300X-0078D4)](#purpose)
[![Runs](https://img.shields.io/badge/runs-5%20%C2%B7%207%E2%80%938%20Dec%202026-0078D4)](#results)
[![Stack](https://img.shields.io/badge/stack-ROCm%207.2.4%20%C2%B7%20PyTorch%202.14.1%20%C2%B7%20FlyDSL%200.5.5%20%C2%B7%20hipBLASLt-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-hub%20unittest-0078D4)](../docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md) · part of [GPU Kernel Stack and Toolchain](../README.md)

## Purpose

A matrix multiply is most of the GPU time of a transformer layer, and on an AMD Instinct MI300X it can come from two places: a library kernel that PyTorch picks (hipBLASLt) or a kernel you write yourself, for example in FlyDSL, AMD's Python kernel language. Tutorials show a kernel getting faster step by step; they rarely show which kernel PyTorch actually launches, where the work lands among the GPU's 304 compute units, or whether a hand-tuned kernel still wins inside a real model layer. This chapter takes one small multiply through every layer on one Azure MI300X VM, from the Python line down to the registers of one GPU wave, and measures the public FlyDSL tutorial `tingqli/gfx942-flydsl-tutorials` (MIT license, commit `024cc58c`) at its full size.

The running example is `C = A·Bᵀ` with `M = N = K = 32` in bfloat16, where row `m` of `A` is all `m + 1` and row `n` of `B` is all `n + 1`, so `C[m, n] = 32 × (m + 1) × (n + 1)` and `C[3, 5] = 32 × 4 × 6 = 768`. Six questions:

1. Does the tutorial's first kernel (v0) produce 768 on the MI300X, and what does its Python become on the way to machine code? See [Result 1](#result-1-the-example-prints-7680-and-one-mfma-instruction-travels-through-18-files).
2. Which operator and which kernel does PyTorch run for the same multiply, and where does that kernel come from? See [Result 2](#result-2-pytorch-runs-a-hipblaslt-kernel-picked-from-a-lazy-loaded-code-object).
3. At the tutorial's full size, how far do v0, v1 and v2 get against PyTorch, and what limits them? See [Result 3](#result-3-at-8192--9728--8192-v2-reaches-6595-tflops-and-the-clock-drops-to-1270-mhz).
4. Where do the workgroups land on the 304 compute units, and what happens when there is one too many? See [Result 4](#result-4-one-64-kb-workgroup-per-compute-unit-so-workgroup-305-waits-a-full-round).
5. In a real decoder layer, how much time is matrix multiply, and does the tutorial's v2 speed up the layer? See [Result 5](#result-5-in-a-qwen25-7b-layer-matrix-multiplies-take-75-of-gpu-time-and-tutorial-v2-makes-the-layer-slower).
6. Can a debugger stop a GPU wave on this VM and show 768 being formed in a register? See [Result 6](#result-6-rocgdb-single-steps-the-v0-wave-and-lane-5-goes-384--768).

The answers are under [Results](#results) with links to each run's files; [Steps](#steps) run the offline checks and repeat each run on an MI300X VM.

<img src="images/mi300x-test-setup.svg" width="900" alt="Test setup of the MI300X chapter. One Azure Standard_ND96isr_MI300X_v5 Spot VM in West US with the ubuntu-hpc 2404-rocm image runs the container rocm/dev-ubuntu-24.04:7.2.4-complete with torch 2.14.1+rocm7.2, flydsl 0.5.5 and the tutorial at commit 024cc58c. Four paths lead to GPU 0, an AMD Instinct MI300X VF with 8 XCDs of 38 compute units each: the FlyDSL GEMM tutorial v0 to v2 (Python kernel, 18 MLIR and LLVM files, gfx942 machine code, hipModuleLaunchKernel); PyTorch nn.Linear (aten::linear, aten::matmul, aten::mm, hipBLASLt with a lazily loaded code object, hipExtModuleLaunchKernel); layer 0 of Qwen2.5-7B-Instruct; and rocgdb single-stepping one wave. Tools on the VM: torch.profiler, rocprofv3, amd-smi, a workgroup placement probe, strace, gdb and rocgdb.">

What the figure shows: the four paths the runs of 7 and 8 December 2026 took to the same GPU and the tools that recorded them. It is an original diagram drawn for this chapter; names and counts come from the run files linked under Results.

Six things to know before you start:

- **Where it ran.** Five runs on 7 and 8 December 2026 on one Azure `Standard_ND96isr_MI300X_v5` Spot VM in West US (8 × AMD Instinct MI300X; inside the VM each GPU reports itself as `AMD Instinct MI300X VF`, gfx942), image `ubuntu-hpc` `2404-rocm`, container `rocm/dev-ubuntu-24.04:7.2.4-complete`, `torch 2.14.1+rocm7.2` from `download.pytorch.org/whl/rocm7.2`, `flydsl 0.5.5`, and the tutorial at commit `024cc58ce2729fb0530d5a4a048413ce21e80387` with 35 files checked against [`expected_files.sha256`](runs/2026-12-07_flydsl_gemm_v0_to_v2/expected_files.sha256). Each run started the VM, ran in the container, copied the results back with SHA-256 checks and deallocated the VM.
- **What is ours and what is the tutorial's.** The kernels v0, v1 and v2 and `bench.py` belong to the tutorial (MIT license, copyright tingqli); the tutorial's numbers quoted here come from its file `slides/data/bench.txt`. The example programs, the placement probe, the decoder-layer and debugger scripts and every measured number are ours. Nothing here states AMD's position.
- **What a number means.** Tutorial kernels are timed with the tutorial's own `bench.timeit` (5 warm-up calls, median of 50, HIP events) and checked with its `allclose(atol=1e-5, rtol=1e-5)`; TFLOPS = `2 × M × N × K` ÷ time. Small examples are checked bit for bit with `torch.equal`. GPU 0 ran the timed benchmark alone after the other steps had finished.
- **Some program output is in Chinese.** The runs were made for a Chinese video series, and several scripts print Chinese labels; the tables here translate what they quote.
- **What changed in the run files.** The VM's host name in [`out_round3/progress.log`](runs/2026-12-08_registers_with_rocgdb/out_round3/progress.log) is replaced by `mi300x-vm`, and the local path in the `file` field of the two `isa_stats_*.json` files is cut to the file name; the compiled placement probe is left out, because step 4 builds it from [`cta_probe.hip`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cta_probe.hip). Nothing else was edited.
- **Not covered.** An H100 against MI300X comparison (the [H100 chapter](../H100-PyTorch-Operator-to-Kernel/README.md) measures a different, memory-bound model), FP8 kernels, several GPUs, and the tutorial's instruction-level ATT traces, which failed in the 7 December run (`att_v2` exited with code 1 in [`out/steps.tsv`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/steps.tsv)).

## Results

Six results, in the order of the work:

1. [The example prints 768.0, and one MFMA instruction travels through 18 files](#result-1-the-example-prints-7680-and-one-mfma-instruction-travels-through-18-files): the 22-line FlyDSL program prints `C[3,5] = 768.0` and `same as torch: True`; its kernel is 1 workgroup of 64 threads and 43 machine instructions, 8 of them `v_mfma_f32_16x16x16_bf16`.
2. [PyTorch runs a hipBLASLt kernel picked from a lazy-loaded code object](#result-2-pytorch-runs-a-hipblaslt-kernel-picked-from-a-lazy-loaded-code-object): `nn.Linear` goes `aten::linear` → `aten::matmul` → `aten::mm` → `hipExtModuleLaunchKernel` → a `…MT16x16x256…` kernel in 4 workgroups; at 8192 × 9728 × 8192 an `…MT256x224x64…` kernel in 1,406 workgroups takes 2,064.4 µs (632.5 TFLOPS); its code object holds 412 kernels.
3. [At 8192 × 9728 × 8192, v2 reaches 659.5 TFLOPS and the clock drops to 1,270 MHz](#result-3-at-8192--9728--8192-v2-reaches-6595-tflops-and-the-clock-drops-to-1270-mhz): over 3 runs v0 (128 × 128 blocks) reaches 371.0 TFLOPS, v1 447.1, v2 659.5 and PyTorch 631.2; under 12 seconds of sustained v2 the GPU stays at 750 W and its clock settles at 1,270 MHz, against 1,410 MHz for v0.
4. [One 64 KB workgroup per compute unit, so workgroup 305 waits a full round](#result-4-one-64-kb-workgroup-per-compute-unit-so-workgroup-305-waits-a-full-round): 304 workgroups finish in 201.2 µs and 323 need 402.2 µs; at the matching v2 shapes the multiply takes 537.2 µs at 304 workgroups and 910.1 µs at 323; workgroup `i` lands on XCD `(i + 6) mod 8` in every probe.
5. [In a Qwen2.5-7B layer, matrix multiplies take 75% of GPU time, and tutorial v2 makes the layer slower](#result-5-in-a-qwen25-7b-layer-matrix-multiplies-take-75-of-gpu-time-and-tutorial-v2-makes-the-layer-slower): at 2,048 tokens the 7 projections take 68.0% + 7.0% of the layer's GPU time; with all 7 on tutorial v2 the layer takes 3,463.0 µs instead of 2,487.0 µs.
6. [rocgdb single-steps the v0 wave, and lane 5 goes 384 → 768](#result-6-rocgdb-single-steps-the-v0-wave-and-lane-5-goes-384--768): the debugger stopped the one wave of the v0 kernel, stepped all 43 instructions and read accumulator `a3` of lane 5 as 384 after instruction 17 and 768 after instruction 22, stored at `C` + 404 bytes; the hipBLASLt kernel, which has no debug information, never stopped.

Where they come from: every run has its own folder under [`runs/`](runs/) with the scripts exactly as they ran and their raw output. Results 1, 3 and 4 come from the run of 7 December afternoon ([`runs/2026-12-07_flydsl_gemm_v0_to_v2/`](runs/2026-12-07_flydsl_gemm_v0_to_v2/): the examples [`example_32x32x32.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_32x32x32.py) and [`example_256x256x192.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_256x256x192.py), the probe [`cta_probe.hip`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cta_probe.hip), [`shape_scan.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/shape_scan.py), raw output in `out/` and the summaries in `analysis/`, written by the `*_summary.py`, `probe_analyze.py`, `ir_layers.py` and `isa_summary.py` scripts of the same folder). Result 2 comes from the runs of 7 December evening ([`runs/2026-12-07_pytorch_operator_and_kernel/`](runs/2026-12-07_pytorch_operator_and_kernel/), [`analysis/op_chain.txt`](runs/2026-12-07_pytorch_operator_and_kernel/analysis/op_chain.txt)) and 8 December morning ([`runs/2026-12-08_pytorch_linear_down_to_isa/`](runs/2026-12-08_pytorch_linear_down_to_isa/): [`linear_768.py`](runs/2026-12-08_pytorch_linear_down_to_isa/linear_768.py), [`codeobj.py`](runs/2026-12-08_pytorch_linear_down_to_isa/codeobj.py)). Result 5 comes from [`runs/2026-12-08_qwen2_5_decoder_layer/`](runs/2026-12-08_qwen2_5_decoder_layer/) and Result 6 from [`runs/2026-12-08_registers_with_rocgdb/`](runs/2026-12-08_registers_with_rocgdb/), whose `out_round1` to `out_round3` folders keep the three rounds that day. Power times of every run are in [`runs/runs.json`](runs/runs.json).

### Result 1: The example prints 768.0, and one MFMA instruction travels through 18 files

[`example_32x32x32.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_32x32x32.py), run in the tutorial's `kernels/gemm` folder (its Chinese comments say: a multiply you can check by hand; row `m` of A is all `m + 1`; one 32 × 32 block, grid 1 × 1, one wave):

```python
import torch
import flydsl.compiler as flyc
import flydsl.expr as fx
from v0 import build_v0

M, N, K = 32, 32, 32
A = torch.arange(1, M + 1).repeat_interleave(K).view(M, K).to(torch.bfloat16).cuda()  # A 第 m 行全是 m+1
B = torch.arange(1, N + 1).repeat_interleave(K).view(N, K).to(torch.bfloat16).cuda()  # B 第 n 行全是 n+1
C = torch.zeros(M, N, dtype=torch.float32, device="cuda")

launcher = build_v0(32, 32, 1, M, N, K)  # 一块 32×32：网格 1×1，一个 wave
stream = torch.cuda.current_stream().cuda_stream
hints = {"opt_level": 2, "llvm_options": {"amdgpu-mfma-vgpr-form": False}}
compiled = flyc.compile[hints](launcher, A, B, C, fx.Stream(stream))
compiled(A, B, C, fx.Stream(stream))
torch.cuda.synchronize()

print("C[3,5] =", C[3, 5].item())  # 32 × 4 × 6 = 768
print("C[0,0] =", C[0, 0].item(), " C[31,31] =", C[31, 31].item())
print("same as torch:", torch.equal(C, A.float() @ B.float().T))
```

Its output on GPU 0 on 7 December ([`out/ex32.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/ex32.log)):

```text
C[3,5] = 768.0
C[0,0] = 32.0  C[31,31] = 32768.0
same as torch: True
```

Run again with `FLYDSL_DUMP_IR=1 FLYDSL_DEBUG_DUMP_ASM=1`, the compiler writes 18 files for the kernel `gemm_v0_0`, from `00_origin.mlir` to `17_final_isa.s` ([`out/dumps_ex32/gemm_v0_0/`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/dumps_ex32/gemm_v0_0/), counted in [`analysis/ex32_ir_layers.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/ex32_ir_layers.txt)). The same multiply-accumulate keeps its identity through them: `rocdl.mfma.f32.16x16x16bf16.1k` in the MLIR files, `@llvm.amdgcn.mfma.f32.16x16x16bf16.1k` in `16_llvm_ir.ll` and `v_mfma_f32_16x16x16_bf16` in `17_final_isa.s`. The kernel body ([`analysis/ex32_isa_body.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/ex32_isa_body.txt)) is 43 instructions: 4 × `global_load_dwordx4` for `A` and `B`, 8 × `v_mfma_f32_16x16x16_bf16` (four 16 × 16 output blocks, each in two steps of 16 along `K`), 16 × `global_store_dword` for `C`, and `s_endpgm`.

Our second example, [`example_256x256x192.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_256x256x192.py), runs the tutorial's three kernels on 256 × 256 × 192 (v0 with 128 × 128 blocks, so 4 workgroups; v1 and v2 with one 256 × 256 block); it printed `C[3,5] = 4608`, `C[255,255] = 12582912` and `same as torch: True` for all three ([`out/ex256.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/ex256.log)). Their machine code ([`analysis/ex256_isa_summary.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/ex256_isa_summary.txt)):

| Kernel at 256 × 256 × 192 | Instructions | `v_mfma` | LDS per workgroup | `s_barrier` | VGPRs | Threads per workgroup |
|---|---|---|---|---|---|---|
| v0 (128 × 128 block) | 1,332 | 128 | 0 | 0 | 328 | 64 |
| v1 (256 × 256 block, LDS) | 993 | 256 | 65,536 bytes | 2 | 336 | 256 |
| v2 (v1 plus a software pipeline) | 1,711 | 768 | 65,536 bytes | 6 | 492 | 256 |

### Result 2: PyTorch runs a hipBLASLt kernel picked from a lazy-loaded code object

The same 32 × 32 × 32 multiply written as `nn.Linear(32, 32, bias=False)` with the weight set to `B` ([`linear_768.py`](runs/2026-12-08_pytorch_linear_down_to_isa/linear_768.py)) printed `C[3,5] = 768.0`. torch.profiler on 7 December ([`analysis/op_chain.txt`](runs/2026-12-07_pytorch_operator_and_kernel/analysis/op_chain.txt)) and 8 December ([`out/trace32.log`](runs/2026-12-08_pytorch_linear_down_to_isa/out/trace32.log)):

| Call | Operators | Launch | Kernel | Workgroups × threads | Kernel time |
|---|---|---|---|---|---|
| `nn.Linear`, 32 × 32 × 32 | `aten::linear` → `aten::t`, `aten::matmul` → `aten::mm` | `hipExtModuleLaunchKernel` | `Cijk_Alik_Bljk_BBS_BH_Bias_HA_S_SAV_UserArgs_MT16x16x256_MI16x16x1_…_WG16_4_4` | 4 × 256 | 8.5 µs (7 December), 6.454 µs (8 December) |
| FlyDSL v0 on the same numbers | none | `hipModuleLaunchKernel` | `gemm_v0_0` | 1 × 64 | 3.4 µs |
| `F.linear`, 8192 × 9728 × 8192 | `aten::linear` → `aten::matmul` → `aten::mm` | `hipExtModuleLaunchKernel` | `…MT256x224x64_MI16x16x1_…_WG64_4_1` | 1,406 × 256 | median of 20: 2,064.4 µs, 632.5 TFLOPS |
| `torch.matmul(A, B.T)`, same size (the tutorial's `bench.py`) | `aten::matmul` → `aten::mm` | `hipExtModuleLaunchKernel` | same kernel | 1,406 × 256 | median of 20: 2,047.0 µs, 637.9 TFLOPS |

The profiler reports the hipBLASLt grids in work-items (1,024 and 359,936); divided by 256 threads they are 4 and 1,406 workgroups. rocprofv3 records the large kernel with 65,024 bytes of LDS, 120 VGPRs and 352 accumulation registers. The kernel name encodes its tile: `MT256x224x64` is a 256 × 224 output block with 64 along `K` per step, `MI16x16x1` the 16 × 16 matrix instruction, `BBS` bfloat16 inputs and outputs, as described in AMD's ROCm blog post "Reverse-Engineering hipBLASLt TensileLite Kernels".

Why hipBLASLt: this PyTorch build reports `torch.backends.cuda.preferred_blas_library()` = `_BlasBackend.Cublaslt`, which on ROCm is hipBLASLt (`torch 2.14.1+rocm7.2`, HIP `7.2.53211`). Down the stack on 8 December ([`out/codeobj32.log`](runs/2026-12-08_pytorch_linear_down_to_isa/out/codeobj32.log), [`out/gdb_launch.log`](runs/2026-12-08_pytorch_linear_down_to_isa/out/gdb_launch.log)):

- The call stack at `hipExtModuleLaunchKernel` has 24 frames from that function (`libamdhip64.so`) up to `torch::autograd::THPVariable_linear`, passing `TensileLite::hip::SolutionAdapter::launchKernel` and `runContractionProblem`.
- `strace` shows hipBLASLt opening 8 files for this call: `libhipblaslt.so` twice, the lazy-loading catalogs `TensileLibrary_lazy_gfx942.dat` and `TensileLiteLibrary_lazy_Mapping.dat`, `Kernels.so-000-gfx942.hsaco` (2,363 kernels, none of them ours), two `.dat` solution files and the compressed bundle `TensileLibrary_BB_BB_HA_Bias_SAV_UA_Type_BB_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx942.co` that holds the kernel ([`out/codeobj32/opened_files.txt`](runs/2026-12-08_pytorch_linear_down_to_isa/out/codeobj32/opened_files.txt)).
- Unbundled, that code object defines 412 kernels ([`analysis/kernel_symbols.txt`](runs/2026-12-08_pytorch_linear_down_to_isa/analysis/kernel_symbols.txt)). The `MT16x16x256` kernel is 2,641 instructions with 13 `v_mfma_f32_16x16x16_bf16`, the first at instruction 983; the `MT256x224x64` kernel is 53,713 instructions with 2,016 of them ([`analysis/isa_stats_MT16x16x256.json`](runs/2026-12-08_pytorch_linear_down_to_isa/analysis/isa_stats_MT16x16x256.json), [`analysis/isa_stats_MT256x224x64.json`](runs/2026-12-08_pytorch_linear_down_to_isa/analysis/isa_stats_MT256x224x64.json)).

### Result 3: At 8192 × 9728 × 8192, v2 reaches 659.5 TFLOPS and the clock drops to 1,270 MHz

The tutorial's `bench.py` picks `M, N, K = 8192, 9728, 8192` when the GPU has 304 compute units; bfloat16 inputs, float32 output for the tutorial kernels, bfloat16 for PyTorch. Three runs on GPU 0 alone ([`out/bench_run1.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/bench_run1.txt) to `bench_run3.txt`, summary [`analysis/bench_summary.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/bench_summary.txt)):

| Case (`bench.py` name) | Runs 1 / 2 / 3 (µs) | Median | TFLOPS | Correct | Tutorial's record (µs, TFLOPS) |
|---|---|---|---|---|---|
| `v0_64x64`: v0, 64 × 64 blocks | 8175.4 / 8181.1 / 8162.3 | 8175.4 µs | 159.7 | True | 8051.1, 162.2 |
| `v0_128x128`: v0, 128 × 128 blocks | 3518.9 / 3517.0 / 3519.1 | 3518.9 µs | 371.0 | True | 3862.7, 338.0 |
| `v0_ilp` | 3742.4 / 3721.6 / 3735.7 | 3735.7 µs | 349.5 | True | not recorded |
| `v0_preshuffle_noilp` | 2508.7 / 2520.8 / 2517.4 | 2517.4 µs | 518.7 | True | not recorded |
| `v0_preshuffle`: v0 with `B` pre-shuffled | 1971.3 / 1974.8 / 1969.5 | 1971.3 µs | 662.4 | True | not recorded |
| `v1`: 256 × 256 blocks through LDS | 2941.0 / 2920.4 / 2910.5 | 2920.4 µs | 447.1 | True | 2964.9, 440.4 |
| `v1_flyswz` | 2927.0 / 2934.2 / 2924.6 | 2927.0 µs | 446.1 | True | not recorded |
| `v2_nosched`: v2 without its instruction schedule | 2254.5 / 2254.6 / 2257.6 | 2254.6 µs | 579.1 | True | 2259.1, 578.0 |
| `v2`: v1 plus a software pipeline | 1975.2 / 1979.8 / 1981.0 | 1979.8 µs | 659.5 | True | 2013.1, 648.6 |
| `torch`: `torch.matmul`, hipBLASLt | 2050.0 / 2068.7 / 2068.4 | 2068.4 µs | 631.2 | not checked by `bench.py` | 2061.2, 633.4 |

Where the tutorial recorded the same case, our median is within 10% of its record; the largest gap is v0 with 128 × 128 blocks (371.0 against 338.0 TFLOPS). v0 with a pre-shuffled `B` matched v2 at this size (662.4 against 659.5 TFLOPS); the tutorial's record has no row for it.

Clock and power under sustained load ([`analysis/sustain_summary.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/sustain_summary.txt) and the `smi_sustain_*.txt` files of `amd-smi` sampling): each kernel ran back to back in blocks of 100 calls for about 12 seconds.

| Kernel | Blocks of 100 calls | Median per call | TFLOPS | XCD clock, median of samples at ≥ 90% activity | Socket power, median |
|---|---|---|---|---|---|
| v2 | 61 | 1,991.7 µs | 655.6 | 1,270 MHz | 750 W |
| PyTorch | 58 | 2,074.4 µs | 629.4 | 1,342 MHz | 750 W |
| v0, 128 × 128 | 34 | 3,547.1 µs | 368.1 | 1,410 MHz | 750 W |

All three ran at 750 W; the faster kernel ran at the lower clock.

Hardware counters, with the formulas of the tutorial's `measure.sh` (L2 hit = hits ÷ (hits + misses); bytes read from memory = `(RDREQ − RDREQ_32B) × 64 + RDREQ_32B × 32`; MFMA busy = `SQ_VALU_MFMA_BUSY_CYCLES ÷ (GRBM_GUI_ACTIVE × 304)`), averaged over 57 dispatches each ([`out/counters.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/counters.txt)):

| Kernel | L2 hit rate | Bytes read from memory | MFMA busy | LDS bank conflicts |
|---|---|---|---|---|
| v0, 128 × 128 | 71.7% | 5.74 GB | 20.8% | 0 |
| v0, pre-shuffled `B` | 88.9% | 0.92 GB | 42.8% | 0 |
| v1 | 71.3% | 1.43 GB | 20.3% | 0 |
| v2 | 72.3% | 1.37 GB | 41.0% | 0 |

The percentages follow `measure.sh` and compare the kernels with each other; they are not a share of the GPU's peak.

### Result 4: One 64 KB workgroup per compute unit, so workgroup 305 waits a full round

[`cta_probe.hip`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cta_probe.hip) launches workgroups with the same size as v1 and v2 (256 threads, 65,536 bytes of LDS); each workgroup records the XCD and compute unit it ran on and spins for 200 µs ([`analysis/probe_analysis.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/probe_analysis.txt)):

| Workgroups | Distinct compute units | At once on one compute unit | Rounds (workgroups started per round) | Span |
|---|---|---|---|---|
| 152 | 152 | 1 | 1 (152) | 201.3 µs |
| 304 | 304 | 1 | 1 (304) | 201.2 µs |
| 323 | 304 | 1 | 2 (304, 19) | 402.2 µs |
| 608 | 304 | 1 | 2 (304, 304) | 401.0 µs |
| 627 | 304 | 1 | 3 (304, 304, 19) | 601.8 µs |
| 1,216, the v1 and v2 grid at full size (32 × 38) | 304 | 1 | 4 (304 each) | 802.5 µs |

Workgroups with 64 threads and 16,384 bytes of LDS, like v0 (grid 64 × 76 = 4,864), ran up to 4 at once on a compute unit, in 4 rounds of 1,216. All 304 compute units were used, 38 on each of the 8 XCDs ([`analysis/xcd_cu_count.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/xcd_cu_count.txt)). The register `XCC_ID` read inside each workgroup gave XCD `(i + 6) mod 8` for workgroup `i` in every probe, where the tutorial's README states `i mod 8`; the cause of the offset of 6 was not investigated.

The same step shows in the multiply itself. [`shape_scan.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/shape_scan.py) fixes `M = 4,864` and `K = 8,192` and sets `N = 256 × n`, so v2 runs `19 × n` workgroups ([`out/shape_scan.csv`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/shape_scan.csv), every case correct):

| n | Workgroups | v2 time | v2 TFLOPS | v1 time |
|---|---|---|---|---|
| 15 | 285 | 538.7 µs | 568.0 | not run |
| 16 | 304 | 537.2 µs | 607.6 | 717.9 µs |
| 17 | 323 | 910.1 µs | 381.1 | 1,271.6 µs |
| 32 | 608 | 1,105.0 µs | 590.8 | 1,481.7 µs |
| 33 | 627 | 1,380.8 µs | 487.6 | 1,985.6 µs |
| 48 | 912 | 1,652.4 µs | 592.6 | not run |
| 49 | 931 | 1,961.1 µs | 509.7 | not run |
| 64 | 1,216 | 2,190.5 µs | 596.1 | not run |

Going from 304 to 323 workgroups (6% more work) costs 69% more time for v2 (537.2 → 910.1 µs) and 77% more for v1. The full table, 21 rows, is in [`out/shape_scan.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/shape_scan.log).

### Result 5: In a Qwen2.5-7B layer, matrix multiplies take 75% of GPU time, and tutorial v2 makes the layer slower

[`fetch_layer0.py`](runs/2026-12-08_qwen2_5_decoder_layer/fetch_layer0.py) downloads only layer 0 of `Qwen/Qwen2.5-7B-Instruct` (commit `a09a35458c702b33eeacc393d103063234e8bc28`) with HTTP range requests: the 12 weights of layer 0 and 3 rows of the embedding table, saved as 15 tensors ([`out/fetch.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/fetch.log)). [`decoder_layer.py`](runs/2026-12-08_qwen2_5_decoder_layer/decoder_layer.py) builds the layer with transformers 4.51.0 (`Qwen2DecoderLayer`), records one forward pass with torch.profiler and sorts each top-level operator into a class: `aten::addmm` (multiply and add, the three projections with a bias), `aten::mm` and `aten::bmm` (matrix multiply), `aten::add`, `aten::mul` (element-wise), attention, and other. The input is 我爱中国 ("I love China"), 3 tokens (35946, 99242, 58695), and the same sentence repeated to 2,048 tokens ([`out/layer3.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/layer3.log), [`out/layer2048.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/layer2048.log)):

| Operator class | Operators | 3 tokens: GPU time | 3 tokens: share | 2,048 tokens: GPU time | 2,048 tokens: share |
|---|---|---|---|---|---|
| Matrix multiply (o, gate, up and down projections) | 4 | 141.9 µs | 40.9% | 1,751.1 µs | 68.0% |
| Multiply and add (q, k and v projections with bias) | 3 | 30.9 µs | 8.9% | 179.9 µs | 7.0% |
| Element-wise multiply | 9 | 43.9 µs | 12.6% | 173.0 µs | 6.7% |
| Add | 6 | 28.7 µs | 8.3% | 58.4 µs | 2.3% |
| Attention | 1 | 12.0 µs | 3.5% | 171.7 µs | 6.7% |
| Other (RMSNorm steps, SiLU, copies) | 17 | 89.9 µs | 25.9% | 239.8 µs | 9.3% |

At 3 tokens the layer is spread over 40 small operators; at 2,048 tokens the seven projections take 75.0% of the GPU time. The program checks one number by hand: element 0 of `q_proj` for token 0 is 0.2582 + bias 0.4082 = 0.6664, stored in bfloat16 as 0.6680, the value the layer computed.

[`layer_gemm_v2.py`](runs/2026-12-08_qwen2_5_decoder_layer/layer_gemm_v2.py) then gives each projection's input and weight to tutorial v2 (256 × 256 blocks), checks the result with the tutorial's `allclose` and times it with the tutorial's `timeit`, at 2,048 tokens ([`out/gemm_v2.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/gemm_v2.log)):

| Projection | M × N × K | v2 workgroups | Bias | Correct (largest difference) | Bit-identical to PyTorch | Tutorial v2 | PyTorch |
|---|---|---|---|---|---|---|---|
| q_proj | 2048 × 3584 × 3584 | 112 | yes | True (1.9e-05) | 100.00% | 154.7 µs | 124.6 µs |
| k_proj | 2048 × 512 × 3584 | 16 | yes | True (4.3e-06) | 100.00% | 139.2 µs | 45.0 µs |
| v_proj | 2048 × 512 × 3584 | 16 | yes | True (1.7e-06) | 99.93% | 139.4 µs | 45.0 µs |
| o_proj | 2048 × 3584 × 3584 | 112 | no | True (1.0e-05) | 100.00% | 158.8 µs | 128.3 µs |
| gate_proj | 2048 × 18944 × 3584 | 592 | no | True (4.2e-05) | 100.00% | 487.0 µs | 470.1 µs |
| up_proj | 2048 × 18944 × 3584 | 592 | no | True (7.4e-06) | 100.00% | 458.8 µs | 469.5 µs |
| down_proj | 2048 × 3584 × 18944 | 112 | no | True (3.7e-05) | 99.96% | 745.3 µs | 449.1 µs |

With the forward of all 7 linear layers replaced by v2, the whole layer took 3,463.0 µs instead of 2,487.0 µs, and 99.95% of its outputs were bit-identical (largest difference 7.8e-03). v2 was faster only for `up_proj`. The shapes explain part of it: `k_proj` and `v_proj` give v2 16 workgroups for 304 compute units, and `down_proj` has `K = 18944`. The comparison is not quite like for like: the v2 time covers `A·Bᵀ` with a float32 output, the PyTorch time the whole `Linear` with a bfloat16 output and the bias. For each projection hipBLASLt picked a kernel for its shape, for example `MT64x64x128` for `k_proj` at 2,048 tokens ([`out/layer2048.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/layer2048.log)); [`out/blaslog3.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/blaslog3.log) records the calls at 3 tokens.

### Result 6: rocgdb single-steps the v0 wave, and lane 5 goes 384 → 768

On 8 December the debugger rocgdb (ROCm 7.2.4) was run against the GPU of this VM in three rounds ([`runs/2026-12-08_registers_with_rocgdb/`](runs/2026-12-08_registers_with_rocgdb/)):

| Target | Breakpoint | What happened | Evidence |
|---|---|---|---|
| `two_mfma`, our own kernel compiled with `-g` | by name | stopped one wave; lane 5 read 96, 192, 288, 384 after the first MFMA and 192, 384, 576, 768 after the second | [`out_round2/gdb_probe.txt`](runs/2026-12-08_registers_with_rocgdb/out_round2/gdb_probe.txt) |
| `gemm_v0_0`, FlyDSL v0 from `example_32x32x32.py` with `FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1` | by name, pending until the kernel loads | stopped at the first instruction; [`gdb_step.py`](runs/2026-12-08_registers_with_rocgdb/gdb_step.py) single-stepped all 43 instructions | [`out_round3/gdb_step_v0.tsv`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_step_v0.tsv) |
| hipBLASLt `…MT16x16x256…` from `nn.Linear` (no debug information) | 4 methods: by name before the run; by address from a CPU thread; by address from a stopped GPU wave; by name from a stopped GPU wave | never stopped; the program ran to the end | [`out_round1/gdb_regs.txt`](runs/2026-12-08_registers_with_rocgdb/out_round1/gdb_regs.txt), [`out_round3/gdb_regs.txt`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_regs.txt), [`out_round3/gdb_diag.txt`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_diag.txt) |

In the stepped v0 wave, accumulator register `a3` of lane 5 held 384 after instruction 17 and 768 after instruction 22, the two MFMA steps along `K` adding 384 each. Instruction 30, `global_store_dword v0, a3, s[6:7] offset:384` with `v0 = 20`, wrote it at `C` + 404 bytes: row 3 × 32 + column 5 = element 101, × 4 bytes. The stored word was `0x44400000`, which is 768.0 in float32. For the hipBLASLt kernel, which did not stop, hardware counters give the totals for one call: `SQ_WAVES` = 16 (4 workgroups × 4 waves) and `SQ_INSTS_MFMA` = 20 ([`out_round1/counters/`](runs/2026-12-08_registers_with_rocgdb/out_round1/counters/)). Why the address and name breakpoints on hipBLASLt did not stop was not found.

### Time and cost

| Run (date, Beijing time) | What ran | VM time, running to deallocated | Cost at list price |
|---|---|---|---|
| 7 December, 14:49:06–15:04:29 | Results 1, 3 and 4 | 15.38 minutes | 3.41 USD |
| 7 December, 22:52:55–23:02:14 | Result 2, operators and kernels | 9.32 minutes | 2.06 USD |
| 8 December, 08:27:27–08:40:21 | Result 2, down to the code object | 12.9 minutes | 2.86 USD |
| 8 December, 09:30:05–10:24:23, three billed segments | Result 6 | 39.95 minutes | 8.85 USD |
| 8 December, 11:53:35–12:17:03 | Result 5; includes a VM reset during GPU start-up and a reinstall of `runc` and `containerd` | 23.47 minutes | 5.20 USD |
| Total | | 101.02 minutes | 22.37 USD |

Cost is the VM time multiplied by 13.287124 USD per hour, the Linux Spot list price of `Standard_ND96isr_MI300X_v5` in West US effective from 1 December 2026, read from the Azure Retail Prices API on 9 December 2026 (pay-as-you-go: 62.853 USD per hour). It is not the bill; disks and network are not included. The times come from the orchestration logs and run records, collected with their seconds in [`runs/runs.json`](runs/runs.json); each row and the total are computed from seconds and rounded once, which is why the rows add up to 22.38 USD and the total of 6,061 seconds comes to 22.37 USD.

What the runs do not cover: other matrix sizes than those listed, FP8 or MXFP4 kernels, the tutorial's ATT traces, the physical host's firmware, and repeated runs on separate boots.

## Steps

Run the offline checks first; every other step needs an MI300X (gfx942) with ROCm 7.2 and Docker.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `python -m unittest discover -s tests -v` (in the hub folder) | seconds |
| 2 | MI300X VM, host | start the ROCm 7.2.4 container | `docker run -d --name gemm --device=/dev/kfd --device=/dev/dri …` | the image pull took 98.7 s on 8 December |
| 3 | inside the container | install PyTorch and FlyDSL, fetch the tutorial at the pinned commit | `bash /work/src/cenv.sh` | 148.5 to 181.3 s in a new container on 8 December |
| 4 | inside the container | run the examples, the benchmark, the shape scan and the probe | `python3 example_32x32x32.py` … `python3 bench.py` | 7.6 s for the 32 example, 14.4 s per `bench.py` pass |
| 5 | inside the container | follow PyTorch's multiply down to the code object | `python3 linear_768.py` | 3.8 s per command |
| 6 | inside the container | the decoder layer and the v2 replacement | `python3 fetch_layer0.py` … `python3 layer_gemm_v2.py` | 8.4 to 22.6 s per command on 8 December |
| 7 | inside the container | single-step the v0 wave with rocgdb | `rocgdb … -x gdb_step.py --args python3 example_32x32x32.py` | 6.4 s on 8 December |

**Prerequisites.**

- **Step 1.** Python 3 standard library only; tested with Python 3.13 on Windows 11.
- **Steps 2 to 7.** An Azure `Standard_ND96isr_MI300X_v5` VM (tested in West US as Spot) or another gfx942 GPU, image `microsoft-dsvm:ubuntu-hpc:2404-rocm` (tested with version `24.04.2026092301`) or a host with the ROCm 7.2 driver, Docker, and internet access to Docker Hub, `download.pytorch.org`, `pypi.org`, GitHub and, for step 6, Hugging Face. The container runs as root with `/dev/kfd`, `/dev/dri`, `--cap-add=SYS_PTRACE` and `seccomp=unconfined`; the debugger of step 7 needs `SYS_PTRACE`.
- **Wait for the GPUs.** After a VM start, create the container only when `rocminfo | grep -c "Name: *gfx942"` returns 8 on the host; [`run_vm.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/run_vm.sh) waits for that before it starts.
- **Cost.** 13.287124 USD per hour Spot or 62.853 USD per hour pay-as-you-go in West US (list prices, 9 December 2026). Deallocate the VM when you finish.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
python -m unittest discover -s tests -v
```

The tests need no GPU; they check this chapter's files, the running example's arithmetic (`32 × 4 × 6 = 768`) and that every number of the Results list is present in the run files. The last line is `OK`.

### 2. Start the container

```bash
RUN=/mnt/gemm-e2e
sudo mkdir -p $RUN/src $RUN/env && sudo chown -R "$USER" $RUN
cp MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/2026-12-07_flydsl_gemm_v0_to_v2/* $RUN/src/
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
sudo docker run -d --name gemm --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity
```

`docker ps` shows the container `gemm` as `Up`. The 7 December run used the image digest `sha256:92f309c51b52cef8762867848f1529dee821624f23cd5df38455e819538f762f`.

### 3. Install the environment

```bash
sudo docker exec gemm bash /work/src/cenv.sh
```

[`cenv.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cenv.sh) creates `/work/venv` with `torch` from `download.pytorch.org/whl/rocm7.2` and `flydsl==0.5.5`, clones the tutorial to `/work/repo` at commit `024cc58ce2729fb0530d5a4a048413ce21e80387`, checks 35 tutorial files with `sha256sum -c` and copies the example programs into `/work/repo/kernels/gemm`. The last line is `CENV_OK`. The versions it installed on 7 December are in [`pip_freeze.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/pip_freeze.txt) (`torch==2.14.1+rocm7.2`, `flydsl==0.5.5`, `numpy==2.5.5`).

### 4. Run the examples, the benchmark, the shape scan and the probe

```bash
sudo docker exec -it -w /work/repo/kernels/gemm gemm bash
export PATH=/work/venv/bin:/opt/rocm/bin:$PATH
python3 example_32x32x32.py
python3 example_256x256x192.py
python3 bench.py
python3 shape_scan.py
hipcc -O2 --offload-arch=gfx942 -o /work/cta_probe /work/src/cta_probe.hip
/work/cta_probe 32 38 256 65536 200 > /work/probe_32x38.csv
```

`example_32x32x32.py` prints the three lines of Result 1. `bench.py` prints one line per case as in [`out/bench_run1.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/bench_run1.txt); `shape_scan.py` prints the CSV of [`out/shape_scan.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/shape_scan.log). The probe arguments are grid x, grid y, threads per workgroup, LDS bytes and spin microseconds; `python3 /work/src/probe_analyze.py <folder with the CSV files>` prints the rounds and XCDs of Result 4. With `FLYDSL_DUMP_IR=1 FLYDSL_DUMP_DIR=/work/dumps FLYDSL_DEBUG_DUMP_ASM=1` in front of the first command, FlyDSL writes the 18 files of Result 1. The other commands of 7 December (counters, sustained load, `amd-smi` sampling) are in [`run_vm.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/run_vm.sh), [`phase2.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/phase2.sh) and [`phase3.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/phase3.sh).

### 5. Follow PyTorch's multiply down to the code object

Copy the files of [`runs/2026-12-08_pytorch_linear_down_to_isa/`](runs/2026-12-08_pytorch_linear_down_to_isa/) to `/work/src` (the folder of step 2), then inside the container:

```bash
cd /work/src
python3 linear_768.py
python3 linear_768_trace.py
HIPBLASLT_LOG_LEVEL=5 python3 linear_768.py
python3 linear_768.py 8192 9728 8192
```

The first command prints `C[3,5] = 768.0  应为 768` ("should be 768"), the last `C[3,5] = 196608.0  应为 196608`; `linear_768_trace.py` prints the operator tree and the kernel of Result 2. [`run_vm.sh`](runs/2026-12-08_pytorch_linear_down_to_isa/run_vm.sh) of that folder runs the remaining steps of 8 December: `strace`, [`codeobj.py`](runs/2026-12-08_pytorch_linear_down_to_isa/codeobj.py) (unbundles the code object and disassembles the kernel), [`gdb_bt.sh`](runs/2026-12-08_pytorch_linear_down_to_isa/gdb_bt.sh) and rocprofv3.

### 6. Run the decoder layer and the v2 replacement

Copy the files of [`runs/2026-12-08_qwen2_5_decoder_layer/`](runs/2026-12-08_qwen2_5_decoder_layer/) to `/work/repo/kernels/gemm` and install `transformers==4.51.0` and `safetensors` into `/work/venv` ([`cenv_dec.sh`](runs/2026-12-08_qwen2_5_decoder_layer/cenv_dec.sh) does both), then:

```bash
cd /work/repo/kernels/gemm
python3 fetch_layer0.py
python3 decoder_layer.py
python3 decoder_layer.py 2048
python3 layer_gemm_v2.py
```

`fetch_layer0.py` ends with `saved 15 tensors to layer0.safetensors`; `decoder_layer.py` (3 tokens without an argument) prints one line per operator and the class totals of Result 5; `layer_gemm_v2.py` prints the projection table and the two layer times. The command lines exactly as they ran are in [`run_vm.sh`](runs/2026-12-08_qwen2_5_decoder_layer/run_vm.sh).

### 7. Single-step the v0 wave with rocgdb

With the files of [`runs/2026-12-08_registers_with_rocgdb/`](runs/2026-12-08_registers_with_rocgdb/) in `/work/src`, inside the container in `/work/repo/kernels/gemm`:

```bash
FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1 ROCR_VISIBLE_DEVICES=0 OUT=/work/out_gdb TAG=v0 ENTRY=pending \
  KERNEL=gemm_v0_0 FULL=1 rocgdb -q -nx -batch -x /work/src/gdb_step.py \
  --args /work/venv/bin/python3 example_32x32x32.py
```

`gdb_step.py` writes `gdb_step_v0.tsv` with one row per instruction and the value of lane 5 after it, as in [`out_round3/gdb_step_v0.tsv`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_step_v0.tsv). [`fix4.sh`](runs/2026-12-08_registers_with_rocgdb/fix4.sh) holds this command as it ran, together with the hipBLASLt attempts.

### If a step stops

| You see | Do |
|---|---|
| `gfx942 agents visible in the container: <n>` with `n` below 8, and `cenv.sh` exits with code 8 | the container was created before all GPUs were ready; wait until `rocminfo` on the host lists 8 gfx942 agents, then remove and recreate the container |
| `ModuleNotFoundError: No module named 'numpy'` from `import flydsl` | install `numpy` into `/work/venv`; `cenv.sh` installs it next to `flydsl==0.5.5` |
| `rocprofv3` exits with `api registration failed with error code 16` | the torch wheel ships its own HIP runtime; [`prof_venv.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/prof_venv.sh) builds a copy of the venv that uses the container's ROCm libraries, as the counter and trace steps did |
| `docker run` hangs after an unexpected VM reboot, and `runc --version` crashes | reinstall the Docker runtime packages (`apt-get install --reinstall -y moby-runc moby-containerd`) and restart `containerd` and `docker`; this happened once on 8 December |
| `sha256 check rc=1` in `cenv.sh` | the tutorial at `/work/repo` is not at commit `024cc58c`; remove `/work/repo` and run `cenv.sh` again |
| rocgdb ends with `GDB_REGS=FAIL no GPU stop` | expected for the hipBLASLt kernel (Result 6); a kernel stops only when it carries debug information (`-g`, or `FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1` for FlyDSL) |
