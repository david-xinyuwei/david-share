# INT4 and NVFP4 on NVIDIA B300: INT4 Weights Are Multiplied as BF16, NVFP4 Uses the FP4 Tensor Core Instruction

[![Target](https://img.shields.io/badge/target-B300%20%2F%20GB300%20sm__103a%20%C2%B7%20compiled%2C%20not%20run-0078D4)](#purpose)
[![Run](https://img.shields.io/badge/run-CPU%20only%20%C2%B7%2020%E2%80%9321%20Dec%202026-0078D4)](#results)
[![Stack](https://img.shields.io/badge/stack-Triton%203.6.0%20%C2%B7%20ptxas%2012.9%20%C2%B7%20cuobjdump%2013.5-0078D4)](#steps)
[![Models](https://img.shields.io/badge/models-Qwen3--8B%20INT4%20%C3%972%20%C2%B7%20NVFP4%20%C3%972-0078D4)](#result-3-the-four-checkpoints-quantize-the-same-6946-billion-weights)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](#1-get-the-files-and-run-the-offline-tests)

Author: Xinyu Wei · [中文](README_CN.md) · part of [LLM Quantization Methods Compared](../readme.md)

## Purpose

Hugging Face has the same Qwen3-8B in two 4-bit formats: INT4 (Qwen's own `Qwen/Qwen3-8B-AWQ` and Red Hat's `RedHatAI/Qwen3-8B-quantized.w4a16`) and NVFP4 (`nvidia/Qwen3-8B-NVFP4` and `RedHatAI/Qwen3-8B-NVFP4`). Both store 4-bit weights, and the files are close in size: 6.10 GB and 6.40 GB. On an NVIDIA B300 they do not take the same path through the GPU. This chapter shows what a B300 multiplies in each case without a B300: it compiles one Triton matrix multiplication for the B300 instruction set on a CPU and reads the machine code, asks NVIDIA's assembler which input types the Blackwell tensor core instruction accepts, reads the file headers of the four checkpoints, and works through 32 numbers by hand. Five questions:

1. Does the tensor core instruction of the B300 take INT4?
2. What does a kernel with INT4 weights compile to on a B300, and what does unpacking the weights cost?
3. What do the four checkpoints store, part by part?
4. Which 4-bit layout loses less on real weights, and what makes the difference?
5. With FP8 weights and activations, is anything dequantized before the multiply?

The answers are under [Results](#results) with links to the run's files; [What this means on a B300](#what-this-means-on-a-b300) turns them into a recommendation, with spec-sheet arithmetic that is not a measurement; [Steps](#steps) rerun every program on a CPU and compare the output with the published logs.

<img src="images/nvidia-nvfp4-two-level-scaling.gif" width="760" alt="NVIDIA's animated diagram of NVFP4. Each value is FP4 E2M1: 1 sign bit, 2 exponent bits, 1 mantissa bit. Values are grouped in blocks of 16, each block with its own FP8 E4M3 scaling factor (per-block scaling), and the whole tensor has one FP32 E8M23 scaling factor on top (per-tensor scaling).">

Source: NVIDIA, [Introducing NVFP4 for Efficient and Accurate Low-Precision Inference](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/), NVIDIA Technical Blog, 24 June 2025, Figure 2 "NVFP4 two-level scaling per-block and per-tensor precision structure"; the post's animation, unchanged, read on 21 December 2026. What to look at: 16 FP4 values share one E4M3 scale, and the tensor shares one FP32 scale; the NVFP4 checkpoints of Result 3 store exactly these, and on a B300 the block scales go into the tensor core instruction together with the values (Result 1). An INT4 checkpoint stores 4-bit integers with one BF16 scale and one zero point per 128 weights instead.

```mermaid
flowchart TB
  subgraph HF["Hugging Face: the same Qwen3-8B in two 4-bit formats, file headers only"]
    direction LR
    I["INT4 checkpoints: Qwen3-8B-AWQ, RedHatAI w4a16<br/>4-bit integers, scale and zero point per 128<br/>activations stay BF16 (W4A16), 6.10 GB"]
    N["NVFP4 checkpoints: nvidia, RedHatAI<br/>FP4 E2M1, E4M3 scale per 16<br/>activations quantized to FP4 too (W4A4), 6.40 GB"]
  end
  subgraph CPU["On a CPU: Triton 3.6.0 compiles one GEMM for GB300 / B300 (sm_103a)"]
    direction LR
    W["W4A16 kernel: unpack, subtract 8, to BF16, times scale<br/>then UTCHMMA, kind::f16<br/>LOP3 1,340, PRMT 1,154"]
    M["MXFP4 kernel, tl.dot_scaled: FP4 bytes go in as they are<br/>UTCOMMA, kind::mxf4<br/>LOP3 249, PRMT 176"]
  end
  subgraph AS["ptxas-blackwell 12.9: which tcgen05.mma kinds does sm_103a accept?"]
    direction LR
    A["kind::i4<br/>Unknown modifier '.kind::i4'"]
    B["kind::mxf4nvf4, one scale per 16<br/>compiles to UTCOMMA.BLOCK16"]
  end
  I -->|"runs as"| W
  N -->|"closest Triton kernel"| M
  W -->|"no 4-bit integer kind to move to"| A
  M -->|"same instruction, NVFP4 kind"| B
```

What the diagram shows: the two kinds of checkpoint on top, the kernel each one needs in the middle with the instruction counts of its machine code (LOP3, a logic operation on three inputs, and PRMT, a byte permute, unpack and reorder packed 4-bit values), and at the bottom the assembler's answer that explains the difference. It is an original diagram; the numbers come from the logs linked under Results.

Five things to know before you start: everything ran on a CPU (WSL 2, Ubuntu 24.04) on 20 and 21 December 2026, and no kernel ran on a B200, a B300 or any other GPU, so there is no speed or power number, and the accuracy figures come from the model cards; B300 and GB300 share compute capability 10.3, the target that compilers call `sm_103a` ([CUDA GPU Compute Capability](https://developer.nvidia.com/cuda-gpus)), so the machine code labelled GB300 is the one a B300 runs, while their throughput specifications differ and are given separately; an instruction count is how often an instruction appears in the machine code of one kernel (`cuobjdump -sass`), not how often it runs; an error is the mean absolute difference between a value and the value read back after quantization; and the run files are as the run wrote them, with Chinese comments and labels, except that the absolute path of the run folder is removed from 2 lines of `out/probe_isa.log` and only the four GB300 kernels of Result 2 are kept of the 42 compiled ([`runs/published_changes.json`](runs/published_changes.json)).

## Results

Five results:

1. [The B300 tensor core instruction has FP4 kinds and no INT4 kind](#result-1-the-b300-tensor-core-instruction-has-fp4-kinds-and-no-int4-kind): ptxas-blackwell 12.9 rejects `tcgen05.mma` with `kind::i4` for `sm_103a` (B300) and for `sm_100a` (B200): `Unknown modifier '.kind::i4'`. The same instruction compiles with `kind::mxf4` (MXFP4) and with `kind::mxf4nvf4` (NVFP4, one scale per 16 values), which becomes `UTCOMMA.BLOCK16` on B300. The older `mma.sync` still takes 4-bit integers, but on B300 the assembler turns it into two INT8 operations.
2. [An INT4-weight kernel multiplies BF16 and pays for the unpacking](#result-2-an-int4-weight-kernel-multiplies-bf16-and-pays-for-the-unpacking): compiled for GB300, the W4A16 kernel uses `UTCHMMA` (`kind::f16`), the BF16 tensor core path, with 1,340 LOP3 and 1,154 PRMT instructions against 581 and 448 in the plain BF16 kernel. The MXFP4 kernel hands FP4 to `UTCOMMA` with 249 and 176.
3. [The four checkpoints quantize the same 6.946 billion weights](#result-3-the-four-checkpoints-quantize-the-same-6946-billion-weights): INT4 adds 0.136 GB of scales and zero points (4.156 bits per weight) and keeps activations in 16 bits; NVFP4 adds 0.434 GB of scales (4.5 bits per weight) and quantizes activations to 4 bits too. Embedding and lm_head stay BF16 in all four: 41% of the INT4 files, 39% of the NVFP4 files.
4. [Group size matters more than integer versus float](#result-4-group-size-matters-more-than-integer-versus-float): on real weights, INT4 with one scale per 128 values has 1.26 to 1.47 times the error of NVFP4; INT4 with one E4M3 scale per 16 values has 1.04 times. With one outlier among 32 activations, a single INT4 scale stores all 31 other values as 0; NVFP4's groups of 16 lose 15.
5. [FP8 applies the scales after the multiply and gets the same answer](#result-5-fp8-applies-the-scales-after-the-multiply-and-gets-the-same-answer): 32 FP8 products summed in FP32 (67,600) and scaled once give 3.9155, the same as dequantizing all 64 values first; the exact answer is 3.8848. With one scale per 16 values both orders give 3.8747. vLLM's Triton kernel for block-scaled FP8 applies the scales after each `tl.dot`.

Where they come from: everything comes from one run, [`runs/2026-12-20_cpu/`](runs/2026-12-20_cpu/). Results 1 and 2 come from [`out/probe_tcgen05_fp4.log`](runs/2026-12-20_cpu/out/probe_tcgen05_fp4.log), [`out/probe_tcgen05_i8.log`](runs/2026-12-20_cpu/out/probe_tcgen05_i8.log), [`out/probe_mma_types.log`](runs/2026-12-20_cpu/out/probe_mma_types.log) and [`out/probe_isa.log`](runs/2026-12-20_cpu/out/probe_isa.log), with the machine code of the four GB300 kernels in [`out/isa/`](runs/2026-12-20_cpu/out/isa/); Result 3 from [`out/model_parts.log`](runs/2026-12-20_cpu/out/model_parts.log); Result 4 from [`out/real_weights_4bit.log`](runs/2026-12-20_cpu/out/real_weights_4bit.log) and [`out/quant32.log`](runs/2026-12-20_cpu/out/quant32.log); Result 5 from [`out/fp8_example.log`](runs/2026-12-20_cpu/out/fp8_example.log), [`out/int8_vs_fp8.log`](runs/2026-12-20_cpu/out/int8_vs_fp8.log), [`out/read_headers.log`](runs/2026-12-20_cpu/out/read_headers.log) and [`out/vllm_block_fp8.log`](runs/2026-12-20_cpu/out/vllm_block_fp8.log). [`runs/make_summary.py`](runs/make_summary.py) collects every number below into [`runs/summary.json`](runs/summary.json), and [`images/make_charts.py`](images/make_charts.py) draws both figures from it. The pages quoted here are listed with their URLs, read time and SHA-256 in [`runs/sources.json`](runs/sources.json).

<img src="images/gb300-isa-en.png" width="900" alt="Grouped bar chart: one Triton GEMM compiled for GB300 (sm_103a, the B300 instruction set) with four input types, counting LOP3 and PRMT instructions in the machine code. BF16 x BF16 with UTCHMMA kind::f16: LOP3 581, PRMT 448. FP8 x FP8 with UTCQMMA kind::f8f6f4: 558 and 448. BF16 x INT4 weights with UTCHMMA kind::f16: 1,340 and 1,154, annotated: INT4 weights are unpacked and multiplied as BF16, +759 LOP3, +706 PRMT over the BF16 kernel. MXFP4 x MXFP4 with UTCOMMA kind::mxf4: 249 and 176. Footnote: Triton 3.6.0, 128 x 128 x 128 tiles, 4 warps; machine code read with cuobjdump 13.5; compiled on a CPU, not run.">

What the chart shows: the INT4-weight kernel (third pair of bars) has more than twice the LOP3 and PRMT instructions of the BF16 kernel and still multiplies on the BF16 path (`UTCHMMA`), while the MXFP4 kernel hands its 4-bit values and scales to `UTCOMMA` with the fewest. These are counts in the machine code, not executed instructions.

### Result 1: The B300 tensor core instruction has FP4 kinds and no INT4 kind

Blackwell's tensor core instruction is `tcgen05.mma`; its `kind` field names the input types. [`probe_tcgen05_fp4.py`](runs/2026-12-20_cpu/probe_tcgen05_fp4.py) takes the PTX that Triton wrote for the GB300 MXFP4 kernel, changes only the kind and the scale vector (for INT4 it takes the FP8 kernel's PTX), and gives it to ptxas-blackwell 12.9 for `sm_100a` (B200) and `sm_103a` (B300). [`probe_tcgen05_i8.py`](runs/2026-12-20_cpu/probe_tcgen05_i8.py) does the same for INT8:

| `tcgen05.mma` kind in the PTX | Input type | B200 (`sm_100a`) | B300 (`sm_103a`) |
|---|---|---|---|
| `kind::mxf4` | MXFP4: FP4 E2M1, one E8M0 scale per 32 values | compiles: `UTCOMMA` ×2 | compiles: `UTCOMMA` ×2 |
| `kind::mxf4nvf4`, `scale_vec::4X` | NVFP4: FP4 E2M1, one E4M3 scale per 16 values | compiles: `UTCOMMA.4X` ×2 | compiles: `UTCOMMA.BLOCK16` ×2 |
| `kind::i4` | INT4 | `Unknown modifier '.kind::i4'` | `Unknown modifier '.kind::i4'` |
| `kind::f8f6f4` | FP8, FP6, FP4 | compiles | compiles |
| `kind::i8` | INT8 | compiles | `Feature '.kind::i8' not supported on .target 'sm_103a'` |

The NVFP4 scales are part of the instruction: on B300 one `UTCOMMA.BLOCK16` takes the 4-bit values together with one scale per 16 of them. INT4 has no kind at all, on either chip. The older warp-level instruction `mma.sync` still accepts 4-bit integers, which [`probe_mma_types.py`](runs/2026-12-20_cpu/probe_mma_types.py) checks with one hand-written instruction per type: only the A100 gets a native INT4 operation (`IMMA.16864.S4.S4`); for H100, B200 and GB300 the assembler turns one INT4 `mma.sync` into two INT8 operations (`IMMA.16832.S8.S8` ×2, [`out/probe_mma_types.log`](runs/2026-12-20_cpu/out/probe_mma_types.log)). INT8 has a kind on B200 but not on B300, which matches NVIDIA's specifications: an HGX B200 with 8 GPUs lists 72 POPS of INT8 and 72 PFLOPS of FP8/FP6, an HGX B300 3 POPS against 72 PFLOPS, a factor of 24 ([NVIDIA HGX](https://www.nvidia.com/en-us/data-center/hgx/); "Specification in Sparse. Dense is ½ sparse spec shown."); the GB300 NVL72 rack lists 24 POPS against 720 PFLOPS, a factor of 30 ([NVIDIA GB300 NVL72](https://www.nvidia.com/en-us/data-center/gb300-nvl72/); "All Tensor Core specifications are with sparsity unless otherwise noted."). Limit: the assembler was only asked whether it accepts each instruction; the edited kernels did not run, and their scale layout was not adapted to the new kind.

### Result 2: An INT4-weight kernel multiplies BF16 and pays for the unpacking

[`kernels.py`](runs/2026-12-20_cpu/kernels.py) holds one tiled matrix multiplication, C = A × B, in six input types, and [`probe_isa.py`](runs/2026-12-20_cpu/probe_isa.py) compiles each for six chips. The loop of the W4A16 kernel `mm_w4a16`, lines 55 to 65 with the comments left out:

```python
for k0 in range(0, K, BK):
    rk = k0 + tl.arange(0, BK)
    a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0.0)
    rp = k0 // 2 + tl.arange(0, BK // 2)
    p = tl.load(b_ptr + rp[:, None] * N + rn[None, :])
    lo = (p & 0xF).to(tl.int8) - 8
    hi = (p >> 4).to(tl.int8) - 8
    b = tl.join(lo, hi).permute(0, 2, 1).reshape(BK, BN)
    s = tl.load(s_ptr + (k0 // BK) * N + rn)
    b = b.to(tl.bfloat16) * s[None, :]
    acc = tl.dot(a, b, acc)
```

The activations `a` are loaded as BF16 and left alone. Each byte of the weights holds two 4-bit values: the kernel takes the low and the high half, subtracts 8 (range −8 to 7), puts them back in K order, converts them to BF16 and multiplies them by the scale of their group. That is the dequantization; `tl.dot` then multiplies BF16 by BF16. Compiled for GB300 with 128 × 128 × 128 tiles, 4 warps and 3 pipeline stages:

| Kernel in `kernels.py` | What reaches the tensor core | Matrix instruction in the machine code | PTX instruction kind | LOP3 instructions | PRMT instructions |
|---|---|---|---|---|---|
| `mm_bf16` | BF16 × BF16 | `UTCHMMA` ×16 | `kind::f16` | 581 | 448 |
| `mm_fp8` | FP8 E4M3 × FP8 E4M3 | `UTCQMMA` ×8 | `kind::f8f6f4` | 558 | 448 |
| `mm_w4a16` | BF16 activations × INT4 weights converted to BF16 | `UTCHMMA` ×16 | `kind::f16` | 1,340 | 1,154 |
| `mm_w8a16` | BF16 activations × INT8 weights converted to BF16 | `UTCHMMA` ×16 | `kind::f16` | 961 | 896 |
| `mm_mxfp4` | MXFP4 × MXFP4 with their scales | `UTCOMMA` ×2 | `kind::mxf4.block_scale` | 249 | 176 |
| `mm_int8` | INT8 × INT8 | `IMMA.16832.S8.S8.SAT` ×128 | none: `mma.sync`, the older warp-level instruction | 597 | 384 |

The W4A16 kernel has 759 more LOP3 and 706 more PRMT instructions than the BF16 kernel, and it still multiplies on the BF16 tensor core path. That part is the same on any GPU: the activations of a W4A16 checkpoint are BF16, so its weights have to become BF16 before the multiply. What the B300 lacks is a 4-bit way out: with no INT4 kind in `tcgen05.mma` (Result 1), not even INT4 activations would give an integer checkpoint a 4-bit tensor core path, while NVFP4 has one. The MXFP4 kernel has fewer than the BF16 kernel, because the 4-bit values and their scales go into the instruction as they are. Triton 3.6 compiles the INT8 kernel for B200 and GB300 to the older `mma.sync` (`IMMA`), not to `tcgen05`; on GB300 there is no `tcgen05` INT8 kind to use (Result 1). The same kernels for A100, H100, B200, MI300X and MI355X are in `out/probe_isa.log`; on H100 the MXFP4 kernel also multiplies BF16 (`HGMMA.64x128x16.F32.BF16`), because Hopper has no FP4 tensor core instruction. Limit: these are counts in the code, not executed instructions, and the time the unpacking costs on a B300 was not measured.

### Result 3: The four checkpoints quantize the same 6.946 billion weights

[`model_parts.py`](runs/2026-12-20_cpu/model_parts.py) reads the configs and the safetensors headers of the four checkpoints, no weights, and adds up the tensor bytes by part:

| Part of the checkpoint | INT4: `Qwen/Qwen3-8B-AWQ`, `RedHatAI/Qwen3-8B-quantized.w4a16` | NVFP4: `nvidia/Qwen3-8B-NVFP4`, `RedHatAI/Qwen3-8B-NVFP4` |
|---|---|---|
| Linear layer weights (attention projections 0.755 GB, MLP 2.718 GB) | 6.946 billion 4-bit integers, 8 in one I32 | 6.946 billion FP4 E2M1 values, 2 in one U8 |
| Scales and zero points of the weights | one BF16 scale and one 4-bit zero point per 128 weights: 0.136 GB, 4.156 bits per weight | one E4M3 scale per 16 weights and one FP32 per matrix: 0.434 GB, 4.5 bits per weight |
| Inputs of the linear layers (activations) | not quantized: AWQ stores no activation scale, Red Hat's config quantizes no activations (W4A16) | quantized to 4 bits: NVIDIA stores an FP32 input scale per linear layer, Red Hat's config says float 4-bit, 16 per group, dynamic (W4A4) |
| KV cache | not set by Qwen; `kv_cache_scheme` None at Red Hat | FP8 with a key and a value scale per layer at NVIDIA; `kv_cache_scheme` None at Red Hat |
| Embedding, lm_head, norms | BF16: 1.245 + 1.245 + 0.001 GB, 41% of the file | BF16, the same bytes, 39% of the file |
| Whole file | 6.10 GB | 6.40 GB |

Within each format the two checkpoints have the same bytes in every part, so the differences come from the format, not from who quantized the model. NVFP4 spends 0.298 GB more on scales; in return its activations are 4-bit and can go to the FP4 tensor cores. Limit: bytes are tensor bytes from the headers; the accuracy of these checkpoints was not measured here (see [What this means on a B300](#what-this-means-on-a-b300) for the model cards).

### Result 4: Group size matters more than integer versus float

<img src="images/nvidia-nvfp4-vs-mxfp4-blocks.gif" width="760" alt="NVIDIA's animated comparison of block structures. MXFP4: 32 values per block with one power-of-two scaling factor per block, labelled coarser. NVFP4: 16 values per block with one dynamic scaling factor per block, labelled finer; a zoomed block shows x = x_q × s, micro-block scaling.">

Source: NVIDIA, [Introducing NVFP4 for Efficient and Accurate Low-Precision Inference](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/), Figure 5 "NVFP4 enables finer-grained quantization compared to MXFP4 with micro-block scaling"; the post's animation, unchanged. What to look at: MXFP4 shares one power-of-two scale among 32 values, NVFP4 one E4M3 scale among 16. The post: "By reducing the group size from 32 elements to 16 values per block, NVFP4 enables finer-grained scaling than MXFP4." The table below measures what group size and scale type do to the error on real weights, with INT4 put into the same layouts.

[`real_weights_4bit.py`](runs/2026-12-20_cpu/real_weights_4bit.py) reads the first 8 rows of three matrices of layer 0 of `Qwen/Qwen2.5-7B-Instruct` from their BF16 bytes on Hugging Face and stores them in five 4-bit layouts by rounding to the nearest value:

| 4-bit layout (round to nearest, no calibration) | Bits per weight | Error relative to NVFP4: `self_attn.q_proj` [3584, 3584] | Error relative to NVFP4: `mlp.gate_proj` [18944, 3584] | Error relative to NVFP4: `mlp.down_proj` [3584, 18944] | Error relative to NVFP4: mean of the three |
|---|---|---|---|---|---|
| INT4, one BF16 scale per 128, symmetric | 4.125 | 1.45 | 1.47 | 1.50 | 1.47 |
| INT4, one BF16 scale and zero point per 128 (as AWQ stores it) | 4.156 | 1.22 | 1.26 | 1.30 | 1.26 |
| MXFP4, one E8M0 scale per 32 | 4.25 | 1.20 | 1.21 | 1.25 | 1.22 |
| INT4, one E4M3 scale per 16 | 4.5 | 1.02 | 1.03 | 1.08 | 1.04 |
| NVFP4, one E4M3 scale per 16 and one FP32 per matrix | 4.5 | 1.00 | 1.00 | 1.00 | 1.00 |

<img src="images/error-en.png" width="900" alt="Horizontal bar chart of the mean absolute error of five 4-bit layouts on real weights of Qwen2.5-7B-Instruct layer 0, relative to NVFP4 = 1.00, lower is better: INT4 with a BF16 scale per 128, symmetric, 1.47 at 4.125 bits per weight; INT4 with a BF16 scale and zero point per 128 (AWQ layout) 1.26 at 4.156 bits; MXFP4 with an E8M0 scale per 32, 1.22 at 4.25 bits; INT4 with an E4M3 scale per 16, 1.04 at 4.5 bits; NVFP4 with an E4M3 scale per 16 and an FP32 per matrix, 1.00 at 4.5 bits.">

INT4 grouped like NVFP4 (16 values, E4M3 scale) comes within 4% of NVFP4 in the mean, so most of the gap comes from the group size, not from integer against float. The integer grid is even (−8 to 7); the FP4 grid has only 0, 0.5, 1, 1.5, 2, 3, 4 and 6 and their negatives, dense near 0. Activations are harder because of outliers. In the same program, 32 activations, one of them an outlier of 60 and the other 31 no larger than 2.12 in magnitude: one INT4 scale for the whole row stores all 31 other values as 0 (mean error 0.8524); NVFP4's groups of 16 store only the 15 that share the outlier's group as 0 (mean error 0.4133). [`quant32.py`](runs/2026-12-20_cpu/quant32.py) shows the same effect on weights: in a row of 32 with one large weight and one scale per 32, INT4 stores all 8 small weights it prints as 0, MXFP4 stores 6 of them as 0, NVFP4 none. Limit: 24 rows of one model; AWQ and GPTQ calibrate with data and lower the INT4 error, which was not tested.

### Result 5: FP8 applies the scales after the multiply and gets the same answer

Qwen's own FP8 checkpoint, `Qwen/Qwen3-8B-FP8`, declares `weight_block_size` [128, 128] and `activation_scheme` dynamic ([`out/read_headers.log`](runs/2026-12-20_cpu/out/read_headers.log)). The B300 multiplies FP8 directly (`UTCQMMA`, Result 2), so the only question is where the scales go. [`fp8_example.py`](runs/2026-12-20_cpu/fp8_example.py) stores the 32 activations (1, 2, 3, 4, eight times) and the 32 weights of `quant32.py` as FP8 E4M3 and computes y = Σ x·w both ways; the exact answer is 3.8848:

| Scales | FP8 products summed in FP32 | Scale applied after the multiply | All 64 values dequantized first | Error against 3.8848 |
|---|---|---|---|---|
| one per tensor: activations 0.008929, weights 0.006487 | 67,600 | 3.9155 | 3.9155 | 0.79% |
| one per 16 values | 63,776 and 60,288 | 3.8747 | 3.8747 | 0.26% |

Both orders agree because inside a group the scale is a constant that factors out of the sum: Σ (sx·qx)(sw·qw) = sx·sw·Σ qx·qw. The error of the single scale comes from the FP8 grid: between 256 and 448, FP8 E4M3 has 7 values 32 apart ([`out/int8_vs_fp8.log`](runs/2026-12-20_cpu/out/int8_vs_fp8.log)), so the activation 3, scaled to 336, is stored as 320. vLLM's Triton kernel for block-scaled FP8 does the same; [`vllm_block_fp8.py`](runs/2026-12-20_cpu/vllm_block_fp8.py) prints line 945 of `fp8_utils.py` at commit `08628f8`:

```python
accumulator += tl.dot(a, b) * a_s[:, None] * b_s[None, :]
```

The block size along K is `block_size[1]` (line 1100), A is the activation with one scale per token group and B the weight with one scale per block (lines 1017 to 1020). So dequantization is two separate things, converting the type and applying the scale. All three formats apply scales; only the INT4 checkpoint also converts its weights, because its activations are BF16 and the B300 has no 4-bit integer kind to multiply in. Limit: the 32-number example runs in FP32 on a CPU (the product of two FP8 numbers is exact in FP32); only vLLM's Triton implementation was read, and which FP8 kernel vLLM picks on a B300 was not tested.

## What this means on a B300

This section is arithmetic on the spec sheet, the file sizes of Result 3 and the documentation of vLLM and TensorRT-LLM; none of it was measured.

<img src="images/nvidia-fp4-performance-by-gpu.webp" width="760" alt="NVIDIA's bar chart Evolution of Performance Across GPU Generations: performance at the smallest supported floating-point data type, in petaFLOPS per GPU, dense and sparse. A100 (FP16) 0.3 and 0.6, H100 (FP8) 1.9 and 3.9, B200 (FP4) 9 and 18, B300 (FP4) 13 and 18, GB200 (FP4) 10 and 20, GB300 (FP4) 15 and 20; an arrow marks 5x from H100 with sparsity to the top.">

Source: NVIDIA, [Introducing NVFP4 for Efficient and Accurate Low-Precision Inference](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/), Figure 1 "Peak low-precision performance across NVIDIA GPU architectures"; the post's chart, unchanged. What to look at: B300 and GB300 are separate bars. Per GPU, B300 has 13 PFLOPS of FP4 without sparsity and 18 with it, GB300 15 and 20. The HGX page gives 108 PFLOPS of FP4 without sparsity for an HGX B300 with 8 GPUs, which is 13.5 per GPU; the table below takes every throughput from the HGX and the GB300 NVL72 pages.

| Comparison item | INT4 checkpoint | FP8 checkpoint | NVFP4 checkpoint |
|---|---|---|---|
| Weights before the tensor core | converted to BF16 (dequantized) | used as FP8 | used as FP4 |
| Activations before the tensor core | already BF16 | quantized to FP8 at run time | quantized to FP4 at run time |
| Where the scale is applied | before the multiply, on each weight | after the multiply, on the FP32 result | inside the instruction, one per 16 values |
| Matrix instruction on B300 and GB300 (`sm_103a`) | `UTCHMMA` | `UTCQMMA` | `UTCOMMA.BLOCK16` |
| B300 tensor core throughput per GPU, spec with sparsity (HGX B300 ÷ 8) | 4.5 PFLOPS (the BF16 row) | 9 PFLOPS | 18 PFLOPS |
| GB300 tensor core throughput per GPU, spec with sparsity (GB300 NVL72 ÷ 72) | 5 PFLOPS (the BF16 row) | 10 PFLOPS | 20 PFLOPS |

- **Compute.** The [HGX page](https://www.nvidia.com/en-us/data-center/hgx/) lists for an HGX B300 with 8 GPUs, with sparsity: FP4 144 PFLOPS (108 without sparsity), FP8/FP6 72 PFLOPS, FP16/BF16 36 PFLOPS, INT8 3 POPS; divided by 8 that is 18, 9 and 4.5 PFLOPS per GPU (13.5 for FP4 without sparsity). The GB300 NVL72 page lists for the 72-GPU rack FP4 1,440 PFLOPS (1,080 without sparsity), FP8/FP6 720 PFLOPS, FP16/BF16 360 PFLOPS and INT8 24 POPS: 20, 10 and 5 PFLOPS per GPU (15 for FP4 without sparsity). On both, an INT4 checkpoint multiplies on the BF16 row and an NVFP4 checkpoint on the FP4 row, 4 times apart on paper. That matters where the tensor cores are the limit, as in the prefill of long prompts; the real gap is smaller, because attention, norms and the quantization of activations do not run on the FP4 tensor cores.
- **Memory.** At batch 1 every generated token reads the linear weights, their scales and lm_head once (the embedding only one row): 4.854 GB for INT4 and 5.152 GB for NVFP4, 6.1% more. Where memory bandwidth is the limit, as in decoding at small batch sizes, INT4 can be up to that much faster; reading the KV cache, the same for both, makes the difference smaller.
- **Engines.** What the checkpoint declares is not always what runs; the engine picks a kernel when it loads the model. vLLM: "Marlin always runs with 16-bit activations.", so INT4 AWQ and GPTQ run as W4A16. For NVFP4: "On GPUs without a supported native FP4 GEMM kernel, vLLM falls back to weight-only (W4A16) execution via Marlin and logs a warning"; `VLLM_STRICT_QUANT_SCHEME=1` forbids such fallbacks ([Quantization](https://docs.vllm.ai/en/latest/features/quantization/), [NVIDIA Model Optimizer](https://docs.vllm.ai/en/latest/features/quantization/modelopt/)). For INT4 weights with 8-bit activations (W4A8), TensorRT-LLM notes "INT4 AWQ and GPTQ with FP8 activations require SM >= 89." ([Support Matrix](https://nvidia.github.io/TensorRT-LLM/reference/support-matrix.html)); on a B300 those 8-bit activations should be FP8, since INT8 has 1/24 of the FP8 rate there (1/30 on a GB300).
- **The same FP8 checkpoint on an A100.** vLLM: "Turing/Ampere GPUs are supported for W8A16 (weight-only FP8) utilizing Marlin kernels." ([FP8 W8A8](https://docs.vllm.ai/en/latest/features/quantization/llm_compressor/fp8/)). There the FP8 weights are converted to 16 bits before the multiply: whether weights are dequantized depends on the format and the GPU together.
- **Accuracy, from the model cards.** Red Hat reports recovery against Qwen3-8B. For w4a16: AIME 2024 99.5%, AIME 2025 95.1%, GPQA diamond 94.8%. For NVFP4: AIME24 81.82%, AIME25 94.74%, GPQA Diamond 91.51% ([w4a16 card](https://huggingface.co/RedHatAI/Qwen3-8B-quantized.w4a16), [NVFP4 card](https://huggingface.co/RedHatAI/Qwen3-8B-NVFP4)). The two cards score the base model differently (AIME 2024: 74.58 and 75.86), so compare each checkpoint only with its own base.

Recommendation: on a B300, start with the NVFP4 checkpoint, serve it with `VLLM_STRICT_QUANT_SCHEME=1` so that it cannot fall back to W4A16 without telling you, and check accuracy on your own evaluation set. Go back to INT4 only if that check shows a drop you cannot accept, and expect INT4 to save memory, not compute. The reasons: an INT4 checkpoint multiplies on the BF16 path of the B300, and there is no 4-bit integer kind to move it to (Results 1 and 2); FP4 has 4 times the BF16 rate on paper, while INT4 reads only 6.1% fewer bytes per token; and the model cards show an AIME24 recovery of 81.82% for one NVFP4 checkpoint, a drop large enough that a public number cannot replace your own test.

## Steps

Every program runs on a CPU. Step 1 needs only Python; Steps 2 to 4 need Linux on x86-64 with Python 3.12 and network access to pypi.org, download.pytorch.org, huggingface.co and raw.githubusercontent.com.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the files and run the offline tests | `git clone`, `python3 -m unittest discover -s tests -v` | under a minute |
| 2 | Linux x86-64 | create a Python environment with the packages of the run | `python3 -m venv`, `pip install` | about 1 minute |
| 3 | the same machine | rerun the eleven programs in an empty folder and compare with the published files | `bash runs/rerun.sh` | about 2 minutes, most of it compiling |
| 4 | the same machine, optional | redraw the two figures | `python images/make_charts.py` | under a minute |

The times come from a rerun of these steps in a new environment on 21 December 2026.

Prerequisites:

- **Step 1.** Python 3 with its standard library; no GPU, no network after the clone.
- **Steps 2 to 4.** Linux on x86-64 with Python 3.12 and `python3-venv`; the run used WSL 2 with Ubuntu 24.04, 16 cores and Python 3.12.3. No GPU and no CUDA toolkit: the assembler (ptxas-blackwell from CUDA 12.9, for `sm_100a` and `sm_103a`) comes with Triton, and the disassemblers `cuobjdump` and `nvdisasm` come with the `nvidia-cuda-cuobjdump` and `nvidia-cuda-nvdisasm` wheels, because the one that comes with Triton 3.6 cannot read `sm_103a`.

### 1. Get the files and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Quantization-Methods-Comparison-and-Practice/INT4-vs-NVFP4-on-B300
cd Deep-Learning/Quantization-Methods-Comparison-and-Practice/INT4-vs-NVFP4-on-B300
python3 runs/make_summary.py --check
python3 -m unittest discover -s tests -v
```

The check and the tests end with:

```text
SUMMARY_UP_TO_DATE
...
Ran 14 tests in <n>s

OK
```

The tests check the SHA-256 of every run file, that every log ends with `exit=0`, that `runs/summary.json` is what the logs give, the findings of Results 1, 2, 3 and 5 against the logs and the machine code files, the spec arithmetic, that the quoted passages are in `runs/sources.json`, the key numbers in both READMEs, every relative link and the SHA-256 of the NVIDIA figures listed in `images/SOURCES.json`.

### 2. Create the Python environment

```bash
python3 -m venv ~/venvs/b300
~/venvs/b300/bin/pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
~/venvs/b300/bin/pip install triton==3.6.0 numpy==2.2.6 nvidia-cuda-cuobjdump==13.5.76 nvidia-cuda-nvdisasm==13.5.76
~/venvs/b300/bin/python -c "import torch, triton; print(torch.__version__, triton.__version__)"
```

The last command prints:

```text
2.11.0+cpu 3.6.0
```

### 3. Rerun the programs and compare

```bash
bash runs/rerun.sh ~/venvs/b300/bin/python
```

[`runs/rerun.sh`](runs/rerun.sh) copies the eleven programs into a new folder under `/tmp`, runs them in order (`probe_isa.py` compiles 7 kernels for 6 chips and writes `out/isa/`, which the two `probe_tcgen05` programs read; the last four read the network), writes each output in the format of the published log and compares it line by line, then compares the machine code and PTX of the four GB300 kernels byte for byte. Temporary folder names are removed before each comparison, and Python warnings are switched off, because the published logs hold none; with warnings on, `probe_isa.py` also prints Triton's warning that `fp8e4b8` is specific to AMD gfx942 and is upcast to FP16 on gfx950, the MI355X row of the log. It ends with:

```text
SAME out/isa/GB300_W4A16(INT4).txt
outputs in /tmp/b300_rerun_<xxxx>
RERUN=PASS 19/19
```

### 4. Redraw the figures (optional)

```bash
~/venvs/b300/bin/pip install matplotlib==3.11.1
~/venvs/b300/bin/python images/make_charts.py
```

It prints `CHARTS_WRITTEN gb300-isa-en.png error-en.png` and draws both figures from `runs/summary.json`. Redrawn on Linux, both had the same pixels as the published files, which were drawn on Windows; the PNG bytes differed.

### If a step stops

| You see | Do |
|---|---|
| `SUMMARY_STALE` in Step 1 | a log or `runs/sources.json` differs from the published one: check `git status` and restore the file with `git checkout -- <file>` |
| `ModuleNotFoundError: No module named 'nvidia.cu13'` in Step 3 | install `nvidia-cuda-cuobjdump==13.5.76` and `nvidia-cuda-nvdisasm==13.5.76` into the same environment (Step 2) |
| `DIFF probe_isa` with other instruction counts | another Triton version compiles differently: check that the second command of Step 2 installed `triton==3.6.0` into the environment you pass to `rerun.sh` |
| `DIFF model_parts`, `DIFF read_headers` or `DIFF real_weights_4bit` | a Hugging Face repository changed after 20 December 2026 or could not be reached: the lines under `DIFF` show which; run the program alone in the output folder to read the error |
| `urllib.error.HTTPError: HTTP Error 429` | Hugging Face limits the request rate: wait a few minutes and run Step 3 again |
