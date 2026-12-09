# 开源模型 SWE-bench 评测实战指南

[![SWE-bench Verified](https://img.shields.io/badge/Dataset-SWE--bench%20Verified-2e86c1)](https://huggingface.co/datasets/princeton-nlp/SWE-Bench_Verified)
[![mini-swe-agent](https://img.shields.io/badge/Agent-mini--swe--agent%20v2.4.6-148f77)](https://github.com/SWE-agent/mini-swe-agent/tree/v2.4.6)
[![SWE-bench](https://img.shields.io/badge/Harness-f7bbbb2-ca6f1e)](https://github.com/SWE-bench/SWE-bench/commit/f7bbbb2ccdf479001d6467c9e34af59e44a840f9)
[![Python](https://img.shields.io/badge/Python-3.12-3776ab)](https://www.python.org/)
[![Offline tests](https://img.shields.io/badge/Offline%20tests-58%20unittest-0078D4)](docs/TESTING_CN.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/oss-model-swebench-playbook-ci.yml/badge.svg?branch=master)](https://github.com/david-xinyuwei/david-share/actions/workflows/oss-model-swebench-playbook-ci.yml)

作者：魏新宇 · [English](README.md)

## 目的

本指南用于测量开源权重及微调后 OSS 模型在微软四条部署路径上的 SWE-bench Verified 准确率：Azure GPU VM、AI Foundry OSS Serverless、AI Foundry Managed Compute 和 AI Foundry / Fireworks。本 Repo 只提供端点配置与可审计的缝合层：Agent 循环使用官方 `mini-swe-agent` `v2.4.6`，评分走固定提交 `f7bbbb2` 的官方 SWE-bench Docker harness，因此结果可与公开发表的 SWE-bench 分数直接对比。封存运行与离线门禁回答以下 5 个问题：

1. 一套冻结的 `mini-swe-agent` 与官方 SWE-bench Docker harness 流水线能否评测 Azure GPU VM 上的自托管模型，且 MiMo-V2.5-Pro 在冻结的 500 条 predictions 上得分是多少？
2. 同一套流水线能否端到端跑通 AI Foundry OSS Serverless（`DeepSeek-V4-Flash`）的工具预检与官方 Docker 评分？
3. 同一套流水线能否通过 `azure_foundry` 端点模式端到端跑通 AI Foundry / Fireworks（`FW-GLM-5.1`）？
4. 当 `disableLocalAuth=true` 时，AI Foundry Managed Compute（1 张 `A100_80GB` 上的 `Qwen3-4B`，使用 Microsoft Entra ID）能否完成生成与官方汇总，声明边界是什么？
5. 离线校验、对比合同检查、清单分片与冻结争议集门禁如何在不调用线上 API 的情况下保持跨平台对比可审计？

结果见 [实现效果](#实现效果)。组件角色、对比合同、服务拓扑、产物与安全边界见 [对比合同与服务拓扑](#对比合同与服务拓扑)。复现整条流程或运行离线测试见 [操作步骤](#操作步骤) 与 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

<img src="images/swebench_workflow.png" width="900" alt="SWE-bench 评测开源模型的 5 个阶段：Verified Task、mini-swe-agent 生成、冻结产物、官方 Docker Harness 与官方结果（Resolved 或 Not-Pass）">

图示说明：这 5 个阶段将 Agent 生成（`mini-swe-agent` 产出 `preds.json` 与 `*.traj.json`）与官方 Docker 判分（`swebench.harness.run_evaluation` 产出 `Resolved` 或未通过结果）清晰隔离。本图由 `scripts/generate_workflow_diagram.py` 生成，为原创架构图。

开始之前要知道 4 点：

- **测试日期与范围：** 封存的线上验证运行于 `2026-07-31` 至 `2026-08-02`，原始记录保存在 `examples/`；封存之后未重跑线上 API 调用。
- **固定版本：** `mini-swe-agent==2.4.6`、SWE-bench `4.1.0`（固定源码提交 `f7bbbb2ccdf479001d6467c9e34af59e44a840f9`）、Docker `29.1.3` 与 Python `3.12`。
- **结论边界：** 单题 pipeline canary 只验证传输、tool calling、Agent 循环和官方汇总兼容性，不代表模型准确率；MiMo-V2.5-Pro 的 `360` / `500`（`72.00%`）是对既有冻结 predictions 的官方评测，并未为该全量分数重跑生成阶段。
- **端点模式：** 仅支持 `openai_compatible` 和 `azure_foundry`。默认使用 Key 认证（`MODEL_API_KEY`，自托管 GPU VM 可用 `EMPTY`）；当 Managed Compute 资源启用 `disableLocalAuth=true` 时改用 `AZURE_AD_TOKEN`。

## 实现效果

按工作的先后顺序，5 个结果：

1. [Azure GPU VM 实时 Canary 与 MiMo-V2.5-Pro 500 题评分](#结果-1azure-gpu-vm-实时-canary-与-mimo-v25-pro-500-题评分)：实时流水线 canary 为 `1` Resolved / `0` Error（生成 `34` s、官方评分 `24.38` s）；冻结 `500` 条 predictions 官方评分为 `360` Resolved / `500` submitted（`72.00%`）、`112` Unresolved、`27` Empty、`1` Error（harness 超时 `1800` s）。
2. [AI Foundry OSS Serverless 跑通 DeepSeek-V4-Flash](#结果-2ai-foundry-oss-serverless-跑通-deepseek-v4-flash)：HTTP `200` 工具预检（`1` 次 tool call）、`1` 个非空补丁，官方评分 `24.00` s，结果 `1` Resolved / `0` Error。
3. [AI Foundry Fireworks 部署跑通 FW-GLM-5.1](#结果-3ai-foundry-fireworks-部署跑通-fw-glm-51)：HTTP `200` 工具预检（`1` 次 tool call）、`1` 个非空补丁，官方评分 `24.44` s，结果 `1` Resolved / `0` Error。
4. [AI Foundry Managed Compute 跑通 Qwen3-4B](#结果-4ai-foundry-managed-compute-跑通-qwen3-4b)：`1` 张 `A100_80GB` 控制面创建耗时 `1061` s，在 `40` 步内产出 `27798` 字节非空补丁，官方汇总 `0` Resolved / `1` Unresolved / `0` Empty / `0` Error。
5. [离线校验与对比审计门禁](#结果-5离线校验与对比审计门禁)：`4` 个测试模块共 `58` 个离线 `unittest` 测试，覆盖 `6` 种对比分类、无重叠清单分片与冻结争议替换（`6` 题示例中的 `4` 条争议替换后得 `50.0%`）。

数据来源：结果 1 至 4 来自 `2026-07-31` 至 `2026-08-02` 在外部 `x86_64` Docker `29.1.3` 评测主机上封存的 YAML 记录，分别驱动自托管 SGLang（`8` × MI300X、TP8）与 Microsoft Foundry 端点；结果 5 来自 [docs/TESTING_CN.md](docs/TESTING_CN.md) 记录的 `make validate` 与 `make test`，校验对象包括 [examples/parity-reference.toml](examples/parity-reference.toml)、[examples/parity-candidate.toml](examples/parity-candidate.toml) 以及下表链接的封存 YAML 记录。

```mermaid
flowchart LR
  R[Reference<br/>endpoint] --> V[Azure GPU VM]
  R --> S[AI Foundry OSS<br/>Serverless]
  R --> F[AI Foundry /<br/>Fireworks]
  R --> M[AI Foundry<br/>Managed Compute]
  V --> G[Same Agent<br/>Same dataset<br/>Official harness]
  S --> G
  F --> G
  M --> G
```

| 路径 | 证据 | 状态 |
|---|---|---|
| Azure GPU VM / 本地部署 | MiMo-V2.5-Pro：本 Repo 真实 Agent 生成链路，加上冻结 500 条 predictions 的官方评分 | [Live pipeline：1 Resolved / 0 Error](examples/live-azure-gpu-vm-mimo-v25-pro-scored-canary.yaml)；[冻结 predictions 全量评分：360 Resolved / 500 submitted（72.00%），27个Empty，1 个 harness timeout](examples/live-azure-gpu-vm-mimo-v25-pro-full500.yaml) |
| AI Foundry OSS Serverless | DeepSeek-V4-Flash、tool 预检、单题 Agent 运行与官方 harness | [1 Resolved / 0 Error](examples/live-foundry-direct-deepseek-v4-flash-scored-canary.yaml) |
| AI Foundry / Fireworks | FW-GLM-5.1 deployment、tool 预检、单题 Agent 运行与官方 harness | [1 Resolved / 0 Error](examples/live-foundry-fw-glm51-scored-canary.yaml) |
| AI Foundry Managed Compute | 单卡 A100 上的 Qwen3-4B、Entra 认证、非空 patch 与官方 aggregate | [0 Resolved / 1 Unresolved / 0 Empty / 0 Error；流水线已验证，不声明准确率](examples/live-foundry-managed-compute-scored-canary.yaml) |

### 结果 1：Azure GPU VM 实时 Canary 与 MiMo-V2.5-Pro 500 题评分

`2026-08-02` 的实时 `openai_compatible` canary 访问自托管 MiMo-V2.5-Pro（`8` × MI300X、TP8、SGLang 提交 `a2fd773ab43f960f5f2c29b5c592b0ca43c5ba8f`），在 `astropy__astropy-7166` 上以 `0` 个 provider metadata 错误、耗时 `34` s 生成 `549` 字节补丁，官方评分 `24.38` s 通过：

```text
provider-preflight: PASS http_status=200 tool_calls=1
generation: PASS predictions=1 nonempty_patches=1 provider_metadata_errors=0
official-harness: resolved=1 unresolved=0 empty=0 errors=0
PIPELINE_CANARY=PASS outcome=Resolved resolved=1 unresolved=0 empty=0 errors=0
```

`2026-08-01` 的官方 SWE-bench `4.1.0` harness 对冻结 `500` 条 MiMo-V2.5-Pro predictions 完成评分且算术闭合（`360 + 112 = 472` 已完成；`472 + 27 + 1 = 500` 已提交；`27` 个 Empty 补丁保留在分母中；`1` 个错误为 `sympy__sympy-19040` 触发 `1800` s 超时）。首轮运行遇到 Docker Hub 限流（`dockerhub_429=248`、`image_pull_failure=2`）后，使用相同 predictions 与 `run_id` 续跑并保留了已完成报告：

```text
initial infrastructure failure: dockerhub_429=248 image_pull_failure=2
recovery: same predictions and run_id; completed reports were preserved
final: resolved=360 unresolved=112 empty=27 errors=1 submitted=500
error: sympy__sympy-19040 timed out after 1800 seconds
```

`2026-08-01` 该次官方 harness 运行的原始终端输出，作为一手证据保留。末尾汇总块即为上述数字出处：

<img src="images/mimo_swebench_harness_console.png" width="900" alt="MiMo-V2.5-Pro 500 题官方 SWE-bench harness 终端输出截图，显示 360 resolved、112 unresolved、27 empty patches 与 1 timeout error">

结论边界：`1` 题 canary 只证明兼容性，且 `360` / `500`（`72.00%`）来自冻结 predictions 的官方评分，未重跑生成阶段。

### 结果 2：AI Foundry OSS Serverless 跑通 DeepSeek-V4-Flash

`2026-08-01`，`DeepSeek-V4-Flash`（模型版本 `2026-04-23`、SKU `GlobalStandard`）通过 `azure_foundry` 与 Key 认证在 `astropy__astropy-7166` 上完成预检、Agent 生成与官方 Docker 评分（官方评分耗时 `24.00` s）：

```text
provider-preflight: PASS http_status=200 tool_calls=1
generation: PASS predictions=1 nonempty_patches=1
official-harness: resolved=1 unresolved=0 empty=0 errors=0
SCORED_CANARY=PASS resolved=1 unresolved=0 empty=0 errors=0
```

结论边界：仅限 `1` 题兼容性门禁（`accuracy_estimate: false`），未在该端点执行全量 `500` 题生成。

### 结果 3：AI Foundry Fireworks 部署跑通 FW-GLM-5.1

`2026-08-01`，`FW-GLM-5.1` deployment 通过 `azure_foundry` 路由与 Key 认证在 `astropy__astropy-7166` 上完成预检、Agent 生成与官方 Docker 评分（官方评分耗时 `24.44` s）：

```text
provider-preflight: PASS http_status=200 tool_calls=1
generation: PASS predictions=1 nonempty_patches=1
official-harness: resolved=1 unresolved=0 empty=0 errors=0
SCORED_CANARY=PASS resolved=1 unresolved=0 empty=0 errors=0
```

结论边界：仅限 `1` 题兼容性门禁（`accuracy_estimate: false`）。本指南范围仅包含 Microsoft Foundry `azure_foundry` 端点。

### 结果 4：AI Foundry Managed Compute 跑通 Qwen3-4B

`2026-08-01`，`GlobalManagedCompute` 上的 `Qwen3-4B`（`1` × `A100_80GB`、`disableLocalAuth=true`、Microsoft Entra ID 认证）控制面创建耗时 `1061` s，通过工具预检后，以 `AGENT_STEP_LIMIT=40` 在 `sympy__sympy-20590` 上生成 `27798` 字节非空补丁，并以 `0` 基础设施错误完成官方汇总：

```text
control-plane: Succeeded elapsed=1061s accelerator=A100_80GB capacity=1
provider-preflight: PASS http_status=200 tool_calls=1
generation: PASS predictions=1 nonempty_patches=1 exit_status=Submitted step_limit=40
official-harness: resolved=0 unresolved=1 empty=0 errors=0
SCORED_CANARY=PASS resolved=0 unresolved=1 empty=0 errors=0
```

此次封存运行替代了 `2026-07-31` 的 [历史未就绪记录](examples/live-foundry-managed-compute-pending.yaml)（当时 `models_list` 通过但 `chat_completion` 返回 HTTP `500` `Model service is unavailable`）以及早前 `astropy__astropy-7166` 上 `AGENT_STEP_LIMIT=12` 产出 `Empty` 的运行。验证后已删除该部署（确认返回 `404`，订阅 `A100_80GB` 配额从 `2` / `8` 回到 `1` / `8`）。结论边界：流水线已验证（`0` Resolved / `1` Unresolved / `0` Empty / `0` Error），不声明模型准确率。

### 结果 5：离线校验与对比审计门禁

离线验证套件（`make validate` 与 `make test`）在不调用外部 API 或 Docker 的前提下执行 `4` 个模块共 `58` 个 `unittest` 用例，覆盖 predictions 完整性、生效配置审计、`6` 种对比合同分类、确定性清单分片、冻结争议替换（`6` 题示例中的 `4` 条争议替换后得 `3` Resolved、`50.0%`）、Shell 包装守卫、架构图复现以及 README 与 YAML 证据一致性。详见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

线上运行的墙钟耗时主要由模型服务吞吐决定，而不是 harness：生成时间 ≈ 任务数 × 每题 Agent 轮次 × 每轮 tokens ÷ 服务吞吐。官方 Docker 评分与模型无关。实测参考点：

| 阶段 | 实测墙钟 |
|---|---|
| 单题 pipeline canary（任一平台） | MiMo-V2.5-Pro 上生成 `34` s + 官方评分 `24.38` s（[实现效果](#实现效果) 下链接的 Azure GPU VM canary 记录）；工具预检和总耗时未记录 |
| 500 题生成：MiMo-V2.5-Pro（MoE，约 1 TB [FP8 权重](https://huggingface.co/XiaomiMiMo/MiMo-V2.5-Pro)）在单节点 8 × MI300X、TP8 | 约 5 小时（commit `719dd0c4` 记录） |

官方 Docker 评分耗时取决于评测主机的 CPU 核数、磁盘速度、镜像缓存和 worker 数，本 Repo 未做基准测量。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（`make test`），第 1 步 | 自己的机器，不用 Azure 资源；在原生 Windows 上计时 | `58` 个测试不到 35 秒 | 无 Azure 费用 |
| Managed Compute 部署到 `Succeeded`，Qwen3-4B（`2026-08-01`） | AI Foundry Managed Compute，`1` × `A100_80GB`，`GlobalManagedCompute` | `1061` 秒，约 18 分钟 | 未计价：没有记录 VM 规格和区域 |
| 单题 canary，MiMo-V2.5-Pro（`2026-08-02`） | 模型：Azure GPU VM，`8` × MI300X，TP8，SGLang；Agent 和评分：Docker 主机 | 生成 `34` 秒，官方评分 `24.38` 秒；工具预检未记录 | 未计价：GPU VM 和 Docker 主机的规格都没有记录 |
| 单题 canary，DeepSeek-V4-Flash（`2026-08-01`） | 模型：AI Foundry OSS Serverless，`GlobalStandard`；Agent 和评分：Docker 主机 | 官方评分 `24.00` 秒；工具预检和生成未记录 | 未计价：按 token 计费，但没有记录 token 数和单价，也没有记录 Docker 主机规格 |
| 单题 canary，FW-GLM-5.1（`2026-08-01`） | 模型：AI Foundry / Fireworks；Agent 和评分：Docker 主机 | 官方评分 `24.44` 秒；工具预检和生成未记录 | 未计价：按 token 计费，但没有记录 token 数和单价，也没有记录 Docker 主机规格 |
| 单题 canary，Qwen3-4B（`2026-08-01`） | 模型：上面那个 Managed Compute 部署；Agent 和评分：Docker 主机 | 未记录 | 未计价：两边的 VM 规格都没有记录 |
| 500 题生成，MiMo-V2.5-Pro | 上表写的 `8` × MI300X，TP8 | 本目录没有记录 | 未计价：没有记录 VM 规格 |
| 冻结的 500 条 predictions 官方评分，MiMo-V2.5-Pro（`2026-08-01`） | 记录里没有写明的 Docker 主机，`--max_workers 2` | 第一轮未记录；续跑那一轮评完 `250` 个实例，用了 `2:29:13`（时:分:秒） | 未计价：没有记录主机规格 |

数据来源：部署和单题各阶段的耗时取自这几份记录的 `elapsed_seconds` 字段：[实现效果](#实现效果) 下表格里链接的 Azure GPU VM canary 记录，以及 [live-foundry-direct-deepseek-v4-flash-scored-canary.yaml](examples/live-foundry-direct-deepseek-v4-flash-scored-canary.yaml)、[live-foundry-fw-glm51-scored-canary.yaml](examples/live-foundry-fw-glm51-scored-canary.yaml) 和 [live-foundry-managed-compute-scored-canary.yaml](examples/live-foundry-managed-compute-scored-canary.yaml)。表中的 Docker 主机是一台外部 `x86_64` Docker `29.1.3` 主机，这几次 canary 的 Agent 和官方评分都在它上面运行。续跑那一轮和它的 `2:29:13` 读自 [harness 终端截图](images/mimo_swebench_harness_console.png) 的进度条；那 `250` 个实例就是第一轮拉取镜像失败的实例（[live-azure-gpu-vm-mimo-v25-pro-full500.yaml](examples/live-azure-gpu-vm-mimo-v25-pro-full500.yaml) 里的 `dockerhub_429=248` 和 `image_pull_failure=2`，这份记录也写明了 `--max_workers 2`）。离线测试的耗时来自 `2026-12-09` 在原生 Windows 上运行一次 `python -m unittest discover -s tests -v`，`58` 个测试里有 `14` 个因为 [docs/TESTING_CN.md](docs/TESTING_CN.md) 列出的 Linux 专属原因失败；Linux 上的耗时没有记录。没有一行能计价：这些文件没有记录 Azure VM 规格、区域和 token 数，所以无法套用 Azure Retail Prices API 的目录价（Linux 按需付费，`2026-12-08` 读取）。上表的约 5 小时，本目录没有日志记录（只有 commit `719dd0c4` 的提交说明写明）；500 条 predictions 的评分也没有重跑生成（`generation_rerun_for_this_result: false`）。不包含：按 token 计的费用、存储、网络、VM 空闲时间，以及 `2026-07-31` [历史未就绪记录](examples/live-foundry-managed-compute-pending.yaml) 里的那次 Managed Compute 部署。

## 对比合同与服务拓扑

### 组件角色与两种 Harness

SWE-bench 评测的是软件工程 Agent，而不是单次文本回答：

```mermaid
flowchart LR
  E[Model endpoint] --> A[mini-swe-agent]
  A --> P[preds.json and trajectories]
  P --> H[Official SWE-bench Docker harness]
  H --> R[Per-case reports and aggregate JSON]
```

生成与评分必须分开：

| 阶段 | 产物 | 权威依据 |
|---|---|---|
| Agent 生成 | 候选 patch 和 trajectory | 冻结的模型、Agent、prompt、tools、sampling 与重试合同 |
| 官方评测 | `Resolved`、`Unresolved`、`Empty` 和 `Error` | 生产方文档规定的 `swebench.harness.run_evaluation` CLI |

空 patch 仍计入完整分母，贡献 `0` 个 Resolved。只有基础设施 Error 为 `0` 或已明确限定范围，分数才可用于结论。

<img src="images/swebench_roles.png" width="900" alt="SWE-bench 运行中的四个组件角色：考卷（SWE-bench Verified）、考生（被测模型）、手脚（mini-swe-agent）与裁判（swebench.harness）">

图示说明：平台选择只改变被测模型（`Candidate`），而 Agent harness（`mini-swe-agent`）与官方 Test harness（`swebench.harness`）在所有端点上完全一致。本图由 `scripts/generate_roles_diagram.py` 生成，为原创架构图。

| 组件 | 角色 | 做什么 |
|---|---|---|
| SWE-bench Verified | 考卷 | 提供每道题的 issue 文本、代码库快照和官方测试 |
| 被测模型 | 考生 | 跑在你的 endpoint 上，思考任务并输出 shell 命令和最终 patch |
| mini-swe-agent | 手脚 | 给模型一个 `bash` 工具，执行每条命令并回传输出，最后写出 `preds.json` |
| SWE-bench harness | 裁判 | 为每道题恢复一个 Docker 镜像，应用 patch，跑项目测试，判定结果 |

`harness` 在这条流水线里指两件不同的事，混淆它们是常见误解来源：

| | Agent harness | Test harness |
|---|---|---|
| 实现 | `mini-swe-agent` | `swebench.harness` |
| 提示词模板 | 它拥有，并会发给被测模型 | 没有 |
| 模型调用 | 有，它就是调用方 | 没有 |
| Docker 用途 | 模型跑命令的工作台 | 跑测试判分的考场 |
| 可替换吗 | 可以，但分数会随之变化 | 不可以，它定义了分数 |

裁判只读 `preds.json`，因此它无法分辨 patch 来自哪个 endpoint。平台选择只影响考生这一环。

### 对比合同

比较不同 endpoint 前必须冻结：

| 必须保持一致 | 作为被测变量时可以不同 |
|---|---|
| 数据集 revision 与分母 | Endpoint 与认证方式 |
| 模型 family 与 weight revision | Serving runtime 与 accelerator |
| Agent 源码、prompt、tools、limits 与 sampling | Deployment topology |
| 生成并发与重试规则 | 明确声明的 fine-tuned weights |
| Harness commit、image、timeout、cache 与 clean 策略 | 其他内容都不能变化 |

使用 Repo 内置比较器：

```bash
python scripts/compare_run_contracts.py \
  --reference examples/parity-reference.toml \
  --candidate examples/parity-candidate.toml \
  --scenario platform_migration \
  --output runs/parity-report.json
```

| 分类 | 含义 |
|---|---|
| `MODEL_AND_METHOD_ALIGNED` | 同一模型的迁移对比 |
| `FINETUNING_METHOD_ALIGNED` | 受控的 base 与 fine-tuned 对比 |
| `MODEL_SELECTION_METHOD_ALIGNED` | 模型不同，但评测方法一致 |
| `METHOD_ALIGNED` | 方法一致，但至少一个 identity hash 未验证 |
| `ADAPTED_RUN` | 显式接受了会影响行为的差异 |
| `NOT_COMPARABLE` | 不得发布迁移差值 |

### 超大自托管模型的服务拓扑

对超大自托管模型（数百 B 参数、MoE），serving topology 对评测总耗时和稳定性的影响往往超过加速卡本身的速度差异。Agentic 评测流量不同于在线服务流量：

| 特征 | Agentic 评测 | 高并发在线服务 |
|---|---|---|
| 请求模式 | Bursty 的多轮 tool 循环 | 稳定的混合 prompt 流 |
| 序列形态 | 每次调用中短 context | 长 prompt 且有严格 TTFT 目标 |
| 失败代价 | 一道题卡死会占住一个 worker 槽位 | 短暂的延迟毛刺 |

来自一个私有双节点 GPU 评测项目的方向性实测经验：

- 在这种负载下，每节点一个 unified tensor-parallel 服务比跨节点 prefill/decode disaggregation（PD 分离）更快完成全量评测，故障面也更小。
- 跨节点 PD 分离会引入 KV-cache 传输、路由和第二个 runtime 故障域；它的设计面向高并发长 context 在线服务，而不是 bursty 的 Agent 循环。
- 扩容方式是先用 `scripts/shard_instance_manifest.py` 把题目分片到多节点，再用 `scripts/merge_official_reports.py` 只合并互不重叠的官方 report。
- Topology 是冻结的运行合同字段：对比运行之间不得更改。

本节不发布任何客户具体数字。全量评测前，先用 scored canary 验证你的 topology。

### 产物、官方来源与安全边界

| 产物 | 用途 |
|---|---|
| `preds.json` | 官方 harness 消费的候选 patch |
| `*.traj.json` | Agent 消息、生效配置、状态与 usage |
| `logs/run_evaluation/.../report.json` | 官方逐题结果 |
| Aggregate JSON | 完整分母与各状态 ID |
| `provider-contract.json` | 不含秘密的 endpoint 与运行合同 |
| `SHA256SUMS.txt` | 不可变证据 manifest |

分片执行时使用 `scripts/shard_instance_manifest.py`，并且只能合并互不重叠的官方 report。禁止把有利重试保留为隐藏 best-of 结果。

安全规则：

- 凭据必须保存在环境变量或批准的 secret store 中。
- 禁止提交客户数据集、私有 benchmark 产物、endpoint、token、VM 地址或内部 registry 名称。
- 只能发布有 hash 证据支持、边界明确的结论。

官方来源：[SWE-bench repository](https://github.com/SWE-bench/SWE-bench)、[SWE-bench documentation](https://swebench.com/SWE-bench/)、[SWE-bench Verified dataset](https://huggingface.co/datasets/princeton-nlp/SWE-Bench_Verified)、[mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) 与 [Microsoft Foundry Models](https://learn.microsoft.com/azure/ai-foundry/foundry-models/)。

## 操作步骤

按以下顺序在 Linux `x86_64` 主机上先运行离线门禁，再对四条部署路径中的任意一条执行单题 canary 或全量 `500` 题评测。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | Linux `x86_64` 主机 | 获取代码、安装锁定依赖并运行离线校验与单元测试 | `git clone`、`bash scripts/setup_environment.sh`、`make validate`、`make test` | 未记录 |
| 2 | Linux `x86_64` 主机 | 导出对应平台的端点与认证变量 | `export ENDPOINT_MODE=...`、`MODEL_API_BASE=...`、`MODEL_NAME=...` | 未记录 |
| 3 | Linux `x86_64` 主机 | 运行工具预检与单题评分 canary | `python scripts/preflight_provider.py ...`、`bash scripts/run_scored_canary.sh` | 约 10 分钟 |
| 4 | Linux `x86_64` 主机 | 生成全量 `500` 题补丁、校验 predictions 并审计生效配置 | `bash scripts/run_generation.sh`、`validate_predictions.py`、`audit_effective_configs.py` | 约 5 小时（MiMo-V2.5-Pro，`8` × MI300X TP8，commit `719dd0c4`）；其他模型未记录 |
| 5 | Linux `x86_64` 主机 | 使用官方 Docker harness 评分（中断时续跑） | `python -m swebench.harness.run_evaluation ...` | 未记录 |
| 6 | Linux `x86_64` 主机 | 对比运行合同并封存证据哈希 | `python scripts/compare_run_contracts.py ...`、`python scripts/hash_assets.py ...` | 未记录 |

第 3 步的耗时是首次运行的估计，不是实测。

前置条件：

| 要求 | 最低配置 |
|---|---|
| 主机 | Linux `x86_64` 与 Docker |
| Python | `3.12` |
| 本地评测资源 | `120GB` 可用磁盘、`16GB` 内存、`8` 个 CPU core |

- **主机与 Docker。** Linux `x86_64` 主机且 Docker daemon 可访问（`docker version` 返回成功）；若 Git 全局配置了 LFS filter，需已安装 `git-lfs`。
- **Python 与锁定依赖。** Python `3.12`；`scripts/setup_environment.sh` 会安装 `requirements-lock.txt`（`mini-swe-agent==2.4.6`、`Pillow==12.3.0`），并以 editable 方式检出固定提交 `f7bbbb2ccdf479001d6467c9e34af59e44a840f9` 的 SWE-bench，不修改任一上游仓库。
- **凭据。** 端点 Key（`MODEL_API_KEY`，自托管 GPU VM 可为 `EMPTY`）；当 Foundry Managed Compute 资源设置 `disableLocalAuth=true` 时改用 Microsoft Entra ID（`AZURE_AD_TOKEN`）。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse --branch master \
  https://github.com/david-xinyuwei/david-share.git david-share
cd david-share
git sparse-checkout set --no-cone \
  '/Deep-Learning/OSS-Model-SWE-bench-Evaluation-Playbook/'
cd Deep-Learning/OSS-Model-SWE-bench-Evaluation-Playbook
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
bash scripts/setup_environment.sh
```

在访问任何线上端点之前，先运行仓库校验与 `58` 个离线单元测试：

```bash
make validate
make test
```

`make test` 会执行 `python3 -m unittest discover -s tests -v`。Linux `x86_64` 上的预期输出：

```text
REPO_VALIDATION=PASS h2=4 code_blocks=21 image=1280x720
Ran 58 tests in <n>s

OK
```

### 2. 配置端点与认证变量

按平台设置变量；之后的命令完全相同：

| 平台 | `ENDPOINT_MODE` | 认证 |
|---|---|---|
| Azure GPU VM / 本地部署 | `openai_compatible` | `MODEL_API_KEY` 或 `EMPTY` |
| AI Foundry OSS Serverless | `azure_foundry` | `MODEL_API_KEY` |
| AI Foundry Managed Compute | `azure_foundry` | 默认 `MODEL_API_KEY`；禁用 local auth 时使用 `AZURE_AD_TOKEN` |
| AI Foundry / Fireworks | `azure_foundry` | `MODEL_API_KEY` |

### Azure GPU VM / 本地部署

```bash
export ENDPOINT_MODE="openai_compatible"
export MODEL_API_BASE="http://<host>:8000/v1"
export MODEL_NAME="<served-model>"
export MODEL_API_KEY="<model-api-key-or-EMPTY>"
export RUN_LABEL="azure-gpu-vm-$(date -u +%Y%m%dT%H%M%SZ)"
```

### AI Foundry OSS Serverless

```bash
export ENDPOINT_MODE="azure_foundry"
export MODEL_API_BASE="https://<resource-name>.services.ai.azure.com"
export MODEL_NAME="<deployment-name>"
unset AZURE_AD_TOKEN
export MODEL_API_KEY="<deployment-key>"
export RUN_LABEL="foundry-oss-serverless-$(date -u +%Y%m%dT%H%M%SZ)"
```

封存的 AI Foundry OSS Serverless 与 AI Foundry / Fireworks canary 都使用 Key 认证。Deployment key 应保存在 secret manager 中并定期轮换，禁止写入 Repo 或证据。

### AI Foundry Managed Compute

客户资源若启用了 local authentication，直接使用 access key。Microsoft Learn 明确说明数据面推理可以使用 access key 或 Microsoft Entra ID；只有设置 `disableLocalAuth=true` 才会禁用 Key 路径。详见 [Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/configure-entra-id)。

```bash
export ENDPOINT_MODE="azure_foundry"
export MODEL_API_BASE="https://<resource-name>.services.ai.azure.com/managed-deployments/<deployment-name>/v1"
export MODEL_NAME="<deployment-name>"
unset AZURE_AD_TOKEN
export MODEL_API_KEY="<resource-key>"
export RUN_LABEL="foundry-managed-compute-$(date -u +%Y%m%dT%H%M%SZ)"
```

如果目标资源设置了 `disableLocalAuth=true`，Key 认证不可用，必须改用 Microsoft Entra ID：每个订阅使用独立 Azure CLI profile，再获取短期 token。`AZURE_CONFIG_DIR` 属于 Azure CLI，不属于 SWE-bench：

```bash
export AZURE_CONFIG_DIR="$HOME/.azure-<isolated-profile>"
az account show --query '{subscription:id,tenant:tenantId,user:user.name}' -o json
az provider show --namespace Microsoft.CognitiveServices --query registrationState -o tsv
unset MODEL_API_KEY AZURE_API_KEY AZURE_OPENAI_API_KEY HOSTED_VLLM_API_KEY
export AZURE_AD_TOKEN="$(az account get-access-token \
  --resource https://cognitiveservices.azure.com \
  --query accessToken -o tsv)"
```

Azure CLI 用户 token 有效期较短，适合本地开发或 canary。长时间 full run 应使用 Managed Identity 或 Service Principal，或在每个独立分片前刷新 token；禁止把 token 保存到 Repo 或证据中。

### AI Foundry / Fireworks

```bash
export ENDPOINT_MODE="azure_foundry"
export MODEL_API_BASE="https://<resource-name>.services.ai.azure.com"
export MODEL_NAME="<deployment-name>"
unset AZURE_AD_TOKEN
export MODEL_API_KEY="<deployment-key>"
export RUN_LABEL="foundry-fireworks-$(date -u +%Y%m%dT%H%M%SZ)"
```

这几个变量属于 `scripts/run_generation.sh`，不属于 SWE-bench。Wrapper 把它们翻译成官方 `mini-swe-agent` 参数 `-c model.model_name` 和 `-c model.model_kwargs.api_base`，导出对应的 LiteLLM 凭据变量，并把映射记录在 `provider-contract.json`。SWE-bench 本身不接受任何 endpoint 环境变量，只接受 CLI 参数。

### 3. 运行预检与单题评分 Canary

```bash
python scripts/preflight_provider.py \
  --mode "$ENDPOINT_MODE" \
  --api-base "$MODEL_API_BASE" \
  --model "$MODEL_NAME"

export OUTPUT_ROOT="runs/${RUN_LABEL}-scored-canary"
bash scripts/run_scored_canary.sh
```

最终 marker 会分开报告流水线状态和模型结果，例如 `PIPELINE_CANARY=PASS outcome=Unresolved ...`。

如果模型较慢或能力较弱，可以设置 `AGENT_STEP_LIMIT=12`，但它只用于限制兼容性 canary 的成本。该值会写入 `provider-contract.json`；`Empty` 结果仍可证明 transport 与官方 aggregate 链路可用，但不能作为准确率估计。全量运行前必须取消该变量。

### 4. 生成全量 500 题补丁并校验

生成冻结的 SWE-bench Verified 完整题目集：

```bash
unset INSTANCE_FILTER
export OUTPUT_DIR="runs/${RUN_LABEL}-full/generation"
export WORKERS=8
mkdir -p "runs/${RUN_LABEL}-full"

bash scripts/run_generation.sh 2>&1 | tee "runs/${RUN_LABEL}-full/generation.log"
python scripts/validate_predictions.py \
  --run-dir "$OUTPUT_DIR" \
  --expected-count 500 \
  --summary "runs/${RUN_LABEL}-full/generation-summary.json"
python scripts/audit_effective_configs.py --run-dir "$OUTPUT_DIR"
```

### 5. 使用官方 Harness 评分并在中断后续跑

使用 SWE-bench 生产方文档规定的 CLI 评分：

```bash
PREDICTIONS_PATH="$(realpath "$OUTPUT_DIR/preds.json")"
REPORT_DIR="$(pwd)/runs/${RUN_LABEL}-full/official-eval"
mkdir -p "$REPORT_DIR"

(
  cd "$REPORT_DIR"
  python -m swebench.harness.run_evaluation \
    --dataset_name princeton-nlp/SWE-Bench_Verified \
    --predictions_path "$PREDICTIONS_PATH" \
    --max_workers 4 \
    --run_id "${RUN_LABEL}-verified" \
    2>&1 | tee harness.log
)
```

`scripts/run_official_harness.sh` 只是 `exec` 同一官方模块的可选启动器，不是替代评分器。使用以下命令监控进度：

```bash
tail -F "runs/${RUN_LABEL}-full/official-eval/harness.log"
```

Harness 会跳过已有逐题 report。恢复运行前不要删除有效 report。只允许通过相同 wrapper、report 目录、predictions 和 run ID 续跑：

```bash
export PREDICTIONS_PATH="$(realpath "$OUTPUT_DIR/preds.json")"
export REPORT_DIR="$(pwd)/runs/${RUN_LABEL}-full/official-eval"
export RUN_ID="${RUN_LABEL}-verified"
RESUME=true bash scripts/run_official_harness.sh 2>&1 \
  | tee -a "$REPORT_DIR/harness-resume.log"
```

### 某一步停下来时

| 你看到的现象 | 处理方法 |
|---|---|
| clone 或 sparse checkout 时出现 `git-lfs filter-process: git-lfs: not found` 与 `fatal: the remote end hung up unexpectedly` | 该主机声明了 LFS filter 但缺少二进制，导致 checkout 中途停止、本子树文件不完整。安装 `git-lfs`（`apt-get install -y git-lfs`），随后重新执行 `git sparse-checkout set` 和 `git checkout HEAD -- <subtree>/`。本子树存放 `1` 个 LFS 对象，只要求 filter 可被解析 |
| `SWE_BENCH_DIR exists but is not a Git checkout` 或 `SWE-bench checkout is dirty` | 将 `SWE_BENCH_DIR` 指向干净路径，或清理非 Git / 已修改目录后重新运行 `bash scripts/setup_environment.sh` |
| `Set AZURE_API_KEY, AZURE_OPENAI_API_KEY, AZURE_AD_TOKEN, or MODEL_API_KEY` | 导出 `MODEL_API_KEY`（若 `disableLocalAuth=true`，通过 `az account get-access-token` 刷新 `AZURE_AD_TOKEN`） |
| `OUTPUT_DIR must be empty` 或 `OUTPUT_ROOT already exists` | 更换带新时间戳的 `RUN_LABEL` / 输出目录，不要覆盖前一次运行 |
| `REPORT_DIR must be empty unless RESUME=true` | 保持完全相同的 `PREDICTIONS_PATH`、`REPORT_DIR` 与 `RUN_ID` 并设置 `RESUME=true`，或改用新 `REPORT_DIR` |
| Docker Hub `429 Too Many Requests` | 执行 `docker login`，降低 workers，保持同一 run ID 恢复；已有 report 会被跳过 |
| Managed Compute 返回 HTTP `500` `Model service is unavailable` | 先确认部署已就绪且数据面推理正常，再启动 canary（参见 `examples/live-foundry-managed-compute-pending.yaml`） |
| 磁盘压力或 image pull 中断 | 检查 `docker system df`；其他评测运行时禁止 prune |
| 空 patch | 保留为 `Empty`；不得补造 patch 或从分母删除 |
| 相同 patch 得到不同结果 | 对比 harness commit、image、timeout、host load、cache 与 clean 策略 |
| 生效配置漂移或出现 `PARITY_CONTRACT_INVALID` / `Refusing to overwrite` | 以 trajectory `info.config` 为执行事实，运行 `audit_effective_configs.py`，对比前修正合同字段，且任何定向复测前必须先冻结双向争议集 |

官方默认是 `--clean false`。只有在冻结的运行合同中才可覆盖。可选启动器支持 `CACHE_LEVEL` 和 `CLEAN`，用于明确的恢复策略。
