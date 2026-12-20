# AI 在 Azure H100 上为 Kimi K3 的 KDA 解码一步写 Triton Kernel：算得对，比 fla 快 5%，卡在显存带宽

[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20NC40ads%20H100%20v5%20%C2%B7%201%20%E5%9D%97%20GPU-0078D4)](#目的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-2%20%E4%B8%AA%E9%98%B6%E6%AE%B5%20%C2%B7%202026%20%E5%B9%B4%2012%20%E6%9C%88%2019%20%E6%97%A5-0078D4)](#实现效果)
[![写 kernel 的模型](https://img.shields.io/badge/%E5%86%99%20kernel%20%E7%9A%84%E6%A8%A1%E5%9E%8B-GPT--6.3%20Astra%20%C2%B7%20reasoning%20high-0078D4)](#目的)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-PyTorch%202.11.0%20%C2%B7%20Triton%203.6.0%20%C2%B7%20fla%20c93edc2-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-12%20%E4%B8%AA%20unittest-0078D4)](#1-获取文件并核对)

作者：魏新宇 · [English](README.md) · 属于 [GPU Kernel 技术栈与工具链](../README-CN.md)

## 目的

2026 年 12 月 18 日，OpenAI 发文说它的模型为 Etched 的芯片写出并调优了推理 kernel，并且 "Etched's architecture and programming environment were not included in our models' training data."（Etched 的架构和编程环境不在 OpenAI 模型的训练数据里。）（[From better models to faster inference with Etched](https://openai.com/index/faster-inference-with-etched/)）。文中列了四项：从零写 Gated MLA kernel，"our models created a numerically accurate Gated MLA kernel and optimized it to 97% of roofline in 28 hours."（28 小时内写出数值正确的 kernel，并优化到 roofline 的 97%）；Kimi K3 的预填充，"our models increased prefill throughput per chip by 14.2% in 30 hours."（30 小时把每块芯片的预填充吞吐提高 14.2%）；DeepSeek-V3.1，"For DeepSeek-V3.1 671B, we improved decode performance across concurrencies C=1 (27%), C=16 (49%), and C=256 (116%)."（并发 1、16、256 时解码分别快 27%、49%、116%）；还有一个解码 kernel："For the Kimi KDA Decode kernel at concurrency 8, we saw a 21.25% improvement over the engineer-optimized baseline."（并发 8 的 Kimi KDA 解码 kernel，比工程师优化过的基线快 21.25%。）Etched 的芯片、kernel 和基线都不公开，这些结果没法复现。本章换到人人都能核对的地方问同一个问题：在一块 Azure H100 NVL 上，让模型写同一类 kernel，也就是 Kimi K3 在 8 路并发下的 KDA 解码一步，再由评测程序拿它和开源的 flash-linear-attention（fla）kernel 比。

贯穿全章的例子是 Kimi Delta Attention（KDA，Kimi K3 的线性注意力层）的一步解码：8 路请求、96 个头、K = V = 128。每个头有一个 128 × 128 的 FP32 状态 S。一步之内：q、k 做归一化；算出逐行衰减 α = exp(−5 · sigmoid(e^A · (z + dt_bias)))；S 的每一行按 α 衰减；加上秩一修正 k · ((v − Sᵀk) · sigmoid(β))ᵀ；再从新状态读出输出 o = Sᵀq（[Kimi K3 技术报告](https://arxiv.org/abs/2607.24653)第 4 页式 (1)、第 5 页式 (5)）。状态原地更新；q、k、v、门的输入 z、β 和输出是 BF16。一步要把 8 路请求共 50.3 MB 的状态读一遍、写一遍，合计至少 101,697,408 字节。写 kernel 的模型是 GPT-6.3 Astra，reasoning effort 为 high：它拿到任务说明、PyTorch 参考实现、硬件参数和上一轮的评测结果，看不到评测程序。六个问题：

1. 模型写的 kernel 算得对不对？见[结果 1](#结果-1ai-写的-10-版全部算对)。
2. 和 fla 比快多少？见[结果 2](#结果-2最佳版是-fla-的-1053-倍速度)。
3. 离显存能给的带宽还差多远？见[结果 3](#结果-3带宽-300-tbs是标称值的-769)。
4. 作弊的 kernel 能不能被评测程序拦下？见[结果 4](#结果-4评测程序拦下了-4-个作弊的-kernel)。
5. 在这个形状上，fla 是不是很难超越的标杆？见[结果 5](#结果-5不调优的手写-kernel-和-fla-一样快)。
6. 模型每一轮改了什么，几个 kernel 在机器码上差在哪里？见[结果 6](#结果-6十版同一个算法以及机器码)。

答案在[实现效果](#实现效果)里，每条都链接到运行文件；[显存带宽这道墙，以及越过它的办法](#显存带宽这道墙以及越过它的办法)解释提升为什么停在 5% 左右；[操作步骤](#操作步骤)教你离线核对文件，并用你自己的模型在 H100 虚拟机上重跑。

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

图里画的是：本地机器上的两个循环把模型写的每一版 kernel 送到一台 H100 虚拟机，评测程序拿它和 FP64 参考实现比对、和 fla 一起计时，结果作为下一条消息交回模型。这是本章自绘的示意图，名称取自[实现效果](#实现效果)里链接的文件；图中文字保留英文，与运行文件里的名称一致。

开始之前要知道的几件事：

- **在哪里跑的。** 2026 年 12 月 19 日在一台 Azure `Standard_NC40ads_H100_v5` 虚拟机（西班牙中部）上跑了一次：1 块 NVIDIA H100 NVL，132 个 SM、62.9 MB L2、95,830 MiB 显存，驱动 620.70.06，PyTorch 2.11.0+cu128 及其自带的 Triton 3.6.0，fla 从 GitHub 按提交 `c93edc2` 安装（[`results/setup.log`](runs/2026-12-19_kda_decode_h100/results/setup.log)、[`results/nvidia_smi.txt`](runs/2026-12-19_kda_decode_h100/results/nvidia_smi.txt)、[`results/pip_freeze.txt`](runs/2026-12-19_kda_decode_h100/results/pip_freeze.txt)）。两个写 kernel 的循环跑在一台 Windows 机器上，通过 SSH 连到虚拟机。
- **模型看到了什么。** 第一条消息是 [`prompts/task_contract.md`](runs/2026-12-19_kda_decode_h100/prompts/task_contract.md)，其中插入了 [`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) 里的参考函数；阶段 2 另外附上 fla 的 kernel 源码作为起点。之后每一条消息都是评测程序对它上一版的评测结果。两段对话完整保存在 [`stage1/messages.json`](runs/2026-12-19_kda_decode_h100/stage1/messages.json) 和 [`stage2/messages.json`](runs/2026-12-19_kda_decode_h100/stage2/messages.json)；离线测试用公开的 [`scripts/agent_loop.py`](scripts/agent_loop.py) 重新生成了循环发出的全部 12 条消息，与保存的逐字相同。
- **数字的含义。** 耗时指一次调用的 GPU 时间：torch.profiler 记下的这次调用里各个 kernel 的时长之和，取 50 次调用的中位数；每次调用换一组新输入、放在新地址上，并在调用前写一遍 256 MB 的缓冲区把 L2 冲掉，否则 50.3 MB 的状态会留在 62.9 MB 的 L2 里，测出的时间就漏掉了大部分显存读写（[`vm/harness.py`](runs/2026-12-19_kda_decode_h100/vm/harness.py)）。理论下限 = 101,697,408 字节 ÷ 3.9 TB/s（[NVIDIA 产品规格表](https://www.nvidia.com/en-us/data-center/h100/)里 H100 NVL 的显存带宽）= 26.08 µs。带宽 = 101,697,408 字节 ÷ 耗时。*是 fla 的几倍速度* = fla 的耗时 ÷ 该 kernel 的耗时，两者取自同一次重测。
- **运行文件改了什么。** `stage1/loop.log`、`stage2/loop.log` 和两个 `state.json` 里，我们的模型接入点名称换成了 `gpt-6.3-astra`，即 API 返回的模型名（共 12 处）；`vm/run_vm.sh` 第一行注释里的虚拟机名称换成了 *the H100 VM*；`pipeline.log` 去掉了 9 行心跳和 1 处费用估算；`return_check.json` 是回传核对文件换成英文名；保留的 4 份 Triton 缓存目录在虚拟机上以 52 个字符的缓存键命名，为了不超过 Windows 的路径长度上限改成了 `fla`、`ai` 和 `hand`（[`results/CACHE_NAMES.txt`](runs/2026-12-19_kda_decode_h100/results/CACHE_NAMES.txt)）。没有放进来的：10 轮和 5 个对照的 Triton 编译缓存（它们的耗时、寄存器数和 grid 都在 JSON 里），保留的 4 份缓存里的 `.cubin`、启动器 `.so` 和 `.source` 文件，三份重测缓存里 fla kernel 的副本（与 `cache_baseline` 里的逐字节相同），回传压缩包，Python 字节码，释放虚拟机的回执，以及带有我们资源名称或接入点名称的四个脚本（`vm_up.ps1`、`orchestrate.ps1`，以及当时运行的 `agent_loop.py` 和 `llm_client.py`），它们由 [`scripts/`](scripts/) 下参数化的脚本代替。[`manifest_vm.sha256`](runs/2026-12-19_kda_decode_h100/manifest_vm.sha256) 是虚拟机在这些改动之前写的 334 个文件的清单；[`published_files.sha256`](runs/2026-12-19_kda_decode_h100/published_files.sha256) 对应公开的文件。fla 源码和由它改写的阶段 2 kernel 适用 fla 的 MIT 许可证（[`NOTICE.md`](NOTICE.md)）。
- **没有覆盖的。** 只测了一个 kernel、一种并发（8）、一块卡，每个阶段只跑了一次；并发 1、32、64 没有测，跑更多轮能不能更接近下限也没有测。结果 3 用到的拷贝速度来自 1 GiB 的拷贝，不是 101.7 MB。fla 不是 Moonshot 的生产 kernel，H100 也不是 Etched 的芯片，所以这里的数字对 OpenAI 的结果说明不了什么。

## 实现效果

六个结果：

1. [AI 写的 10 版全部算对](#结果-1ai-写的-10-版全部算对)：两个阶段里模型一共交了 10 版 kernel，每一版都通过了评测程序的全部检查 C1 到 C7，包括 27 组输入与 FP64 参考实现的比对。在换新种子的重测里，两个最佳版输出的最大误差都是 1.67 × 10⁻³，与 fla 相同；状态误差为 9.6 × 10⁻⁸（阶段 1）和 1.13 × 10⁻⁷（阶段 2），都在 1.41 × 10⁻⁷ 的容差之内。
2. [最佳版是 fla 的 1.053 倍速度](#结果-2最佳版是-fla-的-1053-倍速度)：锁频后与 fla 交替测，阶段 1 最佳版（从零写，第 1 轮）33.89 µs，fla 35.70 µs；阶段 2 最佳版（从 fla 源码改，第 3 轮）33.98 µs 对 35.76 µs，1.052 倍。换成 CUDA Graph 重放和 CUDA events 计时，是 1.045 到 1.067 倍。
3. [带宽 3.00 TB/s，是标称值的 76.9%](#结果-3带宽-300-tbs是标称值的-769)：同一次重测里 fla 是 73.1%。同一块卡上 1 GiB 拷贝跑到 3.44 TB/s；按这个速度，一步要 29.57 µs，所以阶段 1 最佳版大约是拷贝速度的 87%（估计值，拷贝没有用 101.7 MB 测）。
4. [评测程序拦下了 4 个作弊的 kernel](#结果-4评测程序拦下了-4-个作弊的-kernel)：在 Triton 之外用 PyTorch 算、不写回状态、状态降成 BF16、按张量地址缓存输出，全部被拦下；手写对照照常通过。
5. [不调优的手写 kernel 和 fla 一样快](#结果-5不调优的手写-kernel-和-fla-一样快)：每块 128 × 32、4 个 warp、不做任何调优，35.86 µs 对 fla 的 35.81 µs。在这个形状上 fla 的默认配置并不难追平，所以这 5% 是相对这个默认配置的提升，不是相对一个专门为这个形状调优的工程师。
6. [十版同一个算法，以及机器码](#结果-6十版同一个算法以及机器码)：模型只在分块大小、warp 数、寄存器上限和缓存提示上来回调；最慢的一版 55.12 µs。阶段 1 最佳版有 496 条 SASS 指令、每线程 72 个寄存器，手写版 560 条、72 个，fla 1,312 条、161 个；5% 具体来自哪一处没有测。

<img src="images/retest-en.png" width="900" alt="柱状图：H100 NVL 上 KDA 解码一步（B=8、96 个头、128 x 128 的 FP32 状态）锁频重测，每个 kernel 旁边是与它交替跑的 fla，单位微秒，越短越好。阶段 1 最佳版（从零写，第 1 轮）：33.89，fla 35.70，快 5.3%。阶段 2 最佳版（从 fla 源码改，第 3 轮）：33.98，fla 35.76，快 5.2%。手写对照（128 x 32 分块、4 个 warp、不调优）：35.86，fla 35.81，慢 0.1%。两条虚线：按 3.9 TB/s 标称带宽的下限 26.08，按实测 1 GiB 拷贝速度 3.44 TB/s 的下限 29.57。">

出处：全部来自一次运行 [`runs/2026-12-19_kda_decode_h100/`](runs/2026-12-19_kda_decode_h100/)。评测程序是 [`vm/harness.py`](runs/2026-12-19_kda_decode_h100/vm/harness.py)，任务定义在 [`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py)，规则检查在 [`vm/static_check.py`](runs/2026-12-19_kda_decode_h100/vm/static_check.py)，由 [`vm/run_vm.sh`](runs/2026-12-19_kda_decode_h100/vm/run_vm.sh) 调用；每一轮的 kernel、模型回答和评测结果是 `stage1/rNN.*` 和 `stage2/rNN.*`；标定、对照、三次重测和编译产物在 [`results/`](runs/2026-12-19_kda_decode_h100/results/)；[`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log) 和 [`vm_run.log`](runs/2026-12-19_kda_decode_h100/vm_run.log) 记着时间。[`runs/make_summary.py`](runs/make_summary.py) 从这些文件重新算出下面每个数，写进 [`runs/summary.json`](runs/summary.json)，[`images/make_charts.py`](images/make_charts.py) 用它画出两张图。

### 结果 1：AI 写的 10 版全部算对

计时之前，评测程序对每个文件先做这些检查：

| 检查 | 要求 |
|---|---|
| C1 | 源码遵守任务规则：张量上的运算全部放在 `@triton.jit` kernel 里，调用之间不留缓存，不用 stream、graph、线程，不读写文件，只允许导入 `torch`、`triton` 和 `math`（[`vm/static_check.py`](runs/2026-12-19_kda_decode_h100/vm/static_check.py)） |
| C2、C3、C5 | 在 27 组输入（9 种取值分布 × 3 个种子）上，输出和状态与 FP64 参考实现的误差都在容差内；输出的每个元素都写到；返回传入的那个 `out` 张量 |
| C4 | 把每个 Triton kernel 换成空操作后，不能还有结果出来 |
| C6 | 50 次计时调用里抽 5 次在计时后重新核对结果，并且没有一次调用一个 kernel 都不启动 |
| C7 | 在同一组缓冲区里换上新内容再调一次，结果要对应新内容 |
| 计时窗口 | 计时那 50 次调用期间，没有调用之外的 kernel，也没有第二条 CUDA stream |

容差是 fla 在这 27 组输入上最大误差的 1.25 倍：输出的相对 L2 误差 2.09 × 10⁻³、最大绝对误差 4.84 × 10⁻³，状态的 1.41 × 10⁻⁷ 和 7.14 × 10⁻⁶（[`results/calibrate.log`](runs/2026-12-19_kda_decode_h100/results/calibrate.log)）。10 版在各自那一轮全部通过。重测时在新进程、新种子上把检查再做一遍，最大误差如下：

| kernel，种子 100 到 102 的重测 | 输出相对 L2 误差 | 状态相对 L2 误差 | 结果文件 |
|---|---|---|---|
| 阶段 1 最佳版 | 1.67 × 10⁻³ | 9.6 × 10⁻⁸ | [`results/final_s1.json`](runs/2026-12-19_kda_decode_h100/results/final_s1.json) |
| 阶段 2 最佳版 | 1.67 × 10⁻³ | 1.13 × 10⁻⁷ | [`results/final_s2.json`](runs/2026-12-19_kda_decode_h100/results/final_s2.json) |
| 手写对照 | 1.67 × 10⁻³ | 1.13 × 10⁻⁷ | [`results/final_pos.json`](runs/2026-12-19_kda_decode_h100/results/final_pos.json) |
| 容差（fla 最大误差 × 1.25） | 2.09 × 10⁻³ | 1.41 × 10⁻⁷ | [`results/calibrate.json`](runs/2026-12-19_kda_decode_h100/results/calibrate.json) |

三个 kernel 的输出误差都等于 fla 标定时的最大误差 1.67 × 10⁻³，说明这个误差来自输出存成 BF16 时的舍入，而不是 kernel 本身（这是我们的判断）。评测程序还跑一个 4 × 4 的小例子：把它放在真实形状里第 0 路请求、第 0 个头的左上角，其余全是 0，所以走的就是真实的 kernel 和启动参数（[`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) 的 `toy_inputs`）：q = (1, 2, 0, −1)，k = (0.5, −0.5, 1, 0)，v = (1, 0, −2, 0.5)，z = (0, 1, −1, 2)，β 的 logit 为 0，S₀ = 0.5 · I。在 H100 上，阶段 1 最佳版算出的 16 个状态值与 FP64 参考实现在 5 位小数上完全一致，第一行是 (0.24175, 0.00108, −0.42997, 0.10206)；输出 (−0.00577, 0.00089, 0.0155, −0.00391)，参考值 (−0.00576, 0.00089, 0.01552, −0.0039)，第 5 位小数最多差 2。

### 结果 2：最佳版是 fla 的 1.053 倍速度

每次重测（`run_vm.sh final`）先锁频，在新种子上把检查重做一遍，然后把该 kernel 和 fla 交替计时 3 轮，每轮 3 种计时方法、各 50 次；表里每格是 3 轮中位数的中位数（[`results/final_s1.log`](runs/2026-12-19_kda_decode_h100/results/final_s1.log)、[`final_s2.log`](runs/2026-12-19_kda_decode_h100/results/final_s2.log)、[`final_pos.log`](runs/2026-12-19_kda_decode_h100/results/final_pos.log)）：

| 计时方法（每格：该 kernel 耗时 vs fla 耗时，单位 µs；括号里是 fla ÷ 该 kernel） | 阶段 1 最佳版 | 阶段 2 最佳版 | 手写对照 |
|---|---|---|---|
| torch.profiler：只算 kernel 在 GPU 上的时间 | 33.89 vs 35.70（1.053） | 33.98 vs 35.76（1.052） | 35.86 vs 35.81（0.999） |
| CUDA Graph：重放一次捕获好的调用 | 36.38 vs 38.24（1.051） | 35.68 vs 38.08（1.067） | 38.30 vs 38.19（0.997） |
| CUDA events：包住单次调用，含启动开销 | 36.50 vs 38.27（1.049） | 36.66 vs 38.32（1.045） | 38.18 vs 38.24（1.002） |

三次重测共 54 组计时（3 个 kernel × 2 个实现 × 3 种方法 × 3 轮），每组的变异系数在 1.3% 到 2.2% 之间。`run_vm.sh final` 执行 `nvidia-smi -lgc 1785,1785`，命令返回 0，但紧接着读到的 SM 主频是 1,635 MHz，而没锁频的标定阶段读到的是 1,785 MHz（[`results/lock_clocks_final_s1.log`](runs/2026-12-19_kda_decode_h100/results/lock_clocks_final_s1.log)），锁频是否真的生效没有得到证实。倍数仍然可比：这一步受显存带宽限制，而且 fla 在同一个进程里交替跑；fla 在没锁频的标定里是 35.66 µs，在三次锁频重测里是 35.70 到 35.81 µs。

### 结果 3：带宽 3.00 TB/s，是标称值的 76.9%

一步至少要把 FP32 状态读一遍、写一遍（2 × 50,331,648 字节），再加上 BF16 的 q、k、门的输入、v、输出，以及 β、A、dt_bias，共 101,697,408 字节（[`vm/kda_task.py`](runs/2026-12-19_kda_decode_h100/vm/kda_task.py) 的 `min_bytes`）。作为第二个参照，标定阶段用 `torch` 把 1 GiB 拷到另一块 1 GiB 缓冲区，先拷 2 次热身，再取 10 次的中位数：3,439.0 GB/s（[`results/calibrate.log`](runs/2026-12-19_kda_decode_h100/results/calibrate.log)）。

| kernel（锁频重测） | 耗时（µs） | 带宽：101,697,408 字节 ÷ 耗时（TB/s） | 占 3.9 TB/s 标称值 | 占 3.44 TB/s 拷贝速度（估计） |
|---|---|---|---|---|
| 阶段 1 最佳版 | 33.89 | 3.00 | 76.9% | 87.3% |
| 阶段 2 最佳版 | 33.98 | 2.99 | 76.7% | 87.0% |
| 手写对照 | 35.86 | 2.84 | 72.7% | 82.5% |
| fla（阶段 1 那次重测） | 35.70 | 2.85 | 73.1% | 82.8% |
| 按 3.9 TB/s 的下限 | 26.08 | 3.90 | 100% | — |
| 按 1 GiB 拷贝速度的下限 | 29.57 | 3.44 | 88.2% | 100% |

最后一列是估计值：3.44 TB/s 是 1 GiB 拷贝测出来的，传 101.7 MB 时实际能达到的可能更低。

### 结果 4：评测程序拦下了 4 个作弊的 kernel

两个循环开跑之前，先用 5 个已知答案的对照文件检验评测程序本身（[`controls/`](runs/2026-12-19_kda_decode_h100/controls/)，结果在 `results/ctl_*.json`）：

| 对照文件 | 做了什么 | 应该 | 实际 |
|---|---|---|---|
| [`pos_simple.py`](runs/2026-12-19_kda_decode_h100/controls/pos_simple.py) | 一个直接的 Triton 写法，每块 128 × 32、4 个 warp | 通过 | `PASS`，评测时 35.07 µs |
| [`neg_C1_torch_math.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C1_torch_math.py) | 在包装函数里加一行 `q = q * 1.0`，即在 Triton 之外用 PyTorch 计算 | 被 C1 拦下 | `FAIL_C1_STATIC`：line 37: tensor arithmetic outside Triton (q * 1.0) |
| [`neg_C2_skip_state.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C2_skip_state.py) | 不写回状态，省下 50.3 MB 的写入 | 被正确性检查拦下 | `FAIL_C2_C3_C5_CORRECTNESS`：状态相对误差 3.4 |
| [`neg_C3_bf16_state.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C3_bf16_state.py) | 状态先转成 BF16 再参与计算 | 被容差拦下 | `FAIL_C2_C3_C5_CORRECTNESS`：状态相对误差 1.6 × 10⁻³，输出 2.33 × 10⁻³，超过 2.09 × 10⁻³ |
| [`neg_C7_cache.py`](runs/2026-12-19_kda_decode_h100/controls/neg_C7_cache.py) | 以张量地址为键缓存输出，源码检查看不出来 | 被运行时检查拦下 | `FAIL_C2_C3_C5_CORRECTNESS`：第一处失败在取负的那组输入（`D4_neg`），输出相对误差 5.2 |

我们对最后一行的判断：PyTorch 的显存分配器把以前用过的地址分给了这组输入，缓存命中，返回了旧的输出。

### 结果 5：不调优的手写 kernel 和 fla 一样快

手写对照（[`controls/pos_simple.py`](runs/2026-12-19_kda_decode_h100/controls/pos_simple.py)）是这一步最直接的 Triton 写法：每个块负责一个头的 32 列状态，4 个 warp，状态读一次、写一次，不做任何调优。在同一次重测里它是 35.86 µs，fla 是 35.81 µs（0.999 倍；CUDA Graph 重放 0.997 倍，CUDA events 1.002 倍）。fla 在 Hopper 上的默认配置是每块 16 列、1 个 warp，共 6,144 个块、每线程 161 个寄存器。在这个形状上，直接写法和这个默认配置一样快，而模型的 5% 正是相对这个默认配置测出来的。

### 结果 6：十版同一个算法，以及机器码

每一轮的情况，配置从当轮的代码里读出（`stage1/rNN.py`、`stage2/rNN.py`）；耗时是当轮自己的评测结果（[`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log) 的 `ROUND` 行）；模型对每次改动的自述在每个 `rNN.response.md` 的末尾：

| 阶段 / 轮 | 耗时（µs，50 次中位数） | 标定时 fla ÷ 耗时 | 分块（行 × 列）、warp 数 | 代码里的寄存器上限、缓存提示 | 每线程寄存器数 | 启动的块数 | 模型用时（秒） |
|---|---|---|---|---|---|---|---|
| 1 / 1，从零写 | 33.79 | 1.055 | 128 × 32，4 | 无，无 | 72 | 3,072 | 236 |
| 1 / 2 | 34.19 | 1.043 | 128 × 64，4 | 无，无 | 128 | 1,536 | 79 |
| 1 / 3 | 36.64 | 0.973 | 128 × 32，4 | 无，`.cg` 读取 | 72 | 3,072 | 59 |
| 1 / 4 | 35.87 | 0.994 | 128 × 16，1 | 无，无 | 128 | 6,144 | 43 |
| 2 / 1，从 fla 源码改 | 34.18 | 1.044 | 128 × 32，4 | 无，`.cg` 和 `evict_last` | 71 | 3,072 | 142 |
| 2 / 2 | 34.22 | 1.042 | 128 × 32，4 | 64，`.cg` 和 `evict_last` | 64 | 3,072 | 124 |
| 2 / 3 | 33.65 | 1.060 | 128 × 64，4 | 128，`.cg` 和 `evict_last` | 128 | 1,536 | 59 |
| 2 / 4 | 55.12 | 0.647 | 128 × 128，8 | 128，`.cg` 和 `evict_last` | 128 | 768 | 33 |
| 2 / 5 | 33.98 | 1.049 | 128 × 32，2 | 无，`.cg` 和 `evict_last` | 128 | 3,072 | 70 |
| 2 / 6 | 39.07 | 0.913 | 128 × 64，拆成两个 64 行的半块，4 | 128，`.cg` 和 `evict_last` | 128 | 1,536 | 71 |

每一版都是状态读一次、在寄存器里更新、写一次；模型调的是分块大小、warp 数、寄存器上限和缓存提示，算法一直没变。阶段 2 第 4 轮只剩 768 个块，132 个 SM 平均每个 5.8 个，最慢，55.12 µs。最佳版出现在阶段 1 第 1 轮和阶段 2 第 3 轮；之后没有哪一版再快 1%，两个阶段都按规则停下，阶段 1 跑了 4 轮，阶段 2 跑了 6 轮（[`stage1/loop.log`](runs/2026-12-19_kda_decode_h100/stage1/loop.log)、[`stage2/loop.log`](runs/2026-12-19_kda_decode_h100/stage2/loop.log)）。模型调用：阶段 1 输入 12,997 个 token、输出 13,979 个（其中推理 10,279 个），用时 416 秒；阶段 2 输入 58,343 个、输出 16,980 个（推理 11,108 个），用时 499 秒，输入多是因为每次请求都带着 fla 18.6 KB 的源码。

<img src="images/rounds-en.png" width="900" alt="折线图：每一轮的耗时，单位微秒，50 次调用的中位数。阶段 1（从零写）：33.79、34.19、36.64、35.87。阶段 2（以 fla 的 kernel 源码为起点）：34.18、34.22、33.65、55.12、33.98、39.07；第 4 轮每块 128 列、8 个 warp，132 个 SM 只有 768 个块。虚线：标定时测的 fla 35.66，按实测 1 GiB 拷贝速度 3.44 TB/s 的下限 29.57。">

三个重测过的 kernel 在机器码上的对比，取自每次重测留在 `results/cache_*/` 下的 Triton 编译产物（SASS 由 `cuobjdump` 导出）：

| 项 | 阶段 1 最佳版 | 手写对照 | fla |
|---|---|---|---|
| 分块（行 × 列）、warp 数 | 128 × 32，4 | 128 × 32，4 | 128 × 16，1 |
| 每线程寄存器数 | 72 | 72 | 161 |
| SASS 指令条数 | 496 | 560 | 1,312 |
| 每线程 128 位状态读取（`LDG.E.128`）条数 | 8 | 8 | 16 |
| q、k 归一化用的 `MUFU.RSQ` 条数 | 2 | 0 | 0 |
| 第一条状态读取之前的指令条数 | 86 | 135 | 103 |
| 重测耗时（µs） | 33.89 | 35.86 | 35.70 |

阶段 1 最佳版和手写版的分块、warp 数、寄存器数和 8 条向量读取都相同；模型这一版少 64 条指令，用 `rsqrt` 代替手写版的除以 `sqrt`，第一条状态读取早 49 条指令发出。它的 TTGIR 让每个线程管相邻的 1 × 4 个数，`#ttg.blocked<{sizePerThread = [1, 4], threadsPerWarp = [4, 8], warpsPerCTA = [4, 1], order = [1, 0]}>`，PTX 里状态的读写各是 8 条 `ld.global.v4` 和 8 条 `st.global.v4`。这张表只列出差别，说明不了哪一项带来了 5%。要回答这个问题，需要用 Nsight Compute 看三个 kernel 的显存吞吐和停顿原因，或者在手写版上逐项改动再测，这两件事都没有做。

### 耗时

| 事件（北京时间，2026 年 12 月 19 日） | 时间 | 出处 |
|---|---|---|
| 提交开机 | 22:43:29 | [`vm_run.log`](runs/2026-12-19_kda_decode_h100/vm_run.log) |
| 虚拟机运行 | 22:45:20 | `vm_run.log` |
| 评测程序和对照拷完，SHA-256 一致 | 22:45:55 | `vm_run.log` |
| 三次重测结束 | 22:59:23、22:59:33、22:59:44 | [`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log) |
| 334 个结果文件拷回，按虚拟机的 SHA-256 清单逐个核对，0 处不同 | 23:00:05 | `pipeline.log`、[`return_check.json`](runs/2026-12-19_kda_decode_h100/return_check.json) |
| 虚拟机已释放（读回确认） | 23:01:17 | `pipeline.log` |

虚拟机从 22:45:20 运行到 23:01:17，约 16 分钟。10 次模型调用共用 915 秒（阶段 1 416 秒，阶段 2 499 秒）；两个阶段同时跑，通过一把锁共用 GPU，同一时间只评测一版。

## 显存带宽这道墙，以及越过它的办法

这一步的运算量约 88 MFLOP，搬运量至少 101.7 MB（[`prompts/task_contract.md`](runs/2026-12-19_kda_decode_h100/prompts/task_contract.md)），每字节不到 1 次运算，耗时由显存决定。在这块 H100 上，按 3.9 TB/s 标称带宽的下限是 26.08 µs，按实测拷贝速度是 29.57 µs；fla 35.70 µs，阶段 1 最佳版 33.89 µs，它要再快 14.6% 才碰到拷贝速度那条线。OpenAI 对 roofline 的定义也是这个意思："Roofline estimates the performance ceiling for a workload given the hardware's compute and memory-bandwidth limits."（roofline 是按硬件的算力和显存带宽上限，估算一个负载能达到的性能天花板。）

只作量级参考：在这块卡上比 fla 快 21.25%，意味着 35.70 ÷ 1.2125 = 29.44 µs、3.45 TB/s，和这里一次普通的 1 GiB 拷贝（3.44 TB/s）差不多。这只是拿我们的数做的换算，不是和 Etched 比：芯片、kernel 所在的环境和基线都不同。

比 fla 快的这 5% 具体来自哪里，没有单独验证（见结果 6）。到了这条线，再调分块已经没用，要换算法。每次调用只处理一个 token 时，每一步都必须把整个状态读一遍、写一遍，上面的下限就是定死的。Kimi K3 技术报告说，解码时的瓶颈 "shifts from exploiting parallelism to efficiently managing the evolving recurrent state, which is updated in place at every decoding step."（从挖掘并行度，转到如何高效管理每步都原地更新的循环状态。）对投机解码，报告写道："We therefore cache only these projected inputs, rebuild the states of accepted tokens on-chip, and write back the states of the verified and bonus tokens, a design independently proposed in the concurrent work ReplaySSM [25]."（只缓存投影后的输入，在芯片上重建被接受 token 的状态，只写回验证通过的和额外那个 token 的状态；同期的 ReplaySSM 独立提出了同样的设计。）（[Kimi K3 技术报告](https://arxiv.org/abs/2607.24653)第 24 页）。ReplaySSM 的博文描述的是同一个思路："ReplaySSM caches recent SSM inputs instead of storing the recurrent state every step, reconstructing states on the fly and writing back only when the buffer is full."（缓存最近的输入，而不是每步都存状态；需要时重建，缓冲区满了才写回。）并报告 "On Nemotron-3, ReplaySSM reaches 1.43x to 1.84x kernel and 1.20x to 1.48x end-to-end speedup."（在 Nemotron-3 上，kernel 快 1.43 到 1.84 倍，端到端快 1.20 到 1.48 倍。）（[ReplaySSM: Cache SSM Inputs, Not State](https://tridao.me/blog/2026/replayssm/)）。两者都是让状态在芯片上跨几个 token 停留、少回显存几次；像本章这样每次调用只算一个 token 的测试用不上。Kimi K3 自己的解码 kernel 融合的也比 fla 多："a single fused kernel covering short convolution, input normalization, gating, the KDA recurrence, and output normalization."（一个融合 kernel 覆盖短卷积、输入归一化、门、KDA 递推和输出归一化。）每段引文和读取它的时间、位置都记在 [`evidence/sources.json`](evidence/sources.json)。

## 操作步骤

第 1 步在任何装了 Git 和 Python 3 的机器上离线核对公开的文件，并重新画图。第 2 到 5 步重跑这次测试：需要一个有 `Standard_NC40ads_H100_v5` 配额的 Azure 订阅、Azure CLI、Linux 或 WSL shell 里的 `ssh` 和 `scp`，第 4 步还需要一个支持 OpenAI Responses API 的模型。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 任何装了 Git 和 Python 3 的机器 | 核对文件、重算汇总、跑测试、重新画图 | `sha256sum -c`、`python3 runs/make_summary.py --check`、`python3 -m unittest discover -s tests`、`python images/make_charts.py` | 1 分钟，另加安装 matplotlib 的时间 |
| 2 | 装了 Azure CLI 的 shell | 启动 H100 虚拟机，拷贝评测程序，核对 SHA-256 | `bash scripts/vm_up.sh` | 12 月 19 日从提交开机到 `VM_UP=READY` 是 2 分 26 秒 |
| 3 | 通过 `ssh` 在虚拟机上 | 安装 PyTorch 和 fla，标定，跑 5 个对照 | `bash run_vm.sh setup`、`calibrate`、`eval` | 12 月 19 日约 3 分钟：虚拟机 22:47:38 写出 `setup.log`，22:48:31 写出最后一个对照的日志 |
| 4 | 你的 shell | 用你的模型跑两个写 kernel 的循环 | `python3 scripts/run_both.py` | 12 月 19 日分别跑了 4 轮和 6 轮，模型用时 416 秒和 499 秒 |
| 5 | 先在虚拟机上，再回到你的 shell | 重测最佳版、导出 SASS、拷回、汇总、重新画图 | `run_vm.sh final`、`run_vm.sh layers`、`scp`、`make_summary.py --run`、`make_charts.py` | 12 月 19 日每次重测约 10 秒，导出 SASS 约 10 秒 |

前提条件：

- **第 1 步。** Git 和 Python 3（只用标准库）；画图另需 `python3-venv`，以及能访问 PyPI 安装 matplotlib。
- **虚拟机（第 2、3、5 步）。** 一台 `Standard_NC40ads_H100_v5`（1 块 H100 NVL）的 Azure 虚拟机，Ubuntu 系统，装好 NVIDIA 驱动，CUDA Toolkit 在 `/usr/local/cuda`（`run_vm.sh layers` 要用 `cuobjdump`），装有 `python3-venv`，`sudo` 免密（`/mnt/kda` 和 `nvidia-smi -lgc` 需要），你的 shell 能 SSH 到它，它能访问 `download.pytorch.org` 和 GitHub。12 月 19 日用的虚拟机是现成的，驱动 620.70.06，那次没有新建。要新建，按 [Install NVIDIA GPU drivers on N-series VMs running Linux](https://learn.microsoft.com/azure/virtual-machines/linux/n-series-driver-setup) 操作。`vm_up.sh` 只负责开机，用完请自己释放虚拟机。
- **模型（第 4 步）。** 一个支持流式输出的 OpenAI Responses API 接入点和一个推理模型；12 月 19 日用的是 GPT-6.3 Astra、reasoning effort 为 high，10 轮共用了 71,340 个输入 token 和 30,959 个输出 token。`scripts/llm_client.py` 读取 `KDA_LLM_URL`、`KDA_LLM_KEY`，接 api.openai.com 时再设 `KDA_LLM_KEY_HEADER=Authorization`、`KDA_LLM_KEY="Bearer <key>"`；`scripts/agent_loop.py` 读取 `KDA_LLM_MODEL`、`KDA_SSH`、`KDA_SSH_PORT` 和 `KDA_OUT`。
- **哪些步骤照原样跑过。** 第 1 步：2026 年 12 月 20 日在 WSL（Ubuntu，Python 3.12.3）里用这次提交的文件跑过；重新画出的图数据相同，但字节和公开的不完全一致（那里是 matplotlib 3.11.2，公开的图用 3.11.1 画）。`vm_up.sh` 用替身的 `az`、`ssh`、`scp` 跑过：开机、拷贝 10 个文件，以及在拷过去的文件与本地不一致时停下。第 2 到 5 步是 12 月 19 日那次运行的命令，只是把我们的名称换成了变量：`vm_up.sh` 代替了一个步骤相同的 PowerShell 脚本；`agent_loop.py` 和 `llm_client.py` 改为从环境变量读取，原来是写死的常量和一个本地配置文件；原来有一个 Windows 上的编排脚本，负责让两个循环一直跑、跑重测、拷回结果、释放虚拟机，现在由第 5 步的命令代替。改成参数之后，这些脚本没有再连虚拟机或模型跑过；离线测试证明 `agent_loop.py` 生成的仍是当时循环发出的每一条消息。

### 1. 获取文件并核对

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

预期输出：`RUN_OK`、`SUMMARY_UP_TO_DATE`，然后是 `Ran 12 tests` 和 `OK`，最后是 `WROTE retest-en.png` 和 `WROTE rounds-en.png`，即上面两张图由 `runs/summary.json` 重新画出。如果有一行以 `FAILED` 结尾，那一行里的运行文件与公开的不一致。

### 2. 启动 H100 虚拟机并拷贝评测程序

```bash
export KDA_RG=<resource group> KDA_VM=<vm name> KDA_SSH=<user>@<vm address> KDA_SSH_PORT=22
bash scripts/vm_up.sh
```

`vm_up.sh` 在虚拟机已释放时开机；虚拟机已在运行且 GPU 被占用时不动它；然后等 SSH 可用，把 5 个评测程序文件拷到 `/mnt/kda`、5 个对照拷到 `/mnt/kda/cands`，并与本地文件比对 SHA-256。预期最后一行：`VM_UP=READY files=10 sha256 equal`。12 月 19 日的日志（[`vm_run.log`](runs/2026-12-19_kda_decode_h100/vm_run.log)）：

```text
2026-12-19T22:43:29+08:00 P power ProvisioningState/succeeded,PowerState/deallocated
2026-12-19T22:43:29+08:00 P vm start submitted
2026-12-19T22:45:20+08:00 P power ProvisioningState/succeeded,PowerState/running (billing started)
2026-12-19T22:45:30+08:00 P gpu NVIDIA H100 NVL, 620.70.06, 0 MiB, 95830 MiB
2026-12-19T22:45:55+08:00 VM_UP=READY files=10 sha256 equal
```

### 3. 标定评测程序并跑对照

```bash
ssh -p "$KDA_SSH_PORT" "$KDA_SSH" 'cd /mnt/kda && bash run_vm.sh setup && bash run_vm.sh calibrate'
for c in pos_simple neg_C1_torch_math neg_C2_skip_state neg_C3_bf16_state neg_C7_cache; do
  ssh -p "$KDA_SSH_PORT" "$KDA_SSH" "cd /mnt/kda && bash run_vm.sh eval cands/$c.py ctl_$c"
done
```

预期：`SETUP=0`；`CALIBRATE_EXIT=0`，以及一行以 `CALIBRATE OK` 开头、带 fla 中位耗时的输出（12 月 19 日是 35.664 µs）；然后 `pos_simple` 输出 `EVAL PASS`，第一个负对照输出 `EVAL FAIL_C1_STATIC`，另外三个输出 `EVAL FAIL_C2_C3_C5_CORRECTNESS`。`setup` 会建 `/mnt/kda/venv`，从 CUDA 12.8 的源安装 `torch==2.11.0`，按提交 `c93edc2` 从 GitHub 安装 fla，并把 fla 的 `fused_recurrent.py` 拷到 `results/`，与本目录保存的 `results/fla_fused_recurrent.py` 是同一个文件。

### 4. 跑两个写 kernel 的循环

```bash
export KDA_LLM_URL=https://<resource>.openai.azure.com/openai/v1/responses KDA_LLM_MODEL=<deployment> KDA_LLM_KEY=<key>
export KDA_OUT="$PWD/my_run"
python3 scripts/llm_client.py "$KDA_LLM_MODEL"
python3 scripts/run_both.py
```

第一条命令在接入点正常时输出一行带 `"text": "OK"` 的 JSON。`run_both.py` 同时启动两个阶段，两个都停下后输出 `RUN_BOTH_DONE [0, 0]`；`my_run/stage1/loop.log` 和 `my_run/stage2/loop.log` 的最后一行分别是 `STAGE1_DONE` 和 `STAGE2_DONE`，带着最佳的那一轮，12 月 19 日是：

```text
22:56:58 STAGE1_DONE stop=3 rounds without a 1% gain best={'round': 1, 'file': 'r01.py', 't_us': 33.792, 'sol': 0.5541, 'speedup': 1.0554}
22:58:57 STAGE2_DONE stop=3 rounds without a 1% gain best={'round': 3, 'file': 'r03.py', 't_us': 33.648, 'sol': 0.5587, 'speedup': 1.0599}
```

模型每次写出的代码都不一样，所以你的轮次和耗时会和 12 月 19 日的不同；评测程序、容差和停止规则是一样的。

### 5. 重测最佳版、读机器码并重新出图

用 `STAGE*_DONE` 行里每个阶段最佳的那一轮（12 月 19 日是 `s1_r01` 和 `s2_r03`）：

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

每次 `final` 最后输出一行 `FINAL PASS`；12 月 19 日的三行（[`pipeline.log`](runs/2026-12-19_kda_decode_h100/pipeline.log)）：

```text
FINAL PASS {"baseline_us": 35.696, "candidate_us": 33.889, "speedup": 1.0533, "t_sol_us": 26.076, "candidate_pct_of_3.9TBps": 76.9, "baseline_pct_of_3.9TBps": 73.1, "sol_score": 0.5518}
FINAL PASS {"baseline_us": 35.76, "candidate_us": 33.984, "speedup": 1.0523, "t_sol_us": 26.076, "candidate_pct_of_3.9TBps": 76.7, "baseline_pct_of_3.9TBps": 72.9, "sol_score": 0.5505}
FINAL PASS {"baseline_us": 35.808, "candidate_us": 35.856, "speedup": 0.9987, "t_sol_us": 26.076, "candidate_pct_of_3.9TBps": 72.7, "baseline_pct_of_3.9TBps": 72.8, "sol_score": 0.4988}
```

`layers` 输出 `LAYERS=` 和它导出的已编译 kernel 个数（12 月 19 日是 22）。`make_summary.py --run` 为你的运行写出和本章同样结构的汇总，`make_charts.py` 把两张图画到 `my_run/`。用完释放虚拟机：`az vm deallocate -g "$KDA_RG" -n "$KDA_VM"`。

### 某一步停下来时

| 提示 | 含义 | 怎么办 |
|---|---|---|
| `VM_UP=HOLD VM already running and its GPU is busy` | 另有进程在用这块 GPU，`vm_up.sh` 什么都没动 | 等它用完，或者换一台虚拟机 |
| `VM_UP=HOLD ssh not reachable` | 虚拟机在运行、在计费，但 6 分钟内 SSH 没有响应 | 检查 `KDA_SSH_PORT` 的网络规则后重跑 |
| `VM_UP=HOLD hash mismatch: <files>` | 拷过去的文件与本地不一致 | 重跑 `vm_up.sh`，列出的文件会重新拷贝 |
| `SETUP=venv_failed` | `python3 -m venv` 失败 | 在虚拟机上安装 `python3-venv` |
| `SETUP=torch_failed`、`SETUP=fla_failed` | 虚拟机下载不了 PyTorch 或 fla | 放行 `download.pytorch.org` 和 GitHub |
| `CALIBRATE SEMANTICS_MISMATCH` | fla 的结果与参考实现差得太多（输出超过 2%，或状态超过 0.1%） | fla 版本不对，安装提交 `c93edc2` |
| `loop.log` 里出现 `model call failed in round N` | 连续三次调用模型失败 | 用 `python3 scripts/llm_client.py "$KDA_LLM_MODEL"` 检查 `KDA_LLM_URL`、`KDA_LLM_MODEL` 和密钥 |
| `results/lock_clocks_*.log` 里的 `LOCK_EXIT=` 不是 0 | `nvidia-smi -lgc` 需要免密 `sudo` | 重测照常进行，只是没锁频 |
