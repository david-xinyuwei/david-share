# Microsoft Foundry 上的 Fireworks AI：Serverless 基准对比、BYOW 权重上传与 GLM-5.1 Prompt Cache 调优

[![平台](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Microsoft%20Foundry%20%C2%B7%20Fireworks%EF%BC%88%E9%A2%84%E8%A7%88%EF%BC%89-0078D4)](#目的)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-5%20%E6%AC%BE%E5%AE%9E%E6%B5%8B%20%C2%B7%2012%20%E6%AC%BE%E7%9B%AE%E5%BD%95%EF%BC%882026--05--16%EF%BC%89-0078D4)](#实现效果)
[![区域](https://img.shields.io/badge/%E5%8C%BA%E5%9F%9F-East%20US%202%20%C2%B7%20Serverless%20%26%20BYOW-0078D4)](#实现效果)
[![时间](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%B6%E9%97%B4-2026--04--01%20%E8%87%B3%202026--06--23-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-23%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在 Microsoft Foundry 上部署开放权重模型时，团队可以选择 Azure 原生推理栈，也可以选择 Fireworks AI 推理栈（Public Preview，2026-03-09 宣布合作）。本目录汇总了 East US 2 的 Serverless 吞吐与首 token 延迟（TTFT）实测、Bring Your Own Weights（BYOW）自定义权重上传验证、定价与运维边界，以及原本在 2026-12-07 之前作为独立项目维护、现完整保留在 [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-GLM51-Prompt-Cache-on-Azure/) 下的 `FW-GLM-5.1` Prompt Cache 调优实测。全部证据围绕五个问题展开：

1. 在相同开放权重模型上，Fireworks Serverless 推理比 Azure 原生快多少，首 token 延迟（TTFT）有什么变化？
2. 没有 Azure 原生对照版本的 Fireworks 独有目录模型，Serverless 吞吐和 TTFT 表现如何？
3. 自定义全量权重能否通过 Fireworks BYOW 上传、注册并部署，整条链路停在哪一步？
4. Fireworks Serverless 与 Provisioned Throughput Unit（PTU）的定价、最小 PTU 门槛，以及 API 和合规边界与 Azure 原生相比有何差异？
5. 在 Azure AI Foundry 上，哪些提示词布局和会话路由设置能提高 `FW-GLM-5.1` 的 Prompt Cache 命中率并压低流式 TTFT？

五个问题的答案在[实现效果](#实现效果)。两套推理栈的简明对照在 [Fireworks 与 Azure 原生的差异](#fireworks-与-azure-原生的差异)。原始完整研究、目录模型清单与排障记录保留在 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)，离线与在线检查边界见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，`FW-GLM-5.1` Prompt Cache 专题原文见 [Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md)。要在自己的订阅里复现，按[操作步骤](#操作步骤)执行。

<img src="images/fireworks_optimizer_mechanism.png" width="900" alt="Fireworks Optimizer 机制图：左侧输入负载特征与优化目标，进入 84,000+ 种可能组合的搜索空间：3 种推测解码模式、5 种量化模式、7 种硬件 SKU、4 种并行执行模式、5 种跨主机配置、10 种 kernel 选项和 4 种质量调优方法，右侧输出定制化的模型服务配置。">

图里画的是为什么同一套开放权重在 Fireworks 和 Azure 原生上会跑出不同的生成吞吐。原图来自 2026 年 5 月分享给作者的 Fireworks Optimizer 幻灯片，展示了包含 `84,000+` 种组合的推理配置搜索空间（FireAttention 核、推测解码、自适应缓存、量化、并行执行、硬件配置与质量调优）。Microsoft Learn 确认了 Fireworks 优化推理路径（[enable-fireworks-models](https://learn.microsoft.com/en-us/azure/foundry/how-to/fireworks/enable-fireworks-models)），但未公开每个 Foundry 部署具体启用的配置配方。

开始之前要知道四点：

- **日期与版本。** BYOW 上传测于 2026-04-01（East US 2，`azd` v1.23.13）；五模型 Serverless 基准测于 2026-04-03（East US 2，`api-version=2024-10-21`）；PTU 门槛表截至 2026-04-09（Microsoft Learn）；12 模型目录与 BYOW 支持架构表截至 2026-05-16（Microsoft Learn）；`FW-GLM-5.1` Prompt Cache 专题测于 2026-06-23（原文未记录具体 Azure 区域），并于 2026-12-07 并入本目录。
- **预览状态与合规边界。** 截至 2026-05-16，Fireworks on Microsoft Foundry 处于 Public Preview，无生产 SLA，也不提供微调；推理数据与 Fireworks 共享，且排除在 EU Data Boundary 与 FedRAMP 承诺之外。
- **数据覆盖口径。** 2026-04-03 的吞吐和 TTFT 数字全部来自 Serverless 按 token 付费部署（Fireworks 为 `DataZoneStandard`，Azure 原生为 `GlobalStandard`），不是 PTU 部署；首发之后新增的 7 个目录模型（`FW-Kimi-K2.6`、`FW-Qwen3.5-122B-A10B`、`FW-Qwen3.5-397B-A17B`、`FW-GLM-4.7`、`FW-Kimi-K2-Instruct-0905`、`FW-Kimi-K2-Thinking`、`FW-DeepSeek-v3.1`）尚未实测。
- **Git LFS 数据文件。** `data/` 下的 6 个 JSON 与 `Fireworks-GLM51-Prompt-Cache-on-Azure/data/` 下的 7 个 JSON 使用 Git LFS 存储。仅拉取指针时，离线测试校验 LFS 指针完整性，汇总表格见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md) 与 [Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md)。

## 实现效果

按工作的先后顺序，五个结果：

1. [Fireworks Serverless 吞吐是 Azure 原生的 2.3 到 3.9 倍](#结果-1fireworks-serverless-吞吐是-azure-原生的-23-到-39-倍)：2026-04-03 在 East US 2 实测（每部署 N = 39 至 50 条有效样本），`FW-Kimi-K2.5` 达到 135.5 对比 46.3 tok/s（2.9x；TTFT P50 为 1.454 s 对比 1.025 s），`FW-GPT-OSS-120B` 达到 133.0 对比 58.4 tok/s（2.3x；TTFT P50 为 1.211 s 对比 1.018 s），`FW-DeepSeek-V3.2` 达到 86.3 对比 22.2 tok/s（3.9x；TTFT P50 为 1.547 s 对比 1.490 s）。
2. [Fireworks 独有目录模型达到 82.4 至 97.5 tok/s](#结果-2fireworks-独有目录模型达到-824-至-975-toks)：2026-04-03 在 East US 2 实测，`FW-MiniMax-M2.5` 全量 token TPS P50 为 97.5 tok/s（仅 content 为 53.1 tok/s，TTFT P50 为 1.404 s），`FW-GLM-5` 全量 token TPS P50 为 82.4 tok/s（TTFT P50 为 1.818 s；仅 content 为 13.4 tok/s，但因多数请求把 512 个输出额度全用在 thinking token 上，有效样本仅 N = 2，不可靠）。
3. [Qwen3-14B BYOW 上传与注册成功，PTU 部署止步于配额 0](#结果-3qwen3-14b-byow-上传与注册成功ptu-部署止步于配额-0)：2026-04-01 在 East US 2 实测，上传清理后的 27.5 GB `Qwen/Qwen3-14B` safetensors 权重用时 3 分 9 秒（约 150 MB/s），注册不到 1 分钟完成；但创建 `GlobalProvisionedManaged` 部署时报错 `InsufficientQuota`，需要 80 PTU 而当前可用配额为 0。
4. [Fireworks 定价、最小 PTU 门槛与 API 边界](#结果-4fireworks-定价最小-ptu-门槛与-api-边界)：Serverless `FW-gpt-oss-120b` 定价为每百万 token 输入 $0.17、输出 $0.66（比 Azure 原生 $0.15 / $0.60 高约 10%）；`Global Provisioned` PTU 为 $1/PTU/hr（月预留 $260/PTU，年预留 $2,652/PTU），各模型最小起步 80 至 1,200 PTU；首发模型调用必须使用 `api-version=2024-10-21`，`2025-06-01` 返回 HTTP 404。
5. [提示词布局与 x-session-affinity 将 FW-GLM-5.1 缓存命中率提至 99.64%](#结果-5提示词布局与-x-session-affinity-将-fw-glm-51-缓存命中率提至-9964)：2026-06-23 在 [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-GLM51-Prompt-Cache-on-Azure/) 中对目录模型 `FW-GLM-5.1` PAYGO 发送 384 次流式请求，稳定前缀加固定顺序记忆与 `x-session-affinity` 达到 99.64% 缓存命中率和 0.1210 s P50 TTFT（P95 为 0.1689 s），相比动态前缀反模式（1.30% / 0.9690 s）P50 TTFT 下降 87.5%，并优于打乱记忆顺序反模式（26.67% / 0.9995 s）。

数据来源：结果 1 和结果 2 来自 2026-04-03 在 East US 2 运行 [scripts/fw_vs_native_benchmark_v2.py](scripts/fw_vs_native_benchmark_v2.py)（初版脚本为 [scripts/fw_vs_native_benchmark.py](scripts/fw_vs_native_benchmark.py)）的 Serverless 基准数据，原始结果文件为 [data/benchmark_results_v3.json](data/benchmark_results_v3.json)、[data/deepseek_benchmark_v3.json](data/deepseek_benchmark_v3.json)、[data/gptoss_benchmark_v3.json](data/gptoss_benchmark_v3.json)、[data/gptoss_native_benchmark_v3.json](data/gptoss_native_benchmark_v3.json)、[data/glm5_benchmark_v3.json](data/glm5_benchmark_v3.json) 与 [data/minimax_benchmark_v3.json](data/minimax_benchmark_v3.json)，完整表格见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)。结果 3 和结果 4 来自 2026-04-01 BYOW 实测记录与 [docs/RESULTS_CN.md](docs/RESULTS_CN.md) 整理的 Microsoft Learn 定价及 PTU 门槛。结果 5 来自 2026-06-23 的 [Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md)。离线校验范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：Fireworks Serverless 吞吐是 Azure 原生的 2.3 到 3.9 倍

三组可对照模型均于 2026-04-03 在 East US 2 测试（Fireworks 为 `DataZoneStandard`，Azure 原生为 `GlobalStandard`，固定 `api-version=2024-10-21`、`max_tokens=512`、`stream=True`，5 条提示词各 10 轮共 50 次请求，先发 2 次预热请求，采用 IQR 去噪并同时捕获 `reasoning_content`）。

| 模型（East US 2，2026-04-03） | Fireworks TPS P50（全量 token，tok/s） | Azure 原生 TPS P50（全量 token，tok/s） | 吞吐加速比（FW / 原生） | Fireworks TTFT P50（s） | Azure 原生 TTFT P50（s） | 有效样本数 N（FW / 原生） |
|---|---:|---:|---:|---:|---:|---|
| Kimi K2.5（`fw-kimi-k25` vs `kimi-k25-native`） | 135.5（仅 content 47.47） | 46.3（仅 content 12.66） | 2.9x | 1.454（σ=0.07） | 1.025（σ=0.16） | 47 / 39 |
| GPT-OSS-120B（`fw-gpt-oss-120b` vs `gpt-oss-120b-native`） | 133.0（仅 content 115.1） | 58.4（仅 content 45.6） | 2.3x | 1.211（σ=0.05） | 1.018（σ=0.04） | 47 / 46 |
| DeepSeek V3.2（`fw-deepseek-v32` vs `deepseek-v32-native`） | 86.3（仅 content 48.53） | 22.2（仅 content 22.20） | 3.9x | 1.547（σ=0.12） | 1.490（σ=0.20） | 50 / 43 |

<img src="images/tps_comparison.png" width="900" alt="吞吐对比柱状图（全量 token TPS P50）：Kimi K2.5 为 135.5 对比 46.3（2.9x），GPT-OSS-120B 为 133.0 对比 58.4（2.3x），MiniMax M2.5 为 97.5（Fireworks 独有），DeepSeek V3.2 为 86.3 对比 22.2（3.9x），GLM-5 为 82.4（无 Azure 原生版本）。">

<img src="images/ttft_comparison.png" width="900" alt="首 token 延迟对比柱状图（TTFT P50，越低越好）：Kimi K2.5 为 1.454 s 对比 1.025 s，GPT-OSS-120B 为 1.211 s 对比 1.018 s，MiniMax M2.5 为 1.404 s，DeepSeek V3.2 为 1.547 s 对比 1.490 s，GLM-5 为 1.818 s。">

边界与公平性说明：

- **TTFT 权衡。** Azure 原生在 Kimi K2.5 上首 token 快 30%，在 GPT-OSS-120B 上快 16%，与 Fireworks 多一跳路由一致；在 Kimi K2.5 上 Fireworks 靠更高生成速度把总耗时压低 10%（3.763 s 对比 4.189 s），而在 GPT-OSS-120B 上总耗时仍由 Azure 原生快 11%（3.120 s 对比 3.510 s）。
- **DeepSeek V3.2 的思考配置差异。** 2026-04-03 实测中，`fw-deepseek-v32` 输出了 thinking token（`reasoning_content`，R != 0），`deepseek-v32-native` 只输出正文（R = 0）；即使只算正文 token，Fireworks 仍为 48.53 对比 22.20 tok/s（2.2x）。
- **SKU 不同。** Fireworks Serverless 为 `DataZoneStandard`，Azure 原生为 `GlobalStandard`，PTU 场景未实测。

### 结果 2：Fireworks 独有目录模型达到 82.4 至 97.5 tok/s

2026-04-03 时 `FW-MiniMax-M2.5` 与 `FW-GLM-5` 没有 Azure 原生版本，两者在 East US 2 的 `DataZoneStandard` 上沿用同一套 v2 去噪脚本做独立实测。

| Fireworks 独有模型（East US 2，2026-04-03） | TPS P50（全量 token，tok/s） | TPS P50（仅 content，tok/s） | TTFT P50（s） | 总耗时 P50（s） | 有效样本数 N |
|---|---:|---:|---:|---:|---|
| `FW-MiniMax-M2.5` | 97.5 | 53.1 | 1.404（σ=0.08） | 4.816 | 44 至 50 |
| `FW-GLM-5` | 82.4 | 13.4（N=2，不可靠） | 1.818（σ=0.18） | 6.197 | 45 至 48 |

`FW-GLM-5` 几乎每次都把 `max_tokens=512` 的额度用在了 thinking token 上（`C ≈ 0`，`R = 512`）。因此 `FW-GLM-5` 只有全量 token TPS（82.4 tok/s）具备参考意义，仅 content TPS（13.4 tok/s）只剩 N = 2 条样本。

### 结果 3：Qwen3-14B BYOW 上传与注册成功，PTU 部署止步于配额 0

2026-04-01 在 East US 2 下载 `Qwen/Qwen3-14B` 全量 safetensors 权重，剔除 Hugging Face 元数据文件（`.lock`、`.metadata`、`.gitattributes`、`LICENSE`、`README.md`），仅保留 `config.json`、词表/分词器、索引和 8 个 `.safetensors` 分片后，用 `azd` v1.23.13 执行 `azd ai models custom create` 上传注册。

| BYOW 阶段（2026-04-01，East US 2） | 命令 / 操作 | 实测结果 | 耗时 / 细节 |
|---|---|---|---|
| 1. 请求上传地址 | `azd ai models custom create` | 成功 | < 1 s |
| 2. 上传清理后权重 | 27.5 GB（`Qwen/Qwen3-14B`，8 个 safetensors 分片） | 成功 | 3 分 09 秒（约 150 MB/s） |
| 3. 校验并注册 | 注册 `qwen3-14b-test` 第 1 版 | 成功 | < 1 分钟 |
| 4. 部署自定义模型 | `az cognitiveservices account deployment create`（`FireworksCustom`、`GlobalProvisionedManaged`、容量 80） | 阻塞（`InsufficientQuota`） | 需 80 PTU；当前可用配额为 0 |

2026-04-01 实测的注册输出：

```text
Name:        qwen3-14b-test
Version:     1
Created:     2026-04-01T11:25:10.1447615+00:00
```

同一次测试的部署报错：

```text
InsufficientQuota: This operation requires 80 new capacity in quota
Global Provisioned Managed Throughput Unit - Fireworks,
current available capacity 0.
```

边界：BYOW 只接受合并后的全量原始量化权重（不支持 LoRA adapter，也不支持 GPTQ/AWQ），每个 Project 同时只能有一个自定义模型部署，且仅支持 PTU（[Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md) 同样证实 `FireworksCustom + DataZoneStandard` 会返回仅限 Provisioned 的报错）。截至 2026-05-16 支持的 BYOW 架构包括 Kimi（`K2`、`K2.5`、`K2.6`）、GLM（`4.7`、`4.8`）、`gpt-oss-120b` 和 Qwen（`qwen3-14b`、`qwen3.5-397B-A17B`、`qwen3.5-122B-A10B`）；Llama、Mistral、Phi 不支持（完整矩阵见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md#3-byow-bring-your-own-weights-深度分析)）。

### 结果 4：Fireworks 定价、最小 PTU 门槛与 API 边界

结合公开的 Serverless 单价（2026 年 3 月，[Microsoft Tech Community Blog](https://aka.ms/fireworks-pricing)）与 `Global Provisioned` PTU 门槛（2026-04-09，[Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/provisioned-throughput-onboarding)），实测模型与 `Qwen3-14B` 的成本与起步配额如下：

| 模型 | Serverless 输入 / 缓存 / 输出（美元 / 百万 token） | 最小 Global PTU | PTU 扩容步长 | 每 PTU Input TPM |
|---|---|---:|---:|---:|
| `gpt-oss-120b`（`FW-gpt-oss-120b`） | $0.17 / $0.09 / $0.66（Azure 原生：$0.15 / — / $0.60） | 80 | 40 | 13,500 |
| `Kimi-K2.5`（`FW-Kimi-K2.5`） | $0.66 / $0.11 / $3.30 | 800 | 400 | 530 |
| `DeepSeek-V3.2`（`FW-DeepSeek-v3.2`） | $0.62 / $0.31 / $1.85 | 1,200 | 600 | 1,500 |
| `MiniMax-M2.5`（`FW-MiniMax-2.5`） | $0.33 / $0.03 / $1.32 | 400 | 200 | 3,000 |
| `GLM-5`（`FW-GLM-5`） | 2026 年 3 月价格表未列出 | 700 | 350 | 3,500 |
| `Qwen3-14B`（BYOW） | 仅支持 PTU | 80 | 40 | 4,800 |

2026-04-01 至 2026-05-16 核实的运维边界：

- **PTU 计费与目标。** Fireworks PTU 仅支持 `Global Provisioned`（$1/PTU/hr、月预留 $260/PTU、年预留 $2,652/PTU，与既有 Azure OpenAI Global PTU 预留共享），部署后无论有无流量都持续计费，延迟目标为 99% > 50 tok/s（每 5 分钟 p50）。
- **Serverless 区域与 TPM 配额。** Serverless 仅支持 6 个美国区域（East US、East US 2、Central US、North Central US、West US、West US 3），默认 250K TPM 上限（单部署占 50–100K）。
- **API 版本与模型格式坑点。** 2026-04-03 首发模型调用使用 `api-version=2025-06-01` 返回 HTTP 404，必须用 `2024-10-21`；部署 Azure 原生 `gpt-oss-120b` 时 `--model-format` 必须填 `OpenAI-OSS` 而非 `OpenAI`。

### 结果 5：提示词布局与 x-session-affinity 将 FW-GLM-5.1 缓存命中率提至 99.64%

在 [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-GLM51-Prompt-Cache-on-Azure/) 中，2026-06-23 在目录模型 `FW-GLM-5.1`（`DataZoneStandard` PAYGO，400k TPM / 400 RPM）上运行了 6 组 × 8 会话 × 8 轮 = 384 次成功流式请求（1 轮完整 repeat，每组 N = 64）。提示词布局是最大杠杆，叠加 `x-session-affinity` 进一步把 P95 尾延迟相对无亲和组压低 86.4%。

| 多轮陪伴测试组（2026-06-23，每组 N = 64） | 缓存命中率 | TTFT P50（s） | TTFT P95（s） | 输出速度 P50（tok/s） | 说明 |
|---|---:|---:|---:|---:|---|
| `x-session-affinity`（稳定前缀 + 固定记忆顺序） | 99.64% | 0.1210 | 0.1689 | 93.39 | 实测最佳默认：比动态前缀高 98.34 pp（76.65x）；P50 降 87.5%，P95 降 84.9% |
| 无显式亲和（稳定前缀 + 固定记忆顺序） | 99.63% | 0.1330 | 1.2434 | 100.03 | 命中率接近，但 P95 尾延迟是 `x-session-affinity` 的 7.4 倍（1.2434 对比 0.1689 s） |
| `prompt_cache_key`（稳定布局） | 97.99% | 0.1535 | 0.8557 | 93.39 | 不便加自定义请求头时的请求体级备选方案 |
| `x-session-affinity` + `prompt_cache_key`（稳定布局） | 98.63% | 0.1465 | 0.6725 | 92.67 | 有效，但本轮未优于单独使用 `x-session-affinity` |
| 打乱记忆顺序反模式 | 26.67% | 0.9995 | 1.1872 | 94.12 | 每轮重排记忆块损失 72.97 pp 缓存命中率 |
| 动态前缀反模式 | 1.30% | 0.9690 | 1.1221 | 92.67 | 在 system 人设前放请求 ID 或时间戳直接破坏前缀复用 |

<img src="Fireworks-GLM51-Prompt-Cache-on-Azure/images/companion-multiturn-cache-ttft.png" width="900" alt="2026-06-23 FW-GLM-5.1 多轮陪伴基准双栏图（384 次流式请求）：左图显示提示词缓存命中率从动态前缀 1.30% 和打乱记忆 26.67% 提升到稳定布局的 97.99%–99.64%；右图显示加 x-session-affinity 后服务端 TTFT P50 与 P95 降至 0.1210 s 与 0.1689 s。">

同一 `FW-GLM-5.1` 部署上的三组辅助验证：

- **HF UltraChat 多样提示词（64 条）。** 缓存命中率从冷启动 14.84%（TTFT P50 1.0140 s，墙钟吞吐 873.41 tok/s）升至热态 44.07%（TTFT P50 1.4170 s，墙钟吞吐 1018.59 tok/s）。
- **64 并发非流式冒烟测试。** 缓存命中率从 Round 1 的 71.53%（P50 响应耗时 4.7426 s，完成吞吐 616.70 tok/s）升至 Warm Round 2 的 89.17%（P50 3.8579 s，完成吞吐 774.03 tok/s，0 错误）。
- **精确前缀小探针（105–107 prompt tokens）。** 重复请求命中 99.05%（104/105），改尾部保持 89.72%（96/107），改前缀跌至 4.72%（5/106）。

边界：上述结果为目录模型 PAYGO 下的合成多轮陪伴基线（使用固定 assistant 历史）；客户自定义全量权重模型仅支持 PTU，需要在 PTU 部署上重新测量。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，共 23 项（第 1 步） | 本地机器；实测环境为 Windows 和 Python 3.13.17 | 不到 1 秒 | 不产生 Azure 费用 |
| 注册 `Fireworks.EnableDeploy`，创建 Serverless 部署（第 2 步） | Azure 订阅和 East US 2 的 Microsoft Foundry 资源 | 未记录 | 创建部署没有记录费用；Serverless 调用按 token 计费 |
| Serverless 基准，2026-04-03：8 个部署，每个先发 2 次预热请求，再发 50 次计时请求（第 3 步） | East US 2 的 Serverless 部署（Fireworks 为 `DataZoneStandard`，Azure 原生为 `GlobalStandard`）；客户端机器未记录 | 未记录 | 按 token 计费：Fireworks 单价见[结果 4](#结果-4fireworks-定价最小-ptu-门槛与-api-边界)，Azure 原生单价只记录了 `gpt-oss-120b`；总费用未记录 |
| 从 Hugging Face 下载 `Qwen/Qwen3-14B`，把需要的文件复制到干净目录（第 4 步） | 本地机器 | 未记录 | 不产生 Azure 费用 |
| BYOW 上传 27.5 GB 权重并注册，2026-04-01（第 4 步） | 本地机器的 WSL 里运行 `azd` v1.23.13，上传到 East US 2 的 Foundry Project | 获取上传地址 < 1 s，上传 3 分 09 秒，注册 < 1 分钟 | 上传和注册没有记录价格；BYOW 部署后按 PTU 计费 |
| BYOW 部署，`GlobalProvisionedManaged`，容量 80，2026-04-01（第 4 步） | East US 2 的 Microsoft Foundry 资源 | 未记录；请求被拒，报错 `InsufficientQuota` | 没有部署成功；按最小 80 PTU 计，部署后每小时 80 美元（每 PTU 每小时 1 美元） |
| `FW-GLM-5.1` 精确前缀缓存探针，2026-06-23（第 5 步） | 目录模型 `FW-GLM-5.1`，PAYGO `DataZoneStandard`；区域未记录 | 每次请求 0.96 至 1.95 秒 | 按 token 计费；没有记录 `FW-GLM-5.1` 的单价 |
| `FW-GLM-5.1` 多轮陪伴基准，384 次请求，2026-06-23（第 5 步） | 目录模型 `FW-GLM-5.1`，PAYGO `DataZoneStandard`，400k TPM / 400 RPM；区域未记录 | 未记录 | 按 token 计费；没有记录 `FW-GLM-5.1` 的单价 |
| `FW-GLM-5.1` Hugging Face UltraChat 流式测试，2 轮，每轮 64 次请求 | 同一个 `FW-GLM-5.1` 部署 | 冷启动轮 7.03 秒，热态轮 6.03 秒 | 按 token 计费；没有记录 `FW-GLM-5.1` 的单价 |
| `FW-GLM-5.1` 64 并发冒烟测试，2 轮，每轮 64 次请求 | 同一个 `FW-GLM-5.1` 部署 | Round 1 用时 6.64 秒，Warm Round 2 用时 5.29 秒 | 按 token 计费；没有记录 `FW-GLM-5.1` 的单价 |
| 在 PAYGO `DataZoneStandard` 上部署自定义全量权重 `FW-GLM-5.1`，2026-06-22 | Azure AI Foundry Fireworks；区域未记录 | 未记录；请求被拒，报错 `InvalidRequest`（只支持 Provisioned SKU） | 没有部署成功 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的，第 1 步的命令跑了三次，每次 0.27 至 0.29 秒，unittest 报告 23 项测试用时 0.150 s。BYOW 各阶段的耗时是 [docs/RESULTS_CN.md](docs/RESULTS_CN.md#46-上传并注册模型) 记录的 2026-04-01 实测值。操作步骤表第 2 步的 30 分钟是文档给出的预览注册最长等待时间，不是实测值（[docs/RESULTS_CN.md](docs/RESULTS_CN.md#42-注册-preview-feature)）。[data/](data/) 下的六个基准文件记录了每次请求的耗时和文件的保存时刻（`test_config.timestamp`），没有记录运行的开始时刻，所以基准的总耗时未记录。`FW-GLM-5.1` 的耗时取自 [cache_probe_results.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/cache_probe_results.json) 的 `elapsed_sec`，以及 [hf_ultrachat_streaming_summary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/hf_ultrachat_streaming_summary.json) 和 [loadtest_summary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/loadtest_summary.json) 的 `wall_sec`。[companion_multiturn_summary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/companion_multiturn_summary.json) 没有记录墙钟时间。自定义部署的日期和报错见 [custom_paygo_boundary.json](Fireworks-GLM51-Prompt-Cache-on-Azure/data/custom_paygo_boundary.json)。所有阶段都没有用 Azure 虚拟机，所以不涉及虚拟机目录价；token 和 PTU 单价取自结果 4（Microsoft Tech Community Blog，2026 年 3 月；Microsoft Learn，2026-04-09）。表里没有计算 token 账单：2026-04-03 的文件只记录了输出 token，没有记录输入 token，本目录也没有记录 `FW-GLM-5.1` 的单价。表里也不含上传权重的存储费用、网络流量和部署闲置的时间。

## Fireworks 与 Azure 原生的差异

| 维度 | Azure 原生（`GlobalStandard`） | Microsoft Foundry 上的 Fireworks（`DataZoneStandard` / `GlobalProvisionedManaged`） |
|---|---|---|
| 模型权重 | 目录双方均有条目时使用相同开放权重 | 相同开放权重，并额外支持 BYOW 全量权重上传（2026-05-16 的 Learn 页面列出 4 个架构；DeepSeek 只在导入页面出现） |
| 推理引擎 | Azure 原生托管推理栈 | Fireworks FireAttention 引擎加面向负载的优化器 |
| 目录模型数（截至 2026-05-16） | 视 Foundry 目录而定 | 12 个目录模型（`FW-` 前缀；本目录实测了首发 5 款） |
| 数据边界与 SLA | 数据留在 Azure 内；支持 EU Data Boundary；按部署类型提供 SLA | 数据与 Fireworks 共享；排除在 EU Data Boundary 外；Public Preview 无 SLA |
| 微调与 LoRA | 指定 Foundry 模型支持微调 | Preview 不支持微调；BYOW 只接受合并后的全量权重 |

完整 12 模型目录、BYOW 架构支持表以及五种部署路线对照（含 Fireworks 自有平台和自建 vLLM）见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)。

## 操作步骤

以下步骤用于在自己的 Azure 订阅里复现离线测试、Serverless 基准对比、BYOW 上传和 `FW-GLM-5.1` Prompt Cache 验证。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 拉取本目录并运行 23 项离线测试 | `git sparse-checkout`、`python -m unittest discover -s tests` | 数秒 |
| 2 | 本地机器 | 注册 Fireworks 预览功能并部署 Serverless 模型 | `az feature register`、`az cognitiveservices account deployment create` | 预览注册最长等待 30 分钟 |
| 3 | 本地机器 | 运行 Fireworks 与 Azure 原生 Serverless 基准并清理部署 | `pip install -r requirements.txt`、`python3 scripts/fw_vs_native_benchmark_v2.py ...` | 未记录 |
| 4 | 本地机器 | 清理权重目录、上传注册 BYOW 模型（部署需 PTU 配额） | `azd auth login`、`azd ai models custom create` | 2026-04-01 实测 27.5 GB 上传 3 分 09 秒 + 注册 < 1 分钟 |
| 5 | 本地机器 | 运行 `FW-GLM-5.1` Prompt Cache 探针、参数校验与多轮基准 | `cd Fireworks-GLM51-Prompt-Cache-on-Azure`、`python scripts/cache_probe.py ...` | 未记录 |

前置条件：

- **仅运行离线测试。** 只需 Python 3.10+ 标准库，不需要 Azure 订阅、公网访问或第三方依赖包。
- **Serverless 基准（第 2–3 步）。** 已注册 `Microsoft.CognitiveServices/Fireworks.EnableDeploy` 的 Azure 订阅、位于 6 个支持美国区域之一（实测 East US 2）的 Microsoft Foundry 资源、Azure CLI（`az`），以及 `requirements.txt` 中的 `openai` 包。
- **BYOW 上传与部署（第 4 步）。** `azd` CLI（实测 v1.23.13）、用于下载权重的 `huggingface_hub`、本地约 28 GB 磁盘空间存放 `Qwen/Qwen3-14B`（复制到干净目录需两倍空间），以及通过 https://aka.ms/fireworks-quota 获批的 Fireworks `GlobalProvisionedManaged` PTU 配额（默认配额为 0）。
- **`FW-GLM-5.1` Prompt Cache 章节（第 5 步）。** Azure AI Foundry 上已部署的 `FW-GLM-5.1` 端点、面向 `https://cognitiveservices.azure.com` 的 Microsoft Entra 令牌（或启用本地认证时的 API key），以及 `Fireworks-GLM51-Prompt-Cache-on-Azure/requirements.txt` 中的依赖（`aiohttp==3.13.5`、`datasets==4.8.5`、`huggingface_hub==1.15.0`）。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Fireworks-on-Azure-Foundry
cd Agents/Fireworks-on-Azure-Foundry

python -m unittest discover -s tests -v
```

预期结尾输出（无需登录 Azure）：

```text
Ran 23 tests in <n>s

OK
```

### 2. 注册 Fireworks 预览功能并部署 Serverless 模型

```bash
az feature register --namespace "Microsoft.CognitiveServices" --name "Fireworks.EnableDeploy"
az provider register -n Microsoft.CognitiveServices
az feature show --namespace "Microsoft.CognitiveServices" --name "Fireworks.EnableDeploy" -o table

az cognitiveservices account deployment create \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "fw-kimi-k25" \
  --model-name "FW-Kimi-K2.5" \
  --model-version "1" \
  --model-format "Fireworks" \
  --sku-name "DataZoneStandard" \
  --sku-capacity 100

az cognitiveservices account deployment create \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "kimi-k25-native" \
  --model-name "Kimi-K2.5" \
  --model-version "1" \
  --model-format "MoonshotAI" \
  --sku-name "GlobalStandard" \
  --sku-capacity 100
```

等待 `az feature show` 显示 `Registered` 后再创建 Fireworks 部署。

### 3. 运行 Fireworks 与 Azure 原生基准测试

```bash
pip install -r requirements.txt

python3 scripts/fw_vs_native_benchmark_v2.py \
  --endpoint "https://<your-resource>.cognitiveservices.azure.com/" \
  --api-key "<your-api-key>" \
  --iterations 10 \
  --deployments fw-kimi-k25 kimi-k25-native \
  --output data/my_benchmark.json
```

预期输出格式（取自 2026-04-03 Kimi K2.5 实测）：

```text
======================================================================
COMPARISON TABLE (after outlier removal)
======================================================================
Metric                    | FW-Kimi-K2.5 (Fireworks Engine)  | Kimi-K2.5 (Azure Native)
-----------------------------------------------------------------------------------------------
TTFT P50 (s)              | 1.4543                           | 1.0245
TPS P50 (all)             | 135.52                           | 46.325
TPS Mean (all)            | 135.1676                         | 45.813
TPS P50 (content)         | 47.47                            | 12.66

Results saved to: data/my_benchmark.json
```

测完后立即删除测试部署，释放 250K TPM 配额并避免持续费用：

```bash
az cognitiveservices account deployment delete \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "fw-kimi-k25"

az cognitiveservices account deployment delete \
  --name "<your-foundry-resource>" \
  --resource-group "<your-resource-group>" \
  --deployment-name "kimi-k25-native"
```

### 4. 上传并注册 BYOW 自定义模型

把模型配置、词表/分词器、分片索引和 `.safetensors` 权重复制到干净目录，独立于 `az` 完成 `azd` 登录，上传并注册；PTU 配额获批后再执行部署命令：

```bash
mkdir ~/fireworks-byow-test/qwen3-14b-clean
cd ~/fireworks-byow-test/qwen3-14b
cp config.json generation_config.json merges.txt vocab.json \
   tokenizer.json tokenizer_config.json model.safetensors.index.json \
   model-*.safetensors \
   ~/fireworks-byow-test/qwen3-14b-clean/

export BROWSER=""
azd auth login --tenant-id "<tenant-id>" --use-device-code

azd ai models custom create \
  --project-endpoint "https://<resource>.services.ai.azure.com/api/projects/<project>" \
  -s "<subscription-id>" \
  --name "qwen3-14b-test" \
  --base-model "azureml://registries/azureml-fireworks/models/FW-Qwen3-14B/versions/1" \
  --publisher "Fireworks" \
  --source "<path-to-clean-model-dir>/"

az cognitiveservices account deployment create \
  --name "<foundry-resource>" \
  --resource-group "<rg>" \
  --deployment-name "qwen3-14b-byow" \
  --model-name "qwen3-14b-test" \
  --model-version "1" \
  --model-format "FireworksCustom" \
  --model-source "<project-resource-id>" \
  --sku-name "GlobalProvisionedManaged" \
  --sku-capacity 80
```

预期注册输出（见结果 3）：`Name: qwen3-14b-test`、`Version: 1`、`Created: <timestamp>`。部署一步需要获批的 Fireworks PTU 配额（`Qwen3-14B` 需 `--sku-capacity 80`）。

### 5. 运行 FW-GLM-5.1 Prompt Cache 检查

```bash
cd Fireworks-GLM51-Prompt-Cache-on-Azure
pip install -r requirements.txt

export FIREWORKS_AZURE_ENDPOINT="https://<your-ai-services-account>.cognitiveservices.azure.com/"
export FIREWORKS_DEPLOYMENT="<your-deployment-name>"
export FIREWORKS_BEARER_TOKEN="<entra-access-token>"

python scripts/cache_probe.py \
  --endpoint "$FIREWORKS_AZURE_ENDPOINT" \
  --deployment "$FIREWORKS_DEPLOYMENT" \
  --output data/my-cache-probe.jsonl

python scripts/verify_glm51_request_parameters.py \
  --endpoint "$FIREWORKS_AZURE_ENDPOINT" \
  --deployment "$FIREWORKS_DEPLOYMENT" \
  --bearer-token "$FIREWORKS_BEARER_TOKEN" \
  --runs 2 \
  --output data/request-parameter-verification.jsonl \
  --summary data/request-parameter-verification-summary.csv

python scripts/companion_multiturn_loadtest.py \
  --endpoint "$FIREWORKS_AZURE_ENDPOINT" \
  --deployment "$FIREWORKS_DEPLOYMENT" \
  --sessions 8 \
  --turns 8 \
  --repeats 1 \
  --groups no_affinity x_session_affinity prompt_cache_key best_practice_both dynamic_prefix_antipattern shuffled_memory_antipattern \
  --concurrency 8 \
  --max-tokens 12 \
  --request-timeout 45 \
  --output-dir data/my-companion-run
```

在 `cache_probe.py` 或 `verify_glm51_request_parameters.py` 的第二次重复调用中，确认返回 `http: 200` 且 `cached_tokens / prompt_tokens` 跃升（精确前缀重复时在 0.90 以上）。HF UltraChat 与 64 并发冒烟测试命令见 [Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md](Fireworks-GLM51-Prompt-Cache-on-Azure/README-CN.md)。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `ERROR: Provide --api-key or set AZURE_API_KEY environment variable` | 给基准脚本传入 `--api-key "<key>"`，或在当前终端导出 `AZURE_API_KEY` |
| Foundry 门户里看不到 Fireworks 模型 | 运行 `az feature register --namespace "Microsoft.CognitiveServices" --name "Fireworks.EnableDeploy"`，等状态变为 `Registered` |
| WSL 下 `azd auth login` 卡住或未完成即退出 | 先执行 `export BROWSER=""` 并加 `--use-device-code`，不要用 `\| head` 截断输出（SIGPIPE 会终止登录）；注意 `azd` 与 `az` 认证相互独立 |
| `ValidationError`：`38 of 55 files do not have .safetensors extension` | 只复制 `config.json`、词表/分词器、分片索引和 `model-*.safetensors` 到干净目录，剔除 `.lock`、`.metadata`、`.gitattributes`、`LICENSE` 和 `README.md` |
| `InsufficientQuota: ... Global Provisioned Managed Throughput Unit - Fireworks, current available capacity 0` | 通过 https://aka.ms/fireworks-quota 申请 Fireworks PTU 配额（如表单未列出 Qwen，在 Comments 中写明 BYOW 自定义模型） |
| 首发 Fireworks 模型推理返回 HTTP 404 | 改用 `api-version=2024-10-21`（`scripts/fw_vs_native_benchmark_v2.py` 已固定该版本）；`2025-06-01` 返回 HTTP 404 |
| 部署 Azure 原生 `gpt-oss-120b` 报错 `ModelNotSupported` | 将 `--model-format` 改为 `OpenAI-OSS` 而非 `OpenAI` |
| 多模型基准测试触发 Fireworks TPM 配额不足 | 默认上限 250K TPM（每部署占 50–100K）；分批执行：部署、测试、删除后再测下一个模型 |
| `Provide --endpoint/--deployment or FIREWORKS_AZURE_ENDPOINT/FIREWORKS_DEPLOYMENT.` 或 `Provide --bearer-token or --api-key...` | 导出 `FIREWORKS_AZURE_ENDPOINT`、`FIREWORKS_DEPLOYMENT` 与 `FIREWORKS_BEARER_TOKEN`（受众为 `https://cognitiveservices.azure.com`），或通过命令行参数传入 |
| `FW-GLM-5.1` 脚本遇到 HTTP 401、HTTP 429 或非流式缺少 TTFT | 401 时重新获取面向 `https://cognitiveservices.azure.com` 的令牌；429 时调低 `--concurrency` 或 `--max-tokens`；测 TTFT 改用流式脚本（`companion_multiturn_loadtest.py` 或 `streaming_ttft_loadtest.py`） |

