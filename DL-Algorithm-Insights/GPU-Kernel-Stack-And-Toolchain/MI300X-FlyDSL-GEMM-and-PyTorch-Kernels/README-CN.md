# Azure MI300X 上的一次矩阵乘：FlyDSL GEMM v0 到 v2、PyTorch 背后的 hipBLASLt Kernel、decoder 层与寄存器实测

[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20ND96isr%20MI300X%20v5%20%C2%B7%208%C3%97%20MI300X-0078D4)](#目的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-5%20%E6%AC%A1%20%C2%B7%202026%20%E5%B9%B4%2012%20%E6%9C%88%207%E2%80%938%20%E6%97%A5-0078D4)](#实现效果)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-ROCm%207.2.4%20%C2%B7%20PyTorch%202.14.1%20%C2%B7%20FlyDSL%200.5.5%20%C2%B7%20hipBLASLt-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-%E4%B8%BB%E7%9B%AE%E5%BD%95%20unittest-0078D4)](../docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md) · 属于 [GPU Kernel 技术栈与工具链](../README-CN.md)

## 目的

矩阵乘占了 transformer 层的大部分 GPU 时间。在 AMD Instinct MI300X 上，它可以来自两个地方：PyTorch 选中的库 Kernel（hipBLASLt），或者你自己写的 Kernel，例如用 AMD 的 Python Kernel 语言 FlyDSL 写。教程会展示 Kernel 一步步变快，却很少说明 PyTorch 实际启动的是哪个 Kernel、工作落在 GPU 304 个计算单元中的哪些上，以及手调的 Kernel 放进真实模型层以后还能不能赢。本章在一台 Azure MI300X 虚拟机上，把一次小矩阵乘从 Python 那一行一路跟到一个 GPU wave 的寄存器，并按完整尺寸测量公开的 FlyDSL 教程 `tingqli/gfx942-flydsl-tutorials`（MIT 许可证，提交 `024cc58c`）。

贯穿全章的例子是 bfloat16 的 `C = A·Bᵀ`，`M = N = K = 32`，`A` 的第 `m` 行全是 `m + 1`，`B` 的第 `n` 行全是 `n + 1`，所以 `C[m, n] = 32 × (m + 1) × (n + 1)`，`C[3, 5] = 32 × 4 × 6 = 768`。六个问题：

1. 教程的第一个 Kernel（v0）在 MI300X 上能算出 768 吗？它的 Python 代码在变成机器码的路上变成了什么？见[结果 1](#结果-1示例打印-7680一条-mfma-指令穿过-18-个文件)。
2. 同一个乘法，PyTorch 运行的是哪个算子、哪个 Kernel？这个 Kernel 从哪里来？见[结果 2](#结果-2pytorch-运行的是从按需加载的-code-object-里选出的-hipblaslt-kernel)。
3. 在教程的完整尺寸下，v0、v1、v2 能追到 PyTorch 的什么程度？是什么限制了它们？见[结果 3](#结果-3在-8192--9728--8192-下v2-达到-6595-tflops时钟降到-1270-mhz)。
4. workgroup 落在 304 个计算单元中的哪些上？多出一个时会怎样？见[结果 4](#结果-4每个计算单元只放一个-64-kb-的-workgroup第-305-个要等满一轮)。
5. 在真实的 decoder 层里，矩阵乘占多少时间？教程的 v2 能让这一层变快吗？见[结果 5](#结果-5在-qwen25-7b-的一层里矩阵乘占-75-的-gpu-时间换成教程-v2-反而让这一层变慢)。
6. 调试器能否在这台虚拟机上停住一个 GPU wave，看到 768 在寄存器里成形？见[结果 6](#结果-6rocgdb-单步执行-v0-的-wave第-5-号-lane-从-384-变成-768)。

答案在[实现效果](#实现效果)，每一项都链接到对应运行的文件；[操作步骤](#操作步骤)运行离线检查，并在 MI300X 虚拟机上重复每一次运行。

<img src="images/mi300x-test-setup.svg" width="900" alt="MI300X 章节的测试环境。West US 的一台 Azure Standard_ND96isr_MI300X_v5 Spot 虚拟机，镜像 ubuntu-hpc 2404-rocm，运行容器 rocm/dev-ubuntu-24.04:7.2.4-complete，装有 torch 2.14.1+rocm7.2、flydsl 0.5.5 和提交 024cc58c 的教程。四条路径通往 GPU 0，即一块 AMD Instinct MI300X VF，8 个 XCD，每个 38 个计算单元：FlyDSL GEMM 教程 v0 到 v2（Python Kernel、18 个 MLIR 和 LLVM 文件、gfx942 机器码、hipModuleLaunchKernel）；PyTorch nn.Linear（aten::linear、aten::matmul、aten::mm、按需加载 code object 的 hipBLASLt、hipExtModuleLaunchKernel）；Qwen2.5-7B-Instruct 的第 0 层；以及 rocgdb 单步执行一个 wave。虚拟机上的工具：torch.profiler、rocprofv3、amd-smi、workgroup 落点探测程序、strace、gdb 和 rocgdb。">

图里画的是：2026 年 12 月 7 日和 8 日的运行通往同一块 GPU 的四条路径，以及记录它们的工具。这是为本章绘制的原创示意图；名称和数量来自“实现效果”里链接的运行文件。

开始之前要知道六点：

- **在哪里跑的。** 2026 年 12 月 7 日和 8 日，在 West US 的一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机上跑了五次（8 × AMD Instinct MI300X；在虚拟机里每块 GPU 报告为 `AMD Instinct MI300X VF`，gfx942），镜像 `ubuntu-hpc` `2404-rocm`，容器 `rocm/dev-ubuntu-24.04:7.2.4-complete`，`torch 2.14.1+rocm7.2` 来自 `download.pytorch.org/whl/rocm7.2`，`flydsl 0.5.5`，教程位于提交 `024cc58ce2729fb0530d5a4a048413ce21e80387`，其中 35 个文件按 [`expected_files.sha256`](runs/2026-12-07_flydsl_gemm_v0_to_v2/expected_files.sha256) 核对过。每次运行都是启动虚拟机、在容器里运行、带 SHA-256 核对拷回结果，再释放虚拟机。
- **哪些是我们的，哪些是教程的。** Kernel v0、v1、v2 和 `bench.py` 属于教程（MIT 许可证，版权归 tingqli）；这里引用的教程数字来自它的 `slides/data/bench.txt`。示例程序、落点探测程序、decoder 层和调试器脚本以及每一个测量数字都是我们的。这里不代表 AMD 的立场。
- **数字指什么。** 教程 Kernel 用教程自己的 `bench.timeit` 计时（5 次热身，50 次取中位数，HIP event），并用它的 `allclose(atol=1e-5, rtol=1e-5)` 检查；TFLOPS = `2 × M × N × K` ÷ 时间。小示例用 `torch.equal` 逐位核对。计时基准在其他步骤结束后、GPU 0 独占时运行。
- **部分程序输出是中文。** 这些运行是为一个中文视频系列做的，几个脚本打印中文标签，本页原样引用。
- **运行文件改了什么。** [`out_round3/progress.log`](runs/2026-12-08_registers_with_rocgdb/out_round3/progress.log) 里虚拟机的主机名替换成了 `mi300x-vm`，两个 `isa_stats_*.json` 文件 `file` 字段里的本地路径截成了文件名；编译好的落点探测程序没有放进来，因为第 4 步会用 [`cta_probe.hip`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cta_probe.hip) 编译它。除此之外没有改动。
- **没有覆盖的。** H100 与 MI300X 的对比（[H100 章节](../H100-PyTorch-Operator-to-Kernel/README-CN.md)测的是另一个受显存带宽限制的模型）、FP8 Kernel、多块 GPU，以及教程的指令级 ATT trace：它在 12 月 7 日的运行里失败了（[`out/steps.tsv`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/steps.tsv) 中 `att_v2` 退出码为 1）。

## 实现效果

按工作的先后顺序，六个结果：

1. [示例打印 768.0，一条 MFMA 指令穿过 18 个文件](#结果-1示例打印-7680一条-mfma-指令穿过-18-个文件)：22 行的 FlyDSL 程序打印 `C[3,5] = 768.0` 和 `same as torch: True`；它的 Kernel 是 1 个 64 线程的 workgroup、43 条机器指令，其中 8 条是 `v_mfma_f32_16x16x16_bf16`。
2. [PyTorch 运行的是从按需加载的 code object 里选出的 hipBLASLt Kernel](#结果-2pytorch-运行的是从按需加载的-code-object-里选出的-hipblaslt-kernel)：`nn.Linear` 经过 `aten::linear` → `aten::matmul` → `aten::mm` → `hipExtModuleLaunchKernel`，到达一个 4 个 workgroup 的 `…MT16x16x256…` Kernel；在 8192 × 9728 × 8192 下，一个 1,406 个 workgroup 的 `…MT256x224x64…` Kernel 用时 2,064.4 µs（632.5 TFLOPS）；它所在的 code object 含 412 个 Kernel。
3. [在 8192 × 9728 × 8192 下，v2 达到 659.5 TFLOPS，时钟降到 1,270 MHz](#结果-3在-8192--9728--8192-下v2-达到-6595-tflops时钟降到-1270-mhz)：3 次运行中，v0（128 × 128 分块）达到 371.0 TFLOPS，v1 447.1，v2 659.5，PyTorch 631.2；v2 持续运行 12 秒时 GPU 一直在 750 W，时钟稳定在 1,270 MHz，而 v0 为 1,410 MHz。
4. [每个计算单元只放一个 64 KB 的 workgroup，第 305 个要等满一轮](#结果-4每个计算单元只放一个-64-kb-的-workgroup第-305-个要等满一轮)：304 个 workgroup 用 201.2 µs 跑完，323 个需要 402.2 µs；在对应的 v2 形状下，304 个 workgroup 时乘法用 537.2 µs，323 个时用 910.1 µs；每次探测中第 `i` 个 workgroup 都落在 XCD `(i + 6) mod 8` 上。
5. [在 Qwen2.5-7B 的一层里，矩阵乘占 75% 的 GPU 时间，换成教程 v2 反而让这一层变慢](#结果-5在-qwen25-7b-的一层里矩阵乘占-75-的-gpu-时间换成教程-v2-反而让这一层变慢)：2,048 个 token 时，7 个投影占这一层 GPU 时间的 68.0% + 7.0%；7 个全部换成教程 v2 后，这一层用时 3,463.0 µs，原来是 2,487.0 µs。
6. [rocgdb 单步执行 v0 的 wave，第 5 号 lane 从 384 变成 768](#结果-6rocgdb-单步执行-v0-的-wave第-5-号-lane-从-384-变成-768)：调试器停住了 v0 Kernel 唯一的 wave，单步执行全部 43 条指令，读到第 5 号 lane 的累加寄存器 `a3` 在第 17 条指令后是 384、第 22 条之后是 768，存到 `C` + 404 字节处；没有调试信息的 hipBLASLt Kernel 一次也没有停下。

数据来源：每次运行在 [`runs/`](runs/) 下都有自己的文件夹，里面是原样运行过的脚本和原始输出。结果 1、3、4 来自 12 月 7 日下午的运行（[`runs/2026-12-07_flydsl_gemm_v0_to_v2/`](runs/2026-12-07_flydsl_gemm_v0_to_v2/)：示例 [`example_32x32x32.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_32x32x32.py) 和 [`example_256x256x192.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_256x256x192.py)、探测程序 [`cta_probe.hip`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cta_probe.hip)、[`shape_scan.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/shape_scan.py)，原始输出在 `out/`，汇总在 `analysis/`，由同一文件夹里的 `*_summary.py`、`probe_analyze.py`、`ir_layers.py` 和 `isa_summary.py` 写出）。结果 2 来自 12 月 7 日晚上（[`runs/2026-12-07_pytorch_operator_and_kernel/`](runs/2026-12-07_pytorch_operator_and_kernel/)、[`analysis/op_chain.txt`](runs/2026-12-07_pytorch_operator_and_kernel/analysis/op_chain.txt)）和 12 月 8 日上午的运行（[`runs/2026-12-08_pytorch_linear_down_to_isa/`](runs/2026-12-08_pytorch_linear_down_to_isa/)：[`linear_768.py`](runs/2026-12-08_pytorch_linear_down_to_isa/linear_768.py)、[`codeobj.py`](runs/2026-12-08_pytorch_linear_down_to_isa/codeobj.py)）。结果 5 来自 [`runs/2026-12-08_qwen2_5_decoder_layer/`](runs/2026-12-08_qwen2_5_decoder_layer/)，结果 6 来自 [`runs/2026-12-08_registers_with_rocgdb/`](runs/2026-12-08_registers_with_rocgdb/)，其中 `out_round1` 到 `out_round3` 保存了当天的三轮。每次运行的开关机时间在 [`runs/runs.json`](runs/runs.json)。

### 结果 1：示例打印 768.0，一条 MFMA 指令穿过 18 个文件

[`example_32x32x32.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_32x32x32.py) 在教程的 `kernels/gemm` 目录下运行（它的中文注释说明：这是一个能手算核对的矩阵乘；A 的第 `m` 行全是 `m + 1`；一块 32 × 32，网格 1 × 1，一个 wave）：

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

12 月 7 日它在 GPU 0 上的输出（[`out/ex32.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/ex32.log)）：

```text
C[3,5] = 768.0
C[0,0] = 32.0  C[31,31] = 32768.0
same as torch: True
```

加上 `FLYDSL_DUMP_IR=1 FLYDSL_DEBUG_DUMP_ASM=1` 再运行一次，编译器为 Kernel `gemm_v0_0` 写出 18 个文件，从 `00_origin.mlir` 到 `17_final_isa.s`（[`out/dumps_ex32/gemm_v0_0/`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/dumps_ex32/gemm_v0_0/)，计数见 [`analysis/ex32_ir_layers.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/ex32_ir_layers.txt)）。同一个乘累加在这些文件里始终可以辨认：MLIR 文件里是 `rocdl.mfma.f32.16x16x16bf16.1k`，`16_llvm_ir.ll` 里是 `@llvm.amdgcn.mfma.f32.16x16x16bf16.1k`，`17_final_isa.s` 里是 `v_mfma_f32_16x16x16_bf16`。Kernel 主体（[`analysis/ex32_isa_body.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/ex32_isa_body.txt)）共 43 条指令：4 条 `global_load_dwordx4` 读 `A` 和 `B`，8 条 `v_mfma_f32_16x16x16_bf16`（4 个 16 × 16 的输出块，每块沿 `K` 分两步、每步 16），16 条 `global_store_dword` 写 `C`，以及 `s_endpgm`。

我们的第二个示例 [`example_256x256x192.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/example_256x256x192.py) 在 256 × 256 × 192 上运行教程的三个 Kernel（v0 用 128 × 128 分块，所以是 4 个 workgroup；v1 和 v2 用一个 256 × 256 分块）；三者都打印了 `C[3,5] = 4608`、`C[255,255] = 12582912` 和 `same as torch: True`（[`out/ex256.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/ex256.log)）。它们的机器码（[`analysis/ex256_isa_summary.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/ex256_isa_summary.txt)）：

| 256 × 256 × 192 下的 Kernel | 指令数 | `v_mfma` | 每个 workgroup 的 LDS | `s_barrier` | VGPR | 每个 workgroup 的线程数 |
|---|---|---|---|---|---|---|
| v0（128 × 128 分块） | 1,332 | 128 | 0 | 0 | 328 | 64 |
| v1（256 × 256 分块，经 LDS） | 993 | 256 | 65,536 字节 | 2 | 336 | 256 |
| v2（v1 加软件流水） | 1,711 | 768 | 65,536 字节 | 6 | 492 | 256 |

### 结果 2：PyTorch 运行的是从按需加载的 code object 里选出的 hipBLASLt Kernel

同一个 32 × 32 × 32 的乘法写成 `nn.Linear(32, 32, bias=False)`、权重设为 `B`（[`linear_768.py`](runs/2026-12-08_pytorch_linear_down_to_isa/linear_768.py)），打印 `C[3,5] = 768.0`。12 月 7 日（[`analysis/op_chain.txt`](runs/2026-12-07_pytorch_operator_and_kernel/analysis/op_chain.txt)）和 12 月 8 日（[`out/trace32.log`](runs/2026-12-08_pytorch_linear_down_to_isa/out/trace32.log)）的 torch.profiler 结果：

| 调用 | 算子 | 启动 | Kernel | Workgroup × 线程 | Kernel 时间 |
|---|---|---|---|---|---|
| `nn.Linear`，32 × 32 × 32 | `aten::linear` → `aten::t`、`aten::matmul` → `aten::mm` | `hipExtModuleLaunchKernel` | `Cijk_Alik_Bljk_BBS_BH_Bias_HA_S_SAV_UserArgs_MT16x16x256_MI16x16x1_…_WG16_4_4` | 4 × 256 | 8.5 µs（12 月 7 日），6.454 µs（12 月 8 日） |
| 同样的数用 FlyDSL v0 | 无 | `hipModuleLaunchKernel` | `gemm_v0_0` | 1 × 64 | 3.4 µs |
| `F.linear`，8192 × 9728 × 8192 | `aten::linear` → `aten::matmul` → `aten::mm` | `hipExtModuleLaunchKernel` | `…MT256x224x64_MI16x16x1_…_WG64_4_1` | 1,406 × 256 | 20 次的中位数：2,064.4 µs，632.5 TFLOPS |
| `torch.matmul(A, B.T)`，同一尺寸（教程的 `bench.py`） | `aten::matmul` → `aten::mm` | `hipExtModuleLaunchKernel` | 同一个 Kernel | 1,406 × 256 | 20 次的中位数：2,047.0 µs，637.9 TFLOPS |

profiler 用 work-item 报告 hipBLASLt 的 grid（1,024 和 359,936）；除以每个 workgroup 256 个线程，就是 4 个和 1,406 个 workgroup。rocprofv3 记录大 Kernel 用了 65,024 字节 LDS、120 个 VGPR 和 352 个累加寄存器。Kernel 名字里写着它的分块：`MT256x224x64` 是 256 × 224 的输出块、沿 `K` 每步 64，`MI16x16x1` 是 16 × 16 矩阵指令，`BBS` 表示 bfloat16 输入和输出，见 AMD ROCm 博客文章 "Reverse-Engineering hipBLASLt TensileLite Kernels"。

为什么是 hipBLASLt：这个 PyTorch 构建报告 `torch.backends.cuda.preferred_blas_library()` = `_BlasBackend.Cublaslt`，在 ROCm 上就是 hipBLASLt（`torch 2.14.1+rocm7.2`，HIP `7.2.53211`）。12 月 8 日沿调用栈往下看（[`out/codeobj32.log`](runs/2026-12-08_pytorch_linear_down_to_isa/out/codeobj32.log)、[`out/gdb_launch.log`](runs/2026-12-08_pytorch_linear_down_to_isa/out/gdb_launch.log)）：

- 在 `hipExtModuleLaunchKernel` 处的调用栈有 24 层，从这个函数（`libamdhip64.so`）一直到 `torch::autograd::THPVariable_linear`，中间经过 `TensileLite::hip::SolutionAdapter::launchKernel` 和 `runContractionProblem`。
- `strace` 显示 hipBLASLt 为这次调用打开了 8 个文件：两次 `libhipblaslt.so`、按需加载目录 `TensileLibrary_lazy_gfx942.dat` 和 `TensileLiteLibrary_lazy_Mapping.dat`、`Kernels.so-000-gfx942.hsaco`（2,363 个 Kernel，都不是我们要的那个）、两个 `.dat` 解决方案文件，以及装着这个 Kernel 的压缩包 `TensileLibrary_BB_BB_HA_Bias_SAV_UA_Type_BB_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx942.co`（[`out/codeobj32/opened_files.txt`](runs/2026-12-08_pytorch_linear_down_to_isa/out/codeobj32/opened_files.txt)）。
- 解包后，这个 code object 定义了 412 个 Kernel（[`analysis/kernel_symbols.txt`](runs/2026-12-08_pytorch_linear_down_to_isa/analysis/kernel_symbols.txt)）。`MT16x16x256` Kernel 共 2,641 条指令，其中 13 条 `v_mfma_f32_16x16x16_bf16`，第一条位于第 983 条指令；`MT256x224x64` Kernel 共 53,713 条指令，其中 2,016 条是它（[`analysis/isa_stats_MT16x16x256.json`](runs/2026-12-08_pytorch_linear_down_to_isa/analysis/isa_stats_MT16x16x256.json)、[`analysis/isa_stats_MT256x224x64.json`](runs/2026-12-08_pytorch_linear_down_to_isa/analysis/isa_stats_MT256x224x64.json)）。

### 结果 3：在 8192 × 9728 × 8192 下，v2 达到 659.5 TFLOPS，时钟降到 1,270 MHz

教程的 `bench.py` 在 GPU 有 304 个计算单元时选择 `M, N, K = 8192, 9728, 8192`；输入是 bfloat16，教程 Kernel 输出 float32，PyTorch 输出 bfloat16。在只有 GPU 0 工作时跑了三次（[`out/bench_run1.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/bench_run1.txt) 至 `bench_run3.txt`，汇总见 [`analysis/bench_summary.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/bench_summary.txt)）：

| 用例（`bench.py` 中的名称） | 第 1 / 2 / 3 次（µs） | 中位数 | TFLOPS | 结果正确 | 教程的记录（µs，TFLOPS） |
|---|---|---|---|---|---|
| `v0_64x64`：v0，64 × 64 分块 | 8175.4 / 8181.1 / 8162.3 | 8175.4 µs | 159.7 | True | 8051.1，162.2 |
| `v0_128x128`：v0，128 × 128 分块 | 3518.9 / 3517.0 / 3519.1 | 3518.9 µs | 371.0 | True | 3862.7，338.0 |
| `v0_ilp` | 3742.4 / 3721.6 / 3735.7 | 3735.7 µs | 349.5 | True | 未记录 |
| `v0_preshuffle_noilp` | 2508.7 / 2520.8 / 2517.4 | 2517.4 µs | 518.7 | True | 未记录 |
| `v0_preshuffle`：v0，`B` 预先重排 | 1971.3 / 1974.8 / 1969.5 | 1971.3 µs | 662.4 | True | 未记录 |
| `v1`：256 × 256 分块，经 LDS | 2941.0 / 2920.4 / 2910.5 | 2920.4 µs | 447.1 | True | 2964.9，440.4 |
| `v1_flyswz` | 2927.0 / 2934.2 / 2924.6 | 2927.0 µs | 446.1 | True | 未记录 |
| `v2_nosched`：不带指令调度的 v2 | 2254.5 / 2254.6 / 2257.6 | 2254.6 µs | 579.1 | True | 2259.1，578.0 |
| `v2`：v1 加软件流水 | 1975.2 / 1979.8 / 1981.0 | 1979.8 µs | 659.5 | True | 2013.1，648.6 |
| `torch`：`torch.matmul`，hipBLASLt | 2050.0 / 2068.7 / 2068.4 | 2068.4 µs | 631.2 | `bench.py` 不检查 | 2061.2，633.4 |

教程记录过的用例，我们的中位数都在其记录的 10% 以内；差距最大的是 128 × 128 分块的 v0（371.0 对 338.0 TFLOPS）。在这个尺寸下，`B` 预先重排的 v0 与 v2 持平（662.4 对 659.5 TFLOPS）；教程的记录里没有这一行。

持续负载下的时钟和功耗（[`analysis/sustain_summary.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/sustain_summary.txt) 以及 `amd-smi` 采样的 `smi_sustain_*.txt` 文件）：每个 Kernel 以 100 次调用为一组连续运行约 12 秒。

| Kernel | 100 次调用的组数 | 每次调用的中位数 | TFLOPS | XCD 时钟，活动度 ≥ 90% 的采样中位数 | 插槽功耗，中位数 |
|---|---|---|---|---|---|
| v2 | 61 | 1,991.7 µs | 655.6 | 1,270 MHz | 750 W |
| PyTorch | 58 | 2,074.4 µs | 629.4 | 1,342 MHz | 750 W |
| v0，128 × 128 | 34 | 3,547.1 µs | 368.1 | 1,410 MHz | 750 W |

三个 Kernel 都跑在 750 W；越快的 Kernel 时钟越低。

硬件计数器按教程 `measure.sh` 的公式计算（L2 命中率 = 命中 ÷（命中 + 未命中）；从显存读取的字节 = `(RDREQ − RDREQ_32B) × 64 + RDREQ_32B × 32`；MFMA 忙碌率 = `SQ_VALU_MFMA_BUSY_CYCLES ÷ (GRBM_GUI_ACTIVE × 304)`），每项是 57 次 dispatch 的平均（[`out/counters.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/counters.txt)）：

| Kernel | L2 命中率 | 从显存读取的字节 | MFMA 忙碌率 | LDS bank 冲突 |
|---|---|---|---|---|
| v0，128 × 128 | 71.7% | 5.74 GB | 20.8% | 0 |
| v0，`B` 预先重排 | 88.9% | 0.92 GB | 42.8% | 0 |
| v1 | 71.3% | 1.43 GB | 20.3% | 0 |
| v2 | 72.3% | 1.37 GB | 41.0% | 0 |

这些百分比沿用 `measure.sh` 的定义，用于在 Kernel 之间比较，不是 GPU 峰值的占比。

### 结果 4：每个计算单元只放一个 64 KB 的 workgroup，第 305 个要等满一轮

[`cta_probe.hip`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cta_probe.hip) 按 v1 和 v2 的大小启动 workgroup（256 个线程、65,536 字节 LDS）；每个 workgroup 记录自己运行在哪个 XCD 和计算单元上，然后空转 200 µs（[`analysis/probe_analysis.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/probe_analysis.txt)）：

| Workgroup 数 | 用到的计算单元数 | 一个计算单元上同时运行的个数 | 轮数（每轮启动的 workgroup 数） | 总跨度 |
|---|---|---|---|---|
| 152 | 152 | 1 | 1（152） | 201.3 µs |
| 304 | 304 | 1 | 1（304） | 201.2 µs |
| 323 | 304 | 1 | 2（304、19） | 402.2 µs |
| 608 | 304 | 1 | 2（304、304） | 401.0 µs |
| 627 | 304 | 1 | 3（304、304、19） | 601.8 µs |
| 1,216，即 v1 和 v2 在完整尺寸下的网格（32 × 38） | 304 | 1 | 4（每轮 304） | 802.5 µs |

像 v0 那样 64 个线程、16,384 字节 LDS 的 workgroup（网格 64 × 76 = 4,864），一个计算单元上最多同时跑 4 个，分 4 轮、每轮 1,216 个。304 个计算单元全都用上，8 个 XCD 每个 38 个（[`analysis/xcd_cu_count.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/analysis/xcd_cu_count.txt)）。在每个 workgroup 里读出的寄存器 `XCC_ID` 表明，每次探测中第 `i` 个 workgroup 都落在 XCD `(i + 6) mod 8` 上，而教程的 README 写的是 `i mod 8`；偏移 6 的原因没有调查。

同样的台阶也出现在矩阵乘本身。[`shape_scan.py`](runs/2026-12-07_flydsl_gemm_v0_to_v2/shape_scan.py) 固定 `M = 4,864`、`K = 8,192`，令 `N = 256 × n`，于是 v2 运行 `19 × n` 个 workgroup（[`out/shape_scan.csv`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/shape_scan.csv)，每个用例结果都正确）：

| n | Workgroup 数 | v2 时间 | v2 TFLOPS | v1 时间 |
|---|---|---|---|---|
| 15 | 285 | 538.7 µs | 568.0 | 未运行 |
| 16 | 304 | 537.2 µs | 607.6 | 717.9 µs |
| 17 | 323 | 910.1 µs | 381.1 | 1,271.6 µs |
| 32 | 608 | 1,105.0 µs | 590.8 | 1,481.7 µs |
| 33 | 627 | 1,380.8 µs | 487.6 | 1,985.6 µs |
| 48 | 912 | 1,652.4 µs | 592.6 | 未运行 |
| 49 | 931 | 1,961.1 µs | 509.7 | 未运行 |
| 64 | 1,216 | 2,190.5 µs | 596.1 | 未运行 |

从 304 个到 323 个 workgroup（工作量多 6%），v2 的时间多出 69%（537.2 → 910.1 µs），v1 多出 77%。完整的 21 行表格在 [`out/shape_scan.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/shape_scan.log)。

### 结果 5：在 Qwen2.5-7B 的一层里，矩阵乘占 75% 的 GPU 时间，换成教程 v2 反而让这一层变慢

[`fetch_layer0.py`](runs/2026-12-08_qwen2_5_decoder_layer/fetch_layer0.py) 用 HTTP range 请求只下载 `Qwen/Qwen2.5-7B-Instruct`（提交 `a09a35458c702b33eeacc393d103063234e8bc28`）的第 0 层：第 0 层的 12 个权重和嵌入表的 3 行，存成 15 个张量（[`out/fetch.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/fetch.log)）。[`decoder_layer.py`](runs/2026-12-08_qwen2_5_decoder_layer/decoder_layer.py) 用 transformers 4.51.0（`Qwen2DecoderLayer`）搭出这一层，用 torch.profiler 记录一次前向，把每个顶层算子归入一类：`aten::addmm`（乘加，即带 bias 的三个投影）、`aten::mm` 和 `aten::bmm`（矩阵乘）、`aten::add`、`aten::mul`（逐元素）、attention 以及其他。输入是“我爱中国”，3 个 token（35946、99242、58695），以及把同一句话重复到 2,048 个 token（[`out/layer3.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/layer3.log)、[`out/layer2048.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/layer2048.log)）：

| 算子类别 | 算子数 | 3 个 token：GPU 时间 | 3 个 token：占比 | 2,048 个 token：GPU 时间 | 2,048 个 token：占比 |
|---|---|---|---|---|---|
| 矩阵乘（o、gate、up、down 投影） | 4 | 141.9 µs | 40.9% | 1,751.1 µs | 68.0% |
| 乘加（带 bias 的 q、k、v 投影） | 3 | 30.9 µs | 8.9% | 179.9 µs | 7.0% |
| 逐元素乘 | 9 | 43.9 µs | 12.6% | 173.0 µs | 6.7% |
| 加法 | 6 | 28.7 µs | 8.3% | 58.4 µs | 2.3% |
| Attention | 1 | 12.0 µs | 3.5% | 171.7 µs | 6.7% |
| 其他（RMSNorm 的各步、SiLU、拷贝） | 17 | 89.9 µs | 25.9% | 239.8 µs | 9.3% |

3 个 token 时，这一层分散在 40 个小算子上；2,048 个 token 时，七个投影占 GPU 时间的 75.0%。程序手工核对了一个数：token 0 的 `q_proj` 第 0 个元素是 0.2582 + bias 0.4082 = 0.6664，以 bfloat16 存成 0.6680，与这一层算出的值相同。

[`layer_gemm_v2.py`](runs/2026-12-08_qwen2_5_decoder_layer/layer_gemm_v2.py) 随后把每个投影的输入和权重交给教程 v2（256 × 256 分块），用教程的 `allclose` 检查结果、用教程的 `timeit` 计时，token 数为 2,048（[`out/gemm_v2.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/gemm_v2.log)）：

| 投影 | M × N × K | v2 的 workgroup 数 | Bias | 结果正确（最大差） | 与 PyTorch 逐位相同 | 教程 v2 | PyTorch |
|---|---|---|---|---|---|---|---|
| q_proj | 2048 × 3584 × 3584 | 112 | 有 | True（1.9e-05） | 100.00% | 154.7 µs | 124.6 µs |
| k_proj | 2048 × 512 × 3584 | 16 | 有 | True（4.3e-06） | 100.00% | 139.2 µs | 45.0 µs |
| v_proj | 2048 × 512 × 3584 | 16 | 有 | True（1.7e-06） | 99.93% | 139.4 µs | 45.0 µs |
| o_proj | 2048 × 3584 × 3584 | 112 | 无 | True（1.0e-05） | 100.00% | 158.8 µs | 128.3 µs |
| gate_proj | 2048 × 18944 × 3584 | 592 | 无 | True（4.2e-05） | 100.00% | 487.0 µs | 470.1 µs |
| up_proj | 2048 × 18944 × 3584 | 592 | 无 | True（7.4e-06） | 100.00% | 458.8 µs | 469.5 µs |
| down_proj | 2048 × 3584 × 18944 | 112 | 无 | True（3.7e-05） | 99.96% | 745.3 µs | 449.1 µs |

把全部 7 个线性层的 forward 换成 v2 后，整层用时 3,463.0 µs，原来是 2,487.0 µs；99.95% 的输出逐位相同（最大差 7.8e-03）。v2 只在 `up_proj` 上更快。形状能解释一部分：`k_proj` 和 `v_proj` 只给 v2 16 个 workgroup，面对的却是 304 个计算单元；`down_proj` 的 `K = 18944`。这个比较不完全对等：v2 的时间只覆盖输出为 float32 的 `A·Bᵀ`，PyTorch 的时间覆盖整个 `Linear`，输出 bfloat16 并加上 bias。hipBLASLt 为每个投影按形状挑选 Kernel，例如 2,048 个 token 时 `k_proj` 用的是 `MT64x64x128`（[`out/layer2048.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/layer2048.log)）；[`out/blaslog3.log`](runs/2026-12-08_qwen2_5_decoder_layer/out/blaslog3.log) 记录了 3 个 token 时的调用。

### 结果 6：rocgdb 单步执行 v0 的 wave，第 5 号 lane 从 384 变成 768

12 月 8 日，用调试器 rocgdb（ROCm 7.2.4）对这台虚拟机的 GPU 做了三轮尝试（[`runs/2026-12-08_registers_with_rocgdb/`](runs/2026-12-08_registers_with_rocgdb/)）：

| 目标 | 断点 | 结果 | 证据 |
|---|---|---|---|
| `two_mfma`，我们自己用 `-g` 编译的 Kernel | 按名字 | 停住了一个 wave；第 5 号 lane 在第一条 MFMA 之后读到 96、192、288、384，第二条之后读到 192、384、576、768 | [`out_round2/gdb_probe.txt`](runs/2026-12-08_registers_with_rocgdb/out_round2/gdb_probe.txt) |
| `gemm_v0_0`，`example_32x32x32.py` 里的 FlyDSL v0，设置 `FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1` | 按名字，挂起到 Kernel 加载时 | 停在第一条指令；[`gdb_step.py`](runs/2026-12-08_registers_with_rocgdb/gdb_step.py) 单步执行了全部 43 条指令 | [`out_round3/gdb_step_v0.tsv`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_step_v0.tsv) |
| `nn.Linear` 用到的 hipBLASLt `…MT16x16x256…`（无调试信息） | 4 种方法：运行前按名字；从 CPU 线程按地址；从停住的 GPU wave 按地址；从停住的 GPU wave 按名字 | 一次也没停下；程序一直运行到结束 | [`out_round1/gdb_regs.txt`](runs/2026-12-08_registers_with_rocgdb/out_round1/gdb_regs.txt)、[`out_round3/gdb_regs.txt`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_regs.txt)、[`out_round3/gdb_diag.txt`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_diag.txt) |

在单步执行的 v0 wave 里，第 5 号 lane 的累加寄存器 `a3` 在第 17 条指令后是 384，第 22 条之后是 768，即沿 `K` 的两步 MFMA 各加 384。第 30 条指令 `global_store_dword v0, a3, s[6:7] offset:384`（`v0 = 20`）把它写到 `C` + 404 字节处：第 3 行 × 32 + 第 5 列 = 第 101 个元素，× 4 字节。写出的字是 `0x44400000`，也就是 float32 的 768.0。对没有停下的 hipBLASLt Kernel，硬件计数器给出一次调用的总数：`SQ_WAVES` = 16（4 个 workgroup × 4 个 wave），`SQ_INSTS_MFMA` = 20（[`out_round1/counters/`](runs/2026-12-08_registers_with_rocgdb/out_round1/counters/)）。按地址和按名字的断点为什么在 hipBLASLt 上停不下来，没有查明。

### 耗时与费用

| 运行（日期，北京时间） | 运行内容 | 虚拟机时间，从运行到已释放 | 按目录价计算的费用 |
|---|---|---|---|
| 12 月 7 日 14:49:06–15:04:29 | 结果 1、3 和 4 | 15.38 分钟 | 3.41 美元 |
| 12 月 7 日 22:52:55–23:02:14 | 结果 2，算子与 Kernel | 9.32 分钟 | 2.06 美元 |
| 12 月 8 日 08:27:27–08:40:21 | 结果 2，深入到 code object | 12.9 分钟 | 2.86 美元 |
| 12 月 8 日 09:30:05–10:24:23，三段计费 | 结果 6 | 39.95 分钟 | 8.85 美元 |
| 12 月 8 日 11:53:35–12:17:03 | 结果 5；包含一次 GPU 启动过程中的虚拟机重置，以及重装 `runc` 和 `containerd` | 23.47 分钟 | 5.20 美元 |
| 合计 | | 101.02 分钟 | 22.37 美元 |

费用等于虚拟机时间乘以每小时 13.287124 美元，这是 `Standard_ND96isr_MI300X_v5` 在 West US 自 2026 年 12 月 1 日起生效的 Linux Spot 目录价，2026 年 12 月 9 日从 Azure Retail Prices API 读取（按需价为每小时 62.853 美元）。它不是账单，不含磁盘和网络。时间来自编排日志和运行记录，连同秒数汇总在 [`runs/runs.json`](runs/runs.json)；每一行和合计都由秒数算出、只舍入一次，所以各行相加是 22.38 美元，而 6,061 秒的合计是 22.37 美元。

这些运行没有覆盖：上面列出之外的矩阵尺寸、FP8 或 MXFP4 Kernel、教程的 ATT trace、物理主机的固件，以及在不同开机上的重复运行。

## 操作步骤

先运行离线检查；其余每一步都需要一块带 ROCm 7.2 和 Docker 的 MI300X（gfx942）。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `python -m unittest discover -s tests -v`（在主目录下） | 数秒 |
| 2 | MI300X 虚拟机，主机上 | 启动 ROCm 7.2.4 容器 | `docker run -d --name gemm --device=/dev/kfd --device=/dev/dri …` | 12 月 8 日拉取镜像用了 98.7 s |
| 3 | 容器内 | 安装 PyTorch 和 FlyDSL，按固定提交拉取教程 | `bash /work/src/cenv.sh` | 12 月 8 日在新容器里用了 148.5 至 181.3 s |
| 4 | 容器内 | 运行示例、基准、形状扫描和落点探测 | `python3 example_32x32x32.py` … `python3 bench.py` | 32 的示例 7.6 s，每遍 `bench.py` 14.4 s |
| 5 | 容器内 | 把 PyTorch 的乘法一路跟到 code object | `python3 linear_768.py` | 每条命令 3.8 s |
| 6 | 容器内 | decoder 层以及换成 v2 | `python3 fetch_layer0.py` … `python3 layer_gemm_v2.py` | 12 月 8 日每条命令 8.4 至 22.6 s |
| 7 | 容器内 | 用 rocgdb 单步执行 v0 的 wave | `rocgdb … -x gdb_step.py --args python3 example_32x32x32.py` | 12 月 8 日 6.4 s |

**前置条件。**

- **第 1 步。** 只需 Python 3 标准库；已在 Windows 11 的 Python 3.13 上验证。
- **第 2 至 7 步。** 一台 Azure `Standard_ND96isr_MI300X_v5` 虚拟机（在 West US 以 Spot 测试）或其他 gfx942 GPU，镜像 `microsoft-dsvm:ubuntu-hpc:2404-rocm`（已验证版本 `24.04.2026092301`）或装有 ROCm 7.2 驱动的主机，Docker，并能访问 Docker Hub、`download.pytorch.org`、`pypi.org`、GitHub，第 6 步还要访问 Hugging Face。容器以 root 运行，带 `/dev/kfd`、`/dev/dri`、`--cap-add=SYS_PTRACE` 和 `seccomp=unconfined`；第 7 步的调试器需要 `SYS_PTRACE`。
- **等 GPU 就绪。** 虚拟机启动后，等主机上 `rocminfo | grep -c "Name: *gfx942"` 返回 8 再创建容器；[`run_vm.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/run_vm.sh) 在开始前就是这样等的。
- **费用。** West US 的 Spot 价每小时 13.287124 美元，按需价每小时 62.853 美元（目录价，2026 年 12 月 9 日）。用完请释放虚拟机。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
python -m unittest discover -s tests -v
```

这些测试不需要 GPU；它们检查本章的文件、贯穿例子的算术（`32 × 4 × 6 = 768`），以及“实现效果”列表里的每个数字都能在运行文件中找到。最后一行是 `OK`。

### 2. 启动容器

```bash
RUN=/mnt/gemm-e2e
sudo mkdir -p $RUN/src $RUN/env && sudo chown -R "$USER" $RUN
cp MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/2026-12-07_flydsl_gemm_v0_to_v2/* $RUN/src/
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
sudo docker run -d --name gemm --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity
```

`docker ps` 显示容器 `gemm` 为 `Up`。12 月 7 日的运行用的镜像摘要是 `sha256:92f309c51b52cef8762867848f1529dee821624f23cd5df38455e819538f762f`。

### 3. 安装环境

```bash
sudo docker exec gemm bash /work/src/cenv.sh
```

[`cenv.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/cenv.sh) 创建 `/work/venv`，从 `download.pytorch.org/whl/rocm7.2` 安装 `torch` 和 `flydsl==0.5.5`，把教程克隆到 `/work/repo` 并切到提交 `024cc58ce2729fb0530d5a4a048413ce21e80387`，用 `sha256sum -c` 核对 35 个教程文件，再把示例程序拷进 `/work/repo/kernels/gemm`。最后一行是 `CENV_OK`。12 月 7 日安装的版本见 [`pip_freeze.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/pip_freeze.txt)（`torch==2.14.1+rocm7.2`、`flydsl==0.5.5`、`numpy==2.5.5`）。

### 4. 运行示例、基准、形状扫描和落点探测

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

`example_32x32x32.py` 打印结果 1 的三行。`bench.py` 每个用例打印一行，与 [`out/bench_run1.txt`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/bench_run1.txt) 相同；`shape_scan.py` 打印 [`out/shape_scan.log`](runs/2026-12-07_flydsl_gemm_v0_to_v2/out/shape_scan.log) 里的 CSV。探测程序的参数依次是 grid x、grid y、每个 workgroup 的线程数、LDS 字节数和空转微秒数；`python3 /work/src/probe_analyze.py <放 CSV 文件的目录>` 打印结果 4 的轮数和 XCD。在第一条命令前加上 `FLYDSL_DUMP_IR=1 FLYDSL_DUMP_DIR=/work/dumps FLYDSL_DEBUG_DUMP_ASM=1`，FlyDSL 会写出结果 1 的 18 个文件。12 月 7 日的其他命令（计数器、持续负载、`amd-smi` 采样）在 [`run_vm.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/run_vm.sh)、[`phase2.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/phase2.sh) 和 [`phase3.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/phase3.sh) 里。

### 5. 把 PyTorch 的乘法一路跟到 code object

把 [`runs/2026-12-08_pytorch_linear_down_to_isa/`](runs/2026-12-08_pytorch_linear_down_to_isa/) 里的文件拷到 `/work/src`（第 2 步的目录），然后在容器内：

```bash
cd /work/src
python3 linear_768.py
python3 linear_768_trace.py
HIPBLASLT_LOG_LEVEL=5 python3 linear_768.py
python3 linear_768.py 8192 9728 8192
```

第一条命令打印 `C[3,5] = 768.0  应为 768`，最后一条打印 `C[3,5] = 196608.0  应为 196608`；`linear_768_trace.py` 打印结果 2 的算子树和 Kernel。该目录的 [`run_vm.sh`](runs/2026-12-08_pytorch_linear_down_to_isa/run_vm.sh) 运行 12 月 8 日的其余步骤：`strace`、[`codeobj.py`](runs/2026-12-08_pytorch_linear_down_to_isa/codeobj.py)（解包 code object 并反汇编 Kernel）、[`gdb_bt.sh`](runs/2026-12-08_pytorch_linear_down_to_isa/gdb_bt.sh) 和 rocprofv3。

### 6. 运行 decoder 层和 v2 替换

把 [`runs/2026-12-08_qwen2_5_decoder_layer/`](runs/2026-12-08_qwen2_5_decoder_layer/) 里的文件拷到 `/work/repo/kernels/gemm`，并把 `transformers==4.51.0` 和 `safetensors` 装进 `/work/venv`（[`cenv_dec.sh`](runs/2026-12-08_qwen2_5_decoder_layer/cenv_dec.sh) 两件事都做），然后：

```bash
cd /work/repo/kernels/gemm
python3 fetch_layer0.py
python3 decoder_layer.py
python3 decoder_layer.py 2048
python3 layer_gemm_v2.py
```

`fetch_layer0.py` 以 `saved 15 tensors to layer0.safetensors` 结束；`decoder_layer.py`（不带参数时是 3 个 token）每个算子打印一行，并打印结果 5 的分类合计；`layer_gemm_v2.py` 打印投影表和两个整层时间。原样运行过的命令行在 [`run_vm.sh`](runs/2026-12-08_qwen2_5_decoder_layer/run_vm.sh) 里。

### 7. 用 rocgdb 单步执行 v0 的 wave

把 [`runs/2026-12-08_registers_with_rocgdb/`](runs/2026-12-08_registers_with_rocgdb/) 里的文件放到 `/work/src`，在容器内的 `/work/repo/kernels/gemm` 下：

```bash
FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1 ROCR_VISIBLE_DEVICES=0 OUT=/work/out_gdb TAG=v0 ENTRY=pending \
  KERNEL=gemm_v0_0 FULL=1 rocgdb -q -nx -batch -x /work/src/gdb_step.py \
  --args /work/venv/bin/python3 example_32x32x32.py
```

`gdb_step.py` 写出 `gdb_step_v0.tsv`，每条指令一行，并记下第 5 号 lane 在该指令后的值，与 [`out_round3/gdb_step_v0.tsv`](runs/2026-12-08_registers_with_rocgdb/out_round3/gdb_step_v0.tsv) 相同。[`fix4.sh`](runs/2026-12-08_registers_with_rocgdb/fix4.sh) 保存了当时运行的这条命令，以及对 hipBLASLt 的尝试。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `gfx942 agents visible in the container: <n>` 且 `n` 小于 8，`cenv.sh` 以退出码 8 结束 | 容器是在 GPU 全部就绪之前创建的；等主机上的 `rocminfo` 列出 8 个 gfx942 agent，再删除并重建容器 |
| `import flydsl` 报 `ModuleNotFoundError: No module named 'numpy'` | 把 `numpy` 装进 `/work/venv`；`cenv.sh` 会和 `flydsl==0.5.5` 一起安装它 |
| `rocprofv3` 以 `api registration failed with error code 16` 退出 | torch wheel 自带 HIP 运行时；[`prof_venv.sh`](runs/2026-12-07_flydsl_gemm_v0_to_v2/prof_venv.sh) 会复制一份改用容器 ROCm 库的 venv，计数器和 trace 步骤就是这样做的 |
| 虚拟机意外重启后 `docker run` 卡住，`runc --version` 崩溃 | 重装 Docker 运行时包（`apt-get install --reinstall -y moby-runc moby-containerd`），再重启 `containerd` 和 `docker`；12 月 8 日出现过一次 |
| `cenv.sh` 里出现 `sha256 check rc=1` | `/work/repo` 下的教程不在提交 `024cc58c`；删除 `/work/repo` 后重新运行 `cenv.sh` |
| rocgdb 以 `GDB_REGS=FAIL no GPU stop` 结束 | 对 hipBLASLt Kernel 来说是预期现象（结果 6）；只有带调试信息的 Kernel 才会停下（`-g`，FlyDSL 则用 `FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1`） |
