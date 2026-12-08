# Foundry Copilot harness 经 A2A 调用 LangGraph agent：部署、连接、验证

[![harness](https://img.shields.io/badge/Foundry-Microsoft%20Copilot%20harness%EF%BC%88%E9%A2%84%E8%A7%88%EF%BC%89%20%C2%B7%20gpt--5.5-0078D4)](#目的)
[![A2A](https://img.shields.io/badge/A2A-1.0%20JSON--RPC%20%C2%B7%20Bearer%20key-0078D4)](#一次调用怎么走)
[![agent](https://img.shields.io/badge/agent-LangGraph%201.2%20%E8%B7%91%E5%9C%A8%20Azure%20Container%20Apps-0078D4)](#目的)
[![部署](https://img.shields.io/badge/%E9%83%A8%E7%BD%B2-Bicep%20%2B%20%E4%B8%80%E4%B8%AA%E8%84%9A%E6%9C%AC-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest%20%C2%B7%2014%20%E9%A1%B9%20pytest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

很多团队手里已经有用 LangGraph 等开源框架写好的 agent。Microsoft Foundry 的 prompt agent 现在可以跑在 Microsoft Copilot harness 上（公开预览，Ignite 2026 上做了介绍）：agent 的循环由微软来跑，agent 在微软托管的沙箱里有 shell、文件和 skill 可用。想让主 agent 用上这个 harness 的团队，会先问五个问题：

1. Copilot harness agent 能不能不把外部 LangGraph agent 搬进 Foundry 就直接调用它？A2A 连接怎么挂上去、怎么保护？
2. 一轮对话既要查汇率又要写工作区文件时，harness 会不会向 FX Desk 要汇率，再把写文件和打印交给自己的内置工具？
3. 整轮对话里，A2A 调用占多少时间，和 harness 自己的模型调用以及 FX Desk 的图运行相比如何？
4. harness 经 A2A 发给外部 agent 的到底是什么话？
5. 怎么从两边核对，确认 harness 真的调用了 FX Desk，并且用上了它返回的结果？

能，走 Agent2Agent（A2A）协议。LangGraph agent 的代码不动，外面加一个 A2A 1.0 端点；Foundry 项目里建一个 RemoteA2A 连接，保存这个端点的地址和 key；harness agent 加上 A2A 工具。本仓库里的 LangGraph agent 叫 **FX Desk**，是一个按欧洲央行每日参考汇率换算金额的小 agent。问到一笔欧元预算时，harness agent 先向 FX Desk 要汇率，再用自己的工具写出 CSV 文件并打印出来。[实现效果](#实现效果) 是 Foundry 门户里这样的一轮对话；[操作步骤](#操作步骤) 在你的订阅里部署并验证整套环境，每一步一个脚本。

<img src="images/official_techcommunity_a2a_architecture2.png" width="900" alt="Microsoft Foundry Blog 的示意图 Architecture 2：Microsoft Foundry 里的调用方 agent 使用 A2A Tool，经 RemoteA2A 项目连接到达一个 A2A 端点；目标可以是另一个 Foundry agent（Option A），也可以是外部 agent（Option B）。">

图里画的是 Foundry agent 通过 A2A Tool 调用另一个 agent 的方式，顺着蓝色的请求箭头从左往右看。用户向 Foundry 里的调用方 agent 提问，调用方 agent 调用 A2A Tool；A2A Tool 调用远程的 A2A 端点，端点再把请求转给目标 agent：另一个 Foundry agent（Option A），或者外部 agent（Option B），各自带着自己的工具、数据源和模型部署。绿色箭头把回答沿原路送回。顶部的 RemoteA2A 项目连接保存端点地址和认证方式；虚线表示它是 A2A Tool 读取的配置，不是调用经过的一步。这是微软的图，出自 Microsoft Foundry Blog 文章 [A2A Endpoints and A2A Tool in Microsoft Foundry agents](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/a2a-endpoints-and-a2a-tool-in-microsoft-foundry-agents/4557115)。

微软对这种做法的画法：Microsoft Foundry Blog 文章 [A2A Endpoints and A2A Tool in Microsoft Foundry agents](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/a2a-endpoints-and-a2a-tool-in-microsoft-foundry-agents/4557115) 中的 Architecture 2「Foundry agent calls another agent using the A2A Tool」，整图原样展示。本仓库做的是 Option B，即跑在 Foundry 之外的 agent：

| 微软图中的方框 | 本仓库中对应的部分 | 配置 |
|---|---|---|
| Foundry calling agent | 跑在 Microsoft Copilot harness 上的 prompt agent `fx-harness` | 模型 `gpt-5.5`，Global Standard；指令写在 [`tools/harness.py`](tools/harness.py) |
| A2A Tool | agent 定义里的 A2A 工具 | A2A 1.0 版，项目连接 `fxdesk-a2a` |
| RemoteA2A project connection | Foundry 项目的连接 `fxdesk-a2a` | 目标：容器应用的 HTTPS 地址；用 key 认证，请求头 `Authorization: Bearer <key>` |
| A2A endpoint | 容器应用 `harnessa2a-fxdesk` 里的 [`agent/server.py`](agent/server.py) | a2a-sdk 1.3.1，JSON-RPC，A2A 1.0；agent card 公开，其余路径都要 key |
| Target agent，Option B：外部 agent | [`agent/graph.py`](agent/graph.py)，LangGraph 写的 FX Desk | langgraph 1.2.24，一个带两个工具的 `StateGraph`；模型 `gpt-4.1-mini`，用容器应用的托管标识访问 |

服务端照着微软 Ignite 2026 动手实验 [LAB667](https://github.com/microsoft/ignite26-LAB667/tree/56c0a42cabdb53b16c52947ea515cc48ff4dfaf9) 里 Agent42 样例的写法：用 a2a-sdk 的路由工厂函数，agent card 公开，其余路径要 Bearer key，部署在 Azure Container Apps。FX Desk 把 Agent42 里 Microsoft Agent Framework 的代码换成了 LangGraph 图。连接是 Learn [Connect to an A2A agent endpoint](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/agent-to-agent) 里基于 key 的那一种，在 `infra/main.bicep` 里声明。

| 交付物 | 位置 | 用途 |
|---|---|---|
| 部署自动化 | `infra/`：`main.bicep`、`up.ps1`、`verify.ps1`、`down.ps1` | 创建全部 Azure 资源，构建并运行 FX Desk，创建带 A2A 工具的 harness agent；从你的电脑验证整条调用链；全部删除 |
| 带 A2A 端点的 LangGraph agent | `agent/`：`graph.py`、`server.py`、`Dockerfile` | FX Desk 本身；把 `graph.py` 换成你自己的图，就能把你的 agent 接到同一个端点后面（[第 6 步](#6-可选把你自己的-langgraph-agent-接到这个端点后面)） |
| harness agent 工具 | `tools/harness.py` | 创建 harness agent，经 agent endpoint 向它提问，再拿 A2A 调用和容器日志核对它的回答 |
| 测试 | `tests/` | 离线检查 A2A 服务端和回答核对逻辑；每个测试查什么见 [docs/TESTING_CN.md](docs/TESTING_CN.md) |

开始之前要知道四点：

- 本仓库的部署与截图记录于 2026-11-30，区域为 Sweden Central（Azure CLI 2.93.0、PowerShell 7.7.0、Python 3.13、a2a-sdk 1.3.1、langgraph 1.2.24）：截至该日，Microsoft Copilot harness 和 `RemoteA2A` 连接 API（`2025-04-01-preview`）均处于预览阶段。容器应用保持 1 个副本运行并计费，模型 token 与 harness 沙箱按用量计费。
- FX Desk 是演示用的 agent。它的汇率来自公开的 Frankfurter API，这个 API 每个工作日转发一次欧洲央行参考汇率；不要拿来做交易或记账。
- A2A 端点只靠一个固定的 key 保护，key 存在 Foundry 连接和容器应用的 secret 里。没有按用户区分的身份：拿到 key 的人都能调用 FX Desk。
- 这不是性能测试。实现效果里的时间都是单轮对话的数字，用来看一轮的时间花在哪里，不代表负载下的表现。

| 职责 | Microsoft Foundry | 本仓库 | 你 |
|---|---|---|---|
| harness agent | 运行 harness 循环、沙箱、内置工具和 gpt-5.5；调用 A2A 工具 | agent 的定义（`tools/harness.py`） | gpt-5.5 的配额；token 按用量计费 |
| A2A 调用 | 取 agent card，带上连接里的 key 发消息 | 连接（`infra/main.bicep`）和 key（`infra/up.ps1`） | 保管好 key |
| LangGraph agent | — | 代码、镜像、容器应用及其托管标识 | agent 做什么、返回什么；容器应用运行期间一直计费 |

### 一次调用怎么走

1. 你向 harness agent 提问：在 Foundry 门户的 Playground 里，或者经 agent endpoint 带着一个 conversation 提问，Learn 要求 harness agent 必须这样调用（`tools/harness.py ask` 就是这样做的）。
2. harness 里的 gpt-5.5 决定使用 A2A 工具，并给 FX Desk 写一段消息。它不会把你的问题原样转过去（见[结果 4](#结果-4harness-会自己改写发给-fx-desk-的话)）。
3. Foundry 先从 `/.well-known/agent-card.json` 取 FX Desk 的 agent card（不需要 key），再把消息作为 JSON-RPC 的 `SendMessage` 请求发出，请求头带 `A2A-Version: 1.0`，并在 `Authorization: Bearer <key>` 里带上连接保存的 key。
4. `agent/server.py` 校验 key（没有 key 返回 HTTP 401），把 A2A 的 `contextId` 当作 LangGraph 的 `thread_id` 运行一次图，并往容器日志写一条 `a2a_call` 记录。
5. 图用容器应用的托管标识调用 gpt-4.1-mini。模型调用工具 `get_reference_rates` 或 `convert_amount`，工具从 Frankfurter API 读取欧洲央行参考汇率。
6. FX Desk 的回答作为 A2A 消息返回。harness 把它当作 A2A 工具的输出，接着用自己的工具干活：`apply_patch` 写出 `mdf_fx.csv`，shell 把它打印出来，最后由模型写回答。

整套环境里只有这一个 key 是密钥。`up.ps1` 生成它，存进容器应用的 secret、连接的凭据和你本机的状态目录；所有模型调用，无论来自 FX Desk 还是 `tools/harness.py`，都用 Microsoft Entra ID 登录。

### 本页用到的术语

| 术语 | 在本页的含义 |
|---|---|
| A2A（Agent2Agent） | 一个 agent 调用另一个 agent 的开放协议：agent card 描述 agent，消息走 JSON-RPC。本仓库用 1.0 版 |
| agent card | 位于 `/.well-known/agent-card.json` 的 JSON 文档：agent 的名称、说明、skill、地址和协议版本 |
| Microsoft Copilot harness | Foundry prompt agent 可选的运行时，公开预览：agent 循环由微软运行，每个 conversation 有一个沙箱和五个内置工具：读文件、写文件、shell、抓取网页、subagent（[Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness)） |
| A2A 工具 | Foundry agent 的一种工具，经项目连接调用一个 A2A 端点 |
| RemoteA2A 连接 | Foundry 项目里类别为 `RemoteA2A` 的连接：端点地址，以及如何向它认证 |
| LangGraph | 用图来搭 agent 的开源库；FX Desk 是一个有模型节点和工具节点的 `StateGraph` |
| `contextId`、`thread_id` | 前者是 A2A 里一段对话的标识，后者是 LangGraph 保存一段对话状态用的键。FX Desk 直接拿前者当后者用 |
| 托管标识 | Azure 分配给容器应用的身份；它向 Microsoft Entra 换取访问 gpt-4.1-mini 的令牌，所以 FX Desk 不保存任何模型 key |
| Bicep | Azure 声明资源的语言；`infra/main.bicep` 列出了全部资源 |

## 实现效果

[第 2、3 步](#操作步骤)跑完后，你的 Foundry 项目里的 harness agent 就有了 A2A 工具，它的回答带着 FX Desk 给的汇率，它的 trace 里 A2A 调用是其中一步。下面的图都是 Microsoft Foundry 门户的截图，来自 `fx-harness` 在 Playground 里的一轮对话。问题是用中文问的，`verify.ps1` 默认问的是同一个问题的英文版：

> 我们给 Northwind 的市场发展基金（MDF）是 1,200,000 欧元。请通过 FX Desk 查最新的欧洲央行参考汇率，把这笔钱换算成美元和人民币；然后在工作区写一个 mdf_fx.csv，列为 currency,rate,amount,rate_date，再用 shell 打印这个文件的内容；最后告诉我汇率日期和来源。

五个结果：

1. [harness agent 的工具列表里有 A2A 连接](#结果-1harness-agent-的工具列表里有-a2a-连接)：版本 1，带 1 个 A2A 工具（`fxdesk-a2a`，A2A 1.0）。
2. [答案用的是 FX Desk 的汇率，写文件和打印用的是 harness 自己的工具](#结果-2答案用的是-fx-desk-的汇率写文件和打印用的是-harness-自己的工具)：USD 汇率 1.0957、金额 1,314,840.00，CNY 汇率 7.2912、金额 8,749,440.00，汇率日期 2026-11-27。
3. [A2A 调用只是这一轮里的一步](#结果-3a2a-调用只是这一轮里的一步)：整轮 17.84 s，A2A 占 2.47 s，其中 FX Desk 自己用了 2,214 ms。
4. [harness 会自己改写发给 FX Desk 的话](#结果-4harness-会自己改写发给-fx-desk-的话)，而不是把问题原样转过去（只发 1 次查汇率的 `SendMessage`，写文件和 shell 留给自己）。
5. [两边记下的是同一次调用](#结果-5两边记下的是同一次调用)：Foundry 的 trace 和 FX Desk 的日志里是同一个 `contextId`（门户那轮 2,214 ms，`verify.ps1` 那轮 2,762 ms）。

数据来源：门户截图和 trace 数值来自 2026-11-30 在 Sweden Central 的 Microsoft Foundry 门户对 `fx-harness` 做的一轮 Playground 对话（截图时间 15:23 至 15:50 UTC+8）；JSON 里的 `mcp_call` 项、token 用量（输入 60,355、缓存 54,272、输出 675）和检查输出，来自 2026-11-30 19:18 UTC+8 对 `infra/up.ps1` 新部署执行的一次 `infra/verify.ps1` 运行。页面引用的每个数值及出处记录在 [`results/showcase_run.json`](results/showcase_run.json)，图片出处与裁剪框见 [`images/SOURCES.json`](images/SOURCES.json)，代码归属与许可见 [`NOTICE.md`](NOTICE.md)，脚本与离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：harness agent 的工具列表里有 A2A 连接

<img src="images/ui_harness_agent_tools.png" width="640" alt="Foundry 门户，agent fx-harness 版本 1 的 Tools 区。两行用红框标出：harness 的内置工具，以及类型为 Agent2agent (A2A) 的 fxdesk-a2a。">

Foundry 门户，**Build > Agents > fx-harness**，版本 1 的 **Tools** 区。上面的红框是 harness 的内置工具，默认打开；下面的红框是 A2A 工具，显示的是它的连接名 `fxdesk-a2a` 和类型 **Agent2agent (A2A)**。harness 这一侧不需要再配置别的东西。`up.ps1` 第 7 步用 [`tools/harness.py`](tools/harness.py) 的 `create` 创建这个 agent：

```python
conn = project.connections.get(a.connection)
tool = A2ATool(a2a_version=A2AProtocolVersion.V1_0, project_connection_id=conn.id)
definition = PromptAgentDefinition(model=a.model, instructions=INSTRUCTIONS, tools=[tool], harness=MicrosoftCopilotHarness())
agent = project.agents.create_version(agent_name=a.agent, definition=definition)
```

### 结果 2：答案用的是 FX Desk 的汇率，写文件和打印用的是 harness 自己的工具

<img src="images/ui_playground_answer.png" width="900" alt="Foundry 门户，fx-harness 的 Playground。中文回答说已创建并打印 /home/session/workspace/outputs/mdf_fx.csv，给出 CSV：表头 currency,rate,amount,rate_date，两行 USD,1.0957,1314840.00,2026-11-27 和 CNY,7.2912,8749440.00,2026-11-27，汇率日期 2026-11-27，来源 European Central Bank。回答下方用红框标出：gpt-5.5、14s、48240t、managed_tools、apply_patch、shell_call。">

Playground 里的回答：先说已创建并打印 `/home/session/workspace/outputs/mdf_fx.csv`，然后是文件内容、汇率日期和来源（欧洲央行）。回答下方红框里，门户列出了模型（gpt-5.5）、14s、48240t，以及这一轮用到的步骤：`managed_tools`、`apply_patch` 和 `shell_call`。

回答里 `mdf_fx.csv` 的两行：

| 币种（`currency` 列） | 欧洲央行参考汇率，每欧元兑换数（`rate` 列） | 1,200,000 欧元换算金额（`amount` 列） | 汇率日期（`rate_date` 列） |
|---|---|---|---|
| USD | 1.0957 | 1,314,840.00 | 2026-11-27 |
| CNY | 7.2912 | 8,749,440.00 | 2026-11-27 |

看点：

- **数字来自 FX Desk。** 同样的汇率、金额和日期也出现在 FX Desk 的 A2A 回答和它的日志里（见[结果 5](#结果-5两边记下的是同一次调用)）；1,200,000 × 1.0957 = 1,314,840.00，1,200,000 × 7.2912 = 8,749,440.00。`verify.ps1` 对它发出的每一轮都检查：打印出的文件里每个汇率、金额和日期，都必须能在 FX Desk 的回答里找到。
- **`managed_tools` 就是 A2A 调用。** 门户用这个标签显示 A2A 工具，agent endpoint 返回的这次调用的 `server_label` 也是它（见[结果 4](#结果-4harness-会自己改写发给-fx-desk-的话)）。`apply_patch` 和 `shell_call` 是 harness 内置的文件和 shell 工具，在这个 conversation 的沙箱里运行。

### 结果 3：A2A 调用只是这一轮里的一步

<img src="images/ui_trace_spans.png" width="900" alt="Foundry 门户，同一轮的 trace，Trajectories 视图：一列 span 及其耗时。红框标出 span execute_tool managed_tools-fxdesk-a2a___SendMessage，2.47 s；它上面是第一次 gpt-5.5 的 chat 调用，下面是夹在其余 chat 调用之间的 apply_patch 和 bash。">

点回答下方的 **Traces** 按钮打开这一轮的 trace。在 Trajectories 视图里，A2A 调用是 span `execute_tool managed_tools-fxdesk-a2a___SendMessage`（红框），排在第一次 gpt-5.5 调用之后。trace 共 16 个 span，其中 4 次模型调用、4 次工具调用：

| 这一轮的 span，按先后顺序 | 做什么 | 耗时 |
|---|---|---|
| `session.provisioning` | 这个 conversation 的沙箱 | 140 ms |
| chat gpt-5.5 | 第 1 次模型调用：决定去问 FX Desk | 5.46 s |
| `execute_tool managed_tools-fxdesk-a2a___SendMessage` | 调用 FX Desk 的 A2A 请求 | 2.47 s |
| chat gpt-5.5 | 第 2 次模型调用 | 3.17 s |
| `apply_patch` | 写出 `mdf_fx.csv` | 13 ms |
| chat gpt-5.5 | 第 3 次模型调用 | 1.93 s |
| `bash` | 打印文件 | 50 ms |
| chat gpt-5.5 | 第 4 次模型调用：写回答 | 2.62 s |
| `task_complete` | 结束这一轮 | 7 ms |
| 根 span | 整轮 | 17.84 s |

看点：

- **大部分时间花在模型上**：四次 gpt-5.5 调用合计 13.18 s，整轮 17.84 s。
- **A2A 这一跳本身不慢。** FX Desk 的日志记下这次调用里图运行了 2,214 ms，包括它自己调用 gpt-4.1-mini 和汇率 API 的时间。Foundry 记的 span 是 2.47 s，所以约 256 ms 花在网络、A2A 服务端和 Foundry 这一侧；trace 没有再往下细分。
- **两个时间标签量的不是同一个东西。** Playground 回答下方显示 14s，trace 根 span 是 17.84 s；门户没有说明 14s 包含哪些部分。回答下方的 token 标签 48240t，就是 trace 里的 48.2K token。
- **每轮的 token。** `verify.ps1` 用英文问同一个问题的一轮，输入 60,355 个 token，其中 54,272 个来自提示缓存，输出 675 个 token，数字取自响应的 `usage`（见[第 3 步](#3-检查)）。

### 结果 4：harness 会自己改写发给 FX Desk 的话

<img src="images/ui_trace_a2a_input.png" width="640" alt="Foundry 门户，在 trace 中展开 A2A span：顶部是名称 execute_tool managed_tools-fxdesk-a2a___SendMessage 和 2.47 s，用红框标出；下面是它的 Input，即 harness 发给 FX Desk 的中文消息，也用红框标出。">

展开 A2A 这个 span：顶部是名称和耗时，下面的 **Input** 是 harness 发给 FX Desk 的消息：「请使用最新的欧洲央行每日参考汇率，将 EUR 1,200,000 换算成 USD 和 CNY。请返回每个币种的汇率、换算金额、汇率日期和来源。」原问题还要求写文件、用 shell 打印；这部分 harness 留给了自己，只把汇率的问题发给 FX Desk。所以 A2A 工具后面的 agent 收到的是 harness 模型写的话，不一定是用户的原话。

agent endpoint 的返回里，同一次调用是响应 `output` 中的一项。下面取自 `verify.ps1` 发出的一轮（默认问题，英文），去掉了 ID：

```json
{
  "type": "mcp_call",
  "server_label": "managed_tools",
  "name": "fxdesk-a2a___SendMessage",
  "status": "completed",
  "arguments": "{\"message\":{\"parts\":[{\"kind\":\"text\",\"text\":\"Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates and convert the amount into USD and CNY. Please return the EUR/USD and EUR/CNY reference rates, converted USD and CNY amounts, the rate date, and the source.\"}]}}",
  "output": "[{\"text\":\"The latest ECB reference rates on 2026-11-27 are EUR/USD 1.0957 and EUR/CNY 7.2912.  \\nConverted amounts for EUR 1,200,000 are USD 1,314,840.00 and CNY 8,749,440.00.  \\nSource: European Central Bank reference rates.\",\"type\":\"text\"}]"
}
```

`tools/harness.py` 按名字 `<connection>___SendMessage` 找到这次调用，从 `arguments` 读出发出的消息，从 `output` 读出 FX Desk 的回答，再拿这个回答核对打印出的文件。

### 结果 5：两边记下的是同一次调用

trace 里 A2A span 的 **Output** 是 FX Desk 返回的 A2A 消息，`contextId` 为 `a32fb044-…`（本页的标识符都做了截短）。容器日志里有 `server.py` 为同一次调用写的记录，有删节：

```text
2026-11-30 07:30:40,430 INFO fxdesk a2a_call {"method": "POST", "path": "/", "user_agent": "", "a2a_version": "1.0",
  "traceparent": "00-<trace id>-<span id>-01", "context_id": "a32fb044-…",
  "query": "请使用最新的欧洲央行每日参考汇率，将 EUR 1,200,000 换算成 USD 和 CNY。请返回每个币种的汇率、换算金额、汇率日期和来源。",
  "tool_calls": [{"name": "get_reference_rates", "args": {"base": "EUR", "quotes": ["USD", "CNY"]}},
                 {"name": "convert_amount", "args": {"amount": 1200000, "base": "EUR", "quotes": ["USD", "CNY"]}}],
  "answer": "根据2026-11-27的欧洲央行每日参考汇率（来源：European Central Bank）：\nEUR兑USD汇率为1.0957，1200000 EUR可兑换1314840.00 USD；\nEUR兑CNY汇率为7.2912，1200000 EUR可兑换8749440.00 CNY。",
  "elapsed_ms": 2214}
```

看点：

- **`contextId` 把两边对上。** Foundry 的 trace 和 FX Desk 的日志里是同一个值，FX Desk 还把它当作 LangGraph 的 `thread_id`。
- **Foundry 发来的是什么。** 请求带 `A2A-Version: 1.0` 和 W3C `traceparent`，User-Agent 为空。同一轮里，Foundry 在发消息之前取了三次 agent card。
- **FX Desk 两个工具都用了**：先 `get_reference_rates`，再 `convert_amount`；它的回答按 harness 的要求给出了每种货币的汇率和金额、汇率日期和来源。
- `verify.ps1` 用脚本做同样的核对：在日志里找问题和回答都与 harness 响应中那次 A2A 调用一致的记录。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，第 1 步：`python -m unittest discover -s tests`，16 项测试 | 你的电脑，不访问 Azure；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 3 次，每次 0.36 到 0.40 s | 不产生 Azure 费用 |
| 部署，第 2 步：在新建的资源组里运行 `infra/up.ps1` | 你的电脑 → Azure，Sweden Central：一个 Foundry 资源（gpt-5.5 和 gpt-4.1-mini，Global Standard）、一个 Basic 容器镜像仓库、一个容器应用（0.5 vCPU，1 GiB） | 一次运行 13 分钟（操作步骤表格）：Azure 资源约 6 分钟（`up.ps1` 第 3 到 5 步），harness agent 和 `tools/` 的 Python 环境约 5 分钟（第 7 步） | 本仓库没有记录目录价；不用虚拟机。容器应用从 `up.ps1` 第 5 步起，只要副本在运行就计费 |
| 检查，第 3 步：`infra/verify.ps1` | 你的电脑 → 容器应用和 Foundry agent endpoint，Sweden Central | 1 分钟（操作步骤表格）。2026 年 11 月 30 日 19:18（UTC+8）那次运行：直接调用 FX Desk 6.9 s，harness 一轮 15.9 s，输入 60,355 个 token、输出 675 个 | 本仓库没有记录目录价；gpt-5.5 和 gpt-4.1-mini 的 token 按用量计费 |
| Playground 里的一轮 harness 对话，即结果 1 到 5 的那一轮，2026 年 11 月 30 日 | Foundry 门户，项目在 Sweden Central：harness agent 用 gpt-5.5，FX Desk 在容器应用里 | 整轮 17.84 s（48.2K token），其中 A2A 调用 2.47 s，FX Desk 的图 2,214 ms | 本仓库没有记录目录价；token 和 harness 沙箱按用量计费 |
| 删除，第 5 步：`infra/down.ps1` | 你的电脑 → Azure | 未记录：没有对真实部署运行过 `down.ps1` | 未记录 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日为本节实测的。部署的耗时和检查的 1 分钟取自[操作步骤](#操作步骤)表格，是在 Sweden Central 新建资源组里的一次运行；那次运行的回执留在状态目录里，不在仓库中。检查的 6.9 s、15.9 s 和 token 数取自 [`results/showcase_run.json`](results/showcase_run.json) 的 `verify_turn`；Playground 那一轮的耗时取自同一文件的 `portal_turn` 和 trace 截图 [`images/ui_trace_spans.png`](images/ui_trace_spans.png)。[docs/TESTING_CN.md](docs/TESTING_CN.md#没有测过的情况) 把对真实部署运行 `down.ps1` 列在没有测过的情况里。这里没有计算费用：整套环境不用虚拟机，Azure Retail Prices API 的 Linux 按需虚拟机目录价（2026 年 12 月 8 日读取）用不上；本仓库也没有记录 Azure Container Apps、Azure Container Registry、Log Analytics 和模型 token 的价格。表中不含存储、网络、空闲时间、容器应用运行时长和 token 的费用。

## 操作步骤

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码、运行离线测试、登录 Azure | `git clone ...`、`python -m unittest discover -s tests -v`、`az login` | — |
| 2 | 你的电脑 → Azure | 创建全部资源，构建并运行 FX Desk，创建 harness agent | `./infra/up.ps1 -ResourceGroup <名称> -Location <区域>` | 13 分钟 |
| 3 | 你的电脑 | 检查 A2A 端点，并跑一轮 harness | `./infra/verify.ps1 -ResourceGroup <名称>` | 1 分钟 |
| 4 | Foundry 门户或你的电脑 | 向 harness agent 问你自己的问题 | Playground，或 `tools/harness.py ask` | — |
| 5 | 你的电脑 | 全部删除 | `./infra/down.ps1 -ResourceGroup <名称>` | — |
| 6 | 你的电脑，可选 | 把你自己的 LangGraph agent 接到这个端点后面 | 修改 `agent/`，再跑一次 `up.ps1` | — |

耗时取自在 Sweden Central 新建资源组里的一次运行。第 2 步的 13 分钟里，Azure 资源约占 6 分钟（`up.ps1` 第 3 到 5 步），它的第 7 步约占 5 分钟，主要是经一个较慢的包镜像安装 `tools/` 的 Python 包；之后再跑会复用这个环境。

**前提条件。**

- 一个能创建资源组并分配角色的 Azure 订阅：Owner，或 Contributor 加 Role Based Access Control Administrator。模板会给容器应用的身份分配两个角色，并给你自己的账号分配 Foundry 资源上的 **Azure AI User** 角色。
- 一个同时提供 Microsoft Copilot harness 和两个模型 Global Standard 部署的区域，默认 Sweden Central。该区域的配额：gpt-5.5 每分钟 200K token，gpt-4.1-mini 每分钟 20K token（`-HarnessCapacity`、`-AgentCapacity`）。`up.ps1` 在创建任何资源之前，先检查两个模型是否提供，以及在订阅列出配额时剩余是否够用。
- Azure CLI（测试用 2.93.0；首次使用时自动安装 Bicep）、PowerShell 7.3 及以上（测试用 7.7.0），以及给 `tools/` 用的 Python 3.10 及以上（测试用 3.13）。不需要 Docker：镜像在 Azure Container Registry 里构建。在 Windows 11 上测试过；脚本没有用到 Windows 专有命令，但没有在 macOS 和 Linux 上测试。

### 1. 获取代码并登录

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Copilot-Harness-LangGraph-A2A
cd Agents/Foundry-Copilot-Harness-LangGraph-A2A
python -m unittest discover -s tests -v
az login
az account set --subscription <subscription name or id>
```

预期结果：离线测试不需要访问 Azure 或安装额外包，结尾是：

```text
Ran 16 tests in <n>s

OK
```

完整的 `pytest` 套件（包含 `tests/test_server.py` 里的 Starlette、a2a-sdk 和 LangGraph 接线测试）见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。登录后，`az account show -o table` 显示的是你要部署到的订阅。

### 2. 部署

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-a2a -Location swedencentral
```

示例输出（名称、时间和镜像标签以你的部署为准；省略了订阅那一行）：

```text
[19:05:11] 1/7 preflight: Azure CLI, sign-in, providers, models and quota, Python
   deploying account <you>@<tenant> (User)
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 1600K tokens/min free, 200K needed
   gpt-4.1-mini Global Standard in swedencentral: quota not listed for this subscription; the deployment will tell
[19:06:39] 2/7 resource group rg-harness-a2a
   created in swedencentral
[19:06:53] 3/7 Azure resources (infra/main.bicep, pass 1): identity, registry, Foundry project and models, roles, Container Apps environment
   Foundry resource harnessa2a-ai-<hash>, project harness-a2a; registry harnessa2aacr<hash>
[19:09:48] 4/7 image of the LangGraph agent (az acr build of agent/)
   building fxdesk:<tag> in harnessa2aacr<hash> (about a minute; log in ~/.foundry-harness-a2a/rg-harness-a2a/)
[19:11:20] 5/7 container app and RemoteA2A connection (infra/main.bicep, pass 2)
   container app harnessa2a-fxdesk at https://harnessa2a-fxdesk.<env>.swedencentral.azurecontainerapps.io; connection fxdesk-a2a
[19:12:43] 6/7 A2A endpoint: agent card without a key, HTTP 401 for a message without the key
   agent card: LangGraph FX Desk, A2A 1.0 JSONRPC
   message without the key: HTTP 401
[19:12:46] 7/7 harness agent fx-harness (Microsoft Copilot harness, gpt-5.5, A2A tool fxdesk-a2a)
   Python environment for tools/ (first run only: a few minutes)
   agent fx-harness version 1

The LangGraph agent is running and the harness agent can call it
  A2A endpoint   https://harnessa2a-fxdesk.<env>.swedencentral.azurecontainerapps.io
  Foundry        project harness-a2a in harnessa2a-ai-<hash>, agent fx-harness
  Check          ./infra/verify.ps1 -ResourceGroup rg-harness-a2a
  Remove         ./infra/down.ps1 -ResourceGroup rg-harness-a2a
  The container app bills while it runs (one replica); the models bill per token.
receipt: ~/.foundry-harness-a2a/rg-harness-a2a/up-20261130-190511.json (PASS)
```

创建的资源，都在同一个资源组里：

| 资源 | 名称 | 用途 |
|---|---|---|
| Foundry 资源（Azure AI Services），含一个项目和两个模型部署 | `harnessa2a-ai-<hash>`，项目 `harness-a2a`；`gpt-5.5`（版本 2026-04-24，Global Standard）、`gpt-4.1-mini`（2025-04-14，Global Standard） | harness agent 的模型和 FX Desk 的模型；只允许 Microsoft Entra 登录，本地 key 已禁用 |
| 项目的 RemoteA2A 连接 | `fxdesk-a2a` | A2A 工具的目标：容器应用的地址和 key |
| harness agent | `fx-harness`，每跑一次 `up.ps1` 新建一个版本 | 跑在 Microsoft Copilot harness 上、带 A2A 工具的 prompt agent |
| 用户分配的托管标识及其角色 | `harnessa2a-id`：镜像仓库上的 **AcrPull**，Foundry 资源上的 **Cognitive Services OpenAI User** | 让容器应用不用 key 就能拉取镜像、调用 gpt-4.1-mini |
| 你的角色 | Foundry 资源上的 **Azure AI User** | 让 `tools/harness.py` 能创建和调用 harness agent |
| 容器镜像仓库 | `harnessa2aacr<hash>`，Basic | 存放 FX Desk 的镜像，镜像在 Azure 里构建 |
| Container Apps 环境和 Log Analytics 工作区 | `harnessa2a-env`、`harnessa2a-logs-<hash>` | 运行容器应用并保存它的日志 |
| 容器应用 | `harnessa2a-fxdesk`：0.5 vCPU、1 GiB、一个副本，HTTPS 入口对互联网开放，转到 8080 端口 | FX Desk 及其 A2A 端点 |

`up.ps1` 把状态保存在仓库之外的 `~/.foundry-harness-a2a/<资源组>/`：`outputs.json`（地址和名称）、`a2a-key.txt`（A2A key）、`tools/` 用的 Python 环境、镜像构建日志，以及每次运行的回执。修改 `agent/` 后，用同一个资源组再跑一次即可部署；key 保持不变。某一步失败会停下并给出原因；排除后再跑同一条命令。

| 参数 | 默认值 | 用途 |
|---|---|---|
| `-Location` | `swedencentral` | 选择全部资源所在的区域 |
| `-HarnessModel`、`-HarnessModelVersion`、`-HarnessCapacity` | `gpt-5.5`、`2026-04-24`、`200` | 设置 harness agent 的模型及其容量，单位千 token/分钟 |
| `-AgentModel`、`-AgentModelVersion`、`-AgentCapacity` | `gpt-4.1-mini`、`2025-04-14`、`20` | 设置 FX Desk 的模型，必须支持工具调用。只测试过 gpt-4.1-mini，模型目录把这个版本标为 Legacy |
| `-AgentName` | `fx-harness` | harness agent 的名称 |
| `-NamePrefix` | `harnessa2a` | 资源名称的前缀 |
| `-Subscription` | 当前订阅 | 部署到另一个订阅 |
| `-Python` | `python`（macOS 和 Linux 上为 `python3`） | 指定用来给 `tools/` 建环境的 Python |

### 3. 检查

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-a2a
```

示例输出（时间、token 数和当天的汇率会不同；harness 这一轮的流式事件省略为 `...`）：

~~~text
A2A endpoint https://harnessa2a-fxdesk.<env>.swedencentral.azurecontainerapps.io
PASS  agent card without a key: HTTP 200, A2A 1.0 JSONRPC
PASS  message without the key rejected: HTTP 401
PASS  message with the key answered: HTTP 200 in 6.9 s: EUR 1,200,000 converts to USD 1,314,840.00 and CNY 8,749,440.00 at the latest ECB reference rate. The rate date is 2026-11-27. Source: European Central Bank reference rate.
Harness agent fx-harness in project harness-a2a
conversation conv_<id>
question: Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and the source.
[   3.44 s] response.created
   ...
[   8.33 s] response.output_item.added  mcp_call fxdesk-a2a___SendMessage in_progress
   ...
[   8.33 s] response.output_item.done  mcp_call fxdesk-a2a___SendMessage completed
   ...
[  10.71 s] response.output_item.done  shell_call_output  completed
   ...
[  12.31 s] response.output_item.done  function_call apply_patch completed
   ...
[  13.58 s] response.output_item.done  shell_call_output  completed
   ...
[  15.90 s] response.completed
answer:
Created `/home/session/workspace/outputs/mdf_fx.csv` and printed it with the shell.

Rate date: **2026-11-27**
Source: **European Central Bank reference rates**

```csv
currency,rate,amount,rate_date
USD,1.0957,1314840.00,2026-11-27
CNY,7.2912,8749440.00,2026-11-27
```
{"status": "completed", "total_s": 15.9, "a2aCalls": 1, "usage": {"input_tokens": 60355, "input_tokens_details": {"cache_write_tokens": null, "cached_tokens": 54272, "cache_write_tokens_details": null}, "output_tokens": 675, "output_tokens_details": {"reasoning_tokens": 239}, "total_tokens": 61030}, "out": "~/.foundry-harness-a2a/rg-harness-a2a/harness-20261130-191804.json"}
PASS  harness agent answered through the Foundry agent endpoint: status completed in 15.9 s, 1 A2A call(s), 60355 input and 675 output tokens
PASS  harness response completed: status 'completed'
PASS  harness called FX Desk through the A2A tool: 1 of 1 call(s) completed: fxdesk-a2a___SendMessage
PASS  FX Desk answered with a rate date: dates in the A2A answer: ['2026-11-27']
PASS  file printed with USD and CNY rows: rows: ['CNY', 'USD']
PASS  every rate, amount and date in the file comes from the A2A answer: all found
PASS  the container logged the same A2A call: 2 a2a_call record(s) in the log, 1 with the same question and answer; context id <context id>, 2762 ms in LangGraph
receipt: ~/.foundry-harness-a2a/rg-harness-a2a/verify-20261130-191804.json (PASS)
~~~

前三项检查发往容器应用的公网地址：不带 key 取 agent card，不带 key 发一条消息，再带 key 直接给 FX Desk 发一条消息。然后 `tools/harness.py ask` 经 Foundry agent endpoint 发出默认问题，`tools/harness.py check` 核对保存下来的响应：A2A 调用已完成，FX Desk 的回答里有汇率日期，打印出的文件有 USD 和 CNY 两行，文件里每个汇率、金额和日期都能在 FX Desk 的回答里找到，FX Desk 的日志里有问题和回答都相同的记录。流式输出里 A2A 调用这一项到达时已经是完成状态，所以从事件时间看不出调用用了多久，门户里的 trace 能看到（见[结果 3](#结果-3a2a-调用只是这一轮里的一步)）。回执 `verify-<时间>.json` 和其他状态文件放在一起，旁边是保存的响应和容器日志；全部检查通过时退出码为 0。每跑一次会发出一轮 harness 对话和一次直接调用 FX Desk，token 计费。

### 4. 使用

1. 在 [Foundry 门户](https://ai.azure.com)打开项目 `harness-a2a`，进入 **Build > Agents > fx-harness > Playground**，问一个需要汇率的问题。回答下方的 **Traces** 按钮打开它的 trace，和[结果 3](#结果-3a2a-调用只是这一轮里的一步)一样。
2. 也可以用脚本经 agent endpoint 提问（问题也可以直接用中文写）：

   ```powershell
   $o = Get-Content ~/.foundry-harness-a2a/rg-harness-a2a/outputs.json | ConvertFrom-Json
   & $o.python tools/harness.py ask --endpoint $o.projectEndpoint --agent $o.agentName --out answer.json `
     --question "What is GBP 75,000 in EUR and JPY at the latest ECB reference rate?"
   ```

3. 每次调用在 FX Desk 一侧的情况都在它的日志里：`az containerapp logs show -n harnessa2a-fxdesk -g rg-harness-a2a --type console --tail 50`，每次 A2A 调用对应一条 `a2a_call` 记录。

容器应用始终保持一个副本运行，运行期间一直计费。模型 token 和 harness 的沙箱由 Microsoft Foundry 按用量计费。

### 5. 删除

```powershell
./infra/down.ps1 -ResourceGroup rg-harness-a2a
```

脚本要求你输入资源组名称确认（`-Yes` 跳过），删除资源组，清除软删除状态的 Foundry 资源，让它的名称和模型配额释放出来，确认没有残留，并从状态目录删除 key 文件；回执保留。harness agent 和连接都在 Foundry 项目里，随项目一起删除。

### 6. 可选：把你自己的 LangGraph agent 接到这个端点后面

1. 把 [`agent/graph.py`](agent/graph.py) 里的 `build_graph()` 换成你的图。`server.py` 以 `{"messages": [HumanMessage(...)]}` 调用它，A2A 的 `contextId` 作为 `thread_id`，把最后一条 `AIMessage` 的内容作为回答返回；编译图时带上 checkpointer，同一个 `contextId` 才能保持同一段对话。
2. 在 [`agent/server.py`](agent/server.py) 的 `build_agent_card()` 里描述你的 agent：名称、说明、skill 和示例。
3. 依赖包加到 `agent/requirements.txt`，配置项加到 `infra/main.bicep` 里容器的 `env` 列表。
4. 告诉 harness 何时调用它：`tools/harness.py` 里的 `INSTRUCTIONS`。`verify.ps1` 问的是 FX Desk 的问题；把同一文件里的 `QUESTION` 和 `check_response()` 改成适合你的 agent 的版本。
5. 用同一个资源组再跑一次 `./infra/up.ps1`。它按 `agent/` 的文件生成新标签构建镜像，更新容器应用，并创建 harness agent 的新版本。

### 某一步停下来时

每个脚本停下来时都会打印一行原因，并把回执写进 `~/.foundry-harness-a2a/<资源组>/`。`infra/up.ps1`、`infra/verify.ps1`、`infra/down.ps1` 和 `tools/harness.py` 常见的报错：

| 你看到 | 怎么办 |
|---|---|
| `Azure CLI not found` | 安装 Azure CLI，重新打开终端后再跑同一条命令 |
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` | 先运行 `az login` 和 `az account set --subscription <subscription name or id>`，再重跑 `up.ps1` |
| `Model <name> version <version> is not offered as Global Standard in <location>` | 换一个同时提供两个模型和 Microsoft Copilot harness 的 `-Location`，或用 `-HarnessModel`/`-HarnessModelVersion`、`-AgentModel`/`-AgentModelVersion` 指定该区域提供的版本 |
| `No free <name> Global Standard quota for <n>K tokens/min in <location>` | 调低 `-HarnessCapacity` 或 `-AgentCapacity`，换一个 `-Location`，或在订阅里申请配额 |
| `Python not found as 'python'` 或 `Python <ver> found; tools/ needs 3.10 or later` | 安装 Python 3.10 及以上版本，或用 `-Python <path>` 指定路径 |
| `/.well-known/agent-card.json did not answer within 5 minutes` | 用 `az containerapp logs show -n harnessa2a-fxdesk -g <resource group> --type console --tail 50` 查容器启动日志；修复后用同一个 `-ResourceGroup` 重跑 `up.ps1` |
| `tools/harness.py create still got 403 after 5 minutes` | 第 3 步分配的 **Azure AI User** 角色还没同步到 Foundry 数据面，或当前账号没有角色分配权限；等几分钟后用同一个 `-ResourceGroup` 重跑 `up.ps1`，或确认自己在 Foundry 资源上有 **Azure AI User** 角色 |
| `outputs.json not found: run ./infra/up.ps1 -ResourceGroup <name> first.` | 先用同一个 `-ResourceGroup`（若改过 `-StateDir` 传相同路径）跑完 `./infra/up.ps1`，再跑 `verify.ps1` |
| `FAIL  the container logged the same A2A call` 或 `az containerapp logs show failed` | 确认 Azure CLI 已登录，等 30 秒让容器控制台日志刷新后再跑一次 `./infra/verify.ps1`，或直接用 `az containerapp logs show` 查 `a2a_call` 记录 |
| `Not confirmed; nothing was deleted.` 或 `still present: group=..., soft-deleted Foundry resources=...` | 按提示完整输入资源组名（或加 `-Yes`）；若仍有软删除状态的 Foundry 资源残留，等几分钟后重跑 `./infra/down.ps1 -ResourceGroup <name>` |
