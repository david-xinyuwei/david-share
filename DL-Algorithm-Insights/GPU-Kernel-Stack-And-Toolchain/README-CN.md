# GPU Kernel 技术栈与工具链：从 PyTorch 算子到 MLIR 降级、H100 与 MI300X Kernel 实测、3D 渲染渊源与 Groq LPU

[![主题](https://img.shields.io/badge/%E4%B8%BB%E9%A2%98-GPU%20Kernel%20%E6%8A%80%E6%9C%AF%E6%A0%88%20%C2%B7%20MLIR%20%C2%B7%20LPU-0078D4)](#目的)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-CUDA%20%C2%B7%20ROCm%20%C2%B7%20Triton%20%C2%B7%20FlyDSL%20%C2%B7%20AITER-0078D4)](#实现效果)
[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-Azure%20H100%20NVL%20%C2%B7%20MI300X-0078D4)](#结果-5azure-h100-上的一行-pytorch哪个开关去掉哪项开销)
[![工作时间](https://img.shields.io/badge/%E5%B7%A5%E4%BD%9C%E6%97%B6%E9%97%B4-2026--04%20%E8%87%B3%202026--12-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-40%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

推理工程师常常把 GPU 平台、算子库、Kernel 领域专用语言（DSL）、编译器中间表示（IR）和专用推理硬件混在同一层讨论。这些边界一旦混淆，排障定位、内存布局核对和硬件选型就容易误判。本主题目录整合了五篇原稿合并而成的 GPU Kernel 工具链全文、2026 年 12 月 7 日并入的三个独立章节目录（[`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/)、[`GPU-3D-Rendering-and-Reconstruction/`](GPU-3D-Rendering-and-Reconstruction/)、[`NVIDIA-Groq-LPU-Architecture/`](NVIDIA-Groq-LPU-Architecture/)），以及 2026 年 12 月 9 日新增的两个实测章节（[`H100-PyTorch-Operator-to-Kernel/`](H100-PyTorch-Operator-to-Kernel/)、[`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/)），2026 年 12 月 16 日新增的第三个实测章节（[`MI300X-GEMM-Kernel-Selection-by-Shape/`](MI300X-GEMM-Kernel-Selection-by-Shape/)），以及 2026 年 12 月 17 日新增的第四个实测章节（[`MI300X-Max-Achievable-FLOPS/`](MI300X-Max-Achievable-FLOPS/)），用来回答八个问题：

1. 一行 PyTorch（`torch.matmul`）如何穿过运行时调用链到达 GPU？Triton、Gluon、FlyDSL、Composable Kernel（CK）、AITER 与 HIP/CUDA C++ 各自站在哪一层？
2. Python 写的 GPU Kernel 如何从 Tile 与 Layout 描述出发，经 MLIR 各层 Dialect 降级到 NVIDIA NVVM 与 AMD ROCDL 机器码？
3. GPU 硬件架构如何从 3D 图形渲染演进到 AI 推理？从零实现的光栅化、光线追踪和 Blender 对比在 Azure A10 虚拟机上测出了哪些数字？
4. NVIDIA Groq 3 LPU 的 Tensor Streaming Processor（TSP）架构与 GPU 有何差异？LPX 机架如何与 Vera Rubin NVL72 联合完成解码？
5. 在 Azure H100 上，一行 PyTorch 会变成多少个算子、多少个 Kernel、多少次启动？CUDA Graph、torch.compile 和手写 Kernel 分别去掉哪一项开销？
6. 在 Azure MI300X 上，FlyDSL 教程的 GEMM Kernel 能追到 PyTorch 所选 hipBLASLt Kernel 的什么程度？workgroup 落在哪些计算单元上？放进真实的 decoder 层、深入到单个 GPU wave 时又会看到什么？
7. 在 Azure MI300X 上，AMD 算子库 aiter 给一次块缩放 FP8 矩阵乘跑的是哪个 kernel？它的调优器能追回多少？这份收益放进 SGLang 跑的整模型里还在不在？
8. 在 Azure MI300X 上，一次大矩阵乘为什么只跑到数据手册峰值的一半左右？主频、750 W 功耗上限和输入数据各解释了多少差距？

八个问题的答案在[实现效果](#实现效果)。五篇原稿合并的完整技术稿（全部 6 张总览图、43 张原稿细节图、表格与合并哈希账本）保存在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；三个并入章节的原文件保持不动，分别位于 [`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/)、[`GPU-3D-Rendering-and-Reconstruction/`](GPU-3D-Rendering-and-Reconstruction/) 和 [`NVIDIA-Groq-LPU-Architecture/`](NVIDIA-Groq-LPU-Architecture/)；四个实测章节把每次运行的脚本和原始输出都保存在 `runs/` 下。要运行离线检查、复现渲染脚本或重复 H100 与 MI300X 的运行，按[操作步骤](#操作步骤)和 [`docs/TESTING_CN.md`](docs/TESTING_CN.md) 执行。

<img src="images/m01_fig1_two_chains.png" width="900" alt="GPU 软件栈中的两条独立链路。左侧运行时调用链（每次请求）：PyTorch 或推理引擎到算子接口、后端分发、已编译 Kernel 二进制，再到 GPU 驱动与硬件。右侧 Kernel 构建链（编译或构建期）：编程模型（Triton、Gluon、FlyDSL、CuTe DSL、CK、HIP/CUDA C++）到 Layout 与 Tiling、编译器与 Lowering（MLIR、LLVM、nvcc、hipcc），生成可执行产物（PTX、CUBIN、HSACO）供运行时调用。">

图里画的是：运行时在每次请求里选择并调用已编译好的 Kernel，而 Triton、Gluon、FlyDSL、CuTe DSL 和 CK 位于另一条构建链，在运行之前把 Kernel 产成二进制。这是作者的原创解释图。

开始之前要知道五点：各部分原始工作跨越 2026 年 4 月至 12 月（`NVIDIA-Groq-LPU-Architecture` 更新于 2026 年 4 月 10 日、首次提交于 2026 年 6 月 15 日，`GPU-3D-Rendering-and-Reconstruction` 首次提交于 2026 年 6 月 15 日，五篇合并稿与 `Tile-Layout-MLIR-Lowering` 首次提交于 2026 年 8 月 28 日且对照 FlyDSL `0.3.2` 官方文档），三个章节目录于 2026 年 12 月 7 日并入此处且原文件未改；[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 与 [`Tile-Layout-MLIR-Lowering/`](Tile-Layout-MLIR-Lowering/) 基于公开源码与官方文档拆解机制，不新增端到端 GPU 基准测试，且 `Tile-Layout-MLIR-Lowering/` 完整正文仅提供中文（[`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md)）；`GPU-3D-Rendering-and-Reconstruction/data/` 中的原始 JSON/CSV 采用 Git LFS 存储，且 E4/E5 脚本硬编码了 `/root/rendering-experiments/` 输出目录；两个实测章节分别在一台 Azure `Standard_NC40ads_H100_v5` 虚拟机（2026 年 12 月 2 日至 4 日）和一台 `Standard_ND96isr_MI300X_v5` Spot 虚拟机（2026 年 12 月 7 日和 8 日）上运行，运行文件保持原样，只替换了主机名、缩短了 CuTe DSL 导出文件的文件名、把一处本地路径截成文件名（各章节列出了这些改动），两种 GPU 之间不做任何对比；第三、第四个实测章节分别于 2026 年 12 月 14 日和 17 日在同规格的 MI300X 虚拟机上运行，运行文件的改动在各自章节里列出；`NVIDIA-Groq-LPU-Architecture/` 整理自 GTC 2026 与 Groq 公开资料，片上 KV Cache 管理机制未公开，Groq 3 LPU 是否配备 HBM4 仍未确认。

## 实现效果

按工作的先后顺序，八个结果：

1. [两条独立链路、八层 GPU 软件栈与显式布局寻址](#结果-1两条独立链路八层-gpu-软件栈与显式布局寻址)：运行时调用与 Kernel 构建分属两条链，覆盖 8 层 NVIDIA/AMD 软件栈与 6 条 Kernel 实现路径；`Index = dot(Coord, Stride)` 把 `2 × 4` 矩阵的 `(1, 2)` 在 `Stride=(4, 1)` 下映射到偏移 6、在 `Stride=(1, 2)` 下映射到偏移 5，共享内存 32 个 bank 的最差冲突会让访问慢 32 倍，Global 到 LDS 的向量化拷贝每次搬运 128 位，SGLang 快照 `878fff156` 按 `x = 16 / dtype_size` 定义 `vectorized_5d`，FlyDSL `0.3.0` 相比 `0.2.x` 引入了破坏性 API 移除。
2. [Python Tile 与 Layout 经 MLIR 降级到 NVVM 与 ROCDL](#结果-2python-tile-与-layout-经-mlir-降级到-nvvm-与-rocdl)：按 2026 年 8 月 28 日公开的 MLIR、CuTe DSL/NVVM 与 FlyDSL `0.3.2` 文档，4 类独立决策（Tile、Layout、Movement、Schedule，用 `128 × 128` CTA/Workgroup tile、`64 × 64` Warp/Wave tile 与 K 维步进 32 示意，共 14 张图和 16 项公开资料）经 AST Rewrite 加 Tracing 混合前端、MLIR 多层 Dialect、`nvvm` 或 `rocdl` 目标 Dialect 与 LLVM IR，最终降级到 SASS 或 AMDGPU `gfx` 指令。
3. [Azure A10 上从 3D 渲染到 AI 推理的 GPU 架构实测](#结果-3azure-a10-上从-3d-渲染到-ai-推理的-gpu-架构实测)：在 Azure `Standard_NV6ads_A10_v5`（A10-24Q vGPU，Blender `3.0.1`）上，E1 软件光栅化（`640 × 480`，12 个顶点、14 个三角形）总耗时 1346.81 ms，其中光栅化本身占 1296.47 ms（96.3%）；E2 光线追踪在 `320 × 240` 下耗时 4.68 s（76,800 条主光线，每像素 60.9 µs），在 `640 × 480` 同场景下耗时 169 s（比 1.3 s 的 E1 慢 130x）；E3 像素对比测得 MSE 3577.58、SSIM -0.07、大差异像素占 38.2%；E4 中 Blender EEVEE 用时 2.37 s（32 samples），Cycles 回退 CPU 用时 7.24 s（64 samples）.
4. [NVIDIA Groq 3 LPU 的 TSP 架构与 Vera Rubin NVL72 集成](#结果-4nvidia-groq-3-lpu-的-tsp-架构与-vera-rubin-nvl72-集成)：GTC 2026 公开规格显示单颗芯片含 500 MB 片上 SRAM、150 TB/s 带宽、1.2 PFLOPS（FP8）、98B 晶体管、共享 ICU 面积低于 3% 及 100 位 TruePoint 累加；LPX 机架集成 256 颗 LPU、128 GB SRAM、315 PFLOPS、40 PB/s 显存带宽与 640 TB/s 机架内互联；NVIDIA 公布的 Vera Rubin NVL72 加 LPX 联合解码在 400K 上下文万亿参数模型上相比单独 Blackwell 吞吐达 35×、1000+ TPS/User、每百万 token 成本 $3。
5. [Azure H100 上的一行 PyTorch：哪个开关去掉哪项开销](#结果-5azure-h100-上的一行-pytorch哪个开关去掉哪项开销)：在 H100 NVL 上跑 `y = x * w + 2`，CUDA Graph 把 4 个数的一次调用从 11.07 µs 降到 3.56 µs，torch.compile 把两个 Kernel 融合成一个 Triton Kernel，把 67,108,864 个数的一次调用从 387.04 µs 降到 233.14 µs；用 CuTe DSL 写、每个线程处理 4 个数的 Kernel 达到 3,636.2 GB/s，是标称 3,900 GB/s 的 93%。
6. [Azure MI300X 上的一次矩阵乘：教程 Kernel、hipBLASLt、decoder 层与寄存器](#结果-6azure-mi300x-上的一次矩阵乘教程-kernelhipblasltdecoder-层与寄存器)：在 8192 × 9728 × 8192 下，FlyDSL 教程的 v2 达到 659.5 TFLOPS，PyTorch 所选的 hipBLASLt Kernel 为 631.2；323 个 workgroup 用时 910.1 µs，304 个只要 537.2 µs；把 Qwen2.5-7B 一层的投影换成 v2 后，该层从 2,487.0 µs 变慢到 3,463.0 µs；rocgdb 显示一个 wave 的第 5 号 lane 由两步各 384 的 MFMA 累加出 768。
7. [Azure MI300X 上一次 FP8 矩阵乘，aiter 跑的是哪个 kernel](#结果-7azure-mi300x-上一次-fp8-矩阵乘aiter-跑的是哪个-kernel)：没有调好的表时，每个形状都用同一个默认 CK kernel；aiter 的调优器每个形状试 135 个 kernel，用它调好的表，`N = 4,096`、`K = 2,048` 的矩阵乘快 1.21 到 1.61 倍；在 SGLang 跑的 Qwen3-1.7B-FP8 里，改一行类型之后，这张表让 decode 每个 token 从 3.055 降到 1.953 ms，让 1,024 个 token 的 prefill 从 31.57 增加到 36.06 ms。
8. [Azure MI300X 跑大矩阵乘为什么只到数据手册峰值的一半左右](#结果-8azure-mi300x-跑大矩阵乘为什么只到数据手册峰值的一半左右)：AMD 的 MAF 命令 BF16 跑到 697.0 TFLOPS，是数据手册峰值 1,307.4 TFLOPS 的 53.3%；满载时功耗贴着 750 W 上限，主频是 1,189 MHz 而不是 2,100，按这个主频算矩阵乘已用到 94.2%；同一个矩阵乘换成全零输入，在同样 750 W 下跑到 1,672 MHz、988.3 TFLOPS。

数据来源：结果 1 来自 2026 年 8 月 28 日首次提交的五篇合并技术稿 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（对照 SGLang 提交 `878fff156`、`ROCm/aiter`、`ROCm/FlyDSL`、`ROCm/mori` 与 NVIDIA CUTLASS 官方文档）。结果 2 来自 2026 年 8 月 28 日首次提交的 [`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md)（英文导览页见 [`Tile-Layout-MLIR-Lowering/README.md`](Tile-Layout-MLIR-Lowering/README.md)）。结果 3 来自 [`GPU-3D-Rendering-and-Reconstruction/README-CN.md`](GPU-3D-Rendering-and-Reconstruction/README-CN.md)（首次跟踪提交为 2026 年 6 月 15 日，正文未记具体测试日期）及脚本 [`e1_software_rasterizer.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e1_software_rasterizer.py)、[`e2_ray_tracer.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e2_ray_tracer.py)、[`e3_compare_results.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e3_compare_results.py)、[`e4_blender_benchmark.py`](GPU-3D-Rendering-and-Reconstruction/scripts/e4_blender_benchmark.py) 和 [`e5_gpu_core_monitor.sh`](GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh)。结果 4 来自 [`NVIDIA-Groq-LPU-Architecture/README-CN.md`](NVIDIA-Groq-LPU-Architecture/README-CN.md)（更新于 2026 年 4 月 10 日，首次提交于 2026 年 6 月 15 日）。结果 5 来自 2026 年 12 月 2 日至 4 日在一台 Azure `Standard_NC40ads_H100_v5` 虚拟机上的六次运行，写在 [`H100-PyTorch-Operator-to-Kernel/README-CN.md`](H100-PyTorch-Operator-to-Kernel/README-CN.md) 中，脚本与原始输出在 [`H100-PyTorch-Operator-to-Kernel/runs/`](H100-PyTorch-Operator-to-Kernel/runs/)。结果 6 来自 2026 年 12 月 7 日和 8 日在一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机上的五次运行，写在 [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md) 中，脚本与原始输出在 [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/)；其中的 GEMM Kernel 与 `bench.py` 属于公开教程 `tingqli/gfx942-flydsl-tutorials`（MIT 许可证，提交 `024cc58c`）。结果 7 来自 2026 年 12 月 14 日的两次运行，见 [`MI300X-GEMM-Kernel-Selection-by-Shape/`](MI300X-GEMM-Kernel-Selection-by-Shape/README-CN.md)，其中引用的数字由 `runs/make_summary.py` 从运行文件汇总。结果 8 来自 2026 年 12 月 17 日的一次运行，见 [`MI300X-Max-Achievable-FLOPS/`](MI300X-Max-Achievable-FLOPS/README-CN.md)，引用的数字同样由该章节自己的 `runs/make_summary.py` 从运行文件汇总。离线验证细节见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

本目录 2026 年 12 月 20 日新增 [`H100-AI-Written-KDA-Decode-Kernel/`](H100-AI-Written-KDA-Decode-Kernel/README-CN.md)：在 Azure H100 NVL 上让 GPT-6.3 Astra 为 Kimi K3 的 KDA 解码一步写并调优 Triton kernel，10 版全部通过评测；最佳版在同一次重测里是 33.89 µs，flash-linear-attention（fla）是 35.70 µs，前者是后者的 1.053 倍速度，带宽达到 3.9 TB/s 标称值的 76.9%。

### 结果 1：两条独立链路、八层 GPU 软件栈与显式布局寻址

<img src="images/m01_fig2_stack_map.png" width="900" alt="NVIDIA 与 AMD 七层 GPU 软件栈对照图，从上到下依次是：模型与应用（Model / App），NVIDIA 侧 PyTorch、Transformers、SGLang，AMD 侧为同一上层生态；推理引擎（Inference Engine），TensorRT-LLM、vLLM、SGLang 对应 vLLM、SGLang；算子库（Operator Library），cuBLAS、cuDNN、FlashInfer 对应 rocBLAS、MIOpen、AITER；模板工具库（Template Toolkit），CUTLASS、CuTe C++ 对应 Composable Kernel；Python DSL，Triton、CuTe DSL 对应 Triton、FlyDSL；原生平台（Native Platform），CUDA C++、CUDA Runtime 对应 HIP C++、ROCm Runtime；机器指令集（Machine ISA），SASS 对应 AMDGPU ISA。">

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中的七层 NVIDIA/AMD 软件栈对照（总览图 2；同页原稿 #11 给出完整的八层全景图）。只有同层对象才适合横向比较：`cuBLAS`（1979 年 BLAS 标准）与 `cuDNN`（2014 年）服务不同算子域、相差约 40 年；`cuBLAS` 与 `CUTLASS` 是成品二进制库与 C++ 模板组件库的关系（`CUTLASS` 对应 AMD `CK`）；`AITER` 面向大模型算子，没有单一对应的 NVIDIA 库。

| `docs/EXPLANATION_CN.md` 中的原稿 | 拆清的核心机制 | 关键数字与公开源码事实 | 范围与边界 |
|---|---|---|---|
| 原稿 #2（Triton、Gluon、AITER、FA3） | 一个 `--attention-backend aiter` 背后隐含框架开关、算子库、Prefill/Decode 分流与具体 Kernel 四层 | SGLang `878fff156` 的 `vectorized_5d`（`x = 16 / dtype_size`）同时供 CK `FmhaBatchPrefill` 与 Gluon `pa_decode_gluon` 直接消费；`SGLANG_AITER_PA_DECODE_IMPL=flydsl` 仅切换符合条件的 full-attention 层，SWA/sink 层仍留在 Gluon | 限定在 SGLang 提交 `878fff156`；MI300X 从 AITER 切回 Triton 是运维排障案例而非通用基准；OpenAI Triton 与 NVIDIA Triton Inference Server 无关 |
| 原稿 #8（FlyDSL、CK、HIP C++、CuTe DSL） | ROCm/CUDA 属于平台轴；布局控制从手写下标（HIP C++）、C++ 模板（CK）演进到 IR 一等类型（`!fly.layout`） | `2 × 4` 矩阵的 `(1, 2)` 在 `Stride=(4, 1)` 下映射到偏移 6、在 `Stride=(1, 2)` 下映射到偏移 5；Global 到 LDS 的向量化拷贝为 128 位；缓存位于 `~/.flydsl/cache/`（`FLYDSL_RUNTIME_ENABLE_CACHE=0`）；FlyDSL `0.3.0` 相比 `0.2.x` 引入了破坏性 API 移除。 | FlyDSL 属实验性项目、不在官方 ROCm 发行版内；CuTe DSL（`@cute.kernel`）与 FlyDSL（`@flyc.kernel`）位置对应但 API 不兼容 |
| 原稿 #9（算子、Kernel 与两条链） | 算子定义算什么，Kernel 是编译后的 GPU 代码，算子库保存并按表选择 Kernel | “Attention”一词跨越 6 层语义（从建模思想到编译后的 Kernel）；FlashAttention 把 5 步融合进一个 Kernel | 不做语言级速度排名；FlyDSL 最终仍走 ROCm 加载执行 |
| 原稿 #10（数据搬运与 Bank 冲突） | Python DSL 与 HIP/CUDA C++ 在 LLVM IR 汇合并产出同类机器码（`gfx942` / SASS），瓶颈在数据送达 | 共享内存 / LDS 分为 32 个 bank，最差 bank 冲突将访问串行成 32 轮、慢 32 倍；`v_mfma` 要求寄存器 fragment 排布匹配硬件约定 | `gfx942` 属于 MI300X 硬件而非 ROCm；语言改变的是调优迭代速度，不是硬件上限 |
| 原稿 #11（八层全景图） | 八层 NVIDIA/AMD 软件栈对照与症状到层级的排障映射 | 共 8 层；BLAS（1979）与 cuDNN（2014）；算子库分 3 个领域；NCCL 对应 RCCL | 仅作诊断框架；性能分析应先看全局时间线（Nsight Systems）再查单 Kernel（Nsight Compute） |

### 结果 2：Python Tile 与 Layout 经 MLIR 降级到 NVVM 与 ROCDL

<img src="Tile-Layout-MLIR-Lowering/images/15_fig1_full_chain.png" width="900" alt="从 Python GPU Kernel（CuTe DSL 或 FlyDSL）出发的五阶段编译链：经 Tile 与 Layout、MLIR 多层 Dialect（项目 Dialect 加 gpu、arith、scf、memref、vector）、目标 Dialect 与 LLVM IR（NVIDIA 的 nvvm 加 llvm；AMD 的 rocdl 加 llvm），最终到达目标后端与机器码（NVPTX 到 PTX 与 CUBIN/SASS；AMDGPU 到 HSACO 与 gfx 指令）。">

[`Tile-Layout-MLIR-Lowering/README-CN.md`](Tile-Layout-MLIR-Lowering/README-CN.md) 中的完整降级路径（14 张配图、16 项公开官方参考，基于 2026 年 8 月 28 日可见的 MLIR、NVIDIA CuTe DSL/NVVM 与 AMD FlyDSL `0.3.2` 官方文档）。

| 编译阶段（`Tile-Layout-MLIR-Lowering/`） | 核心对象与机制 | 关键数字与边界 | 哪些事情不自动 |
|---|---|---|---|
| 四类 Kernel 决策（Tile、Layout、Movement、Schedule） | Tiling 决定分块范围（`BLOCK_M/N/K`）；Layout 表达坐标到地址、线程所有权与 GMEM/SMEM-LDS/寄存器搬运；Schedule 安排流水与 barrier | 示意 GEMM 分块为 `128 × 128` CTA/Workgroup、`64 × 64` Warp/Wave、K 步进 32；`2 × 4` 矩阵 `(1, 2)` 映射为 6 与 5 | Tile 尺寸、swizzle、流水级数与占用率权衡仍须设计或 autotune；`128 × 128 × 32` 仅为示意尺寸 |
| 混合 Python 前端（AST Rewrite + Tracing） | AST 保留 `for`/`while`/`if` 结构，Tracing 在代理值上记录 IR；Meta-stage 在 Host CPU 运行，Object-stage 在 GPU 运行 | 区分 `@jit`（Host 启动器、特化、缓存）与 `@kernel`（Device 代码）；普通 Python `print()` 只观察 Meta-stage | Cache Key 漏掉源码、`Constexpr` 或编译器版本会导致陈旧复用；Cache Hit 不证明最优 |
| MLIR 多层 Dialect 与 Bufferization | 同一 MLIR Module 同时容纳项目 Dialect（`!fly.layout`）与 `gpu`、`arith`、`scf`、`memref`、`vector`；Bufferization 将值语义 Tensor 改写为可写 MemRef | Address Space（`global`、`workgroup`、`private`、`constant`）是语义标签，不等于物理寄存器分配完成；Copy/MMA Atom 组合成 `TiledCopy` 与 `TiledMMA` | Partial Conversion 可能保留未消解的高层操作；跑完单个 Pass 不等于完成全量降级 |
| 目标 Dialect、LLVM IR 翻译与后端 | MLIR 的 `llvm` Dialect 仍属于 MLIR；Translation 机械地将 `nvvm`/`rocdl` 加 `llvm` Dialect 转为 LLVM IR，再由后端生成二进制 | NVIDIA：`nvvm` -> LLVM IR -> NVPTX -> PTX -> CUBIN/SASS；AMD：`rocdl` -> LLVM IR -> AMDGPU -> HSACO -> `gfx` 指令 | `nvvm` 与 `rocdl` 职责平行但 API 不兼容；源码、IR、反汇编、运行时日志与 Benchmark 是 5 个独立证据面 |

### 结果 3：Azure A10 上从 3D 渲染到 AI 推理的 GPU 架构实测

<img src="GPU-3D-Rendering-and-Reconstruction/images/e3_comparison.png" width="900" alt="同一彩色立方体与灰色地面在 640 乘 480 分辨率下的三图并排对比。左图：E1 软件光栅化结果，平面着色且无阴影。中图：E2 软件光线追踪结果，带有投射阴影与双光源照明。右图：像素差异热力图，深蓝背景几乎一致，地面阴影与立方体受光面呈现明显黄红色差异。">

[`GPU-3D-Rendering-and-Reconstruction/README-CN.md`](GPU-3D-Rendering-and-Reconstruction/README-CN.md) 记录的 Azure Canada Central `Standard_NV6ads_A10_v5`（NVIDIA A10-24Q vGPU，Compute `8.6`，驱动 `550.144.06`，Ubuntu `22.04.5 LTS`，Blender `3.0.1`，Python `3.10.12`；正文未记测试日期，首次跟踪提交为 2026 年 6 月 15 日）像素级对比（`E3`）与全组实测数据：

| 实验（`GPU-3D-Rendering-and-Reconstruction/`） | 场景与参数 | 实测耗时 | 关键指标或发现 | 范围与局限 |
|---|---|---|---|---|
| E1 软件光栅化器（`e1_software_rasterizer.py`） | `640 × 480`，12 个顶点、14 个三角形（立方体加地面），5 步 `4 × 4` 矩阵变换加 Edge Function 与 Z-Buffer | 总耗时 1346.81 ms（E3 表中约 1.3 s） | 光栅化本身占 1296.47 ms（96.3%）；模型变换 37.61 ms（2.8%）、投影 12.55 ms（0.9%）、摄像机 0.16 ms、视口 0.03 ms | 纯 Python CPU 实现；直接解释了 GPU 为何将光栅化固化为专用硬件单元 |
| E2 光线追踪器 — 展示场景（`e2_ray_tracer.py`） | `320 × 240`，4 个球体加地面，最大反射深度 3，双光源 | 4.68 s | 76,800 条主光线，每像素 60.9 µs；呈现出 E1 不具备的镜面反射与真实阴影 | 纯 Python CPU 实现 |
| E2 光线追踪器 — 同场景对比（`e2_ray_tracer.py --scene match_e1`） | `640 × 480`，与 E1 相同的立方体加地面，`max-depth 0` | 169 s | 相同几何下比 E1（1.3 s）慢 130x | 说明光线追踪的算力代价及 RT Core 硬件加速 BVH 遍历的必要性 |
| E3 像素级对比（`e3_compare_results.py`） | E1 对比 E2 `match_e1`（`640 × 480`） | 未记录 | MSE 3577.58、SSIM -0.07；0.1% 完全相同，60.1% 中等差异，38.2% 大差异（集中在阴影区） | 轻量检出下 `data/e3_results.json`（729 B）为 Git LFS 指针 |
| E4 Blender EEVEE 对比 Cycles（`e4_blender_benchmark.py`） | 5 物体加 2 面光源，Blender `3.0.1`，正文记录 640 宽度测试 | EEVEE 2.37 s（32 samples）对比 Cycles 7.24 s（64 samples） | A10-24Q vGPU 在 `nvidia-smi` 中利用率显示 0%，Cycles 无法识别为 CUDA 设备而回退 CPU；无头模式缺少 `Filmic` 色彩变换 | 脚本内默认常量（`1920 × 1080`、256/64 samples、`/root/rendering-experiments/`）与正文所记 640 宽度测试不同 |

[`GPU-3D-Rendering-and-Reconstruction/README-CN.md`](GPU-3D-Rendering-and-Reconstruction/README-CN.md) 第 7 章还将 GPU 五步演进闭环（1995 固定管线 -> 2001 可编程 Shader -> 2006 统一架构 CUDA Core -> 2018 RT Core + Tensor Core -> 2026 神经渲染 / DLSS 5）与 6 项 AI 推理技术以跨项目实测建立对应：分块渲染 <-> FlashAttention（A100 上 32K 长度 FlashInfer 快 9–15%）、Z-Buffer <-> PagedAttention（GQA/MLA/Hybrid 的 KV 差异超 10x）、Mipmap/LOD <-> 推测解码（EAGLE3 2.67x，原文已注明该实测未在本仓库发布）、Z-fighting <-> BF16 精度累积（`fuse_lora` SSIM 1.0 对比 `set_adapters` 0.88–0.91，差异 2–18%）、帧缓冲 <-> KV Cache（Qwen3.5-122B FP8 KV 省约 50% 显存）、蒙特卡洛去噪 <-> Diffusion 蒸馏（40 步压缩至 8 步，提速 5x）。

### 结果 4：NVIDIA Groq 3 LPU 的 TSP 架构与 Vera Rubin NVL72 集成

[`NVIDIA-Groq-LPU-Architecture/README-CN.md`](NVIDIA-Groq-LPU-Architecture/README-CN.md) 截至 2026 年 4 月 10 日整理的公开规格（来源为 GTC 2026 材料、NVIDIA 新闻稿、Groq 官方博客与 2020 年 ISCA TSP 论文，无本地 LPU 硬件实测）：

| 系统层级（`NVIDIA-Groq-LPU-Architecture/`） | 架构机制 | 公开规格 | 已知边界或未公开项 |
|---|---|---|---|
| 第一代 TSP（2020 ISCA） | 按功能切分（ICU、MEM、VXM、MXM、SXM）；编译期静态调度移除 Cache、仲裁器、重排缓冲与动态调度器 | 220 MB SRAM、80 TB/s SRAM 带宽（Groq 2025）、900 MHz、14nm、320 条并行通道（20 tiles × 16 lanes）、64 条逻辑流（东 32 加西 32） | 2025 年 NVIDIA 约 $20B 收购前的学术基线 |
| Groq 3 LPU（单芯片，GTC 2026） | 片上 SRAM 直接作为主权重存储；TruePoint 数值格式采用 100 位中间累加、Attention logits 保持 FP32 | 500 MB SRAM、150 TB/s 带宽（约 GPU 22 TB/s HBM 的 7×）、1.2 PFLOPS（FP8）、98B 晶体管、共享 ICU 占面积低于 3% | 制程与主频未公开；288 GB HBM4 属于 Vera Rubin GPU，Groq 3 LPU 是否含 HBM4 **未确认**；片上 KV Cache 管理机制**未公开** |
| NVIDIA Groq 3 LPX 机架（GTC 2026） | 定制片间互联把 256 颗 LPU 组织成单一确定性计算织体；100% 液冷并配 BlueField-4 AI Runtime | 256 颗 LPU、128 GB SRAM、315 PFLOPS、40 PB/s 显存带宽、640 TB/s scale-up（每计算托盘 8× LPU / 1.2 PB/s）、支持 1000+ LPU 扩展 | 仅支持推理（不支持训练）、无 CUDA 生态、换模型需重新编译；SRAM 成本（约 $100/GB 对比 HBM 约 $15/GB）与面积（约 400 mm²/GB）为行业估算 |
| Vera Rubin NVL72 加 LPX 联合解码 | 72 颗 Rubin GPU（单颗 288 GB HBM4、3.6 EFLOPS NVFP4、NVLink 6 达 3600 GB/s）加 36 颗 Vera CPU（88 Olympus 核心），通过 Dynamo 1.0、NIXL 与 BlueField-4 STX（DOCA Memos 提升 5× 吞吐）和 LPX 逐层联合解码 | 厂商公布相比单独 Blackwell NVL72（万亿参数、400K 上下文）：吞吐 35×、1000+ TPS/User（对比约 30）、$3/Mtok（对比 Blackwell $150 / Rubin $45）、$10/sec/MW（对比 $1 / $4） | 仅支持推理，训练需重编译；未公开片上 KV Cache 管理机制与 HBM4 配置 |

### 结果 5：Azure H100 上的一行 PyTorch：哪个开关去掉哪项开销

2026 年 12 月 2 日至 4 日，在一台 Azure `Standard_NC40ads_H100_v5` 虚拟机（1 × NVIDIA H100 NVL，PyTorch 2.11.0+cu128）上跑了六次，把模型 `y = x * w + 2` 依次交给 eager PyTorch、手写的 CUDA C++ 算子、CUDA Graph、torch.compile 和 CuTe DSL Kernel，数据量分别是 4 个数和 67,108,864 个数。方法、全部表格和运行文件在章节 [`H100-PyTorch-Operator-to-Kernel/`](H100-PyTorch-Operator-to-Kernel/README-CN.md)；12 月 3 日那次运行的结果：

| 设置（12 月 3 日） | 每次调用在 GPU 上跑的 Kernel | 4 个数：每次调用 | 67,108,864 个数：每次调用 |
|---|---|---|---|
| eager PyTorch | 2 个（`aten::mul`、`aten::add`） | 11.07 µs | 387.04 µs |
| 只开 CUDA Graph | 2 个，由 1 次 `cudaGraphLaunch` 重放 | 3.56 µs | 388.24 µs |
| 只开 torch.compile | 1 个 `triton_poi_fused_add_mul_0` | 24.78 µs | 233.14 µs |
| 两个都开 | 1 个 | 2.73 µs | 231.85 µs |

CUDA Graph 去掉的是启动开销，GPU 上的工作不变；torch.compile 去掉的是一个 Kernel 以及两个 Kernel 之间的显存往返。手写的融合 CUDA C++ Kernel 在大数据量下比 eager 快 1.41 倍（每次调用 0.3851 → 0.2737 ms），并且和 torch.compile 一样只舍入一次，所以 67,108,864 个结果里有 10,664,192 个与 eager 在最后一位上不同。同一个 Kernel 用 CuTe DSL 写，每个线程处理 4 个数时用时 221.47 µs，只用一个 block 时用时 31,368.51 µs。录好的图会固定录制时的输入形状；torch.compile 的第一次调用用了 1.037 至 2.316 s。局限：一块 GPU，每次运行只有一次开机，模型按设计受显存带宽限制。

### 结果 6：Azure MI300X 上的一次矩阵乘：教程 Kernel、hipBLASLt、decoder 层与寄存器

2026 年 12 月 7 日和 8 日，在一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机（容器 `rocm/dev-ubuntu-24.04:7.2.4-complete`、`torch 2.14.1+rocm7.2`、`flydsl 0.5.5`）上跑了五次：把 `M = N = K = 32`、`C[3,5] = 768` 的 `C = A·Bᵀ` 从 Python 一路跟到单个 GPU wave，并按教程的完整尺寸运行 FlyDSL GEMM 教程。方法、全部表格和运行文件在章节 [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md)；12 月 7 日在 8192 × 9728 × 8192 下：

| Kernel | 3 次运行的中位数 | TFLOPS |
|---|---|---|
| 教程 v0，128 × 128 分块 | 3518.9 µs | 371.0 |
| 教程 v1，256 × 256 分块，经 LDS | 2920.4 µs | 447.1 |
| 教程 v2，在 v1 上加软件流水 | 1979.8 µs | 659.5 |
| PyTorch `torch.matmul`，hipBLASLt `…MT256x224x64…` Kernel | 2068.4 µs | 631.2 |

PyTorch 的 `nn.Linear` 经 `aten::mm` 和 `hipExtModuleLaunchKernel` 走到这个 hipBLASLt Kernel，它来自一个按需加载、含 412 个 Kernel 的 code object。带 64 KB LDS 的 workgroup 会占满一个计算单元，所以 304 个 v2 workgroup 用时 537.2 µs，323 个用时 910.1 µs。在 Qwen2.5-7B-Instruct 的第 0 层里，2,048 个 token 时七个投影占 GPU 时间的 75.0%，把七个投影全部换成教程 v2 后该层反而变慢（2,487.0 → 3,463.0 µs）。rocgdb 停住了 v0 Kernel 唯一的那个 wave，看到第 5 号 lane 的累加寄存器 `a3` 先是 384、后是 768；没有调试信息的 hipBLASLt Kernel 一次也没有停下。局限：一台虚拟机，Spot 优先级，教程 Kernel 只针对一个形状调优。

### 结果 7：Azure MI300X 上一次 FP8 矩阵乘，aiter 跑的是哪个 kernel

2026 年 12 月 14 日，在一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机（容器 `lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213`、aiter `09497204`、SGLang `91375a40`、GPU 0）上跑了两次：一次 `N = 4,096`、`K = 2,048`、每个输出都是 17,408 的块缩放 FP8 矩阵乘，从 aiter 查表一路测到整模型。方法、全部表格和运行文件在章节 [`MI300X-GEMM-Kernel-Selection-by-Shape/`](MI300X-GEMM-Kernel-Selection-by-Shape/README-CN.md)；默认 kernel 对调好的表，HIP graph，每次调用的中位数：

| M（token 数） | 默认 CK 64×64×128 | 调好的表（赢家） | 加速比 |
|---|---|---|---|
| 1 | 9.16 µs | 5.70 µs（CKTile 16×64×512） | 1.61 倍 |
| 1,024 | 31.15 µs | 23.58 µs（ASM 128×128） | 1.32 倍 |
| 4,096 | 100.70 µs | 82.41 µs（Opus 128×128×128） | 1.21 倍 |
| 16,384 | 380.46 µs | 301.37 µs（Opus 128×128×128） | 1.26 倍 |

aiter 自带的表里没有 gfx942、304 个计算单元的行，所以没有调好的表时，四个形状都用同一个默认 kernel。调优器每个形状试 135 个候选，用了 1,073.1 秒，其中 984.2 秒在编译一个模块。M = 1 时谁赢取决于计时方法：轮换 101 份输入（约 848 MB，比 256 MB 的最后一级缓存大）时 CKTile 赢，只用一份输入时 CK 16×64×256 赢。在 SGLang 跑的 Qwen3-1.7B-FP8 里，镜像原样打开 aiter 时服务起不来；改一行类型之后，这张表让 decode 快到 1.56 倍（每个 token 3.055 → 1.953 ms），让 1,024 个 token 的 prefill 慢 14%（31.57 → 36.06 ms）。局限：一块 GPU，单次矩阵乘只测了一组 N、K，整模型只测了单个请求。

### 结果 8：Azure MI300X 跑大矩阵乘为什么只到数据手册峰值的一半左右

2026 年 12 月 17 日在一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机上跑了一次（容器 `rocm/dev-ubuntu-24.04:7.2.4-complete`，`hipblaslt-bench` 从 `ROCm/rocm-libraries` 的 `rocm-7.2.4` 标签编出，用 GPU 0）：原样执行 AMD 关于 Max-Achievable FLOPs（MAF）博客里的三条 `hipblaslt-bench` 命令，读 8 块 XCD 各自的主频和整卡功耗，再拆开它与数据手册峰值的差距。方法、全部表格和运行文件见章节 [`MI300X-Max-Achievable-FLOPS/`](MI300X-Max-Achievable-FLOPS/README-CN.md)；3 遍的中位数：

| 精度 | 实测（占数据手册峰值） | 数据手册峰值（2,100 MHz） | 满载主频 | 该主频下的峰值 | 实测占该峰值 |
|---|---|---|---|---|---|
| BF16 | 697.0 TFLOPS（53.3%） | 1,307.4 TFLOPS | 1,189 MHz | 740.3 TFLOPS | 94.2% |
| FP16 | 653.0 TFLOPS（49.9%） | 1,307.4 TFLOPS | 1,114 MHz | 693.6 TFLOPS | 94.2% |
| FP8 | 1,270.5 TFLOPS（48.6%） | 2,614.9 TFLOPS | 1,221 MHz | 1,520.4 TFLOPS | 83.6% |

采样的每一次运行，满载时整卡功耗的中位数都在 741.5 到 750.0 W 之间，上限是 750.0 W。BF16 比数据手册峰值少的 46.7% 里，主频偏低占 43.4 个百分点，其余所有因素合计 3.3。同一个 BF16 矩阵乘换成全零输入，在同样 750 W 下跑到 1,672 MHz、988.3 TFLOPS；hipBLASLt 选的 kernel 正好把输出切成 304 块，每个计算单元一块。局限：一块 GPU，每次运行 1.4 到 11.5 秒，hipBLASLt 的版本和 AMD 博客里的不同。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 结果 1、2、4：阅读公开源码、官方文档与厂商规格 | 这三项结果没有跑基准测试，也没有用 GPU | 未记录 | 未记录任何 Azure 资源 |
| E1 软件光栅化器，`640 × 480` | Azure `Standard_NV6ads_A10_v5`（NVIDIA A10-24Q vGPU），Canada Central；纯 Python 实现，在 CPU 上运行 | 1346.81 ms | 不到 0.01 美元 |
| E2 光线追踪器，展示场景，`320 × 240` | 同一台虚拟机；纯 Python 实现，在 CPU 上运行 | 4.68 s | 不到 0.01 美元 |
| E2 光线追踪器，与 E1 相同的场景，`640 × 480` | 同一台虚拟机；纯 Python 实现，在 CPU 上运行 | 169 s | 0.03 美元 |
| E3 像素级对比（E1 对比 E2） | 同一台虚拟机 | 未记录 | 每小时 0.545 美元（Canada Central） |
| E4 Blender EEVEE 与 Cycles，640 宽度 | 同一台虚拟机；EEVEE 用 GPU（OpenGL），Cycles 回退到 CPU | EEVEE 2.37 s，Cycles 7.24 s | 不到 0.01 美元 |
| E5 用 `nvidia-smi` 采样空闲 GPU | NVIDIA A10-24Q vGPU，即 CSV 记录的 GPU 名称，也就是同一台虚拟机的 GPU | 30 个每秒一次的采样，2026 年 4 月 22 日 10:56:36 至 10:57:05 | 不到 0.01 美元 |
| 结果 5：6 次运行，2026 年 12 月 2 日至 4 日 | Azure `Standard_NC40ads_H100_v5`（1 × NVIDIA H100 NVL），Spain Central，按需 | 虚拟机时间 45.32 分钟，从发出启动请求到读回已释放 | 6.85 美元，每小时 9.074 美元 |
| 结果 6：5 次运行，2026 年 12 月 7 日和 8 日 | Azure `Standard_ND96isr_MI300X_v5`（8 × AMD Instinct MI300X），West US，Spot | 虚拟机时间 101.02 分钟，从运行到已释放 | 22.37 美元，每小时 13.287124 美元 |
| 结果 7：2 次运行，2026 年 12 月 14 日 | Azure `Standard_ND96isr_MI300X_v5`（8 × AMD Instinct MI300X，用 GPU 0），West US，Spot | 虚拟机时间 74.13 分钟，从运行到已释放 | 16.41 美元，每小时 13.287124 美元 |
| 结果 8：1 次运行，2026 年 12 月 17 日 | Azure `Standard_ND96isr_MI300X_v5`（8 × AMD Instinct MI300X，用 GPU 0），West US，Spot | 虚拟机时间 12.97 分钟，从运行到已释放 | 2.87 美元，每小时 13.287124 美元 |
| 离线测试（第 1 步） | 本机；只用 Python 标准库 | 40 项测试不到 2 秒 | 不产生 Azure 费用 |

数据来源：E1、E2、E4 的耗时以及虚拟机规格和区域，记录在 [`GPU-3D-Rendering-and-Reconstruction/README-CN.md`](GPU-3D-Rendering-and-Reconstruction/README-CN.md)（E1 步骤耗时表、E2 参数表与速度对比表、E4 对比表，以及“Running on Azure”一节的实验环境表）；该章没有记录 E1 至 E4 的运行日期，也没有记录 E3 的耗时。E5 的时间是 [`GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv`](GPU-3D-Rendering-and-Reconstruction/data/e5_idle_gpu.csv)（Git LFS 对象）里的时间戳，这个文件由 [`e5_gpu_core_monitor.sh`](GPU-3D-Rendering-and-Reconstruction/scripts/e5_gpu_core_monitor.sh) 按 `DURATION=30`、`INTERVAL=1` 写出。离线测试的耗时来自 2026 年 12 月 9 日在 Windows 11、Python 3.13.17 上运行三次 `python -m unittest discover -s tests`：中位的那次打印 `Ran 40 tests in 1.059s`，算上解释器启动共 1.22 s。费用等于实测耗时乘以每小时 0.545 美元，这是 2026 年 12 月 8 日从 Azure Retail Prices API 读取的 `Standard_NV6ads_A10_v5` 在 Canada Central 的 Linux 按需目录价：E2 同场景那次是 169 s × 0.545 / 3600 = 0.026 美元，其余每次实测都不到 0.01 美元。这些数字不含虚拟机创建、软件与 Blender 安装、两次运行之间的空闲时间、磁盘、网络和模型 token，本目录没有记录这些项。结果 5 和结果 6 的时间是 [`H100-PyTorch-Operator-to-Kernel/runs/runs.json`](H100-PyTorch-Operator-to-Kernel/runs/runs.json) 和 [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/runs.json`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/runs.json) 里每次运行的开关机时间戳，每次运行一行的明细在两个章节各自的“耗时与费用”一节；费用等于虚拟机时间乘以文件里的 Linux 目录价（H100 虚拟机按需价，MI300X 虚拟机 Spot 价），2026 年 12 月 9 日从 Azure Retail Prices API 读取，不含磁盘和网络。

## 操作步骤

按以下步骤在本地运行离线验证套件，并按需复现 `GPU-3D-Rendering-and-Reconstruction` 中的 CPU/GPU 渲染脚本，或按四个实测章节的步骤重复 H100 与 MI300X 的运行。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `git sparse-checkout`、`python -m unittest discover -s tests -v` | 数秒 |
| 2 | 本机（可选） | 在 CPU 上运行 E1 光栅化、E2 光线追踪与 E3 像素对比 | `e1_software_rasterizer.py`、`e2_ray_tracer.py`、`e3_compare_results.py` | E1：1.3 s；E2：4.68 s（`320 × 240`）或 169 s（`640 × 480`）；E3：未记录 |
| 3 | Linux GPU 虚拟机（可选） | 运行 E4 Blender EEVEE 对比 Cycles 与 E5 `nvidia-smi` 采样 | `xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py`、`bash scripts/e5_gpu_core_monitor.sh idle` | E4：640 宽度下 2.37 s 加 7.24 s（`1920 × 1080` 默认参数未记录）；E5：30 s |
| 4 | 装有 NVIDIA GPU 的 Linux，或 Azure H100 虚拟机（可选） | 重复结果 5 的运行 | `python3 tiny_graph.py …`、`bash run_*.sh`（[H100 章节的操作步骤](H100-PyTorch-Operator-to-Kernel/README-CN.md#操作步骤)） | 每次完整运行 5.53 至 12.8 分钟虚拟机时间 |
| 5 | Azure MI300X 虚拟机（可选） | 重复结果 6 的运行 | `docker run …`、`bash /work/src/cenv.sh`、`python3 example_32x32x32.py` …（[MI300X 章节的操作步骤](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md#操作步骤)） | 每次运行 9.32 至 39.95 分钟虚拟机时间 |
| 6 | Azure MI300X 虚拟机（可选） | 重复结果 7 的运行 | `bash /mnt/gemm-shape/src/run_vm.sh`、`bash /mnt/gemm-r2/src/run_vm.sh`（[该章节的操作步骤](MI300X-GEMM-Kernel-Selection-by-Shape/README-CN.md#操作步骤)） | 两次运行分别 37.4 和 36.73 分钟虚拟机时间 |
| 7 | 一台装 Docker 的 Linux 机器，再到 Azure MI300X 虚拟机（可选） | 重新编出 `hipblaslt-bench` 并重复结果 8 的运行 | `bash local/build_host.sh ~/maf_build`、`bash /mnt/maf/src/run_vm.sh`（[该章节的操作步骤](MI300X-Max-Achievable-FLOPS/README-CN.md#操作步骤)） | 编译基准程序 197 秒；这次运行虚拟机时间 12.97 分钟 |

前置条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库，不需要 GPU、网络或第三方包。已在 Windows 的 Python 3.13 上验证通过。
- **CPU 渲染脚本 E1–E3（第 2 步）。** 需要 Python 3、`numpy` 与 `Pillow`（见 [`GPU-3D-Rendering-and-Reconstruction/requirements.txt`](GPU-3D-Rendering-and-Reconstruction/requirements.txt)）；`e3_compare_results.py` 内置简化版 SSIM，实际不导入 `scikit-image`。
- **Blender 基准 E4 与 GPU 监控 E5（第 3 步）。** 需要装有 Blender（`bpy`）、`xvfb` 与 `nvidia-smi` 的 Linux 主机（原测试环境为 Azure `Standard_NV6ads_A10_v5`、Ubuntu `22.04.5 LTS`、Blender `3.0.1`、驱动 `550.144.06`）。两个脚本默认写入 `/root/rendering-experiments/`，需要该目录写权限（或复制脚本后修改路径）。
- **H100 与 MI300X 的运行（第 4 至 7 步）。** 第 4 步需要装有 NVIDIA 驱动和 CUDA Toolkit 12.8 的 Ubuntu，并能访问 `download.pytorch.org` 和 `pypi.org`；它的完整运行用的是每小时 9.074 美元的 `Standard_NC40ads_H100_v5`。第 5 步需要 gfx942 GPU（在 `Standard_ND96isr_MI300X_v5` Spot 上测试，每小时 13.287124 美元）、Docker，并能访问 Docker Hub、`download.pytorch.org`、`pypi.org`、GitHub 和 Hugging Face。第 6 步用同一规格的虚拟机，还需要从 Hugging Face 下载 Qwen3-1.7B-FP8。第 7 步用同一规格的虚拟机，并在 Docker 里从 GitHub 源码编出 `hipblaslt-bench`。各章节列出了确切版本；用完请释放虚拟机。
- **Git LFS（可选）。** 若需要 `GPU-3D-Rendering-and-Reconstruction/data/e3_results.json`（729 B）和 `e5_idle_gpu.csv`（2,228 B）的原始字节而非章节 README 中的完整数据表，运行 `git lfs pull`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain

python -m unittest discover -s tests -v
```

最后一条命令不需要 GPU 或第三方依赖，输出结尾为：

```text
Ran 40 tests in <n>s

OK
```

### 2. 运行软件光栅化器、光线追踪器与像素对比（可选）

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

运行 E1 与 E2 前需先创建 `results/e1_rasterizer` 和 `results/e2_raytracer`，因为这两个脚本没有调用 `os.makedirs`。E1 会生成 `e1_final_render.png`、`e1_zbuffer.png`、`step4_vertices_projected.png` 与 `e1_results.json`；E2 会生成 `e2_showcase_render.png`、`e2_match_e1_render.png` 与 `e2_results.json`；E3 打印 `MSE`、`SSIM` 及像素差异分档，并生成 `results/e3_comparison/e3_comparison.png`、`e3_diff_heatmap.png` 与 `e3_results.json`。

### 3. 运行 Blender 对比与 GPU 利用率监控（可选）

```bash
cd GPU-3D-Rendering-and-Reconstruction
xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py
bash scripts/e5_gpu_core_monitor.sh idle
```

E4 打印 EEVEE 与 Cycles 渲染耗时，并按脚本默认参数（`1920 × 1080`、EEVEE 64 samples、Cycles 256 samples）将 `e4_eevee_render.png`、`e4_cycles_render.png` 与 `e4_results.json` 写到 `/root/rendering-experiments/results/e4_blender`。E5 每秒调用一次 `nvidia-smi` 持续 30 秒，写出 `/root/rendering-experiments/results/e5_gpu/e5_idle_gpu.csv` 并输出 GPU 利用率、显存利用率与功耗统计。

### 4. 重复结果 5 的 H100 运行（可选）

[H100 章节的操作步骤](H100-PyTorch-Operator-to-Kernel/README-CN.md#操作步骤)在任意 NVIDIA GPU 上运行其结果 5 的小程序，并在 H100 虚拟机上重复每一次完整运行。例如在装有 CUDA 版 PyTorch 的机器上，从本目录执行：

```bash
cd H100-PyTorch-Operator-to-Kernel/runs/2026-12-04_graph_replay_and_shapes
python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"
```

它打印 `shape (1, 4)` 以及 [`04_graph_values.txt`](H100-PyTorch-Operator-to-Kernel/runs/2026-12-04_graph_replay_and_shapes/out/04_graph_values.txt) 里的三行 `[12, 42, 92, 162]`、`[52, 122, 212, 322]` 和 `[92, 202, 332, 482]`。运行脚本、各自的工作目录、每个脚本打印的状态行以及“某一步停下来时”表格都在该章节里。

### 5. 重复结果 6 的 MI300X 运行（可选）

[MI300X 章节的操作步骤](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md#操作步骤)在 MI300X 虚拟机上启动 ROCm 7.2.4 容器，安装 PyTorch、FlyDSL 和提交 `024cc58c` 的教程，再逐项运行结果 6。第一个示例打印：

```text
C[3,5] = 768.0
C[0,0] = 32.0  C[31,31] = 32768.0
same as torch: True
```

与 [`out/ex32.log`](MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/runs/2026-12-07_flydsl_gemm_v0_to_v2/out/ex32.log) 一致。创建容器前，先等主机列出 8 个 gfx942 agent；这一点以及运行中遇到的其他故障，都在该章节的“某一步停下来时”表格里。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| 保存 `results/e1_rasterizer/...` 或 `results/e2_raytracer/...` 时报 `FileNotFoundError` | 先在 `GPU-3D-Rendering-and-Reconstruction/` 内执行 `mkdir -p results/e1_rasterizer results/e2_raytracer`，再运行 E1 或 E2 |
| `e3_compare_results.py` 输出 `⚠️ 尺寸不匹配！ resize img2 to match img1` | 给 E1 与 E2 `match_e1` 传入相同的 `--width` 和 `--height`（例如 `640` 和 `480`），或接受脚本自动 LANCZOS 缩放 |
| 运行 `e4_blender_benchmark.py` 时报 `ModuleNotFoundError: No module named 'bpy'` | 通过 Blender 启动（`xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py`），不要直接用系统 Python 执行 |
| E4 或 E5 创建 `/root/rendering-experiments/results/...` 时报 `PermissionError` | 在 `/root` 可写的容器或虚拟机中运行，或复制脚本后把 `OUTPUT_DIR` 改为本地可写目录 |
| vGPU 上运行 Blender Cycles 出现 `⚠️ GPU 不可用，回退 CPU:` 或 GPU 利用率为 `0%` | 在 Azure A10-24Q 等虚拟化 GPU 上属于已知现象，Cycles 无法将 vGPU 识别为 CUDA 渲染设备，会自动回退到 CPU |
| 无头模式下 Cycles 输出全黑或提示缺少 `Filmic` 色彩管理 | 检查无头 Linux 上 Blender 安装自带的 OpenColorIO（`OCIO`）色彩管理数据文件 |
| 运行 `e5_gpu_core_monitor.sh` 报 `nvidia-smi: command not found` 或采样为空 | 在配有 NVIDIA GPU 且驱动正常的 Linux 主机上执行 E5 |
| 打开 `e3_results.json` 或 `e5_idle_gpu.csv` 只看到 `version https://git-lfs.github.com/spec/v1` | 运行 `git lfs pull` 下载原始 LFS 文件，或直接查阅 `GPU-3D-Rendering-and-Reconstruction/README-CN.md` 中的完整实测表格 |
