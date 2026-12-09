# One PyTorch Line on an Azure H100: Operators, a Fused CUDA Kernel, CUDA Graph, torch.compile and CuTe DSL, Measured

[![Hardware](https://img.shields.io/badge/hardware-Azure%20NC40ads%20H100%20v5%20%C2%B7%201%C3%97%20H100%20NVL-0078D4)](#purpose)
[![Runs](https://img.shields.io/badge/runs-6%20%C2%B7%202%E2%80%934%20Dec%202026-0078D4)](#results)
[![Stack](https://img.shields.io/badge/stack-PyTorch%202.11%20%C2%B7%20CUDA%2012.8%20%C2%B7%20Triton%203.6%20%C2%B7%20CuTe%20DSL%204.9-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-hub%20unittest-0078D4)](../docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md) · part of [GPU Kernel Stack and Toolchain](../README.md)

## Purpose

One line of a PyTorch model hides the decisions that set its GPU cost: how many operators it becomes, how many kernels the CPU launches, how long each launch takes, and how the kernel spreads its data over the GPU. CUDA Graph, torch.compile and a hand-written kernel each remove a different one of these costs, and their documentation describes each one on its own. This chapter runs one tiny model through all of them on one Azure H100 VM and measures every step, at 4 numbers and at 67,108,864 numbers, so you can see which switch removes which cost.

The running example is `y = x * w + 2` with `x = [1, 2, 3, 4]` and `w = [10, 20, 30, 40]`, which must give `[12, 42, 92, 162]`. The large case runs the same model on 67,108,864 float32 numbers (8192 × 8192). Five questions:

1. What does the line become on the GPU: which operators, how many kernel launches, and does the CPU wait for the GPU? See [Result 1](#result-1-one-line-becomes-two-operators-and-two-kernels-and-the-cpu-returns-before-the-gpu-finishes).
2. What does fusing the multiply and the add into one hand-written CUDA kernel save, and why do 15.9% of the large results change in the last bit? See [Result 2](#result-2-a-hand-written-fused-cuda-kernel-is-141-times-faster-and-changes-159-of-the-last-bits).
3. What do CUDA Graph, torch.compile, both together and `mode="reduce-overhead"` save at 4 numbers and at 67,108,864 numbers? See [Result 3](#result-3-cuda-graph-removes-launch-cost-torchcompile-removes-a-kernel).
4. When you write the kernel yourself in CuTe DSL, how much do numbers per thread, threads per block and the number of blocks matter? See [Result 4](#result-4-in-cute-dsl-the-shape-of-the-launch-decides-the-speed).
5. What does a captured CUDA graph freeze, and what does torch.compile cost on the first call? See [Result 5](#result-5-a-captured-graph-freezes-the-input-shape-torchcompile-pays-once-on-the-first-call).

The answers are under [Results](#results) with links to the raw files of each run; [Steps](#steps) run the small programs on any NVIDIA GPU and repeat each full run on an H100 VM.

<img src="images/h100-test-setup.svg" width="900" alt="Test setup of the H100 chapter. One Azure Standard_NC40ads_H100_v5 VM in Spain Central with one NVIDIA H100 NVL GPU (132 SMs, 95,830 MiB). A Python process runs y = x * w + 2 along five paths: eager PyTorch (aten::mul and aten::add, two cudaLaunchKernel calls, two kernels), a fused CUDA C++ operator demo::mymuladd (one kernel), torch.compile (TorchDynamo FX graph, TorchInductor, one Triton kernel), CUDA Graph (capture once, cudaGraphLaunch replays) and a CuTe DSL operator (cute.compile, one kernel). Four measurement points: CPU return, GPU done, kernel time from torch.profiler, and time per call over back-to-back calls.">

What the figure shows: the five paths the same model took on 2 to 4 December 2026 and where each time in this chapter was taken. It is an original diagram drawn for this chapter; the kernel names and counts in it come from the run files linked under Results.

Five things to know before you start:

- **Where it ran.** Six runs between 2 and 4 December 2026 on one Azure `Standard_NC40ads_H100_v5` VM in Spain Central: 1 × NVIDIA H100 NVL with 95,830 MiB, driver 620.70.06, Ubuntu 24.04 LTS, Python 3.12.3, PyTorch 2.11.0+cu128, Triton 3.6.0, nvcc 12.8 (V12.8.93), and on 3 December CuTe DSL `nvidia-cutlass-dsl` 4.9.0. Each run started the VM, ran its shell script, copied the outputs back, checked their SHA-256 and deallocated the VM.
- **What a time means.** "Per call" is the average over back-to-back calls (20,000 calls at 4 numbers, 2,000 at 67,108,864 numbers). "CPU return" and "GPU done" are medians of 30 single calls, timed with `time.perf_counter` before and after `torch.cuda.synchronize()`. "Kernel" is the GPU duration torch.profiler records. Each setting was measured in one run; CPU-side times change between VM boots (eager, 4 numbers: the CPU returned after 14.9 µs on 2 December and after 11.8 µs on 3 December), so comparisons in this chapter are made inside one run.
- **The model is memory-bound on purpose.** One multiply and one add per number: the large case is limited by how many bytes cross the memory bus, the small case by launch and Python overhead. Results on matrix multiplies are in the [MI300X chapter](../MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README.md).
- **What changed in the run files.** The VM's host name is replaced by `h100-vm` in scripts and logs, and the CuTe DSL dumps in `out/dsl_dump/` of the 3 December afternoon run have shorter file names, listed next to the names CuTe DSL wrote in [`NAMES.txt`](runs/2026-12-03_cute_dsl_kernel_shapes/out/dsl_dump/NAMES.txt); nothing else was edited. Some scripts print labels in Chinese (the runs were made for a Chinese video series); the tables here translate what they quote.
- **Not measured.** Hardware counters with Nsight Compute (occupancy figures are torch.profiler estimates), other GPUs, several GPUs, and a full model in an inference server.

## Results

Five results, in the order of the work:

1. [One line becomes two operators and two kernels, and the CPU returns before the GPU finishes](#result-1-one-line-becomes-two-operators-and-two-kernels-and-the-cpu-returns-before-the-gpu-finishes): `aten::mul` and `aten::add` each launch one `vectorized_elementwise_kernel` (0.99 µs and 1.02 µs at 4 numbers, 225.03 µs and 150.27 µs at 67,108,864 numbers); at the large size the CPU returns after 16.4 µs and the GPU finishes after 388.9 µs.
2. [A hand-written fused CUDA kernel is 1.41 times faster, and changes 15.9% of the last bits](#result-2-a-hand-written-fused-cuda-kernel-is-141-times-faster-and-changes-159-of-the-last-bits): one `muladd_kernel` moves 805,306,368 bytes instead of 1,342,177,280 and takes 0.2737 ms instead of 0.3851 ms per call; it compiles to one `FFMA`, so 10,664,192 of 67,108,864 results differ from eager by at most 9.5367431640625e-07.
3. [CUDA Graph removes launch cost, torch.compile removes a kernel](#result-3-cuda-graph-removes-launch-cost-torchcompile-removes-a-kernel): at 4 numbers CUDA Graph cuts a call from 11.07 µs to 3.56 µs and torch.compile raises it to 24.78 µs; at 67,108,864 numbers CUDA Graph changes nothing (388.24 µs) and torch.compile fuses the two kernels into one Triton kernel (233.14 µs); both together give 2.73 µs and 231.85 µs.
4. [In CuTe DSL the shape of the launch decides the speed](#result-4-in-cute-dsl-the-shape-of-the-launch-decides-the-speed): with 4 numbers per thread the kernel takes 221.47 µs and moves 3,636.2 GB/s, 93% of the 3,900 GB/s nominal; 1 number per thread takes 275.91 µs, 32 threads per block 347.88 µs, and a single block 31,368.51 µs, 135 times slower than 1,056 blocks.
5. [A captured graph freezes the input shape; torch.compile pays once, on the first call](#result-5-a-captured-graph-freezes-the-input-shape-torchcompile-pays-once-on-the-first-call): replaying with new values works, a batch of 2 rows stops at `static_x.copy_` with a shape error, and a 1-row batch copied into a 4-row graph fills all 4 rows; torch.compile's first call took 1.037 to 2.316 s against 0.013 to 0.019 s without it, after which a call at 67,108,864 numbers took 153.31 to 153.40 µs instead of 368.43 to 368.74 µs.

Where they come from: every run has its own folder under [`runs/`](runs/) with the scripts exactly as they ran and their raw output in `out/`. Result 1 and Result 2 come from the run of 2 December ([`runs/2026-12-02_operator_and_fused_kernel/`](runs/2026-12-02_operator_and_fused_kernel/): [`op_demo.py`](runs/2026-12-02_operator_and_fused_kernel/op_demo.py), [`op_trace2.py`](runs/2026-12-02_operator_and_fused_kernel/op_trace2.py), all numbers in [`out/result.json`](runs/2026-12-02_operator_and_fused_kernel/out/result.json) and [`out/result2.json`](runs/2026-12-02_operator_and_fused_kernel/out/result2.json)). Result 3 comes from the morning run of 3 December ([`runs/2026-12-03_cuda_graph_and_torch_compile/`](runs/2026-12-03_cuda_graph_and_torch_compile/): [`cg_demo.py`](runs/2026-12-03_cuda_graph_and_torch_compile/cg_demo.py), [`out/result_tiny.json`](runs/2026-12-03_cuda_graph_and_torch_compile/out/result_tiny.json), [`out/result_big.json`](runs/2026-12-03_cuda_graph_and_torch_compile/out/result_big.json), the captured FX graph and the TorchInductor code). Result 4 comes from the afternoon run of 3 December ([`runs/2026-12-03_cute_dsl_kernel_shapes/`](runs/2026-12-03_cute_dsl_kernel_shapes/): [`cute_muladd.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_muladd.py), [`cute_demo.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_demo.py), [`out/result.json`](runs/2026-12-03_cute_dsl_kernel_shapes/out/result.json), SASS and register dumps in [`out/dsl_dump/`](runs/2026-12-03_cute_dsl_kernel_shapes/out/dsl_dump/); [`kernel_medians.py`](runs/2026-12-03_cute_dsl_kernel_shapes/kernel_medians.py) prints the kernel tables from that file). Result 5 comes from three runs on 4 December ([`runs/2026-12-04_graph_replay_and_shapes/`](runs/2026-12-04_graph_replay_and_shapes/), [`runs/2026-12-04_compile_and_shapes/`](runs/2026-12-04_compile_and_shapes/), [`runs/2026-12-04_first_call_and_per_call_time/`](runs/2026-12-04_first_call_and_per_call_time/)), whose `out/` files hold each command line and its complete output. Start and deallocation times of every run are in [`runs/runs.json`](runs/runs.json).

### Result 1: One line becomes two operators and two kernels, and the CPU returns before the GPU finishes

The model, as in every run of this chapter:

```python
class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0
```

torch.profiler on 2 December, matched by correlation id from operator to launch to kernel:

| Data | Operator | Launch on the CPU | Kernel on the GPU | Grid × block | Kernel time |
|---|---|---|---|---|---|
| 4 numbers | `aten::mul` | `cudaLaunchKernel` | `vectorized_elementwise_kernel<4, …MulFunctor…>` | 1 × 128 | 0.99 µs |
| 4 numbers | `aten::add` | `cudaLaunchKernel` | `vectorized_elementwise_kernel<4, …CUDAFunctorOnSelf_add…>` | 1 × 128 | 1.02 µs |
| 67,108,864 numbers | `aten::mul` | `cudaLaunchKernel` | same kernel | 65,536 × 128 (8 numbers per thread) | 225.03 µs |
| 67,108,864 numbers | `aten::add` | `cudaLaunchKernel` | same kernel | 65,536 × 128 | 150.27 µs |

At the large size 65,536 blocks × 128 threads = 8,388,608 threads each handle 8 numbers. A launch does not wait for the GPU; the median of 30 calls:

| Data | CPU returns from the call after | GPU has finished after |
|---|---|---|
| 4 numbers | 14.9 µs | 21.2 µs |
| 67,108,864 numbers | 16.4 µs | 388.9 µs |

At 4 numbers the two kernels take 2.01 µs of the 21.2 µs; the rest is Python, operator dispatch and two launches. At the large size the call returns after 16.4 µs and the remaining 372.5 µs are GPU work. Limits: one run; the start times of the two kernels inside a call were not measured separately.

### Result 2: A hand-written fused CUDA kernel is 1.41 times faster, and changes 15.9% of the last bits

The fused operator `demo::mymuladd` from [`out/muladd_op.cu`](runs/2026-12-02_operator_and_fused_kernel/out/muladd_op.cu), compiled with `torch.utils.cpp_extension.load_inline` and nvcc 12.8 (36.5 s) and registered for CUDA only:

```cpp
// kernel: runs on the GPU, one thread per number
__global__ void muladd_kernel(int64_t numel, const float* a, const float* b, float c, float* result) {
  int64_t idx = (int64_t)blockIdx.x * blockDim.x + threadIdx.x;
  if (idx < numel) result[idx] = a[idx] * b[idx] + c;
}
```

The trace now shows `demo::mymuladd` → `cudaLaunchKernel` → `muladd_kernel(long, float const*, float const*, float, float*)`: grid 1 × 256 and 1.06 µs at 4 numbers, grid 262,144 × 256 and 278.79 µs at 67,108,864 numbers. Calling it on a CPU tensor fails with `Could not run 'demo::mymuladd' with arguments from the 'CPU' backend`.

| Measurement (2 December) | Eager PyTorch (2 kernels) | Fused operator (1 kernel) |
|---|---|---|
| Per call, 67,108,864 numbers | 0.3851 ms | 0.2737 ms (1.41 times faster; 1.41 in each of 3 later rounds) |
| Per call, 4 numbers | 14.23 µs | 8.19 µs (1.74 times faster; 1.72, 1.73, 1.72 in 3 later rounds) |
| Bytes moved per call, large size | 1,342,177,280 | 805,306,368 (40% less) |
| Effective bandwidth, large size | 3,485.2 GB/s | 2,942.3 GB/s |
| Results that differ from eager | — | 0 of 4; 10,664,192 of 67,108,864 (15.9%), largest difference 9.5367431640625e-07 |

Why the last bits change: the fused kernel compiles to one `FFMA` instruction ([`out/sass_muladd.txt`](runs/2026-12-02_operator_and_fused_kernel/out/sass_muladd.txt)), which rounds once; eager PyTorch rounds after the multiply and again after the add. A control kernel written with `__fmul_rn` and `__fadd_rn` compiles to `FMUL` + `FADD` ([`out/sass_muladd_nofma.txt`](runs/2026-12-02_operator_and_fused_kernel/out/sass_muladd_nofma.txt)) and differs from eager in 0 results, and the fused operator differs in 0 results from the float64 product rounded once. The fused kernel moves 40% fewer bytes but reaches a lower bandwidth, because each thread loads one 32-bit number; Result 4 measures that effect.

### Result 3: CUDA Graph removes launch cost, torch.compile removes a kernel

[`cg_demo.py`](runs/2026-12-03_cuda_graph_and_torch_compile/cg_demo.py) on 3 December, one process per data size, six settings measured in turn; the kernel times are those of the third of three profiled calls (the `trace` entries ending in `#3` of the result files):

| Setting | 4 numbers: per call | 4 numbers: CPU return / GPU done | 67,108,864 numbers: per call | 67,108,864 numbers: what the CPU issues per call | 67,108,864 numbers: kernels on the GPU |
|---|---|---|---|---|---|
| Neither (eager) | 11.07 µs | 11.8 / 18.1 µs | 387.04 µs | 2 × `cudaLaunchKernel` | 2: 224.32 + 152.58 µs |
| CUDA Graph only | 3.56 µs | 2.9 / 8.9 µs | 388.24 µs | 1 × `cudaGraphLaunch` | 2: 224.51 + 150.72 µs |
| CUDA Graph, new input copied in first | 7.12 µs | 7.6 / 13.7 µs | 547.38 µs | 1 × `cudaMemcpyAsync` + 1 × `cudaGraphLaunch` | copy 156.42 µs + 2 kernels |
| torch.compile only | 24.78 µs | 32.0 / 39.3 µs | 233.14 µs | 1 × `cuLaunchKernel` | 1 `triton_poi_fused_add_mul_0`: 222.24 µs |
| Both (graph captured by hand around the compiled call) | 2.73 µs | 2.8 / 8.4 µs | 231.85 µs | 1 × `cudaGraphLaunch` | 1: 222.05 µs |
| `torch.compile(mode="reduce-overhead")` | 37.73 µs | 47.4 / 55.3 µs | 415.76 µs | 4 × `cudaLaunchKernel` (input copies) + 1 × `cudaGraphLaunch` | 4 copy kernels, 182.55 µs in total, + Triton kernel 221.44 µs |

What the switches change:

- **CUDA Graph** replays the recorded launches with one `cudaGraphLaunch`: at 4 numbers a call drops from 11.07 µs to 3.56 µs (3.1 times faster); at 67,108,864 numbers the same two kernels run and the time stays 388.24 µs.
- **torch.compile** turns the two operators into one Triton kernel. TorchDynamo captured `mul = l_x_ * l_self_buffers_w_` and `add = mul + 2.0` ([`out/fx_graph_big.py`](runs/2026-12-03_cuda_graph_and_torch_compile/out/fx_graph_big.py)), and TorchInductor generated ([`out/inductor_code_big.py`](runs/2026-12-03_cuda_graph_and_torch_compile/out/inductor_code_big.py)):

  ```python
  @triton.jit
  def triton_poi_fused_add_mul_0(in_ptr0, in_ptr1, out_ptr0, xnumel, XBLOCK : tl.constexpr):
      xnumel = 67108864
      xoffset = tl.program_id(0) * XBLOCK
      xindex = xoffset + tl.arange(0, XBLOCK)[:]
      xmask = tl.full([XBLOCK], True, tl.int1)[:]
      x0 = xindex
      tmp0 = tl.load(in_ptr0 + (x0), None)
      tmp1 = tl.load(in_ptr1 + (x0), None)
      tmp2 = tmp0 * tmp1
      tmp3 = tl.full([1], 2.0, tl.float32)
      tmp4 = tmp2 + tmp3
      tl.store(out_ptr0 + (x0), tmp4, None)
  ```

  The two eager kernels took 376.90 µs together; the Triton kernel takes 222.24 µs (grid 65,536 × 128, 8 numbers per thread), so a call drops from 387.04 µs to 233.14 µs (1.66 times faster). The hand-written kernel of Result 2 took 278.79 µs on another boot of the same VM. At 4 numbers the compiled call costs 24.78 µs, 2.2 times the eager call: before each call the compiled wrapper checks its guards; that cause is inferred, not measured.
- **Both together** gives 2.73 µs at 4 numbers (4.1 times faster than eager) and 231.85 µs at 67,108,864 numbers (1.67 times faster).
- **`mode="reduce-overhead"`** was slower than eager at both sizes in this script: `x` is neither a parameter nor a buffer, so every call copies it into the graph's static input, which at the large size adds 4 copy kernels (182.55 µs in total). Marking `x` as a static address was not tried.

Precision: CUDA Graph gives the same bits as eager. torch.compile differs from eager in 10,664,192 of 67,108,864 results (largest difference 9.5367431640625e-07) and in 0 results from the float64 product rounded once: the same count as the hand-written kernel of Result 2. Capturing a graph took 3.978 ms (4 numbers) and 4.595 ms (67,108,864 numbers) for eager, 0.903 ms and 2.277 ms for the compiled call. Limits: each setting was measured in one run on one boot.

### Result 4: In CuTe DSL the shape of the launch decides the speed

[`cute_muladd.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_muladd.py) writes the same multiply-add as a CuTe DSL kernel, following NVIDIA's CUTLASS v4.9.0 tutorial `elementwise_add.ipynb`. The shape is two compile-time knobs, numbers per thread and threads per block:

```python
@cute.kernel
def muladd_kernel(gX: cute.Tensor, gW: cute.Tensor, gY: cute.Tensor):
    tidx, _, _ = cute.arch.thread_idx()
    bidx, _, _ = cute.arch.block_idx()
    bdim, _, _ = cute.arch.block_dim()
    i = bidx * bdim + tidx              # the piece this thread takes
    rows, cols = gX.shape[1]            # pieces per row and how many rows
    piece = (None, (i // cols, i % cols))
    x = gX[piece].load()                # per_thread numbers in one go
    w = gW[piece].load()
    gY[piece] = x * w + 2.0


@cute.jit
def muladd(mX: cute.Tensor, mW: cute.Tensor, mY: cute.Tensor,
           per_thread: cutlass.Constexpr = 4, threads: cutlass.Constexpr = 256):
    gX = cute.zipped_divide(mX, (1, per_thread))   # ((1, per_thread), (rows, cols))
    gW = cute.zipped_divide(mW, (1, per_thread))
    gY = cute.zipped_divide(mY, (1, per_thread))
    muladd_kernel(gX, gW, gY).launch(
        grid=(cute.size(gY, mode=[1]) // threads, 1, 1),
        block=(threads, 1, 1),
    )
```

[`cute_demo.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_demo.py) registers it as `torch.ops.cute_demo.muladd` and changes the model's `forward` to call it. Kernel times are the median of 3 profiled calls (minimum to maximum in brackets); bandwidth = 805,306,368 bytes (read `x`, read `w`, write `y`) ÷ kernel time; the H100 NVL is specified at 3.9 TB/s, 3,900 GB/s ([NVIDIA H100 product specifications](https://www.nvidia.com/en-us/data-center/h100/), read on 9 December 2026).

Four ways to run the model on 67,108,864 numbers:

| Way | Per call | Kernels on the GPU | Bandwidth |
|---|---|---|---|
| Eager | 387.98 µs | 2, 375.02 µs in total | 3,578.9 GB/s (the two kernels move 1,342,177,280 bytes) |
| CuTe DSL operator (one line of `forward` changed) | 233.37 µs | 1, 221.41 µs (221.06–223.91) | 3,637.2 GB/s |
| torch.compile | 234.17 µs | 1 `triton_poi_fused_add_mul_0`, 221.92 µs | 3,628.8 GB/s |
| CUDA C++ operator of Result 2 | 280.77 µs | 1, 276.74 µs (276.32–280.04) | 2,910.0 GB/s |

Shape 1, numbers per thread (256 threads per block):

| Numbers per thread | Blocks | Kernel time | Bandwidth | Instructions per thread (load, store, multiply-add) | Registers (profiler / cuobjdump) | Occupancy (profiler estimate) |
|---|---|---|---|---|---|---|
| 1 | 262,144 | 275.91 µs (275.59–277.54) | 2,918.7 GB/s | 2 × `LDG.E`, 1 × `STG.E`, 1 × `FFMA` | 16 / 12 | 100% |
| 2 | 131,072 | 224.35 µs (223.17–224.77) | 3,589.5 GB/s | 2 × `LDG.E.64`, 1 × `STG.E.64`, 2 × `FFMA` | 16 / 12 | 100% |
| 4 | 65,536 | 221.47 µs (218.88–222.44) | 3,636.2 GB/s | 2 × `LDG.E.128`, 1 × `STG.E.128`, 4 × `FFMA` | 22 / 22 | 100% |
| 8 | 32,768 | 225.86 µs (224.87–226.02) | 3,565.5 GB/s | 4 × `LDG.E.128`, 2 × `STG.E.128`, 8 × `FFMA` | 26 / 26 | 100% |
| 16 | 16,384 | 261.41 µs (260.26–261.67) | 3,080.6 GB/s | 8 × `LDG.E.128`, 4 × `STG.E.128`, 16 × `FFMA` | 34 / 34 | 75% |

`LDG.E` loads 32 bits, `LDG.E.64` 64 bits and `LDG.E.128` 128 bits (4 float32 numbers); with 8 and 16 numbers per thread the compiler issues more 128-bit loads.

Shape 2, threads per block (4 numbers per thread):

| Threads per block | Blocks | Kernel time | Bandwidth | Occupancy |
|---|---|---|---|---|
| 32 | 524,288 | 347.88 µs (347.75–348.00) | 2,314.9 GB/s | 50% |
| 64 | 262,144 | 221.60 µs (218.53–221.63) | 3,634.1 GB/s | 100% |
| 128 | 131,072 | 221.76 µs (221.47–221.89) | 3,631.4 GB/s | 100% |
| 256 | 65,536 | 221.47 µs | 3,636.2 GB/s | 100% |
| 512 | 32,768 | 221.92 µs (221.19–222.69) | 3,628.8 GB/s | 100% |
| 1,024 | 16,384 | 222.53 µs (220.19–223.46) | 3,618.9 GB/s | 100% |

With 32 threads per block an SM holds at most 32 blocks, 1,024 threads, half of its 2,048-thread limit.

Shape 3, number of blocks (`muladd_loop`, each thread loops over pieces; 4 numbers per thread, 256 threads per block):

| Blocks | Pieces per thread | Kernel time | Bandwidth | Occupancy |
|---|---|---|---|---|
| 1 | 65,536 | 31,368.51 µs (31,357.56–31,385.12) | 25.7 GB/s | 0% (1 of 132 SMs works) |
| 132 (1 per SM) | 496.5 | 354.28 µs (353.96–355.40) | 2,273.1 GB/s | 13% (256 threads per SM) |
| 1,056 (8 per SM) | 62.06 | 231.68 µs (227.43–233.28) | 3,475.9 GB/s | 100% (2,048 threads per SM) |

One block is 31,368.51 ÷ 231.68 ≈ 135 times slower than 1,056 blocks.

The language matters less than the shape: with 1 number per thread, 256 threads per block and 262,144 blocks, the CUDA C++ kernel took 276.74 µs and the CuTe DSL kernel 275.91 µs; with 8 numbers per thread, 128 threads per block and 65,536 blocks, the Triton kernel from torch.compile took 221.92 µs and the CuTe DSL kernel 223.91 µs (223.01–225.00).

At 4 numbers the kernel is fast and the call is slow:

| Way | Per call | Kernel |
|---|---|---|
| Eager | 11.05 µs | 2, 2.04 µs in total |
| CuTe DSL operator inside the model | 53.44 µs | 1, 0.86 µs |
| Compiled CuTe function called directly (1 thread × 4 numbers) | 5.10 µs | 1, 0.86 µs |
| Compiled CuTe function called directly (4 threads × 1 number) | 5.13 µs | 1, 0.83 µs |
| CUDA C++ operator of Result 2 | 5.24 µs | 1, 0.86 µs |

The same kernel costs 53.44 − 5.10 ≈ 48.3 µs more per call inside the model (custom operator dispatch, `view`, three `from_dlpack` calls and the compile-cache lookup; not measured one by one). At 67,108,864 numbers that time hides behind the 221 µs kernel: 233.37 µs in the model, 227.50 µs called directly.

Correctness and compile time: at 4 numbers the CuTe DSL operator returns `[12, 42, 92, 162]`, bit-identical to eager and to the CUDA C++ operator; at 67,108,864 numbers it differs in 0 results from the CUDA C++ operator, from torch.compile and from the float64 product rounded once, and in 10,664,192 from eager. The first call of the model with the CuTe DSL operator, including its first compile, took 0.715 s, each new shape 0.050–0.071 s (`cute.compile`), torch.compile's first call 1.4 s, and the CUDA C++ `load_inline` build 35.5 s. Limits: one run, three profiled calls per shape; the link between occupancy and the slow shapes is inferred, not measured with Nsight Compute; registers for 1 and 2 numbers per thread differ between the profiler (16) and `cuobjdump -res-usage` (12).

### Result 5: A captured graph freezes the input shape; torch.compile pays once, on the first call

Three runs on 4 December used small programs that take the input from the command line. Each `out/` file holds the command and its complete output. What a graph captured by [`tiny_graph.py`](runs/2026-12-04_graph_replay_and_shapes/tiny_graph.py) accepts, with `w = [10, 20, 30, 40]`:

| Command | Result | Output file |
|---|---|---|
| `python tiny_input.py 1,2,3,4` | eager, shape (1, 4): `[[12, 42, 92, 162]]` | [`01_left_1row.txt`](runs/2026-12-04_graph_replay_and_shapes/out/01_left_1row.txt) |
| `python tiny_input.py 1,2,3,4,5,6,7,8` | eager fails: `The size of tensor a (8) must match the size of tensor b (4) at non-singleton dimension 1` | [`03_left_8nums.txt`](runs/2026-12-04_graph_replay_and_shapes/out/03_left_8nums.txt) |
| `python tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"` | graph captured with shape (1, 4), replayed with new values: `[12, 42, 92, 162]`, `[52, 122, 212, 322]`, `[92, 202, 332, 482]` | [`04_graph_values.txt`](runs/2026-12-04_graph_replay_and_shapes/out/04_graph_values.txt) |
| `python tiny_graph.py "1,2,3,4" "1,2,3,4 5,6,7,8"` | the 2-row batch stops at `static_x.copy_(xb)`: `output with shape [1, 4] doesn't match the broadcast shape [2, 4]` | [`05_graph_rows.txt`](runs/2026-12-04_graph_replay_and_shapes/out/05_graph_rows.txt) |
| `python tiny_graph.py "1,2,3,4 5,6,7,8 9,10,11,12 7,8,9,10" "2,2,2,2"` | no error: the 1-row batch broadcasts into the 4-row input, and all 4 rows become `[22, 42, 62, 82]` | [`07_graph_4rows_then_1row.txt`](runs/2026-12-04_graph_replay_and_shapes/out/07_graph_4rows_then_1row.txt) |
| `python tiny_graph_noshape.py "1,2,3,4"` | building the input inside the capture fails: `Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned` | [`06_graph_noshape.txt`](runs/2026-12-04_graph_replay_and_shapes/out/06_graph_noshape.txt) |
| `python tiny_graph_probe.py replay_arg 1,2,3,4 5,6,7,8` | `CUDAGraph.replay() takes 1 positional argument but 2 were given`: a replay takes no input | [`09_probe_replay_arg.txt`](runs/2026-12-04_graph_replay_and_shapes/out/09_probe_replay_arg.txt) |

The heart of [`tiny_graph.py`](runs/2026-12-04_graph_replay_and_shapes/tiny_graph.py) (its Chinese comments say: fix the shape from the first batch, warm up 3 times, capture, then copy each batch in and replay; the copy line fails when the shape differs):

```python
static_x = batches[0].clone()     # 第一步：按第一批定死形状
s = torch.cuda.Stream()           # 第二步：热身 3 次
s.wait_stream(torch.cuda.current_stream())
with torch.cuda.stream(s):
    for _ in range(3):
        m(static_x)
torch.cuda.current_stream().wait_stream(s)
g = torch.cuda.CUDAGraph()        # 第三步：录图
with torch.cuda.graph(g):
    static_y = m(static_x)
print('shape', tuple(static_x.shape))

for xb in batches:                # 以后每批：拷进去，再重放
    static_x.copy_(xb)            # 形状对不上，这一行报错
    g.replay()
    print(static_y)
```

torch.compile handles a new row count by compiling again. With `TORCH_LOGS=recompiles`, [`tiny_compile.py`](runs/2026-12-04_compile_and_shapes/tiny_compile.py) on 1, 2 and 3 rows logs one recompile, `tensor 'x' size mismatch at index 0. expected 1, actual 2`, and every compiled call runs one `triton_poi_fused_add_mul_0` where eager runs two kernels ([`02_compile_rows.txt`](runs/2026-12-04_compile_and_shapes/out/02_compile_rows.txt)). Capturing the compiled call in a graph ([`tiny_both.py`](runs/2026-12-04_compile_and_shapes/tiny_both.py)) keeps the single Triton kernel and the fixed shape of the graph ([`05_both_values.txt`](runs/2026-12-04_compile_and_shapes/out/05_both_values.txt), [`06_both_rows.txt`](runs/2026-12-04_compile_and_shapes/out/06_both_rows.txt)).

What the first call costs: [`tiny_time.py`](runs/2026-12-04_first_call_and_per_call_time/tiny_time.py) and [`tiny_time_compile.py`](runs/2026-12-04_first_call_and_per_call_time/tiny_time_compile.py) differ by one line, `m = torch.compile(m)`. The script emptied the TorchInductor and Triton caches before every command and ran 3 rounds; the large input is `rows=16777216` (16,777,216 rows × 4 = 67,108,864 numbers, with `w` broadcast over the rows):

| Data | First call, eager | First call, compiled | Per call after it, eager | Per call after it, compiled |
|---|---|---|---|---|
| 4 numbers, rounds 1 / 2 / 3 | 0.019 / 0.019 / 0.019 s | 2.316 / 1.047 / 1.037 s | 11.16 / 11.19 / 11.09 µs | 24.55 / 24.99 / 25.06 µs |
| 67,108,864 numbers, rounds 1 / 2 / 3 | 0.014 / 0.014 / 0.013 s | 1.404 / 1.144 / 1.148 s | 368.43 / 368.74 / 368.72 µs | 153.37 / 153.31 / 153.40 µs |

The first compiled call of round 1 took about twice as long as rounds 2 and 3 although the caches were emptied before each command; what else was warm in rounds 2 and 3 was not measured. These per-call times are lower than the ones of Result 3 because `w` has 4 numbers here instead of 67,108,864, so each call reads one large array less.

### Time and cost

| Run (date, Beijing time) | What ran | VM time, start request to deallocated | Cost at list price |
|---|---|---|---|
| 2 December, 23:14:23–23:22:55 | Results 1 and 2: `run_opdemo.sh`, `run_trace2.sh` | 8.53 minutes | 1.29 USD |
| 3 December, 10:03:51–10:09:42 | Result 3: `run_cgdemo.sh` | 5.85 minutes | 0.88 USD |
| 3 December, 16:54:27–17:07:15 | Result 4: `run_cutedemo.sh`; its last step ended at 16:59:07 (`STEP done 08:59:07`, UTC, in `run.log`) and the VM ran 8.1 minutes more, because the orchestration script stopped after the run and a second script did the copy-back and deallocation | 12.8 minutes | 1.94 USD |
| 4 December, 08:41:42–08:47:14 | Result 5, graph programs | 5.53 minutes | 0.84 USD |
| 4 December, 09:37:20–09:43:26 | Result 5, compile programs | 6.1 minutes | 0.92 USD |
| 4 December, 11:28:36–11:35:06 | Result 5, first-call timing | 6.5 minutes | 0.98 USD |
| Total | | 45.32 minutes | 6.85 USD |

Cost is the VM time multiplied by 9.074 USD per hour, the Linux pay-as-you-go list price of `Standard_NC40ads_H100_v5` in Spain Central read from the Azure Retail Prices API on 9 December 2026. It is not the bill: the OS disk, network and the time the VM spent stopped are not included, and the VM time counts from the start request, before billing begins. The times come from the power-off receipts of each run, collected with their seconds in [`runs/runs.json`](runs/runs.json); each row and the total are computed from seconds and rounded once.

What the runs do not cover: other GPUs, other PyTorch versions, models with more than one layer, and repeated runs on separate boots.

## Steps

Run the offline checks first; the small programs of Result 5 run on any Linux machine with an NVIDIA GPU; each full run of Results 1 to 4 needs a VM like the one above.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `python -m unittest discover -s tests -v` (in the hub folder) | seconds |
| 2 | Linux with an NVIDIA GPU and CUDA PyTorch | run the small programs of Result 5 | `python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"` | on the H100 on 4 December: about 2 s per graph command and 6 s per compile command, after a PyTorch install of 1 to 1.5 minutes |
| 3 | Azure `Standard_NC40ads_H100_v5` or another NVIDIA GPU VM | repeat one full run of Results 1 to 5 | `bash /mnt/<folder>/run_*.sh` | 5.53 to 12.8 minutes of VM time per run on 2 to 4 December, including VM start and copy-back |

**Prerequisites.**

- **Step 1.** Python 3 standard library only; tested with Python 3.13 on Windows 11.
- **Steps 2 and 3.** Ubuntu with an NVIDIA driver (tested with 620.70.06) and the CUDA Toolkit at `/usr/local/cuda` (tested with 12.8, V12.8.93; Results 2 and 4 need `nvcc` and `cuobjdump`), `python3-venv`, and `python3-dev` for Triton's launcher (the scripts install it with `sudo apt-get` when `Python.h` is missing). Internet access to `download.pytorch.org` and `pypi.org`.
- **VM and cost.** The runs used `Standard_NC40ads_H100_v5` in Spain Central at 9.074 USD per hour (list price, 9 December 2026). Install the GPU driver as described in the Azure documentation for N-series Linux VMs; deallocate the VM when you finish.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
python -m unittest discover -s tests -v
```

The tests need no GPU; they check this chapter's files, the running example's arithmetic and that every number of the Results list is present in the run files. The last lines are `OK` and the test count.

### 2. Run the small programs on any NVIDIA GPU

```bash
python3 -m venv ~/venv-h100 && . ~/venv-h100/bin/activate
pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
pip install numpy

cd H100-PyTorch-Operator-to-Kernel/runs/2026-12-04_graph_replay_and_shapes
python3 tiny_input.py 1,2,3,4
python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"
python3 tiny_graph.py "1,2,3,4" "1,2,3,4 5,6,7,8"
```

The first command prints `shape (1, 4)` and `tensor([[ 12.,  42.,  92., 162.]], device='cuda:0')`; the second prints the three rows of [`04_graph_values.txt`](runs/2026-12-04_graph_replay_and_shapes/out/04_graph_values.txt); the third prints one row and then stops with the `RuntimeError` of [`05_graph_rows.txt`](runs/2026-12-04_graph_replay_and_shapes/out/05_graph_rows.txt). The commands of the other two 4 December folders are the `$ python …` lines at the top of their `out/` files, for example:

```bash
cd ../2026-12-04_compile_and_shapes
TORCH_LOGS=recompiles python3 tiny_compile.py "1,2,3,4" "5,6,7,8 9,10,11,12" "5,6,7,8 9,10,11,12 7,8,9,10"
cd ../2026-12-04_first_call_and_per_call_time
python3 tiny_time.py 1,2,3,4
python3 tiny_time_compile.py 1,2,3,4
```

`tiny_compile.py` prints the recompile line of Result 5; `tiny_time.py` prints `第一次调用 <s> 秒` (first call) and `之后每次 <µs> 微秒` (per call after it). Times depend on the GPU and the CPU.

### 3. Repeat a full run on an H100 VM

Each run script works in a fixed folder on the VM's temporary disk, creates its own virtual environment there and ends with one status line:

| Run folder | Copy these files to | Then run | Last line on success |
|---|---|---|---|
| `runs/2026-12-02_operator_and_fused_kernel` | `/mnt/opdemo` | `bash run_opdemo.sh`, then `bash run_trace2.sh` | `OPDEMO_RUN=0`, `OPTRACE2_RUN=0` |
| `runs/2026-12-03_cuda_graph_and_torch_compile` | `/mnt/cgdemo` | `bash run_cgdemo.sh` | `CGDEMO_RUN=0,0` |
| `runs/2026-12-03_cute_dsl_kernel_shapes` | `/mnt/cutedemo` | `bash run_cutedemo.sh` | `CUTEDEMO_RUN=0` |
| any `runs/2026-12-04_*` | `/mnt/e2edemo` | `bash run_e2e.sh` | `E2E_RUN=<number of commands>` (9, 6 or 12) |

For example, Result 3:

```bash
RUN=H100-PyTorch-Operator-to-Kernel/runs/2026-12-03_cuda_graph_and_torch_compile
sudo mkdir -p /mnt/cgdemo && sudo chown "$USER" /mnt/cgdemo
cp "$RUN"/cg_demo.py "$RUN"/run_cgdemo.sh /mnt/cgdemo/
cd /mnt/cgdemo && bash run_cgdemo.sh
```

The new `out/result_tiny.json` and `out/result_big.json` have the same keys as the published ones; compare the times with Result 3 and the result checks (`checks`) with the published files. For Result 4 copy `cute_muladd.py`, `cute_demo.py`, `muladd_op.cu` and `run_cutedemo.sh`, then print the tables with `python3 kernel_medians.py` and `python3 summarize_result.py` from `/mnt/cutedemo`. The three 4 December scripts share `/mnt/e2edemo`; copy `out/` away before running the next one.

### If a step stops

| You see | Do |
|---|---|
| `*_RUN=venv_failed` | install `python3-venv` (`sudo apt-get install -y python3-venv`) and run the script again |
| `*_RUN=torch_install_failed` | the VM cannot reach `download.pytorch.org`; check outbound internet access |
| `CUTEDEMO_RUN=cutedsl_install_failed` | `nvidia-cutlass-dsl==4.9.0` or `cuda-bindings` could not be installed from `pypi.org`; check the Python version (3.12 was tested) and outbound access |
| the script exits at once with status 2 | the working folder (`/mnt/opdemo`, `/mnt/cgdemo`, `/mnt/cutedemo` or `/mnt/e2edemo`) does not exist; create it and copy the files in |
| `nvcc: command not found` or `load_inline` fails | install the CUDA Toolkit and keep it at `/usr/local/cuda`, which the scripts put on `PATH` |
| Triton fails to build its launcher (`Python.h` missing) | install `python3-dev`; `run_cgdemo.sh` and the 4 December scripts do this with `sudo` |
| `RuntimeError: output with shape [1, 4] doesn't match the broadcast shape [2, 4]` | expected in Result 5: the graph was captured for 1 row; capture it again for the new shape |
| `Could not run 'demo::mymuladd' with arguments from the 'CPU' backend` | expected in Result 2: the operator is registered for CUDA tensors only |
