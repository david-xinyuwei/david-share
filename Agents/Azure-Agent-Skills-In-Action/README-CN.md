# Azure Agent Skills 实测：63 个 Azure MCP 顶层工具与 61 个技能验证

[![MCP 工具](https://img.shields.io/badge/Azure%20MCP%20%E5%B7%A5%E5%85%B7-63%20%E4%B8%AA%E6%8E%A2%E6%B4%BB%20%C2%B7%2045%20%E4%B8%AA%E5%AE%9E%E8%B7%91-0078D4)](#结果-263-个-azure-mcp-顶层工具在-64-秒内有-45-个实跑成功)
[![技能验证](https://img.shields.io/badge/%E5%B7%B2%E9%AA%8C%E8%AF%81%E6%8A%80%E8%83%BD-61%20%E4%B8%AA%EF%BC%88%E8%B7%A8%205%20%E7%A7%8D%E8%AF%AD%E8%A8%80%EF%BC%89-0078D4)](#结果-461-个已验证技能在核心能力foundry-和-5-种-sdk-语言上产出真实交付物)
[![实测日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%A5%E6%9C%9F-2026--05--12-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-18%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

Agent Skill 本质上是一个符合 [Agent Skills 规范](https://agentskills.io/specification) 的 `SKILL.md` 文件（包含用于路由匹配的 `description`、执行约束和参考资料），用来把通用 Coding Agent 变成按规范干活的专项操作员。本评估不照搬官方 README，而是拿 Azure 和微软的 3 个相关仓库——[microsoft/azure-skills](https://github.com/microsoft/azure-skills)（`v1.1.39`）、[microsoft/skills](https://github.com/microsoft/skills) 与 [MicrosoftDocs/Agent-Skills](https://github.com/MicrosoftDocs/Agent-Skills)——在真实环境上直接跑通，回答 5 个问题：

1. 微软这 3 个技能仓库各自覆盖什么范围？`@azure/mcp@latest` 实际暴露了多少个顶层工具？
2. 在真实订阅上对全部 Azure MCP 顶层工具跑只读探活，多少个能跑通，其余停在哪里？
3. 直接走 JSON-RPC 调用与 `SKILL.md` 里的工具名有什么差别？相比原生 `az` CLI，技能层到底省在哪里？
4. 除 Azure 资源运维外，技能在核心工程、Foundry 和 5 种 SDK 语言上能产出哪些具体交付物？
5. `azure-prepare -> azure-validate -> azure-deploy` 三步门禁什么时候才触发？Foundry 源码部署和 APM 怎么管生命周期？

答案见[实现效果](#实现效果)。2026-05-12 的完整实测记录、26 个与 174 个技能清单、APM 拆解以及全部内联交付物见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要在本地跑离线测试或在自己的订阅里复现 Azure MCP 评估，按[操作步骤](#操作步骤)执行。

<img src="images/architecture-overview.png" width="900" alt="三层能力栈架构图：顶层为 AI Coding Agent（Copilot、Claude、Codex），中间层并列展示 Skills 层（SKILL.md 与参考资料，定义怎么做）与 Azure MCP Server（63 个顶层工具及子命令，提供执行工具），底层为实时 Azure 服务（Compute、Storage、AI Foundry、AKS、Cosmos DB、Key Vault、Entra ID、Monitor、Networking）。底部流程箭头为：User Prompt 到 Match Skill、Load SKILL.md、Invoke MCP 与 Live Azure。">

图里画的是由 `images/generate_diagrams_v2.py` 生成的原创架构示意图：Coding Agent 根据用户提示词匹配技能的 `description`，加载 `SKILL.md` 规则，再通过 Azure MCP Server 调用真实 Azure 服务。注意静态 PNG 仍印着早期 5 仓库快照数字（`179 Skills`），而正文采用 2026-05-11 至 2026-05-13 核查的三仓库口径：26（`microsoft/azure-skills` v1.1.39）、174（`microsoft/skills`）和 193（`MicrosoftDocs/Agent-Skills`）。

开始之前要知道 4 点：

- **日期与版本。** 源仓库盘点于 2026-05-11 至 2026-05-13 完成（`microsoft/azure-skills` `v1.1.39`）；63 工具实时评估于 2026-05-12 在 Ubuntu 24.04 上运行（`Node.js v22.22.2`、`npx 10.9.7`、`@azure/mcp@latest`，未锁定版本）；Foundry 源码部署文档核查于 2026-05-28。
- **截至 2026-05-28 的预览状态。** Foundry Source Code Deploy（`CodeAgents=V1Preview,HostedAgents=V1Preview`）、Foundry Toolboxes（`Toolboxes=V1Preview`）、Foundry Memory、Foundry Managed Skills、Foundry IQ Knowledge Bases、Entra Agent ID（Microsoft Graph `/beta`）以及多数 Azure Rust SDK crate 均为 preview 功能。
- **脱敏与本地脚本配置。** 2026-12-07 已将 `evaluation/results/` 中的订阅 ID、租户 ID、对象 GUID 与资源名替换为 `YOUR-SUBSCRIPTION-ID`、`<redacted-guid>` 等占位符。实跑 `scripts/run_full_value_evaluation.js` 前须先把顶部的 `const SUB = 'YOUR-SUBSCRIPTION-ID'` 改为自己的订阅 ID（`scripts/test_mcp_execute_all.js` 通过 `process.env.SUB` 读取）。
- **61 个已验证技能的口径。** 这 61 个技能包含实跑交付物（12 个核心技能、11 个 Foundry 子技能和可运行代码模块）以及跨 5 种语言的 SDK 移植验证；未在示例中使用而标记为 `APPLICABLE-NOT-USED` 或 `APPLICABLE-FOR-PORT` 的条目均已在 [`skill-demos/`](skill-demos/) 与 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 中如实注明。

## 实现效果

按工作的先后顺序，5 个结果：

1. [3 个仓库边界清晰，Azure MCP 暴露 63 个顶层工具](#结果-13-个仓库边界清晰azure-mcp-暴露-63-个顶层工具)：`microsoft/azure-skills` 含 26 个技能（`31` 个 `SKILL.md`、`613` 个文件），`microsoft/skills` 含 174 个技能，`MicrosoftDocs/Agent-Skills` 含 193 个技能；`@azure/mcp@latest` 的 `tools/list` 暴露 63 个顶层工具，`.mcp.json` 仅配 1 个 server 入口。
2. [63 个 Azure MCP 顶层工具在 64 秒内有 45 个实跑成功](#结果-263-个-azure-mcp-顶层工具在-64-秒内有-45-个实跑成功)：45 个 `EXECUTED`、9 个 `SCHEMA_VERIFIED`、5 个 `TOOL_ERROR`、2 个 `BLOCKED_UNSAFE`、2 个 `FAILED`（54/63 拿到实跑数据或有效 schema）。
3. [复合工具需走 2 步 learn-then-execute 调用，技能层在复杂 API 上省时明显](#结果-3复合工具需走-2-步-learn-then-execute-调用技能层在复杂-api-上省时明显)：`quota_usage_check` 在 3,541 ms 返回 18,634 字符（手写 `az rest` 报 HTTP 400），`extension_cli_generate` 在 5,093 ms 生成 `az vm list --query` 命令。
4. [61 个已验证技能在核心能力、Foundry 和 5 种 SDK 语言上产出真实交付物](#结果-461-个已验证技能在核心能力foundry-和-5-种-sdk-语言上产出真实交付物)：12 个核心技能 + 11 个 Foundry 子技能 + 38 个 SDK 技能，包括 14 页带 Learn 来源的 PPTX、126 秒双人 WAV 播客、5 工具只读 FastMCP 服务器和 5.7/10 前端审计报告。
5. [部署门禁只管资源变更，Foundry 源码部署与 APM 补齐生命周期管理](#结果-5部署门禁只管资源变更foundry-源码部署与-apm-补齐生命周期管理)：资源变更走 `azure-prepare`（164 文件）-> `azure-validate`（17 文件）-> `azure-deploy`（41 文件）；Foundry 源码部署上传 `.zip` 约 2 分钟构建完成；APM 用 9 个斜杠命令和 15 个知识技能覆盖 8 个客户端。

数据来源：所有实时 MCP 指标来自 2026-05-12（`2026-05-12T04:55:54.769Z` 至 `2026-05-12T04:56:58.750Z`）在 Ubuntu 24.04 Azure VM 上对 Owner 权限订阅的实跑（含 30+ 资源组、8 台 VM、19 个 Cognitive Services、20 个 Log Analytics 工作区、10 个存储账户和 8 个 ML 工作区）。原始数据保存在 [`evaluation/results/full_value_evaluation.json`](evaluation/results/full_value_evaluation.json)、[`evaluation/results/full_value_matrix.csv`](evaluation/results/full_value_matrix.csv)、[`evaluation/results/full_value_summary.md`](evaluation/results/full_value_summary.md)、[`evaluation/results/mcp_test_results.txt`](evaluation/results/mcp_test_results.txt)、[`evaluation/results/mcp_comparison_output.txt`](evaluation/results/mcp_comparison_output.txt) 与 [`evaluation/cli_baseline/`](evaluation/cli_baseline/)。完整分析、清单与逐技能提示词见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；交付物在 [`skill-demos/`](skill-demos/) 与 [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx)；离线检查细则见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：3 个仓库边界清晰，Azure MCP 暴露 63 个顶层工具

| 仓库 | 核查范围（2026-05-11 至 2026-05-13） | 数量 | 定位边界 |
|---|---|---|---|
| [MicrosoftDocs/Agent-Skills](https://github.com/MicrosoftDocs/Agent-Skills) | 从 Azure Learn 文档生成的 19 个服务类别预置技能 | 193 个 Azure 技能 | 不是通用 Office 或 M365 文档编辑技能库 |
| [microsoft/azure-skills](https://github.com/microsoft/azure-skills)（`v1.1.39`） | 上游标准 Azure 运维插件、Azure MCP Server 与 Foundry 入口 | 26 个顶层技能（31 个 `SKILL.md`，613 个文件） | 仅覆盖 Azure 资源操作与部署门禁 |
| [microsoft/skills](https://github.com/microsoft/skills) | 包含同步过来的 `azure-skills`、核心技能、Foundry、`deep-wiki`（13 命令、3 Agent、10 技能）与 5 语言 SDK 技能的总仓库 | 174 个技能（10 Core、11 Foundry、39 Python、29 .NET、25 TypeScript、26 Java、7 Rust） | 覆盖更广的 Coding Agent 技能总仓库 |

虽然 `microsoft/azure-skills` 的 README 写着「跨 40+ Azure 服务的 200+ 结构化工具」，但 2026-05-12 调用 `@azure/mcp@latest` 的 `tools/list` 实际返回 **63 个顶层工具**。绝大多数顶层工具都是复合网关，需要通过 `{"command": "learn"}` 发现下级子命令：`foundry learn` 返回了 51,578 字符的子命令 schema，`compute learn` 返回了 42 KB。此外，`.mcp.json` 只配置了 1 个 server（`azure`，启动命令 `npx -y @azure/mcp@latest server start`）；所谓 "Foundry MCP" 实际上是同一个 server 内的 `foundry` 工具入口。完整清单与 `.mcp.json` 核查见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。

### 结果 2：63 个 Azure MCP 顶层工具在 64 秒内有 45 个实跑成功

2026-05-12 运行 [`scripts/run_full_value_evaluation.js`](scripts/run_full_value_evaluation.js)，在 64 秒（`63.981 s`）内探活全部 63 个顶层工具：

| 最终状态 | 工具数 | 2026-05-12 评估中的含义 |
|---|---:|---|
| `EXECUTED` | 45 | 安全只读命令返回了真实 Azure 数据、实时空列表或结构化指导 |
| `SCHEMA_VERIFIED` | 9 | 通过 `learn` 拿到了有效命令 schema，但执行需要测试订阅里不存在的资源实例（`keyvault`、`servicebus`、`servicefabric`、`speech`、`foundryextensions`、`confidentialledger`、`datadog`、`mysql`、`deploy`） |
| `TOOL_ERROR` | 5 | 工具可调用但返回服务端错误或本地前置缺失（`foundry`、`applens`、`loadtesting`、`marketplace`、`extension_azqr`） |
| `BLOCKED_UNSAFE` | 2 | 选中的命令有副作用（`communication`、`azuremigrate`），脚本按安全策略跳过 |
| `FAILED` | 2 | 未拿到可用 schema 或运行结果（`applicationinsights` 缺 `resourceIds` 报 HTTP 400；`extension_cli_install` 缺 `--cli-type` 报 HTTP 400） |

来自 [`evaluation/results/full_value_matrix.csv`](evaluation/results/full_value_matrix.csv) 的 12 个代表性 `EXECUTED` 工具：

| 工具 | 执行子命令 | 延迟（ms） | 输出长度（字符） |
|---|---|---:|---:|
| `role` | `role_assignment_list` | 647 | 30,041 |
| `quota` | `quota_usage_check` | 3,541 | 18,634 |
| `azureterraform` | `azureterraform_azurerm_get` | 491 | 33,964 |
| `bicepschema` | `bicepschema_get` | 461 | 19,673 |
| `policy` | `policy_assignment_list` | 10,652 | 12,074 |
| `group_list` | `group_list` | 1,133 | 7,308 |
| `pricing` | `pricing_get` | 267 | 6,928 |
| `advisor` | `advisor_recommendation_list` | 976 | 5,396 |
| `compute` | `compute_vm_get` | 1,463 | 361 |
| `extension_cli_generate` | `extension_cli_generate` | 5,093 | 877 |
| `subscription_list` | `subscription_list` | 8 | 264 |
| `functions` | `functions_language_list` | 90 | 9,977 |

脱敏后的原始实跑输出摘录（[`evaluation/results/mcp_comparison_output.txt`](evaluation/results/mcp_comparison_output.txt)）：

```text
>>> [1] [Scenario 1] List all subscriptions

[id=1] SUCCESS (264 chars)
{"status":200,"message":"Success","results":{"subscriptions":[{"subscriptionId":"YOUR-SUBSCRIPTION-ID","displayName":"demo-subscription","state":"Enabled","tenantId":"YOUR-TENANT-ID","isDefault":false}]},"duration":0}

>>> [14] [Scenario 14] Generate CLI: 'find all idle VMs > 30 days'

[id=14] SUCCESS (959 chars)
{"status":200,"message":"Success","results":{"command":"{\"data\": [{\"scenario\": \"Find all VMs that have been deallocated for more than 30 days in subscription YOUR-SUBSCRIPTION-ID\", ... \"example\": \"az vm list --subscription YOUR-SUBSCRIPTION-ID --query '[?powerState==`deallocated`]'\", \"command\": \"az vm list\"}]}","cliType":"az"},"duration":0}
```

边界说明：2026-05-12 这轮评估只跑只读命令，写操作被 `scripts/run_full_value_evaluation.js` 中的 `destructiveWords` 拦截。在缺少 Reader 权限的订阅上，`group_resource_list` 返回 HTTP 403，确认 MCP Server 严格遵守 Azure RBAC。

### 结果 3：复合工具需走 2 步 learn-then-execute 调用，技能层在复杂 API 上省时明显

2026-05-12 的直连 JSON-RPC 实测揭示了上游 README 未写明的 2 个协议细节：

- **宿主机添加前缀。** `SKILL.md` 里写的是 `mcp_azure_mcp_subscription_list`，但原始 MCP Server 暴露的是无前缀短名（`subscription_list`、`compute`、`quota`、`foundry`）；`mcp_azure_mcp_` 前缀由 Agent 宿主（VS Code 或 Copilot CLI）注册时附加。
- **2 类工具参数格式不同。** 简单工具（`subscription_list`、`group_list`、`group_resource_list`）直接接收扁平参数；复合工具（`compute`、`foundry`、`pricing`、`quota`、`role`、`monitor`）必须先发 `learn` 拉取子命令，再以 `command` 加扁平参数执行（不能包进 JSON 字符串 `parameters`）：

```js
// 第 1 步：发现子命令与必需参数
send("compute", { command: "learn" });

// 第 2 步：用 command 加扁平参数执行
send("compute", {
  command: "compute_vm_get",
  subscription: SUB,
  "resource-group": "winvm"
});
```

2026-05-12 原生 `az` CLI（[`evaluation/cli_baseline/`](evaluation/cli_baseline/)）与 Azure MCP 实测对比：

| 任务 | 无技能（原生 `az` CLI） | 有技能（Azure MCP） |
|---|---|---|
| 列出订阅 | `az account list -o table` 耗时 `0.949 s`，返回文本表格 | `subscription_list` 耗时 8 ms，返回 264 字符结构化 JSON（便于 LLM 直接解析） |
| 查询 Cognitive Services 配额 | 手写 `az rest` 未查准路径、版本和过滤语法时报 `Bad Request` | `quota_usage_check` 耗时 3,541 ms，返回 18,634 字符逐模型 TPM/PTU JSON |
| 自然语言生成 `az` CLI | 工程师需手动回忆 JMESPath 过滤语法 | `extension_cli_generate` 耗时 5,093 ms，返回结构化 `az vm list --query` 命令（877 字符） |

对已经熟记的简单命令（如 `az group list`），技能层增益很小；在配额、定价、IaC schema 查询与自然语言转 CLI 上，技能层省去大量查文档时间。

### 结果 4：61 个已验证技能在核心能力、Foundry 和 5 种 SDK 语言上产出真实交付物

在 [`skill-demos/`](skill-demos/) 与 [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx) 中，共按 `提示词 -> 技能 -> 交付物` 三元组验证了 **61 个技能**：**12 个核心技能**、**11 个 `microsoft-foundry` 子技能**，以及跨 5 种语言的 **38 个 SDK 技能**（Python 10、.NET 8、TypeScript 8、Java 7、Rust 5）。

<img src="slides/preview/slide-01.png" width="780" alt="使用 microsoft-docs 技能与 python-pptx 生成的 14 页执行摘要幻灯片第 1 页，页脚标注 learn.microsoft.com 来源链接。">

图里是 14 页幻灯片 [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx) 的第 1 页，2026-05-12 通过 `microsoft-docs` 技能与 `slides/gen_azure_skills_ppt_v2.py` 生成，每页页脚均附 `learn.microsoft.com` 源 URL。

仓库内的代表性已验证交付物：

| 技能 | 提示词强制约束 | 仓库内交付物 | 实测指标或范围 |
|---|---|---|---|
| `microsoft-docs` | 每条事实拉自 `learn.microsoft.com` 并在页脚标注 URL | [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx) | 14 页 PPT + 14 张 PNG 预览图 |
| `deep-wiki`（`wiki-page-writer`） | 暗色 Mermaid 图 + `file:line` 源码引用 | [`skill-demos/deep-wiki/wiki-sample-page.md`](skill-demos/deep-wiki/wiki-sample-page.md) | 3 张 Mermaid 图拆解 `run_full_value_evaluation.js` |
| `podcast-generation` | 24 kHz / 16-bit / 单声道 PCM 封装 RIFF/WAVE 头 | [`skill-demos/podcast-generation/evaluation-podcast.wav`](skill-demos/podcast-generation/evaluation-podcast.wav) + [逐字稿](skill-demos/podcast-generation/evaluation-podcast-transcript.txt) | 5.8 MB（6,045,644 bytes），约 126 秒，10 轮对话；因 Realtime WebSocket 单会话仅支持 1 种音色，改用 `gpt-4o-mini-tts` REST（`onyx` + `nova`）实现 2 人对话 |
| `frontend-design-review` | 按 5 维度评分并给出前 3 项整改 | [`skill-demos/frontend-design-review/review-report.md`](skill-demos/frontend-design-review/review-report.md) | 审查 726 行 HTML：总分 5.7/10（可访问性 4/10、响应式 2/10） |
| `github-issue-creator` | 固定模板 + 严重级别匹配影响面 | [`skill-demos/github-issue-creator/generated-issues.md`](skill-demos/github-issue-creator/generated-issues.md) | 6 行原始错误日志整理为 3 个结构化 GitHub Issue |
| `mcp-builder` | FastMCP、`eval_*` 前缀、`readOnlyHint: True`、`py_compile` 校验 | [`skill-demos/mcp-builder/evaluation_mcp_server.py`](skill-demos/mcp-builder/evaluation_mcp_server.py) | 5 个只读 MCP 工具对外提供 63 工具评估数据 |
| `cloud-solution-architect` | 跑完 7 步架构评审 + WAF 支柱 + ADR | [`skill-demos/cloud-solution-architect/architecture-design.md`](skill-demos/cloud-solution-architect/architecture-design.md) | RAG Agent 方案：11 项技术选型、10 个设计模式、3 条 ADR |
| `kql` | 聚合前显式转换 `dynamic`、用 `ago()`、用 `percentile()` 而非 `avg()` | [`skill-demos/kql/agent-monitoring.kql`](skill-demos/kql/agent-monitoring.kql) | 7 条 Application Insights 监控查询 |
| `continual-learning` | 4 类记忆（`tool_insight`、`mistake`、`pattern`、`preference`） | [`skill-demos/continual-learning/learnings.md`](skill-demos/continual-learning/learnings.md) | 2026-05-12 沉淀 16 条项目级经验 |
| `skill-creator` | 带 `USE FOR` / `DO NOT USE FOR` 的 YAML frontmatter | [`skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md`](skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md) | 可复用的 `azure-mcp-evaluation` 技能规范 |
| `entra-agent-id` | Graph `/beta`、`ClientSecretCredential`、必经 `BlueprintPrincipal` | [`skill-demos/entra-agent-id/provision_agent_identity.py`](skill-demos/entra-agent-id/provision_agent_identity.py) | 3 步 Entra Agent ID 置备脚本 |

边界说明：38 个 SDK 技能中，磁盘上在 `skill-demos/sdk-*` 落盘了 10 个 Python、8 个 .NET、7 个 TypeScript、7 个 Java 和 4 个 Rust 源码文件；其余 2 条（`azure-keyvault-secrets-ts` 与 `azure-keyvault-secrets-rust`）因示例全程采用托管标识而非密钥，在对应语言 README 中标为 `APPLICABLE-NOT-USED`。

### 结果 5：部署门禁只管资源变更，Foundry 源码部署与 APM 补齐生命周期管理

并非所有技能都走同一条流水线。只有会创建或修改 Azure 资源的部署类技能才触发围绕 `.azure/deployment-plan.md` 的 3 阶段门禁：`azure-prepare`（164 文件，只出计划和 IaC，禁止执行部署）、`azure-validate`（17 文件，写入验证证据且是唯一有权把状态置为 `Validated` 的技能）、`azure-deploy`（41 文件，检查 `Validated` 后再部署）。

对于 Foundry Hosted Agents，Microsoft Learn（[Deploy a hosted agent from source code (preview)](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent-code?tabs=bash)，2026-05-28 核查）定义了 2 种互斥部署字段，已在 [`skill-demos/foundry-source-deploy/`](skill-demos/foundry-source-deploy/) 验证：

| 维度 | 容器部署（`container_configuration`） | 源码部署（`code_configuration`，preview） |
|---|---|---|
| 交付件与依赖 | Docker 镜像推送至 ACR；Dockerfile 内 `apt-get` 安装系统包 | `.zip`（`main.py` + `requirements.txt`）；云端 `remote_build` 或 `bundled`，无需 Docker/ACR |
| 请求格式与构建耗时 | JSON 请求体；以 ACR tag/digest 追踪版本 | `multipart/form-data` + SHA-256 请求头；[部署记录](skill-demos/foundry-source-deploy/README.md#deployment-evidence)中 `creating -> active` 约 2 分钟（测试日期未记录） |
| 适用场景 | 需要系统级二进制依赖（`ffmpeg`、字体、原生库）的 Agent | 纯 Python Agent |

在多 Agent 运维层面，APM（[sathik11/foundry-agent-skillpack](https://github.com/sathik11/foundry-agent-skillpack) `v0.20.0`）与 `microsoft-foundry` 技能互补：它把 9 个斜杠命令（`/plan-agent` 到 `/audit-drift`）、15 个知识技能和 1 个 Agent 角色装进 8 个目标客户端（`agent-skills`、`copilot`、`claude`、`cursor`、`windsurf`、`codex`、`gemini`、`opencode`），并以 `agent-status.json` 持久化状态。全量加载 174 个技能会引起 context rot，团队应按工作负载按需安装（选型表见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)）。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 复核 3 个仓库的技能数量（2026-05-11 至 2026-05-13；第 4 步） | 未记录 | 未记录 | 未计算：没有记录运行的机器 |
| 对 63 个顶层工具做只读 Azure MCP 评估（2026-05-12；第 3 步） | 一台 Ubuntu 24.04 的 Azure VM，没有记录 VM 规格；Node.js `v22.22.2`、`@azure/mcp@latest` | 从 `startedAt` 到 `finishedAt` 共 63.981 秒 | 未计算：没有记录 VM 规格 |
| 结果 3 的原生 `az` CLI 基线（2026-05-12） | 未记录 | `az account list` 用了 0.949 秒；其余基线命令没有记录耗时 | 未计算：没有记录运行的机器 |
| `skill-demos/` 和 `slides/` 里的技能交付物（结果 4） | 未记录 | 未记录 | 未记录；播客调用了 Azure OpenAI `gpt-4o-mini-tts` |
| 用源码部署一个 hello-world Foundry 托管 Agent（结果 5） | Foundry Hosted Agents，云端 `remote_build`，没有记录区域 | 从 `creating` 到 `active` 约 2 分钟 | 未记录：本项目没有记录托管 Agent 的价格 |
| 第 1 步的 18 项离线测试，不含克隆 | 本机；实测环境是 Windows 11、Python 3.13.17 | 1 秒以内：2026-12-08 跑了 3 次，每次 0.22 到 0.34 秒 | 不产生 Azure 费用 |

数据来源：评估耗时是 [`evaluation/results/full_value_evaluation.json`](evaluation/results/full_value_evaluation.json) 里 `finishedAt`（`2026-05-12T04:56:58.750Z`）减去 `startedAt`（`2026-05-12T04:55:54.769Z`）。VM 的操作系统、Node.js 版本和 `az account list` 的 0.949 秒见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。源码部署的状态行 `creating → active (~2 min)` 见 [`skill-demos/foundry-source-deploy/README.md`](skill-demos/foundry-source-deploy/README.md)。离线测试在 2026-12-08 用 `python -m unittest discover -s tests` 计时。表里没有算出任何费用：本项目没有记录 Azure VM 规格，所以没法按 Azure Retail Prices API 的目录价（Linux 按需付费，2026-12-08 读取）计算。这些数字不含存储、网络、VM 空闲时间和 Azure OpenAI 调用（播客用的 `gpt-4o-mini-tts`，`deploy.sh` 调用 Agent 时用的 `gpt-4.1-mini`），也不含在 Azure Marketplace 上调用 Claude Opus 4 写播客对话的费用。

## 操作步骤

以下步骤在任意机器上复现离线检查，并在你自己的 Azure 订阅中复现 63 个 Azure MCP 工具的实时评估。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本项目目录并运行 18 项离线测试 | `git sparse-checkout set Agents/Azure-Agent-Skills-In-Action` 后运行 `python -m unittest discover -s tests -v` | 测试：1 秒以内（[实测](docs/TESTING_CN.md#离线测试)）；拉取：未记录 |
| 2 | 本机 | 在 Coding Agent 中安装 Azure Skills 插件 | `apm install microsoft/azure-skills`（或安装 VS Code Azure MCP 扩展） | 未记录 |
| 3 | 本机 | 对自己的订阅跑 63 个 Azure MCP 工具的只读评估 | 修改 `scripts/run_full_value_evaluation.js` 中的 `SUB`，然后执行 `node scripts/run_full_value_evaluation.js` | 约 64 秒 |
| 4 | 本机（可选） | 复核上游技能数量或重新生成 PNG 架构图 | `git clone --depth=1 ...` 或 `python images/generate_diagrams.py` | 未记录 |

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3 标准库，不需要登录 Azure、不需要联网、不安装第三方包。
- **实时 Azure MCP 评估（第 3 步）。** Azure 订阅（2026-05-12 实测使用 `Owner` 权限；`skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md` 说明只读探活至少需 `Reader`）、Node.js 18+ 与 `npx`（实测环境 Ubuntu 24.04、Node.js `v22.22.2`、`npx 10.9.7`），以及已登录的 Azure CLI（`az login`）。
- **部署与可选示例（第 2、4 步）。** 部署工作流需 Azure Developer CLI（`azd auth login`）；运行 `images/generate_diagrams.py` 需 `Pillow`（`pip install Pillow`）；运行 `slides/gen_azure_skills_ppt_v2.py` 需 `python-pptx`；运行 `skill-demos/mcp-builder/evaluation_mcp_server.py` 需 `mcp`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Azure-Agent-Skills-In-Action
cd Agents/Azure-Agent-Skills-In-Action

python -m unittest discover -s tests -v
```

预期输出（Python 3.13 验证通过，无需联网）：

```text
Ran 18 tests in <n>s

OK
```

### 2. 安装 Azure Skills 插件并验证 3 个层级

推荐用 APM 安装，或在 VS Code 中安装 [Azure MCP Extension](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-azure-mcp-server)，也可用以下 CLI 命令：

```bash
# APM（推荐）
apm install microsoft/azure-skills

# Copilot CLI
/plugin marketplace add microsoft/azure-skills
/plugin install azure@azure-skills

# Claude Code
/plugin install azure@claude-plugins-official
```

在 Coding Agent 中依次做 3 项验证：

1. **Skills 层：** 提问 "What Azure services would I need to deploy this project?"，确认输出结构化 Azure 架构建议。
2. **Azure MCP：** 提问 "List my Azure resource groups."，确认返回当前 `az login` 会话下的真实资源组。
3. **Foundry MCP：** 提问 "What AI models are available in Microsoft Foundry?"，确认走 Foundry 工具返回模型结果。

### 3. 运行 63 个 Azure MCP 工具的只读评估

先执行 `az login`。因 2026-12-07 脱敏已把 [`scripts/run_full_value_evaluation.js`](scripts/run_full_value_evaluation.js) 顶部的订阅 ID 替换为 `const SUB = 'YOUR-SUBSCRIPTION-ID'`，运行前先将 `SUB` 改为你的真实订阅 ID（或用环境变量 `SUB` 运行 [`scripts/test_mcp_execute_all.js`](scripts/test_mcp_execute_all.js)），再执行：

```bash
node scripts/run_full_value_evaluation.js
```

预期输出结构（2026-05-12 实测结果；具体数字会随你订阅内的资源而变化）：

```text
Discovered 63 top-level MCP tools.
...
Final summary: { EXECUTED: 45, TOOL_ERROR: 5, SCHEMA_VERIFIED: 9, BLOCKED_UNSAFE: 2, FAILED: 2 }
Wrote .../evaluation/results/full_value_evaluation.json
Wrote .../evaluation/results/full_value_matrix.csv
Wrote .../evaluation/results/full_value_summary.md
```

### 4. 复现仓库盘点并重新生成架构图（可选）

```bash
git clone --depth=1 https://github.com/microsoft/azure-skills.git /tmp/azure-skills
git clone --depth=1 https://github.com/microsoft/skills.git /tmp/skills

# 统计 SKILL.md 文件数（2026-05-11 实测为 31）与总文件数（2026-05-11 实测为 613）
find /tmp/azure-skills/skills -name "SKILL.md" | wc -l
find /tmp/azure-skills/skills -type f | wc -l

# 确认 .mcp.json 仅配置 1 个 azure server
cat /tmp/azure-skills/.mcp.json

# 可选：重新生成 PNG 架构图
pip install Pillow
python images/generate_diagrams.py
```

### 某一步停下来时

| 看到报错 | 处理方式 |
|---|---|
| `The "command" parameters are required when not learning` | 先用 `{"command": "learn"}` 拉取复合工具子命令，再用 `{"command": "<sub_command>", ...flatArgs}` 执行 |
| `Missing Required options: --subscription` | 在 `subscription` 中传入真实订阅 ID（并替换 `scripts/run_full_value_evaluation.js` 里的 `YOUR-SUBSCRIPTION-ID`） |
| `Missing Required options: --cli-type` / `Invalid CLI type: . Supported values are: az, azd, func` | 调用 `extension_cli_install` 时显式传入 `"cli-type": "az"`（或 `azd`、`func`） |
| `Azure Quick Review CLI (azqr) executable not found in PATH` | 从 [aka.ms/azqr](https://aka.ms/azqr) 安装 `azqr` 并加入 `PATH`，否则 `extension_azqr` 会返回 `TOOL_ERROR` |
| `An error occurred invoking 'model_similar_models_get'.` | 2026-05-12 实测中 `foundry` 该子命令的已知服务端错误，详见 `skill-demos/github-issue-creator/generated-issues.md` |
| `group_resource_list` 或 Graph `/beta` 返回 HTTP `403` | 检查目标订阅的 `Reader` 权限；运行 `provision_agent_identity.py` 时不要用 `DefaultAzureCredential`（CLI token 缺少 Graph `/beta` scope） |
| `ERROR: AZURE_TENANT_ID / AZURE_CLIENT_ID / AZURE_CLIENT_SECRET required.` | 运行 `skill-demos/entra-agent-id/provision_agent_identity.py` 前先导出这 3 个服务主体环境变量 |
| `ERROR: AZURE_OPENAI_AUDIO_API_KEY and AZURE_OPENAI_AUDIO_ENDPOINT required.` | 运行 `skill-demos/podcast-generation/generate_evaluation_podcast.py` 前先导出这 2 个变量（endpoint 不带 `/openai/v1`） |
| 调用 Foundry Toolbox MCP 端点返回 HTTP `404` | 请求头补上 `Foundry-Features: Toolboxes=V1Preview`，并按 `https://ai.azure.com/.default` scope 获取 Bearer token |
