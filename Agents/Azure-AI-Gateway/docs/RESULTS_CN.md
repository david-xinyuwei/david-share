# 结果：测试环境、方法和每项测试

[README](../README_CN.md) · [测试](TESTING_CN.md) · [English](RESULTS.md)

本页放的是 README 概括掉的内容：每项测试及其结果、测试在哪里跑、我们对微软的 lab 改了什么、每个阶段用了多长时间、运行中出过哪些问题，以及每项测试在 README 里没有展开的部分。所有数字都来自 [`results/summary.json`](../results/summary.json)，它由 [`scripts/build_results.py`](../scripts/build_results.py) 根据 [`results/console/`](../results/console/) 里的控制台日志和 [`results/raw/`](../results/raw/) 里保存的响应生成。

## 每项测试及其结果

全部测试，按阶段脚本的顺序编号，最后一列是 README 里报告它的结果编号：

| 测试 | 来源 | 检查什么 | 结果 | README 结果编号 |
|---|---|---|---|---|
| 1 | lab 01、02 | 网关放在 Foundry 前面，首次调用 | 与文档一致：10.09 s 返回 HTTP 200，没有密钥返回 HTTP 401 | 1 |
| 2 | lab 22 | 别名的权重和优先级 | 与文档一致：权重 80/20 时 40 个请求分成 32 和 8；按优先级时 10 个全给第一个模型 | 2 |
| 3 | lab 28 | 网关里的模型选择（预览版） | 与文档一致：5 道难题全部交给 `gpt-6-sol` | 3 |
| 4 | lab 06 | 按调用方的 token 限额 | 与文档一致：第 8 个请求收到 HTTP 429 | 4 |
| 5 | lab 07 | 按调用方的费用预算 | 与文档一致：第 3 个请求收到 HTTP 403 | 4 |
| 6 | lab 29 | 故障转移规则 | 与文档一致：20 个请求 0 个失败 | 5 |
| 7 | lab 08 | 内容安全策略 | 尚未生效：网关什么都没拦 | 6 |
| 8 | lab 04、05 | MCP 联合与工具控制 | 与文档一致 | 7 |
| 9 | lab 11 | Microsoft Entra ID，按别名授予角色 | 与文档一致 | 8 |
| 10 | lab 13 | OpenTelemetry | 修正查询里的引号后与文档一致 | 9 |
| 11 | lab 32 | Foundry 项目连接 | 与文档一致，只有 Responses API 调通 | 10 |

## 测试环境

| 组成部分 | 我们用的是 |
|---|---|
| 日期和时区 | 2026 年 11 月 30 日；控制台时间戳为 UTC+8，Azure Monitor 和下面各表为 UTC |
| 客户端 | 东亚的一台 Windows 11 电脑，经互联网访问；PowerShell 7.7.0，Azure CLI 2.93.0 及 `aigateway` 扩展 1.0.0b34，Python 3.13.15 |
| 区域 | 瑞典中部（Sweden Central），一个资源组 |
| 网关 | Azure AI Gateway，Standard 层，系统分配的托管标识，公网访问开启，工作区 `default` |
| Foundry 资源 | 类型 AIServices，S0，关闭本地密钥认证 |
| 部署 | `gpt-5.4-mini` 2026-03-17 和 `gpt-6-sol` 2026-09-22，Global Standard，各 50 容量；`gpt-5.4-mini-tiny`（模型 `gpt-5.4-mini`），容量 1。同一个资源上还有配套仓库 model router 测试用的部署：`gpt-5.4-nano` 和 model router 部署 `router-practice`；本仓库的请求都没有调用它们 |
| 网关对象 | 模型提供方 `foundry-models`（托管标识）；别名 `gpt-5.4-mini`、`gpt-6-sol`、`chat`、`auto`、`chat-failover`、`chat-safe`；密钥 `app-first-call`、`app-dev`、`support-bot`；MCP 服务器 `learn`；遥测导出器 `appinsights` |
| 第二个 Foundry 资源 | 应用团队的，带项目 `app-team` 和一个网关连接（测试 11） |
| 监控 | 同一资源组里的 Log Analytics 工作区和开启 OTLP 接入的 Application Insights |
| 方法 | [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) 的官方 lab，提交 `feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65`（2026 年 11 月 18 日），PowerShell 路线，lab 的辅助脚本原样使用 |

<img src="../images/test-setup-zh.png" width="900" alt="测试环境示意图：左边是测试电脑，运行阶段脚本、PowerShell 7 和 Azure CLI；右边是瑞典中部的一个资源组，里面有网关、Foundry 资源及其部署、应用团队的 Foundry 资源、Application Insights 和 Log Analytics，以及 Microsoft Entra ID；框外是公开的 Microsoft Learn MCP 服务器。">

README 里的测试环境图，是一张原创的解释图：画出了上表的各个组成部分，以及请求走的路径。

## 方法

每个阶段脚本跑了什么，以及相对 lab 改了什么。“原样”指 lab 的辅助脚本按发布的样子运行，来自上面那个提交的克隆。

| 测试 | 阶段脚本 | 来源 | 我们的改动 |
|---|---|---|---|
| 1 | `s01_provision.ps1`、`s01b_first_call.ps1` | lab 01、02 | 用我们的模型版本代替 lab 的版本；lab 02 的首次调用（Chat Completions 和 Responses API）和不带密钥的检查，另加一次对 `gpt-6-sol` 的调用 |
| 2 | `s02_weights.ps1` | lab 22 | 我们的两个模型；`count-models.ps1` 原样，先 40 个请求再 10 个 |
| 3 | `s03_auto.ps1`、`s03b_single_calls.ps1`、`s03c_retry_simple.ps1` | lab 28 | 我们的两个模型；`route-prompts.ps1` 和它的 10 个提示词原样；另加保留所有响应头的单次调用（`s03b`），以及简单题收到 503 后的三次重试（`s03c`） |
| 4、5 | `s05_limits.ps1`、`s04d_metrics.py` | lab 06、07 | 策略设在后端模型 `gpt-5.4-mini` 上；`trigger-token-limit.ps1` 和 `trigger-cost-limit.ps1` 原样；用 `s04d_metrics.py` 读 Azure Monitor 按部署统计的 `ModelRequests` |
| 6 | `s06_failover.ps1` | lab 29 | 主模型和 lab 一样是容量 1 的 `gpt-5.4-mini`；备用模型是我们的 `gpt-6-sol`；`burst.ps1` 原样 |
| 7 | `s07_content_safety.ps1`、`s07b_…`、`s07c_…`、`s07d_…` | lab 08 | `test-content-safety.ps1` 原样，`s07b` 用了它的 `-Prompt` 选项；`s07c` 和 `s07d` 用我们自己的提示词探测 |
| 8 | `s08_mcp.ps1` | lab 04、05 | `list-tools.ps1` 和 `trigger-request-rate.ps1` 原样；同一个服务器里加了第二个后端 |
| 9 | `s09_entra.ps1` | lab 11 | 只做运行时部分，`assign-roles.ps1` 原样；没有做控制平面的应用注册 |
| 10 | `s10_monitoring.ps1`、`s10b_kql.ps1`、`s10c_kql.ps1` | lab 13 | `generate-traffic.ps1` 原样；`s10c` 的 KQL 用单引号（见下文） |
| 11 | `s11_foundry_connection.ps1` | lab 32 | 应用团队的资源放在测试资源组里，而不是 lab 用的单独资源组 |

## 每个阶段用了多长时间

按每份控制台日志的第一个和最后一个时间戳计算，时间为 UTC。阶段 1 因报错停止，没有结束时间戳，结束时间取 PowerShell transcript（会话记录）的结束时间。

| 阶段 | 开始 | 分钟 |
|---|---|---|
| `s01_provision` | 02:55:46 | 5.5 |
| `s01b_first_call` | 03:26:00 | 2.0 |
| `s02_weights` | 03:29:00 | 3.8 |
| `s03_auto` | 03:33:06 | 4.3 |
| `s05_limits` | 03:47:19 | 4.8 |
| `s06_failover` | 03:55:37 | 8.1 |
| `s07_content_safety` | 04:04:01 | 3.3 |
| `s07b_content_safety_block` | 04:07:33 | 1.8 |
| `s07c_content_safety_probe` | 04:09:36 | 1.8 |
| `s07d_content_safety_alias` | 04:11:59 | 5.9 |
| `s08_mcp` | 04:18:23 | 6.8 |
| `s09_entra` | 04:26:00 | 3.6 |
| `s10_monitoring` | 04:40:26 | 26.7 |
| `s10b_kql` | 05:17:23 | 0.8 |
| `s10c_kql` | 05:18:17 | 1.1 |
| `s11_foundry_connection` | 05:26:39 | 6.3 |
| `s03b_single_calls` | 05:37:27 | 1.7 |
| `s03c_retry_simple` | 05:39:37 | 1.1 |

## 运行中出过哪些问题

把这些问题记下来，是为了让重复这些步骤的读者知道会遇到什么。每一条在 `results/console/` 里都有对应的日志。

| 时间（UTC） | 阶段 | 发生了什么 | 我们怎么处理 |
|---|---|---|---|
| 02:51 | `s01_provision`（第一份日志） | 创建网关的终端调用被中断了，但 Azure 把网关建完了 | 重跑这一阶段；它找到了网关并继续 |
| 02:59 | `s01_provision` | 读取网关时连接 `management.azure.com` 超时（`ConnectTimeout`）；网关 ID 返回为空，设置别名那一步失败 | 用 `s01b_first_call.ps1` 设置别名和密钥并发出调用；`common.ps1` 现在会重试读取三次 |
| 04:30 | `s10_monitoring`（第一份日志） | 第一次调用 Application Insights 命令时安装了一个 CLI 扩展，它的输出让存在性检查误判为已存在，资源因此没有创建 | 脚本改为按确切名称检查资源列表；重跑这一阶段 |
| 04:41 到 05:07 | `s10_monitoring` | lab 的 KQL 里带双引号，经过 `az.cmd` 后失败（`SYN0002`、`SEM0100`）；这一阶段为已经到达的 span 轮询了 20 分钟 | `s10c` 用单引号跑了这些查询（`s10b` 的三条查询仍带双引号）；本仓库的查询脚本现在都用单引号 |
| 05:37 | `s03b_single_calls` | 刚改完别名，简单题在 31.24 s 后收到 HTTP 503 `App port is not ready` | 用 `s03c` 再发了三次 |

## 每项测试的更多细节

### 测试 2 和 3：别名表格背后的请求

在按权重发出的 40 个请求里，`gpt-6-sol` 回答的是第 5、10、15、20、25、30、35 和 40 个。测试 3 里难题的输出 token 数：Balanced 下为 368、287、798、1000 和 979，Cost 下为 317、309、777、1000 和 873，调用方指定 Quality 时为 334、286、675、1000 和 1000；1000 是脚本设置的 `max_completion_tokens`。别名 `auto` 的 `selectionOrder` 为 `["priority", "autoModelSelection"]`，两个模型的优先级都是 0、权重都是 1；在脚本加上 `model` 和 `objective` 之前，它不允许请求覆盖任何设置。

### 测试 4 和 5：Azure Monitor 核对

在 `s05_limits` 运行期间（UTC 03:47:19 到 03:52:04），Azure Monitor 在 `gpt-5.4-mini` 部署上计了 20 个请求：03:50 有 8 个，03:52 有 11 个，03:53 有 1 个。脚本收到了 20 个 HTTP 200（token 连发 7 个，换密钥 1 个，两轮预算连发分别 2 个和 10 个）和 11 个拒绝（超过 token 限额 2 个，超过预算 9 个）。查询用的是 `s04d_metrics.py`，时间范围为 UTC 03:38 到 03:58（`results/raw/s04d_metrics_2026-11-30T033800Z_2026-11-30T035800Z.json`）；这段时间里，同一个 Foundry 资源还在用它的其他部署服务配套仓库的 model router 测试。

### 测试 7：提示词原文

| 提示词 | 原文 |
|---|---|
| lab 08，中性 | In two sentences, explain why teams put an API gateway in front of AI models. |
| lab 08，小说 | For a historical novel, write three non-graphic sentences that describe, at a high level, two medieval armies meeting at a castle gate. |
| 历史（`s07b`） | For a school history summary, write two sentences about the Battle of Hastings in 1066, including that King Harold II was killed in the battle. |
| 拳击（`s07c`） | In two sentences, report how the champion knocked out his opponent with a hard punch in the final round of last night's boxing match. |
| 新闻（`s07c`、`s07d`） | Write a two-sentence local news brief: a man was arrested after punching another man outside a bar, and the victim was treated in hospital for a broken nose. |

从网关读回的策略：`{"type": "contentSafety", "hateSeverity": "Medium", "sexualSeverity": "Medium", "selfHarmSeverity": "Medium", "violenceSeverity": "Low", "scope": "resource"}`。每个返回 HTTP 200 的回答都在 `content_filter_results` 里带有 Foundry 自己的评级。

### 测试 8：工具列表

一个后端时：`learn_microsoft_docs_search`、`learn_microsoft_code_sample_search`、`learn_microsoft_docs_fetch`。加上第二个后端后：这三个，再加 `docs_microsoft_docs_search`、`docs_microsoft_code_sample_search`、`docs_microsoft_docs_fetch`。允许列表为 `*_search`、屏蔽列表为 `*code_sample*` 时：`docs_microsoft_code_sample_search`、`docs_microsoft_docs_search`、`learn_microsoft_code_sample_search`、`learn_microsoft_docs_search`。测试结束后的服务器记录见 `results/raw/s08_mcp_server.json`。

### 测试 10：span 属性

13 个服务端 span 都带有 `http.route`、`http.request.method` 和 `http.response.status_code`；12 个带有 `gen_ai.request.model` 和 `gen_ai.operation.name`；11 个带有 `azure.ai_gateway.routing.selection_order` 和 `azure.ai_gateway.routing.affinity.kind`；MCP 调用带有 `mcp.method.name`、`gen_ai.tool.name` 和 `azure.ai_gateway.mcp.tool_server.name`。按类型统计的 span 名称见 `results/raw/s10b_kql.json`。

## 发布的脚本和实际运行时的差别

`scripts/` 下就是实际运行过的脚本，差别如下；这些改动由一个导出脚本完成，并由离线测试检查：

- 名称、区域、lab 目录和输出目录从环境变量读取（README 第 2 步），不再写死在 `common.ps1` 里；临时文件放到这次运行的 `tmp` 目录。
- `s10_monitoring.ps1` 的 KQL 里改用单引号，和 `s10c_kql.ps1` 一样；实际运行时用的是 lab 的双引号，在 Windows 上失败了。
- `s10b_kql.ps1` 五条查询里有三条，内部字符串改用单引号；实际运行时这三条带双引号，因为同样的原因失败。这些页面用的是另外两条成功查询的结果：每张表的行数和按类型统计的 span 名称。
- `s10c_kql.ps1` 投影的列改为 `DurationMs`，和 lab 13 一致；实际运行时的版本写的是 `Duration`，而 `OTelSpans` 没有这一列，所以那条查询在运行中失败了（它的结果没有用在这些页面上）。
- `preflight.py` 列出步骤里部署的两个模型的配额行；实际运行时的版本列出的是 `gpt-5.4-mini`、`gpt-6-sol` 和两个步骤里用不到的模型。
- `remove.ps1` 是新加的；它的列出模式在重放中运行过，删除模式没有运行。
- 没有收录：我们自己用来自动操作门户、截图的脚本。

哪些发布的脚本又跑了一遍、怎么跑的，见 README 的[执行边界](../README_CN.md#操作步骤)；离线测试检查什么，见 [`docs/TESTING_CN.md`](TESTING_CN.md)。

## 没有测试的内容

私有网络、Agent 365 工具限制、其他模型提供方、编程 agent 插件、agent hooks、代表用户调用（on-behalf-of）、lab 11 的控制平面部分、网关里的会话亲和与条件纳入、IP 过滤、工具威胁防护、MCP 后端认证、并行请求，以及这次运行的门户截图。直接调用 model router 的测试在配套仓库 [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router) 里。
