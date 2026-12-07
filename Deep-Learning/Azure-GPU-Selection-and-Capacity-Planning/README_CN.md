# Azure NVIDIA GPU 选型、显存估算与容量规划

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD)
[![Scope: H100 · H200 · A100 · RTX PRO 6000 · A10](https://img.shields.io/badge/GPUs-H100%20%7C%20H200%20%7C%20A100%20%7C%20RTX%20PRO%206000%20%7C%20A10-76B900)](#实现效果)
[![Chapters: 3](https://img.shields.io/badge/Chapters-3-2E7D32)](#目的)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

作者：魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer · [English](README.md)

## 目的

在 Azure 上为开源大模型选配 NVIDIA GPU 虚拟机之前，通常要连续回答三个问题：哪种 GPU 架构和机型具备所需硬件单元与数值精度、模型权重与 KV Cache 占用多少显存、在给定延迟和吞吐目标下需要几张卡以及哪种并行方案。本专题将这三章合并到同一目录：

1. 在 H100 NVL（94 GB HBM3）、A100 PCIe（80 GB HBM2e）、RTX PRO 6000 Blackwell Server Edition（96 GB GDDR7）和 A10（24 GB GDDR6）之间如何选型，Blackwell 上 FP8 实测提速多少？见 [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/)。
2. 给定模型、工作负载形态和延迟 SLO，如何用 NVIDIA AIConfigurator 在 CPU 离线环境下生成可复现的 ND/NC H100 与 H200 容量排序？见 [OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/)。
3. 在开通虚拟机前，如何通过 CLI、Streamlit 页面或 Notebook 估算 FP32、FP16、INT8、INT4 下的推理与训练显存开销？见 [LLM-Memory-Estimation](LLM-Memory-Estimation/)。

直接查看各章核心数据请跳至 [实现效果](#实现效果)，本地运行校验与估算脚本请跳至 [操作步骤](#操作步骤)。Azure 上的 AMD Instinct GPU 指南见 [Azure-AMD-MI300X-Guide](../Azure-AMD-MI300X-Guide/)。

开始之前要知道 3 点：

- 三个子目录在 2026-12-07 之前是独立项目，移入时保留原有 README、脚本、证据与日期；软件版本与机型状态以各章记录时间为准（2026-01 至 2026-11）。
- 第 1 章为 Azure GPU 虚拟机实测基准（如 2026-01-04 的 RTX PRO 6000 BSE FP8 对比 BF16）；第 2 章为 NVIDIA AIConfigurator 0.11.0 在 CPU `SILICON` 模式下的离线建模预测，未启动在线推理服务；第 3 章为公式估算工具。
- 显存和容量结果会随量化格式、上下文长度、并发和推理引擎版本变化，生产上线前需按目标版本复测。

## 实现效果

按工作流顺序，共 3 个核心结果：

1. [硬件单元对比与 Blackwell FP8 实测](#结果-1硬件单元对比与-blackwell-fp8-实测)：2026-01-04 在 NVIDIA RTX PRO 6000 Blackwell（96 GB GDDR7，vLLM 0.13.0rc2+cu130，CUDA 13.0）实测中，预量化 FP8 相比 BF16 单并发 Prefill 吞吐提升 +65.4%（9,860 升至 16,309 tok/s），50 并发 Decode 吞吐提升 +25.8%（1,777 升至 2,235 tok/s）。
2. [基于 AIConfigurator 的工作负载敏感度与容量排序](#结果-2基于-aiconfigurator-的工作负载敏感度与容量排序)：在 NVIDIA AIConfigurator 0.11.0 的 CPU `SILICON` 模式下，模型和 GPU 预算相同，仅将工作负载从长上下文编程 Agent 切换为短上下文对话，预测单卡吞吐即相差 4.75x。
3. [公式驱动的大模型显存估算工具](#结果-3公式驱动的大模型显存估算工具)：`LLM-Memory-Estimation` 覆盖 FP32、FP16、INT8、INT4 下的参数、激活值与 KV Cache 显存估算，提供 CLI（`src/cli_estimator.py`）、Streamlit 界面（`app.py`）和 Azure App Service 部署脚本，并附带 `test_setup.py` 环境检查。

数据来源：上述结论与数据全部直接来自 2026-12-07 原样并入的三个子目录——[NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/)、[OSS-Model-Capacity-Planning-on-NVIDIA-GPUs](OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/)（及其 `evidence/` 证据文件）与 [LLM-Memory-Estimation](LLM-Memory-Estimation/)。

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

## 操作步骤

开通 GPU 虚拟机前，建议先在本地 CPU 拉取本专题目录并运行离线校验与显存估算。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地电脑 | 稀疏检出本专题目录 | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning` | 约 10 秒 |
| 2 | 本地电脑 | 运行第 2 章证据校验与单元测试 | `cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/OSS-Model-Capacity-Planning-on-NVIDIA-GPUs && python -m unittest discover -s tests` | 约 5 秒 |
| 3 | 本地电脑 | 运行第 3 章命令行显存估算 | `cd ../LLM-Memory-Estimation && python src/cli_estimator.py` | 交互式 |
| 4 | Azure GPU 虚拟机 | 复现第 1 章 GPU 性能基准 | 见 [NC-RTX-Pro-6000V6-BSE-Benchmark](NC-RTX-Pro-6000V6-BSE-Benchmark/) | 取决于机型 |

**前置条件：** Python 3.8+（AIConfigurator 0.11.0 与 Streamlit 部署建议 Python 3.11）及 Git。第 1–3 步仅需本地 CPU，无需 Azure 订阅；第 4 步需要 Azure NC/ND 系列 GPU 虚拟机。

### 1. 运行章节离线测试

```bash
cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning
python -m unittest discover -s tests -v
cd OSS-Model-Capacity-Planning-on-NVIDIA-GPUs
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
