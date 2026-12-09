# Azure H100 上的一行 PyTorch：算子、融合 CUDA Kernel、CUDA Graph、torch.compile 与 CuTe DSL 实测

[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20NC40ads%20H100%20v5%20%C2%B7%201%C3%97%20H100%20NVL-0078D4)](#目的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-6%20%E6%AC%A1%20%C2%B7%202026%20%E5%B9%B4%2012%20%E6%9C%88%202%E2%80%934%20%E6%97%A5-0078D4)](#实现效果)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-PyTorch%202.11%20%C2%B7%20CUDA%2012.8%20%C2%B7%20Triton%203.6%20%C2%B7%20CuTe%20DSL%204.9-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-%E4%B8%BB%E7%9B%AE%E5%BD%95%20unittest-0078D4)](../docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md) · 属于 [GPU Kernel 技术栈与工具链](../README-CN.md)

## 目的

PyTorch 模型里的一行代码，藏着决定它 GPU 开销的几件事：变成多少个算子、CPU 启动多少个 Kernel、每次启动花多久、Kernel 怎样把数据分摊到 GPU 上。CUDA Graph、torch.compile 和手写 Kernel 各自去掉其中一项开销，而它们的文档都只讲自己那一项。本章在一台 Azure H100 虚拟机上让同一个小模型走完所有这些路径，在 4 个数和 67,108,864 个数两种规模下测量每一步，让你看清哪个开关去掉哪项开销。

贯穿全章的例子是 `y = x * w + 2`，其中 `x = [1, 2, 3, 4]`、`w = [10, 20, 30, 40]`，结果必须是 `[12, 42, 92, 162]`。大规模用同一个模型处理 67,108,864 个 float32 数（8192 × 8192）。五个问题：

1. 这一行在 GPU 上变成了什么：哪些算子、启动几次 Kernel、CPU 会不会等 GPU？见[结果 1](#结果-1一行代码变成两个算子两个-kernelcpu-在-gpu-算完之前就返回)。
2. 把乘法和加法融合进一个手写 CUDA Kernel 能省多少？为什么大规模下有 15.9% 的结果最后一位变了？见[结果 2](#结果-2手写的融合-cuda-kernel-快-141-倍并改变了-159-结果的最后一位)。
3. CUDA Graph、torch.compile、两者一起用以及 `mode="reduce-overhead"`，在 4 个数和 67,108,864 个数下各省多少？见[结果 3](#结果-3cuda-graph-去掉启动开销torchcompile-去掉一个-kernel)。
4. 用 CuTe DSL 自己写 Kernel 时，每个线程处理几个数、每个 block 几个线程、一共几个 block，影响有多大？见[结果 4](#结果-4在-cute-dsl-里启动的形状决定速度)。
5. 录好的 CUDA Graph 固定了什么？torch.compile 第一次调用要付出多少？见[结果 5](#结果-5录好的图固定输入形状torchcompile-只在第一次调用时付出代价)。

答案在[实现效果](#实现效果)，每一项都链接到对应运行的原始文件；[操作步骤](#操作步骤)在任意 NVIDIA GPU 上运行几个小程序，并在 H100 虚拟机上重复每一次完整运行。

<img src="images/h100-test-setup.svg" width="900" alt="H100 章节的测试环境。Spain Central 的一台 Azure Standard_NC40ads_H100_v5 虚拟机，配 1 块 NVIDIA H100 NVL GPU（132 个 SM，95,830 MiB）。一个 Python 进程沿五条路径运行 y = x * w + 2：eager PyTorch（aten::mul 和 aten::add，两次 cudaLaunchKernel，两个 Kernel）、融合的 CUDA C++ 算子 demo::mymuladd（一个 Kernel）、torch.compile（TorchDynamo FX 图、TorchInductor、一个 Triton Kernel）、CUDA Graph（录制一次，用 cudaGraphLaunch 重放）以及 CuTe DSL 算子（cute.compile，一个 Kernel）。四个测量点：CPU 返回、GPU 完成、torch.profiler 记录的 Kernel 时间、连续调用时的每次调用时间。">

图里画的是：2026 年 12 月 2 日至 4 日同一个模型走过的五条路径，以及本章每个时间在哪里测得。这是为本章绘制的原创示意图；图中的 Kernel 名称和数量来自“实现效果”里链接的运行文件。

开始之前要知道五点：

- **在哪里跑的。** 2026 年 12 月 2 日至 4 日，在 Spain Central 的一台 Azure `Standard_NC40ads_H100_v5` 虚拟机上跑了六次：1 × NVIDIA H100 NVL（95,830 MiB），驱动 620.70.06，Ubuntu 24.04 LTS，Python 3.12.3，PyTorch 2.11.0+cu128，Triton 3.6.0，nvcc 12.8（V12.8.93），12 月 3 日另装了 CuTe DSL `nvidia-cutlass-dsl` 4.9.0。每次运行都是启动虚拟机、运行各自的 shell 脚本、拷回输出并核对 SHA-256，最后释放虚拟机。
- **时间指什么。** “每次调用”是连续调用的平均值（4 个数时调用 20,000 次，67,108,864 个数时调用 2,000 次）。“CPU 返回”和“GPU 完成”是 30 次单独调用的中位数，在 `torch.cuda.synchronize()` 前后用 `time.perf_counter` 计时。“Kernel”是 torch.profiler 记录的 GPU 执行时间。每个设置只在一次运行里测量；CPU 侧的时间在虚拟机两次开机之间会变（eager、4 个数：12 月 2 日 CPU 在 14.9 µs 后返回，12 月 3 日是 11.8 µs），所以本章只在同一次运行内部做比较。
- **模型故意受显存带宽限制。** 每个数只做一次乘法和一次加法：大规模时瓶颈是显存总线上搬了多少字节，小规模时瓶颈是启动和 Python 开销。矩阵乘的结果在 [MI300X 章节](../MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md)。
- **运行文件改了什么。** 脚本和日志里虚拟机的主机名替换成了 `h100-vm`；12 月 3 日下午那次运行 `out/dsl_dump/` 里的 CuTe DSL 导出文件换成了更短的文件名，[`NAMES.txt`](runs/2026-12-03_cute_dsl_kernel_shapes/out/dsl_dump/NAMES.txt) 把它们和 CuTe DSL 写出的原名逐一对应；除此之外没有改动。这些运行是为一个中文视频系列做的，有些脚本打印中文标签，本页原样引用。
- **没有测的。** 用 Nsight Compute 采集的硬件计数器（占用率是 torch.profiler 的估算值）、其他 GPU、多块 GPU，以及推理服务里的完整模型。

## 实现效果

按工作的先后顺序，五个结果：

1. [一行代码变成两个算子、两个 Kernel，CPU 在 GPU 算完之前就返回](#结果-1一行代码变成两个算子两个-kernelcpu-在-gpu-算完之前就返回)：`aten::mul` 和 `aten::add` 各启动一个 `vectorized_elementwise_kernel`（4 个数时 0.99 µs 和 1.02 µs，67,108,864 个数时 225.03 µs 和 150.27 µs）；大规模时 CPU 在 16.4 µs 后返回，GPU 在 388.9 µs 后才算完。
2. [手写的融合 CUDA Kernel 快 1.41 倍，并改变了 15.9% 结果的最后一位](#结果-2手写的融合-cuda-kernel-快-141-倍并改变了-159-结果的最后一位)：一个 `muladd_kernel` 每次调用搬运 805,306,368 字节而不是 1,342,177,280 字节，耗时 0.2737 ms 而不是 0.3851 ms；它编译成一条 `FFMA`，所以 67,108,864 个结果里有 10,664,192 个与 eager 不同，最大差 9.5367431640625e-07。
3. [CUDA Graph 去掉启动开销，torch.compile 去掉一个 Kernel](#结果-3cuda-graph-去掉启动开销torchcompile-去掉一个-kernel)：4 个数时 CUDA Graph 把一次调用从 11.07 µs 降到 3.56 µs，torch.compile 反而升到 24.78 µs；67,108,864 个数时 CUDA Graph 没有变化（388.24 µs），torch.compile 把两个 Kernel 融合成一个 Triton Kernel（233.14 µs）；两者一起用分别是 2.73 µs 和 231.85 µs。
4. [在 CuTe DSL 里，启动的形状决定速度](#结果-4在-cute-dsl-里启动的形状决定速度)：每个线程处理 4 个数时 Kernel 用时 221.47 µs、带宽 3,636.2 GB/s，达到标称 3,900 GB/s 的 93%；每个线程 1 个数时 275.91 µs，每个 block 32 个线程时 347.88 µs，只用一个 block 时 31,368.51 µs，比 1,056 个 block 慢 135 倍。
5. [录好的图固定输入形状；torch.compile 只在第一次调用时付出代价](#结果-5录好的图固定输入形状torchcompile-只在第一次调用时付出代价)：用新值重放没有问题，2 行的批次在 `static_x.copy_` 处报形状错误，1 行的批次拷进 4 行的图会填满全部 4 行；torch.compile 的第一次调用用了 1.037 至 2.316 s，不开时是 0.013 至 0.019 s，之后 67,108,864 个数的一次调用用时 153.31 至 153.40 µs，不开时是 368.43 至 368.74 µs。

数据来源：每次运行在 [`runs/`](runs/) 下都有自己的文件夹，里面是原样运行过的脚本，原始输出在 `out/`。结果 1 和结果 2 来自 12 月 2 日的运行（[`runs/2026-12-02_operator_and_fused_kernel/`](runs/2026-12-02_operator_and_fused_kernel/)：[`op_demo.py`](runs/2026-12-02_operator_and_fused_kernel/op_demo.py)、[`op_trace2.py`](runs/2026-12-02_operator_and_fused_kernel/op_trace2.py)，全部数字在 [`out/result.json`](runs/2026-12-02_operator_and_fused_kernel/out/result.json) 和 [`out/result2.json`](runs/2026-12-02_operator_and_fused_kernel/out/result2.json)）。结果 3 来自 12 月 3 日上午的运行（[`runs/2026-12-03_cuda_graph_and_torch_compile/`](runs/2026-12-03_cuda_graph_and_torch_compile/)：[`cg_demo.py`](runs/2026-12-03_cuda_graph_and_torch_compile/cg_demo.py)、[`out/result_tiny.json`](runs/2026-12-03_cuda_graph_and_torch_compile/out/result_tiny.json)、[`out/result_big.json`](runs/2026-12-03_cuda_graph_and_torch_compile/out/result_big.json)，以及捕获到的 FX 图和 TorchInductor 生成的代码）。结果 4 来自 12 月 3 日下午的运行（[`runs/2026-12-03_cute_dsl_kernel_shapes/`](runs/2026-12-03_cute_dsl_kernel_shapes/)：[`cute_muladd.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_muladd.py)、[`cute_demo.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_demo.py)、[`out/result.json`](runs/2026-12-03_cute_dsl_kernel_shapes/out/result.json)，SASS 和寄存器导出在 [`out/dsl_dump/`](runs/2026-12-03_cute_dsl_kernel_shapes/out/dsl_dump/)；[`kernel_medians.py`](runs/2026-12-03_cute_dsl_kernel_shapes/kernel_medians.py) 从该文件打印 Kernel 表格）。结果 5 来自 12 月 4 日的三次运行（[`runs/2026-12-04_graph_replay_and_shapes/`](runs/2026-12-04_graph_replay_and_shapes/)、[`runs/2026-12-04_compile_and_shapes/`](runs/2026-12-04_compile_and_shapes/)、[`runs/2026-12-04_first_call_and_per_call_time/`](runs/2026-12-04_first_call_and_per_call_time/)），它们 `out/` 里的每个文件都包含命令行和完整输出。每次运行的启动和释放时间在 [`runs/runs.json`](runs/runs.json)。

### 结果 1：一行代码变成两个算子、两个 Kernel，CPU 在 GPU 算完之前就返回

本章每次运行用的都是这个模型：

```python
class TinyModel(torch.nn.Module):
    def __init__(self, w):
        super().__init__()
        self.register_buffer('w', w)

    def forward(self, x):
        return x * self.w + 2.0
```

12 月 2 日的 torch.profiler 结果，按 correlation id 把算子、启动和 Kernel 对应起来：

| 数据 | 算子 | CPU 上的启动 | GPU 上的 Kernel | Grid × block | Kernel 时间 |
|---|---|---|---|---|---|
| 4 个数 | `aten::mul` | `cudaLaunchKernel` | `vectorized_elementwise_kernel<4, …MulFunctor…>` | 1 × 128 | 0.99 µs |
| 4 个数 | `aten::add` | `cudaLaunchKernel` | `vectorized_elementwise_kernel<4, …CUDAFunctorOnSelf_add…>` | 1 × 128 | 1.02 µs |
| 67,108,864 个数 | `aten::mul` | `cudaLaunchKernel` | 同一个 Kernel | 65,536 × 128（每个线程 8 个数） | 225.03 µs |
| 67,108,864 个数 | `aten::add` | `cudaLaunchKernel` | 同一个 Kernel | 65,536 × 128 | 150.27 µs |

大规模时 65,536 个 block × 128 个线程 = 8,388,608 个线程，每个线程处理 8 个数。启动不等 GPU；30 次调用的中位数：

| 数据 | CPU 从调用返回 | GPU 算完 |
|---|---|---|
| 4 个数 | 14.9 µs | 21.2 µs |
| 67,108,864 个数 | 16.4 µs | 388.9 µs |

4 个数时，21.2 µs 里两个 Kernel 只占 2.01 µs，其余是 Python、算子分发和两次启动。大规模时调用在 16.4 µs 后返回，剩下的 372.5 µs 是 GPU 上的工作。局限：只有一次运行；一次调用里两个 Kernel 各自的开始时间没有单独测量。

### 结果 2：手写的融合 CUDA Kernel 快 1.41 倍，并改变了 15.9% 结果的最后一位

融合算子 `demo::mymuladd` 来自 [`out/muladd_op.cu`](runs/2026-12-02_operator_and_fused_kernel/out/muladd_op.cu)，用 `torch.utils.cpp_extension.load_inline` 和 nvcc 12.8 编译（36.5 s），只注册了 CUDA 实现：

```cpp
// kernel: runs on the GPU, one thread per number
__global__ void muladd_kernel(int64_t numel, const float* a, const float* b, float c, float* result) {
  int64_t idx = (int64_t)blockIdx.x * blockDim.x + threadIdx.x;
  if (idx < numel) result[idx] = a[idx] * b[idx] + c;
}
```

现在 trace 里是 `demo::mymuladd` → `cudaLaunchKernel` → `muladd_kernel(long, float const*, float const*, float, float*)`：4 个数时 grid 1 × 256、1.06 µs，67,108,864 个数时 grid 262,144 × 256、278.79 µs。对 CPU 张量调用它会报错 `Could not run 'demo::mymuladd' with arguments from the 'CPU' backend`。

| 测量项（12 月 2 日） | eager PyTorch（2 个 Kernel） | 融合算子（1 个 Kernel） |
|---|---|---|
| 每次调用，67,108,864 个数 | 0.3851 ms | 0.2737 ms（快 1.41 倍；之后 3 轮每轮都是 1.41） |
| 每次调用，4 个数 | 14.23 µs | 8.19 µs（快 1.74 倍；之后 3 轮为 1.72、1.73、1.72） |
| 每次调用搬运的字节数，大规模 | 1,342,177,280 | 805,306,368（少 40%） |
| 有效带宽，大规模 | 3,485.2 GB/s | 2,942.3 GB/s |
| 与 eager 不同的结果 | — | 4 个里 0 个；67,108,864 个里 10,664,192 个（15.9%），最大差 9.5367431640625e-07 |

最后一位为什么会变：融合 Kernel 编译成一条 `FFMA` 指令（[`out/sass_muladd.txt`](runs/2026-12-02_operator_and_fused_kernel/out/sass_muladd.txt)），只舍入一次；eager PyTorch 在乘法之后舍入一次，加法之后再舍入一次。用 `__fmul_rn` 和 `__fadd_rn` 写的对照 Kernel 编译成 `FMUL` + `FADD`（[`out/sass_muladd_nofma.txt`](runs/2026-12-02_operator_and_fused_kernel/out/sass_muladd_nofma.txt)），与 eager 的结果 0 个不同；融合算子与先按 float64 计算再舍入一次的结果也是 0 个不同。融合 Kernel 少搬 40% 的字节，带宽却更低，因为每个线程只加载一个 32 位数；结果 4 测量的就是这个影响。

### 结果 3：CUDA Graph 去掉启动开销，torch.compile 去掉一个 Kernel

12 月 3 日的 [`cg_demo.py`](runs/2026-12-03_cuda_graph_and_torch_compile/cg_demo.py)，每种数据量一个进程，六种设置依次测量；Kernel 时间取三次 profiler 调用中的第三次（结果文件 `trace` 里以 `#3` 结尾的条目）：

| 设置 | 4 个数：每次调用 | 4 个数：CPU 返回 / GPU 完成 | 67,108,864 个数：每次调用 | 67,108,864 个数：CPU 每次调用发出的操作 | 67,108,864 个数：GPU 上的 Kernel |
|---|---|---|---|---|---|
| 都不开（eager） | 11.07 µs | 11.8 / 18.1 µs | 387.04 µs | 2 × `cudaLaunchKernel` | 2 个：224.32 + 152.58 µs |
| 只开 CUDA Graph | 3.56 µs | 2.9 / 8.9 µs | 388.24 µs | 1 × `cudaGraphLaunch` | 2 个：224.51 + 150.72 µs |
| CUDA Graph，先拷入新输入 | 7.12 µs | 7.6 / 13.7 µs | 547.38 µs | 1 × `cudaMemcpyAsync` + 1 × `cudaGraphLaunch` | 拷贝 156.42 µs + 2 个 Kernel |
| 只开 torch.compile | 24.78 µs | 32.0 / 39.3 µs | 233.14 µs | 1 × `cuLaunchKernel` | 1 个 `triton_poi_fused_add_mul_0`：222.24 µs |
| 两个都开（在编译后的调用外面手动录图） | 2.73 µs | 2.8 / 8.4 µs | 231.85 µs | 1 × `cudaGraphLaunch` | 1 个：222.05 µs |
| `torch.compile(mode="reduce-overhead")` | 37.73 µs | 47.4 / 55.3 µs | 415.76 µs | 4 × `cudaLaunchKernel`（输入拷贝）+ 1 × `cudaGraphLaunch` | 4 个拷贝 Kernel 共 182.55 µs，+ Triton Kernel 221.44 µs |

各个开关改变了什么：

- **CUDA Graph** 用一次 `cudaGraphLaunch` 重放录下的启动：4 个数时一次调用从 11.07 µs 降到 3.56 µs（快 3.1 倍）；67,108,864 个数时跑的还是那两个 Kernel，时间仍是 388.24 µs。
- **torch.compile** 把两个算子变成一个 Triton Kernel。TorchDynamo 捕获到 `mul = l_x_ * l_self_buffers_w_` 和 `add = mul + 2.0`（[`out/fx_graph_big.py`](runs/2026-12-03_cuda_graph_and_torch_compile/out/fx_graph_big.py)），TorchInductor 生成了（[`out/inductor_code_big.py`](runs/2026-12-03_cuda_graph_and_torch_compile/out/inductor_code_big.py)）：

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

  两个 eager Kernel 合计 376.90 µs；这个 Triton Kernel 用时 222.24 µs（grid 65,536 × 128，每个线程 8 个数），所以一次调用从 387.04 µs 降到 233.14 µs（快 1.66 倍）。结果 2 的手写 Kernel 在同一台虚拟机的另一次开机里用时 278.79 µs。4 个数时编译后的调用要 24.78 µs，是 eager 的 2.2 倍：每次调用前，编译后的包装层都要检查 guard；这个原因是推断，没有测量。
- **两者一起用**，4 个数时为 2.73 µs（比 eager 快 4.1 倍），67,108,864 个数时为 231.85 µs（快 1.67 倍）。
- **`mode="reduce-overhead"`** 在这个脚本里两种规模都比 eager 慢：`x` 既不是参数也不是 buffer，所以每次调用都要把它拷进图的静态输入，大规模时多出 4 个拷贝 Kernel（共 182.55 µs）。没有尝试把 `x` 标成静态地址。

精度：CUDA Graph 的结果与 eager 逐位相同。torch.compile 与 eager 在 67,108,864 个结果里有 10,664,192 个不同（最大差 9.5367431640625e-07），与先按 float64 计算再舍入一次的结果 0 个不同：与结果 2 的手写 Kernel 数目一样。录图耗时：eager 为 3.978 ms（4 个数）和 4.595 ms（67,108,864 个数），编译后的调用为 0.903 ms 和 2.277 ms。局限：每个设置只在一次开机的一次运行里测量。

### 结果 4：在 CuTe DSL 里，启动的形状决定速度

[`cute_muladd.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_muladd.py) 参照 NVIDIA CUTLASS v4.9.0 的教程 `elementwise_add.ipynb`，把同一个乘加写成 CuTe DSL Kernel。形状由两个编译期参数决定：每个线程处理几个数、每个 block 几个线程：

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

[`cute_demo.py`](runs/2026-12-03_cute_dsl_kernel_shapes/cute_demo.py) 把它注册成 `torch.ops.cute_demo.muladd`，并把模型的 `forward` 改成调用它。Kernel 时间是 3 次 profiler 调用的中位数（括号里是最小值到最大值）；带宽 = 805,306,368 字节（读 `x`、读 `w`、写 `y`）÷ Kernel 时间；H100 NVL 的标称带宽是 3.9 TB/s，即 3,900 GB/s（[NVIDIA H100 产品规格](https://www.nvidia.com/en-us/data-center/h100/)，2026 年 12 月 9 日查阅）。

在 67,108,864 个数上运行模型的四种方式：

| 方式 | 每次调用 | GPU 上的 Kernel | 带宽 |
|---|---|---|---|
| eager | 387.98 µs | 2 个，共 375.02 µs | 3,578.9 GB/s（两个 Kernel 搬运 1,342,177,280 字节） |
| CuTe DSL 算子（只改了 `forward` 的一行） | 233.37 µs | 1 个，221.41 µs（221.06–223.91） | 3,637.2 GB/s |
| torch.compile | 234.17 µs | 1 个 `triton_poi_fused_add_mul_0`，221.92 µs | 3,628.8 GB/s |
| 结果 2 的 CUDA C++ 算子 | 280.77 µs | 1 个，276.74 µs（276.32–280.04） | 2,910.0 GB/s |

形状 1，每个线程处理几个数（每个 block 256 个线程）：

| 每个线程的数 | Block 数 | Kernel 时间 | 带宽 | 每个线程的指令（加载、存储、乘加） | 寄存器（profiler / cuobjdump） | 占用率（profiler 估算） |
|---|---|---|---|---|---|---|
| 1 | 262,144 | 275.91 µs（275.59–277.54） | 2,918.7 GB/s | 2 × `LDG.E`，1 × `STG.E`，1 × `FFMA` | 16 / 12 | 100% |
| 2 | 131,072 | 224.35 µs（223.17–224.77） | 3,589.5 GB/s | 2 × `LDG.E.64`，1 × `STG.E.64`，2 × `FFMA` | 16 / 12 | 100% |
| 4 | 65,536 | 221.47 µs（218.88–222.44） | 3,636.2 GB/s | 2 × `LDG.E.128`，1 × `STG.E.128`，4 × `FFMA` | 22 / 22 | 100% |
| 8 | 32,768 | 225.86 µs（224.87–226.02） | 3,565.5 GB/s | 4 × `LDG.E.128`，2 × `STG.E.128`，8 × `FFMA` | 26 / 26 | 100% |
| 16 | 16,384 | 261.41 µs（260.26–261.67） | 3,080.6 GB/s | 8 × `LDG.E.128`，4 × `STG.E.128`，16 × `FFMA` | 34 / 34 | 75% |

`LDG.E` 一次加载 32 位，`LDG.E.64` 加载 64 位，`LDG.E.128` 加载 128 位（4 个 float32 数）；每个线程 8 个和 16 个数时，编译器发出更多的 128 位加载。

形状 2，每个 block 几个线程（每个线程 4 个数）：

| 每个 block 的线程数 | Block 数 | Kernel 时间 | 带宽 | 占用率 |
|---|---|---|---|---|
| 32 | 524,288 | 347.88 µs（347.75–348.00） | 2,314.9 GB/s | 50% |
| 64 | 262,144 | 221.60 µs（218.53–221.63） | 3,634.1 GB/s | 100% |
| 128 | 131,072 | 221.76 µs（221.47–221.89） | 3,631.4 GB/s | 100% |
| 256 | 65,536 | 221.47 µs | 3,636.2 GB/s | 100% |
| 512 | 32,768 | 221.92 µs（221.19–222.69） | 3,628.8 GB/s | 100% |
| 1,024 | 16,384 | 222.53 µs（220.19–223.46） | 3,618.9 GB/s | 100% |

每个 block 32 个线程时，一个 SM 最多放 32 个 block，即 1,024 个线程，是其 2,048 线程上限的一半。

形状 3，block 的个数（`muladd_loop`，每个线程循环处理多份；每个线程 4 个数，每个 block 256 个线程）：

| Block 数 | 每个线程处理的份数 | Kernel 时间 | 带宽 | 占用率 |
|---|---|---|---|---|
| 1 | 65,536 | 31,368.51 µs（31,357.56–31,385.12） | 25.7 GB/s | 0%（132 个 SM 里只有 1 个在干活） |
| 132（每个 SM 1 个） | 496.5 | 354.28 µs（353.96–355.40） | 2,273.1 GB/s | 13%（每个 SM 256 个线程） |
| 1,056（每个 SM 8 个） | 62.06 | 231.68 µs（227.43–233.28） | 3,475.9 GB/s | 100%（每个 SM 2,048 个线程） |

一个 block 比 1,056 个 block 慢 31,368.51 ÷ 231.68 ≈ 135 倍。

语言的影响不如形状大：每个线程 1 个数、每个 block 256 个线程、262,144 个 block 时，CUDA C++ Kernel 用时 276.74 µs，CuTe DSL Kernel 用时 275.91 µs；每个线程 8 个数、每个 block 128 个线程、65,536 个 block 时，torch.compile 生成的 Triton Kernel 用时 221.92 µs，CuTe DSL Kernel 用时 223.91 µs（223.01–225.00）。

4 个数时 Kernel 很快，调用却很慢：

| 方式 | 每次调用 | Kernel |
|---|---|---|
| eager | 11.05 µs | 2 个，共 2.04 µs |
| 模型里的 CuTe DSL 算子 | 53.44 µs | 1 个，0.86 µs |
| 直接调用编译好的 CuTe 函数（1 个线程 × 4 个数） | 5.10 µs | 1 个，0.86 µs |
| 直接调用编译好的 CuTe 函数（4 个线程 × 1 个数） | 5.13 µs | 1 个，0.83 µs |
| 结果 2 的 CUDA C++ 算子 | 5.24 µs | 1 个，0.86 µs |

同一个 Kernel 放在模型里，每次调用多花 53.44 − 5.10 ≈ 48.3 µs（自定义算子分发、`view`、三次 `from_dlpack` 调用和编译缓存查找；没有逐项测量）。67,108,864 个数时，这段时间被 221 µs 的 Kernel 掩盖：在模型里 233.37 µs，直接调用 227.50 µs。

正确性与编译时间：4 个数时 CuTe DSL 算子返回 `[12, 42, 92, 162]`，与 eager 和 CUDA C++ 算子逐位相同；67,108,864 个数时，它与 CUDA C++ 算子、torch.compile 以及先按 float64 计算再舍入一次的结果都是 0 个不同，与 eager 有 10,664,192 个不同。带 CuTe DSL 算子的模型第一次调用（含首次编译）用了 0.715 s，之后每个新形状 0.050–0.071 s（`cute.compile`），torch.compile 第一次调用 1.4 s，CUDA C++ 的 `load_inline` 构建 35.5 s。局限：只有一次运行，每个形状 3 次 profiler 调用；占用率与慢形状之间的关系是推断，没有用 Nsight Compute 测量；每个线程 1 个和 2 个数时，profiler（16）和 `cuobjdump -res-usage`（12）给出的寄存器数不同。

### 结果 5：录好的图固定输入形状；torch.compile 只在第一次调用时付出代价

12 月 4 日的三次运行用的是从命令行读取输入的小程序。每个 `out/` 文件都包含命令和完整输出。[`tiny_graph.py`](runs/2026-12-04_graph_replay_and_shapes/tiny_graph.py) 录下的图能接受什么（`w = [10, 20, 30, 40]`）：

| 命令 | 结果 | 输出文件 |
|---|---|---|
| `python tiny_input.py 1,2,3,4` | eager，形状 (1, 4)：`[[12, 42, 92, 162]]` | [`01_left_1row.txt`](runs/2026-12-04_graph_replay_and_shapes/out/01_left_1row.txt) |
| `python tiny_input.py 1,2,3,4,5,6,7,8` | eager 报错：`The size of tensor a (8) must match the size of tensor b (4) at non-singleton dimension 1` | [`03_left_8nums.txt`](runs/2026-12-04_graph_replay_and_shapes/out/03_left_8nums.txt) |
| `python tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"` | 按形状 (1, 4) 录图，用新值重放：`[12, 42, 92, 162]`、`[52, 122, 212, 322]`、`[92, 202, 332, 482]` | [`04_graph_values.txt`](runs/2026-12-04_graph_replay_and_shapes/out/04_graph_values.txt) |
| `python tiny_graph.py "1,2,3,4" "1,2,3,4 5,6,7,8"` | 2 行的批次停在 `static_x.copy_(xb)`：`output with shape [1, 4] doesn't match the broadcast shape [2, 4]` | [`05_graph_rows.txt`](runs/2026-12-04_graph_replay_and_shapes/out/05_graph_rows.txt) |
| `python tiny_graph.py "1,2,3,4 5,6,7,8 9,10,11,12 7,8,9,10" "2,2,2,2"` | 没有报错：1 行的批次被广播进 4 行的输入，4 行全部变成 `[22, 42, 62, 82]` | [`07_graph_4rows_then_1row.txt`](runs/2026-12-04_graph_replay_and_shapes/out/07_graph_4rows_then_1row.txt) |
| `python tiny_graph_noshape.py "1,2,3,4"` | 在录图过程中构造输入会失败：`Cannot copy between CPU and CUDA tensors during CUDA graph capture unless the CPU tensor is pinned` | [`06_graph_noshape.txt`](runs/2026-12-04_graph_replay_and_shapes/out/06_graph_noshape.txt) |
| `python tiny_graph_probe.py replay_arg 1,2,3,4 5,6,7,8` | `CUDAGraph.replay() takes 1 positional argument but 2 were given`：重放不接受输入 | [`09_probe_replay_arg.txt`](runs/2026-12-04_graph_replay_and_shapes/out/09_probe_replay_arg.txt) |

[`tiny_graph.py`](runs/2026-12-04_graph_replay_and_shapes/tiny_graph.py) 的核心部分（注释说明了步骤：按第一批定死形状、热身 3 次、录图，以后每批拷进去再重放；形状对不上时拷贝那一行报错）：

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

torch.compile 遇到新的行数会重新编译。设置 `TORCH_LOGS=recompiles` 后，[`tiny_compile.py`](runs/2026-12-04_compile_and_shapes/tiny_compile.py) 依次处理 1、2、3 行，日志记录了一次重编译 `tensor 'x' size mismatch at index 0. expected 1, actual 2`，每次编译后的调用都只跑一个 `triton_poi_fused_add_mul_0`，而 eager 跑两个 Kernel（[`02_compile_rows.txt`](runs/2026-12-04_compile_and_shapes/out/02_compile_rows.txt)）。把编译后的调用录进图（[`tiny_both.py`](runs/2026-12-04_compile_and_shapes/tiny_both.py)），保留了单个 Triton Kernel，也保留了图的固定形状（[`05_both_values.txt`](runs/2026-12-04_compile_and_shapes/out/05_both_values.txt)、[`06_both_rows.txt`](runs/2026-12-04_compile_and_shapes/out/06_both_rows.txt)）。

第一次调用的代价：[`tiny_time.py`](runs/2026-12-04_first_call_and_per_call_time/tiny_time.py) 和 [`tiny_time_compile.py`](runs/2026-12-04_first_call_and_per_call_time/tiny_time_compile.py) 只差一行 `m = torch.compile(m)`。脚本在每条命令前清空 TorchInductor 和 Triton 的缓存，共跑 3 轮；大输入是 `rows=16777216`（16,777,216 行 × 4 = 67,108,864 个数，`w` 按行广播）：

| 数据 | 第一次调用，eager | 第一次调用，编译后 | 之后每次调用，eager | 之后每次调用，编译后 |
|---|---|---|---|---|
| 4 个数，第 1 / 2 / 3 轮 | 0.019 / 0.019 / 0.019 s | 2.316 / 1.047 / 1.037 s | 11.16 / 11.19 / 11.09 µs | 24.55 / 24.99 / 25.06 µs |
| 67,108,864 个数，第 1 / 2 / 3 轮 | 0.014 / 0.014 / 0.013 s | 1.404 / 1.144 / 1.148 s | 368.43 / 368.74 / 368.72 µs | 153.37 / 153.31 / 153.40 µs |

第 1 轮编译后的第一次调用比第 2、3 轮慢约一倍，尽管每条命令前都清空了缓存；第 2、3 轮还有什么是热的，没有测量。这里的每次调用时间比结果 3 低，因为这里的 `w` 只有 4 个数而不是 67,108,864 个，每次调用少读一个大数组。

### 耗时与费用

| 运行（日期，北京时间） | 运行内容 | 虚拟机时间，从发出启动请求到已释放 | 按目录价计算的费用 |
|---|---|---|---|
| 12 月 2 日 23:14:23–23:22:55 | 结果 1 和 2：`run_opdemo.sh`、`run_trace2.sh` | 8.53 分钟 | 1.29 美元 |
| 12 月 3 日 10:03:51–10:09:42 | 结果 3：`run_cgdemo.sh` | 5.85 分钟 | 0.88 美元 |
| 12 月 3 日 16:54:27–17:07:15 | 结果 4：`run_cutedemo.sh`；它的最后一步在 16:59:07 结束（`run.log` 里的 `STEP done 08:59:07`，UTC），虚拟机又运行了 8.1 分钟，因为编排脚本在运行结束后停下，由第二个脚本完成拷回和释放 | 12.8 分钟 | 1.94 美元 |
| 12 月 4 日 08:41:42–08:47:14 | 结果 5，录图程序 | 5.53 分钟 | 0.84 美元 |
| 12 月 4 日 09:37:20–09:43:26 | 结果 5，编译程序 | 6.1 分钟 | 0.92 美元 |
| 12 月 4 日 11:28:36–11:35:06 | 结果 5，第一次调用计时 | 6.5 分钟 | 0.98 美元 |
| 合计 | | 45.32 分钟 | 6.85 美元 |

费用等于虚拟机时间乘以每小时 9.074 美元，这是 2026 年 12 月 9 日从 Azure Retail Prices API 读取的 `Standard_NC40ads_H100_v5` 在 Spain Central 的 Linux 按需目录价。它不是账单：不含 OS 磁盘、网络和虚拟机停止期间的时间，而且虚拟机时间从发出启动请求算起，早于开始计费。时间来自每次运行的关机回执，连同秒数汇总在 [`runs/runs.json`](runs/runs.json)；每一行和合计都由秒数算出，只舍入一次。

这些运行没有覆盖：其他 GPU、其他 PyTorch 版本、不止一层的模型，以及在不同开机上的重复运行。

## 操作步骤

先运行离线检查；结果 5 的小程序在任何装有 NVIDIA GPU 的 Linux 机器上都能跑；结果 1 至 4 的每次完整运行需要一台与上面相同的虚拟机。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `python -m unittest discover -s tests -v`（在主目录下） | 数秒 |
| 2 | 装有 NVIDIA GPU 和 CUDA 版 PyTorch 的 Linux | 运行结果 5 的小程序 | `python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"` | 12 月 4 日在 H100 上：每条录图命令约 2 s，每条编译命令约 6 s，此前安装 PyTorch 用了 1 至 1.5 分钟 |
| 3 | Azure `Standard_NC40ads_H100_v5` 或其他 NVIDIA GPU 虚拟机 | 重复结果 1 至 5 的一次完整运行 | `bash /mnt/<folder>/run_*.sh` | 12 月 2 日至 4 日每次运行 5.53 至 12.8 分钟虚拟机时间，含虚拟机启动和拷回 |

**前置条件。**

- **第 1 步。** 只需 Python 3 标准库；已在 Windows 11 的 Python 3.13 上验证。
- **第 2、3 步。** 装有 NVIDIA 驱动（已验证 620.70.06）的 Ubuntu，CUDA Toolkit 位于 `/usr/local/cuda`（已验证 12.8，V12.8.93；结果 2 和 4 需要 `nvcc` 和 `cuobjdump`），`python3-venv`，以及 Triton 编译启动器所需的 `python3-dev`（缺少 `Python.h` 时脚本会用 `sudo apt-get` 安装）。需要能访问 `download.pytorch.org` 和 `pypi.org`。
- **虚拟机与费用。** 这些运行用的是 Spain Central 的 `Standard_NC40ads_H100_v5`，每小时 9.074 美元（目录价，2026 年 12 月 9 日）。按 Azure 文档中 N 系列 Linux 虚拟机的说明安装 GPU 驱动；用完请释放虚拟机。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
python -m unittest discover -s tests -v
```

这些测试不需要 GPU；它们检查本章的文件、贯穿例子的算术，以及“实现效果”列表里的每个数字都能在运行文件中找到。最后几行是 `OK` 和测试数量。

### 2. 在任意 NVIDIA GPU 上运行小程序

```bash
python3 -m venv ~/venv-h100 && . ~/venv-h100/bin/activate
pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
pip install numpy

cd H100-PyTorch-Operator-to-Kernel/runs/2026-12-04_graph_replay_and_shapes
python3 tiny_input.py 1,2,3,4
python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"
python3 tiny_graph.py "1,2,3,4" "1,2,3,4 5,6,7,8"
```

第一条命令打印 `shape (1, 4)` 和 `tensor([[ 12.,  42.,  92., 162.]], device='cuda:0')`；第二条打印 [`04_graph_values.txt`](runs/2026-12-04_graph_replay_and_shapes/out/04_graph_values.txt) 里的三行；第三条打印一行后停下，报出 [`05_graph_rows.txt`](runs/2026-12-04_graph_replay_and_shapes/out/05_graph_rows.txt) 里的 `RuntimeError`。12 月 4 日另外两个文件夹的命令就是它们 `out/` 文件开头的 `$ python …` 行，例如：

```bash
cd ../2026-12-04_compile_and_shapes
TORCH_LOGS=recompiles python3 tiny_compile.py "1,2,3,4" "5,6,7,8 9,10,11,12" "5,6,7,8 9,10,11,12 7,8,9,10"
cd ../2026-12-04_first_call_and_per_call_time
python3 tiny_time.py 1,2,3,4
python3 tiny_time_compile.py 1,2,3,4
```

`tiny_compile.py` 打印结果 5 里的那条重编译日志；`tiny_time.py` 打印 `第一次调用 <s> 秒` 和 `之后每次 <µs> 微秒`。时间取决于 GPU 和 CPU。

### 3. 在 H100 虚拟机上重复一次完整运行

每个运行脚本都在虚拟机临时盘上的一个固定目录里工作，在那里创建自己的虚拟环境，最后打印一行状态：

| 运行文件夹 | 把这些文件拷到 | 然后运行 | 成功时的最后一行 |
|---|---|---|---|
| `runs/2026-12-02_operator_and_fused_kernel` | `/mnt/opdemo` | `bash run_opdemo.sh`，然后 `bash run_trace2.sh` | `OPDEMO_RUN=0`、`OPTRACE2_RUN=0` |
| `runs/2026-12-03_cuda_graph_and_torch_compile` | `/mnt/cgdemo` | `bash run_cgdemo.sh` | `CGDEMO_RUN=0,0` |
| `runs/2026-12-03_cute_dsl_kernel_shapes` | `/mnt/cutedemo` | `bash run_cutedemo.sh` | `CUTEDEMO_RUN=0` |
| 任一 `runs/2026-12-04_*` | `/mnt/e2edemo` | `bash run_e2e.sh` | `E2E_RUN=<命令条数>`（9、6 或 12） |

以结果 3 为例：

```bash
RUN=H100-PyTorch-Operator-to-Kernel/runs/2026-12-03_cuda_graph_and_torch_compile
sudo mkdir -p /mnt/cgdemo && sudo chown "$USER" /mnt/cgdemo
cp "$RUN"/cg_demo.py "$RUN"/run_cgdemo.sh /mnt/cgdemo/
cd /mnt/cgdemo && bash run_cgdemo.sh
```

新生成的 `out/result_tiny.json` 和 `out/result_big.json` 与已发布的文件键相同；把时间与结果 3 对比，把结果检查项（`checks`）与已发布的文件对比。结果 4 要拷贝 `cute_muladd.py`、`cute_demo.py`、`muladd_op.cu` 和 `run_cutedemo.sh`，然后在 `/mnt/cutedemo` 下用 `python3 kernel_medians.py` 和 `python3 summarize_result.py` 打印表格。12 月 4 日的三个脚本共用 `/mnt/e2edemo`；运行下一个之前先把 `out/` 拷走。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `*_RUN=venv_failed` | 安装 `python3-venv`（`sudo apt-get install -y python3-venv`）后重新运行脚本 |
| `*_RUN=torch_install_failed` | 虚拟机访问不到 `download.pytorch.org`；检查出站网络 |
| `CUTEDEMO_RUN=cutedsl_install_failed` | 无法从 `pypi.org` 安装 `nvidia-cutlass-dsl==4.9.0` 或 `cuda-bindings`；检查 Python 版本（验证过的是 3.12）和出站网络 |
| 脚本立即以状态 2 退出 | 工作目录（`/mnt/opdemo`、`/mnt/cgdemo`、`/mnt/cutedemo` 或 `/mnt/e2edemo`）不存在；创建它并把文件拷进去 |
| `nvcc: command not found` 或 `load_inline` 失败 | 安装 CUDA Toolkit 并保持其位于 `/usr/local/cuda`，脚本会把它加进 `PATH` |
| Triton 编译启动器失败（缺少 `Python.h`） | 安装 `python3-dev`；`run_cgdemo.sh` 和 12 月 4 日的脚本会用 `sudo` 自动安装 |
| `RuntimeError: output with shape [1, 4] doesn't match the broadcast shape [2, 4]` | 结果 5 的预期现象：图是按 1 行录的；按新形状重新录图 |
| `Could not run 'demo::mymuladd' with arguments from the 'CPU' backend` | 结果 2 的预期现象：该算子只为 CUDA 张量注册 |
