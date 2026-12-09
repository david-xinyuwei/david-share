# Microsoft Foundry Agent 全生命周期：构建、部署、运营、恢复与治理

[![平台](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Microsoft%20Foundry%20%C2%B7%20Build%202026%20BRK241-0078D4)](#目的)
[![章节](https://img.shields.io/badge/%E7%AB%A0%E8%8A%82-BRK241%20%2B%204%20%E4%B8%AA%E5%AE%9E%E6%B5%8B%E4%B8%93%E9%A2%98-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026--04%20%E8%87%B3%202026--09-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-21%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

企业做 Agent 原型在笔记本上跑通很快，真正推到生产环境时会遇到四类硬问题：模型训练任务和托管推理部署的 API 与治理边界怎么划分、企业工具如何通过受治理的单一入口接入、Hosted Agent 进程丢失后长运行任务能不能从检查点恢复、以及项目端点对内联 base64 图片的载荷限制在哪里。本主题目录将 Microsoft Build 2026 [BRK241](https://build.microsoft.com/en-US/sessions/BRK241) 全生命周期拆解，与 2026-12-07 并入本目录的 4 个独立工程专题整合在一起（各专题保留原有子目录、README、代码、日期与实测结果）：[Foundry-Agent-ModelOps-Governance/](Foundry-Agent-ModelOps-Governance/)、[Foundry-Hosted-Agent-Toolbox-Demo/](Foundry-Hosted-Agent-Toolbox-Demo/)、[Foundry-Long-Running-Agent-Resilience/](Foundry-Long-Running-Agent-Resilience/) 和 [Foundry-Agent-Service-Image-Size-Limit/](Foundry-Agent-Service-Image-Size-Limit/)。本目录回答 5 个问题：

1. Build 2026 BRK241 展示的 Microsoft Foundry Agent Build、Deploy、Operate 全生命周期是如何组织的？
2. Foundry ModelOps 在训练任务、Managed Compute 部署、旧版 Azure ML 端点和推理调用之间，统一的是运营平面还是底层 API？
3. Foundry Hosted Agent 结合 Foundry Toolbox（MCP）、Memory 和 Skills 能否端到端跑通？实测热态工具调用延迟是多少？
4. 长运行 Hosted Agent 发生进程或实例丢失，或遇到调用方断连、中途改向（steering）及人工审批等待时，同一笔持久任务能否在不丢检查点输出的前提下恢复完成？
5. 为什么 Foundry Agent Service 项目端点曾拒绝在 Azure OpenAI 直连端点能通过的内联 base64 图片？当时的精确阈值是多少？哪些绕过方案有效？这个限制现在还在吗？

5 个问题的结论与实测数字在[实现效果](#实现效果)。包含全部 14 张演讲幻灯片与演示截图的完整 BRK241 详述见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；离线测试覆盖范围与边界见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要运行离线测试或在自有 Azure 订阅中复现任一专题，按[操作步骤](#操作步骤)执行。

<img src="images/slide-lifecycle-loop.png" width="900" alt="Microsoft Build 2026 BRK241 第 5 页幻灯片，展示 AI Agent 的持续学习闭环：Build（Agent Framework、Foundry Toolkit for VS Code、Toolboxes、Voice Live API）、Deploy（Hosted Agents、Routines、发布到 Teams 与 M365 Copilot、Agent Identity）与 Operate（Tracing、Evaluation、Rubric、Agent Optimizer、Procedural Memory），将生产运行的 traces、成本信号与结果反馈回模型、技能、工具、记忆和输出。">

图中内容：Microsoft Build 2026 [BRK241](https://build.microsoft.com/en-US/sessions/BRK241) 第 5 页官方幻灯片（Build、Deploy、Operate 持续闭环）。每次生产运行产生的 traces、成本信号和结果会回流，持续改进模型、技能、工具、记忆与结果。

开始之前要知道 4 点：

- **日期与版本状态。** 各专题记录于 `2026-04-16` 至 `2026-09-03`，并于 `2026-12-07` 并入本目录，图片大小限制专题于 `2026-12-09` 重测；能力阶段对应当时状态（截至 Build 2026，Hosted Agents、Toolboxes、Tracing 与 Teams 发布为 GA soon；Routines、Rubric、Procedural Memory 与 Long-Running Agent Resilience 为 Public Preview；Agent Optimizer 为 Private Preview）。
- **证据边界。** BRK241 的客户案例指标与现场 Agent Optimizer 分数属于演讲披露数据，不是本仓库独立复测基准。第 2 至第 5 个专题保存单环境工程实测与 Public Preview 能力证据，不构成生产级 SLA。
- **Git LFS 指针文件。** 7 个章节数据/媒体文件（含 `Foundry-Agent-ModelOps-Governance/data/api-surfaces.json` 与 `Foundry-Agent-Service-Image-Size-Limit/data/*.json`）由 Git LFS 托管；直接运行解析这些 JSON 文件的章节脚本前需先执行 `git lfs pull`。
- **原章节保持不变。** 4 个并入专题保留原有全部文件未改动，只有 `Foundry-Agent-Service-Image-Size-Limit/` 的两份 README 顶部加了带日期的重测说明，并新增了重测脚本和日志；根目录离线测试仅用 Python 标准库校验目录结构、全部 55 个章节 `.py` 文件语法以及证据数字一致性，无需访问 Azure。

## 实现效果

按工作的先后顺序，5 个结果：

1. [Build 2026 BRK241 Agent 生命周期架构](#结果-1build-2026-brk241-agent-生命周期架构)：3 个生命周期阶段（`Build`、`Deploy`、`Operate`）、4 层平台架构、2 个托管示例 Agent（`field-ops-agent` 与 `fibey-coordinator`），以及现场 Agent Optimizer 任务加权均分从 `0.574` 升至 `0.639`（`+11%`）；演讲同时披露客户信号（`80,000` 家企业与数字原生客户、AT&T 信息检索快 `33%`、BMW 遥测分析快 `12x`、Nasdaq 每年节省 `100+` 小时）。
2. [ModelOps 运营平面与专用 API 边界](#结果-2modelops-运营平面与专用-api-边界)：`2026-06-07` 核验的 4 个独立 API 形态覆盖至少 3 个 SDK 家族，并经 4 场 Build 2026 演讲（`BRK232`、`DEM320`、`BRK230`、`BRK234`）交叉验证，结论为 `unified_context_specialized_operations`。
3. [Hosted Agent 集成 Toolbox、Memory 与 Skills](#结果-3hosted-agent-集成-toolboxmemory-与-skills)：`2026-05-09` 在 `eastus2` 实测 6 步生命周期 UI 与 3 个 MCP Toolbox 工具；热态非流式 3 轮延迟显示，Toolbox `code_interpreter` 均值 `8.9 s`（p50 `9.6 s`、p95 `10.8 s`），Responses API `direct_web_search` 均值 `18.1 s`（p50 `16.4 s`、p95 `23.6 s`），快速评估通过率 `2/2`，1024×1024 `gpt-image-1` 生图耗时 `51.7 s`（`2,680,868` 字符 base64）。
4. [长运行 Hosted Agent 中断恢复实测](#结果-4长运行-hosted-agent-中断恢复实测)：`2026-08-26` 与 `2026-09-02` 实测的 13 行故障矩阵中（`11` 项 PASS、`2` 项 NOT_VERIFIED），8 个进程/实例丢失恢复场景 8/8 全部通过；12 段 Azure Translator S1 任务本地恢复间隔 `1.415 s`（总耗时 `41.556 s`），Foundry Hosted Agent Version 7 托管恢复总耗时 `89.199 s`（受限观察窗口 `49.555 s`），30 段恢复后改向（`73.868 s`）与人工审批网关恢复（`75.249 s`）均达到 `completed`。
5. [Foundry Agent Service 内联 base64 图片大小限制](#结果-5foundry-agent-service-内联-base64-图片大小限制)：`2026-04-16` 二分搜索将项目端点阈值定位在 `65,661` B（`64.1` KB，最后通过）与 `65,725` B（`64.2` KB，首次报 HTTP `400 invalid_payload`）之间，对应原始图片约 `48` KB；内联 base64 对比中 Agent Service 通过 `2/9`，Azure OpenAI 直连通过 `9/9`（请求体最大 `2,660` KB），而通过 `/openai/v1/files` 上传 `file_id` 实现 `8/8` 通过（`72` KB 至 `7.9` MB）。`2026-12-09` 重测时，两个端点都 `11/11` 通过，请求体 `66` KB 至 `3,278` KB，这个限制已复现不出来。

数据来源：结果 1 来自 Build 2026 [BRK241](https://build.microsoft.com/en-US/sessions/BRK241) 及其完整梳理 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（首次提交于 `2026-06-15`）。结果 2 来自 [`Foundry-Agent-ModelOps-Governance/README-CN.md`](Foundry-Agent-ModelOps-Governance/README-CN.md)（事实核验日期 `2026-06-07`）。结果 3 来自 `2026-05-09` 在 `eastus2` 的实测记录 [`Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md`](Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md)。结果 4 来自 `2026-08-26` 与 `2026-09-02` 的自建 Agent 实测记录 [`Foundry-Long-Running-Agent-Resilience/README-CN.md`](Foundry-Long-Running-Agent-Resilience/README-CN.md)、[`scenario-matrix.json`](Foundry-Long-Running-Agent-Resilience/evidence/scenario-matrix.json) 和 [`owned-hosted-agent-live-translation-trace.txt`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live-translation-trace.txt)。结果 5 来自 `2026-04-16` 的端点对比实测 [`Foundry-Agent-Service-Image-Size-Limit/README-CN.md`](Foundry-Agent-Service-Image-Size-Limit/README-CN.md) 与 [`test_agent_service_image.py`](Foundry-Agent-Service-Image-Size-Limit/scripts/test_agent_service_image.py)。离线校验细则见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：Build 2026 BRK241 Agent 生命周期架构

BRK241 将生产级 Agent 工程拆为 3 个阶段并落在 4 层平台栈上（`Human + Agent Collaboration`、`Agent Runtime`、`Intelligence`、`Trust + Security`），并用光纤故障响应场景中的 2 个托管 Agent（`field-ops-agent` 与 `fibey-coordinator`）串通全流程。

| 阶段 | BRK241 展示的核心能力 | 截至 Build 2026 的状态 |
|---|---|---|
| Build | Microsoft Agent Framework、Coding agent SDK 集成、Foundry Toolkit for VS Code、Toolboxes（Tool Search + Guardrails）、Voice Live API | Stable Release / GA / GA soon（Toolboxes） |
| Deploy | Hosted Agents（隔离沙箱、亚秒冷启动、scale-to-zero）、Durable Task Scheduler 演示模式、Routines、Teams / M365 Copilot 发布、Entra Agent ID | GA soon / Public Preview（Routines、autopilot 发布） |
| Operate | OpenTelemetry Tracing 与 Evaluation（`azd ai agent eval init`）、Rubric 自定义评分、Agent Optimizer（`azd ai agent optimize`）、Procedural Memory | GA soon（Tracing/Eval）/ Public Preview（Rubric、Memory）/ Private Preview（Agent Optimizer） |

现场演示中，Agent Optimizer 生成 4 个候选方案，将任务加权均分从 `0.574` 提高到 `0.639`（`+11%`，截图见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)）；截图未显示底层测试场景数，因此仅作演示结果而非独立基准。BRK241 第 16 与 19 页还披露了 Iberdrola（`14` 个国家）、AT&T（快 `33%`）、BMW（快 `12x`）、Nasdaq（每年省 `100+` 小时）以及 `80,000` 家企业与数字原生客户——均为演讲报告案例，未在本仓库独立复测。

### 结果 2：ModelOps 运营平面与专用 API 边界

Foundry 统一了租户身份、项目上下文、端点调用体验、Azure Monitor 监控与 Azure 账单，但训练任务、Managed Compute 部署、旧版 AML 端点和推理调用仍是 4 套独立 API 操作，横跨至少 3 个 SDK 家族（`2026-06-07` 核验，详见 [`Foundry-Agent-ModelOps-Governance/README-CN.md`](Foundry-Agent-ModelOps-Governance/README-CN.md)）：

| 路径 | 包与客户端 | 资源或端点形态 | 职责 |
|---|---|---|---|
| Foundry 项目训练任务（BRK232） | `azure-ai-projects`、`AIProjectClient`、`CommandJob` | `https://<account>.services.ai.azure.com/api/projects/<project>/jobs/<job>` | SFT / RFT / Ray 后训练循环 |
| Foundry Managed Compute（DEM320） | `azure.mgmt.cognitiveservices`、`managed_compute_deployments` | `Microsoft.CognitiveServices/accounts/managedComputeDeployments` | 模型 + 模板 + 加速器部署抽象 |
| 旧版 AML 在线端点 | `azure-ai-ml`、`MLClient`、`ManagedOnlineDeployment` | `Microsoft.MachineLearningServices/workspaces/.../onlineEndpoints` | 基于 VM SKU 的部署（`instance_type`、`instance_count`） |
| 部署后统一推理 | OpenAI 兼容 SDK / `AIProjectClient.get_openai_client()` | `https://<account>.services.ai.azure.com/openai/v1` | 共享的应用侧推理入口 |

跨演讲三角核验（`BRK232`、`DEM320`、`BRK230`、`BRK234`）表明，训练和部署里都出现 `computeId` 不代表它们是同一个生命周期操作。本专题聚焦运营治理（身份、监控、计费、生命周期），不是合规审计评估。

### 结果 3：Hosted Agent 集成 Toolbox、Memory 与 Skills

`2026-05-09` 在 `eastus2` 实测（模型 `gpt-4-1-mini`，Toolbox 名称 `agent-tools`，`hosted-agent-toolbox-demo` v2 运行于 `0.25` CPU / `0.5Gi` MicroVM 沙箱、端口 `8088`、`15` 分钟空闲挂起；详见 [`Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md`](Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md)）：

| 路径（热态 3 轮，非流式） | 均值 | p50 | p95 | 最大值 |
|---|---:|---:|---:|---:|
| 通过 Toolbox MCP 调用 `code_interpreter` | `8.9 s` | `9.6 s` | `10.8 s` | `10.9 s` |
| 通过 Responses API 调用 `direct_web_search` | `18.1 s` | `16.4 s` | `23.6 s` | `24.4 s` |

核心验证与边界：

- **6 步生命周期 UI 与 3 个 MCP Toolbox 工具。** `code_interpreter`（单次斐波那契实测 `9.3 s`，冒烟测试平方和返回 `55`）与 `file_search`（向量检索实测 `7.5 s`）经 Toolbox MCP 端到端跑通（MCP 跳点开销 `50-150 ms`）。Toolbox 内的 `web_search` 可被 MCP `tools/list` 列出，但在部分预览项目中调用报 `DeploymentNotFound`，运行时回退至 Responses API `direct_web_search`（单次 `12.4 s`，Bing 检索占 `13-24 s`）。
- **扩展演示与在线探针。** 端云 JSON 契约交接对 `3` 个传感器 `24` 小时读数算出 CO2 均值 `699 ppm`；本地 `:9100` 自定义 FastMCP 服务暴露 `2` 个工具；可选 `gpt-image-1` 1024×1024 生图耗时 `51.7 s`（base64 长度 `2,680,868` 字符）；在线探针 `/api/agent-health` 返回 HTTP `200`，`/api/evaluation/run` 通过率 `2/2`，未开启 `direct_image_generate` 时调 `/api/image` 返回 HTTP `403`。
- **边界。** 语音转写、Foundry Memory 检索和 Application Insights 日志入库延迟属于可选环境变量能力，未纳入上述 3 轮延迟基准；Hosted Agents、Toolbox（请求头 `Foundry-Features: Toolboxes=V1Preview`）和 Memory 均为预览功能。

### 结果 4：长运行 Hosted Agent 中断恢复实测

`2026-08-26` 与 `2026-09-02` 采用确定性的 Azure Translator S1 `v3.0` 翻译任务实测（`deployments: []`，路径中无 LLM 采样），以便用每段译文的 SHA-256 精确验证跨进程恢复连续性（详见 [`Foundry-Long-Running-Agent-Resilience/README-CN.md`](Foundry-Long-Running-Agent-Resilience/README-CN.md) 与 [`scenario-matrix.json`](Foundry-Long-Running-Agent-Resilience/evidence/scenario-matrix.json)）。13 行故障矩阵中共有 `11` 项 `PASS`、`2` 项 `NOT_VERIFIED`（Windows 优雅关机与先 steer 后崩溃顺序），其中全部 `8` 个进程/实例丢失恢复场景 8/8 通过，另有观察者重启、Version 9 无故障基线（`22.862 s`）和篡改输出拒绝校验 3 项通过。全部 `15` 条可执行规则（`RUN-001`–`RUN-015`）通过，清单中全部 `41` 个证据文件与 SHA-256 一致。

| 场景（12 段或 30 段 Translator S1） | 运行时与版本 | 中断触发 | 实测恢复或观察窗口 | 总耗时 |
|---|---|---|---|---:|
| 本地真实 S1 进程丢失（12 段） | Python `3.13`，本地 AgentServer | 第 4 段后 `os._exit(86)` | 宕机到恢复进入 `1.415 s`（`25.936 s` 完成处理） | `41.556 s` |
| Foundry 托管真实 S1 进程丢失（12 段） | Foundry Hosted Agent Version 7 | 第 4 段后受控 `os._exit(86)` | 受限轮询观察窗口 `49.555 s`（恢复后 `16.511 s` 完成） | `89.199 s` |
| .NET 快速进程丢失 | `.NET 8.0`，本地 AgentServer | 检查点后 `Environment.Exit(86)` | 宕机到恢复进入 `0.606 s`（`3.917 s` 完成） | `6.745 s` |
| 恢复后改向 steering（30 段） | Foundry Hosted Agent Version 9 | 第 10 段后 `os._exit(86)`，恢复后再改向 `zh-Hant` | 流关闭到恢复进入 `25.304 s`；原任务完成 `14` 段、新任务 `30` 段 | `73.868 s` |
| 实例丢失后保留人工审批网关（30 段） | Foundry Hosted Agent Version 4（Invocations） | 10 段样本 `awaiting_review` 期间 `os._exit(86)` | 故障请求到新实例响应 `36.121 s`（本地 `2.004 s`，总耗时 `52.411 s`） | `75.249 s` |

边界：上述结果为单次 Public Preview 能力验证，不构成 SLA。恢复语义为至少一次（at-least-once），不可逆外部写入仍需业务侧幂等键。托管运行未保留旧容器退出日志，因此 `49.555 s`、`25.304 s` 和 `36.121 s` 为客户端受限观察窗口而非精确宕机时长。先 steer 后崩溃顺序在 `azure-ai-agentserver-core` 2.0.0 与 2.1.0 上仍为 `NOT_VERIFIED`。

### 结果 5：Foundry Agent Service 内联 base64 图片大小限制

`2026-04-16` 实测（[`Foundry-Agent-Service-Image-Size-Limit/README-CN.md`](Foundry-Agent-Service-Image-Size-Limit/README-CN.md)，对应外部反馈 [GitHub #46305](https://github.com/Azure/azure-sdk-for-python/issues/46305)）：Foundry Agent Service 项目端点（`*.services.ai.azure.com`）拒绝 JSON 请求体超过 `~64 KB` 的内联 base64 图片（报 `HTTP 400 invalid_payload: "The provided data does not match the expected schema"`），而 Azure OpenAI 直连端点（`*.openai.azure.com`）正常通过。按 base64 膨胀 `4/3` 加约 `220` 字节 JSON 开销折算，原始图片有效上限约 `48 KB`。

**`2026-12-09` 重测：这个限制已复现不出来。** 用同样的图片和请求体（[`retest_inline_image.py`](Foundry-Agent-Service-Image-Size-Limit/scripts/retest_inline_image.py)，Sweden Central 的 `gpt-4o-mini`，用 Microsoft Entra 令牌代替 API Key），请求体 `66` KB 至 `3,278` KB 在项目端点 `11/11` 通过、在 Azure OpenAI 端点 `11/11` 通过（[`retest-20261209.txt`](Foundry-Agent-Service-Image-Size-Limit/data/retest-20261209.txt)）。[GitHub #46305](https://github.com/Azure/azure-sdk-for-python/issues/46305) 里，报告人在 `2026-04-24` 确认服务端已修复，`2026-07-30` 有一位用户报告又出现同样的错误。下表是 `2026-04-16` 的记录。

| 路径或测试项 | 测试范围 | 实测结果 | 来源 |
|---|---|---|---|
| Agent Service 项目端点二分搜索 | `65,533` B 至 `66,557` B JSON 请求体 | `65,661` B（`64.1` KB）最后 PASS；`65,725` B（`64.2` KB）首次 FAIL（`400 invalid_payload`） | `find_threshold.py` / 章节 README |
| 内联 base64 对比（9 档图片） | `3` KB–`1,995` KB 原图（`4` KB–`2,660` KB 请求体） | Agent Service `2/9` PASS（仅 `3` KB、`22` KB）；Azure OpenAI 直连 `9/9` PASS | `test_agent_service_image.py` / 章节 README |
| 纯文本请求体与 `detail` 对照 | `500` KB 纯文本请求体；`detail=auto/low` | `500` KB 纯文本 PASS；`detail` 对拒绝无影响 | 章节 README |
| 方案 1（`/openai/v1/files` 上传 `file_id`）与方案 2（客户端缩放） | `72` KB–`7.9` MB（6 张合成图 + `238` KB 与 `220` KB 实拍图）；`500` KB 缩放（`max_body_kb=60`） | `file_id` `8/8` PASS（内联对照组 `5/5` FAIL）；客户端缩放后 PASS | `verify_resize_workaround.py` / 章节 README |

源表说明：未改动的原章节 README 摘要行写 Azure OpenAI 直连最高 `2.2MB` 请求体，而下方 9 行对比表记录的最大通过请求体为 `2,660 KB`（约 `2.60 MB`）；该章节两份原始数据 JSON 在本工作树中以 Git LFS 指针保存。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本机，只用 Python 标准库（实测用 Python `3.13`） | 21 项测试 1 秒内跑完（`2026-12-08` 跑了 3 次） | 无 Azure 费用 |
| 部署 BRK241 示例（第 2 步） | 本目录没有运行；示例用 `azd` 部署到你的 Azure 订阅 | 未记录 | 没有记录虚拟机规格 |
| ModelOps API 形态校验（第 3 步） | 本机；脚本读取 `data/api-surfaces.json` | 未记录 | 无 Azure 费用 |
| Toolbox Demo：Hosted Agent `hosted-agent-toolbox-demo` v2 | Foundry Hosted Agent，`0.25` CPU / `0.5Gi` MicroVM 沙箱，`eastus2` | 部署耗时未记录；Application Insights 日志里一次 `POST /responses` 用了 `7719 ms` | 没有记录虚拟机规格；沙箱按活动会话计费，没有记录价格 |
| Toolbox Demo：在线请求与延迟测试（第 4 步），`2026-05-09` | `eastus2` 的 Foundry 项目，模型 `gpt-4-1-mini`；延迟测试用的是本地运行的 hosted agent（`main.py`，端口 `8088`） | 每个请求：`code_interpreter` 均值 `8.9 s`，`direct_web_search` 均值 `18.1 s`（各 3 轮）；单次演示 `9.3 s`、`7.5 s` 和 `12.4 s`；`gpt-image-1` 生成一张图用了 `51.7 s` | 没有记录虚拟机规格；模型调用计费，没有记录 token 价格 |
| 长运行恢复：本地恢复运行（第 5 步），`2026-08-26` 与 `2026-09-02` | 本机，本地 AgentServer（Python `3.13`、`.NET 8.0`）；翻译任务调用 Azure Translator S1 | 12 段 S1 任务 `41.556 s`，30 段审批任务 `52.411 s`，.NET 任务 `6.745 s` | Translator S1 调用计费，没有记录价格；.NET 任务不调用 Azure 服务（无 Azure 费用） |
| 长运行恢复：Foundry Hosted Agent 运行，`2026-08-26` 与 `2026-09-02` | Foundry Hosted Agent 加 Azure Translator S1：`lra-evidence-agent` Version 7 和 Version 9（`0.5` vCPU / `1Gi`），改向 Agent Version 9 和审批 Agent Version 4（各 `1` vCPU / `2Gi`） | `89.199 s`（Version 7，进程丢失），`22.862 s`（Version 9，无故障），`73.868 s`（改向），`75.249 s`（审批）；部署耗时未记录 | 没有记录虚拟机规格；Hosted Agent 会话和 Translator S1 调用计费，没有记录价格 |
| 图片大小限制测试（第 6 步），`2026-04-16` | 本机调用 Agent Service 项目端点和 Azure OpenAI 直连端点，模型 `gpt-4o-mini` | 未记录 | 没有记录虚拟机规格；模型调用计费，没有记录 token 价格 |
| 图片大小限制重测（第 6 步），`2026-12-09` | 本机调用 Sweden Central 一个 Foundry 资源的项目端点和 Azure OpenAI 端点，模型 `gpt-4o-mini` | 22 个请求用了 1 分 45 秒（UTC `01:49:16` 至 `01:51:01`） | 没有记录虚拟机规格；模型调用计费，没有记录 token 价格 |

数据来源：离线测试耗时来自 `2026-12-08` 运行 3 次 `python -m unittest discover -s tests`，unittest 每次报告 `0.167 s` 到 `0.179 s`。Toolbox Demo 的耗时来自 [`Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md`](Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md) 的「5. 验证结果」「实测延迟」两节和 MicroVM 日志节选。长运行恢复的耗时是各次运行的总耗时，来自 [`owned-hosted-agent-translation-local.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-translation-local.json)、[`owned-approval-local.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-approval-local.json)、[`owned-hosted-agent-dotnet.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-dotnet.json)、[`owned-hosted-agent-live-translation.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live-translation.json)、[`owned-hosted-agent-live.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live.json)、[`owned-steering-live.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-steering-live.json) 和 [`owned-approval-live.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-approval-live.json)；容器规格来自各 Agent 的 `azure.yaml`。图片大小限制测试的日期和模型来自 [`test_agent_service_image.py`](Foundry-Agent-Service-Image-Size-Limit/scripts/test_agent_service_image.py)，重测耗时来自 [`retest-20261209.txt`](Foundry-Agent-Service-Image-Size-Limit/data/retest-20261209.txt)。没有哪个阶段记录了 Azure 虚拟机规格，所以 Azure Retail Prices API（Linux 按需付费，`2026-12-08` 读取）的价格都用不上；Foundry Hosted Agent 会话、Azure Translator S1 调用和模型调用都计费，本目录没有文件记录它们的价格。以上数字不含存储、网络、容器镜像仓库、Application Insights 数据接入、空闲时间和各个部署步骤，这些都没有文件记录。

## 操作步骤

先运行根目录离线测试，再按需进入对应专题子目录复现线上场景。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | sparse checkout 本目录并运行 21 项根目录离线测试 | `git clone --filter=blob:none --sparse ...` 与 `python -m unittest discover -s tests -v` | 2 秒内（仅测试，[实测](docs/TESTING_CN.md#根目录离线测试)） |
| 2 | 本机 + Azure | 复现 BRK241 `field-ops-agent` 与 `fibey-coordinator` 官方示例 | `git clone https://github.com/microsoft/Build26-BRK241-...` 后执行 `azd provision` 与 `azd deploy` | 未记录 |
| 3 | 本机 | 拉取 Git LFS 数据并校验 4 个 ModelOps API 形态 | `git lfs pull` 后执行 `python scripts/validate_api_surface.py --check` | 未记录 |
| 4 | 本机 + Azure | 运行 Toolbox Demo 静态检查与实时冒烟测试 | `python scripts/repo_check.py` 后执行 `python scripts/smoke_test.py` | 静态：1 秒内（[实测](docs/TESTING_CN.md#各项检查)）；线上：未记录 |
| 5 | 本机 + Azure | 运行本地 Translator S1 进程丢失恢复与章节自检 | `python hosted-agent\run_local_recovery.py ...` 与 `python scripts\validate_repo.py` | 本地 S1 运行：`41.556 s`（实测） |
| 6 | 本机 + Azure | 复现内联 base64 阈值并验证缩放与 `file_id` 绕过方案 | `python scripts/test_agent_service_image.py`、`find_threshold.py`、`verify_resize_workaround.py`、`retest_inline_image.py` | 重测：1 分 45 秒 |

前提条件：

- **离线检查（第 1 步）。** 仅需 Python `3.11+` 标准库，无需 Azure 订阅、网络访问或 `pip install`。
- **Git LFS（第 3 步与第 6 步原始 JSON）。** 如需在本地读取或校验 7 个由 Git LFS 管理的章节 JSON/MP4 文件，请先安装 Git LFS 并执行 `git lfs pull`。
- **Azure 与 Foundry 工具（第 2、4、5、6 步）。** 具备 Microsoft Foundry 权限的 Azure 订阅、Azure CLI（`az login`）；托管部署另需 `azd`（BRK241 要求 `v1.24+`，长运行恢复要求 `1.27.1+`）以及各专题 `requirements.txt` 指定的 Python `3.11+` / `3.12+` / `3.13` 环境。
- **角色与密钥。** Foundry 项目上的 `Azure AI User`（Toolbox Demo）、`Foundry Project Manager` 与 Azure Translator S1 资源上的 `Cognitive Services User`（长运行恢复），以及环境变量 `FOUNDRY_KEY` 和 `AOAI_KEY`（图片大小限制专题；`retest_inline_image.py` 也可以用 `az login` 取得的 Microsoft Entra 令牌）。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Agent-Lifecycle-Build-Deploy-Operate
cd Agents/Foundry-Agent-Lifecycle-Build-Deploy-Operate

python -m unittest discover -s tests -v
```

预期输出（无需登录 Azure）：

```text
Ran 21 tests in <n>s

OK
```

### 2. 部署 BRK241 示例 Agent

命令取自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（需 `azd` v1.24+、`azd extension install azure.ai.agents` 与 Python 3.12+）：

```bash
git clone https://github.com/microsoft/Build26-BRK241-from-prototype-to-production-build-and-run-agents-at-scale.git
cd Build26-BRK241-from-prototype-to-production-build-and-run-agents-at-scale
azd provision
azd deploy
```

实验结束后执行 `azd down` 清理资源。

### 3. 校验 ModelOps API 形态矩阵

命令取自 [`Foundry-Agent-ModelOps-Governance/README-CN.md`](Foundry-Agent-ModelOps-Governance/README-CN.md)（先通过 `git lfs pull` 拉取 `data/api-surfaces.json` 实体）：

```bash
cd Foundry-Agent-ModelOps-Governance
python scripts/validate_api_surface.py --check
python scripts/validate_api_surface.py --format markdown
```

预期输出：

```text
Validated 4 API surfaces.
Governance-plane conclusion: unified_context_specialized_operations
```

### 4. 检查并冒烟测试 Hosted Agent + Toolbox 示例

命令取自 [`Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md`](Foundry-Hosted-Agent-Toolbox-Demo/README-CN.md)（运行 `smoke_test.py` 前先复制 `.env.example` 为 `.env` 并填写项目端点和部署名）：

```bash
cd Foundry-Hosted-Agent-Toolbox-Demo
python scripts/repo_check.py
pip install -r requirements.txt
python scripts/smoke_test.py
```

`smoke_test.py` 预期输出标记：

```text
WEB_RESULT_START
...
WEB_RESULT_END
CODE_RESULT_START
The sum of the squares of the integers from 1 to 5 is 55.
CODE_RESULT_END
```

### 5. 运行长运行 Agent 进程丢失恢复与章节自检

命令取自 [`Foundry-Long-Running-Agent-Resilience/README-CN.md`](Foundry-Long-Running-Agent-Resilience/README-CN.md)（需登录 Azure CLI 且具备 Azure Translator S1 的 `Cognitive Services User` 权限）：

```powershell
Set-Location Foundry-Long-Running-Agent-Resilience
python -m pip install --no-input -r hosted-agent\src\lra-evidence-agent\requirements.txt
python hosted-agent\run_local_recovery.py --workload translator_batch --crash-after-stage 3 --stage-delay-ms 1000 --report .demo-state\translation-recovery.json --log-report .demo-state\translation-events.jsonl
python -m unittest discover -s tests -v
python scripts\validate_repo.py
```

运行 `Foundry-Long-Running-Agent-Resilience/tests` 前需先安装 `demo-portal\requirements.txt`，以供 `test_demo_portal.py` 导入 `fastapi`。

### 6. 复现内联 base64 图片大小阈值与绕过方案

命令取自 [`Foundry-Agent-Service-Image-Size-Limit/README-CN.md`](Foundry-Agent-Service-Image-Size-Limit/README-CN.md)（先设置 `FOUNDRY_KEY`、`AOAI_KEY`、`AGENT_SVC_BASE` 与 `AOAI_BASE`）：

```bash
cd Foundry-Agent-Service-Image-Size-Limit
pip install azure-ai-projects azure-identity Pillow
python scripts/test_agent_service_image.py
python scripts/find_threshold.py
python scripts/verify_resize_workaround.py
python scripts/retest_inline_image.py
```

### 某一步停下来时

| 看到报错或现象 | 处理方法 |
|---|---|
| 运行 `Foundry-Agent-ModelOps-Governance/scripts/validate_api_surface.py` 报 `JSONDecodeError` | 先执行 `git lfs pull`，把 `data/api-surfaces.json` 从 LFS 指针替换为实体 JSON |
| Toolbox MCP 返回 `401 Unauthorized` | 运行 `az account show` 和 `az account set --subscription <subscription-id>`，确认 Foundry 项目已赋 `Azure AI User` 角色，设置 `AZURE_AUTH_MODE=cli`，并保留请求头 `Foundry-Features: Toolboxes=V1Preview` |
| 调用 Toolbox 内 `web_search` 报 `DeploymentNotFound` | 保持 `ENABLE_DIRECT_WEB_SEARCH=true`，让运行时改走 Responses API 的 `direct_web_search` |
| Toolbox Demo 创建工具报 `Multiple tools without identifiers` 或拒绝空 `vector_store_ids` | 为每个内置工具提供稳定 `name`，并在创建 `file_search` 前配置 `VECTOR_STORE_ID` 或 `FILE_SEARCH_VECTOR_STORE_IDS` |
| 启动 `Foundry-Hosted-Agent-Toolbox-Demo/main.py` 时端口 `8088` 被占用 | 换端口启动：`PORT=8090 python main.py`，并在 `scripts/http_smoke_test.py` 传入 `--base-url http://localhost:8090` |
| 运行 `Foundry-Long-Running-Agent-Resilience/tests` 报 `ModuleNotFoundError: No module named 'fastapi'` | 运行根目录离线测试（`python -m unittest discover -s tests`，仅需标准库），或先安装 `Foundry-Long-Running-Agent-Resilience/demo-portal/requirements.txt` |
| `Foundry-Long-Running-Agent-Resilience` 中先 steer 后崩溃一直停在 `in_progress` | `azure-ai-agentserver-core` 2.0.0 与 2.1.0 的已知预览边界（见 `evidence/steering-order-boundary.json`）；当前仅验证了先崩溃、恢复、再 steer 的顺序 |
| 运行图片限制脚本报 `ERROR: Set FOUNDRY_KEY and AOAI_KEY env vars` | 先导出 `FOUNDRY_KEY` 和 `AOAI_KEY`（以及 `AGENT_SVC_BASE` / `AOAI_BASE`）再执行 |
| `/responses` 返回 `400 invalid_payload: "The provided data does not match the expected schema"`（`2026-04-16` 出现，`2026-12-09` 重测未复现） | 改用 `POST /openai/v1/files`（`purpose="assistants"`）上传图片并传 `file_id`，或在 base64 编码前将原图缩放到 `~48 KB` 以下（`max_body_kb=60`） |
