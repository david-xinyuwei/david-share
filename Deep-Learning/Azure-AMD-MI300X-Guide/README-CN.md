# Azure AMD MI300X 指南：开源模型部署、H200 对比、推理优化与宿主机驱动回归

[![硬件](https://img.shields.io/badge/Hardware-Azure%20ND%20MI300X%20v5%20%C2%B7%208x192GB-0078D4)](#目的)
[![章节](https://img.shields.io/badge/Chapters-4%20MI300X%20studies-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/Work%20dates-2025--04%20to%202026--10-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/Offline%20tests-15%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](readme.md)

## 目的

在 Azure `Standard_ND96isr_MI300X_v5`（8 × AMD Instinct MI300X，单卡 192 GB HBM3，单节点总显存 1,536 GB）上运行开源大模型，团队通常需要依次解决四个问题：如何准备虚拟机环境并部署压测主流大模型、MI300X 相比 NVIDIA H200 在哪类负载占优、三层推理优化在 MI300X 上能带来多大提升，以及如何定位宿主机内核驱动升级导致的集合通信下降。本专题目录整合原有 MI300X 部署指南与三个并入章节，集中回答以下四个问题：

1. 如何在 Azure `Standard_ND96isr_MI300X_v5` 上配置 NVMe RAID0、Docker 与 ROCm，并部署压测 DeepSeek R1 671B（SGLang）、Qwen3-235B-A22B、Qwen 2.5 72B 与 Qwen 2.5 VL 7B（vLLM）？完整迁移指南见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)。
2. 在稠密模型（Llama 8B–405B）与大规模 MoE 模型（DeepSeek-R1 671B）推理中，AMD MI300X 与 NVIDIA H200 各在哪些维度领先，差距哪些来自硬件、哪些来自软件？见 [`MI300X-vs-H200-Inference-Benchmark/`](MI300X-vs-H200-Inference-Benchmark/)。
3. 在 ND MI300X v5 上围绕服务框架、算子内核与 1P1D 分离优化 MiMo-V2.5-Pro，实测可获得多大吞吐增量，独立的双节点 RCCL 检查结果如何？见 [`LLM-Inference-Optimization-on-Azure-GPU-VMs/`](LLM-Inference-Optimization-on-Azure-GPU-VMs/)。
4. 原生升级 VM 操作系统上的 AMDGPU 内核驱动（`6.12.12` 升至 `6.16.13`）及 ROCm/RCCL 后，为何 8 卡 AllReduce 带宽从约 315 GB/s 降至 42 GB/s，而在旧驱动上仅升级容器用户态却未复现该回归？见 [`MI300X-ROCm-Host-Driver-AllReduce-Regression/`](MI300X-ROCm-Host-Driver-AllReduce-Regression/)。

四条路线的核心实测数据见[实现效果](#实现效果)，本地离线测试与复现入口见[操作步骤](#操作步骤)。原根目录完整分步部署命令与日志已原样迁移至 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)，离线校验覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。关于 MI300X 上的 BF16 与 MXFP4 大 MoE 部署及精度验证，另见关联目录 [`Large-MoE-Precision-and-Deployment-Guide`](../Large-MoE-Precision-and-Deployment-Guide/)。

<img src="LLM-Inference-Optimization-on-Azure-GPU-VMs/images/test-topology-cn.png" width="900" alt="双节点 Azure ND MI300X v5 的 1P1D 推理测试拓扑：VM A 运行 TP8 Prefill 服务、路由和压测客户端；VM B 运行 TP8 Decode 服务；KV Cache 通过 8 个 InfiniBand 端口经 Mooncake RDMA 传输。">

图中展示的是第 2 章使用的双节点 Azure ND MI300X v5 1P1D 服务与测量拓扑（VM A 运行 TP8 Prefill 服务、路由和压测客户端；VM B 运行 TP8 Decode 服务；Mooncake RDMA 通过 8 个 InfiniBand 端口传输 KV Cache）。该图是作者通过 [`tools/draw_diagrams.py`](LLM-Inference-Optimization-on-Azure-GPU-VMs/tools/draw_diagrams.py) 绘制的原创解释图（图源台账见 [`images/SOURCES.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/images/SOURCES.json)），不是实时运行遥测截图。

开始之前要知道 4 点：

- **并入章节与时间线：** `MI300X-vs-H200-Inference-Benchmark/`、`LLM-Inference-Optimization-on-Azure-GPU-VMs/` 与 `MI300X-ROCm-Host-Driver-AllReduce-Regression/` 在 2026-12-07 之前均为独立项目，合并后保留各自原有 README、脚本、证据与日期。工作时间跨度为：根目录指南唯一带日期的容器日志 2025-04-01（[docs/GUIDE_CN.md](docs/GUIDE_CN.md)；其余运行日期未记录；本仓库可见最早提交 2026-06-15）、MI300X 与 H200 对比 2026-04-27、MiMo-V2.5-Pro 优化与 RCCL 实测 2026-09-27 至 2026-10-17（加入其证据的 commit `13de5572` 与 `28a790fa` 的日期，运行日期未记录）、宿主机驱动 AllReduce 回归调查 2026-10-12。
- **软件版本快照：** [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 中的镜像标签（`ubuntu-hpc:2204-rocm:22.04.2025030701`、`rocm/sgl-dev:upstream_20250312_v1`、`rocm/vllm-dev:nightly_main_20250423`）以及第 1 章引用的 Azure 稠密模型基准（`ROCm 6.8.5`）反映对应记录日期的软件栈；生产选型前应在最新 ROCm、SGLang 与 vLLM 版本上重新实测。
- **测量口径边界：** 第 1、3、4 项来自 Azure `Standard_ND96isr_MI300X_v5` 实测（第 3 项仅做 MI300X 自身前后对比，其中吞吐运行开启了固定 MTP 接受长度 3、FP8 KV 和 INT8 Quick Reduce）；第 2 项汇总公开的 Azure AI Benchmarking Guide、dstack 第三方及 AMD 公开数据，MoE 部分存在引擎不对称（MI300X 用 vLLM、H200 用 TRT-LLM）。
- **驱动回归安全边界：** 第 4 项是针对 AMDGPU `6.16.13`（AMDGPU 30.30.4）的可复现调查案例，不是生产升级建议；未采集 Azure 物理宿主机 GIM/固件信息，且单退驱动的恢复实验尚未执行。

## 实现效果

按工作的先后顺序，4 个结果：

1. [Azure ND MI300X v5 部署与开源模型压测](#结果-1azure-nd-mi300x-v5-部署与开源模型压测)：在 8 × MI300X 上，SGLang 运行 DeepSeek R1 671B 在 300 并发下达到 `2771.4` tok/s（Focused，平均 TTFT `2031.1` ms）、`2351.2` tok/s（Analysis）与 `1652.3` tok/s（Reasoning）；vLLM 运行 Qwen3-235B-A22B 在 256 并发下达到 `3554.4601` output tok/s（总吞吐 `5428.2653` tok/s，平均 TTFT `1.4027` s）；Qwen 2.5 VL 7B 单卡 1024/1024 平均延迟 `6.52` s。
2. [MI300X 与 H200 的 Dense 和 MoE 推理对比](#结果-2mi300x-与-h200-的-dense-和-moe-推理对比)：在 Llama 8B–405B 稠密模型上（Azure vLLM FP8），H200 领先 MI300X，MI300X 的吞吐比 H200 低 `24%` 至 `39%`（8 GB AllReduce 为 `480.9` 对 `316.8` GB/s，差距 `+52%`）；在 DeepSeek-R1 671B 在线推理上（dstack，vLLM 对 TRT-LLM），MI300X 以 `4,574` 对 `4,176` tok/s 领先 `+10%`，依托 `1,536` 对 `1,128` GB 单节点显存（`+36%`）。
3. [MiMo-V2.5-Pro 三层推理优化与双节点 RCCL](#结果-3mimo-v25-pro-三层推理优化与双节点-rccl)：在 ND MI300X v5 上，CK FP8 GEMM 与 unified verify 使 64K/1K batch 16 解码从 `743` 升至 `934` tok/s（`+25.65%`，A/B N=2）；调优 fused-MoE 表使 1P1D 8K prefill 从 `16,716` 升至 `20,781` tok/s（`+24.32%`），8K/1K C=128 解码从 `2,209` 升至 `2,487` tok/s（`+12.56%`）；双节点 RCCL 宿主机均值 `354.57` GB/s（16 GiB 为 `361.31` GB/s），Moby 容器均值 `359.24` GB/s（16 GiB 为 `364.28` GB/s）。
4. [宿主机驱动原生升级后的 AllReduce 性能回归](#结果-4宿主机驱动原生升级后的-allreduce-性能回归)：将 VM 操作系统 AMDGPU 驱动从 `6.12.12`（ROCm `6.4.4`、RCCL `2.22.3`）升至 `6.16.13`（ROCm `7.2.4`、RCCL `2.27.7`）后，1 GiB out-of-place 8 卡 AllReduce `busbw` 从 `314.60` 降至 `41.78` GB/s（单进程下降 `86.72%`）、从 `314.81` 降至 `41.74` GB/s（8 MPI 进程下降 `86.74%`）；而在旧驱动 `6.12.12` 上运行 ROCm `7.2.4` / RCCL `2.27.7` 容器仍保持 `321.67` GB/s（旧用户态容器跑在 `6.16.13` 上降为 `37.44` GB/s）。

数据来源：结果 1 来自在 Azure `westus` 的 `Standard_ND96isr_MI300X_v5` 实测，完整记录在 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)，其中唯一带日期的日志是 2025-04-01，其余运行日期未记录（仓库可见最早提交 2026-06-15）。结果 2 来自 2026-04-27 整理的 Azure AI Benchmarking Guide、dstack 与 AMD 公开数据，见 [`MI300X-vs-H200-Inference-Benchmark/README-CN.md`](MI300X-vs-H200-Inference-Benchmark/README-CN.md)。结果 3 来自 ND MI300X v5 实测，其证据于 2026-09-27（`13de5572`）至 2026-10-17（`28a790fa`）提交，见 [`LLM-Inference-Optimization-on-Azure-GPU-VMs/README_CN.md`](LLM-Inference-Optimization-on-Azure-GPU-VMs/README_CN.md)、[`evidence/measurements.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/measurements.json)、[`evidence/raw/ab-64k-bs16.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/raw/ab-64k-bs16.json) 与 [`evidence/rccl/runs.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/rccl/runs.json)。结果 4 来自 2026-10-12 在 `westus` 执行的宿主机驱动升级排查，见 [`MI300X-ROCm-Host-Driver-AllReduce-Regression/README_CN.md`](MI300X-ROCm-Host-Driver-AllReduce-Regression/README_CN.md)、[`data/native-summary.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/native-summary.json)、[`data/comparison.csv`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/comparison.csv) 与 [`data/kernel-symptom-counts.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/kernel-symptom-counts.json)。

### 结果 1：Azure ND MI300X v5 部署与开源模型压测

在 `Standard_ND96isr_MI300X_v5`（`ubuntu-hpc:2204-rocm:22.04.2025030701`、8 盘 NVMe RAID0 `/mnt/resource_nvme`、Docker `28.1.1`）上，[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 记录了四个开源模型的部署与压测结果：

| 模型与引擎 | 压测负载与并发 | 输出或总吞吐 | 延迟 / TTFT | 口径说明 |
|---|---|---|---|---|
| DeepSeek R1 671B（SGLang，TP=8） | 自定义对话脚本，300 并发（Focused / Analysis / Reasoning） | `2771.4` / `2351.2` / `1652.3` total tok/s | 平均 TTFT `2031.1` / `1055.4` / `1075.9` ms | `rocm/sgl-dev:upstream_20250312_v1`；每场景完成 300 条请求 |
| DeepSeek R1 671B（SGLang，TP=8） | EvalScope `longalpaca`，300 并发（2000 条 150 输出 / 400 条 1024 输出） | `157.1702` / `802.8203` output tok/s（总计 `8428.545` / `6399.2207`） | 平均 TTFT `192.1444` / `177.9161` s | 平均输入 `7894.0285` / `7138.2275` tokens；0 失败 |
| Qwen3-235B-A22B（vLLM，TP=8，FP16） | EvalScope random，256 并发，1024 请求（64 输入 / 64–128 输出） | `3554.4601` output tok/s（总计 `5428.2653`，`27.8689` req/s） | 平均 TTFT `1.4027` s，平均 TPOT `0.0604` s | `rocm/vllm-dev:nightly_main_20250423`；单并发思考模式 `43.2` tok/s |
| Qwen 2.5 72B Instruct（vLLM V1，TP=8，BF16） | EvalScope `longalpaca`，300 并发，2000 请求（1024 输出） | `934.5808` output tok/s（总计 `8392.5007`） | 平均 TTFT `128.5064` s | 自建镜像 `vllm:rocm6.3.1_v1`（耗时 823.5 s）；自定义脚本最高 `253.7` tok/s |
| Qwen 2.5 VL 7B（vLLM，TP=1，FP16） | `benchmark_latency.py`，batch 1，1024 输入 / 1024 输出 | Prompt `204.8` tok/s，生成 `156.6` tok/s | 平均延迟 `6.52` s（p99 `6.53` s） | 单卡 MI300X（`rocm/vllm-dev:main`，`vLLM 0.7.4.dev388`） |

摘自 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 的 SGLang DeepSeek R1 671B 启动就绪与 Focused 300 并发实测输出：

```text
[2025-04-01 03:42:15] The server is fired up and ready to roll!
==== DeepSeek-R1 Benchmark ====
Scenario        : focused
Completed req   : 300
TTFT ms         : avg=2031.1 | p50=2030.8 | p90=2038.1 | p99=2042.3
Total tokens/s  : 2771.4
```

边界说明：该 SGLang 容器当时不支持 `--enable-torch-compile`；自定义 C3 压测原始结果文件（`results1.txt`、`results2.txt`）以及低并发截图（`images/2.jpg`–`4.jpg`）未收录在仓库中。

### 结果 2：MI300X 与 H200 的 Dense 和 MoE 推理对比

[`MI300X-vs-H200-Inference-Benchmark/README-CN.md`](MI300X-vs-H200-Inference-Benchmark/README-CN.md)（2026-04-27）对比了硬件规格、微观基准、Llama 8B–405B 稠密模型以及 DeepSeek-R1 671B MoE 推理表现：

| 对比维度 | AMD MI300X（8 卡节点） | NVIDIA H200（8 卡节点） | 相对差异 | 来源与条件 |
|---|---|---|---|---|
| HBM 容量与带宽 | `1,536` GB（单卡 `192` GB），`5.3` TB/s | `1,128` GB（单卡 `141` GB），`4.8` TB/s | MI300X 容量 `+36%`，带宽 `+10%` | 厂商官方规格表 |
| 8 GB AllReduce 与 FP8 GEMM 4K | `316.8` GB/s，`1,085` TF | `480.9` GB/s，`1,249` TF | H200 AllReduce 领先 `+52%`，GEMM 利用率更高 | Azure AI Benchmarking Guide |
| Dense 模型 Llama 8B–405B（vLLM FP8） | 全部 12 组 ISL/OSL 均较低（如 405B 2048/2048：`1,840` tok/s） | 全部 12 组均领先（如 405B 2048/2048：`3,014` tok/s） | MI300X 相对 H200 为 `-24%` 至 `-39%` | Azure AI Benchmarking Guide（MI300X ROCm 6.8.5 对 H200 CUDA 12.8） |
| MoE 模型 DeepSeek-R1 671B FP8 在线推理 | `4,574` tok/s（vLLM） | `4,176` tok/s（TRT-LLM） | MI300X 领先 `+10%` | dstack 第三方（3,200 输入 / 800 输出；离线吞吐 H200 SGLang 达 `6,311` tok/s） |
| Azure 参考价格背景（2026） | 约 $27/hr（R1 在线 `169` tok/s/$） | 约 $36/hr（R1 在线 `116` tok/s/$） | MI300X 在 R1 在线性价比高 `+46%` | 实际价格随区域与承诺方案变化 |

边界说明：第 1 章汇总公开基准而非本目录新测数据；Azure MI300X 稠密模型数据（`ROCm 6.8.5`）采集早于 H200 数据，且 dstack 的 MoE 对比使用了不同推理引擎（`vLLM` 对 `TRT-LLM`）。

### 结果 3：MiMo-V2.5-Pro 三层推理优化与双节点 RCCL

[`LLM-Inference-Optimization-on-Azure-GPU-VMs/README_CN.md`](LLM-Inference-Optimization-on-Azure-GPU-VMs/README_CN.md) 拆解了 MiMo-V2.5-Pro 在 ND MI300X v5 上的框架、算子内核与 PD 分离优化增量，并附带独立的双节点 RCCL 通信基准：

| 实验与负载 | 优化前 → 优化后（或路径） | 变化幅度或实测值 | 证据文件与边界 |
|---|---|---|---|
| CK FP8 GEMM + unified verify（64K/1K 解码，batch 16，单机） | `743` → `934` tok/s（精确均值 `743.12` → `933.75`） | `+25.65%`（折算 TPOT `21.53` → `17.14` ms） | [`ab-64k-bs16.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/raw/ab-64k-bs16.json)；两开关同时切换，A/B N=2，固定 MTP 3 |
| 形状调优 fused-MoE 表（8K prefill，C=4，1P1D） | `16,716` → `20,781` tok/s | `+24.32%`（TTFT `-15.15%`） | [`measurements.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/measurements.json)；阶段对比 N=1（`sammysun0711/aiter@d725746`） |
| 形状调优 fused-MoE 表（8K/1K 解码，C=128，1P1D） | `2,209` → `2,487` tok/s | `+12.56%` | [`measurements.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/measurements.json)；阶段对比 N=1，开启 FP8 KV 与 INT8 Quick Reduce |
| 双节点 RCCL AllReduce（16 卡，1 GiB–16 GiB，`-c 0`） | 宿主机 ROCm `6.4.4` / RCCL `2.22.3` 对 Moby ROCm `7.2.0` / RCCL `2.27.7` | 宿主机均值 `354.57` GB/s（16 GiB `361.31`）；Moby 均值 `359.24` GB/s（16 GiB `364.28`） | [`evidence/rccl/runs.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/rccl/runs.json)；独立 `-c 1` 校验 `345.307` GB/s PASS，无 IB 退回 Socket 为 `11.3114` GB/s |

边界说明：所有吞吐百分比均为 MI300X 自身前后对比；不同软件栈和负载的单项增益不能直接相乘。开启 FP8 KV 时的准确率、长期稳定性以及重打包推理/RCCL 镜像的实机 GPU 运行不在本章实测范围内。

### 结果 4：宿主机驱动原生升级后的 AllReduce 性能回归

在一台 Azure `westus` 的 `Standard_ND96isr_MI300X_v5` 虚拟机上（Ubuntu 24.04、内核 `6.8.0-1067-azure`、Open MPI `4.1.7rc1`、8 张 `SPX / NPS1` 分区 VF GPU、`rccl-tests` 提交 `1284e5da11f7904e8a6efd902b9de52253785bd0`），[`MI300X-ROCm-Host-Driver-AllReduce-Regression/README_CN.md`](MI300X-ROCm-Host-Driver-AllReduce-Regression/README_CN.md) 对比了四种 VM/容器驱动组合下的 1 GiB out-of-place AllReduce `busbw`（数据校验全部 `#wrong = 0`）：

| 配置 | VM 内安装的用户态 | 容器内安装的用户态 | 测试位置 | 实际加载的 AMDGPU 驱动 | 1 GiB `busbw`（GB/s） |
|---|---|---|---|---|---:|
| 1（原生基线） | ROCm `6.4.4` / RCCL `2.22.3` | 无容器 | VM 操作系统原生 | `6.12.12`（VM） | `314.60`（单进程） / `314.81`（8 MPI） |
| 2（容器对照） | ROCm `6.4.4` / RCCL `2.22.3` | ROCm `7.2.4` / RCCL `2.27.7` | 容器内 | `6.12.12`（共享 VM 驱动） | `321.67`（三轮中位数） |
| 3（原生升级后） | ROCm `7.2.4` / RCCL `2.27.7` | 无容器 | VM 操作系统原生（重启后） | `6.16.13`（VM） | `41.78`（`-86.72%`） / `41.74`（`-86.74%`） |
| 4（驱动隔离） | ROCm `7.2.4` / RCCL `2.27.7` | ROCm `6.4.4` / RCCL `2.22.3` | 容器内 | `6.16.13`（共享 VM 驱动） | `37.44`（单轮诊断） |

相关内核启动症状仅在激活 AMDGPU `6.16.13` 后出现（旧驱动启动日志为 `0/0/0`，新驱动启动日志为 `4 / 4 / 8` 次，见 [`kernel-symptom-counts.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/kernel-symptom-counts.json)）：

```text
psp gfx command INVOKE_CMD(0x3) failed and response status is (0xFFFF000F)
index 8 is out of range for type 'xgmi_connected_port_num [8]'
psp_xgmi_get_topology_info
amdgpu_xgmi_add_device
```

边界说明：上述四种组合均在 AMD 公开兼容矩阵内；物理宿主机 GIM/固件版本未采集，确切内核代码根因尚待确认，单退驱动的 A/B/A 恢复尚未实测。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 步：根目录的 15 项离线测试 | 本地电脑（Windows，Python 3.13），不需要 GPU 和网络 | 1 秒以内（0.26 s） | 不产生 Azure 费用 |
| 第 2 步：各章离线校验（110 项和 17 项单元测试，另有 6 项检查） | 本地电脑（Windows，Python 3.13），不需要 GPU 和网络 | 20 秒以内（15.7 s） | 不产生 Azure 费用 |
| 结果 1：建虚拟机和配置环境、启动四个模型、运行自定义对话脚本和 Qwen 2.5 VL 7B 延迟测试 | 1 台 `Standard_ND96isr_MI300X_v5`（8 × MI300X），Spot 优先级，`westus` | 未记录 | 每小时 62.853 美元（West US） |
| 结果 1：DeepSeek R1 671B，3 次 EvalScope `longalpaca` 压测 | 同一台虚拟机 | 2,815.5 s（46.9 分钟） | 49.16 美元 |
| 结果 1：Qwen3-235B-A22B，1 次 EvalScope `random` 压测和 1 次思考模式请求 | 同一台虚拟机 | 187.1 s（36.7 s + 150.4 s） | 3.27 美元 |
| 结果 1：Qwen 2.5 72B，构建 `vllm:rocm6.3.1_v1` 镜像 | 同一台虚拟机 | 823.5 s（13.7 分钟） | 14.38 美元 |
| 结果 1：Qwen 2.5 72B，3 次 EvalScope `longalpaca` 压测 | 同一台虚拟机 | 5,577.7 s（93.0 分钟） | 97.38 美元 |
| 结果 2：MI300X 与 H200 对比 | 本目录没有运行，使用公开数据 | 未记录 | 不产生 Azure 费用 |
| 结果 3：CK FP8 GEMM + unified verify A/B，64K/1K 解码，batch 16 | 1 台 Azure ND MI300X v5 虚拟机（8 × MI300X）；区域未记录 | 未记录 | 每小时 48.00 美元（East US 2） |
| 结果 3：调优 fused-MoE 表的阶段对比，1P1D，前后两组（解码 C=16 至 C=128，prefill 8K 至 256K，C=4） | 2 台 Azure ND MI300X v5 虚拟机；区域未记录 | 日志记录的压测时间 1,468.7 s（24.5 分钟） | 两台共 39.17 美元（East US 2） |
| 结果 3：双节点 RCCL AllReduce，宿主机和 Moby 容器 | 2 台 `Standard_ND96isr_MI300X_v5`；区域未记录 | 未记录 | 两台每小时 96.00 美元（East US 2） |
| 结果 4：旧驱动 6.12.12 上的配置 2 容器对照和 ROCm 6.4.4 镜像，6 轮 | 1 台 `Standard_ND96isr_MI300X_v5`，`westus` | 196 s（11:08:15 至 11:11:31） | 3.42 美元 |
| 结果 4：配置 1 原生基线，6 轮 | 同一台虚拟机 | 239 s（14:05:00 至 14:08:59） | 4.17 美元 |
| 结果 4：升级驱动和 ROCm、重启、准备升级后的测试 | 同一台虚拟机 | 1,968 s（32.8 分钟，14:08:59 至 14:41:47） | 34.36 美元 |
| 结果 4：配置 3 原生升级后，6 轮 | 同一台虚拟机 | 299 s（14:41:47 至 14:46:46） | 5.22 美元 |
| 结果 4：新驱动 6.16.13 上的配置 4 驱动隔离和 ROCm 7.2.4 镜像，2 轮 | 同一台虚拟机 | 62 s（14:47:35 至 14:48:37） | 1.08 美元 |

数据来源：第 1 步和第 2 步在 2026 年 12 月 9 日用 Windows 上的 Python 3.13.17 运行，耗时是[操作步骤](#操作步骤)中所列命令的实际用时。结果 1 的耗时取自 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 中 7 份 EvalScope 汇总的 `Time taken for tests (s)` 行、思考模式请求的 `TIME_TOTAL` 行和 `Building 823.5s` 行；GUIDE 写 DeepSeek R1 启动大约需要 5 分钟，但没有日志，所以启动不计价。结果 3 阶段对比的耗时是 [`evidence/runs.json`](LLM-Inference-Optimization-on-Azure-GPU-VMs/evidence/runs.json) 为这两个阶段列出的 9 份原始日志中 `Benchmark duration (s)` 的合计（优化前 757.9 s，优化后 710.8 s）；该章写了虚拟机系列，没有写区域，而 `Standard_ND96isr_MI300X_v5` 在 East US 没有目录价，所以按 East US 2 的价格计算。A/B 和 RCCL 的日志只记录了吞吐和带宽，没有记录运行时间。结果 4 的耗时取自 [`data/evidence-manifest.json`](MI300X-ROCm-Host-Driver-AllReduce-Regression/data/evidence-manifest.json) 列出的 20 个运行文件中的 `start_time` 和 `end_time`，日期都是 2026-10-12（未记录时区）；容器对照和原生基线之间的 2 小时 53 分钟，该章没有说明，也不计价。价格是 Azure Retail Prices API 在 2026 年 12 月 8 日读取的 Linux 按需（pay-as-you-go）目录价：`Standard_ND96isr_MI300X_v5` 在 West US 每小时 62.853 美元，在 East US 2 每小时 48.00 美元。结果 2 中的约 $27/hr 来自第 1 章的 2026 年价格背景，不是这个 API 的价格。GUIDE 中的虚拟机用 `--priority Spot --max-price -1` 创建，这样的 Spot 虚拟机收费不会超过按需价格；本目录没有记录 Spot 价格，所以结果 1 的费用是上限。以上费用不包括存储（系统盘、NVMe 数据、快照）、网络、镜像和模型下载，以及记录的运行之间的虚拟机时间。

## 操作步骤

开通 Azure MI300X GPU 虚拟机之前，先在本地 CPU 检出本专题目录并运行离线校验套件。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地电脑 | 稀疏检出本专题目录并运行 15 项根目录离线测试 | `git clone --filter=blob:none --sparse ...`、`python -m unittest discover -s tests -v` | 10 秒以内 |
| 2 | 本地电脑 | 运行第 2 章与第 3 章的离线证据校验与单元测试 | `python tools/build_evidence.py --check`、`python tools/verify_case.py --check` | 20 秒以内 |
| 3 | Azure ND MI300X v5 虚拟机 | 配置 NVMe RAID0、Docker 与 ROCm 并部署 DeepSeek R1 671B / Qwen3-235B-A22B / Qwen 2.5 | `az vm create ...`、`docker run ...`（见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)） | DeepSeek R1 启动约 5 分钟；建机用时未记录 |
| 4 | 1 或 2 台 Azure ND MI300X v5 虚拟机 | 构建固定版 MiMo-V2.5-Pro 栈、渲染启动脚本或运行双节点 RCCL | `python3 tools/render_launch.py ...`、`bash docker/run-role.sh ...` | 未记录 |
| 5 | 一次性 Azure ND MI300X v5 测试机 | 先跑配置 2 容器对照，再复现原生 AMDGPU `6.12.12` → `6.16.13` 升级 | `sudo -E bash scripts/run_container.sh ...`、`sudo -E bash scripts/run_native.sh before ...` | 未记录（重启后 GPU 初始化耗时数分钟） |

前置条件：

- **离线检查（第 1–2 步）：** Python 3.10+（根目录测试与第 3 章仅需标准库；第 2 章 CI 支持 Linux 与 Windows 上的 Python 3.10/3.12，Windows 上跳过 5 项 bash 检查）及 Git，无需 Azure 登录、凭据或 GPU。
- **模型部署与优化（第 3–4 步）：** 单机推理需 1 台 `Standard_ND96isr_MI300X_v5` 虚拟机（1P1D 或双节点 RCCL 需 2 台带 8 个活动 InfiniBand 端口的虚拟机）、Azure CLI、带 BuildKit 的 Docker，以及模型权重访问权限（受限模型需 `HUGGING_FACE_HUB_TOKEN`）。
- **宿主机驱动回归案例（第 5 步）：** 1 台从 AMDGPU `6.12.12` / ROCm `6.4.4` / RCCL `2.22.3` 起步的一次性 Ubuntu 24.04 `Standard_ND96isr_MI300X_v5` 测试机、安装 `6.16.13` 前已验证状态为 `Succeeded` 的 Azure 系统盘快照，以及已验证的 SSH 恢复通道。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Azure-AMD-MI300X-Guide Deep-Learning/Large-MoE-Precision-and-Deployment-Guide
cd Deep-Learning/Azure-AMD-MI300X-Guide
python -m unittest discover -s tests -v
```

预期输出（在 Windows Python 3.13 下无 GPU/无网络实测）：

```text
Ran 15 tests in 0.05s

OK
```

### 2. 运行章节离线校验套件

```bash
cd LLM-Inference-Optimization-on-Azure-GPU-VMs
python -m unittest discover -s tests -v
python tools/build_evidence.py --check
python tools/build_readme.py --check
python tools/draw_diagrams.py --check
python tools/check_repo.py
python tools/render_launch.py --list

cd ../MI300X-ROCm-Host-Driver-AllReduce-Regression
python tools/verify_case.py --check
python -m unittest discover -s tests -v
```

预期关键汇总输出：

```text
Ran 110 tests ... OK (skipped=5 on Windows)
PASS evidence/measurements.json is current
PASS 49 generated blocks are current across 12 README and docs pages
PASS 6 images match images/SOURCES.json
PASS README and docs/ structure, execution paths, links, bilingual numbers and public-content guards
PASS: 12 native runs / 264 phase measurements / 44 comparison rows / bilingual tables
Ran 17 tests ... OK
```

### 3. 在 ND MI300X v5 上部署与压测开源模型

完整的 NVMe RAID0（`/dev/md128` → `/mnt/resource_nvme`）、Docker `data-root` 与多模型压测命令见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)。以下建机与 SGLang 启动 DeepSeek R1 671B 核心命令取自 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)：

```bash
az vm create --name <VMNAME> --resource-group <RESOURCE_GROUP_NAME> --location <REGION> \
  --image microsoft-dsvm:ubuntu-hpc:2204-rocm:22.04.2025030701 \
  --size Standard_ND96isr_MI300X_v5 --security-type Standard \
  --priority Spot --max-price -1 --eviction-policy Deallocate \
  --os-disk-size-gb 256 --os-disk-delete-option Delete \
  --admin-username azureadmin --authentication-type password --admin-password <YOUR_PASSWORD>

docker pull rocm/sgl-dev:upstream_20250312_v1
docker run \
  --device=/dev/kfd --device=/dev/dri --security-opt seccomp=unconfined \
  --cap-add=SYS_PTRACE --group-add video --privileged \
  --shm-size 128g --ipc=host -p 30000:30000 \
  -v /mnt/resource_nvme:/mnt/resource_nvme -e HF_HOME=/mnt/resource_nvme/hf_cache \
  -e HSA_NO_SCRATCH_RECLAIM=1 -e GPU_FORCE_BLIT_COPY_SIZE=64 -e DEBUG_HIP_BLOCK_SYN=1024 \
  rocm/sgl-dev:upstream_20250312_v1 \
  python3 -m sglang.launch_server --model deepseek-ai/DeepSeek-R1 --tp 8 --trust-remote-code --chunked-prefill-size 131072 --host 0.0.0.0
```

预期就绪输出（权重加载约需 5 分钟，随后执行 `curl http://localhost:30000/get_model_info`）：

```text
The server is fired up and ready to roll!
{"model_path":"deepseek-ai/DeepSeek-R1","tokenizer_path":"deepseek-ai/DeepSeek-R1","is_generation":true}
```

### 4. 按需进入优化或宿主机驱动回归章节

需要 MiMo-V2.5-Pro 推理优化启动配置与可选双节点 RCCL 测试，请按 [`LLM-Inference-Optimization-on-Azure-GPU-VMs/README_CN.md`](LLM-Inference-Optimization-on-Azure-GPU-VMs/README_CN.md) 执行；需要复现宿主机驱动回归案例（在任何 VM 驱动升级前先运行配置 2 容器对照），请按 [`MI300X-ROCm-Host-Driver-AllReduce-Regression/README_CN.md`](MI300X-ROCm-Host-Driver-AllReduce-Regression/README_CN.md) 执行：

```bash
# 第 2 章：生成单机推理启动脚本（在 LLM-Inference-Optimization-on-Azure-GPU-VMs/ 内运行）
mkdir -p run
python3 tools/render_launch.py --profile rocm-mi300x-single --role server > run/server.sh
bash docker/run-role.sh server run/server.sh

# 第 3 章：先跑配置 2 容器对照，再跑原生基线（在 MI300X-ROCm-Host-Driver-AllReduce-Regression/ 内运行）
sudo -E bash scripts/run_container.sh "$PWD/local-runs/container-control"
sudo -E bash scripts/run_native.sh before "$PWD/local-runs/native-ab"
```

各章记录的成功标记：第 2 章服务就绪出现 `READY` 且 `/server_info` 正常返回；第 3 章分别输出 `CONFIGURATION_2_CONTAINER_TEST_PASS_VM_DRIVER_UNCHANGED` 与 `NATIVE_PHASE_BENCHMARK_PASS`。

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| `Cannot connect to the Docker daemon` | 在 VM 宿主机上运行 `systemctl enable --now docker`。 |
| `docker: unknown server OS:` | 在容器内部误执行了 `docker`，先 `exit` 退回宿主机。 |
| `rocm-smi: command not found` | 在 VM 上补全 ROCm 6.3 安装并重启。 |
| `ModuleNotFoundError: qwen2_5_vl` | 安装 `pip install -U 'vllm[rocm]' flash-attn-rocm`。 |
| 模型下载返回 `401/404` | 设置 `HUGGING_FACE_HUB_TOKEN`，并核对 Hugging Face 模型仓库拼写。 |
| `RuntimeError: ... backend not supported`（flash-attn） | 执行 `pip install --force-reinstall flash-attn-rocm==2.5.6 xformers`，或临时设置 `export VLLM_ATTEN_BACKEND=torch`。 |
| 压测过程出现 GPU OOM | 调低 `--batch-size` 或降低 `--gpu-memory-utilization`。 |
| SGLang 在 MI300X 上使用 `--enable-torch-compile` 报错 | 移除 `--enable-torch-compile`；2025 年 4 月记录的 MI300X SGLang 镜像尚不支持该参数。 |
| 第 2 章容器在 `READY` 前退出，或 RCCL `check` 显示约 11.31 GB/s Socket 回退 | 直接检查容器日志，不要无限等待；RCCL 场景下核对 `ibv_devinfo -l`、`show_gids` 的有效 GID 与 IB 设备映射。 |
| 第 3 章系统盘快照失败，或 AllReduce 降至约 42 GB/s 并出现 `psp_xgmi_get_topology_info` / `INVOKE_CMD(0x3) failed` | 快照失败时严禁安装新驱动；若复现低带宽，在改动任何版本前先采集 `/sys/module/amdgpu/version`、`ldd` / `librccl.so.1`、`journalctl -k -b` 及单独的 `NCCL_DEBUG=INFO` 运行，且不要为了重启而 deallocate Spot GPU 虚拟机。 |
