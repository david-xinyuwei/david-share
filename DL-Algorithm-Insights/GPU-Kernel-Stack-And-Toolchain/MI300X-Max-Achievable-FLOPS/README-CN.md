# Azure MI300X 跑大矩阵乘为什么只到数据手册峰值的一半左右：750 W 功耗上限压住了主频

[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20ND96isr%20MI300X%20v5%20%C2%B7%201%20%E5%9D%97%20GPU-0078D4)](#目的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-1%20%E6%AC%A1%20%C2%B7%202026%20%E5%B9%B4%2012%20%E6%9C%88%2017%20%E6%97%A5-0078D4)](#实现效果)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-ROCm%207.2.4%20%C2%B7%20hipBLASLt%20dabb6df2b9-0078D4)](#操作步骤)

作者：魏新宇 · [English](README.md) · 属于 [GPU Kernel 技术栈与工具链](../README-CN.md)

其他平台：[视频号「大魏聊科技」](../../../README.md#video-explainers-in-chinese-视频号)《AMD GPU为何只跑到峰值算力的一半》 · [公众号文章](https://mp.weixin.qq.com/s/3nukYZRam0YXiuLGjm6PLg) · [LinkedIn 帖子](https://www.linkedin.com/feed/update/urn:li:share:7539342051327291392/)（英文）

## 目的

数据手册上的峰值是三个数相乘：最高加速主频、计算单元个数、每个计算单元每个时钟周期能做的运算次数。AMD Instinct MI300X 的 BF16 稠密峰值就是 2,100 MHz × 304 × 2,048 = 1,307.4 TFLOPS。AMD 关于 Max-Achievable FLOPs（MAF，实际能跑到的最高算力）的两篇博客，[Part 1](https://rocm.blogs.amd.com/software-tools-optimization/Understanding_Peak_and_Max-Achievable_FLOPS/README.html)（2025 年 2 月 14 日）和 [Part 2](https://rocm.blogs.amd.com/software-tools-optimization/measuring-max-achievable-flops-part2/README.html)（2025 年 2 月 28 日）解释了：GPU 跑重负载矩阵乘时保持不住这个主频；Part 2 还给出了测实际算力的 `hipblaslt-bench` 命令。本章在一台 Azure MI300X 上原样跑 AMD 的命令，矩阵乘运行期间读 8 块计算芯粒（XCD）各自的主频和整卡功耗，再把数据手册峰值和实测结果之间的差距拆开。

贯穿全章的例子是 AMD 的 BF16 命令：`C = A × B`，M = 4,096、N = 4,864、K = 32,896，实测 697.0 TFLOPS，是 1,307.4 的 53.3%。五个问题：

1. AMD 的 MAF 命令在 Azure MI300X 上能跑到多少？见[结果 1](#结果-1amd-的-maf-命令只跑到数据手册峰值的一半左右)。
2. 矩阵乘运行时 GPU 跑在什么主频，主频能解释多少差距？见[结果 2](#结果-2满载时主频只有-1200-mhz-左右按这个主频算已用到-942)。
3. 是什么把主频压下来的？见[结果 3](#结果-3750-w-的功耗上限决定了主频)。
4. 输入数据会不会改变主频？见[结果 4](#结果-4全零输入在同样-750-w-下跑到-1672-mhz)。
5. 跑的是哪个 kernel，它怎么铺满 304 个计算单元？见[结果 5](#结果-5hipblaslt-选的-kernel-正好把输出切成-304-块)。

答案在[实现效果](#实现效果)里，每条都链接到运行文件；[操作步骤](#操作步骤)教你核对文件、重新编出 `hipblaslt-bench`，并在 MI300X 虚拟机上重跑。

```mermaid
flowchart TB
  subgraph VM["Azure Standard_ND96isr_MI300X_v5 Spot VM, West US: GPU 0 of 8"]
    subgraph CT["container rocm/dev-ubuntu-24.04:7.2.4-complete"]
      B["hipblaslt-bench built from rocm-libraries tag rocm-7.2.4<br/>running AMD's MAF commands (Part 2, Appendix B)"]
      L["libhipblaslt.so.1 of the image<br/>picks one kernel for the shape"]
      B --> L
    end
    G["AMD Instinct MI300X VF<br/>8 XCDs, 304 compute units"]
    S["amd-smi on the host<br/>clock of each XCD, socket power, activity"]
    L -->|"GEMM kernel"| G
    B -.->|"HIPBLASLT_BENCH_FREQ=1: clock of each XCD every 50 ms"| G
    S -.->|"about every 0.13 s"| G
  end
```

图里画的是：基准程序经镜像里的 hipBLASLt 库把一次矩阵乘交给 GPU 0，有两个读主频的地方：基准程序自己在计时循环里读，主机上的 `amd-smi` 在每一步前后连续读。这是本章自绘的示意图，名称取自[实现效果](#实现效果)里链接的运行文件；图中文字保留英文，与运行文件里的名称一致。

开始之前要知道的几件事：

- **在哪里跑的。** 2026 年 12 月 17 日在一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机（美国西部）上跑了一次，只用 GPU 0，它报告自己是 `AMD Instinct MI300X VF`、gfx942、304 个计算单元、最高主频 2,100 MHz（[`env/rocminfo_gpu0.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/rocminfo_gpu0.txt)）。容器 `rocm/dev-ubuntu-24.04:7.2.4-complete`，按摘要 `sha256:92f309c51b52cef8762867848f1529dee821624f23cd5df38455e819538f762f` 核对过（[`env/image_digest.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/image_digest.txt)）。hipBLASLt 的安装包和这个镜像里都没有 `hipblaslt-bench`，所以从 `ROCm/rocm-libraries` 的 [`rocm-7.2.4`](https://github.com/ROCm/rocm-libraries/tree/rocm-7.2.4) 标签（提交 `dabb6df2b988f8eabed1e2fecefaaf4e818bc7ef`）编出来，只编主机端代码：运行时加载的是镜像自带的 `libhipblaslt.so.1` 和镜像自带的 GPU kernel（[`env/bench_ldd.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/bench_ldd.txt)）。这次运行开机、跑完把结果拷回并核对 SHA-256、再释放虚拟机（[`runs/runs.json`](runs/runs.json)）。
- **哪些是 AMD 的，哪些是我们的。** 基准命令、每时钟周期运算次数表和读主频的方法属于 AMD 的 `hipblaslt-bench`（MIT 许可证）。BF16 那个尺寸的全零输入对照、逐块 XCD 主频那一遍、`amd-smi` 采样、差距的拆分和 kernel 的读取是我们的。这里没有任何内容代表 AMD 的立场。
- **数字的含义。** TFLOPS 是 `2 × M × N × K` 除以每次调用的 GPU 时间，也就是基准程序的 `hipblaslt-Gflops` 列除以 1,000（[`flops.hpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/include/flops.hpp) 第 37–40 行）。结果 1、2、4 里的主频是基准程序的 `lowest_median_freq`：计时循环期间每 50 ms 读一次每块 XCD 的主频，每块取中位数，再取 8 块里最低的那个（[`efficiency_monitor.cpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/src/efficiency_monitor.cpp) 第 181–226 行和第 368–401 行）。某个主频下的峰值 = 这个主频 × 304 × 2,048 次运算（FP8 是 4,096），这是基准程序对 gfx942 用的每周期运算次数（[`argument_model.cpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/src/argument_model.cpp) 第 30–44 行）。结果 3 读的是另一种主频：主机上 `amd-smi` 采到的 8 块 XCD 主频的平均值。每种精度各跑 3 遍；表里引用 TFLOPS 居中的那一遍，主频也取同一遍。
- **运行文件改了什么。** `progress.log` 和 `logs/host_env.log` 里的虚拟机主机名换成了 `mi300x-vm`；`logs/host_env.log` 里 8 块 GPU 的 UUID 换成了 `<gpu-uuid-0>` 到 `<gpu-uuid-7>`，ASIC 序列号换成了 `<removed>`。没有放进来的：基准程序本身和随它打包的 4 个运行库（第 2 步重新编出来），以及 AMD 博客页面和 hipBLASLt 源文件的副本（改为链接）。`SHA256SUMS.txt` 是虚拟机上在这些改动之前写的清单；`published_files.sha256` 对应公开的文件。`local/` 里是在本机跑的东西：编译脚本和编译日志，以及 `maf_calc.py` 和它的输出。
- **没有覆盖的。** 一台 Spot 虚拟机上的一块 GPU。每次基准运行 1.4 到 11.5 秒，没有研究长时间运行和温度的影响。hipBLASLt 的版本和 AMD 不同（这里是 ROCm 7.2.4、`dabb6df2b9`，Part 2 是 ROCm 6.2.2、`db8e93b4fd6`），结果 1 里的差异没有拆开测。FP8 按实测主频只有 83.6% 的原因没有测。没有测别的 GPU。

## 实现效果

五个结果：

1. [AMD 的 MAF 命令只跑到数据手册峰值的一半左右](#结果-1amd-的-maf-命令只跑到数据手册峰值的一半左右)：BF16 697.0、FP16 653.0、FP8 1,270.5 TFLOPS，分别是 1,307.4、1,307.4、2,614.9 的 53.3%、49.9%、48.6%；与 AMD 公布的同一命令结果相差不超过 1.6%。
2. [满载时主频只有 1,200 MHz 左右，按这个主频算已用到 94.2%](#结果-2满载时主频只有-1200-mhz-左右按这个主频算已用到-942)：XCD 最低中位主频 BF16 是 1,189 MHz、FP16 1,114、FP8 1,221；按这些主频算的峰值是 740.3、693.6、1,520.4 TFLOPS，矩阵乘达到其中的 94.2%、94.2%、83.6%。BF16 比数据手册峰值少的 46.7% 里，主频占 43.4 个百分点，其余所有因素合计 3.3。
3. [750 W 的功耗上限决定了主频](#结果-3750-w-的功耗上限决定了主频)：采样的全部 24 次运行里，满载时整卡功耗的中位数在 741.5 到 750.0 W 之间，上限是 750.0 W；一次 9.2 秒的 BF16 运行里，8 块 XCD 平均主频 1,215.6 MHz、功耗 750.0 W，而负载上来之前是 1,993.6 MHz、225 W。
4. [全零输入在同样 750 W 下跑到 1,672 MHz](#结果-4全零输入在同样-750-w-下跑到-1672-mhz)：同一个 BF16 矩阵乘换成全零输入，跑到 988.3 TFLOPS，多 41.8%，主频高 40.6%；FP8 4,096 × 4,096 × 4,096 从 1,186 升到 1,691 MHz（+42.6%；AMD 测的是 1,188 升到 1,792，+50.8%）。
5. [hipBLASLt 选的 kernel 正好把输出切成 304 块](#结果-5hipblaslt-选的-kernel-正好把输出切成-304-块)：BF16 和 FP16 用的是 `MT512x128x64` kernel（`C` 切成 8 × 38 = 304 块），FP8 用的是 `MT256x192x128`（16 × 19 = 304），每个计算单元一块。

这对 MFU（模型算力利用率）意味着什么：Part 1 写道 "Traditionally MFU has been computed using Peak FLOPs in the denominator, but AMD recommends replacing this with MAF as this is a more achievable target."（传统上 MFU 的分母用峰值算力，AMD 建议换成 MAF，因为它是更能达到的目标。）在这台虚拟机上，BF16 按数据手册的分母是 1,307.4 TFLOPS，实测 MAF 是 697.0 TFLOPS，同一个模型按 MAF 算出的利用率接近按峰值算的两倍。

<img src="images/peak-clock-power.png" width="900" alt="两张图。左：一台 Azure MI300X 上 BF16、FP16、FP8 的柱状图。BF16：按 2,100 MHz 的峰值 1,307.4 TFLOPS，按实测主频 1,189 MHz 的峰值 740.3，实测 697.0，是数据手册峰值的 53.3%、该主频下峰值的 94.2%。FP16：1,307.4、693.6、653.0，主频 1,114 MHz，49.9% 和 94.2%。FP8：2,614.9、1,520.4、1,270.5，主频 1,221 MHz，48.6% 和 83.6%。右：BF16 矩阵乘约 9 秒内 8 块 XCD 的平均主频和整卡功耗。真数据时主频先冲到接近 2,000 MHz，功耗到 750 W 上限后稳定在约 1,215 MHz；全零输入在同样 750 W 下稳定在约 1,697 MHz。">

出处：所有结果都来自一次运行 [`runs/2026-12-17_maf_hipblaslt_bench/`](runs/2026-12-17_maf_hipblaslt_bench/)：虚拟机脚本是 [`src/run_vm.sh`](runs/2026-12-17_maf_hipblaslt_bench/src/run_vm.sh)，基准用例在 [`src/maf_bench.sh`](runs/2026-12-17_maf_hipblaslt_bench/src/maf_bench.sh)，基准程序的原始输出在 [`logs/`](runs/2026-12-17_maf_hipblaslt_bench/logs/)，`amd-smi` 采样在 [`smi/`](runs/2026-12-17_maf_hipblaslt_bench/smi/)，退出码在 [`steps.tsv`](runs/2026-12-17_maf_hipblaslt_bench/steps.tsv)，结果 5 的 kernel 读取在 [`kernel_info/`](runs/2026-12-17_maf_hipblaslt_bench/kernel_info/)。[`runs/make_summary.py`](runs/make_summary.py) 从这些文件重新算出下面每个数，写进 [`runs/summary.json`](runs/summary.json)。

### 结果 1：AMD 的 MAF 命令只跑到数据手册峰值的一半左右

[`src/maf_bench.sh`](runs/2026-12-17_maf_hipblaslt_bench/src/maf_bench.sh) 里是 AMD 附录 B 的三条命令，一字未改。BF16 命令和它的结果行（[`logs/bf16_3.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_3.log)；表头和数值两行只留本文用到的列）：

```text
$ HIPBLASLT_BENCH_FREQ=1 /work/bin/hipblaslt-bench -m 4096 -n 4864 -k 32896 --alpha 1 --beta 0 --transA N --transB N --initialization trig_float --iters 431 --cold_iters 87 --a_type bf16_r --b_type bf16_r --c_type bf16_r --d_type bf16_r --compute_type f32_r --function matmul --rotating 512 --use_gpu_timer
hipBLASLt git version: dabb6df2b9
Device ID 0 : AMD Instinct MI300X VF gfx942:sramecc+:xnack-
...,lowest_avg_freq,lowest_median_freq,avg_MCLK,median_MCLK,hipblaslt-Gflops,efficiency,hipblaslt-GB/s,us
...,1206,1189,940,900,697029,92.8325,311.682,1880.51
```

一次调用用 1,880.51 µs，做 `2 × 4,096 × 4,864 × 32,896` 次运算，即 697,029 GFLOPS。三种精度：

| 精度，M × N × K | TFLOPS，第 1、2、3 遍 | 中位数 | 数据手册峰值（2,100 MHz） | 中位数占该峰值 | AMD 同一命令的结果（Part 2） |
|---|---|---|---|---|---|
| BF16，4,096 × 4,864 × 32,896 | 699.5、695.7、697.0 | 697.0 | 1,307.4 TFLOPS | 53.3% | 708 TFLOPS，1,207 MHz |
| FP16，4,096 × 4,864 × 32,896 | 651.0、653.0、653.5 | 653.0 | 1,307.4 TFLOPS | 49.9% | 654 TFLOPS，1,115 MHz |
| FP8，4,096 × 3,648 × 32,896 | 1,271.3、1,270.5、1,270.2 | 1,270.5 | 2,614.9 TFLOPS | 48.6% | 1,273 TFLOPS，1,230 MHz |

每种精度三遍之间相差不超过 0.5%。和 AMD 的表比：BF16 低 1.6%，主频低 1.5%；FP16 低 0.2%（主频低 0.1%）；FP8 低 0.2%（主频低 0.7%）。AMD 在自己的服务器上用 ROCm 6.2.2 和 hipBLASLt `db8e93b4fd6` 测量；这里 BF16 低 1.6% 的原因没有拆开测。

### 结果 2：满载时主频只有 1,200 MHz 左右，按这个主频算已用到 94.2%

同样的三遍运行，加上每遍报告的主频：

| 精度 | 主频（MHz），第 1、2、3 遍 | 中位那一遍的主频 | 该主频下的峰值 | 中位数占该峰值 | 主频造成的损失 | 其他因素造成的损失 |
|---|---|---|---|---|---|---|
| BF16 | 1,193、1,187、1,189 | 1,189 MHz | 740.3 TFLOPS | 94.2% | 43.4 个百分点 | 3.3 个百分点 |
| FP16 | 1,111、1,114、1,116 | 1,114 MHz | 693.6 TFLOPS | 94.2% | 47.0 个百分点 | 3.1 个百分点 |
| FP8 | 1,222、1,221、1,219 | 1,221 MHz | 1,520.4 TFLOPS | 83.6% | 41.9 个百分点 | 9.6 个百分点 |

"主频造成的损失"是 `1 − 主频 ÷ 2,100`；"其他因素造成的损失"是 `(该主频下的峰值 − 实测) ÷ 数据手册峰值`，包括 kernel、访存以及主频之外的一切。以 BF16 为例：`1 − 1,189 ÷ 2,100 = 43.4%`，`(740.3 − 697.0) ÷ 1,307.4 = 3.3%`，`53.3 + 43.4 + 3.3 = 100`。[`local/maf_calc.py`](runs/2026-12-17_maf_hipblaslt_bench/local/maf_calc.py) 从三份中位日志算出这些峰值（[`local/maf_calc_local.log`](runs/2026-12-17_maf_hipblaslt_bench/local/maf_calc_local.log)）。Part 2 的脚注 [2] 对 AMD 自己那次运行做了同样的计算：708 TFLOPS、1,207 MHz，该主频下峰值 751，即 94%。脚注写的是每周期 4,096 次运算，但 751 等于 `1,207 × 304 × 2,048`，与基准程序自己对 BF16 用的次数一致。

每块 XCD 的主频，来自再跑一遍、加了 `HIPBLASLT_BENCH_FREQ_ALL=1` 的 BF16（[`logs/bf16_xcd.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_xcd.log)，693.3 TFLOPS）：

| XCD | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| 中位主频（MHz） | 1,242 | 1,198 | 1,258.5 | 1,202 | 1,251 | 1,209 | 1,247.5 | 1,185 |

XCD 7 最慢，比 XCD 2 低 73.5 MHz。基准程序把 8 个中位数里最低的那个当作整块 GPU 的主频；"最慢的那块 XCD 决定整个矩阵乘"是我们的判断，8 块 XCD 没有分开计时。基准程序自己打印的 `efficiency` 列，上面那遍 BF16 是 92.8325，低于 94.2%，因为它的分母用的是最低的平均主频（1,206 MHz），不是最低的中位主频（[`argument_model.cpp`](https://github.com/ROCm/rocm-libraries/blob/rocm-7.2.4/projects/hipblaslt/clients/common/src/argument_model.cpp) 第 60–80 行）。

### 结果 3：750 W 的功耗上限决定了主频

主机上用 `amd-smi metric -g 0 -c -p -u` 循环采 GPU 0，从每次基准运行前 2 秒采到运行后 2 秒，大约每 0.13 秒一个样本（[`smi/`](runs/2026-12-17_maf_hipblaslt_bench/smi/)）。上限在 [`logs/host_env.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/host_env.log) 里：`GPU[0] : Max Graphics Package Power (W): 750.0`。一遍迭代次数乘以 10 的 BF16 运行持续了 9.2 秒（[`smi/bf16_long.txt`](runs/2026-12-17_maf_hipblaslt_bench/smi/bf16_long.txt)）：

| 9.2 秒 BF16 运行里的时刻 | 8 块 XCD 平均主频 | 整卡功耗 | GFX 占用 |
|---|---|---|---|
| 空闲，运行前后（中位数） | — | 191.0 W | 2% 或更低 |
| 开始后 0.46 秒，矩阵乘还没把 GPU 跑满 | 1,993.6 MHz | 225 W | 2% |
| 满载，占用 90% 及以上的 61 个样本（中位数） | 1,215.6 MHz（范围 1,211.5 到 1,245.0） | 750.0 W | 90% 及以上 |

GPU 几乎空闲时主频接近 2,000 MHz。从 0.85 秒起占用到 90% 及以上，功耗中位数 750.0 W，主频一直停在 1,215 MHz 附近，直到矩阵乘结束。其他运行也一样：采样的全部 24 次基准运行里，占用 90% 及以上的样本，功耗中位数都在 741.5 到 750.0 W 之间，单个样本最高 751 W。Part 1 讲了背后的机制："Modern GPUs have sophisticated power management algorithms which detect the power consumption of the device - raising the clock rate to the Boost clock when possible and lowering it in the dense compute phases."（现代 GPU 有精细的功耗管理算法，检测整卡功耗：能升到加速主频时就升，在密集计算阶段把主频降下来。）这次运行在这台虚拟机上看到的是它的结果：功耗贴着上限，主频在 1,200 MHz 左右；结果 4 只换输入数据，看这笔交换的另一面。

`amd-smi` 取的是 8 块 XCD 的平均（1,215.6 MHz），基准程序报的是最慢的那块（结果 2 里的 1,189 MHz）；两者读的是同一组主频，取法不同。

### 结果 4：全零输入在同样 750 W 下跑到 1,672 MHz

把 BF16 命令里的 `--initialization trig_float` 换成 `--initialization zero`，跑三遍（[`logs/bf16_zero_1.log`](runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_zero_1.log) 到 `_3.log`）：

| BF16 的输入 | TFLOPS，第 1、2、3 遍 | 主频（MHz），第 1、2、3 遍 | 中位那一遍主频下的峰值 | 中位数占该峰值 |
|---|---|---|---|---|
| `trig_float`（AMD 的命令） | 699.5、695.7、697.0 | 1,193、1,187、1,189 | 740.3 TFLOPS | 94.2% |
| 全零 | 988.3、987.4、988.7 | 1,672、1,671、1,673 | 1,041.0 TFLOPS | 94.9% |

全零输入快 41.8%，主频高 40.6%，而占该主频下峰值的比例几乎不变。一遍 6.6 秒的全零运行（[`smi/bf16_zero_long.txt`](runs/2026-12-17_maf_hipblaslt_bench/smi/bf16_zero_long.txt)）满载时功耗中位数同样是 750.0 W，8 块 XCD 平均主频 1,697.1 MHz。Part 2 的脚注 [1] 报告了 FP8 4,096 × 4,096 × 4,096 上的同一现象；这里同一尺寸：

| FP8，4,096 × 4,096 × 4,096 | `trig_float` 时的主频（MHz） | 全零时的主频（MHz） | 变化 |
|---|---|---|---|
| 本次运行，各 3 遍 | 1,185、1,186、1,187（中位数 1,186） | 1,691、1,691、1,691 | +42.6% |
| AMD，脚注 [1] | 1,188 | 1,792 | +50.8% |

同样的功耗下，全零允许高得多的主频。Part 1 把这一条列为 GEMM 跑不到峰值的原因之一："Data initialization – zeros or constant values consume less power than numbers with variation in exponents and toggle rates."（数据初始化：零或常数比指数和翻转率有变化的数耗电少。）所以用零或常数做输入的基准，会高估同一块 GPU 在真实数据上的表现。

### 结果 5：hipBLASLt 选的 kernel 正好把输出切成 304 块

[`kernel_info/src/run_kinfo.sh`](runs/2026-12-17_maf_hipblaslt_bench/kernel_info/src/run_kinfo.sh) 把附录 B 的三条命令加上 `--print_kernel_info` 又跑了一遍。BF16 的 kernel（[`kernel_info/logs_k/kinfo_bf16.log`](runs/2026-12-17_maf_hipblaslt_bench/kernel_info/logs_k/kinfo_bf16.log)，名字只留前几段）：

```text
    --Solution index: 205243
    --kernel name:    Cijk_Ailk_Bljk_BBS_BH_UserArgs_MT512x128x64_MI16x16x1_SN_LDSB0_...
```

| 精度 | Solution index | kernel 名里的 `MT`（M × N × K） | `C` 切成的块数 |
|---|---|---|---|
| BF16 | 205243 | 512 × 128 × 64 | 4,096 ÷ 512 = 8，4,864 ÷ 128 = 38：304 |
| FP16 | 353009 | 512 × 128 × 64 | 8 乘 38：304 |
| FP8 | 293028 | 256 × 192 × 128 | 4,096 ÷ 256 = 16，3,648 ÷ 192 = 19：304 |

所以 AMD 的 MAF 尺寸让 304 个计算单元各分到输出的一块。把 `MT` 读作 macro tile（一个 workgroup 算的那块 `C`，外加 K 方向的步长）依据的是 Tensile 的 kernel 命名；我们没有读 kernel 源码。

### 耗时与费用

| 运行（日期，北京时间） | 跑了什么 | 虚拟机时间（运行到释放） | 按 Spot 目录价的费用 |
|---|---|---|---|
| 12 月 17 日 18:16:56–18:29:54 | 结果 1 到 5（结果 5 的 kernel 读取在 18:27:25–18:27:30） | 12.97 分钟 | 2.87 美元 |

价格：`ND96isrMI300Xv5 Spot`，美国西部，每小时 13.287124 美元，2026 年 12 月 17 日从 Azure Retail Prices API 读取（[`runs/price_20261217.txt`](runs/price_20261217.txt)）；费用是虚拟机时间乘以价格，不是账单记录。时间和校验和在 [`runs/runs.json`](runs/runs.json)。编译 `hipblaslt-bench` 在本机用了 197 秒（[`local/build_logs/build.log`](runs/2026-12-17_maf_hipblaslt_bench/local/build_logs/build.log)），没有用 Azure 资源。

## 操作步骤

第 1 步在任何装了 Git 和 Python 3 的机器上都能跑。第 2 步需要一台装了 Docker 的 x86_64 Linux 机器，能访问 GitHub、Docker Hub 以及 Ubuntu 和 ROCm 的软件源；不需要 GPU。第 3 步需要一台 Azure `Standard_ND96isr_MI300X_v5` 虚拟机（或别的带 8 块 MI300X、ROCm 驱动和 `amd-smi` 的主机）、Docker 和免密 `sudo`；第 2 步也可以在这台虚拟机上跑。

### 1. 获取文件并核对

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-Max-Achievable-FLOPS
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-Max-Achievable-FLOPS
(cd runs/2026-12-17_maf_hipblaslt_bench && sha256sum --quiet -c published_files.sha256) && echo RUN_OK
python3 runs/make_summary.py --check
R=runs/2026-12-17_maf_hipblaslt_bench
python3 $R/local/maf_calc.py $R/logs/bf16_3.log $R/logs/fp16_2.log $R/logs/fp8_2.log
python3 -m venv .venv && .venv/bin/pip install -q matplotlib && .venv/bin/python images/make_chart.py
```

预期：打印 `RUN_OK`、`SUMMARY_UP_TO_DATE`，然后是结果 1 和 2 的峰值（开头几行）：

```text
runs/2026-12-17_maf_hipblaslt_bench/logs/bf16_3.log: bf16_r 4096x4864x32896, 1880.5 us, 697.0 TFLOPS, clock 1189 MHz
  peak at 2100 MHz = 1307.4 TFLOPS -> 53.3%
  peak at 1189 MHz = 740.3 TFLOPS -> 94.2%
```

最后是 `WROTE peak-clock-power.png`，即上面那张图，从 `logs/*.log` 和 `smi/*.txt` 重画。以 `FAILED` 结尾的行，指出的是与公开版本不同的文件。

### 2. 编出 hipblaslt-bench

```bash
bash runs/2026-12-17_maf_hipblaslt_bench/local/build_host.sh ~/maf_build
```

[`local/build_host.sh`](runs/2026-12-17_maf_hipblaslt_bench/local/build_host.sh) 稀疏克隆 `ROCm/rocm-libraries` 的 `rocm-7.2.4` 标签（`projects/hipblaslt`、`shared`、`cmake`），在本次运行用的镜像里用 [`local/build_bench.sh`](runs/2026-12-17_maf_hipblaslt_bench/local/build_bench.sh) 编译主机库和基准客户端，再把基准程序和镜像里缺的 `liblapack.so.3`、`libblas.so.3`、`libgfortran.so.5`、`libquadmath.so.0` 打包在一起。预期：打印 `BUILD_SECONDS=` 和编译用时（这次是 197 秒）、`help rc=0`、打包文件的 SHA-256，最后是 `BUNDLE_OK`。这几行 SHA-256 可以和 [`env/programs_sha256.txt`](runs/2026-12-17_maf_hipblaslt_bench/env/programs_sha256.txt)（本次运行用的文件）对照；同一天重新编译一次，基准程序和 4 个库的哈希都一样。产物在 `~/maf_build/bundle/hipblaslt-bench` 和 `~/maf_build/bundle/lib/`；这次运行用的库版本见 [`local/bundle_lib_PACKAGES.txt`](runs/2026-12-17_maf_hipblaslt_bench/local/bundle_lib_PACKAGES.txt)。

### 3. 在 MI300X 虚拟机上重跑

```bash
sudo mkdir -p /mnt/maf/src /mnt/maf/bin && sudo chown -R "$USER" /mnt/maf
cp runs/2026-12-17_maf_hipblaslt_bench/src/*.sh runs/2026-12-17_maf_hipblaslt_bench/kernel_info/src/run_kinfo.sh /mnt/maf/src/
cp -r ~/maf_build/bundle/* /mnt/maf/bin/
bash /mnt/maf/src/run_vm.sh
tail -n 1 /mnt/maf/progress.log
column -t -s $'\t' /mnt/maf/steps.tsv
bash /mnt/maf/src/run_kinfo.sh
grep -h -- '--kernel name' /mnt/maf/logs_k/kinfo_*.log | cut -c 1-80
```

预期：`progress.log` 最后一行以 `ALL_DONE core=PASS` 结尾，`steps.tsv` 每一行 rc 都是 0，`/mnt/maf/logs/` 里每一步一份基准日志，可以和本目录对照，三个 kernel 名的开头和结果 5 一样。脚本会等到 8 块 gfx942 GPU 都能看到、虚拟机开机满 240 秒，拉镜像（这里用了 206.3 秒）并核对摘要，再用不到 3 分钟跑完 24 步基准。换一台虚拟机，主频可能略有不同；先把主频和 TFLOPS 一起对照，再判断是不是退步。

### 某一步停下来时

- `wait_gpus` rc 为 1：900 秒内看到的 gfx942 GPU 不到 8 块；在主机上查 `rocminfo`。
- `progress.log` 里出现 `DIGEST_MISMATCH`：拉到的镜像不是这次运行用的那个。
- `progress.log` 里出现 `NOFREQ`：基准程序在容器里读不到主频；脚本会去掉 `HIPBLASLT_BENCH_FREQ` 继续跑，只剩 `amd-smi` 的主频。
- 某个基准步骤 rc 为 99：它的日志里没有结果行；看 `logs/<步骤>.log`。
