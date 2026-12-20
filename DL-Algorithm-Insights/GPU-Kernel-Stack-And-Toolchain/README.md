# GPU Kernel Stack and Toolchain: PyTorch Operators to MLIR Lowering, Measured H100 and MI300X Kernels, 3D Rendering Roots, and Groq LPU

[![Topic](https://img.shields.io/badge/topic-GPU%20Kernel%20Stack%20%C2%B7%20MLIR%20%C2%B7%20LPU-0078D4)](#purpose)
[![Stack](https://img.shields.io/badge/stack-CUDA%20%C2%B7%20ROCm%20%C2%B7%20Triton%20%C2%B7%20FlyDSL%20%C2%B7%20AITER-0078D4)](#results)
[![Measured](https://img.shields.io/badge/measured-Azure%20H100%20NVL%20%C2%B7%20MI300X-0078D4)](#result-5-one-pytorch-line-on-an-azure-h100-which-switch-removes-which-cost)
[![Work dates](https://img.shields.io/badge/work%20dates-2026--04%20to%202026--12-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-40%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Inference engineers frequently combine GPU platforms, operator libraries, kernel domain-specific languages (DSLs), compiler intermediate representations (IR), and accelerator hardware into one flat vocabulary. Mixing those layers turns kernel debugging, layout verification, and hardware comparison into guesswork. This topic folder pairs the five-source GPU kernel toolchain guide with three standalone chapter folders merged on 7 December 2026 ([`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/), [`GPU-3D-Rendering-and-Reconstruction/`](GPU-3D-Rendering-and-Reconstruction/), and [`NVIDIA-Groq-LPU-Architecture/`](NVIDIA-Groq-LPU-Architecture/)) and two measured chapters added on 9 December 2026 ([`H100-PyTorch-Operator-to-Kernel/`](H100-PyTorch-Operator-to-Kernel/) and [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/)), a third measured chapter added on 16 December 2026 ([`MI300X-GEMM-Kernel-Selection-by-Shape/`](MI300X-GEMM-Kernel-Selection-by-Shape/)), and a fourth added on 17 December 2026 ([`MI300X-Max-Achievable-FLOPS/`](MI300X-Max-Achievable-FLOPS/)) to answer eight questions:

1. How does one line of PyTorch (`torch.matmul`) travel through the runtime stack, and where do Triton, Gluon, FlyDSL, Composable Kernel (CK), AITER, and HIP/CUDA C++ sit?
2. How does a Python GPU kernel lower from Tile and Layout descriptions through MLIR dialects to NVIDIA NVVM and AMD ROCDL machine code?
3. How did GPU architecture evolve from 3D graphics rendering to AI inference, and what do from-scratch rasterization, ray tracing, and Blender runs measure on an Azure A10 VM?
4. How does NVIDIA Groq 3 LPU's Tensor Streaming Processor (TSP) architecture differ from a GPU, and how does an LPX rack pair with Vera Rubin NVL72 for decode?
5. On an Azure H100, what does one PyTorch line cost in operators, kernels and launches, and which of CUDA Graph, torch.compile and a hand-written kernel removes which cost?
6. On an Azure MI300X, how far do the FlyDSL tutorial's GEMM kernels get against the hipBLASLt kernel PyTorch picks, where do workgroups land, and what happens inside a real decoder layer and a single GPU wave?
7. On an Azure MI300X, which kernel does AMD's operator library aiter run for one block-scaled FP8 matrix multiply, how much does its tuner win back, and does the gain survive in a whole model served by SGLang?
8. On an Azure MI300X, why does a large matrix multiply reach only about half the datasheet peak, and how much of the gap do the clock, the 750 W power cap and the input data explain?

The answers are under [Results](#results). The full five-source guide (all 6 overview figures, 43 source-detail figures, tables, and merge hashes) lives in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); the three merged chapters remain unchanged in [`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/), [`GPU-3D-Rendering-and-Reconstruction/`](GPU-3D-Rendering-and-Reconstruction/), and [`NVIDIA-Groq-LPU-Architecture/`](NVIDIA-Groq-LPU-Architecture/); the four measured chapters keep every script and raw output of their runs under `runs/`. To run the offline checks, reproduce the CPU/GPU rendering scripts or repeat the H100 and MI300X runs, follow [Steps](#steps) and [`docs/TESTING.md`](docs/TESTING.md).

<img src="images/m01_fig1_two_chains.png" width="900" alt="Two separate chains in one GPU software stack. Left: Runtime Invocation Chain (each request) goes from PyTorch or Inference Engine to Operator Interface, Backend Dispatch, Compiled Kernel Binary, and GPU Driver and Hardware. Right: Kernel Build Chain (compile or build time) goes from Programming Model (Triton, Gluon, FlyDSL, CuTe DSL, CK, HIP/CUDA C++) to Layout and Tiling, Compiler and Lowering (MLIR, LLVM, nvcc, hipcc), and Executable Artifact (PTX, CUBIN, HSACO), which feeds the compiled kernel binary.">


What the figure shows: runtime selects and invokes a precompiled kernel on each call, whereas Triton, Gluon, FlyDSL, CuTe DSL, and CK operate in the separate build chain that produces that binary beforehand. It is an original explanatory diagram by the author.

Five things to know before you start: the material spans April to December 2026 (`NVIDIA-Groq-LPU-Architecture` updated 10 April 2026 and first committed 15 June 2026, `GPU-3D-Rendering-and-Reconstruction` first committed 15 June 2026, the five-source guide and `Tile-Layout-MLIR-Lowering` first committed 28 August 2026 with FlyDSL `0.3.2` docs) and the three chapter folders were merged here on 7 December 2026 with their files untouched; [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and [`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/) explain architecture and compiler mechanics from public source and official docs without new end-to-end GPU benchmarks, and the full text of `Tile-Layout-MLIR-Lowering/` is in Chinese only ([`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md)); the raw JSON/CSV data files in `GPU-3D-Rendering-and-Reconstruction/data/` are stored via Git LFS and the E4/E5 scripts hardcode `/root/rendering-experiments/` output paths; the two measured chapters ran on one Azure `Standard_NC40ads_H100_v5` VM (2 to 4 December 2026) and one `Standard_ND96isr_MI300X_v5` Spot VM (7 and 8 December 2026), keep their run files as they ran except for replaced host names, shorter names for the CuTe DSL dump files and one local path cut to a file name (each chapter lists these changes), and compare nothing across the two GPUs; the third and fourth measured chapters ran on the same MI300X VM size on 14 and 17 December 2026 and list their own changes to the run files; and `NVIDIA-Groq-LPU-Architecture/` compiles vendor-published GTC 2026 and Groq specifications where on-chip KV Cache management is undisclosed and whether Groq 3 LPU carries HBM4 is unconfirmed.

## Results

Eight results, in the order of the work:

1. [Two separate chains, an eight-layer GPU stack, and explicit layout addressing](#result-1-two-separate-chains-an-eight-layer-gpu-stack-and-explicit-layout-addressing): runtime invocation and kernel build are separate chains across 8 NVIDIA/AMD layers and 6 kernel paths; `Index = dot(Coord, Stride)` maps coordinate `(1, 2)` on a `2 × 4` matrix to offset 6 (`Stride=(4, 1)`) versus 5 (`Stride=(1, 2)`), a worst-case 32-bank shared-memory conflict serializes accesses 32 times slower, Global-to-LDS vectorized copies move 128 bits, SGLang snapshot `878fff156` uses `x = 16 / dtype_size` for `vectorized_5d`, and FlyDSL `0.3.0` introduced breaking API removals over `0.2.x`.
2. [Python tile and layout lowering through MLIR to NVVM and ROCDL](#result-2-python-tile-and-layout-lowering-through-mlir-to-nvvm-and-rocdl): as of 28 August 2026 public MLIR, CuTe DSL/NVVM, and FlyDSL `0.3.2` documentation, 4 independent decisions (Tile, Layout, Movement, Schedule — illustrated with a `128 × 128` CTA/Workgroup tile, `64 × 64` Warp/Wave tile, and K step 32 across 14 figures and 16 official sources) lower through a hybrid AST-rewrite/tracing frontend, multi-level MLIR dialects, `nvvm` or `rocdl` target dialects, and LLVM IR to SASS or AMDGPU `gfx` instructions.
3. [GPU architecture from 3D rendering to AI inference on Azure A10](#result-3-gpu-architecture-from-3d-rendering-to-ai-inference-on-azure-a10): on an Azure `Standard_NV6ads_A10_v5` (A10-24Q vGPU, Blender `3.0.1`), E1 software rasterization (`640 × 480`, 12 vertices, 14 triangles) took 1346.81 ms with rasterization itself at 1296.47 ms (96.3%); E2 ray tracing took 4.68 s at `320 × 240` (76,800 primary rays, 60.9 µs/pixel) and 169 s at `640 × 480` (130x slower than E1 at 1.3 s); E3 pixel comparison measured MSE 3577.58 and SSIM -0.07 with 38.2% large-difference pixels; and E4 Blender rendered EEVEE in 2.37 s (32 samples) versus Cycles in 7.24 s (64 samples, CPU fallback).
4. [NVIDIA Groq 3 LPU TSP architecture and Vera Rubin NVL72 integration](#result-4-nvidia-groq-3-lpu-tsp-architecture-and-vera-rubin-nvl72-integration): GTC 2026 public specs list 500 MB on-chip SRAM, 150 TB/s bandwidth, 1.2 PFLOPS (FP8), 98B transistors, shared ICU under 3% area, and 100-bit TruePoint accumulation per chip; an LPX rack holds 256 LPUs with 128 GB SRAM, 315 PFLOPS, 40 PB/s memory bandwidth, and 640 TB/s scale-up; and NVIDIA reports 35× throughput, 1000+ TPS/User, and $3/Mtok at 400K context for Vera Rubin NVL72 plus LPX versus Blackwell alone.
5. [One PyTorch line on an Azure H100: which switch removes which cost](#result-5-one-pytorch-line-on-an-azure-h100-which-switch-removes-which-cost): with `y = x * w + 2` on an H100 NVL, CUDA Graph cuts a 4-number call from 11.07 µs to 3.56 µs, torch.compile fuses two kernels into one Triton kernel and cuts a 67,108,864-number call from 387.04 µs to 233.14 µs, and a CuTe DSL kernel with 4 numbers per thread reaches 3,636.2 GB/s, 93% of the 3,900 GB/s nominal.
6. [One matrix multiply on an Azure MI300X: tutorial kernels, hipBLASLt, a decoder layer and the registers](#result-6-one-matrix-multiply-on-an-azure-mi300x-tutorial-kernels-hipblaslt-a-decoder-layer-and-the-registers): the FlyDSL tutorial's v2 reaches 659.5 TFLOPS at 8192 × 9728 × 8192 against 631.2 for PyTorch's hipBLASLt kernel, 323 workgroups take 910.1 µs where 304 take 537.2 µs, v2 slows a Qwen2.5-7B layer from 2,487.0 µs to 3,463.0 µs, and rocgdb shows lane 5 of one wave forming 768 from two MFMA steps of 384.
7. [Which kernel aiter runs for one FP8 matrix multiply on an Azure MI300X](#result-7-which-kernel-aiter-runs-for-one-fp8-matrix-multiply-on-an-azure-mi300x): without a tuned table every shape runs one default CK kernel; aiter's tuner tries 135 kernels per shape, and its table makes the `N = 4,096`, `K = 2,048` multiply 1.21× to 1.61× faster; in Qwen3-1.7B-FP8 served by SGLang, after a one-line dtype fix, the table cuts decode from 3.055 to 1.953 ms per token and lengthens a 1,024-token prefill from 31.57 to 36.06 ms.
8. [Why an Azure MI300X runs a large matrix multiply at about half its datasheet peak](#result-8-why-an-azure-mi300x-runs-a-large-matrix-multiply-at-about-half-its-datasheet-peak): AMD's MAF commands reach 697.0 TFLOPS in BF16, 53.3% of the 1,307.4 TFLOPS datasheet peak; under load power sits at the 750 W cap and the clock is 1,189 MHz instead of 2,100, and at that clock the multiply uses 94.2% of the peak; the same multiply on all-zero input runs at 1,672 MHz and 988.3 TFLOPS under the same 750 W.

Where they come from: Result 1 comes from the five-source guide first committed on 28 August 2026 in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (tracing SGLang commit `878fff156`, `ROCm/aiter`, `ROCm/FlyDSL`, `ROCm/mori`, and NVIDIA CUTLASS docs). Result 2 comes from [`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md) (with English pointer [`Tile-Layout-MLIR-Lowering/README.md`](Tile-Layout-MLIR-Lowering/README.md)), first committed on 28 August 2026. Result 3 comes from [`GPU-3D-Rendering-and-Reconstruction/README.md`](GPU-3D-Rendering-and-Reconstruction/README.md) (first tracked commit 15 June 2026; exact test date not recorded in text) and its scripts [`e1_software_rasterizer.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e1_software_rasterizer.py), [`e2_ray_tracer.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e2_ray_tracer.py), [`e3_compare_results.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e3_compare_results.py), [`e4_blender_benchmark.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e4_blender_benchmark.py), and [`e5_gpu_core_monitor.sh`](GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh). Result 4 comes from [`NVIDIA-Groq-LPU-Architecture/README.md`](NVIDIA-Groq-LPU-Architecture/README.md) (updated 10 April 2026, first committed 15 June 2026). Result 5 comes from six runs on 2 to 4 December 2026 on an Azure `Standard_NC40ads_H100_v5` VM, written up in [`H100-PyTorch-Operator-to-Kernel/README.md`](H100-PyTorch-Operator-to-Kernel/README.md) with their scripts and raw output in [`H100-PyTorch-Operator-to-Kernel/runs/`](H100-PyTorch-Operator-to-Kernel/runs/). Result 6 comes from five runs on 7 and 8 December 2026 on an Azure `Standard_ND96isr_MI300X_v5` Spot VM, written up in [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md) with their scripts and raw output in [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/); the GEMM kernels and `bench.py` there belong to the public tutorial `tingqli/gfx942-flydsl-tutorials` (MIT license, commit `024cc58c`). Result 7 comes from the two runs of 14 December 2026 in [`MI300X-GEMM-Kernel-Selection-by-Shape/`](MI300X-GEMM-Kernel-Selection-by-Shape/README.md), whose quoted numbers `runs/make_summary.py` collects from the run files. Result 8 comes from the run of 17 December 2026 in [`MI300X-Max-Achievable-FLOPS/`](MI300X-Max-Achievable-FLOPS/README.md), whose numbers its own `runs/make_summary.py` collects from the run files. Offline test details are in [`docs/TESTING.md`](docs/TESTING.md).

Also in this folder since 20 December 2026: [`H100-AI-Written-KDA-Decode-Kernel/`](H100-AI-Written-KDA-Decode-Kernel/README.md), where GPT-6.3 Astra writes and tunes a Triton kernel for one Kimi K3 KDA decode step on an Azure H100 NVL; all 10 versions pass the harness, and the best takes 33.89 µs against 35.70 µs for flash-linear-attention (fla) in the same retest, 1.053 times as fast, at 76.9% of the 3.9 TB/s nominal memory bandwidth.

### Result 1: Two separate chains, an eight-layer GPU stack, and explicit layout addressing

<img src="images/m01_fig2_stack_map.png" width="900" alt="Seven-layer GPU software stack aligned across NVIDIA and AMD, top to bottom: Model / App (PyTorch, Transformers, SGLang; AMD: same upper ecosystem), Inference Engine (TensorRT-LLM, vLLM, SGLang vs vLLM, SGLang), Operator Library (cuBLAS, cuDNN, FlashInfer vs rocBLAS, MIOpen, AITER), Template Toolkit (CUTLASS, CuTe C++ vs Composable Kernel), Python DSL (Triton, CuTe DSL vs Triton, FlyDSL), Native Platform (CUDA C++, CUDA Runtime vs HIP C++, ROCm Runtime), and Machine ISA (SASS vs AMDGPU ISA).">

Seven-layer NVIDIA/AMD stack alignment from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (overview Figure 2; Source #11 on the same page gives the complete eight-layer map). Comparisons hold only within the same layer: `cuBLAS` (BLAS standard from 1979) and `cuDNN` (2014) serve different operator domains (~40 years apart), `cuBLAS` and `CUTLASS` relate as finished binary library versus C++ template toolkit (`CUTLASS` corresponds to AMD `CK`), and `AITER` spans large-model operators with no single one-to-one NVIDIA counterpart.

| Source chapter in `docs/EXPLANATION.md` | Core mechanism separated | Concrete numbers and public code facts | Scope and boundary |
|---|---|---|---|
| Source #2 (Triton, Gluon, AITER, FA3) | One `--attention-backend aiter` flag hides framework switch, operator library, Prefill/Decode split, and concrete kernel | SGLang `878fff156` `vectorized_5d` (`x = 16 / dtype_size`) is consumed natively by CK `FmhaBatchPrefill` and Gluon `pa_decode_gluon`; `SGLANG_AITER_PA_DECODE_IMPL=flydsl` switches eligible full-attention layers while SWA/sink layers stay on Gluon | Scoped to SGLang commit `878fff156`; MI300X AITER-to-Triton switch is an operational case, not a universal benchmark; OpenAI Triton is unrelated to NVIDIA Triton Inference Server |
| Source #8 (FlyDSL, CK, HIP C++, CuTe DSL) | ROCm/CUDA form the platform axis; layout control spans index math (HIP C++), C++ templates (CK), and first-class IR type (`!fly.layout`) | `2 × 4` matrix `(1, 2)` -> offset 6 (`Stride=(4, 1)`) vs 5 (`Stride=(1, 2)`); 128-bit Global-to-LDS vectorized copy; cache `~/.flydsl/cache/` (`FLYDSL_RUNTIME_ENABLE_CACHE=0`); FlyDSL `0.3.0` dropped `flydsl.expr.vector` and `flydsl.expr.buffer_ops` over `0.2.x` | FlyDSL is experimental and outside official ROCm; CuTe DSL (`@cute.kernel`) and FlyDSL (`@flyc.kernel`) are conceptual peers, not compatible APIs |
| Source #9 (Operators, kernels, two chains) | Operator specifies what to compute; kernel is compiled GPU code; operator library stores and dispatches kernels | Word "Attention" spans 6 layers (mechanism through compiled kernel); Attention fuses 5 steps into one FlashAttention kernel | No language-level performance ranking; FlyDSL still compiles through ROCm |
| Source #10 (Data movement and bank conflicts) | Python DSLs and HIP/CUDA C++ converge on LLVM IR and target machine code (`gfx942` / SASS); speed depends on data delivery | Shared memory / LDS has 32 banks; worst-case bank conflict serializes accesses 32 times slower; hardware `v_mfma` requires matching register fragment layout | `gfx942` belongs to MI300X silicon, not ROCm; language changes tuning iteration speed, not hardware ceiling |
| Source #11 (Full eight-layer map) | Eight-layer NVIDIA/AMD map and symptom-to-layer troubleshooting table | 8 layers; BLAS (1979) vs cuDNN (2014); 3 operator-library domains; NCCL maps to RCCL | Diagnostic framework only; profile system timeline (Nsight Systems) before single-kernel counters (Nsight Compute) |

### Result 2: Python tile and layout lowering through MLIR to NVVM and ROCDL

<img src="Tile-Layout-MLIR-Lowering/images/15_fig1_full_chain.png" width="900" alt="Five-stage compilation chain from a Python GPU kernel (CuTe DSL or FlyDSL) through Tile and Layout, multi-level MLIR dialects (project dialect plus gpu, arith, scf, memref, vector), target dialects and LLVM IR (NVIDIA nvvm plus llvm; AMD rocdl plus llvm), to target backends and machine code (NVPTX to PTX and CUBIN/SASS; AMDGPU to HSACO and gfx instructions).">

Full lowering path from [`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md) (14 figures, 16 public official references as of 28 August 2026: MLIR docs, NVIDIA CuTe DSL/NVVM, and AMD FlyDSL `0.3.2`):

| Compilation stage (`Tile-Layout-MLIR-Lowering/`) | Objects and mechanism | Concrete figures and boundary | What stays non-automatic |
|---|---|---|---|
| Four kernel decisions (Tile, Layout, Movement, Schedule) | Tiling chooses scope (`BLOCK_M/N/K`); Layout encodes coordinate-to-offset, thread ownership, and GMEM/SMEM-LDS/Register transfers; Schedule orders stages and barriers | Illustrative GEMM tile `128 × 128` CTA/Workgroup, `64 × 64` Warp/Wave, K step 32; `2 × 4` matrix `(1, 2)` -> 6 vs 5 | Tile sizes, swizzle schemes, pipeline stages, and occupancy trade-offs must be designed or autotuned; `128 × 128 × 32` is illustrative, not universal |
| Hybrid Python frontend (AST Rewrite + Tracing) | AST preserves `for`/`while`/`if` structure; Tracing records IR ops on proxy values; Meta-stage runs on Host CPU, Object-stage runs on GPU | Separates `@jit` (host launcher, specialization, cache) from `@kernel` (device code); Python `print()` observes Meta-stage only | Cache keys must include source, `Constexpr`, and compiler version; a cache hit does not prove optimal kernel selection |
| MLIR multi-level dialects and Bufferization | One MLIR module holds project dialect (`!fly.layout`) alongside `gpu`, `arith`, `scf`, `memref`, and `vector`; Bufferization maps value-semantic Tensor to writable MemRef | Address spaces (`global`, `workgroup`, `private`, `constant`) are IR labels, not finished register allocation; Copy/MMA Atoms compose into `TiledCopy` and `TiledMMA` | Partial dialect conversion can leave high-level ops unlowered; a finished pass does not prove full lowering |
| Target dialect, LLVM IR translation, and backend | MLIR `llvm` dialect is still MLIR; mechanical translation converts `nvvm`/`rocdl` + `llvm` dialects to LLVM IR, then target backends emit binaries | NVIDIA: `nvvm` -> LLVM IR -> NVPTX -> PTX -> CUBIN/SASS; AMD: `rocdl` -> LLVM IR -> AMDGPU -> HSACO -> `gfx` ISA | `nvvm` and `rocdl` occupy parallel roles but are not compatible APIs; source, IR, disassembly, runtime log, and benchmark are 5 separate evidence planes |

### Result 3: GPU architecture from 3D rendering to AI inference on Azure A10

<img src="GPU-3D-Rendering-and-Reconstruction/images/e3_comparison.png" width="900" alt="Three-panel 640 by 480 comparison of the same colored cube and gray ground plane. Left: E1 software rasterizer with flat shading and no shadows. Center: E2 software ray tracer with cast shadows and dual lights. Right: pixel difference heatmap showing dark blue identical background and bright yellow-red differences across ground shadows and lit cube faces.">

Pixel-level comparison (`E3`) from [`GPU-3D-Rendering-and-Reconstruction/README.md`](GPU-3D-Rendering-and-Reconstruction/README.md) on Azure Canada Central `Standard_NV6ads_A10_v5` (NVIDIA A10-24Q vGPU, Compute `8.6`, Driver `550.144.06`, Ubuntu `22.04.5 LTS`, Blender `3.0.1`, Python `3.10.12`; run date not recorded in text, first tracked commit 15 June 2026):

| Experiment (`GPU-3D-Rendering-and-Reconstruction/`) | Scene and parameters | Measured duration | Key metric or finding | Scope and caveat |
|---|---|---|---|---|
| E1 Software Rasterizer (`e1_software_rasterizer.py`) | `640 × 480`, 12 vertices, 14 triangles (cube + ground), 5 `4 × 4` matrix stages + Edge Function + Z-Buffer | 1346.81 ms total (1.3 s in E3 table) | Rasterization took 1296.47 ms (96.3%); Model 37.61 ms (2.8%), Projection 12.55 ms (0.9%), Camera 0.16 ms, Viewport 0.03 ms | Pure Python CPU implementation; explains why GPUs hardwire rasterization into fixed-function units |
| E2 Ray Tracer — Showcase (`e2_ray_tracer.py`) | `320 × 240`, 4 spheres + ground, max reflection depth 3, dual lights | 4.68 s | 76,800 primary rays; 60.9 µs per pixel; recursive mirror reflections and cast shadows | Pure Python CPU implementation; reflections and shadows absent from E1 |
| E2 Ray Tracer — Same-scene (`e2_ray_tracer.py --scene match_e1`) | `640 × 480`, same cube + ground as E1, `max-depth 0` | 169 s | 130x slower than E1 (1.3 s) for the same geometry | Demonstrates the cost that RT Cores accelerate via hardware BVH traversal |
| E3 Pixel Comparison (`e3_compare_results.py`) | E1 vs E2 `match_e1` at `640 × 480` | not recorded | MSE 3577.58, SSIM -0.07; 0.1% identical, 60.1% moderate diff, 38.2% large diff (shadows) | Raw `data/e3_results.json` (729 B) is a Git LFS pointer in a lightweight checkout |
| E4 Blender EEVEE vs Cycles (`e4_blender_benchmark.py`) | 5 objects + 2 area lights, Blender `3.0.1`, 640-width run recorded in chapter | EEVEE 2.37 s (32 samples) vs Cycles 7.24 s (64 samples) | A10-24Q vGPU showed 0% in `nvidia-smi` and Cycles fell back to CPU; headless mode missed `Filmic` transform | Script defaults (`1920 × 1080`, 256/64 samples, `/root/rendering-experiments/`) differ from the 640-width run logged in the chapter |

Chapter 7 of [`GPU-3D-Rendering-and-Reconstruction/README.md`](GPU-3D-Rendering-and-Reconstruction/README.md) connects the 5-step GPU evolution loop (1995 Fixed Pipeline -> 2001 Programmable Shader -> 2006 Unified CUDA Core -> 2018 RT Core + Tensor Core -> 2026 Neural Rendering / DLSS 5) to 6 AI-inference mechanisms using cross-project benchmarks: Tiled Rendering <-> FlashAttention (FlashInfer 9–15% faster on A100 at 32K), Z-Buffer <-> PagedAttention (>10x KV variance across GQA/MLA/Hybrid), Mipmap/LOD <-> Speculative Decoding (EAGLE3 2.67x — noted in the chapter as not published in this repository), Z-fighting <-> BF16 error accumulation (`fuse_lora` SSIM 1.0 vs `set_adapters` 0.88–0.91, 2–18% diff), Frame Buffer <-> KV Cache (~50% FP8 KV savings on Qwen3.5-122B), and Monte Carlo denoising <-> Diffusion distillation (40 to 8 steps, 5x speedup).

### Result 4: NVIDIA Groq 3 LPU TSP architecture and Vera Rubin NVL72 integration

Specifications compiled as of 10 April 2026 in [`NVIDIA-Groq-LPU-Architecture/README.md`](NVIDIA-Groq-LPU-Architecture/README.md) from GTC 2026 materials, NVIDIA press release, Groq official blogs, and the 2020 ISCA TSP paper (no local LPU benchmark):

| System level (`NVIDIA-Groq-LPU-Architecture/`) | Architecture mechanism | Published specifications | Known boundary or undisclosed item |
|---|---|---|---|
| Gen 1 TSP (2020 ISCA) | Functional slicing (ICU, MEM, VXM, MXM, SXM); static compile-time scheduling eliminates caches, arbiters, reorder buffers, and dynamic schedulers | 220 MB SRAM, 80 TB/s SRAM bandwidth (Groq 2025), 900 MHz, 14nm, 320 parallel lanes (20 tiles × 16 lanes), 64 logical streams (32 east + 32 west) | Academic baseline before NVIDIA acquisition (~$20B in 2025) |
| Groq 3 LPU (single chip, GTC 2026) | On-chip SRAM as primary weight storage; TruePoint Numerics uses 100-bit intermediate accumulation and FP32 attention logits | 500 MB SRAM, 150 TB/s bandwidth (~7× GPU HBM 22 TB/s), 1.2 PFLOPS (FP8), 98B transistors, shared ICU <3% chip area | Process and clock not disclosed; 288 GB HBM4 belongs to Vera Rubin GPU, and whether Groq 3 LPU has HBM4 is **unconfirmed**; on-chip KV Cache management is **undisclosed** |
| NVIDIA Groq 3 LPX Rack (GTC 2026) | Custom chip-to-chip fabric treats 256 LPUs as one deterministic fabric; 100% liquid-cooled with BlueField-4 AI Runtime | 256 LPUs, 128 GB SRAM, 315 PFLOPS, 40 PB/s memory bandwidth, 640 TB/s scale-up (8× LPU / 1.2 PB/s per tray), scale-out 1000+ LPUs | Inference-only (no training), no CUDA ecosystem, model change requires full recompilation; SRAM cost (~$100/GB vs HBM ~$15/GB) and area (~400 mm²/GB) are industry estimates |
| Vera Rubin NVL72 + LPX joint decode | 72 Rubin GPUs (288 GB HBM4 each, 3.6 EFLOPS NVFP4, NVLink 6 3600 GB/s) + 36 Vera CPUs (88 Olympus cores) jointly compute every layer with LPX via Dynamo 1.0, NIXL, and BlueField-4 STX (DOCA Memos, 5× throughput) | Vendor-reported vs Blackwell NVL72 alone (trillion-param, 400K context): 35× throughput, 1000+ TPS/User (vs ~30), $3/Mtok (vs $150 Blackwell / $45 Rubin), $10/sec/MW (vs $1 / $4) | Vendor-published GTC 2026 deck and press-release figures; not independently benchmarked here |

### Result 5: One PyTorch line on an Azure H100: which switch removes which cost

Six runs on 2 to 4 December 2026 on an Azure `Standard_NC40ads_H100_v5` VM (1 × NVIDIA H100 NVL, PyTorch 2.11.0+cu128) took the model `y = x * w + 2` through eager PyTorch, a hand-written CUDA C++ operator, CUDA Graph, torch.compile and a CuTe DSL kernel, at 4 numbers and at 67,108,864 numbers. The chapter [`H100-PyTorch-Operator-to-Kernel/`](H100-PyTorch-Operator-to-Kernel/README.md) has the method, every table and the run files; the run of 3 December gives:

| Setting (3 December) | Kernels per call on the GPU | 4 numbers: per call | 67,108,864 numbers: per call |
|---|---|---|---|
| Eager PyTorch | 2 (`aten::mul`, `aten::add`) | 11.07 µs | 387.04 µs |
| CUDA Graph only | 2, replayed by 1 `cudaGraphLaunch` | 3.56 µs | 388.24 µs |
| torch.compile only | 1 `triton_poi_fused_add_mul_0` | 24.78 µs | 233.14 µs |
| Both | 1 | 2.73 µs | 231.85 µs |

CUDA Graph removes launch cost and leaves the GPU work unchanged; torch.compile removes a kernel and the memory traffic between the two. A hand-written fused CUDA C++ kernel was 1.41 times faster than eager at the large size (0.3851 → 0.2737 ms per call) and, like torch.compile, rounds once, so 10,664,192 of 67,108,864 results differ from eager in the last bit. Written in CuTe DSL, the same kernel took 221.47 µs with 4 numbers per thread and 31,368.51 µs with a single block. A captured graph keeps the input shape it was captured with, and torch.compile's first call took 1.037 to 2.316 s. Limits: one GPU, one boot per run, and a memory-bound model by design.

### Result 6: One matrix multiply on an Azure MI300X: tutorial kernels, hipBLASLt, a decoder layer and the registers

Five runs on 7 and 8 December 2026 on an Azure `Standard_ND96isr_MI300X_v5` Spot VM (container `rocm/dev-ubuntu-24.04:7.2.4-complete`, `torch 2.14.1+rocm7.2`, `flydsl 0.5.5`) followed `C = A·Bᵀ` with `M = N = K = 32` and `C[3,5] = 768` from Python to one GPU wave, and ran the FlyDSL GEMM tutorial at its full size. The chapter [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md) has the method, every table and the run files; at 8192 × 9728 × 8192 on 7 December:

| Kernel | Median of 3 runs | TFLOPS |
|---|---|---|
| Tutorial v0, 128 × 128 blocks | 3518.9 µs | 371.0 |
| Tutorial v1, 256 × 256 blocks through LDS | 2920.4 µs | 447.1 |
| Tutorial v2, v1 plus a software pipeline | 1979.8 µs | 659.5 |
| PyTorch `torch.matmul`, hipBLASLt `…MT256x224x64…` kernel | 2068.4 µs | 631.2 |

PyTorch's `nn.Linear` reaches that hipBLASLt kernel through `aten::mm` and `hipExtModuleLaunchKernel`, from a lazily loaded code object of 412 kernels. A workgroup with 64 KB of LDS occupies a whole compute unit, so 304 v2 workgroups take 537.2 µs and 323 take 910.1 µs. In layer 0 of Qwen2.5-7B-Instruct at 2,048 tokens the seven projections take 75.0% of GPU time, and moving all seven to tutorial v2 made the layer slower (2,487.0 → 3,463.0 µs). rocgdb stopped the single wave of the v0 kernel and showed accumulator `a3` of lane 5 holding 384 and then 768; the hipBLASLt kernel, without debug information, never stopped. Limits: one VM, Spot priority, and the tutorial's kernels tuned for one shape.

### Result 7: Which kernel aiter runs for one FP8 matrix multiply on an Azure MI300X

Two runs on 14 December 2026 on an Azure `Standard_ND96isr_MI300X_v5` Spot VM (container `lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213`, aiter `09497204`, SGLang `91375a40`, GPU 0) followed one block-scaled FP8 multiply with `N = 4,096`, `K = 2,048` and every output equal to 17,408, from aiter's table lookup to a whole model. The chapter [`MI300X-GEMM-Kernel-Selection-by-Shape/`](MI300X-GEMM-Kernel-Selection-by-Shape/README.md) has the method, every table and the run files; default kernel against the tuned table, HIP graph, median per call:

| M (tokens) | Default CK 64×64×128 | Tuned table (winner) | Speed-up |
|---|---|---|---|
| 1 | 9.16 µs | 5.70 µs (CKTile 16×64×512) | 1.61× |
| 1,024 | 31.15 µs | 23.58 µs (ASM 128×128) | 1.32× |
| 4,096 | 100.70 µs | 82.41 µs (Opus 128×128×128) | 1.21× |
| 16,384 | 380.46 µs | 301.37 µs (Opus 128×128×128) | 1.26× |

aiter's shipped tables have no row for gfx942 with 304 compute units, so without a tuned table all four shapes run the same default kernel. The tuner tried 135 candidates per shape in 1,073.1 s, 984.2 s of it compiling one module. At M = 1 the winner depends on the timing method: with 101 rotating inputs (about 848 MB, more than the 256 MB last-level cache) CKTile wins, with one input CK 16×64×256 wins. In Qwen3-1.7B-FP8 served by SGLang, the image as shipped does not start with aiter on; after a one-line dtype fix, the table makes decode 1.56 times as fast (3.055 → 1.953 ms per token) and a 1,024-token prefill 14% slower (31.57 → 36.06 ms). Limits: one GPU, one N and K for the single multiply, one request in the whole model.

### Result 8: Why an Azure MI300X runs a large matrix multiply at about half its datasheet peak

One run on 17 December 2026 on an Azure `Standard_ND96isr_MI300X_v5` Spot VM (container `rocm/dev-ubuntu-24.04:7.2.4-complete`, `hipblaslt-bench` built from the `rocm-7.2.4` tag of `ROCm/rocm-libraries`, GPU 0) ran the three `hipblaslt-bench` commands of AMD's blog post on Max-Achievable FLOPs (MAF), read the clock of each of the 8 XCDs and the socket power, and split the gap to the datasheet peak. The chapter [`MI300X-Max-Achievable-FLOPS/`](MI300X-Max-Achievable-FLOPS/README.md) has the method, every table and the run files; median of 3 runs:

| Precision | Measured (share of the datasheet peak) | Datasheet peak at 2,100 MHz | Clock under load | Peak at that clock | Measured as share of it |
|---|---|---|---|---|---|
| BF16 | 697.0 TFLOPS (53.3%) | 1,307.4 TFLOPS | 1,189 MHz | 740.3 TFLOPS | 94.2% |
| FP16 | 653.0 TFLOPS (49.9%) | 1,307.4 TFLOPS | 1,114 MHz | 693.6 TFLOPS | 94.2% |
| FP8 | 1,270.5 TFLOPS (48.6%) | 2,614.9 TFLOPS | 1,221 MHz | 1,520.4 TFLOPS | 83.6% |

In every sampled run the median socket power under load was 741.5 to 750.0 W against a 750.0 W cap. Of the 46.7% BF16 loses against the datasheet peak, the lower clock accounts for 43.4 points and everything else for 3.3. With all-zero input the same BF16 multiply runs at 1,672 MHz and 988.3 TFLOPS under the same 750 W, and hipBLASLt's kernels cut the output into exactly 304 tiles, one per compute unit. Limits: one GPU, runs of 1.4 to 11.5 s, and a hipBLASLt build different from the one in AMD's post.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Results 1, 2 and 4: reading public source code, official documentation and vendor specifications | no benchmark and no GPU run for these results | not recorded | no Azure resource recorded |
| E1 software rasterizer, `640 × 480` | Azure `Standard_NV6ads_A10_v5` (NVIDIA A10-24Q vGPU), Canada Central; pure Python on the CPU | 1346.81 ms | under 0.01 USD |
| E2 ray tracer, showcase scene, `320 × 240` | same VM; pure Python on the CPU | 4.68 s | under 0.01 USD |
| E2 ray tracer, same scene as E1, `640 × 480` | same VM; pure Python on the CPU | 169 s | 0.03 USD |
| E3 pixel comparison of E1 and E2 | same VM | not recorded | 0.545 USD per hour (Canada Central) |
| E4 Blender EEVEE and Cycles at 640 width | same VM; EEVEE on the GPU (OpenGL), Cycles fell back to the CPU | EEVEE 2.37 s, Cycles 7.24 s | under 0.01 USD |
| E5 `nvidia-smi` sampling of the idle GPU | NVIDIA A10-24Q vGPU, the GPU name the CSV records, which is the GPU of the same VM | 30 one-second samples, 10:56:36 to 10:57:05 on 22 April 2026 | under 0.01 USD |
| Result 5: 6 runs, 2 to 4 December 2026 | Azure `Standard_NC40ads_H100_v5` (1 × NVIDIA H100 NVL), Spain Central, pay-as-you-go | 45.32 minutes of VM time, start request to deallocated | 6.85 USD at 9.074 USD per hour |
| Result 6: 5 runs, 7 and 8 December 2026 | Azure `Standard_ND96isr_MI300X_v5` (8 × AMD Instinct MI300X), West US, Spot | 101.02 minutes of VM time, running to deallocated | 22.37 USD at 13.287124 USD per hour |
| Result 7: 2 runs, 14 December 2026 | Azure `Standard_ND96isr_MI300X_v5` (8 × AMD Instinct MI300X, GPU 0 used), West US, Spot | 74.13 minutes of VM time, running to deallocated | 16.41 USD at 13.287124 USD per hour |
| Result 8: 1 run, 17 December 2026 | Azure `Standard_ND96isr_MI300X_v5` (8 × AMD Instinct MI300X, GPU 0 used), West US, Spot | 12.97 minutes of VM time, running to deallocated | 2.87 USD at 13.287124 USD per hour |
| Offline tests (step 1) | your machine; Python standard library only | under 2 seconds for 40 tests | no Azure charge |

Where these come from: the E1, E2 and E4 times, the VM size and the region are in [`GPU-3D-Rendering-and-Reconstruction/README.md`](GPU-3D-Rendering-and-Reconstruction/README.md) (the E1 step table, the E2 parameter table and speed comparison, the E4 table, and the environment table under "Running on Azure"); that chapter records no run date for E1 to E4 and no time for E3. The E5 times are the timestamps in [`GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv`](GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv) (a Git LFS object), written by [`e5_gpu_core_monitor.sh`](GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh) with `DURATION=30` and `INTERVAL=1`. The offline-test time comes from running `python -m unittest discover -s tests` three times on 9 December 2026 on Windows 11 with Python 3.13.17; the median run printed `Ran 40 tests in 1.059s` and took 1.22 s including interpreter start. Cost is the measured time multiplied by 0.545 USD per hour, the Linux pay-as-you-go list price of `Standard_NV6ads_A10_v5` in Canada Central read from the Azure Retail Prices API on 8 December 2026: the E2 same-scene run comes to 169 s × 0.545 / 3600 = 0.026 USD, and each other measured run to less than 0.01 USD. The figures leave out VM setup, software and Blender installation, idle time between runs, disks, network and model tokens; this folder records none of them. The Result 5 and Result 6 times are the power timestamps of each run in [`H100-PyTorch-Operator-to-Kernel/runs/runs.json`](H100-PyTorch-Operator-to-Kernel/runs/runs.json) and [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/runs.json`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/runs.json), with one row per run in each chapter's Time and cost section; cost is the VM time multiplied by the Linux list price in each file (pay-as-you-go for the H100 VM, Spot for the MI300X VM), read from the Azure Retail Prices API on 9 December 2026, and leaves out disks and network.

## Steps

Follow these steps to run the offline verification suite locally and, optionally, reproduce the CPU/GPU rendering scripts in `GPU-3D-Rendering-and-Reconstruction/` or repeat the measured H100 and MI300X runs with the steps of those four chapters.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git sparse-checkout`, `python -m unittest discover -s tests -v` | seconds |
| 2 | your machine (optional) | run E1 rasterizer, E2 ray tracer, and E3 pixel comparison on CPU | `e1_software_rasterizer.py`, `e2_ray_tracer.py`, `e3_compare_results.py` | E1: 1.3 s; E2: 4.68 s (`320 × 240`) or 169 s (`640 × 480`); E3: not recorded |
| 3 | Linux GPU VM (optional) | run E4 Blender EEVEE vs Cycles and E5 `nvidia-smi` monitor | `xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py`, `bash scripts/e5_gpu_core_monitor.sh idle` | E4: 2.37 s + 7.24 s at 640 width (`1920 × 1080` defaults not recorded); E5: 30 s |
| 4 | Linux with an NVIDIA GPU, or an Azure H100 VM (optional) | repeat the runs of Result 5 | `python3 tiny_graph.py …`, `bash run_*.sh` ([H100 chapter steps](H100-PyTorch-Operator-to-Kernel/README.md#steps)) | 5.53 to 12.8 minutes of VM time per full run |
| 5 | Azure MI300X VM (optional) | repeat the runs of Result 6 | `docker run …`, `bash /work/src/cenv.sh`, `python3 example_32x32x32.py` … ([MI300X chapter steps](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md#steps)) | 9.32 to 39.95 minutes of VM time per run |
| 6 | Azure MI300X VM (optional) | repeat the runs of Result 7 | `bash /mnt/gemm-shape/src/run_vm.sh`, `bash /mnt/gemm-r2/src/run_vm.sh` ([chapter steps](MI300X-GEMM-Kernel-Selection-by-Shape/README.md#steps)) | 37.4 and 36.73 minutes of VM time for the two runs |
| 7 | Linux machine with Docker, then an Azure MI300X VM (optional) | rebuild `hipblaslt-bench` and repeat the run of Result 8 | `bash local/build_host.sh ~/maf_build`, `bash /mnt/maf/src/run_vm.sh` ([chapter steps](MI300X-Max-Achievable-FLOPS/README.md#steps)) | 197 s to compile the benchmark; 12.97 minutes of VM time for the run |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, network, or third-party packages. Tested with Python 3.13 on Windows.
- **CPU rendering scripts E1–E3 (Step 2).** Python 3 with `numpy` and `Pillow` (see [`GPU-3D-Rendering-and-Reconstruction/requirements.txt`](GPU-3D-Rendering-and-Reconstruction/requirements.txt)); `e3_compare_results.py` uses a built-in SSIM function and does not import `scikit-image`.
- **Blender benchmark E4 and GPU monitor E5 (Step 3).** A Linux host with Blender (`bpy`), `xvfb`, and `nvidia-smi` (originally run on Azure `Standard_NV6ads_A10_v5`, Ubuntu `22.04.5 LTS`, Blender `3.0.1`, Driver `550.144.06`). Both scripts write under `/root/rendering-experiments/` by default and need write access there (or an edited copy).
- **H100 and MI300X runs (Steps 4 to 7).** Step 4 needs Ubuntu with an NVIDIA driver, the CUDA Toolkit 12.8 and internet access to `download.pytorch.org` and `pypi.org`; its full runs used `Standard_NC40ads_H100_v5` at 9.074 USD per hour. Step 5 needs a gfx942 GPU (tested on `Standard_ND96isr_MI300X_v5`, Spot, 13.287124 USD per hour), Docker and internet access to Docker Hub, `download.pytorch.org`, `pypi.org`, GitHub and Hugging Face. Step 6 uses the same VM size and also downloads Qwen3-1.7B-FP8 from Hugging Face. Step 7 uses the same VM size and builds `hipblaslt-bench` in Docker from GitHub source. Each chapter lists its exact versions; deallocate the VM when you finish.
- **Git LFS (optional).** Run `git lfs pull` if you need the raw bytes of `GPU-3D-Rendering-and-Reconstruction/data/e3_results.json` (729 B) and `e5_idle_gpu.csv` (2,228 B) instead of the tables in the chapter README.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain

python -m unittest discover -s tests -v
```

The last command needs no GPU or external package and ends with:

```text
Ran 40 tests in <n>s

OK
```

### 2. Run the software rasterizer, ray tracer, and pixel comparison (optional)

```bash
cd GPU-3D-Rendering-and-Reconstruction
pip install numpy Pillow
mkdir -p results/e1_rasterizer results/e2_raytracer

python3 scripts/e1_software_rasterizer.py --width 640 --height 480
python3 scripts/e2_ray_tracer.py --width 320 --height 240 --scene showcase --max-depth 3
python3 scripts/e2_ray_tracer.py --width 640 --height 480 --scene match_e1 --max-depth 0
python3 scripts/e3_compare_results.py \
  --img1 results/e1_rasterizer/e1_final_render.png \
  --img2 results/e2_raytracer/e2_match_e1_render.png
```

Create `results/e1_rasterizer` and `results/e2_raytracer` before running E1 and E2 because neither script calls `os.makedirs`. E1 writes `e1_final_render.png`, `e1_zbuffer.png`, `step4_vertices_projected.png`, and `e1_results.json`; E2 writes `e2_showcase_render.png`, `e2_match_e1_render.png`, and `e2_results.json`; E3 prints `MSE`, `SSIM`, and the pixel-difference breakdown and writes `results/e3_comparison/e3_comparison.png`, `e3_diff_heatmap.png`, and `e3_results.json`.

### 3. Run the Blender benchmark and GPU utilization monitor (optional)

```bash
cd GPU-3D-Rendering-and-Reconstruction
xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py
bash scripts/e5_gpu_core_monitor.sh idle
```

E4 prints EEVEE and Cycles render times and writes `e4_eevee_render.png`, `e4_cycles_render.png`, and `e4_results.json` under `/root/rendering-experiments/results/e4_blender` using the script defaults (`1920 × 1080`, EEVEE 64 samples, Cycles 256 samples). E5 samples `nvidia-smi` for 30 seconds at 1-second intervals, writes `/root/rendering-experiments/results/e5_gpu/e5_idle_gpu.csv`, and prints average/max GPU utilization, memory utilization, and power.

### 4. Repeat the H100 runs of Result 5 (optional)

The [H100 chapter steps](H100-PyTorch-Operator-to-Kernel/README.md#steps) run the small programs of its Result 5 on any NVIDIA GPU and repeat each full run on an H100 VM. For example, from this folder on a machine with CUDA PyTorch:

```bash
cd H100-PyTorch-Operator-to-Kernel/runs/2026-12-04_graph_replay_and_shapes
python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"
```

It prints `shape (1, 4)` and the three rows `[12, 42, 92, 162]`, `[52, 122, 212, 322]` and `[92, 202, 332, 482]` of [`04_graph_values.txt`](H100-PyTorch-Operator-to-Kernel/runs/2026-12-04_graph_replay_and_shapes/out/04_graph_values.txt). The run scripts, their working folders, the status line each prints and an "If a step stops" table are in that chapter.

### 5. Repeat the MI300X runs of Result 6 (optional)

The [MI300X chapter steps](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md#steps) start the ROCm 7.2.4 container on an MI300X VM, install PyTorch, FlyDSL and the tutorial at commit `024cc58c`, and run each part of Result 6. The first example prints:

```text
C[3,5] = 768.0
C[0,0] = 32.0  C[31,31] = 32768.0
same as torch: True
```

as in [`out/ex32.log`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/2026-12-07_flydsl_gemm_v0_to_v2/out/ex32.log). Wait until the host lists 8 gfx942 agents before creating the container; that chapter's "If a step stops" table covers this and the other failures seen in the runs.

### If a step stops

| You see | Do |
|---|---|
| `FileNotFoundError` saving `results/e1_rasterizer/...` or `results/e2_raytracer/...` | run `mkdir -p results/e1_rasterizer results/e2_raytracer` inside `GPU-3D-Rendering-and-Reconstruction/` before invoking E1 or E2 |
| `⚠️ 尺寸不匹配！ resize img2 to match img1` in `e3_compare_results.py` | pass matching `--width` and `--height` (for example `640` and `480`) to both E1 and E2 `match_e1`, or accept the automatic LANCZOS resize |
| `ModuleNotFoundError: No module named 'bpy'` running `e4_blender_benchmark.py` | launch the script through Blender (`xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py`) rather than system Python |
| `PermissionError` creating `/root/rendering-experiments/results/...` in E4 or E5 | run in a container/VM where `/root` is writable, or copy the script and change `OUTPUT_DIR` to a local writable folder |
| `⚠️ GPU 不可用，回退 CPU:` or `0%` GPU utilization in Blender Cycles on a vGPU | expected on virtualized GPUs such as Azure A10-24Q where Cycles cannot bind the vGPU as a CUDA render device; Cycles falls back to CPU |
| All-black Cycles image or `Filmic` color-management warning in headless Blender | check the Blender installation's OpenColorIO (`OCIO`) / color-management data files on headless Linux |
| `nvidia-smi: command not found` or empty rows in `e5_gpu_core_monitor.sh` | run E5 on a host with an NVIDIA GPU and working `nvidia-smi` driver |
| `version https://git-lfs.github.com/spec/v1` inside `e3_results.json` or `e5_idle_gpu.csv` | run `git lfs pull` to download the raw LFS objects, or read the full measured tables in `GPU-3D-Rendering-and-Reconstruction/README.md` |
