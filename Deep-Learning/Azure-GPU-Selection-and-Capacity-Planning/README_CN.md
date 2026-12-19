# Azure NVIDIA GPU 选型、显存估算与容量规划

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD)
[![Scope: H100 · H200 · A100 · RTX PRO 6000 · A10](https://img.shields.io/badge/GPUs-H100%20%7C%20H200%20%7C%20A100%20%7C%20RTX%20PRO%206000%20%7C%20A10-76B900)](#实现效果)
[![Chapters: 5](https://img.shields.io/badge/Chapters-5-2E7D32)](#目的)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

作者：魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer · [English](README.md)

## 目的

在 Azure 上为开源大模型选配 NVIDIA GPU 虚拟机之前，通常要连续回答三个问题：哪种 GPU 架构和机型具备所需硬件单元与数值精度、模型权重与 KV Cache 占用多少显存、在给定延迟和吞吐目标下需要几张卡以及哪种并行方案。本专题将这三章合并到同一目录，第四章把同样的选型和容量问题用到实时机器人仿真上，第五章用到端到端智驾模型的训练上：

1. 在 H100 NVL（94 GB HBM3）、A100 PCIe（80 GB HBM2e）、RTX PRO 6000 Blackwell Server Edition（96 GB GDDR7）和 A10（24 GB GDDR6）之间如何选型，Blackwell 上 FP8 实测提速多少？见 [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/)。
2. 给定模型、工作负载形态和延迟 SLO，如何用 NVIDIA AIConfigurator 在 CPU 离线环境下生成可复现的 ND/NC H100 与 H200 容量排序？见 [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/)。
3. 在开通虚拟机前，如何通过 CLI、Streamlit 页面或 Notebook 估算 FP32、FP16、INT8、INT4 下的推理与训练显存开销？见 [LLM-Memory-Estimation](LLM-Memory-Estimation/)。
4. 用 NVIDIA Isaac Sim 做实时机器人仿真的实现与资源评估：30 FPS 这条线的含义、Isaac Sim 用 NCv6 的 RTX PRO 6000 而不用 H100 的原因，以及一台 Azure GPU 虚拟机能实时带几台机器人。见 [Isaac-Sim-Real-Time-Simulation-on-NCv6](Isaac-Sim-Real-Time-Simulation-on-NCv6/)。
5. 训练 UniAD 这类端到端智驾模型：用一个 4 像素的例子在 CPU 上跑通 DDP 和张量并行，讲清它们各交换什么、哪些运算在哪张卡上受显存带宽限制，以及按规格选 A100、H100 还是 H200。见 [Driving-Model-Training-Memory-Bandwidth-and-DDP](Driving-Model-Training-Memory-Bandwidth-and-DDP/)。

直接查看各章核心数据请跳至 [实现效果](#实现效果)，本地运行校验与估算脚本请跳至 [操作步骤](#操作步骤)。Azure 上的 AMD Instinct GPU 指南见 [Azure-AMD-MI300X-Guide](../Azure-AMD-MI300X-Guide/)。

<img src="OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/images/configuration-problem.png" width="900" alt="容量规划是一次带约束的搜索：模型、工作负载、服务目标和平台一起进入配置搜索，搜索检查显存可行性、服务模式与并行方式、batch、worker 与副本形态，并预测延迟和吞吐，最后输出 GPU 容量、拓扑和排好序的候选配置。">

图里画的是：把 GPU 选型当成一次带约束的搜索，图的标题是“Capacity is a constrained search, not a model lookup”（容量是带约束的搜索，不是按模型查表）。左边四组输入要一起固定：模型（架构与精度，上下文与 KV Cache 行为）、工作负载（ISL、OSL 与 prefix；请求速率、并发与突发）、服务目标（TTFT、TPOT 与延迟；goodput 与错误上限）和平台（GPU、拓扑与推理后端）。中间的配置搜索检查显存能否放下、服务模式与并行方式、batch、worker 与副本形态，预测延迟和吞吐，再按声明的约束给候选排序。右边输出 GPU 容量（建模得到的最小规模，加上明确的余量）、拓扑（Aggregated 或 Disaggregated 服务；TP、PP、DP 与 EP），以及带预测指标和生成配置的候选。本目录里，第 1 章讲平台和精度怎么选，第 3 章用公式估算显存，第 2 章用 NVIDIA AIConfigurator 跑完整个搜索。这是原创的解释图。第 2 章把它用作图 1。

开始之前要知道 3 点：

- 第 1 至 3 章在 2026-12-07 之前是独立项目，移入时保留原有 README、脚本、证据与日期（第 4、5 章分别是 2026-12-18 和 2026-12-19 为本目录写的）；软件版本与机型状态以各章记录时间为准（从 [benchmark.py](NC-RTX-Pro-6000V6-BSE-Benchmark/benchmark.py) 的 2025-12 到[第 2 章运行日志](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/01-support.log)的 2026-08；第 3 章未记录日期）。
- 第 1 章为 Azure GPU 虚拟机实测基准（如 2026-01-04 的 RTX PRO 6000 BSE FP8 对比 BF16）；第 2 章为 NVIDIA AIConfigurator 0.11.0 在 CPU `SILICON` 模式下的离线建模预测，未启动在线推理服务；第 3 章为公式估算工具；第 4 章用算术和实测方案讲清 NVIDIA 的 Isaac Sim 文档、源码和基准数据，没有跑过 Isaac Sim；第 5 章在 CPU 上跑一个小的训练和推理例子，再按英伟达规格和 UniAD 的文档、代码、权重文件算显存和显存带宽，没有用 GPU。
- 显存和容量结果会随量化格式、上下文长度、并发和推理引擎版本变化，生产上线前需按目标版本复测。

## 实现效果

按工作流顺序，共 5 个核心结果：

1. [硬件单元对比与 Blackwell FP8 实测](#结果-1硬件单元对比与-blackwell-fp8-实测)：2026-01-04 在 NVIDIA RTX PRO 6000 Blackwell（96 GB GDDR7，vLLM 0.13.0rc2+cu130，CUDA 13.0）实测中，预量化 FP8 相比 BF16 单并发 Prefill 吞吐提升 +65.4%（9,860 升至 16,309 tok/s），50 并发 Decode 吞吐提升 +25.8%（1,777 升至 2,235 tok/s）。
2. [基于 AIConfigurator 的工作负载敏感度与容量排序](#结果-2基于-aiconfigurator-的工作负载敏感度与容量排序)：在 NVIDIA AIConfigurator 0.11.0 的 CPU `SILICON` 模式下，模型和 GPU 预算相同，仅将工作负载从长上下文编程 Agent 切换为短上下文对话，预测单卡吞吐即相差 4.75x。
3. [公式驱动的大模型显存估算工具](#结果-3公式驱动的大模型显存估算工具)：`LLM-Memory-Estimation` 覆盖 FP32、FP16、INT8、INT4 下的参数、激活值与 KV Cache 显存估算，提供 CLI（`src/cli_estimator.py`）、Streamlit 界面（`src/web_estimator.py`）和 Azure App Service 部署脚本，并附带 `test_setup.py` 环境检查。
4. [Isaac Sim 在 NCv6 上的实时仿真](#结果-4isaac-sim-在-ncv6-上的实时仿真)：30 FPS 时 Isaac Sim 每一帧有 33.3 毫秒；Isaac Sim 要求显卡有 RT Core，A100、H100 不支持，Azure 上选 NCv6 的 RTX PRO 6000；NVIDIA 在 Isaac Sim 6.2 文档里测过 1 台满配传感器的 Nova Carter，一张服务器版 RTX PRO 6000 跑 37.30 FPS，并写明 4 台这样的车要 4 张或 8 张卡才可行。没有在 Azure 上跑过 Isaac Sim。
5. [端到端智驾模型训练](#结果-5端到端智驾模型训练)：从 A100 换到 H100，稠密 BF16 算力涨 3.2 倍，显存带宽涨 1.6 倍；UniAD 的权重、梯度和 AdamW 状态最多 1.6 GB，而它每张卡约 50 GB，每多留一帧相机画面给反向传播就多约 10 GB；按 BF16 算，它 BEV 编码器的线性层（每字节 128 和 170 次运算）落在 H100 的分界线 295 以下。按公开数字做的算术，没有用 GPU。

数据来源：上述结论与数据全部直接来自 2026-12-07 原样并入的三个子目录——[NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/)、[OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/)（及其 `evidence/` 证据文件）与 [LLM-Memory-Estimation](LLM-Memory-Estimation/)。第 4 章的数据来自 NVIDIA 的 Isaac Sim 文档与源码、Microsoft Learn 和 Azure 零售价 API，每个数连同出处存在 [Isaac-Sim-Real-Time-Simulation-on-NCv6/evidence/summary.json](Isaac-Sim-Real-Time-Simulation-on-NCv6/evidence/summary.json)。第 5 章的数据来自 2026 年 12 月 19 日的 CPU 实跑、英伟达产品页和 UniAD 的文档、代码、权重文件，引文在 [Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/sources.json](Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/sources.json)，算出的数在 [Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/summary.json](Driving-Model-Training-Memory-Bandwidth-and-DDP/evidence/summary.json)。

### 结果 1：硬件单元对比与 Blackwell FP8 实测

[NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) 对比了 H100 NVL（94 GB HBM3）、A100 PCIe（80 GB HBM2e）、RTX PRO 6000 BSE（96 GB GDDR7）和 A10（24 GB GDDR6）的六类硬件单元，并于 2026-01-04 在 RTX PRO 6000 Blackwell 上实测了 BF16 与预量化 FP8：

| 场景 | BF16 | 预量化 FP8 | FP8 相对 BF16 |
|---|---:|---:|---:|
| Prefill 单并发 | 9,860 tok/s | 16,309 tok/s | +65.4% |
| Prefill 50 并发 | 12,250 tok/s | 19,461 tok/s | +58.9% |
| Decode 单并发 | 44 tok/s | 48 tok/s | +10.6% |
| Decode 50 并发 | 1,777 tok/s | 2,235 tok/s | +25.8% |

适用边界：vLLM 0.13.0rc2 在 Blackwell SM120 上尚不支持运行时量化（`--quantization fp8`），上述数据基于预量化 FP8 权重。

### 结果 2：基于 AIConfigurator 的工作负载敏感度与容量排序

[OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) 固定 NVIDIA AIConfigurator `0.11.0`（commit `614b9c8c8725332533616786e2eb049df48935f0`），在 CPU 上离线评估了 Qwen3-32B（H200，TensorRT-LLM 数据库）与 Qwen3-235B（H100，vLLM 数据库）。同模型、同卡数预算下，长上下文编程 Agent 与短上下文对话的预测单卡吞吐相差 4.75x。完整日志、Top-N CSV、Pareto 数据与 SHA-256 校验脚本位于 `OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/`。

适用边界：结果为 AIConfigurator 性能数据库建模预测，非在线 GPU 实测；其内置性能库仅覆盖 NVIDIA 平台。

### 结果 3：公式驱动的大模型显存估算工具

[LLM-Memory-Estimation](LLM-Memory-Estimation/) 拆解了权重、优化器状态、梯度、激活值、vLLM KV Cache 与 DeepSpeed ZeRO 的显存公式，并提供 CLI、Streamlit Web 界面（`streamlit>=1.28.0`）以及 Azure App Service 部署配置（`azure.yaml`）。

适用边界：公式估算不含特定引擎的 CUDA Graph 缓冲区、显存分配器碎片及 MoE 路由缓冲，部署前仍需结合引擎实测。

### 结果 4：Isaac Sim 在 NCv6 上的实时仿真

[Isaac-Sim-Real-Time-Simulation-on-NCv6](Isaac-Sim-Real-Time-Simulation-on-NCv6/) 用一个例子贯穿 NVIDIA 文档和 Isaac Sim v6.0.0 源码：3 台带 NVIDIA 满配传感器的 Nova Carter，一帧花 40 毫秒。这一帧就是 25 FPS，预算是 33.3 毫秒；物理要算 2.4 个 16.7 毫秒的步长才跟得上，所以要么像慢动作（实时因子 0.42），要么补算后帧率更低。Isaac Sim 要求显卡有 RT Core，A100、H100 没有；`Standard_NC144lds_xl_RTXPRO6000BSE_v6` 是一整张 96 GB 的 RTX PRO 6000 和 144 个 vCPU，每小时 7.15 至 7.70 美元（Linux 按用量计费，2026 年 12 月 18 日）。NVIDIA 的 ROS 2 基准在一张服务器卡上跑 1 台满配的车是 37.30 FPS（Isaac Sim 6.2 文档），并写明 4 台满配的车要 4 张或 8 张卡才可行；卡够用以后，本章推断 NCv6 最可能卡在 CPU 单核速度上。

适用边界：没有在 Azure 上量过 Isaac Sim 的帧率；该章第 4 步就是在一台 NC144lds_xl 上测 3 台车的实测步骤，`frame_budget.py` 在本机复算其中的算术。

### 结果 5：端到端智驾模型训练

[Driving-Model-Training-Memory-Bandwidth-and-DDP](Driving-Model-Training-Memory-Bandwidth-and-DDP/) 用一个小例子（4 个像素的画面进去，方向盘角度出来）走完单进程训练、两进程的 DistributedDataParallel、张量并行、导出 ONNX、ONNX Runtime 推理和 INT8，2026 年 12 月 19 日全部在 CPU 上实跑：两个 DDP 进程算出不同的梯度 [20.0, 0.0, -10.0, 0.0] 和 [0.0, 10.0, 0.0, -20.0]，all-reduce 求平均后等于单进程的梯度 [10.0, 5.0, -5.0, -10.0]。随后数出 UniAD 官方第一阶段权重文件里的 100,064,714 个数（权重、梯度和 AdamW 状态最多 1.6 GB，UniAD 文档给的是每张卡约 50 GB），并把训练中的运算和每张卡的分界线（稠密 BF16 算力除以显存带宽）对照：A100 每字节 153 次，H100 295 次，H200 206 次。同一步 BF16 训练在 H100 上比 A100 快 1.6 倍左右，说明卡在显存带宽；接近 3.2 倍，才是卡在算力。

适用边界：没有用 GPU，没有给任何一步训练计时或做性能分析；受显存带宽限制这个结论是按公开数字做的算术，`roofline.py` 在本机复算。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 章：用 vLLM 对比 Qwen2.5-14B-Instruct 的 BF16 与 FP8，2026 年 1 月 3 日和 4 日 | NVIDIA A100 80GB PCIe；NVIDIA H100 NVL；NVIDIA RTX PRO 6000 Blackwell DC-4-96Q vGPU（96 GB 分区）；未记录 VM 规格 | 未记录；结果文件只保存每次运行的开始时间和各次测量请求的耗时 | 无价格：未记录 VM 规格 |
| 第 1 章：Qwen/Qwen3-8B-Base 的 BF16 全量 SFT | H100 NVL、RTX 6000 和 A100 PCIe；未记录 VM 规格 | 19.74 分钟（H100 NVL）、25.14 分钟（RTX 6000）、36.98 分钟（A100 PCIe） | 无价格：未记录 VM 规格 |
| 第 1 章：网络与 GPU 间带宽测试 | Azure Standard_NC256ds_xl_RTXPRO6000BSE_v6 | 未记录 | 每小时 12.76 美元（East US；该章没有写区域） |
| 第 1 章：其他 GPU 测试（用 guidellm 测 LLM 推理、NVFP4、张量并行、SGLang、FP32、FLUX、Blender、NVENC） | RTX PRO 6000 Blackwell、H100 NVL、A100 PCIe 和 A10，以各项测试所列为准；未记录 VM 规格 | 未逐项记录；NVFP4 测试处理 102,400 个输入 token 和 25,600 个输出 token，NVFP4 用时 9.22 秒，FP8 用时 12.75 秒 | 无价格：未记录 VM 规格 |
| 第 2 章：Qwen3-32B-FP8 在 H200 SXM 上的支持性预检和推荐，2026 年 8 月 31 日 | Linux x86_64 主机（日志隐去了主机身份），Ubuntu 24.04，Python 3.11.15，只用 CPU | 预检 1 秒；第一次推荐 14 秒，退出码 1（plotext 6.0.0）；重跑 15 秒，其中搜索用了 12.10 秒 | 无价格：不用 GPU，未记录主机规格 |
| 第 2 章：Qwen3-235B-A22B-FP8 在 H100 SXM 上的可行性、最小 worker 和 50 req/s 容量 | Linux x86_64 主机（日志隐去了主机身份），Python 3.11.15，只用 CPU | 2 卡检查 6 秒，退出码 1，符合预期；4 卡搜索 9.39 秒；50 req/s 搜索 19.23 秒；用 GNU time 测 4 卡搜索，墙钟 12.27 秒，内存峰值 496,100 KiB | 无价格：不用 GPU，未记录主机规格 |
| 第 2 章：Qwen3-235B-A22B-FP8 在 H100 SXM 上的编程 Agent 和对话两种负载 | Linux x86_64 主机（日志隐去了主机身份），Python 3.11.15，只用 CPU | 搜索 11.77 秒（编程 Agent，16 卡）、11.79 秒（编程 Agent，32 卡）、19.92 秒（对话，16 卡） | 无价格：不用 GPU，未记录主机规格 |
| 第 3 章：vLLM 显存测试，Phi3 Mini 4K，`gpu_memory_utilization` 设为 0.2 和不设置 | H100；未记录 VM 规格 | 第一次测试 Prefill 延迟合计 9.96 秒、Decode 延迟合计 9.27 秒；第二次测试分别为 9.96 秒和 9.26 秒 | 无价格：未记录 VM 规格 |
| 第 3 章：命令行显存估算（`src/cli_estimator.py`） | 你的电脑，CPU | 未记录；交互式运行 | 不产生 Azure 费用 |
| 第 3 章：可选，用 `azd up` 把 Web 应用部署到 Azure App Service | Azure App Service 计划 B1（Basic，Linux）、Application Insights 和 Log Analytics，见 `infra/main.bicep` | 未记录 | 无价格：App Service 不是价格表里的 VM 规格 |
| 第 4 章：读 NVIDIA 的 Isaac Sim 文档和 v6.0.0 源码，查 NCv6 规格和价格，2026 年 12 月 11 日至 18 日 | 我们的工作机和 Azure CLI，不用 GPU | 未记录；每次查询约 1 分钟 | 不收费 |
| 第 4 章：在一台 NC144lds_xl 上用 3 台车跑 NVIDIA 的 Nova Carter 基准，即该章第 4 步（未运行） | Azure Standard_NC144lds_xl_RTXPRO6000BSE_v6 | 估计，未实测：约 1 小时 | 每小时 7.15 美元（西班牙中部）或 7.70 美元（东南亚），Linux 按用量计费，2026 年 12 月 18 日读取 |
| 第 5 章：6 个示例程序、新建虚拟环境、UniAD 权重计数，2026 年 12 月 19 日 | 一台 32 vCPU 的机器，WSL2，Ubuntu 24.04，只用 CPU | 6 个程序 23 秒；`pip install` 40 秒；计数 19 秒 | 不产生 Azure 费用 |
| 离线检查：本目录的 `tests/`，以及第 2 章的校验器和单元测试 | 你的电脑，只用 CPU；在 Windows 上用 Python 3.13.17 计时 | 专题测试不到 1 秒；第 2 章校验器不到 1 秒；第 2 章单元测试不到 6 秒 | 不产生 Azure 费用 |

数据来源：第 1 章的耗时见[该章 README](NC-RTX-Pro-6000V6-BSE-Benchmark/README-CN.md) 的 [4.1 NVFP4 量化](NC-RTX-Pro-6000V6-BSE-Benchmark/README-CN.md#41-nvfp4-量化---blackwell-独占功能) 和 [5. SFT 全量微调测试](NC-RTX-Pro-6000V6-BSE-Benchmark/README-CN.md#5-sft-全量微调测试) 两节；VM 规格见该章的 [1. 网络配置测试](NC-RTX-Pro-6000V6-BSE-Benchmark/README-CN.md#1-网络配置测试)，基准测试文件在 [results/](NC-RTX-Pro-6000V6-BSE-Benchmark/results/)。第 2 章的耗时来自运行日志：Qwen3-32B 见 [01-support.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/01-support.log)、[02-recommend-plotext6-failure.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/02-recommend-plotext6-failure.log) 和 [03-recommend-success.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/03-recommend-success.log)；Qwen3-235B 容量那组见 [01-two-gpu-infeasible.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/01-two-gpu-infeasible.log)、[02-four-gpu-worker.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/02-four-gpu-worker.log)、[03-capacity-50rps.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/03-capacity-50rps.log) 和 [04-cpu-memory-profile.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-50rps/logs/04-cpu-memory-profile.log)；两种负载那组见 [coding-agent-16gpu.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/coding-agent-16gpu.log)、[coding-agent-32gpu.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/coding-agent-32gpu.log) 和 [chat-16gpu.log](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/chat-16gpu.log)。第 3 章的耗时见 [LLM-Memory-Estimation](LLM-Memory-Estimation/) README 的“vLLM 中的 KV Cache”一节，App Service 资源见 [infra/main.bicep](LLM-Memory-Estimation/infra/main.bicep)。离线检查在 2026 年 12 月 8 日计时，第 2 章的 Git LFS 文件已就位：专题的 6 项测试、第 2 章校验器和第 2 章的 10 项单元测试都通过（检查未改动副本的那项测试现在会把本目录的 README 中英文两页一起复制进临时副本，该章 README 链接了它们）。价格是 Azure Retail Prices API 的 Linux 按需目录价，2026 年 12 月 8 日读取。这些数字不含存储、网络流量、空闲时间、创建和删除 VM、下载模型，也不含 App Service 的费用。第 4 章的价格是 2026 年 12 月 18 日从同一个 API 读的（[retail_prices_20261218.json](Isaac-Sim-Real-Time-Simulation-on-NCv6/evidence/retail_prices_20261218.json)）；它的离线测试不到 1 秒。

## 操作步骤

开通 GPU 虚拟机前，建议先在本地 CPU 拉取本专题目录并运行离线校验与显存估算。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地电脑 | 稀疏检出本专题目录 | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning` | 约 10 秒 |
| 2 | 本地电脑 | 运行第 2 章证据校验与单元测试 | `cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/OSS-Model-Capacity-Planning-on-NVIDIA-GPUs && python -m unittest discover -s tests` | 约 5 秒 |
| 3 | 本地电脑 | 运行第 3 章命令行显存估算 | `cd ../LLM-Memory-Estimation && python src/cli_estimator.py` | 交互式 |
| 4 | Azure GPU 虚拟机 | 复现第 1 章 GPU 性能基准 | 见 [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) | 取决于机型 |
| 5 | 本地电脑 | 跑第 4 章的帧时间算术和离线测试 | `cd ../Isaac-Sim-Real-Time-Simulation-on-NCv6 && python frame_budget.py --frame-ms 40 && python -m unittest discover -s tests` | 不到 1 秒 |
| 6 | 本地电脑 | 跑第 5 章的算术和离线测试 | `cd ../Driving-Model-Training-Memory-Bandwidth-and-DDP && python roofline.py && python -m unittest discover -s tests` | 不到 1 秒 |

第 2 步的耗时是 2026-12-09 实测（[docs/TESTING_CN.md](docs/TESTING_CN.md)），第 1 步的时间是首次运行的估计，不是实测。

**前置条件：** Python 3.8+（AIConfigurator 0.11.0 与 Streamlit 部署建议 Python 3.11；第 4、5 章要 3.9+）及 Git。第 1–3 步和第 5、6 步仅需本地 CPU，无需 Azure 订阅；第 4 步需要 Azure NC/ND 系列 GPU 虚拟机。

### 1. 运行章节离线测试

```bash
cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning
python -m unittest discover -s tests -v
cd OSS-Model-Capacity-Planning-on-NVIDIA-GPUs
python -m unittest discover -s tests
cd ../Isaac-Sim-Real-Time-Simulation-on-NCv6
python -m unittest discover -s tests
cd ../Driving-Model-Training-Memory-Bandwidth-and-DDP
python -m unittest discover -s tests
```

预期输出：全部单元测试返回 `OK`，无报错。测试覆盖边界见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 2. 估算显存并筛选机型

先在 `LLM-Memory-Estimation/` 下运行 `python src/cli_estimator.py` 得出初步显存预算，再按 [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/) 做 SLO 容量搜索，并结合 [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) 选择具体机型与精度。

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| 启动第 3 章 Web 界面时报 `ModuleNotFoundError: No module named 'streamlit'` | 在虚拟环境中执行 `pip install -r LLM-Memory-Estimation/requirements.txt`。 |
| RTX PRO 6000 Blackwell（SM120）上使用 `vLLM --quantization fp8` 报错 | 按第 1 章记录改用预量化 FP8 权重（vLLM 0.13.0rc2 不支持 SM120 运行时 FP8 量化）。 |
| 第 2 章证据校验提示缺少 JSON/CSV 文件 | 先执行 `git lfs pull --include "Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/**"` 再复跑 `unittest`。 |
