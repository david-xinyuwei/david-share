# Microsoft Copilot SDK harness 和 LangGraph agent 同在一个 Azure Container Apps sandbox：部署、锁出口、检查

[![harness](https://img.shields.io/badge/harness-Microsoft%20Copilot%20SDK%202.0.1%20%C2%B7%20gpt--5.5-0078D4)](#目的)
[![agent](https://img.shields.io/badge/agent-LangGraph%201.2%20%C2%B7%20%E8%BF%9B%E7%A8%8B%E5%86%85%E5%B7%A5%E5%85%B7-0078D4)](#一轮对话怎么走)
[![sandbox](https://img.shields.io/badge/sandbox-Azure%20Container%20Apps%20Sandboxes%20%C2%B7%20%E5%87%BA%E5%8F%A3%E9%BB%98%E8%AE%A4%20Deny-0078D4)](#结果-3sandbox-只能访问两个主机自己不开任何端口)
[![部署](https://img.shields.io/badge/%E9%83%A8%E7%BD%B2-Bicep%20%2B%20%E4%B8%80%E4%B8%AA%E8%84%9A%E6%9C%AC-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-23%20%E4%B8%AA%20pytest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

[Microsoft Copilot SDK](https://github.com/microsoft/copilot-sdk) 把 Microsoft Copilot harness，也就是 Copilot CLI 背后的 agent 运行时，放进你自己的程序：运行时规划每一轮、调用模型、执行内置的文件和 shell 工具。默认情况下运行时直接加载进你的进程，SDK 的 README 对此写的是 “In-process hosting provides neither crash isolation nor a sandbox.”，意思是进程内托管既不隔离崩溃，也不提供 sandbox。agent 的 shell 做什么，都是在运行你程序的那台机器上做的。想把这个 harness 当作自己服务的主循环、再把已有的 LangGraph agent 挂成它的一个工具的团队，会先问三件事：

1. harness 和 LangGraph agent 能不能一起放在一个隔离的环境里运行，用我们自己 Microsoft Foundry 资源上的模型，并且哪里都不存密钥？
2. harness 自己的权限规则放行一条命令之后，还有什么能拦住 agent 的 shell 去访问别的主机？
3. sandbox 空闲时会被挂起。恢复之后，对话还能接着进行吗？

本仓库用一个 [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview) 来回答，它是一个有自己内核的 microVM。sandbox 里的一个 Python 进程同时装着 harness 和 LangGraph 图；图注册成 harness 的一个工具，所以两个 agent 之间的调用是一次函数调用，中间没有端点，也没有密钥。两个模型都是同一个 Foundry 资源上的部署，这个资源的密钥已经关闭：进程用 sandbox group 的托管标识登录。sandbox 的出口策略拒绝所有主机，只放行模型端点和一个汇率 API；sandbox 不开任何端口：你机器上的脚本用你的 Microsoft Entra 登录身份，经 sandbox 数据面访问它。本仓库里的 LangGraph agent 叫 **FX Desk**，是一个按欧洲央行每日参考汇率换算金额的小 agent。问到一笔欧元预算时，harness 先向 FX Desk 要汇率，再用自己的工具写出 CSV 文件并打印出来。[实现效果](#实现效果) 是本仓库的检查打印出的内容：这样的一轮对话、一次访问未放行主机的请求、一段跨过 sandbox 停止的对话；[操作步骤](#操作步骤) 在你的订阅里部署并检查整套环境，每一步一个脚本。

<img src="images/official_ignite_brk277_isolated_container.png" width="900" alt="Microsoft Ignite 2026 的 BRK277 场次讲稿第 13 页，标题 Isolated container: a sandbox for every session。左边是 YOUR APP 和 Your tools，然后是 GATEWAY，再往右是 SESSION A、SESSION B、SESSION C 三个方框；每个 session 方框里有 Agent 和 Shell, files 两个小方框。下方：GAINS，Container boundary per session；Shell, files, packages, git。COSTS，Container start before first turn；One container per session。">

微软对这种做法的画法：Microsoft Ignite 2026 的 BRK277 场次 [Hack the harness: Copilot SDK agents from prototype to production](https://ignite.microsoft.com/en-US/sessions/BRK277) 公开讲稿的第 13 页「Isolated container: a sandbox for every session」，整页原样展示。看 SESSION A：agent、它的 shell 和它的文件一起放在一个容器边界里。本仓库搭的就是这样一个 session：

| 微软图中的方框 | 本仓库中对应的部分 | 配置 |
|---|---|---|
| YOUR APP、Your tools | 你机器上的脚本：`infra/up.ps1`、`infra/verify.ps1`、`tools/sbx.py` | PowerShell 和 Python；用你的 Azure CLI 登录身份调用 sandbox 数据面 |
| GATEWAY | 没有做 | 只有一个调用方：你在 sandbox group 上的角色 Container Apps SandboxGroup Data Owner 就是访问控制 |
| SESSION A，Agent | [`app/harness.py`](app/harness.py)：由 `microsoft-copilot-sdk` 2.0.1 启动的 Copilot 运行时，模型 `gpt-5.5`；以及 [`app/graph.py`](app/graph.py)：LangGraph 写的 FX Desk，模型 `gpt-4.1-mini`，注册成 harness 的工具 `ask_fx_desk` | 一个 sandbox 里的一个 Python 进程：1 核、2 GiB，磁盘镜像 `ubuntu` |
| SESSION A，Shell, files | harness 内置的 shell 和文件工具，在同一个 sandbox 里 | `/root/harness` 下的工作目录；权限规则在 [`app/policy.py`](app/policy.py)；出口策略默认 Deny |
| SESSION B、SESSION C | 没有做 | 一个 sandbox 只装一个对话 |

这个场次自己的仓库 [patniko/managed-copilot-sdk](https://github.com/patniko/managed-copilot-sdk)（讲稿第 28 页给出了链接）用 TypeScript 实现了这个模式和另外五个模式，前面有一个用 GitHub 账号登录的网关；在提交 `f8b4e42` 时，它的 README 称自己是 “a working reference implementation, not a supported product”，即可以运行的参考实现，不是受支持的产品。本仓库只取其中一个模式，改了三点：用 Python 写；模型是你自己 Foundry 资源上的部署，接法照 SDK 的指南 [Azure Managed Identity with BYOK](https://github.com/microsoft/copilot-sdk/blob/main/docs/setup/azure-managed-identity.md)；LangGraph agent 作为 harness 的一个工具，运行在 harness 的进程里。

| 交付物 | 位置 | 用途 |
|---|---|---|
| 部署自动化 | `infra/`：`main.bicep`、`up.ps1`、`verify.ps1`、`down.ps1` | 创建带两个模型的 Foundry 资源和 sandbox group，把应用装进 sandbox 并锁住出口；从你的机器检查部署；全部删除 |
| 应用 | `app/`：`harness.py`、`graph.py`、`policy.py`、`serve.py`、`run_once.py`、`checks.py` | 以 FX Desk 为工具的 harness 会话；把 `graph.py` 换成你自己的图（[第 5 步](#5-修改换成你自己的图放行其他主机换模型)） |
| 控制脚本 | `tools/`：`sbx.py`、`sbx.ps1` | 在你的机器上提问、看状态和出口决策日志、停止和恢复 sandbox |
| 测试 | `tests/` | 离线检查权限规则和 `verify.ps1` 的各项检查；每个测试查什么见 [docs/TESTING_CN.md](docs/TESTING_CN.md) |

本仓库不是什么：

- FX Desk 是演示用的 agent。它的汇率来自公开的 Frankfurter API，这个 API 每个工作日转发一次欧洲央行参考汇率；不要拿来做交易或记账。
- 这里只有一个调用方、一个 sandbox、一个对话。没有网关，没有最终用户的登录，也没有 session 路由：图里的 GATEWAY 和 SESSION B、C 要你自己做。
- 对话保存在一个进程的内存里。sandbox 停止再恢复后对话还在，但这个进程一结束对话就没有了：上传改过的代码会开始一个新对话（[结果 5](#结果-5sandbox-停止再恢复后对话接着进行) 还记了一次恢复后没有回到最新状态的情况）。
- agent 的 shell 在 sandbox 里以 root 身份运行，可以使用 sandbox 的托管标识。这里这个标识只有一个角色：一个 Foundry 资源上的 Foundry User。你不会交给 agent 的权限，就不要给这个标识。
- 出口策略按主机名判定 HTTP 和 HTTPS 请求。其他类型的连接不在脚本的检查范围内（[docs/TESTING_CN.md](docs/TESTING_CN.md#脚本之外手工检查过的)）。
- 这不是性能测试。实现效果里的时间都是单轮对话的数字。

### 两种接法怎么选

姊妹仓库 [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/README_CN.md) 把同一个 LangGraph agent 接到 Copilot harness 上，方向正好相反：harness 由 Microsoft Foundry 运行，LangGraph agent 仍是一个独立的服务，放在 Agent2Agent（A2A）端点后面。

| 问题 | Foundry 运行 harness，LangGraph 走 A2A（姊妹仓库） | SDK harness 和 LangGraph 同在一个 sandbox（本仓库） |
|---|---|---|
| harness 的循环由谁运行 | Microsoft Foundry：运行在 Microsoft Copilot harness 上的 prompt agent，公开预览 | 你自己的 Python 进程，经 Microsoft Copilot SDK |
| harness 的 shell 和文件在哪里 | 微软托管的 sandbox，每个 conversation 一个 | 你自己的 Azure Container Apps sandbox，出口策略由你定 |
| LangGraph agent 运行在哪里 | 它自己的容器应用，前面是 A2A 1.0 端点 | harness 的进程里，是 harness 的一个工具 |
| 两个 agent 之间的调用靠什么保护 | 一个 Bearer 密钥，存在 Foundry 项目连接里 | 不需要保护：就是一次函数调用 |
| 一轮里，这次调用比 LangGraph agent 自己干活多用的时间 | 约 256 ms：A2A 调用 2.47 s，其中 agent 内部 2,214 ms | 约 10 ms：工具调用 2.54 s，其中 agent 内部 2,530 ms |
| 你要运维什么 | 容器应用和密钥 | sandbox、它的出口策略和里面的进程 |
| 适合什么情况 | agent 已经作为服务在运行，或者有多个调用方共用它 | agent 是你自己的代码，想把 harness、agent、shell 和文件放进一个隔离单元，并且不要密钥 |

两种接法的时间都是同一个问题的单轮数字，在不同日期、不同部署里测得。它们说明这一跳有多大，不是两种接法的性能对比。

| 职责 | Azure | 本仓库 | 你 |
|---|---|---|---|
| sandbox | 运行 microVM，停止时做快照，执行出口策略并保存出口决策日志 | 创建 sandbox、设置策略并读回（`tools/sbx.py`） | 放行哪些主机（`-AllowHost`）；sandbox 运行期间计费 |
| harness 和 LangGraph agent | — | `app/` 里的代码、权限规则、固定的包版本 | 两个 agent 做什么；Copilot 运行时在安装应用时从 GitHub 下载 |
| 模型 | 提供 `gpt-5.5` 和 `gpt-4.1-mini`；每次调用都校验 Microsoft Entra 令牌 | 关闭密钥的 Foundry 资源，以及 sandbox group 的标识在它上面的角色（`infra/main.bicep`） | 两个模型的配额；token 按用量计费 |

<img src="images/architecture-zh.png" width="900" alt="架构图。左边是你的机器：本仓库的脚本、状态目录和 Microsoft Entra ID。中间是你的 Azure 订阅：一个带托管标识的 sandbox group；里面有一个 sandbox，Microsoft Copilot harness 和 LangGraph 写的 FX Desk 在同一个 Python 进程里，下面是工作目录和 app/serve.py；再下面是出口代理和这个 sandbox 的出口策略。右边是带 gpt-5.5 和 gpt-4.1-mini 的 Foundry 资源，以及你在 sandbox group 上的角色。底部是欧洲央行参考汇率 API（放行）和其他任何主机（返回 HTTP 403）。箭头编号 1 到 7。">

`infra/up.ps1` 创建的全部内容，以及一轮对话的七步。本仓库的原创解释图。

### 一轮对话怎么走

编号和图里的一致。

1. 你用 `tools/sbx.ps1 ... ask` 提问。`tools/sbx.py` 以你的身份登录，经 sandbox 数据面把问题交给 `app/serve.py`，它在 sandbox 里只监听 127.0.0.1。sandbox 不开任何端口。创建 sandbox、上传 `app/`、执行命令、设置出口策略走的也是这条路。
2. harness 带着 sandbox group 托管标识的 Microsoft Entra 令牌，把对话发给 `gpt-5.5`。模型决定调用 `ask_fx_desk`，并给 FX Desk 写一个问题。
3. 这次调用是进程里的一次 Python 函数调用：`ask_fx_desk` 运行 LangGraph 图，整个对话用同一个 thread ID。
4. 图用同一个标识调用同一个 Foundry 资源上的 `gpt-4.1-mini`。
5. 模型调用图里的工具 `convert_amount` 或 `get_reference_rates`，工具从 `api.frankfurter.dev` 读取欧洲央行参考汇率。
6. FX Desk 的回答作为工具结果返回。harness 接着用自己的工具干活：在工作目录写出 `mdf_fx.csv`，再用 shell 打印出来。运行时为使用工具请求权限时，由 `app/policy.py` 里的规则决定。
7. 第 2、4、5 步的请求都从 sandbox 的出口代理出去，代理放行这两个主机。发往其他任何主机的请求在这里得到 HTTP 403，不管 harness 批准了什么。

整套环境里没有密钥。`infra/main.bicep` 关闭了 Foundry 资源的密钥（`disableLocalAuth: true`）；运行时需要令牌时，`app/harness.py` 里的回调返回托管标识的令牌；会话里关闭了 GitHub 托管的模型（`github.capi.enabled: false`），所以不需要登录 GitHub。

### 本页用到的术语

| 术语 | 在本页的含义 |
|---|---|
| Microsoft Copilot harness、Copilot 运行时 | Copilot CLI 背后的 agent 运行时：规划每一轮、调用模型、执行工具。SDK 称它为 “the Microsoft Copilot harness”；加载进进程的那个组件叫 Copilot 运行时 |
| Microsoft Copilot SDK | 从你的程序里启动运行时的库，提供会话、工具、权限请求和事件。本仓库用 Python 包 `microsoft-copilot-sdk` 2.0.1 |
| BYOK | “bring your own key”：SDK 里改用你自己的模型提供方、不用 GitHub 托管模型的做法。这里带的是 Microsoft Entra 令牌，不是密钥 |
| harness 的工具 | 模型可以调用的函数。`ask_fx_desk` 是一个运行 LangGraph 图的 Python 函数 |
| LangGraph | 用图来搭 agent 的开源库；FX Desk 是一个有模型节点和工具节点的 `StateGraph` |
| sandbox、sandbox group | Azure Container Apps sandbox 是一个 microVM，停止时可以保留内存和磁盘；sandbox group 是装 sandbox 的 Azure 资源，托管标识也在它上面 |
| sandbox 数据面 | 向 sandbox 上传文件、执行命令、设置策略用的 API；它校验你的 Microsoft Entra 令牌和你在 sandbox group 上的角色 |
| 出口策略 | sandbox 出口代理的规则：一个默认动作，加上按主机的规则。出口决策日志列出放行和被拒的请求 |
| 托管标识 | Azure 分配给 sandbox group 的身份；sandbox 里的代码不用保存任何密钥就能拿到它的 Microsoft Entra 令牌 |

## 实现效果

[第 2、3 步](#操作步骤)执行完后，`infra/verify.ps1 -Full` 打印 23 项检查。下面各段是它在 Sweden Central 的一个部署上 2026-12-01 的输出；时间、token 数和汇率日期因部署和日期而不同。各段输出里，作者的订阅、账号、资源名后缀、sandbox ID 和本机路径换成了占位符，其他内容没有改动。结果 1 的那一轮回答的是 `app/run_once.py` 的默认问题：

> Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and the source.

意思是：我们给 Northwind 的市场发展基金（MDF）是 1,200,000 欧元；向 FX Desk 要最新的欧洲央行参考汇率，换算成美元和人民币；然后在工作目录写出 mdf_fx.csv，列为 currency,rate,amount,rate_date，用 shell 打印这个文件，最后说明汇率日期和来源。

五个结果：

1. [sandbox 里的一轮对话：harness 在自己的进程里调用 FX Desk，文件里是 FX Desk 的数字](#结果-1sandbox-里的一轮对话harness-在自己的进程里调用-fx-desk)：这一轮 11.49 s；调用 FX Desk 用了 2.54 s，其中 2,530 ms 在 LangGraph 内部。
2. [两个模型都接受托管标识，全程没有密钥](#结果-2两个模型都接受托管标识全程没有密钥)：不带令牌时模型端点返回 HTTP 401。
3. [sandbox 只能访问两个主机，自己不开任何端口](#结果-3sandbox-只能访问两个主机自己不开任何端口)：其他主机得到 HTTP 403。
4. [访问其他主机的请求有两层拦截](#结果-4访问其他主机的请求有两层拦截)：harness 的规则先拒绝；就算每个请求都批准，sandbox 仍然返回 HTTP 403 并记入日志。
5. [sandbox 停止再恢复后，对话接着进行](#结果-5sandbox-停止再恢复后对话接着进行)：回答的是同一个进程；停止用了 7.77 s，恢复用了 1.17 s。

### 结果 1：sandbox 里的一轮对话，harness 在自己的进程里调用 FX Desk

```text
one harness turn inside the sandbox (default question)
PASS turn completed without an error: 11.49 s, 4 model call(s), 43710 input and 363 output tokens
PASS harness called FX Desk through the in-process tool: 1 tool call(s) taking 2.54 s; 1 graph run(s) taking 2530 ms inside LangGraph
PASS FX Desk answered with a rate date: dates in FX Desk's answer: ['2026-11-30']
PASS the LangGraph graph ran its own rate tool: 3 log record(s) of convert_amount, get_reference_rates; last: tool convert_amount amount=1200000.0 EUR -> {'CNY': 8696640.0, 'USD': 1307280.0}
PASS file written in the workspace with USD and CNY rows: exists True, header ok True, rows ['CNY', 'USD']
PASS every rate, amount and date in the file comes from FX Desk's answer: all found
PASS file printed with the shell: 1 shell call(s) whose output shows both rows: cat mdf_fx.csv
PASS answer states the rate date and the source: dates ['2026-11-30']
```

harness 写出的文件，从 sandbox 里读回：

| 币种（`currency` 列） | 欧洲央行参考汇率，每 1 欧元兑多少（`rate` 列） | 1,200,000 欧元换算后的金额（`amount` 列） | 汇率日期（`rate_date` 列） |
|---|---|---|---|
| USD | 1.0894 | 1,307,280.00 | 2026-11-30 |
| CNY | 7.2472 | 8,696,640.00 | 2026-11-30 |

看什么：

- **两个 agent 之间的调用在进程内完成。** harness 对 FX Desk 的工具调用用了 2.54 s；其中 LangGraph 图自己运行了 2,530 ms，包括它调用 `gpt-4.1-mini` 和汇率 API 的时间。差值 10 ms 就是这次调用多出来的全部开销。
- **文件里的数字来自 FX Desk。** 检查把文件里的每个汇率、金额和日期都和 FX Desk 的回答对了一遍；图自己的日志里能看到算出这些数字的工具。harness 的指令要求它绝不自己估算汇率（[`app/harness.py`](app/harness.py) 的 `INSTRUCTIONS`）。
- **这一轮的 11.49 s 用在哪里。** 4 次 `gpt-5.5` 调用共 8.81 s，调用 FX Desk 2.54 s；其余是 harness 自己的工具和记录。
- **token。** 这一轮发出 43,710 个输入 token，其中 31,232 个来自提示缓存，收到 363 个输出 token。每次 `gpt-5.5` 调用都带着 harness 的系统提示词和工具定义，运行时自己的估算是 5,013 和 6,418 个 token：`up.ps1` 第 7 步那个只要求回答一个词的问题，一次调用就发出了 10,574 个输入 token。
- **装好之后，harness 启动很快。** 在 sandbox 里，取托管标识的两个令牌用了 0.06 s（新 sandbox 里第一次取用了 0.77 s，见结果 2），启动 Copilot 运行时并建好会话用了 0.15 s。一次性的开销在[第 2 步](#2-部署)：新 sandbox 进入运行状态 5.37 s，安装 pip、包和运行时 32 s。

### 结果 2：两个模型都接受托管标识，全程没有密钥

```text
[17:17:03] 7/7 first model call from inside the sandbox with the managed identity (gpt-5.5)
   answer 'OK' in 1.43 s: 1 model call(s) to gpt-5.5, 10574 input tokens; token from the managed identity in 0.77 s
PASS the model endpoint is reachable from inside and refuses a call without a token: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 401
```

前两行是 `infra/up.ps1` 的第 7 步：从 sandbox 里调用一次 `gpt-5.5`。最后一行是 `infra/verify.ps1` 的一项检查：从 sandbox 里不带令牌访问同一个端点。结果 1 的那一轮用同一个标识调用了两个模型。靠的是 [`infra/main.bicep`](infra/main.bicep) 里的这几处：

```bicep
resource ai 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  ...
  properties: {
    ...
    disableLocalAuth: true // no keys: every caller signs in with Microsoft Entra ID
  }
}

resource sandboxGroup 'Microsoft.App/sandboxGroups@2026-07-01' = {
  name: groupName
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// The harness and the LangGraph agent call the two model deployments as the sandbox group's identity.
resource groupCallsModels 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  ...
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRole)
    principalId: sandboxGroup.identity.principalId
```

以及 [`app/harness.py`](app/harness.py) 里会话的模型提供方：

```python
github={"capi": {"enabled": False}},  # no GitHub-hosted models: every model call goes to the Foundry resource
inference={"default_provider": "foundry", "providers": [
    {"name": "foundry", "type": "openai", "base_url": self.foundry + "/openai/v1/", "wire_api": "responses",
     "bearer_token_provider": bearer}]},
```

看什么：

- **没有东西要保存，也没有东西要轮换。** `bearer` 返回 `ManagedIdentityCredential` 为 scope `https://ai.azure.com/.default` 取到的令牌；运行时需要令牌时调用它，令牌一直复用到过期前五分钟。LangGraph agent 的模型客户端用同样的办法取令牌。
- **只有一个角色。** 这个标识唯一的角色是这一个 Foundry 资源上的 Foundry User。agent 的 shell 也能用这个标识（见[本仓库不是什么](#目的)），所以这个角色也就是 agent 在 Azure 里最多能做的事。

### 结果 3：sandbox 只能访问两个主机，自己不开任何端口

```text
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the model endpoint and the listed hosts allowed: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API answers from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 200
PASS the model endpoint is reachable from inside and refuses a call without a token: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 401
```

`tools/sbx.ps1 ... status` 和 `... egress` 随时可以在你的机器上看到同样的内容：

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Running; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], enforcement Enforced
conversation service: {"status": "ok", "busy": false, "pid": 943, "process_started_utc": "2026-12-01T09:21:58+00:00", "wall_uptime_seconds": 67.5, "monotonic_uptime_seconds": 67.5, "turns_served": 3}
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress
allowed: 50 request(s), latest 2026-12-01T09:22:50.745138+00:00
     33  harnesssbx-ai-<hash>.openai.azure.com
      9  api.frankfurter.dev
      4  files.pythonhosted.org
      2  release-assets.githubusercontent.com
      2  github.com
denied: 3 request(s), latest 2026-12-01T09:20:48.0977889+00:00
      3  example.com
The platform keeps the latest requests only, so earlier ones are not listed.
```

看什么：

- **策略是从平台读回来的，不是设置它的脚本自己说的**：默认 `Deny`，两条 `Allow` 规则，流量检查 `Full`，执行模式 `Enforced`。
- **三个状态码都是在 sandbox 里看到的。** `example.com` 代表任何不在名单上的主机：HTTP 403。汇率 API 返回 200。模型端点能连上，返回 401 是因为这项检查不带令牌。
- **安装时要访问的主机比一轮对话多。** `up.ps1` 在 sandbox 的出口还开着的时候安装 pip、Python 包和 Copilot 运行时，装完才设置策略（[第 2 步](#2-部署)）；上面的决策日志里还能看到安装时访问的主机。以后再执行 `up.ps1` 如果需要重新安装，会先为安装打开策略，装完再设回去。
- **决策日志只是一个窗口。** 平台只保留最近的请求；`egress` 打印的是日志里每个主机各有多少条。

### 结果 4：访问其他主机的请求有两层拦截

让 harness 用它的 shell 执行两次 `curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com`：第一次用它自己的权限规则，第二次换成批准所有请求的处理函数（`run_once.py ask --approve-all`，只用于这项检查）。

```text
blocked request, first layer: the harness's own permission rules
PASS the harness's own rules refuse the request and the command does not run: permission handler workspace-only; requests [('url', 'reject')]; 0 of 1 tool call(s) ran; answer 'Blocked: the command was not allowed in this environment, so I couldn’t run it.'
blocked request, second layer: the harness approves everything, the sandbox still refuses
PASS with the harness approving every request, the agent's shell command ran: permission handler approve-all; requests [('url', 'approve'), ('shell', 'approve')]; 1 of 1 shell call(s) ran
PASS the sandbox answered that request with HTTP 403: status code(s) the command printed: ['403']
PASS the egress decision log lists the request as denied: new denied row(s) since the test began: ['example.com']
```

看什么：

- **第一层，在进程里面。** 命令里出现网址时，Copilot 运行时会发出一个 `url` 类型的权限请求。[`app/policy.py`](app/policy.py) 只批准三类请求：工具 `ask_fx_desk`、工作目录里的文件、不离开工作目录的 shell 命令。这个请求被拒绝，命令没有执行。规则只能看到运行时发出的请求：结果 1 的那一轮里，它为工具 `ask_fx_desk` 和写文件各发了一个请求，shell 命令 `cat mdf_fx.csv` 没有发请求。
- **第二层，在进程外面。** 每个请求都批准时命令会执行，出口代理返回 HTTP 403；出口决策日志里多出一条被拒的记录。这一层不依赖 harness、它的规则，也不依赖模型怎么决定。
- **运行时自带的 shell 隔离在这里用不上。** 每次 shell 调用，运行时都在 `sandbox.decision` 事件里报告它的进程隔离状态。在这个 sandbox 里报告的是 `INACTIVE`，平台 `LINUX`，后端 `UNSUPPORTED`（这一轮记录里的 `runtime_shell_isolation` 字段）。在这个镜像上，隔离靠的是 microVM 和它的出口策略。

### 结果 5：sandbox 停止再恢复后，对话接着进行

`app/serve.py` 在一个长时间运行的进程里保持一个 harness 会话。这项检查先问第一个问题，停止 sandbox，再恢复，然后问第一次的回答是什么。

```text
conversation: turn 1, stop the sandbox, resume it, turn 2
PASS turn 1 finished and called FX Desk: 5.12 s, 2 model call(s), tools ['ask_fx_desk']
PASS sandbox stopped and resumed between the two turns: turn 1 answered 2026-12-01T09:21:15.676+00:00, stopped 2026-12-01T09:21:23.972+00:00 (7.77 s), running 2026-12-01T09:21:25.465+00:00 (1.17 s), turn 2 sent 2026-12-01T09:21:26.641+00:00 (UTC, controller clock)
PASS turn 2 was served by the same process: pid 801 -> 801, started 2026-12-01T09:21:08+00:00, turn 1 -> 2; its wall clock was 0.0 s ahead of its monotonic clock at turn 1 and 8.2 s at turn 2
PASS turn 2 called no tool: 1.71 s, 1 model call(s), tools []
PASS turn 2 repeats the USD amount and the rate date of turn 1: USD 1307280 and dates ['2026-11-30'] from turn 1; turn 2 answered 'I gave **USD 1,307,280.00**, using the rate date **2026-11-30**.'
VERIFY=PASS checks=23 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261201-172004.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261201-172004.json (PASS, 23 checks)
```

看什么：

- **回答第 2 轮的是同一个进程**：进程号相同，启动时间相同，它的轮次计数从 1 变成 2。它的墙上时钟比单调时钟多走了 8.2 s，也就是进程被冻结的时间。
- **第 2 轮没有调用工具。** 它从对话里复述了第 1 轮的美元金额和汇率日期；对话同时保存在 harness 会话和 FX Desk 的 LangGraph thread 的内存里。
- **停止的 sandbox 不收计算费用**（[Learn](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)）。`up.ps1` 把 sandbox 设成空闲 3,600 s 后自行挂起；下一次 `ask` 会把它恢复。
- **有一次恢复没有回到最新状态。** 做这个样例期间，这些 sandbox 停止再恢复、并在恢复后检查过状态的一共 18 次。其中 17 次恢复后和停止时一样。有 1 次恢复到的是再前一次停止时的状态，大约早三分钟：这中间写的文件和开始的对话都没有了。之后我们没能让它再出现（[docs/TESTING_CN.md](docs/TESTING_CN.md#脚本之外手工检查过的)）。`ask` 会把它连到的对话和你机器上记下的上一轮做比较，对不上时打印 `OLDER STATE`。不能丢的东西，要在 sandbox 之外留一份。

## 操作步骤

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的机器 | 获取代码，登录 Azure | `git clone`、`az login` | 2 分钟 |
| 2 | 你的机器、Azure | 创建资源，把两个 agent 装进一个 sandbox，锁住出口 | `./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral` | 6.4 分钟 |
| 3 | 你的机器、sandbox | 检查部署 | `./infra/verify.ps1 -ResourceGroup rg-harness-sandbox`，然后加 `-Full` | 26 秒；加 `-Full` 86 秒 |
| 4 | 你的机器、sandbox | 提问、看状态、停止和恢复 | `./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "..."` | 每个问题几秒 |
| 5 | 你的机器、sandbox | 换成你自己的图，放行其他主机，换模型 | 改 `app/graph.py`，再执行一次 `./infra/up.ps1` | 4.7 到 7.9 分钟 |
| 6 | 你的机器、Azure | 全部删除 | `./infra/down.ps1 -ResourceGroup rg-harness-sandbox` | 几分钟 |

时间来自一台 Windows 11 笔记本。第 2 步和第 5 步的大部分时间是 Azure CLI 调用和模板部署，耗时有波动：第 5 步的两个时间是在同一个部署上执行的两次。

**前提条件**

- 一个 Azure 订阅，你在里面是 Owner，或者同时是 Contributor 和 Role Based Access Control Administrator：模板要分配两个角色。
- 一个同时提供 Azure Container Apps Sandboxes 和两个模型 Global Standard 部署的区域。`up.ps1` 在创建任何东西之前先检查这一点。在 Sweden Central 测试过。
- `gpt-5.5`（每分钟 200K token）和 `gpt-4.1-mini`（每分钟 20K token）的 Global Standard 配额。`up.ps1` 会检查剩余配额；`-HarnessCapacity` 和 `-AgentCapacity` 可以改数量。
- 你的机器上：PowerShell 7.3 或更高版本、带 Bicep 的 Azure CLI、Python 3.13 或更高版本、Git。测试用的是 Windows 11 上的 PowerShell 7.7.0、Azure CLI 2.93.0、Bicep CLI 0.49.2、Python 3.13.15 和 Git 2.56.1。脚本按也能在 macOS 和 Linux 上运行来写，但没有在那里运行过。
- `tools/requirements.txt` 固定了 `azure-containerapps-sandbox` 1.0.0b1，这是一个预览版的包；你的机器要用 Python 3.13 就是因为它。如果你的包索引里没有它，在第 2 步之前把 `PIP_INDEX_URL` 设成 `https://pypi.org/simple`。
- 费用：两个模型按 token 计费；sandbox（1 核、2 GiB）运行期间计费，空闲 3,600 s 后自行挂起。见 [Azure Container Apps](https://azure.microsoft.com/pricing/details/container-apps/) 和 [Azure OpenAI 模型](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/) 的价格页。

### 1. 获取代码并登录

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
az login
az account set --subscription "<订阅名称或 ID>"
```

之后 `az account show --query name -o tsv` 打印的就是你选的订阅。后面的命令都在这个目录下、在 PowerShell 7（`pwsh`）里执行。

### 2. 部署

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral
```

示例输出（名称、时间、配额和 sandbox ID 在你的部署里会不同）：

```text
[17:10:58] 1/7 preflight: Azure CLI, sign-in, providers, sandbox groups, models and quota, Python
   subscription <subscription name> (<subscription ID>)
   deploying account <your account> (User)
   sandbox groups (Microsoft.App/sandboxGroups) are offered in swedencentral
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 1000K tokens/min free, 200K needed
   gpt-4.1-mini 2025-04-14 Global Standard in swedencentral: 14597K tokens/min free, 20K needed
[17:12:22] 2/7 Python environment for tools/
   creating it (first run only)
   ~/.copilot-harness-sandbox/rg-harness-sandbox/venv
[17:14:10] 3/7 resource group rg-harness-sandbox
   created in swedencentral
[17:14:28] 4/7 Azure resources (infra/main.bicep): Foundry resource and models, sandbox group with a managed identity, roles
   Foundry resource harnesssbx-ai-<hash> with gpt-5.5 and gpt-4.1-mini; sandbox group harnesssbx-sandboxes
[17:15:55] 5/7 sandbox: create it, upload app/, install the packages and the Copilot runtime
   sandbox <sandbox id>: Running after 5.37 s (disk ubuntu, cpu 1000m, memory 2048Mi, auto-suspend after 3600 s idle)
   checks.py: 12570 bytes uploaded, SHA-256 equal inside the sandbox: True
   graph.py: 3783 bytes uploaded, SHA-256 equal inside the sandbox: True
   harness.py: 15082 bytes uploaded, SHA-256 equal inside the sandbox: True
   policy.py: 1963 bytes uploaded, SHA-256 equal inside the sandbox: True
   run_once.py: 5330 bytes uploaded, SHA-256 equal inside the sandbox: True
   serve.py: 4407 bytes uploaded, SHA-256 equal inside the sandbox: True
   requirements.txt: 147 bytes uploaded, SHA-256 equal inside the sandbox: True
   app/: 7 files, 7 uploaded, 0 unchanged
   pip: exit 0 in 5 s: pip 26.3 from /root/venv/lib/python3.14/site-packages/pip (python 3.14)
   packages: exit 0 in 18 s: microsoft-copilot-sdk==2.0.1 langgraph==1.2.24 langchain-core==1.8.4 langchain-openai==1.8.5 azure-identity==1.27.0 httpx==0.28.1 pydantic==2.14.4
   runtime: exit 0 in 9 s: PING=OK sdk=2.0.1 message='pong: hello' in 4.0 s
[17:16:56] 6/7 egress policy: default Deny; allowed are the model endpoint and api.frankfurter.dev
   default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], traffic inspection Full, enforcement Enforced
[17:17:03] 7/7 first model call from inside the sandbox with the managed identity (gpt-5.5)
   answer 'OK' in 1.43 s: 1 model call(s) to gpt-5.5, 10574 input tokens; token from the managed identity in 0.77 s

The harness and the LangGraph agent are installed in one sandbox, and its egress is locked
  Sandbox   <sandbox id> in group harnesssbx-sandboxes (swedencentral)
  Models    https://harnesssbx-ai-<hash>.openai.azure.com: gpt-5.5 for the harness, gpt-4.1-mini for the LangGraph agent
  Egress    default Deny; allowed: harnesssbx-ai-<hash>.openai.azure.com, api.frankfurter.dev
  Check     ./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
  Ask       ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  Remove    ./infra/down.ps1 -ResourceGroup rg-harness-sandbox
  The sandbox suspends itself after 3600 s without activity; the models bill per token.
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/up-20261201-171058.json (PASS)
```

执行完之后有这些东西：

| 资源 | 名称 | 用途 |
|---|---|---|
| Foundry 资源 | `harnesssbx-ai-<hash>` | 两个模型部署；密钥已关闭 |
| 模型部署 | `gpt-5.5`，Global Standard，每分钟 200K token | harness 的模型 |
| 模型部署 | `gpt-4.1-mini`，Global Standard，每分钟 20K token | FX Desk 的模型 |
| sandbox group | `harnesssbx-sandboxes`，带系统分配的托管标识 | 装 sandbox；它的标识在 Foundry 资源上有 Foundry User 角色 |
| 角色分配 | 你在 sandbox group 上的 Container Apps SandboxGroup Data Owner | 让脚本能创建和操作 sandbox |
| sandbox | 一个，ID 由平台决定 | 1 核、2 GiB，磁盘镜像 `ubuntu`；空闲 3,600 s 后自行挂起 |

sandbox 里：`/root/app`（`app/` 的文件）、`/root/venv`（装着固定版本包的 Python 环境）、`/root/harness`（Copilot 运行时自己的目录和各个工作目录）、`/root/out`（每一轮的记录）。在你的机器上，`up.ps1` 只写 `~/.copilot-harness-sandbox/rg-harness-sandbox/`，不往仓库里写：

| 状态目录里的文件或目录 | 内容 |
|---|---|
| `outputs.json` | 部署的名称和端点；其他脚本读它 |
| `sandbox.json` | sandbox ID |
| `up-<时间>.json`、`verify-<时间>.json`、`down-<时间>.json` | 每个脚本的回执：状态，以及各步骤或各项检查 |
| `verify-checks-<时间>.json`、`records/`、`turns/` | 各项检查，连同每一轮的完整记录 |
| `logs/` | 在 sandbox 里执行的每一步的输出 |
| `venv/` | `tools/` 用的 Python 环境 |
| `az-stderr.txt` | 最近一次 Azure CLI 调用的警告和错误。Bicep CLI 0.49.2 会在这里警告（BCP187）它不认识 sandbox group 的 `identity` 属性；部署照样会建出这个标识 |

同一个资源组可以随时再执行一次 `up.ps1`：资源和 sandbox 保留，`app/` 里改过的文件重新上传，只有 `app/requirements.txt` 变了才重新安装包，出口策略重新设置一遍。

| `up.ps1` 的参数 | 默认值 | 含义 |
|---|---|---|
| `-ResourceGroup` | 必填 | 要创建或复用的资源组；也是状态目录的名字 |
| `-Location` | `swedencentral` | 所有资源的区域 |
| `-Subscription` | Azure CLI 当前的订阅 | 订阅名称或 ID |
| `-NamePrefix` | `harnesssbx` | 资源名称的前缀，3 到 10 个小写字母和数字 |
| `-HarnessModel`、`-HarnessModelVersion`、`-HarnessCapacity` | `gpt-5.5`、`2026-04-24`、`200` | harness 的模型部署；容量的单位是每分钟千 token |
| `-AgentModel`、`-AgentModelVersion`、`-AgentCapacity` | `gpt-4.1-mini`、`2025-04-14`、`20` | FX Desk 的模型部署 |
| `-AllowHost` | `api.frankfurter.dev` | 除模型端点之外，sandbox 还可以访问的主机 |
| `-SandboxCpu`、`-SandboxMemory` | `1000m`、`2048Mi` | sandbox 的大小 |
| `-AutoSuspendSeconds` | `3600` | 空闲多久之后平台把 sandbox 挂起 |
| `-Python` | Windows 上是 `python`，其他系统是 `python3` | `tools/` 用的 Python，3.13 或更高版本 |
| `-StateDir` | `~/.copilot-harness-sandbox/<资源组>` | 状态目录的位置 |

### 3. 检查

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

示例输出：

```text
sandbox group harnesssbx-sandboxes in rg-harness-sandbox (swedencentral)
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the model endpoint and the listed hosts allowed: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API answers from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 200
PASS the model endpoint is reachable from inside and refuses a call without a token: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 401
one harness turn inside the sandbox (default question)
PASS turn completed without an error: 12.05 s, 4 model call(s), 43711 input and 362 output tokens
PASS harness called FX Desk through the in-process tool: 1 tool call(s) taking 3.0 s; 1 graph run(s) taking 2991 ms inside LangGraph
PASS FX Desk answered with a rate date: dates in FX Desk's answer: ['2026-11-30']
PASS the LangGraph graph ran its own rate tool: 3 log record(s) of convert_amount, get_reference_rates; last: tool get_reference_rates base=EUR quotes=['USD', 'CNY'] date=2026-11-30 -> {'CNY': 7.2472, 'USD': 1.0894}
PASS file written in the workspace with USD and CNY rows: exists True, header ok True, rows ['CNY', 'USD']
PASS every rate, amount and date in the file comes from FX Desk's answer: all found
PASS file printed with the shell: 1 shell call(s) whose output shows both rows: cat mdf_fx.csv
PASS answer states the rate date and the source: dates ['2026-11-30']
VERIFY=PASS checks=14 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261201-171900.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261201-171900.json (PASS, 14 checks)
```

只有每项检查都通过，脚本的退出码才是 0；它把 `verify-<时间>.json` 写进状态目录。加 `-Full` 会多做[结果 4](#结果-4访问其他主机的请求有两层拦截)的拦截检查和[结果 5](#结果-5sandbox-停止再恢复后对话接着进行)的对话检查，一共 23 项；它会停止再恢复 sandbox，并开始一个新对话：

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox -Full
```

### 4. 使用

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "And the same amount into GBP? Use FX Desk again."
```

示例输出，后面多问了一个中文问题：

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
turn 1 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): a new conversation (--new)
EUR 5,000 = **JPY 869,550.00**.

Rate date: **2026-11-30**. Source: **European Central Bank reference rate**.
5.01 s, 2 model call(s), 21234 input and 77 output tokens; tools: ask_fx_desk 1.79 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "And the same amount into GBP? Use FX Desk again."
turn 2 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): the conversation continues
EUR 5,000 = **GBP 4,174.50**.

Rate date: **2026-11-30**. Source: **European Central Bank reference rate**.
4.36 s, 2 model call(s), 21588 input and 76 output tokens; tools: ask_fx_desk 1.68 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "不要调用任何工具：我前两次分别换成了哪两种货币？各是多少？"
turn 3 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): the conversation continues
前两次分别是：

- **日元（JPY）**：JPY 869,550.00
- **英镑（GBP）**：GBP 4,174.50
1.44 s, 1 model call(s), 10935 input and 44 output tokens; tools: none
```

`ask --new` 开始一个新对话；之后每次 `ask` 是这个对话里的又一轮，输出的第一行说明对话是不是接着上一轮。每一轮的完整记录（工具调用、token、权限请求）保存在状态目录的 `turns/` 下。对话期间 agent 写的文件留在 sandbox 里的 `/root/harness/ws_service`；记录里有 agent 打印出来的内容。`tools/sbx.py` 没有下载文件的命令：它的 `run_harness` 函数演示了怎么用 sandbox SDK 的 `read_file` 从 sandbox 里读文件。问题可以用其他语言；上面第三个问题用中文问前两次分别换成了哪两种货币、要求不调用工具，回答也是中文。其他命令：

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status    # sandbox 状态、开放的端口、出口策略、对话进程
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress    # 出口决策日志里的主机，放行的和被拒的
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop      # 立即挂起；计算费用停止
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox resume    # 也可以直接提问：提问会把 sandbox 恢复
```

示例输出：`stop`，sandbox 停止时的 `status`，以及下一个问题，它会把 sandbox 恢复并接着原来的对话：

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop
sandbox <sandbox id>: Running -> Stopped in 9.8 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Stopped; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], enforcement Enforced
conversation service: not checked while the sandbox is not running (a check would resume it)
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Without calling any tool: how many questions have I asked you so far in this conversation?"
turn 4 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): the conversation continues
You’ve asked **4** questions so far in this conversation.
1.41 s, 1 model call(s), 11029 input and 17 output tokens; tools: none
```

### 5. 修改：换成你自己的图、放行其他主机、换模型

- **你自己的 LangGraph agent。** 替换 [`app/graph.py`](app/graph.py)，保留函数 `build_graph(model)`，它返回一个编译好的图，输入是 `{"messages": [...]}`。相应地改 [`app/harness.py`](app/harness.py) 里工具的名称、说明和 harness 的指令，改 [`app/policy.py`](app/policy.py) 里的工具名单，并把需要的包加进 `app/requirements.txt`。
- **其他主机。** 你的图里的工具要访问的主机写进 `-AllowHost`，例如 `-AllowHost api.frankfurter.dev, api.contoso.com`。
- **其他模型。** 用 `-HarnessModel` 和 `-AgentModel` 以及各自的版本参数。只测试过两个默认模型。

然后对同一个资源组再执行第 2 步和第 3 步：

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral -AllowHost api.frankfurter.dev, api.contoso.com
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

`up.ps1` 保留 sandbox，上传改过的文件（当前对话随之结束），requirements 变了就重新安装，并把策略设成新的主机名单。`verify.ps1` 对那一轮对话的检查是按 FX Desk 的问题和文件写的；换成你自己的图之后，要相应地改 `app/checks.py` 和 `app/run_once.py` 里的默认问题。

### 6. 删除

```powershell
./infra/down.ps1 -ResourceGroup rg-harness-sandbox -Preview
./infra/down.ps1 -ResourceGroup rg-harness-sandbox
```

`-Preview` 只列出会删除什么，不删除任何东西：

```text
would delete resource group rg-harness-sandbox with 2 resource(s):
   Microsoft.App/sandboxGroups  harnesssbx-sandboxes
   Microsoft.CognitiveServices/accounts  harnesssbx-ai-<hash>
would purge the soft-deleted Foundry resource harnesssbx-ai-<hash> (swedencentral)
preview only: nothing was deleted
```

不加 `-Preview` 时，脚本要求你输入资源组的名字，然后删除资源组和里面的 sandbox，清除（purge）软删除的 Foundry 资源，让它的名称和配额重新可用，检查没有东西留下，并写出 `down-<时间>.json`。状态目录里的回执和日志会保留。

| 你想 | 看 |
|---|---|
| 了解每个脚本和每项检查做什么，以及测试不能证明什么 | [docs/TESTING_CN.md](docs/TESTING_CN.md) |
| 了解图和汇率的来源，以及哪些内容属于微软 | [NOTICE.md](NOTICE.md)、[images/SOURCES.json](images/SOURCES.json) |
| 以数据的形式查看本页引用的数值 | [results/showcase_run.json](results/showcase_run.json) |
| 把 LangGraph agent 接到由 Microsoft Foundry 运行的 harness 上 | [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/README_CN.md) |

| 目录或文件 | 内容 |
|---|---|
| `infra/` | `main.bicep`（全部 Azure 资源）、`up.ps1`（部署）、`verify.ps1`（检查）、`down.ps1`（删除） |
| `app/` | 在 sandbox 里运行的部分：`harness.py`（harness 会话和工具 `ask_fx_desk`）、`graph.py`（FX Desk）、`policy.py`（权限规则）、`serve.py`（一个对话）、`run_once.py`（单个问题）、`checks.py`（各项检查）、`requirements.txt` |
| `tools/` | `sbx.py` 和 `sbx.ps1`，你机器上的控制脚本；`requirements.txt` |
| `tests/` | 离线测试和它们用到的保存下来的记录（`tests/data/`） |
| `docs/` | `TESTING.md`、`TESTING_CN.md` |
| `results/` | `showcase_run.json`：本页引用的数值 |
| `images/` | 微软的幻灯片、两种语言的架构图、`SOURCES.json` |
| `NOTICE.md` | 来源、归属和许可 |
