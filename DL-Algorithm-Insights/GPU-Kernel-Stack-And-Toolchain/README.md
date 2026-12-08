# GPU Kernel Stack and Toolchain: PyTorch Operators to MLIR Lowering, 3D Rendering Roots, and Groq LPU

[![Topic](https://img.shields.io/badge/topic-GPU%20Kernel%20Stack%20%C2%B7%20MLIR%20%C2%B7%20LPU-0078D4)](#purpose)
[![Stack](https://img.shields.io/badge/stack-CUDA%20%C2%B7%20ROCm%20%C2%B7%20Triton%20%C2%B7%20FlyDSL%20%C2%B7%20AITER-0078D4)](#results)
[![Work dates](https://img.shields.io/badge/work%20dates-2026--04%20to%202026--08-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Inference engineers frequently combine GPU platforms, operator libraries, kernel domain-specific languages (DSLs), compiler intermediate representations (IR), and accelerator hardware into one flat vocabulary. Mixing those layers turns kernel debugging, layout verification, and hardware comparison into guesswork. This topic folder pairs the five-source GPU kernel toolchain guide with three standalone chapter folders merged on 7 December 2026 ([`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/), [`GPU-3D-Rendering-and-Reconstruction/`](GPU-3D-Rendering-and-Reconstruction/), and [`NVIDIA-Groq-LPU-Architecture/`](NVIDIA-Groq-LPU-Architecture/)) to answer four questions:

1. How does one line of PyTorch (`torch.matmul`) travel through the runtime stack, and where do Triton, Gluon, FlyDSL, Composable Kernel (CK), AITER, and HIP/CUDA C++ sit?
2. How does a Python GPU kernel lower from Tile and Layout descriptions through MLIR dialects to NVIDIA NVVM and AMD ROCDL machine code?
3. How did GPU architecture evolve from 3D graphics rendering to AI inference, and what do from-scratch rasterization, ray tracing, and Blender runs measure on an Azure A10 VM?
4. How does NVIDIA Groq 3 LPU's Tensor Streaming Processor (TSP) architecture differ from a GPU, and how does an LPX rack pair with Vera Rubin NVL72 for decode?

The answers are under [Results](#results). The full five-source guide (all 6 overview figures, 43 source-detail figures, tables, and merge hashes) lives in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); the three merged chapters remain unchanged in [`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/), [`GPU-3D-Rendering-and-Reconstruction/`](GPU-3D-Rendering-and-Reconstruction/), and [`NVIDIA-Groq-LPU-Architecture/`](NVIDIA-Groq-LPU-Architecture/). To run the offline checks or reproduce the CPU/GPU rendering scripts, follow [Steps](#steps) and [`docs/TESTING.md`](docs/TESTING.md).

<img src="images/m01_fig1_two_chains.png" width="900" alt="Two separate chains in one GPU software stack. Left: Runtime Invocation Chain (each request) goes from PyTorch or Inference Engine to Operator Interface, Backend Dispatch, Compiled Kernel Binary, and GPU Driver and Hardware. Right: Kernel Build Chain (compile or build time) goes from Programming Model (Triton, Gluon, FlyDSL, CuTe DSL, CK, HIP/CUDA C++) to Layout and Tiling, Compiler and Lowering (MLIR, LLVM, nvcc, hipcc), and Executable Artifact (PTX, CUBIN, HSACO), which feeds the compiled kernel binary.">


What the figure shows: runtime selects and invokes a precompiled kernel on each call, whereas Triton, Gluon, FlyDSL, CuTe DSL, and CK operate in the separate build chain that produces that binary beforehand. It is an original explanatory diagram by the author.

Four things to know before you start: the material spans April to August 2026 (`NVIDIA-Groq-LPU-Architecture` updated 10 April 2026 and first committed 15 June 2026, `GPU-3D-Rendering-and-Reconstruction` first committed 15 June 2026, the five-source guide and `Tile-Layout-MLIR-Lowering` first committed 28 August 2026 with FlyDSL `0.3.2` docs) and the three chapter folders were merged here on 7 December 2026 with their files untouched; [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and [`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/) explain architecture and compiler mechanics from public source and official docs without new end-to-end GPU benchmarks, and the full text of `Tile-Layout-MLIR-Lowering/` is in Chinese only ([`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md)); the raw JSON/CSV data files in `GPU-3D-Rendering-and-Reconstruction/data/` are stored via Git LFS and the E4/E5 scripts hardcode `/root/rendering-experiments/` output paths; and `NVIDIA-Groq-LPU-Architecture/` compiles vendor-published GTC 2026 and Groq specifications where on-chip KV Cache management is undisclosed and whether Groq 3 LPU carries HBM4 is unconfirmed.

## Results

Four results, in the order of the work:

1. [Two separate chains, an eight-layer GPU stack, and explicit layout addressing](#result-1-two-separate-chains-an-eight-layer-gpu-stack-and-explicit-layout-addressing): runtime invocation and kernel build are separate chains across 8 NVIDIA/AMD layers and 6 kernel paths; `Index = dot(Coord, Stride)` maps coordinate `(1, 2)` on a `2 × 4` matrix to offset 6 (`Stride=(4, 1)`) versus 5 (`Stride=(1, 2)`), a worst-case 32-bank shared-memory conflict serializes accesses 32 times slower, Global-to-LDS vectorized copies move 128 bits, SGLang snapshot `878fff156` uses `x = 16 / dtype_size` for `vectorized_5d`, and FlyDSL `0.3.0` introduced breaking API removals over `0.2.x`.
2. [Python tile and layout lowering through MLIR to NVVM and ROCDL](#result-2-python-tile-and-layout-lowering-through-mlir-to-nvvm-and-rocdl): as of 28 August 2026 public MLIR, CuTe DSL/NVVM, and FlyDSL `0.3.2` documentation, 4 independent decisions (Tile, Layout, Movement, Schedule — illustrated with a `128 × 128` CTA/Workgroup tile, `64 × 64` Warp/Wave tile, and K step 32 across 14 figures and 16 official sources) lower through a hybrid AST-rewrite/tracing frontend, multi-level MLIR dialects, `nvvm` or `rocdl` target dialects, and LLVM IR to SASS or AMDGPU `gfx` instructions.
3. [GPU architecture from 3D rendering to AI inference on Azure A10](#result-3-gpu-architecture-from-3d-rendering-to-ai-inference-on-azure-a10): on an Azure `Standard_NV6ads_A10_v5` (A10-24Q vGPU, Blender `3.0.1`), E1 software rasterization (`640 × 480`, 12 vertices, 14 triangles) took 1346.81 ms with rasterization itself at 1296.47 ms (96.3%); E2 ray tracing took 4.68 s at `320 × 240` (76,800 primary rays, 60.9 µs/pixel) and 169 s at `640 × 480` (130x slower than E1 at 1.3 s); E3 pixel comparison measured MSE 3577.58 and SSIM -0.07 with 38.2% large-difference pixels; and E4 Blender rendered EEVEE in 2.37 s (32 samples) versus Cycles in 7.24 s (64 samples, CPU fallback).
4. [NVIDIA Groq 3 LPU TSP architecture and Vera Rubin NVL72 integration](#result-4-nvidia-groq-3-lpu-tsp-architecture-and-vera-rubin-nvl72-integration): GTC 2026 public specs list 500 MB on-chip SRAM, 150 TB/s bandwidth, 1.2 PFLOPS (FP8), 98B transistors, shared ICU under 3% area, and 100-bit TruePoint accumulation per chip; an LPX rack holds 256 LPUs with 128 GB SRAM, 315 PFLOPS, 40 PB/s memory bandwidth, and 640 TB/s scale-up; and NVIDIA reports 35× throughput, 1000+ TPS/User, and $3/Mtok at 400K context for Vera Rubin NVL72 plus LPX versus Blackwell alone.

Where they come from: Result 1 comes from the five-source guide first committed on 28 August 2026 in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (tracing SGLang commit `878fff156`, `ROCm/aiter`, `ROCm/FlyDSL`, `ROCm/mori`, and NVIDIA CUTLASS docs). Result 2 comes from [`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md) (with English pointer [`Tile-Layout-MLIR-Lowering/README.md`](Tile-Layout-MLIR-Lowering/README.md)), first committed on 28 August 2026. Result 3 comes from [`GPU-3D-Rendering-and-Reconstruction/README.md`](GPU-3D-Rendering-and-Reconstruction/README.md) (first tracked commit 15 June 2026; exact test date not recorded in text) and its scripts [`e1_software_rasterizer.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e1_software_rasterizer.py), [`e2_ray_tracer.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e2_ray_tracer.py), [`e3_compare_results.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e3_compare_results.py), [`e4_blender_benchmark.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e4_blender_benchmark.py), and [`e5_gpu_core_monitor.sh`](GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh). Result 4 comes from [`NVIDIA-Groq-LPU-Architecture/README.md`](NVIDIA-Groq-LPU-Architecture/README.md) (updated 10 April 2026, first committed 15 June 2026). Offline test details are in [`docs/TESTING.md`](docs/TESTING.md).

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
| Offline tests (step 1) | your machine; Python standard library only | under 1 second for 20 tests | no Azure charge |

Where these come from: the E1, E2 and E4 times, the VM size and the region are in [`GPU-3D-Rendering-and-Reconstruction/README.md`](GPU-3D-Rendering-and-Reconstruction/README.md) (the E1 step table, the E2 parameter table and speed comparison, the E4 table, and the environment table under "Running on Azure"); that chapter records no run date for E1 to E4 and no time for E3. The E5 times are the timestamps in [`GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv`](GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv) (a Git LFS object), written by [`e5_gpu_core_monitor.sh`](GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh) with `DURATION=30` and `INTERVAL=1`. The offline-test time comes from running `python -m unittest discover -s tests` on 8 December 2026 on Windows 11 with Python 3.13.17: `Ran 20 tests in 0.111s`, 0.26 s including interpreter start. Cost is the measured time multiplied by 0.545 USD per hour, the Linux pay-as-you-go list price of `Standard_NV6ads_A10_v5` in Canada Central read from the Azure Retail Prices API on 8 December 2026: the E2 same-scene run comes to 169 s × 0.545 / 3600 = 0.026 USD, and each other measured run to less than 0.01 USD. The figures leave out VM setup, software and Blender installation, idle time between runs, disks, network and model tokens; this folder records none of them.

## Steps

Follow these steps to run the offline verification suite locally and, optionally, reproduce the CPU/GPU rendering scripts in `GPU-3D-Rendering-and-Reconstruction/`.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git sparse-checkout`, `python -m unittest discover -s tests -v` | seconds |
| 2 | your machine (optional) | run E1 rasterizer, E2 ray tracer, and E3 pixel comparison on CPU | `e1_software_rasterizer.py`, `e2_ray_tracer.py`, `e3_compare_results.py` | E1: 1.3 s; E2: 4.68 s (`320 × 240`) or 169 s (`640 × 480`); E3: not recorded |
| 3 | Linux GPU VM (optional) | run E4 Blender EEVEE vs Cycles and E5 `nvidia-smi` monitor | `xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py`, `bash scripts/e5_gpu_core_monitor.sh idle` | E4: 2.37 s + 7.24 s at 640 width (`1920 × 1080` defaults not recorded); E5: 30 s |

Prerequisites:

- **Offline checks (Step 1).** Python 3 standard library only; no GPU, network, or third-party packages. Tested with Python 3.13 on Windows.
- **CPU rendering scripts E1–E3 (Step 2).** Python 3 with `numpy` and `Pillow` (see [`GPU-3D-Rendering-and-Reconstruction/requirements.txt`](GPU-3D-Rendering-and-Reconstruction/requirements.txt)); `e3_compare_results.py` uses a built-in SSIM function and does not import `scikit-image`.
- **Blender benchmark E4 and GPU monitor E5 (Step 3).** A Linux host with Blender (`bpy`), `xvfb`, and `nvidia-smi` (originally run on Azure `Standard_NV6ads_A10_v5`, Ubuntu `22.04.5 LTS`, Blender `3.0.1`, Driver `550.144.06`). Both scripts write under `/root/rendering-experiments/` by default and need write access there (or an edited copy).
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
Ran 20 tests in <n>s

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
