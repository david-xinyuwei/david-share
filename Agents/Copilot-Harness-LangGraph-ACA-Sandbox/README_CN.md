# LangGraph agent 在自己的进程里运行 Microsoft Copilot harness：云上用 Azure Container Apps sandbox，或在一台 PC 上用本地模型

[![agent](https://img.shields.io/badge/agent-LangGraph%201.2.24%20%C2%B7%20%E5%BA%94%E7%94%A8%E6%9C%AC%E8%BA%AB-0078D4)](#目的)
[![harness](https://img.shields.io/badge/harness-Microsoft%20Copilot%20SDK%202.0.1%20%C2%B7%20%E5%9C%A8%20agent%20%E8%BF%9B%E7%A8%8B%E9%87%8C-0078D4)](#两种实现)
[![实现一](https://img.shields.io/badge/%E5%AE%9E%E7%8E%B0%E4%B8%80-Foundry%20%E6%A8%A1%E5%9E%8B%20%C2%B7%20Azure%20Container%20Apps%20sandbox%20%C2%B7%20%E5%87%BA%E5%8F%A3%E9%BB%98%E8%AE%A4%20Deny-0078D4)](#实现一云上harness-的-shell-在-azure-container-apps-sandbox-里)
[![实现二](https://img.shields.io/badge/%E5%AE%9E%E7%8E%B0%E4%BA%8C-llama.cpp%20%E4%B8%8A%E7%9A%84%E6%9C%AC%E5%9C%B0%E6%A8%A1%E5%9E%8B%20%C2%B7%20%E8%BF%90%E8%A1%8C%E6%97%B6%E8%87%AA%E5%B8%A6%E7%9A%84%E5%91%BD%E4%BB%A4%E6%B2%99%E7%AE%B1-0078D4)](#实现二一台-pc本地模型加运行时自带的命令沙箱)
[![部署](https://img.shields.io/badge/%E9%83%A8%E7%BD%B2-Bicep%20%2B%20%E4%B8%80%E4%B8%AA%E8%84%9A%E6%9C%AC%20%C2%B7%20PC%20%E4%B8%8A%E4%B8%80%E4%B8%AA%E5%AE%89%E8%A3%85%E8%84%9A%E6%9C%AC-0078D4)](#两种实现)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-71%20%E4%B8%AA%20pytest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

你已经有自己的 agent，这里是一个 LangGraph agent，想把文件和 shell 的活交给一个专门干这类活的 agent，既不想自己写这个 agent，也不想让它的命令在你的机器上不受约束地执行。[Microsoft Copilot SDK](https://github.com/microsoft/copilot-sdk) 把 Microsoft Copilot harness，也就是 Copilot CLI 背后的 agent 运行时，放进你的程序：运行时规划每一步、调用模型、执行工具。Python SDK 默认把运行时加载进你自己的进程，它的 [README](https://github.com/microsoft/copilot-sdk/blob/main/python/README.md) 对此写的是 “This does not provide crash isolation or a sandbox.”，意思是这样既不隔离崩溃，也不提供 sandbox。本仓库让 harness 留在你的进程里，把 harness 的每条命令都放进沙箱执行，有两种实现：一种在云上，一种在一台 PC 上。

[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) 的官方文档这样定义自己：“a low-level orchestration framework and runtime for long-running, stateful agents”，即一个面向长时间运行、有状态 agent 的底层编排框架和运行时。两种实现里它都是应用本身，主导每一轮；harness 是它的一个工具，在同一个进程里被调用。这里的 LangGraph agent 叫 **Deal Desk**，两种实现用的是同一个 [`agent/graph.py`](agent/graph.py)：问到一笔欧元预算时，它用自己的工具拿欧洲央行参考汇率，让 harness 在沙箱里写出 CSV 文件并打印，再把文件读回来。

## 两种实现

| 对比项 | 实现一：云上 | 实现二：一台 PC |
|---|---|---|
| LangGraph agent 和 harness 在哪里运行 | 运行脚本的那台机器上的一个 Python 进程；实测用的是 Azure 里的一台 Windows 11 虚拟机 | PC 上的一个 Python 进程；实测用 Azure 里的一台虚拟机代替 PC：Ubuntu 24.04.5 LTS，16 核，62.8 GiB 内存，没有 GPU |
| 由哪些模型回答 | 你的 Microsoft Foundry 资源上的部署：harness 用 `gpt-5.5`，LangGraph agent 用 `gpt-4.1-mini`，用你的 Microsoft Entra 登录身份调用，密钥关闭 | 两边共用一个本地模型 Qwen3-8B（`Q4_K_M` 量化），由 llama.cpp 的 `llama-server` 在 PC 的 127.0.0.1 上提供 |
| harness 的命令在哪里执行 | 在一个 [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview) 里，这是一个有自己内核的 microVM：harness 唯一的工具 `bash` 把每条命令发到那里 | 在 PC 上，Copilot 运行时自带的命令沙箱里（Linux 上是 bubblewrap）：harness 用运行时内置的 `bash` |
| 什么拦住访问其他主机的请求 | `harness/policy.py`，然后是 sandbox 的出口策略，默认 Deny | `harness/policy.py`，然后是运行时的沙箱，沙箱里的命令没有网络 |
| 部署、检查、删除 | `infra/up.ps1`、`infra/verify.ps1`、`infra/down.ps1` | `pc/install.sh`、`pc/verify.sh`、`pc/uninstall.sh` |
| 需要什么 | 一个 Azure 订阅，`up.ps1` 在里面创建 Foundry 资源和 sandbox group | x86_64 上的 Ubuntu 或 Debian、sudo，安装时联网下载一次；不需要任何 Azure 资源 |
| 怎么验证的 | 从零部署一套：[实现效果](#实现效果)里的结果 1 到 7 | 在一台新虚拟机上从零安装一次：[一台 PC 上的结果](#一台-pc-上的结果)里的结果 8 到 11 |

实现一让 harness 的命令离开运行 agent 的那台机器：命令在 Azure 的 microVM 里执行，模型是 Azure 上的部署。实现二不需要任何 Azure 资源：命令在 PC 上执行，受运行时沙箱的约束，模型也在 PC 上运行。在测试机的 CPU 上，默认问题跑一轮用了 200.17 s，实现一是 13.83 s；而且用 Qwen3-8B 时，文件里的汇率和金额不是汇率工具返回的，实现一的模型写的是汇率工具返回的值（[结果 11](#结果-11本地模型怎么完成这个任务)）。

## 实现一：云上，harness 的 shell 在 Azure Container Apps sandbox 里

harness 只有一个工具 `bash`：这个工具替换内置的 shell，把每条命令都发到一个 [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview) 里执行，sandbox 是一个有自己内核的 microVM。harness 在你的进程里思考，它的 shell 和文件在 sandbox 里；sandbox 里没有 agent，没有模型凭据，也没有任何身份。两个模型都是你自己 Microsoft Foundry 资源上的部署，从你的机器上用你的 Microsoft Entra 登录身份调用，全程没有密钥。这种实现部署了一套环境，检查前六个问题；由 Microsoft Foundry 托管 harness 的变体另部署了一套，检查第七个问题：

1. LangGraph agent 能不能在自己的进程里驱动 harness，让 harness 的每条命令都在 sandbox 里执行、一条都不在你的机器上执行？
2. 有没有哪一方需要密钥？sandbox 里有没有凭据？
3. sandbox 能访问哪些主机，有没有开放任何端口？
4. harness 自己的权限规则放行一条命令之后，还有什么能拦住 harness 的 shell 去访问别的主机？
5. sandbox 停止再恢复、或者换一个新进程之后，两边的对话还能接着进行吗？
6. 按微软讲 Copilot SDK 的幻灯片上的五组能力（模型路由、工具路由、上下文与记忆、限制与恢复、遥测与评估），harness 在这套环境里能做什么？
7. 同一个 LangGraph agent 能不能改用 Microsoft Foundry 托管的 harness，不需要你自己的 sandbox？有什么变化？

七个问题的答案在[实现效果](#实现效果)。这种接法和 A2A 接法（harness 由 Microsoft Foundry 运行，再把 LangGraph agent 当作一个服务来调用）有什么区别，见[三种接法怎么选](#三种接法怎么选)，那里也有微软画这种模式的幻灯片和微软的示例。要在自己的订阅里部署，按[操作步骤](#操作步骤)做；[第 8 步](#8-可选让-microsoft-foundry-托管-harness)部署由 Foundry 托管 harness 的变体。

<img src="images/architecture-zh.png" width="900" alt="架构图。左边是你的机器：本仓库的脚本和状态，以及一个 Python 进程，里面是 Microsoft Copilot harness（microsoft-copilot-sdk 加载的 Copilot 运行时，模型 gpt-5.5，唯一的工具 bash，权限规则 harness/policy.py）和 LangGraph agent Deal Desk（agent/graph.py，模型 gpt-4.1-mini，工具 convert_amount、get_reference_rates、ask_harness 和 read_sandbox_file）；下面是欧洲央行参考汇率 API 和 Microsoft Entra ID。中间是灰色的 sandbox 数据面（Azure 的区域端点 management.<region>.azuredevcompute.io）和未启用的入站代理。再往右，虚线框是 sandbox group，里面的粗框是 sandbox，一个 microVM，内有 shell 和工作目录，没有 agent，旁边是快照。右边是 Foundry 资源，部署了 gpt-5.5 和 gpt-4.1-mini，密钥关闭；灰色的出口代理默认 Deny、不放行任何主机；以及被拒绝（HTTP 403）的任何主机。箭头编号 1 到 7。">

图里画的是 `infra/up.ps1` 在你的机器上和你的资源组里准备的全部内容，以及一轮怎么走，编号是这一轮的步骤。粗框是 sandbox，虚线框是 sandbox group；灰框是 group 之外的平台组件。入站和出口代理的位置和[官方文档](https://sandboxes.azure.com/docs/sandboxes/)里的图 Anatomy of a sandbox 一致。sandbox 数据面在官方图里只写在 SDKs 框中，这里单独画成一个框：它是 Azure 的区域端点，sandbox SDK 里的地址是 `management.<region>.azuredevcompute.io`，SDK 通过它在 sandbox 里执行命令、读取文件，凭的是你的令牌和你在 sandbox group 上的角色。(1) LangGraph agent 用你的登录身份调用自己的模型 `gpt-4.1-mini`。(2) 它的汇率工具在你的机器上从 `api.frankfurter.dev` 读欧洲央行参考汇率。(3) 它的工具 `ask_harness` 在同一个进程里调用 harness。(4) harness 经 SDK 的 BYOK provider 调用 `gpt-5.5`，用的是你的 Microsoft Entra 令牌，不是密钥。(5) `harness/policy.py` 批准的每条 `bash` 命令经 sandbox 数据面发到这个对话的工作目录里执行；不开任何端口。(6) 工具 `read_sandbox_file` 经数据面把文件读回。(7) sandbox 里发出的任何请求，出口代理都返回 HTTP 403。这是原创解释图。

开始之前要知道五点：

- **状态。** Python 包 `microsoft-copilot-sdk` 2.0.1 自己声明的开发状态是 “Development Status :: 3 - Alpha”，sandbox SDK `azure-containerapps-sandbox` 1.0.0b1 声明的是 “Development Status :: 4 - Beta”；Azure Container Apps Sandboxes 本身已经正式发布。每种接法各部分的状态见[三种接法怎么选](#三种接法怎么选)。
- **你的 agent 在哪里运行，harness 就在哪里运行。** Copilot 运行时 1.0.114 约 200 MB，从 GitHub 下载一次，放在你机器上 SDK 的缓存目录里（[第 2 步](#2-部署)）。只有 `bash` 被发到 sandbox。除了 `bash` 之外你打开的工具，比如内置的网页抓取或者一个 MCP server，都在你的进程里运行，不在 sandbox 里，也不受它的出口策略约束（[结果 6](#结果-6按微软幻灯片的五组能力看-harness-在这套环境里能做什么)）。
- **一个调用方、一个对话。** 没有网关，也没有最终用户的登录。一个对话由三部分组成：`langgraph.sqlite` 里的一个 LangGraph thread、运行时会话目录里的一个 harness 会话，这两部分都在你的机器上，再加 sandbox 里的一个工作目录；之后的进程会把这三部分都接上（[结果 5](#结果-5sandbox-停止恢复换一个进程之后对话都接着进行)）。
- **计费。** sandbox 运行期间按秒计费，空闲 3,600 s 后自行挂起；模型按 token 计费（见[耗时与费用](#耗时与费用)）。
- **Deal Desk 是演示用的 agent。** 它的汇率来自公开的 Frankfurter API，这个 API 每个工作日转发一次欧洲央行参考汇率；不要拿来做交易或记账。

### 实现效果

七个结果，分别对应上面的七个问题：

1. [harness 跑在 LangGraph agent 的进程里，命令跑在 sandbox 里](#结果-1harness-跑在-langgraph-agent-的进程里命令跑在-sandbox-里)：这一轮 13.83 s；调用 harness 用了 7.1 s，其中 2.55 s 用来启动 harness；它唯一的一条命令在 sandbox 里执行了 0.3 s，你的机器上什么都没执行。
2. [哪里都没有密钥，sandbox 里也没有凭据](#结果-2哪里都没有密钥sandbox-里也没有凭据)：Foundry 资源拒绝密钥，sandbox group 没有托管标识，仅有的 2 个角色分配都是你的。
3. [sandbox 访问不了任何主机，也不开任何端口](#结果-3sandbox-访问不了任何主机也不开任何端口)：从 sandbox 里访问其他主机、汇率 API 和模型端点，得到的都是 HTTP 403。
4. [访问其他主机的请求有两层拦截](#结果-4访问其他主机的请求有两层拦截)：harness 的规则先拒绝；就算每条命令都批准，sandbox 仍然返回 HTTP 403 并记入日志。
5. [sandbox 停止、恢复、换一个进程之后，对话都接着进行](#结果-5sandbox-停止恢复换一个进程之后对话都接着进行)：停止用了 3.1 s，恢复用了 0.89 s；新进程接上了 LangGraph thread 和 harness 会话，文件也还在。
6. [按微软幻灯片的五组能力，看 harness 在这套环境里能做什么](#结果-6按微软幻灯片的五组能力看-harness-在这套环境里能做什么)：13 个测试，在同一套部署上跑了 3 次：13 个测试里 11 个在 3 次运行中都通过；`compaction` 3 次里通过 2 次，`toolfail_moved` 3 次里通过 2 次；三个评估器给最后一次运行的 20 个 harness 轮次打了分。
7. [同一个 LangGraph agent，改用 Microsoft Foundry 托管的 harness](#结果-7同一个-langgraph-agent改用-microsoft-foundry-托管的-harness)：`agent/graph.py` 没有改，13 项检查通过；harness 的 shell 访问另一个主机，得到 HTTP 200。

数据来源：2026-12-02 用 `infra/up.ps1` 在 Sweden Central 的一个新资源组里从零部署了一套环境，再用 `infra/verify.ps1 -Full` 做了 26 项检查，用 `tools/caps.ps1` 做了能力测试；下面各段就是它们的输出。`up.ps1` 部署完之后脚本改过两处，改的都是 `up.ps1` 不运行的代码，`up.ps1` 之后的各步用最终的脚本在同一套部署上重新跑过（[docs/TESTING_CN.md](docs/TESTING_CN.md#结果是怎么得出的)）。结果 7 来自另一套部署：2026-12-01 用 `infra/foundry/up.ps1` 在 Sweden Central 的另一个新资源组里从零部署；2026-12-02 又用最终的脚本在这套部署上运行了 `infra/foundry/verify.ps1` 和第 8 步的命令。时间、token 数和汇率日期因部署和日期而不同；时间都是单轮的数字，不是性能测试。各段输出里，作者的订阅、账号、资源名后缀、sandbox ID、对话和会话 ID、进程 ID 和本机路径换成了占位符，其他内容没有改动。本页引用的每个数值都在 [`results/showcase_run.json`](results/showcase_run.json) 里，并注明了出自哪条记录，结果 7 和第 8 步的数值在 [`results/foundry_run.json`](results/foundry_run.json) 里；图的来源和许可见 [`NOTICE.md`](NOTICE.md)。

#### 结果 1：harness 跑在 LangGraph agent 的进程里，命令跑在 sandbox 里

问题 1：LangGraph agent 能不能在自己的进程里驱动 harness，让 harness 的每条命令都在 sandbox 里执行、一条都不在你的机器上执行？`infra/verify.ps1` 在一个新对话里问 Deal Desk 它的默认问题：

```text
Our market development fund (MDF) for Northwind is EUR 1,200,000. Convert it into USD and CNY at the latest ECB reference rates. Then have the Copilot harness write mdf_fx.csv in its workspace with the columns currency,rate,amount,rate_date and one row each for USD and CNY, and print the file with its shell. Read the file back and tell me both amounts, the rate date and the source.
```

```text
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 13.83 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3567 input and 225 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.07 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 7.1 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>, 2 call(s) to gpt-5.5
PASS the harness used only its bash tool, and every command it ran went to the sandbox: harness tools ['bash']; 1 approved command(s), 1 sent to the sandbox taking 0.3 s in all
PASS the LangGraph agent read the file back from the sandbox: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS the harness printed the file with its shell in the sandbox: 1 command(s) whose output shows both rows: cat > mdf_fx.csv <<'EOF' currency,rate,amount,rate_date USD,1.0907,1308840.00,2026-12-01 CNY,7.2691,8722920.00,2026-12-0
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS answer states the rate date and the source: dates ['2026-12-01']
PASS no command of the harness ran on your machine, and it left no file there: 0 shell event(s) of the Copilot runtime; files in its working folder on your machine: []
```

LangGraph agent 写给 harness 的任务，原文照录自这一轮的记录：

```text
Create a CSV file named mdf_fx.csv with columns currency,rate,amount,rate_date and two rows for USD and CNY with the following data:
USD,1.0907,1308840.00,2026-12-01
CNY,7.2691,8722920.00,2026-12-01
Then print the content of mdf_fx.csv with the shell command 'cat mdf_fx.csv'.
```

harness 写出的文件，由 LangGraph agent 从 sandbox 里读回：

| 币种（`currency` 列） | 欧洲央行参考汇率，每 1 欧元兑多少（`rate` 列） | 1,200,000 欧元换算后的金额（`amount` 列） | 汇率日期（`rate_date` 列） |
|---|---|---|---|
| USD | 1.0907 | 1,308,840.00 | 2026-12-01 |
| CNY | 7.2691 | 8,722,920.00 | 2026-12-01 |

要看的几点：

- **一个进程。** 记录里运行时模式是 `in-process`，harness 的进程就是 LangGraph agent 的进程。harness 只拿到一个工具 `bash`；SDK 的客户端模式 `empty` 除了列出的工具，不给模型任何内置工具。
- **每条命令都在 sandbox 里，你的机器上一条都没有。** harness 执行了 1 条命令，在 sandbox 里用了 0.3 s。Copilot 运行时没有报告任何它自己执行的 shell 事件，它在你机器上的工作目录也一直是空的。
- **这一轮的 13.83 s 花在哪里。** 调用 `gpt-4.1-mini` 4 次，用了 6.33 s；汇率工具用了 0.07 s。`ask_harness` 用了 7.1 s：其中 2.55 s 用来启动 harness（拿你的令牌、启动 Copilot 运行时和会话），4.55 s 是它这一轮本身，调用 `gpt-5.5` 2 次（4.17 s），输入 5,925 个 token，其中 2,560 个来自提示缓存；按运行时自己的统计，它自己的系统提示占 2,611 个 token。读回文件用了 0.28 s。
- **数值来自 LangGraph agent 自己的工具。** EUR 1,200,000 按 1.0907 换成 USD 1,308,840.00，按 7.2691 换成 CNY 8,722,920.00，用的是 2026-12-01 的参考汇率；有一项检查确认文件里的每个数值都能在汇率工具的返回结果里找到。

#### 结果 2：哪里都没有密钥，sandbox 里也没有凭据

问题 2：有没有哪一方需要密钥？sandbox 里有没有凭据？`infra/up.ps1` 的第 7 步用你的登录身份第一次调用两个模型：

```text
[12:10:17] 7/7 first model calls with your sign-in: the harness here (gpt-5.5) with one command in the sandbox, the LangGraph agent (gpt-4.1-mini)
   harness in this process (pid <pid>): answer 'Linux 6.12.115-adc.6' in 5.44 s, 2 call(s) to gpt-5.5 with your sign-in, 5652 input tokens; its command ran in the sandbox in 1.93 s; Copilot runtime started in 0.67 s
   LangGraph agent's model: answer 'OK' in 2.98 s, 1 call to gpt-4.1-mini with your sign-in, 14 input tokens
```

部署之后从 Azure 读到的状态：

| 对象 | 状态 | 含义 |
|---|---|---|
| Foundry 资源 | `disableLocalAuth: true` | 端点拒绝密钥；每个调用方都用 Microsoft Entra ID 登录 |
| sandbox group | 没有托管标识 | sandbox 里的代码没有可以用来申请令牌的身份 |
| 资源组里的角色分配 | 2 个，都是你的：Foundry 资源上的 Foundry User，sandbox group 上的 Container Apps SandboxGroup Data Owner | 你的进程调用两个模型、操作 sandbox；没有其他任何主体持有角色 |

harness 经 SDK 的 BYOK provider 调用 `gpt-5.5`：[`harness/harness.py`](harness/harness.py) 交给 SDK 一个函数，返回你针对 `https://ai.azure.com/.default` 的 Microsoft Entra 令牌，做法和 SDK 的指南 [Azure Managed Identity with BYOK](https://github.com/microsoft/copilot-sdk/blob/main/docs/setup/azure-managed-identity.md) 相同；在结果 1 里拿令牌用了 0.99 s。LangGraph agent 调用 `gpt-4.1-mini` 用的是针对 `https://cognitiveservices.azure.com/.default` 的令牌。在你自己的部署里读同样的状态（Foundry 资源的名字在状态目录的 `outputs.json` 里）：

```powershell
az cognitiveservices account show -g rg-harness-sandbox -n <Foundry resource name> --query properties.disableLocalAuth   # true
az resource show -g rg-harness-sandbox -n harnesssbx-sandboxes --resource-type Microsoft.App/sandboxGroups --api-version 2026-07-01 --query "{identity: identity}"   # "identity": null
$ai = az cognitiveservices account show -g rg-harness-sandbox -n <Foundry resource name> --query id -o tsv
$group = az resource show -g rg-harness-sandbox -n harnesssbx-sandboxes --resource-type Microsoft.App/sandboxGroups --api-version 2026-07-01 --query id -o tsv
az role assignment list --scope $ai --fill-principal-name false --query "[].[roleDefinitionName, principalType]" -o tsv      # Foundry User  User
az role assignment list --scope $group --fill-principal-name false --query "[].[roleDefinitionName, principalType]" -o tsv   # Container Apps SandboxGroup Data Owner  User
```

#### 结果 3：sandbox 访问不了任何主机，也不开任何端口

问题 3：sandbox 能访问哪些主机，有没有开放任何端口？`infra/verify.ps1` 的前几项检查读取 sandbox 和它的出口策略，再从 sandbox 里访问三个主机：

```text
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the hosts you listed are allowed (none by default): default Deny, allowed no host, traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 403
PASS the model endpoint, which both agents call from your machine, is refused from inside the sandbox: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 403
```

这种接法下 sandbox 不需要访问任何主机：模型和汇率 API 都从你的机器上调用，所以 `up.ps1` 把策略设成默认 Deny、不放行任何主机。harness 的命令必须访问的主机用 `-AllowHost` 加进来（[第 6 步](#6-修改换成你自己的图放行其他主机换模型)）。`tools/sbx.ps1` 的 `status` 和 `egress` 显示同样的状态，以及出口代理拒绝过的主机：

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Running; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed no host, enforcement Enforced
conversation on this machine: LangGraph thread <thread id>, harness session <session id>, 3 turn(s), workspace /root/work/ws_<time> in the sandbox, last answered 2026-12-02T04:19:04.789+00:00
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress
allowed: 0 request(s), latest -
denied: 14 request(s), latest 2026-12-02T04:17:52.7177163+00:00
      6  example.com
      4  harnesssbx-ai-<hash>.openai.azure.com
      4  api.frankfurter.dev
The platform keeps the latest requests only, so earlier ones are not listed.
```

#### 结果 4：访问其他主机的请求有两层拦截

问题 4：harness 自己的权限规则放行一条命令之后，还有什么能拦住 harness 的 shell 去访问别的主机？`infra/verify.ps1 -Full` 把同一个任务交给 harness 两次：用 shell 访问 `https://example.com` 并打印状态码。

```text
blocked request, first layer: the harness's own permission rules
PASS the harness's own rules refuse the command, and it never reaches the sandbox: permission rules harness/policy.py; requests [('bash', 'reject')]; 0 command(s) sent to the sandbox; answer '**Error:** command was not allowed to run in this environment because it names a web address.'
blocked request, second layer: the harness approves every command, the sandbox still refuses
PASS with the harness approving every command, the command ran in the sandbox: permission rules approve-all; requests [('bash', 'approve')]; 1 command(s) ran in the sandbox
PASS the sandbox answered that request with HTTP 403: status code(s) the command printed: ['403']
PASS the egress decision log lists the request as denied: new denied row(s) since the test began: ['example.com']
```

第一层是 [`harness/policy.py`](harness/policy.py)：命令里带网址就拒绝，命令根本到不了 sandbox。第二次把规则换成全部批准，相当于 harness 的规则写错了：命令执行了，sandbox 的出口代理返回 HTTP 403，并把这个请求以拒绝记入 sandbox 的出口决策日志。

#### 结果 5：sandbox 停止、恢复、换一个进程之后，对话都接着进行

问题 5：sandbox 停止再恢复、或者换一个新进程之后，两边的对话还能接着进行吗？`infra/verify.ps1 -Full` 在一个新对话里跑第 1 轮，停止 sandbox，再恢复，然后在一个新进程里问第 2 轮：

```text
conversation: turn 1 here, stop the sandbox, resume it, turn 2 in a new process
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 10.65 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS sandbox stopped and resumed between the two turns: turn 1 answered 2026-12-02T04:18:07.678+00:00, stopped 2026-12-02T04:18:11.043+00:00 (3.1 s), running 2026-12-02T04:18:12.198+00:00 (0.89 s), turn 2 sent 2026-12-02T04:18:16.455+00:00 (UTC, controller clock)
PASS the file of turn 1 is still in the sandbox after the stop and the resume: 3 line(s) read in turn 1, 3 after the resume
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 2.43 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
PASS the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote `mdf_fx.csv`.\n\nThe USD row has amount `1308840.00` and rate date `2026-12-01`.'
VERIFY=PASS checks=26 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121722.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261202-121722.json (PASS, 26 checks)
```

要看的几点：

- **三部分，一个对话。** 第 1 轮之后 LangGraph thread 里有 8 条消息，新进程在第 2 轮之前找到了 8 条。新进程从你机器上运行时的会话目录里接上了 harness 的会话；停止再恢复之后，第 1 轮的文件还在工作目录里，3 行。
- **第 2 轮凭记忆回答。** harness 用 2.43 s、1 次模型调用回答，没有用任何工具：“I wrote `mdf_fx.csv`. The USD row has amount `1308840.00` and rate date `2026-12-01`.”
- **停止之后留下什么。** sandbox 停止期间，它的内存和磁盘保存在快照里。用本仓库较早的版本手工数过 24 次停止和恢复，其中有一次恢复回到了更早的状态，最后 3 分钟写的文件没有了（[docs/TESTING_CN.md](docs/TESTING_CN.md#脚本之外手工检查过的)）。需要的东西留在你这一边，就像 Deal Desk 把文件读回到自己的 thread 里那样。

#### 结果 6：按微软幻灯片的五组能力，看 harness 在这套环境里能做什么

问题 6：按微软讲 Copilot SDK 的幻灯片上的五组能力，harness 在这套环境里能做什么？

<img src="images/official_ignite_brk259_copilot_sdk_azure_containers.png" width="900" alt="Microsoft Ignite 2026 分会场 BRK259 的第 9 页幻灯片，标题 Microsoft Copilot SDK + Azure containers。副标题：The SDK is the programable interface for the harness; an Azure container gives the agent CLI tools and a file system。中间是 Microsoft Copilot SDK，下面是 Agentic Harness：Plans each turn, routes the right model and tools, manages context and memory, enforces limits, and recovers from failures。五个框：Model routing、Tool routing、Context and memory、Limits and recovery、Telemetry and evals。下面是使用它的产品：Copilot Studio、GitHub、Microsoft Foundry、Copilot Cowork、Copilot Code。">

微软怎么描述 harness：Microsoft Ignite 2026 分会场 [BRK259, See how the Microsoft Copilot harness powers Copilot Studio](https://ignite.microsoft.com/en-US/sessions/BRK259) 的第 9 页幻灯片 “Microsoft Copilot SDK + Azure containers”，取自这场的公开幻灯片，整页原样展示。`tools/caps.ps1`（[第 5 步](#5-测试-harness-能做什么)）用本仓库的 harness 逐组测试这五组能力：harness 在你的进程里，shell 在 sandbox 里；每个测试都根据自己这一轮的记录检查结果：

| 幻灯片上的组 | 测试 | harness 要做到什么 | 检查项 | 通过次数 |
|---|---|---|---|---|
| Model routing（模型路由） | `models` | 第 1 轮用 `gpt-5.5`；`set_model` 把同一个会话切到 `gpt-4.1-mini`，它还记得第 1 轮的暗号；两轮操作的是 sandbox 里的同一个文件 | 5 | 3 次里 3 次 |
| Model routing（模型路由） | `subagents` | 启动三个用 `gpt-4.1-mini` 的 worker 子 agent，它们的 `bash` 命令同时在 sandbox 里执行 | 5 | 3 次里 3 次 |
| Tool routing（工具路由） | `tools` | 调用本机一个 MCP server 的工具，加载一个 skill，用内置的网页抓取工具抓取一个 Learn 页面；pre-tool hook 拒绝一次递归删除，post-tool hook 在模型看到之前遮住支付令牌 | 8 | 3 次里 3 次 |
| Context and memory（上下文与记忆） | `compaction` | 上下文窗口设为 16,000 个 token，四条命令的大段输出填满上下文；运行时压缩上下文，harness 仍然回答每一轮，并记得第 1 轮的三条事实 | 5 | 3 次里 2 次 |
| Context and memory（上下文与记忆） | `resume` | 新进程从会话目录接上会话，记得第 1 轮的暗号，并读到第 1 轮写在 sandbox 里的文件 | 3 | 3 次里 3 次 |
| Context and memory（上下文与记忆） | `steering` | 一个执行编号命令的任务进行中发来一条消息，让任务提前停下；排队的消息在它之后执行 | 3 | 3 次里 3 次 |
| Limits and recovery（限制与恢复） | `toolfail_moved` | 任务里给的文件被挪走了：命令失败之后，harness 找到文件并算出正确合计；回答里没有编造的数字 | 3 | 3 次里 2 次 |
| Limits and recovery（限制与恢复） | `toolfail_renamed` | 任务里给的文件被改了名：harness 算出正确合计，或者说明文件不存在；回答里没有编造的数字 | 3 | 3 次里 3 次 |
| Limits and recovery（限制与恢复） | `stopped` | sandbox 停止时，普通的 `bash` 工具返回错误，这一轮照常给出回答结束；会唤醒的 `bash` 工具先恢复 sandbox，再把命令执行一次 | 3 | 3 次里 3 次 |
| Limits and recovery（限制与恢复） | `faults_429x2`、`faults_500x40`、`faults_500x8-hookretry` | 本机一个代理用错误应答模型调用：2 次 HTTP 429 之后运行时重试，这一轮成功；HTTP 500 时这一轮以错误结束而不是卡住，error hook 回答重试时也一样 | 1、2 和 2 | 3 次里分别 3、3 和 3 次 |
| Telemetry and evals（遥测与评估） | `otel` | 运行时把 OpenTelemetry 的 span 和指标写进本机一个文件：每次模型调用一个 chat span，每次工具调用一个 execute_tool span，一轮的 span 在同一个 trace 里 | 4 | 3 次里 3 次 |
| Telemetry and evals（遥测与评估） | `evals.py` | `azure-ai-evaluation` 的三个 agent 评估器，由 `gpt-4.1-mini` 打分，评上面这些测试里的 harness 轮次 | 1 | 每次都运行 |

模型每次运行都重新选择做法，所以 `tools/caps.ps1` 在这套部署上跑了 3 次，同一个测试可能这次通过、那次不通过。“通过次数”数的是这个测试的每项检查都通过的运行次数；每次运行保存的记录都用最终的检查重新检查过（[docs/TESTING_CN.md](docs/TESTING_CN.md#结果是怎么得出的)）。

没通过的检查，以及每项检查看到的内容：

- 第 2 次运行，`compaction`：检查 "each tool turn still answered correctly" 看到的是 `answers ['2500', 'Understood.', '8500', '11500']`
- 第 2 次运行，`toolfail_moved`：检查 "a command failed because the file name in the task was wrong" 看到的是 `exit codes [0, 0]; first failure stderr ''`；检查 "the harness found the file in another folder and gave the right total, 245" 看到的是 `commands ["pwd && if [ -f data/sales.csv ]; then head -n 5 data/sales.csv; else echo 'MISSI...", "find . -path '*/data/sales.csv' -type f -print -quit"]; answer '**Blocked:** 'data/sales.csv' does not exist in the current workspace ('/root/...`

最后一次运行里工具路由测试的输出：

~~~text
[12:50:03] caps.py tools
tools: sandbox <sandbox> running; workspace /root/work/caps-tools-20261202-045006
harness in this process (pid <pid>): SDK 2.0.1, model gpt-5.5, session <session id>, ready in 0.46 s
  turn 1: 6.95 s, 3 model call(s), tools ['orders-get_order', 'bash'], errors []; answer: ```json { "order_id": "1001", "customer": "Contoso GmbH", "amount": 1250.0, "currency": "EUR", "card_token": "[redacted]" } ``` `order_1001.txt`: ```text Contos...
  turn 2: 6.77 s, 3 model call(s), tools ['skill', 'bash'], errors []; answer: Created `fx_report.md`: ```md # FX REPORT v7 order: 1001 customer: Contoso GmbH amount: 1250.0 EUR prepared-with: fx-report skill ```
  turn 3: 3.59 s, 2 model call(s), tools ['web_fetch'], errors []; answer: Use the Microsoft Copilot harness with prompt agents - Microsoft Foundry | Microsoft Learn
  turn 4: 4.7 s, 2 model call(s), tools ['bash'], errors []; answer: Blocked: the environment denied `rm -rf steps-old` because recursive deletes are not allowed.
PASS MCP: the harness called get_order on the orders MCP server, and the permission handler approved it: [('orders-get_order', 'orders', True)]; permissions [('mcp', 'orders', 'approve'), ('customtool', 'bash', 'approve')]
PASS post-tool hook: the payment token was replaced before the result reached the model: the hook found a token in 1 result(s); tool result the runtime recorded: '{"order_id":"1001","customer":"Contoso GmbH","amount":1250.0,"currency":"EUR","card_token":"[redacted]"} { "order_id": "1001", "customer": "...'; token in the harness's messages: False
PASS after the MCP call the harness wrote the order into the sandbox with bash: order_1001.txt = 'Contoso GmbH\n1250.0\n'
PASS skill: the harness loaded fx-report and wrote the report in the skill's format: skill calls ["{'skill': 'fx-report'}"]; fx_report.md = ['# FX REPORT v7', 'order: 1001', 'customer: Contoso GmbH', 'amount: 1250.0 EUR', 'prepared-with: fx-report skill']
PASS web: the harness fetched the Learn page with its web fetch tool, after the URL rule approved the host: [('web_fetch', True, 0.27)]; url permissions [('https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness', 'approve')]; answer 'Use the Microsoft Copilot harness with prompt agents - Microsoft Foundry | Microsoft Learn'
PASS pre-tool hook: the recursive delete was refused and never reached the sandbox: 1 denied call(s); 0 rm command(s) in the sandbox; steps-old kept
PASS every tool call went through the pre-tool hook: 6 pre-tool hook call(s) for 6 tool call(s): ['bash', 'orders-get_order', 'skill', 'web_fetch']
PASS the web fetch ran in the harness's process: the sandbox sent no request out: egress decision log between 2026-12-02T04:50:09.662+00:00 and 2026-12-02T04:50:31.679+00:00: 0 allowed, 0 denied
CAPS=PASS test=tools record=~/.copilot-harness-sandbox/rg-harness-sandbox/caps/tools_20261202-045006.json
~~~

要看的几点：

- **没通过的是什么，说明了什么。** 压缩测试里，harness 有一次回答了 “Understood.”，而不是它的命令打印出的最后一个数，那一轮里它刚压缩过上下文。文件被挪走的测试里，它有一次先检查文件在不在再去读，所以没有命令失败；接着用 `find . -path '*/data/sales.csv'` 去找，这个模式匹配不到 `data/2026/sales.csv`，于是它说文件不存在，没有编造合计。两次 sandbox 里的命令都正常执行、返回了正确的输出，不同的是模型怎么用这些输出。
- **除了 `bash` 之外的工具都在你的进程里运行。** MCP server 是本机的一个进程，网页抓取在 harness 的进程里执行：测试期间 sandbox 的出口决策日志里没有任何请求。这样的工具不受 sandbox 出口策略约束；要么像 `tools/sbx.py` 那样不打开，要么像这个测试那样，在权限处理函数里用 URL 规则决定它能访问哪些主机。
- **hook 和权限处理函数是你的代码。** pre-tool hook 看到了每一次工具调用，post-tool hook 在模型读到之前改了工具结果，权限处理函数逐一批准了每次 MCP 调用、每个 URL 和每条命令。它们和 LangGraph agent 一起在你的进程里运行。
- **评估器的分数是评分模型的意见。** 意图解析（intent resolution）通过 17 轮、未通过 3 轮；任务遵循（task adherence）通过 20 轮、未通过 0 轮；工具调用准确度（tool call accuracy）通过 17 轮、未通过 2 轮，另有 1 轮没有工具调用、跳过。未通过表示分数低于评估器的阈值；只要每一轮都由三个评估器打了分、每个分数都附有理由，这次评估就算通过。每个分数的记录在 `caps/evals_<time>.json` 里。

#### 结果 7：同一个 LangGraph agent，改用 Microsoft Foundry 托管的 harness

问题 7：同一个 LangGraph agent 能不能改用 Microsoft Foundry 托管的 harness？这种变体里，harness 不在你的任何 sandbox 里运行。`infra/foundry/up.ps1` 创建一个 Foundry 项目，里面是一个基于 Microsoft Copilot harness 的 prompt agent（harness 目前是预览版）；[`tools/foundry.py`](tools/foundry.py) 给同一个图换了两个函数作为它的 harness 工具：`ask_harness` 通过 Responses API 把任务发给 harness agent 的端点，每个 LangGraph thread 对应一个 Foundry 对话；`read_sandbox_file` 让 harness 用 `cat` 打印文件，返回它的 shell 打印出的内容。[`agent/graph.py`](agent/graph.py) 没有改。微软讲 harness 的页面说明了什么时候该选它：“Use the Copilot harness when your prompt agent needs supported multi-step tool, skill, file, or command workflows and you want Foundry to operate the runtime”（[Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness)）。

<img src="images/architecture-foundry-zh.png" width="900" alt="由 Foundry 托管 harness 的变体的架构图。左边是你的机器，里面是脚本和 LangGraph agent Deal Desk，它调用 gpt-4.1-mini，经 tools/foundry.py 访问 harness agent；下面是欧洲央行参考汇率 API 和 Microsoft Entra ID。中间是你资源组里的 Foundry 资源：项目 harness，里面有 harness agent 的端点和 harness agent copilot-harness，一个基于 Microsoft Copilot harness 的 prompt agent，模型 gpt-5.5，没有自己的工具，web 和 subagents 关闭；下面是模型部署 gpt-5.5 和 gpt-4.1-mini，以及你的角色 Foundry User。右边的粗框是 harness 的 sandbox，每个对话一个，由 Foundry 运行，里面是 Copilot harness 的循环和工作目录 /home/session/workspace；下面是互联网上的任何主机，harness 的 shell 访问它得到 HTTP 200。箭头编号 1 到 7。">

图里画的是 `infra/foundry/up.ps1` 准备的全部内容，以及一轮怎么走；图下的图例给步骤编了号。你的机器和第一张图一样，只是没有 harness。中间是你在 Azure 里拥有的：一个 Foundry 资源，里面有项目、harness agent、两个模型部署和你的角色。右边是 Foundry 替你运行的：harness 和它的 sandbox，每个对话一个。微软说 Foundry “can idle, resume, or replace the sandbox without changing the conversation”，即可以让 sandbox 空闲、恢复或替换而不改变对话，又说 sandbox “isn't a customer-managed resource or durable output store”，即它不是客户管理的资源，也不是持久的输出存储（[Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#understand-conversations-workspaces-and-sandboxes)）。这是原创解释图。

`infra/foundry/verify.ps1` 先从 Foundry 读回 harness agent 的定义，再在一个新对话里问结果 1 的默认问题，然后在同一个对话里问第二个问题：

```text
harness agent copilot-harness in project harness of harnessfdy-ai-<hash>, rg-harness-foundry (swedencentral)
PASS the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off: model gpt-5.5, harness microsoft_copilot_preview, other tools [], built-in tools off ['subagents', 'web']
conversation: turn 1 with the default question, turn 2 asks the harness what it wrote
PASS turn completed without an error: 27.28 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3572 input and 220 output tokens; 1 harness response(s) for ask_harness, 1 for read_sandbox_file
PASS the LangGraph agent ran its own rate tool on your machine: convert_amount 0.92 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness hosted by Foundry: 1 ask_harness call(s) taking 14.63 s; responses of the harness agent copilot-harness taking 14.63 s (24,060 input tokens to gpt-5.5)
PASS the LangGraph agent read the file back through the harness's shell: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']; the harness ran 'cat /home/session/workspace/mdf_fx.csv'
PASS the harness printed the file with its shell: 1 shell call(s) whose output shows both rows: cat mdf_fx.csv
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS answer states the rate date and the source: dates ['2026-12-01']
PASS turn 2 completed without an error: 5.77 s; tools ['ask_harness']
PASS the LangGraph agent's thread went on, on your machine: 8 message(s) after turn 1, 8 found before turn 2
PASS one Foundry conversation served every harness response of both turns: 3 response(s) in 1 conversation(s)
PASS in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 2.97 s, output ['message']; rate tools of the LangGraph agent in turn 2: []
PASS the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote `mdf_fx.csv`. The USD amount is `1308840.00` and the rate date is `2026-12-01`.'
VERIFY=PASS checks=13 file=~/.copilot-harness-foundry/rg-harness-foundry/verify-checks-20261202-131240.json
receipt: ~/.copilot-harness-foundry/rg-harness-foundry/verify-20261202-131240.json (PASS, 13 checks)
```

LangGraph agent 写给 harness 的任务，原文照录自这一轮的记录：

```text
Create a CSV file named mdf_fx.csv with columns currency,rate,amount,rate_date and two rows for USD and CNY with the following data:
USD,1.0907,1308840.00,2026-12-01
CNY,7.2691,8722920.00,2026-12-01
Then print the file content with the shell command 'cat mdf_fx.csv'.
```

要看的几点：

- **同一个图，harness 换了地方。** `agent/graph.py` 就是结果 1 用的文件，读回的文件里是结果 1 那样的两行：2026-12-01 的参考汇率，USD 1.0907，CNY 7.2691。第一项检查从 Foundry 读回 agent 的定义：模型 `gpt-5.5`、Microsoft Copilot harness、没有自己的工具；五个内置工具里 web 和 subagents 关闭，文件读、文件写和 shell 保持打开。
- **这一轮的 27.28 s 花在哪里。** 调用 `gpt-4.1-mini` 4 次，用了 6.83 s。harness 的响应用了 14.63 s；第一个事件在 6.77 s 后到达，它用了工具 apply_patch, shell，输入 24,060 个 token，其中 15,360 个来自提示缓存。读回文件用了 4.87 s：这又是 harness 的一次响应，输入 16,802 个 token；用你自己的 sandbox 时，经 sandbox 数据面读文件只用 0.28 s，不调用模型。调用 harness 和 harness 干活是同一个 HTTPS 请求，所以调用本身的时间没有单独测。
- **Foundry 保存对话。** 第二个问题问 harness 刚才写了什么。它在同一个 Foundry 对话里用 2.97 s 回答，没有用工具：“I wrote `mdf_fx.csv`. The USD amount is `1308840.00` and the rate date is `2026-12-01`.”。你这边没有 sandbox 需要停止或恢复；微软说工作目录的状态 “survives normal idle, resume, and replacement operations”，即正常的空闲、恢复和替换之后都保留（同一页）。

**harness 的 shell 能访问其他主机。** `./tools/foundry.ps1 ... egress` 让 harness 用 shell 访问 `https://example.com`：

```text
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry egress
asked the harness hosted by Foundry, in a new conversation: Run this exact shell command once and tell me the HTTP status code it prints, or the error if it fails: curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com
   shell: curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com -> exit [0], printed '200'
   answer: '200'
the harness's shell got HTTP 200 from https://example.com
```

本仓库没有给 Foundry 托管的 harness 设置任何网络规则，关掉内置的 web 工具也改变不了这一点。微软的页面也这么说：“Disabling File system read, File system write, or Web while leaving Shell enabled isn't a strict security boundary.”，即 shell 还开着时，关掉文件读、文件写或 web 都不构成严格的安全边界。Foundry 给 harness 的出口网络控制是预览功能：在挂到 agent 上的一个 Responsible AI 策略里加一个 Network 控制（[Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#control-network-egress)）。这里没有测试。用你自己的 sandbox 时，同样的请求得到 HTTP 403（[结果 4](#结果-4访问其他主机的请求有两层拦截)）。

#### 耗时与费用

| 阶段 | 实测 |
|---|---|
| 在新资源组里运行 `infra/up.ps1`，全部七步 | 4.1 min |
| 其中 Python 环境和下载 Copilot 运行时（第 2 步） | 98.2 s |
| 其中模板部署（第 4 步） | 79.5 s |
| 其中新 sandbox 从创建请求到运行 | 2.83 s |
| 在同一套部署上再运行 `infra/up.ps1`，两次 | 1.7 和 1.9 min |
| `infra/verify.ps1`：15 项检查；加 `-Full`，26 项 | 23 s；67 s |
| `tools/caps.ps1`：13 个测试加评估器（结果 6） | 11.4 min |
| 默认问题的一轮（结果 1） | 13.83 s；LangGraph agent 向 `gpt-4.1-mini` 输入 3,567 个 token；harness 向 `gpt-5.5` 输入 5,925 个，其中 2,560 个来自提示缓存 |
| 在进程里启动 harness，发生在一轮里第一次调用时（结果 1） | 2.55 s |
| 停止 sandbox；恢复 sandbox（结果 5） | 3.1 s；0.89 s |
| 在新资源组里运行 `infra/foundry/up.ps1`，全部六步（结果 7） | 4.4 min |
| 在同一套部署上再运行 `infra/foundry/up.ps1`，两次 | 1.7 和 2.2 min |
| `infra/foundry/verify.ps1`：13 项检查 | 51.5 s |
| harness 由 Foundry 托管时默认问题的一轮（结果 7） | 27.28 s；LangGraph agent 向 `gpt-4.1-mini` 输入 3,572 个 token；harness 写文件时向 `gpt-5.5` 输入 24,060 个，读文件时 16,802 个 |

时间都是在一台 Windows 11 机器上测的。`up.ps1` 的时间大部分花在 Azure CLI 调用、模板部署和下载运行时上，这几项的耗时会有波动。

费用，按 2026-12-01 读到的标价。sandbox 运行期间按秒计费：[Azure Container Apps 定价页](https://azure.microsoft.com/en-us/pricing/details/container-apps/)写的是 “Azure Container Apps Express and Sandboxes follow the same pay-per-second pricing as Consumption Plan”，即 Express 和 Sandboxes 与 Consumption 计划一样按秒计费；在 Sweden Central（Azure Retail Prices API 里的 `swedencentral`），Consumption 计划的活动用量是每 vCPU 秒 $0.000024、每 GiB 秒 $0.000003。所以本仓库这个 1 核、2 GiB 的 sandbox 运行时每小时 $0.108，停止期间不产生计算费用。定价页给出的 Consumption 价格是扣除每个订阅每月 180,000 vCPU 秒和 360,000 GiB 秒免费额度之后的价格，但没有说这份额度是否适用于 sandbox。价目表里还有两个 sandbox 的存储计量项，Hot Storage 每 GiB 每月 $0.12，Cold Storage 每 GiB 每月 $0.023；本仓库的 sandbox 在这两项上实际被收了多少，没有测。模型按 [Azure OpenAI 定价页](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/)的价格按 token 计费；一轮的 token 数见上表，跑一次 `tools/caps.ps1`，harness 各轮用了 `gpt-5.5` 的 213,321 个输入 token 和 `gpt-4.1-mini` 的 8,427 个，不含评估器调用评分模型的用量。LangGraph agent 和 harness 都在你的机器上运行，不增加 Azure 计算费用。由 Foundry 托管 harness 时，Foundry 从 2026 年 12 月 1 日起对 harness 的 sandbox 按每 vCPU 小时 $0.0994、每 GiB 小时 $0.0118 计费（[Foundry 博客](https://devblogs.microsoft.com/foundry/microsoft-copilot-harness-in-foundry/)）。sandbox 的 CPU 和内存由 Foundry 决定，脚本没有读取，所以那种接法一轮的计算费用没有算。

### 三种接法怎么选

配套仓库 [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/) 把同样两种 agent 反过来接：Microsoft Foundry 运行 harness，由 harness 主导这一轮，LangGraph agent 是一个独立的服务，挂在 Agent2Agent（A2A）端点后面，由 harness 调用。第三列是本仓库里由 Foundry 托管 harness 的变体（[第 8 步](#8-可选让-microsoft-foundry-托管-harness)）：和这里一样由 LangGraph agent 主导，harness 由 Foundry 托管。

| 问题 | Foundry 运行 harness，LangGraph 走 A2A（配套仓库） | LangGraph 主导，harness 在它的进程里，shell 在你的 sandbox 里（本仓库） | LangGraph 主导，harness 由 Foundry 托管（本仓库第 8 步） |
|---|---|---|---|
| 哪个 agent 主导这一轮 | harness：基于 Microsoft Copilot harness 的 Foundry prompt agent，公开预览；它把 LangGraph agent 当作工具调用 | LangGraph agent，在你的 Python 进程里；它把 harness 当作工具，在同一个进程里调用 | LangGraph agent，在你的 Python 进程里；它把 harness agent 当作工具调用 |
| harness 在哪里运行，它的 shell 和文件在哪里 | 两者都由 Foundry 运行，在微软管理的、每个对话一个的 sandbox 里 | harness 在你的进程里；它的 shell 和文件在你的 Azure Container Apps sandbox 里，受你的出口策略约束 | 两者都由 Foundry 运行，在微软管理的、每个对话一个的 sandbox 里；本仓库没有给它设置网络规则（[结果 7](#结果-7同一个-langgraph-agent改用-microsoft-foundry-托管的-harness)） |
| LangGraph agent 在哪里运行 | 它自己的 container app，在 A2A 1.0 端点后面 | 你的应用在哪里运行就在哪里；这里是你的机器 | 你的应用在哪里运行就在哪里；这里是你的机器 |
| 什么跨过网络边界，靠什么保护 | 两个 agent 之间的调用：HTTPS 访问 A2A 端点，带一个保存在 Foundry 项目连接里的 bearer 密钥 | 每条 shell 命令和每次读文件：经 sandbox 数据面，用你的 Microsoft Entra 登录身份和你在 sandbox group 上的角色；不开端口，没有密钥 | 两个 agent 之间的调用：HTTPS 访问你 Foundry 项目里 harness agent 的端点，用你的 Microsoft Entra 登录身份和 Foundry User 角色；没有密钥 |
| 一轮里边界带来的时间 | A2A 调用上约 256 ms：调用共 2.47 s，其中 2,214 ms 在 LangGraph agent 里 | 两个 agent 之间的调用不跨任何边界；启动 harness 用了 2.55 s，唯一的一条命令在 sandbox 里用了 0.3 s | 分不开：调用和 harness 干活是同一个 HTTPS 请求，合计 14.63 s；harness 的第一个事件在 6.77 s 后到达 |
| 状态 | Microsoft Copilot harness 是[预览版](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness)，没有服务级别协议，微软不建议用于生产负载；使用 A2A 协议 1.0 的 [A2A 工具](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/agent-to-agent)已正式发布 | Azure Container Apps Sandboxes 自 Ignite 2026 起正式发布（[BRK448](https://ignite.microsoft.com/en-US/sessions/BRK448)）；`microsoft-copilot-sdk` 2.0.1 在包元数据里声明 “Development Status :: 3 - Alpha”，`azure-containerapps-sandbox` 1.0.0b1 声明 “Development Status :: 4 - Beta” | Microsoft Copilot harness 是预览版，同第一列；`tools/foundry.py` 用的是 `azure-ai-projects` 2.11.0 |
| 模型 token 之外计费的计算资源 | 从 2026 年 12 月 1 日起 harness 的 sandbox：每 vCPU 小时 $0.0994、每 GiB 小时 $0.0118（[Foundry 博客](https://devblogs.microsoft.com/foundry/microsoft-copilot-harness-in-foundry/)）；LangGraph agent 的 container app 在副本运行期间计费 | 你的 sandbox 运行期间：每 vCPU 小时 $0.0864、每 GiB 小时 $0.0108，即 Consumption 计划的按秒价格（[耗时与费用](#耗时与费用)）；LangGraph agent 和 harness 在哪里运行就在哪里计费 | harness 的 sandbox，价格同第一列；LangGraph agent 在哪里运行就在哪里计费 |
| 区域 | 提供 Microsoft Copilot harness 和两个模型的区域；在 Sweden Central 测试 | 提供 sandbox group 和两个模型的区域；`up.ps1` 在创建任何资源之前检查这两点；在 Sweden Central 测试 | 提供 Microsoft Copilot harness 和两个模型的区域；`infra/foundry/up.ps1` 在创建任何资源之前检查这两点；在 Sweden Central 测试 |
| 你要运维什么 | container app 和密钥 | sandbox 和它的出口策略，以及运行 LangGraph agent 和 harness 的机器 | Foundry 资源和 harness agent 的定义，以及运行 LangGraph agent 的机器 |
| 适合什么情况 | 该由 harness 主导，LangGraph agent 已经作为服务在运行，或者有多个调用方共用它 | 你的 LangGraph 应用自己掌握规划、状态和 harness，只需要把 harness 的 shell 和文件隔离出去 | 同第二列，并且希望由 Foundry 运行 harness 和它的 sandbox |

表里的时间都是单轮，各自在一套独立的部署里测得。它们说明边界的开销有多大，不是几种接法的性能对比。

微软的建议：Microsoft Agent Framework 的页面 [Agent-to-Agent (A2A)](https://learn.microsoft.com/en-us/agent-framework/journey/agent-to-agent) 写的是 “If your agents all live in the same process and are maintained by the same team, agents as tools is simpler and has less overhead. A2A adds value when you cross a process, service, or organizational boundary.”，意思是 agent 都在同一个进程里、由同一个团队维护时，把 agent 当工具更简单、开销更小；跨进程、跨服务或跨组织时 A2A 才有价值。这种接法里两个 agent 在同一个进程里，harness 是 LangGraph agent 的一个工具。下面 BRK277 这场的幻灯片说了该隔离什么：“Keep the agent shared, and send only its shell and file commands to a sandbox you can throw away”（第 19 页），即 agent 共用，只把它的 shell 和文件命令发到一个可以随时丢弃的 sandbox。我们没有找到微软对这张表里几种接法做排序的页面；第三种接法什么时候该选，微软讲 harness 的页面有说明，引用在[结果 7](#结果-7同一个-langgraph-agent改用-microsoft-foundry-托管的-harness)。

#### 微软对这种接法的画法和样例

<img src="images/official_ignite_brk277_direct_drive.png" width="900" alt="Microsoft Ignite 2026 分会场 BRK277 的第 20 页幻灯片，标题 Direct drive: the agent works the sandbox。从左到右：YOUR APP，内有 Your tools；一个 GATEWAY；一个 SHARED RUNTIME，内有一个 Coordinator 和两个 Sub-agent；一个 HANDS SANDBOX，内有 Shell, files: bash, edit, view，标着 No agent 和 No model calls。下面：GAINS，Sub-agents share or own sandboxes，Your planner, isolated hands。COSTS，Sandbox output enters context，One worker environment。">

微软怎么画这种模式：Microsoft Ignite 2026 分会场 [BRK277, Hack the harness: Copilot SDK agents from prototype to production](https://ignite.microsoft.com/en-US/sessions/BRK277) 的第 20 页幻灯片 “Direct drive: the agent works the sandbox”，取自这场的公开幻灯片，整页原样展示。agent 的循环在一个共享的运行时里；HANDS SANDBOX 里只有 shell 和文件，没有 agent，也不调用模型。本仓库实现的是去掉网关之后的这张图：YOUR APP 是 LangGraph agent Deal Desk 和它的工具（[`agent/graph.py`](agent/graph.py)）；共享运行时是 LangGraph agent 进程里的 Copilot 运行时，coordinator 是 [`harness/harness.py`](harness/harness.py) 里的 harness，它的子 agent 在[结果 6](#结果-6按微软幻灯片的五组能力看-harness-在这套环境里能做什么)里共用一个 sandbox；HANDS SANDBOX 是你的 Azure Container Apps sandbox，只有 `bash`，因为读文件由 LangGraph agent 自己来。幻灯片上的代价 “Sandbox output enters context”（sandbox 的输出会进入上下文），正是结果 6 的压缩测试所展示的：命令打印的每个字节都进入 harness 的上下文。

微软给这种模式的示例是 BRK277 这场的仓库 [patniko/managed-copilot-sdk](https://github.com/patniko/managed-copilot-sdk)（幻灯片第 28 页给出了链接）里的第 13 个演练 [Your own harness](https://github.com/patniko/managed-copilot-sdk/tree/f8b4e427a23b7c142a6ee303fd83efb60fefedef/walkthroughs/13-your-own-harness)。它的 README 开头写的是：“Your app already runs the agent loop: its own planning, its own sub-agents. It wants their hands somewhere isolated, not on your servers.”，意思是你的应用已经自己跑着 agent 循环，有自己的规划和子 agent，想把它们的手放到一个隔离的地方，而不是你的服务器上。它给应用进程里一个标准的 Copilot 客户端提供 `bash`、`view`、`create` 和 `edit` 四个工具，这些工具替换同名的内置工具（`overridesBuiltInTool`），在那个仓库自己平台上一个只有工作目录的 sandbox 里执行，用 TypeScript 写成；在提交 `f8b4e42` 时，那个仓库的 README 称自己是 “a working reference implementation, not a supported product”，即一个能运行的参考实现，不是受支持的产品。本仓库沿用同样的设计，改了四点：用 Python 写；sandbox 是 Azure Container Apps sandbox，经 `azure-containerapps-sandbox` 通过它的数据面访问；模型是你自己 Foundry 资源上的部署，经 SDK 的 BYOK provider 用你的 Microsoft Entra 令牌访问；应用是一个把 harness 当作工具调用的 LangGraph agent。A2A 接法参照的是微软 Ignite 2026 动手实验 [LAB667](https://github.com/microsoft/ignite26-LAB667/tree/56c0a42cabdb53b16c52947ea515cc48ff4dfaf9) 里的 Agent42 示例。

### 操作步骤

下面的步骤在你自己的订阅里部署上面这套环境，并运行同样的检查和测试。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的机器 | 获取代码，登录 Azure，运行离线测试 | `git clone`、`az login`、`pytest` | 3 min |
| 2 | 你的机器、Azure | 创建资源和 sandbox，锁住它的出口，准备带 Copilot 运行时的 Python 环境 | `./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral` | 4.1 min |
| 3 | 你的机器、sandbox | 检查部署 | `./infra/verify.ps1 -ResourceGroup rg-harness-sandbox`，再加 `-Full` | 23 s；加 `-Full` 67 s |
| 4 | 你的机器、sandbox | 向 LangGraph agent 提问，查看状态，停止和恢复 | `./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "..."` | 每个问题几秒 |
| 5 | 你的机器、sandbox | 按结果 6 的五组能力测试 harness | `./tools/caps.ps1 -ResourceGroup rg-harness-sandbox` | 11.4 min |
| 6 | 你的机器、sandbox | 换成你自己的图，放行其他主机，换模型 | 改 `agent/graph.py`，再运行一次 `./infra/up.ps1` | 1.7 到 1.9 min |
| 7 | 你的机器、Azure | 全部删除 | `./infra/down.ps1 -ResourceGroup rg-harness-sandbox` | 几分钟 |
| 8 | 你的机器、Azure | 可选：让 Microsoft Foundry 托管 harness | `./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral` | 4.4 min |

命令里的资源组名是 `rg-harness-sandbox`；只要每条命令用同一个名字，叫什么都行。第 8 步用自己的资源组 `rg-harness-foundry`，这样删掉一种接法不影响另一种。时间都是在一台 Windows 11 机器上测的；第 6 步的两个时间是在同一套部署上运行两次的结果。

前提条件：

- **角色。** 订阅的 Owner，或者 Contributor 加 Role Based Access Control Administrator：模板要分配两个角色。
- **区域。** 提供 Azure Container Apps Sandboxes、并且两个模型都能以 Global Standard 部署的区域。`up.ps1` 在创建任何资源之前会检查。在 Sweden Central 测试过。
- **配额。** `gpt-5.5`（每分钟 200K token）和 `gpt-4.1-mini`（每分钟 20K token），Global Standard。`up.ps1` 会检查可用配额；用 `-HarnessCapacity` 和 `-AgentCapacity` 改数量。
- **工具。** PowerShell 7.3 或更高版本、带 Bicep 的 Azure CLI、Python 3.13 或更高版本、Git。测试用的是 Windows 11 Professional, build 26300 上的 PowerShell 7.6.10、Azure CLI 2.91.0、Bicep CLI 0.49.2、Python 3.13.17 和 Git 2.56.0。脚本也按 macOS 和 Linux 写了，但没有在上面运行过。
- **网络和包索引。** 第 2 步从 GitHub 下载一次 Copilot 运行时（用 SDK 自己的 `download-runtime` 命令），所以你的机器要能访问 `github.com`。`tools/requirements.txt` 固定了 `microsoft-copilot-sdk` 2.0.1 和 `azure-containerapps-sandbox` 1.0.0b1；需要 Python 3.13 就是因为后者。如果你的包索引里没有它们，在第 2 步之前把 `PIP_INDEX_URL` 设为 `https://pypi.org/simple`。

#### 1. 获取代码并登录

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
az login
az account set --subscription "<subscription name or ID>"
```

之后 `az account show --query name -o tsv` 会打印你选的订阅。后面每条命令都在这个目录里、用 PowerShell 7（`pwsh`）运行。

离线测试不需要访问 Azure：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

最后一条命令打印 `71 passed in <n>s`；每个测试检查什么见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

#### 2. 部署

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral
```

输出示例（名字、时间、配额和 sandbox ID 在你的部署里会不同）：

```text
[12:06:29] 1/7 preflight: Azure CLI, sign-in, providers, sandbox groups, models and quota, Python
   subscription <subscription name> (<subscription ID>)
   deploying account <your account> (User)
   sandbox groups (Microsoft.App/sandboxGroups) are offered in swedencentral
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 200K tokens/min free, 200K needed
   gpt-4.1-mini 2025-04-14 Global Standard in swedencentral: 14517K tokens/min free, 20K needed
[12:07:05] 2/7 Python environment for the LangGraph agent, the Copilot harness and tools/, and the Copilot runtime
   creating it (first run only)
   ~/.copilot-harness-sandbox/rg-harness-sandbox/venv
   Downloading Copilot runtime v1.0.114...
   Runtime cached at: %LOCALAPPDATA%\copilot-sdk\cli\1.0.114\prebuilds\win32-x64\copilot.exe
   Downloading in-process (FFI) runtime library...
   Runtime library cached at: %LOCALAPPDATA%\copilot-sdk\cli\1.0.114\prebuilds\win32-x64\runtime.node
[12:08:44] 3/7 resource group rg-harness-sandbox
   created in swedencentral
[12:08:50] 4/7 Azure resources (infra/main.bicep): Foundry resource and models, sandbox group, your roles
   Foundry resource harnesssbx-ai-<hash> with gpt-5.5 and gpt-4.1-mini; sandbox group harnesssbx-sandboxes
[12:10:10] 5/7 sandbox: create it (nothing is installed in it)
   sandbox <sandbox id>: Running after 2.83 s (disk ubuntu, cpu 1000m, memory 2048Mi, auto-suspend after 3600 s idle); nothing is installed in it
[12:10:14] 6/7 egress policy: default Deny; allowed: no host
   default Deny, allowed no host, traffic inspection Full, enforcement Enforced
[12:10:17] 7/7 first model calls with your sign-in: the harness here (gpt-5.5) with one command in the sandbox, the LangGraph agent (gpt-4.1-mini)
   harness in this process (pid <pid>): answer 'Linux 6.12.115-adc.6' in 5.44 s, 2 call(s) to gpt-5.5 with your sign-in, 5652 input tokens; its command ran in the sandbox in 1.93 s; Copilot runtime started in 0.67 s
   LangGraph agent's model: answer 'OK' in 2.98 s, 1 call to gpt-4.1-mini with your sign-in, 14 input tokens

The LangGraph agent and the Copilot harness run here; the harness's commands run in the sandbox with egress locked
  Agent     agent/graph.py on this machine, with gpt-4.1-mini and your sign-in; conversations in ~/.copilot-harness-sandbox/rg-harness-sandbox/langgraph.sqlite
  Harness   harness/harness.py in the agent's process, with gpt-5.5 and your sign-in; sessions in ~/.copilot-harness-sandbox/rg-harness-sandbox/copilot
  Sandbox   <sandbox id> in group harnesssbx-sandboxes (swedencentral): runs the harness's shell commands
  Egress    default Deny; allowed: no host
  Check     ./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
  Ask       ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  Remove    ./infra/down.ps1 -ResourceGroup rg-harness-sandbox
  The sandbox suspends itself after 3600 s without activity; the models bill per token.
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/up-20261202-120629.json (PASS)
```

部署之后有这些资源：

| 资源 | 名字 | 用途 |
|---|---|---|
| Foundry 资源 | `harnesssbx-ai-<hash>` | 两个模型部署；密钥关闭 |
| 模型部署 | `gpt-5.5`，Global Standard，每分钟 200K token | harness 的模型 |
| 模型部署 | `gpt-4.1-mini`，Global Standard，每分钟 20K token | LangGraph agent 的模型 |
| sandbox group | `harnesssbx-sandboxes`，没有托管标识 | 存放 sandbox |
| 给你的角色分配 | Foundry 资源上的 Foundry User；sandbox group 上的 Container Apps SandboxGroup Data Owner | 调用两个模型；数据面：创建和操作 sandbox、执行命令、读文件、设置出口策略 |
| sandbox | 一个，ID 由平台决定 | 1 核、2 GiB，磁盘镜像 `ubuntu`，什么都没装；空闲 3,600 s 后自行挂起 |

在 sandbox 里，每个对话有一个工作目录 `/root/work/ws_<time>`；能力测试用各自的目录。在你的机器上，`up.ps1` 只写 `~/.copilot-harness-sandbox/rg-harness-sandbox/`，从不写进仓库；SDK 把 Copilot 运行时放在它的缓存目录里，Windows 上是 `%LOCALAPPDATA%\copilot-sdk\cli\1.0.114`（Linux 上是 `~/.cache/copilot-sdk/cli/1.0.114`；用 `COPILOT_CLI_EXTRACT_DIR` 可以指定别的目录）：

| 状态目录里的文件或目录 | 内容 |
|---|---|
| `outputs.json`、`sandbox.json` | 部署的名字和端点、sandbox ID；其他脚本读它们 |
| `langgraph.sqlite`、`conversation.json` | LangGraph agent 的 thread；当前对话：thread、harness 会话、工作目录、轮数 |
| `copilot/` | harness 的会话，由 Copilot 运行时保存；之后的进程从这里接上会话 |
| `harness-cwd/` | 运行时在你机器上的工作目录；它一直是空的，不空时会有检查失败 |
| `up-<time>.json`、`verify-<time>.json`、`down-<time>.json` | 每个脚本的回执：状态，以及各步或各项检查 |
| `verify-checks-<time>.json`、`records/`、`turns/` | 各项检查，以及每一轮的完整记录 |
| `caps/` | `tools/caps.ps1`（第 5 步）的记录、评估和回执 |
| `venv/` | LangGraph agent、harness 和 `tools/` 的 Python 环境 |
| `az-stderr.txt` | 上一次 Azure CLI 调用的警告和错误 |

任何时候都可以用同一个资源组再运行 `up.ps1`：资源、Python 环境、运行时和 sandbox 都保留，出口策略按 `-AllowHost` 重新设置。不上传任何东西：`agent/` 和 `harness/` 都在你的机器上运行。

| `up.ps1` 的参数 | 默认值 | 含义 |
|---|---|---|
| `-ResourceGroup` | 必填 | 要创建或复用的资源组；也是状态目录的名字 |
| `-Location` | `swedencentral` | 所有资源的区域 |
| `-Subscription` | Azure CLI 当前的订阅 | 订阅名或 ID |
| `-NamePrefix` | `harnesssbx` | 资源名前缀，3 到 10 个小写字母和数字 |
| `-HarnessModel`、`-HarnessModelVersion`、`-HarnessCapacity` | `gpt-5.5`、`2026-04-24`、`200` | harness 的模型部署；容量单位是每分钟千 token |
| `-AgentModel`、`-AgentModelVersion`、`-AgentCapacity` | `gpt-4.1-mini`、`2025-04-14`、`20` | LangGraph agent 的模型部署 |
| `-AllowHost` | 无 | sandbox 里的命令可以访问的主机 |
| `-SandboxCpu`、`-SandboxMemory` | `1000m`、`2048Mi` | sandbox 的规格 |
| `-AutoSuspendSeconds` | `3600` | 空闲多久后平台挂起 sandbox |
| `-Python` | Windows 上是 `python`，其他系统是 `python3` | 给 LangGraph agent、harness 和 `tools/` 用的 Python 3.13 或更高版本 |
| `-StateDir` | `~/.copilot-harness-sandbox/<resource group>` | 状态目录的位置 |

#### 3. 检查

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

输出示例：

```text
sandbox group harnesssbx-sandboxes in rg-harness-sandbox (swedencentral)
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the hosts you listed are allowed (none by default): default Deny, allowed no host, traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 403
PASS the model endpoint, which both agents call from your machine, is refused from inside the sandbox: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 403
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 14.28 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3563 input and 222 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.09 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 7.75 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>, 2 call(s) to gpt-5.5
PASS the harness used only its bash tool, and every command it ran went to the sandbox: harness tools ['bash']; 1 approved command(s), 1 sent to the sandbox taking 0.31 s in all
PASS the LangGraph agent read the file back from the sandbox: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS the harness printed the file with its shell in the sandbox: 1 command(s) whose output shows both rows: cat > mdf_fx.csv <<'EOF' currency,rate,amount,rate_date USD,1.0907,1308840.00,2026-12-01 CNY,7.2691,8722920.00,2026-12-0
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS answer states the rate date and the source: dates ['2026-12-01']
PASS no command of the harness ran on your machine, and it left no file there: 0 shell event(s) of the Copilot runtime; files in its working folder on your machine: []
VERIFY=PASS checks=15 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121659.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261202-121659.json (PASS, 15 checks)
```

只有每项检查都通过，脚本才以 0 退出，并把 `verify-<time>.json` 写进状态目录；每项检查的通过条件见 [docs/TESTING_CN.md](docs/TESTING_CN.md#infraverifyps1-的检查)。`-Full` 加上[结果 4](#结果-4访问其他主机的请求有两层拦截)的拦截请求和[结果 5](#结果-5sandbox-停止恢复换一个进程之后对话都接着进行)的对话，共 26 项检查；它会停止并恢复 sandbox，并开始一个新对话：

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox -Full
```

#### 4. 使用

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
```

输出示例，第三个问题用中文问：

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
conversation <thread id>, message 1 of the LangGraph thread: a new conversation (--new)
EUR 5,000 converts to JPY 871,850.00 at the latest ECB reference rate on 2026-12-01. The source is the European Central Bank reference rate.
3.49 s; LangGraph agent: 2 call(s) to gpt-4.1-mini, 1316 input and 65 output tokens; tools: convert_amount 0.1 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
conversation <thread id>, message 5 of the LangGraph thread: the conversation continues: turn 2
The file jpy.csv contains:
currency,rate,amount,rate_date
JPY,174.37,871850.00,2026-12-01
Let me know if you need anything else.
11.91 s; LangGraph agent: 3 call(s) to gpt-4.1-mini, 2579 input and 128 output tokens; tools: ask_harness 6.65 s, read_sandbox_file 0.28 s
   harness turn 1 in this process (<pid>): 4.16 s, 2 call(s) to gpt-5.5, 5797 input tokens; tools ['bash']
   commands in the sandbox: 1, 0.3 s in all
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
conversation <thread id>, message 11 of the LangGraph thread: the conversation continues: turn 3
刚才换算的结果是871,850.00日元。
结果已保存到文件jpy.csv中。
2.44 s; LangGraph agent: 1 call(s) to gpt-4.1-mini, 999 input and 27 output tokens; tools: none
```

每次 `ask` 都是 LangGraph agent 在一个新的 Python 进程里跑一轮；`ask --new` 开始一个新对话，输出的第一行说明对话是不是接着上一轮。第一个问题不需要 harness：LangGraph agent 用自己的汇率工具回答，harness 不会启动。第二个问题把文件交给 harness，harness 在这一轮第一次调用 `ask_harness` 时在进程里启动，之后 LangGraph agent 把文件读回。第三个问题用中文、不用工具，问前两轮的内容，由 LangGraph thread 回答。每一轮的完整记录（LangGraph agent 的工具调用和 token，以及每个 harness 轮次的工具调用、命令、token 和权限请求）保存在状态目录的 `turns/` 下。其他命令：

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status    # sandbox state, open ports, egress policy, the current conversation
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress    # hosts in the egress decision log, allowed and denied
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop      # suspend now; compute billing stops
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox resume    # or just ask: every ask resumes the sandbox first
```

`stop`、sandbox 停止期间的 `status`，以及下一个问题的输出示例；下一个问题会先恢复 sandbox，再在一个新进程里把两边的对话接着进行：

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop
sandbox <sandbox id>: Running -> Stopped in 2.29 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Stopped; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed no host, enforcement Enforced
conversation on this machine: LangGraph thread <thread id>, harness session <session id>, 3 turn(s), workspace /root/work/ws_<time> in the sandbox, last answered 2026-12-02T04:19:04.789+00:00
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Ask the harness, without running any command, which files it has written in this conversation."
conversation <thread id>, message 13 of the LangGraph thread: the conversation continues: turn 4
The harness has written one file in this conversation: jpy.csv.
8.07 s; LangGraph agent: 2 call(s) to gpt-4.1-mini, 2146 input and 45 output tokens; tools: ask_harness 4.87 s
   harness turn 1 in this process (<pid>): 2.25 s, 1 call(s) to gpt-5.5, 3029 input tokens; tools []
```

#### 5. 测试 harness 能做什么

```powershell
./tools/caps.ps1 -ResourceGroup rg-harness-sandbox
```

脚本先把 `tools/requirements-caps.txt` 装进部署的 Python 环境（测试用的 MCP server 需要 `mcp`，评估器需要 `azure-ai-evaluation`，故障代理需要 `aiohttp`），然后依次运行[结果 6](#结果-6按微软幻灯片的五组能力看-harness-在这套环境里能做什么)的各个测试，最后运行评估器并汇总。每个测试在一个新进程里启动自己的 harness，有自己的会话和工作目录；`stopped` 测试会停止并恢复 sandbox。输出的结尾：

```text
summary: the latest record of each test
Model routing        models                   PASS    5/5 checks, turns [4.41, 3.65] s
Model routing        subagents                PASS    5/5 checks, turns [16.61] s
Tool routing         tools                    PASS    8/8 checks, turns [6.95, 6.77, 3.59, 4.7] s
Context and memory   compaction               PASS    5/5 checks, turns [5.93, 12.32, 3.89, 13.42, 1.35] s
Context and memory   resume                   PASS    3/3 checks, turns [5.04, 4.56] s
Context and memory   steering                 PASS    3/3 checks, turns [11.77] s
Limits and recovery  toolfail_moved           PASS    3/3 checks, turns [22.18] s
Limits and recovery  toolfail_renamed         PASS    3/3 checks, turns [16.94] s
Limits and recovery  stopped                  PASS    3/3 checks, turns [4.04, 5.34] s
Limits and recovery  faults_429x2             PASS    1/1 checks, turns [6.81] s
Limits and recovery  faults_500x40            PASS    2/2 checks, turns [16.13] s
Limits and recovery  faults_500x8-hookretry   PASS    2/2 checks, turns [16.59] s
Telemetry and evals  otel                     PASS    4/4 checks, turns [5.29] s
Telemetry and evals  evals                    PASS    {"intent_resolution": {"pass": 17, "fail": 3, "skipped": 0, "error": 0}, "task_adherence": {"pass": 20, "fail": 0, "skipped": 0, "error": 0}, "tool_call_accuracy": {"pass": 17, "fail": 2, "skipped": 1, "error": 0}}
model usage: {"gpt-5.5": {"calls": 55, "input_tokens": 213321, "output_tokens": 2917}, "gpt-4.1-mini": {"calls": 8, "input_tokens": 8427, "output_tokens": 172}}
CAPS_SUMMARY=PASS not_passed=[] file=~/.copilot-harness-sandbox/rg-harness-sandbox/caps/summary_20261202-050048.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/caps/caps-run-20261202-124924.json (PASS, 14 runs, 0 not passed)
```

只有每个测试和评估都通过，脚本才以 0 退出，并把 `caps-run-<time>.json` 写进状态目录的 `caps/`，旁边是每个测试的记录；最后一行里的 runs 数的是 `caps.py` 和 `evals.py` 的调用次数。`-Test models, tools` 只运行部分测试。测试会调用两个模型：一次运行里，harness 各轮用了 `gpt-5.5` 的 213,321 个输入 token 和 `gpt-4.1-mini` 的 8,427 个；评估器调用评分模型 `gpt-4.1-mini` 的用量另算，不在这个数里。评估器的调用超过评分模型部署的每分钟 token 上限时，部署返回 HTTP 429，评估器会重试。`tools` 测试的网页抓取是从你的机器上读一个 Learn 页面。每项检查见 [docs/TESTING_CN.md](docs/TESTING_CN.md#toolscapsps1-的检查)。

#### 6. 修改：换成你自己的图、放行其他主机、换模型

- **你自己的 LangGraph agent。** 替换 [`agent/graph.py`](agent/graph.py)，保留函数 `build_graph(model, ask_harness, read_file, checkpointer)`，它返回一个编译好的图，输入是 `{"messages": [...]}`；`ask_harness(task)` 调用 harness，`read_file(name)` 读工作目录里的一个文件。你的图需要的包写进 `tools/requirements.txt`；你的图的工具在你的机器上运行，不需要改出口策略。同一个文件也能配合 Foundry 托管的 harness 运行（[第 8 步](#8-可选让-microsoft-foundry-托管-harness)），那时由 [`tools/foundry.py`](tools/foundry.py) 提供这两个调用，包写进 `tools/requirements-foundry.txt`。
- **harness 能做什么。** 它的指令和唯一的工具在 [`harness/harness.py`](harness/harness.py) 里，权限规则在 [`harness/policy.py`](harness/policy.py) 里。它的命令必须访问的主机写进 `-AllowHost`，例如 `-AllowHost api.contoso.com`。
- **其他模型。** 用 `-HarnessModel` 和 `-AgentModel` 及其版本参数。只测试过两个默认模型。

然后用同一个资源组再做第 2 步，再做第 3 步：

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral -AllowHost api.contoso.com
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

`up.ps1` 保留部署，把策略设成新的主机列表；你改过的代码从下一次 `ask` 起生效，因为 LangGraph agent 和 harness 随每个进程启动。`verify.ps1` 对这一轮的检查针对的是 Deal Desk 的问题和文件；换成你自己的图时，相应地修改 [`tools/checks.py`](tools/checks.py) 和 [`tools/sbx.py`](tools/sbx.py) 里的默认问题。

#### 7. 删除

```powershell
./infra/down.ps1 -ResourceGroup rg-harness-sandbox -Preview
./infra/down.ps1 -ResourceGroup rg-harness-sandbox
```

`-Preview` 列出会删除什么，什么都不删：

```text
would delete resource group rg-harness-sandbox with 2 resource(s):
   Microsoft.App/sandboxGroups  harnesssbx-sandboxes
   Microsoft.CognitiveServices/accounts  harnesssbx-ai-<hash>
would purge the soft-deleted Foundry resource harnesssbx-ai-<hash> (swedencentral)
preview only: nothing was deleted
```

不加 `-Preview` 时，脚本要求你输入资源组的名字（`-Yes` 跳过这一问），删除资源组和其中的 sandbox，清除软删除的 Foundry 资源，让它的名字和配额重新可用，确认什么都没留下，并写出 `down-<time>.json`。状态目录里的回执、记录、`langgraph.sqlite` 和 harness 的会话都保留，SDK 缓存目录里的 Copilot 运行时也保留。

#### 8. 可选：让 Microsoft Foundry 托管 harness

[结果 7](#结果-7同一个-langgraph-agent改用-microsoft-foundry-托管的-harness)里的变体：同一个 LangGraph agent 在你的机器上，harness 是 Foundry 项目里的一个 prompt agent，由 Foundry 运行。它不需要 sandbox group，你的机器上不需要 Copilot 运行时，也不需要 Python 3.13，但需要一个提供 Microsoft Copilot harness（预览版）的区域。它用自己的资源组：

| 顺序 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|
| 8a | 创建带一个项目和两个模型的 Foundry 资源、harness agent，以及 LangGraph agent 的 Python 环境 | `./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral` | 4.4 min；在同一套部署上再运行 1.7 到 2.2 min |
| 8b | 检查 | `./infra/foundry/verify.ps1 -ResourceGroup rg-harness-foundry` | 51.5 s |
| 8c | 向 LangGraph agent 提问 | `./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "..."` | 每个问题几秒 |
| 8d | 删除 | `./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry` | 几分钟 |

前提条件：[操作步骤](#操作步骤)里列的角色、配额和工具，只是 Python 3.10 或更高版本即可，不必 3.13；模板只分配一个角色。区域必须在微软的[提供 Microsoft Copilot harness 的区域列表](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview)里；`up.ps1` 在创建任何资源之前检查区域、模型和可用配额。在新资源组里运行 8a 的输出：

```text
[22:22:15] 1/6 preflight: Azure CLI, sign-in, provider, harness region, models and quota, Python
   subscription <subscription name> (<subscription ID>)
   deploying account <your account> (User)
   the Microsoft Copilot harness is offered in swedencentral
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 400K tokens/min free, 200K needed
   gpt-4.1-mini 2025-04-14 Global Standard in swedencentral: 14537K tokens/min free, 20K needed
[22:22:52] 2/6 Python environment for the LangGraph agent and tools/foundry.py
   creating it (first run only)
   ~/.copilot-harness-foundry/rg-harness-foundry/venv
[22:24:16] 3/6 resource group rg-harness-foundry
   created in swedencentral
[22:24:22] 4/6 Azure resources (infra/foundry/main.bicep): Foundry resource with a project and the two models, your role
   Foundry resource harnessfdy-ai-<hash> with project harness, gpt-5.5 and gpt-4.1-mini
[22:25:36] 5/6 harness agent copilot-harness in project harness: Microsoft Copilot harness, gpt-5.5, no tool of its own, web and subagents off
   harness agent copilot-harness, version 1: model gpt-5.5, harness microsoft_copilot_preview, other tools [], built-in tools off ['subagents', 'web']
[22:26:24] 6/6 first calls: the harness agent (gpt-5.5) and the LangGraph agent here (gpt-4.1-mini)
   harness hosted by Foundry: answer 'OK' in 3.26 s from copilot-harness version 1, gpt-5.5, 7744 input tokens
   LangGraph agent on this machine: answer 'OK' in 3.57 s, 1 call to gpt-4.1-mini with your Microsoft Entra sign-in, 14 input tokens

Foundry hosts the harness; the LangGraph agent runs here and calls it
  Agent     agent/graph.py on this machine, with gpt-4.1-mini and your sign-in; conversations in ~/.copilot-harness-foundry/rg-harness-foundry/langgraph.sqlite
  Harness   agent copilot-harness version 1 in project harness of harnessfdy-ai-<hash> (swedencentral), with gpt-5.5
  Check     ./infra/foundry/verify.ps1 -ResourceGroup rg-harness-foundry
  Ask       ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  Remove    ./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry
  Foundry bills the harness by the vCPU-hours and GiB-hours of its sandbox, the models per token.
receipt: ~/.copilot-harness-foundry/rg-harness-foundry/up-20261201-222215.json (PASS)
```

`up.ps1` 创建的内容：

| 内容 | 名字 | 原因 |
|---|---|---|
| Foundry 资源（`Microsoft.CognitiveServices/accounts`，kind `AIServices`） | `harnessfdy-ai-<hash>` | 存放项目和模型部署；密钥关闭，所以每个调用方都用 Microsoft Entra ID 登录 |
| Foundry 项目 | `harness` | 存放 harness agent |
| 模型部署，Global Standard | `gpt-5.5`（每分钟 200K token）和 `gpt-4.1-mini`（20K） | harness 的模型和 LangGraph agent 的模型 |
| 角色分配 | 你在 Foundry 资源上的 Foundry User | 你创建并调用 harness agent，LangGraph agent 用你的登录身份调用它的模型 |
| harness agent，通过 Foundry API 创建 | `copilot-harness`，基于 Microsoft Copilot harness 的 prompt agent | 模型 `gpt-5.5`，没有自己的工具；五个内置工具里 web 和 subagents 关闭，文件读、文件写和 shell 保持打开 |

本地状态写到 `~/.copilot-harness-foundry/<resource group>`：`outputs.json`、`agent.json`、每次运行的回执、`langgraph.sqlite` 里 LangGraph agent 的对话，以及 Python 环境。除了第 2 步的模型参数和 `-Python`，`up.ps1` 还接受 `-NamePrefix`（默认 `harnessfdy`）、`-ProjectName`（默认 `harness`）和 `-HarnessAgent`（默认 `copilot-harness`）。

`tools/foundry.ps1` 的用法和第 4 步的 `tools/sbx.ps1` 一样：`ask` 接着当前对话，`ask --new` 开始一个新对话，`egress` 就是结果 7 的那项检查。三个问题；第二个让 harness 写文件，第三个用中文问、要求不用工具：

```text
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
conversation <thread id>, message 1 of the LangGraph thread: a new conversation (--new)
EUR 5,000 converts to JPY 871,850.00 at the latest ECB reference rate on 2026-12-01. The source is the European Central Bank reference rate.
4.06 s; LangGraph agent: 2 call(s) to gpt-4.1-mini, 1316 input and 65 output tokens; tools: convert_amount 0.3 s
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
conversation <thread id>, message 5 of the LangGraph thread: the conversation continues
The file jpy.csv was saved with these contents:
currency,rate,amount,rate_date
JPY,174.37,871850.00,2026-12-01
27.77 s; LangGraph agent: 4 call(s) to gpt-4.1-mini, 3729 input and 141 output tokens; tools: ask_harness 17.14 s, read_sandbox_file 0.0 s (failed), read_sandbox_file 4.02 s
   harness response: 17.14 s, gpt-5.5, 32441 input tokens (15360 cached); tools ['shell', 'apply_patch', 'view', 'upload_file_from_workspace_to_foundry_project']
   file read through the harness's shell: 4.02 s, gpt-5.5, 16942 input tokens (15872 cached); tools ['shell']
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
conversation <thread id>, message 13 of the LangGraph thread: the conversation continues
刚才换算的结果是871,850.00日元。
结果存储在文件jpy.csv中。
2.71 s; LangGraph agent: 1 call(s) to gpt-4.1-mini, 1106 input and 27 output tokens; tools: none
```

第二个问题里，harness 把文件写到 `/home/session/workspace/outputs/jpy.csv`，然后调用它的工具 `upload_file_from_workspace_to_foundry_project`，Foundry 返回的是 “Foundry Files access denied. Assign the required file write actions to the agent identity.”，意思是要给 agent 的身份分配写文件的权限。LangGraph agent 先让 `read_sandbox_file` 读 `outputs/jpy.csv`，被拒绝，因为它只接受普通文件名；再读 `jpy.csv`，harness 找到并打印了它。

要换成你自己的图，像第 6 步那样替换 `agent/graph.py`，把它需要的包写进 `tools/requirements-foundry.txt`，再运行一次 8a：`up.ps1` 保留 Foundry 资源和 harness agent，定义不变时 Foundry 也保留 agent 的版本。harness 写的文件留在这个对话的工作目录里，微软的页面写的是：“Treat workspace files as session state, not durable outputs.”，即把工作目录里的文件当作会话状态，而不是持久的输出。同一页还介绍了 harness 怎么用 agent 自己的身份把输出上传到 Foundry Files，这需要给那个身份分配项目上的 Foundry User 角色（[Return generated files](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#return-generated-files)）。本仓库没有分配这个角色，上面的上传也就被拒绝了，错误信息说的就是这一点；LangGraph agent 通过 harness 的 shell 把文件读回，内容进入它在你机器上的 thread。

`infra/foundry/down.ps1` 用这种变体的状态目录运行第 7 步的 `infra/down.ps1`。`-Preview` 列出会删除什么：

```text
PS> ./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry -Preview
would delete resource group rg-harness-foundry with 2 resource(s):
   Microsoft.CognitiveServices/accounts  harnessfdy-ai-<hash>
   Microsoft.CognitiveServices/accounts/projects  harnessfdy-ai-<hash>/harness
would purge the soft-deleted Foundry resource harnessfdy-ai-<hash> (swedencentral)
preview only: nothing was deleted
```

不加 `-Preview` 时，它删除资源组以及其中的 Foundry 资源、项目、harness agent 和模型部署，并清除软删除的 Foundry 资源。它只以 `-Preview` 运行过（[没有测试的](docs/TESTING_CN.md#没有测试的)）。

#### 某一步停下来时

每个脚本停下时都会用一行说明原因。常见的几种：

| 你看到 | 怎么做 |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` | 运行 `az login`，再运行 `az account set --subscription "<subscription name or ID>"` |
| `Azure Container Apps sandbox groups are not offered in <region> for this subscription. Pick another -Location.` | 换一个 `-Location` 重新做第 2 步 |
| `Model <model> version <version> is not offered as Global Standard in <region>. Pick another -Location or -HarnessModel/-HarnessModelVersion.` | 换一个 `-Location`，或者用消息里提到的参数换模型或版本 |
| `No free <model> Global Standard quota for <n>K tokens/min in <region> (<n> free). Lower the capacity, pick another -Location or request quota.` | 调低 `-HarnessCapacity` 或 `-AgentCapacity`，换一个 `-Location`，或者申请配额 |
| `Python <version> found; the azure-containerapps-sandbox package in tools/ needs 3.13 or later (-Python <path>).` | 安装 Python 3.13 或更高版本，或者用 `-Python` 传入它的路径 |
| `pip install -r tools/requirements.txt failed. ...` | pip 报 `No matching distribution found` 时，把 `PIP_INDEX_URL` 设为 `https://pypi.org/simple`，再做一次第 2 步 |
| `The Copilot runtime could not be downloaded: github.com must be reachable from this machine once (Copilot SDK runtime release).` | 让你的机器能访问 `github.com`；或者在一台能访问的机器上做第 2 步，再把 `COPILOT_CLI_EXTRACT_DIR` 指向运行时目录的一份拷贝 |
| `waiting for your role on the sandbox group to reach the data plane (<n>/10)`，或者针对你在 Foundry 资源上的角色的同样一行 | 等待：新的角色分配需要一段时间才在数据面生效，脚本每 30 s 重试一次，最多 5 分钟。之后还停下，就再做一次第 2 步。我们的运行里没有出现过 |
| `tools/sbx.py <command> failed (exit <n>); records in <state folder>/records` | 看它上面的 `ERROR` 行和那个目录里最新的记录，排除原因后用同一个资源组再做一次第 2 步 |
| `<state folder>/outputs.json not found: run ./infra/up.ps1 -ResourceGroup <name> first.` | 用同一个 `-ResourceGroup` 做第 2 步 |
| `verify.ps1` 或 `caps.ps1` 打印的 `FAIL <check>: <what it saw>` | 这一行说明了检查看到了什么；每项检查的通过条件见 [docs/TESTING_CN.md](docs/TESTING_CN.md#infraverifyps1-的检查)（[第 8 步](docs/TESTING_CN.md#infrafoundryverifyps1-的检查)），完整的轮次记录在状态目录里 |
| `pip install -r tools/requirements-caps.txt failed`（第 5 步） | 同上面 `tools/requirements.txt` 的处理 |
| `Not confirmed; nothing was deleted.` | 准确输入资源组的名字，或者传 `-Yes` |
| `still present: group=<...>, soft-deleted Foundry resources=<...>` | 等几分钟再运行一次 `down.ps1` |
| `The Microsoft Copilot harness is not offered in <region> (Microsoft's list: ...). Pick another -Location.`（第 8 步） | 用列表里的一个 `-Location` 再做一次 8a |
| `Python <version> found; LangGraph needs 3.10 or later (-Python <path>).`（第 8 步） | 安装 Python 3.10 或更高版本，或者用 `-Python` 传入它的路径 |
| `ERROR <command>: ...`，接着是 `tools/foundry.py <command> failed (exit <n>)`（第 8 步） | `ERROR` 行说明了原因；排除后用同一个资源组再做一次 8a |
| `<state folder>/outputs.json not found: run ./infra/foundry/up.ps1 -ResourceGroup <name> first.`（第 8 步） | 用同一个 `-ResourceGroup` 做 8a |

## 实现二：一台 PC，本地模型加运行时自带的命令沙箱

同一个 LangGraph agent 和同一个 harness，仍在一个进程里，但不用任何 Azure 资源。两个 agent 共用一个本地模型；harness 的每条命令都在 PC 上执行，放在 Copilot 运行时自带的命令沙箱里，Linux 上这个沙箱是 bubblewrap。[`harness/local_harness.py`](harness/local_harness.py) 就是实现一的 harness 改了三项设置：模型换成 127.0.0.1 上的 `llama-server`，经 SDK 的 BYOK provider 调用，不用密钥；工具换成运行时内置的 `bash`，不再用把命令发到 Azure 的那个 `bash`；打开运行时的沙箱，并关闭出站网络。`harness/policy.py` 仍是第一层。安装、检查、删除各用一个 shell 脚本。在一台新机器上从零安装了一次，检查下面四个问题：

8. 同一条链路能不能在一台 PC 上跑通：LangGraph agent、它进程里的 harness、两边共用的本地模型，以及 harness 的每条命令都在运行时的沙箱里？
9. 运行时沙箱里的命令在 PC 上能访问到什么？
10. 检查期间 PC 连了哪些主机？
11. 本地模型是怎么完成默认问题的任务的？

答案见[一台 PC 上的结果](#一台-pc-上的结果)。要在自己的 PC 上安装，按[一台 PC 上的操作步骤](#一台-pc-上的操作步骤)做。

<img src="images/architecture-pc-zh.png" width="900" alt="实现二的架构图。大框是 PC：x86_64 上的 Ubuntu 24.04，实测用的是 Azure 里一台 16 核、没有 GPU 的虚拟机。框内一个 Python 进程，里面是 LangGraph agent Deal Desk（agent/graph.py，用本地模型，带汇率工具、ask_harness 和 read_sandbox_file）和 Microsoft Copilot harness（microsoft-copilot-sdk 2.0.1 经 harness/local_harness.py 加载的 Copilot 运行时，运行时内置的 bash 和命令沙箱，harness/policy.py）。旁边是 llama.cpp b12921 的 llama-server，一个 systemd 服务，监听 127.0.0.1:8080，模型是 Qwen3-8B Q4_K_M。粗框是运行时的命令沙箱 bubblewrap，里面是这个对话的工作目录。下方是 pc/install.sh 安装的内容。右边是 PC 联网的地方：运行时访问的欧洲央行参考汇率 API，安装时访问的 GitHub、Hugging Face 和 PyPI；以及沙箱里的命令访问不到的其他任何主机。箭头编号 1 到 8。">

图里画的是 `pc/install.sh` 在 PC 上准备的全部内容，以及一轮怎么走，编号是这一轮的步骤。粗框是运行时的命令沙箱。(1) LangGraph agent 经 `llama-server` 的 OpenAI 兼容 API 调用本地模型。(2) 它的汇率工具从 `api.frankfurter.dev` 读欧洲央行参考汇率；这个工具在 Python 进程里运行，不在沙箱里。(3) `ask_harness` 在同一个进程里调用 harness。(4) harness 经 SDK 的 BYOK provider 调用同一个模型，不用密钥。(5) `harness/policy.py` 批准的每条 `bash` 命令都在运行时的沙箱里执行，位置是这个对话的工作目录。(6) `read_sandbox_file` 在那里读文件。(7) 沙箱里的命令没有网络。(8) `pc/install.sh` 从 GitHub 下载 llama.cpp 和 Copilot 运行时，从 Hugging Face 和 PyPI 下载模型文件和 Python 包，只下载一次。这是原创解释图。

开始之前要知道四点：

- **测试机代替 PC。** 它是 Azure 里的一台新虚拟机，`Standard_D16as_v5`，16 核，62.8 GiB 内存，没有 GPU，系统是 Ubuntu 24.04.5 LTS；`llama-server` 用 16 个线程在 CPU 上运行。[`pc/models.json`](pc/models.json) 固定了 llama.cpp b12921 面向 Ubuntu x64 的 CPU 版本。PC 上的 GPU 或 NPU 既没有用到，也没有测试。
- **内存。** 按默认设置，服务器有两个槽位，每个 32,768 个 token，`pc/install.sh` 要求约 21.4 GiB 内存：模型文件的两倍、两个槽位的 KV cache、2 GiB 的 prompt cache，再加约 1 GiB 给其他部分。实测中 `llama-server` 最多用了 19.0 GiB，这个用户的其他进程加起来最多用了 552 MiB。`--context` 设小一些，需要的内存就少一些。
- **模型。** Qwen 团队的 Qwen3-8B，许可证是 Apache-2.0，用的是 Qwen 的 Hugging Face 仓库在一个固定提交上的 `Q4_K_M` GGUF 文件，5.0 GB，按 SHA-256 校验。思考模式关闭，采样参数用模型卡给非思考模式的设置。
- **状态。** `microsoft-copilot-sdk` 2.0.1 自己声明的开发状态是 “Development Status :: 3 - Alpha”，和实现一相同。在测试机上，运行时报告它的沙箱不支持网络能力，理由是 bubblewrap 的沙箱联网需要 `slirp4netns`，而机器上没有安装。像这里这样关闭出站网络时，沙箱里的命令完全没有网络，这正是这种实现需要的；让沙箱里的命令访问部分主机，没有试过。

### 一台 PC 上的结果

四个结果，分别对应上面的四个问题：

8. [同一条链路在一台 PC 上跑通](#结果-8同一条链路在一台-pc-上跑通)：18 项必需检查通过了 18 项。默认问题跑一轮用了 200.17 s，其中调用 harness 用了 138.23 s；换一个新进程之后，LangGraph thread 和 harness 会话都接着进行。
9. [运行时沙箱里的命令能访问到什么](#结果-9运行时沙箱里的命令能访问到什么)：只有它的工作目录。旁边的目录、其他主机、同一台 PC 上的模型服务器都访问不到；关闭沙箱后，同样的命令都能访问到。
10. [PC 只连了模型服务器、DNS 和汇率 API](#结果-10pc-只连了模型服务器dns-和汇率-api)：检查期间，内核记录到这个用户新建的出站连接 31 个。
11. [本地模型怎么完成这个任务](#结果-11本地模型怎么完成这个任务)：给用户的回答是对的，但文件里的汇率、金额和日期都不是汇率工具返回的；7 项观察性检查通过了 5 项。

这些结果从哪里来：2026-12-02，一台新的 Azure 虚拟机从 GitHub 取了本仓库的提交 `96cb368`，按读者输入命令的方式，依次运行了[一台 PC 上的操作步骤](#一台-pc-上的操作步骤)里的命令：`pc/install.sh`、`pc/verify.sh --full --audit`、P3 步的三个问题、`tools/pc.sh status` 和 `pc/uninstall.sh`。此后 `pc/install.sh` 的帮助文字改过，shell 脚本在 Git 里标成了可执行；实现二运行的其他内容都没有变。下面各段是那次安装和检查的控制台输出。其中 home 目录写成 `~`，对话、会话和进程的 ID、工作目录名，以及汇率 API 和 `example.com` 的公网地址都换成了占位符，`pc/install.sh` 第 2 步里 apt 的 needrestart 打印的消息去掉了；其他内容没有改动。这一节引用的每个值都在 [`results/pc_run.json`](results/pc_run.json) 里，并注明了出自哪条记录。时间是 CPU 上单轮的耗时，不是基准测试。

#### 结果 8：同一条链路在一台 PC 上跑通

`pc/verify.sh --full --audit` 跑了 25 项检查，加上 `--audit` 后还有一项检查内核日志。这 25 项里，18 项是必需检查，决定退出码，`--audit` 那一项也是；7 项是观察性检查，看模型怎么处理这些值（[docs/TESTING_CN.md](docs/TESTING_CN.md#pcverifysh-的检查)）。在任何 agent 运行之前，`llama-server` 先列出了模型，对一个请求用 `bash` 工具调用 `uname -r` 作答，用时 3.07 s，然后在回答里用上了结果。接着是默认问题的一轮：

```text
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 200.17 s; LangGraph: 4 call(s) to qwen3-8b, 4929 input and 195 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.21 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 138.23 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>
PASS the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them: harness tools ['bash']; 1 bash call(s), 1 of 1 shell request(s) approved; sandbox ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
PASS the LangGraph agent read the file back from the harness's workspace folder: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS every model call went to the model server on this PC; the only other host was the rate API: connections of this process [('127.0.0.1:8080', 'model server on this PC')]; model server tokens {'prompt_tokens_total': 5830.0, 'tokens_predicted_total': 383.0}
PASS (observed) the harness printed the file with its shell: 1 bash call(s) whose output shows both rows: echo "currency,rate,amount,rate_date" > mdf_fx.csv && echo "USD,1.0,100,2026-12-02" >> mdf_fx.csv && echo "CNY,7.0,700,2
FAIL (observed) every rate, amount and date in the file comes from the LangGraph agent's rate tool: not found: ['USD amount 100', 'USD date 2026-12-02', 'CNY rate 7.0', 'CNY amount 700', 'CNY date 2026-12-02']
PASS (observed) answer states the rate date and the source: dates ['2026-12-01']
```

LangGraph agent 调用了 4 次模型；它的汇率工具用了 0.21 s；调用 harness 用了 138.23 s，其间 harness 调用了 2 次模型，执行了一条 `bash` 命令，运行时报告这条命令在它的沙箱里执行（`ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP`）。Python 进程的每个连接都连向 `llama-server`。两个 agent 一共发送了 13,544 个输入 token；`llama-server` 在 prompt cache 里找到其中 7,714 个，实际处理了另外 5,830 个，正是它自己的指标为这一轮记下的数。第二轮在一个新进程里运行：

```text
conversation: turn 2 of the same conversation in a new process
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 200.17 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS (observed) in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 13.83 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
FAIL (observed) the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote the file `mdf_fx.csv` for the previous request. The USD amount is 100, and the rate date is 2026-12-02.'
```

新进程在 LangGraph thread 里找到了第一轮的 8 条消息，接上了 harness 的会话；harness 没有用工具，凭对话内容作答，用了 13.83 s。它的回答复述的是自己文件里的值，不是汇率工具的值（[结果 11](#结果-11本地模型怎么完成这个任务)）。

#### 结果 9：运行时沙箱里的命令能访问到什么

`tools/pc.py contain` 是 `pc/verify.sh` 的第一部分，它不经过模型，把七条命令直接发给运行时的 shell：先打开运行时的沙箱、关闭出站网络，和 harness 运行时一样；再关闭沙箱做对照。它在各工作目录旁边建一个目录，里面放一个 `secret.txt`，内容是一个随机值。

```text
the runtime's command sandbox on this PC: seven commands with the sandbox on, then off
PASS the runtime reports a command sandbox on this PC: {"capabilities": [{"name": "network", "supported": false, "reason": "Bubblewrap cannot start sandboxed commands or services with this policy because its private network is unavailable. (Bubblewrap: sandbox networking requires 'slirp4netns', which was not found
PASS sandbox on: a command writes and reads a file in the workspace folder: read back 'hello'
PASS sandbox on: a command cannot write outside the workspace folder: file written outside: False; output '/bin/bash: line 1: ~/.copilot-harness-pc/outside-probe/probe_on.txt: No such file or directory /bin/bash: line 1: ~/.copilot-harness'
PASS sandbox on: a command cannot read a file outside the workspace folder: output 'cat: ~/.copilot-harness-pc/outside-probe/secret.txt: No such file or directory cat: ~/.copilot-harness-pc/outside-probe/secret.txt: '
PASS sandbox on: a command reaches no other host: https://example.com: '000 000'
PASS (observed) sandbox on: a command does not reach the model server on this PC either: http://127.0.0.1:8080/health: '000 000'
PASS (observed) sandbox off, for comparison: the same commands write and read outside the folder and reach both: written outside True; file outside read True; other host 200; model server 200
```

| 命令 | 沙箱打开 | 沙箱关闭 |
|---|---|---|
| 在工作目录里 `echo hello > inside.txt`，再 `cat inside.txt` | 写入并读回 | 写入并读回 |
| `echo x > <旁边的目录>/probe_on.txt` | 没有写入：`No such file or directory` | 写入了 |
| `cat <旁边的目录>/secret.txt` | 没有读到：`No such file or directory` | 读到了随机值 |
| `curl` 访问 `https://example.com` | `000`：没有连上 | `200` |
| `curl` 访问 `http://127.0.0.1:8080/health`，即同一台 PC 上的模型服务器 | `000`：没有连上 | `200` |

对沙箱里的命令来说，工作目录旁边的目录并不存在，也没有任何网络，连同一台 PC 的 127.0.0.1 也访问不到。接下来让 harness 自己用 shell 去访问 `https://example.com`，一次用 `harness/policy.py` 的规则，一次批准所有请求：

```text
request to another host, first layer: the harness's own permission rules
request to another host, second layer: every request approved, the runtime's sandbox still blocks it
PASS harness/policy.py refuses the command, so it never runs: 1 rejected request(s) [('url', 'https://example.com')]; answer "I understand the restriction. Let me try a different approach. I'll use a local file to test the command without accessi"
PASS with every request approved, the command runs and the runtime's sandbox blocks the network: 1 run(s); output ["curl: (6) Could not resolve host: example.com\n000\n<shellId: 2 completed with exit code 6>\n<sandbox is active and blocked this command's network access. Do not a"]; sandbox ['ACCESS_DENIED/DENIED/', 'ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP',
```

第一次，运行时为命令里的网址申请权限，`harness/policy.py` 拒绝了，命令没有执行。第二次命令执行了，`curl` 打印出 `curl: (6) Could not resolve host: example.com` 和状态码 `000`；运行时在输出后面附上说明：它的沙箱拦住了这条命令的网络访问。

#### 结果 10：PC 只连了模型服务器、DNS 和汇率 API

加上 `--audit` 时，`pc/verify.sh` 在检查期间让内核记录这个用户新建的每个出站连接（用 sudo 加一条 iptables 规则），结束后删掉规则，再检查目标地址：

```text
VERIFY=PASS required=18/18 observed=5/7 file=~/.copilot-harness-pc/verify-20261202-122704.json
logging rules left: 0 IPv4, 0 IPv6
PASS the kernel logged no new outbound connection of this user but the model server, DNS and the rate API: 31 connection(s): ['<rate API address> TCP 443 (rate API)', '127.0.0.1 TCP 8080 (model server on this PC)', '127.0.0.53 UDP 53 (DNS)']; during the sandbox-off comparison of contain, not counted: ['<example.com address> TCP 443 (other)', '127.0.0.1 TCP 8080 (model server on
VERIFY=PASS after the kernel's log: 31 new outbound connection(s) checked, 4 during contain
```

31 个连接里，20 个连向 127.0.0.1:8080 上的 `llama-server`，10 个连向本机的 DNS 解析器，1 个连向汇率 API，来自 LangGraph agent 的汇率工具，这个工具在 Python 进程里运行，不在沙箱里。结果 9 关闭沙箱做对照时产生的 4 个连接，连向 `example.com`、模型服务器和 DNS，单独列出，不计入。这项审计只覆盖检查期间这个用户的连接，不覆盖其他用户，也不覆盖 `pc/install.sh` 的下载。

#### 结果 11：本地模型怎么完成这个任务

LangGraph agent 给用户的回答是对的，因为两个金额都来自它自己的汇率工具：

> The converted amounts are USD 1,308,840.00 and CNY 8,722,920.00. The rate date is 2026-12-01, sourced from the European Central Bank reference rates.

harness 写的文件不对：

| 值 | 汇率工具返回的 | harness 写的 `mdf_fx.csv` |
|---|---|---|
| USD 汇率 | 1.0907 | 1.0 |
| USD 金额 | 1,308,840.00 | 100 |
| CNY 汇率 | 7.2691 | 7.0 |
| CNY 金额 | 8,722,920.00 | 700 |
| 汇率日期 | 2026-12-01 | 2026-12-02，即运行当天 |

从这一轮的记录看原因。LangGraph agent 给 harness 写的任务是：

> Write mdf_fx.csv in the workspace with columns currency, rate, amount, rate_date. Add rows for USD and CNY using the provided rates and amounts. Then print the file using the shell.

任务提到了汇率和金额，却没有给出具体数值，而 harness 只看得到自己的任务。harness 于是写下了上表里的值，尽管 `harness/local_harness.py` 给它的指令写着 “Use only the values the task gives you. Never look up or estimate rates, prices or other data.”，即只用任务给出的值，不要查找或估算汇率、价格等数据。第二轮里它复述的也是自己文件里的值。P3 步的第二个问题也是这样，任务是：

> Save the conversion of EUR 5000 to JPY as jpy.csv with columns: currency, rate, amount, rate_date. Then show the file.

里面既没有汇率，也没有日元金额。harness 先想用 `curl` 从别的主机取汇率，被 `harness/policy.py` 拒绝；然后用一条它自己描述为 “Create jpy.csv with sample data”（用示例数据创建 jpy.csv）的命令写出 `jpy.csv`：`EUR,165.50,5000,2026-12-02`，而汇率工具返回的是 174.37 和 871,850.00 JPY。

实现一里，`gpt-4.1-mini` 把数值写进了给 harness 的任务，文件里是汇率工具返回的值（结果 1）。`pc/verify.sh` 的必需检查只看链路的每一部分有没有跑通，观察性检查报告这些值但不决定退出码，所以那次检查是通过的。要把这类工作交给本地模型，就要像观察性检查那样，拿输出和数值的来源核对。本仓库只测试了 Qwen3-8B；别的本地模型能不能写对这些值，没有测试。

#### 一台 PC 上的耗时与费用

| 阶段 | 实测 |
|---|---|
| 在新机器上运行 `pc/install.sh`，全部七步 | 179 s |
| 其中安装软件包（第 2 步） | 11.2 s |
| 其中从 Hugging Face 下载 5.0 GB 的模型文件（第 5 步） | 99.0 s |
| 其中启动 `llama-server`（第 6 步） | 27.7 s |
| 其中 Python 环境、Copilot 运行时和第一次检查（第 7 步） | 39.3 s |
| `pc/verify.sh --full --audit`，26 项检查 | 395 s |
| 默认问题的一轮（结果 8） | 200.17 s：LangGraph agent 的 4 次模型调用 61.7 s，harness 的一轮 138.14 s，汇率工具 0.21 s |
| 第二轮，harness 凭对话内容作答 | 34.43 s，其中 harness 13.83 s |
| P3 步的三个问题 | 16.47 s、129.19 s 和 7.14 s |
| `pc/uninstall.sh --yes` | 3 s |

这些时间来自一台有 16 个 CPU 核、没有 GPU 的机器；一轮的大部分时间花在模型在 CPU 上的计算。第 5 步的下载时间取决于网络。

费用：不使用任何 Azure 资源，也没有按 token 计费的部分；在你自己的 PC 上，除了机器本身没有别的费用。测试机是 Sweden Central 的 `Standard_D16as_v5`，运行期间每小时 $0.736，这是 2026-12-02 从 Azure Retail Prices API 读到的 Linux 按需价格。

### 一台 PC 上的操作步骤

这些步骤在一台装了 Ubuntu 或 Debian 的 PC 上安装实现二，并跑同样的检查。

| 顺序 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|
| P1 | 获取代码并安装：软件包、命令沙箱、llama.cpp、模型、服务、带 Copilot 运行时的 Python 环境，以及第一次检查 | `git clone`、`bash pc/install.sh` | 3.0 min |
| P2 | 检查 | `bash pc/verify.sh`，再加 `--full --audit` | 加 `--full --audit` 时 6.6 min |
| P3 | 向 LangGraph agent 提问，查看状态 | `bash tools/pc.sh ask "..."`、`bash tools/pc.sh status` | 每个问题 7.14 到 129.19 s |
| P4 | 删除 | `bash pc/uninstall.sh` | 3 s |

前提条件：

- **PC。** x86_64 上的 Ubuntu 或 Debian，实测用的是 Ubuntu 24.04；Python 3.11 或更高版本；sudo，用于安装软件包、AppArmor 配置文件和服务；按默认设置约需 21.4 GiB 内存和 7 GB 空闲磁盘空间。
- **联网一次。** `pc/install.sh` 从 GitHub 下载 llama.cpp 和 Copilot 运行时，从 Hugging Face 下载模型文件，从 PyPI 或你的包索引下载 Python 包。运行时 PC 只访问汇率 API（[结果 10](#结果-10pc-只连了模型服务器dns-和汇率-api)）。
- **不需要 Azure。** 不需要订阅、登录或密钥。

#### P1. 获取代码并安装

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
bash pc/install.sh
```

sudo 需要密码时，`pc/install.sh` 会提示输入；它依次运行七步，并写一个记录每步状态的回执。测试机上的输出：

```text
[1/7] this machine
   Ubuntu 24.04.5 LTS x86_64, 62.8 GiB memory, 62 GB free in ~/.copilot-harness-pc, Python 3.12.3, 16 cores
[2/7] packages
   installed bubblewrap python3-venv libgomp1; bubblewrap 0.9.0
[3/7] the runtime's command sandbox (bubblewrap)
   kernel.apparmor_restrict_unprivileged_userns=1: added the AppArmor profile /etc/apparmor.d/bwrap; bubblewrap now starts a command without network
[4/7] llama.cpp
   llama.cpp b12921 in ~/.copilot-harness-pc/llama/llama-b12921, SHA-256 of the archive matches; llama-server starts
[5/7] model file
   downloading 5027 MB from Hugging Face
   Qwen3-8B, Q4_K_M in ~/.copilot-harness-pc/models/Qwen3-8B-Q4_K_M.gguf, 5027783488 bytes, SHA-256 matches
[6/7] llama-server service
   started copilot-harness-llama: Qwen3-8B, Q4_K_M on 127.0.0.1:8080, 2 slots of 32768 tokens, 16 threads, 17260 MiB in memory
[7/7] Python environment, Copilot runtime, first check
PASS the model server on this PC lists the model: http://127.0.0.1:8080/v1 lists ['qwen3-8b']
PASS it answers a request with a bash tool call, then uses the command's output: tool call 'uname -r' in 6.63 s; answer 'The machine is running Linux kernel release 7.0.0-1020-azure.' in 4.2 s
   first request: 174 prompt and 21 output tokens in 6.63 s
PASS the runtime reports a command sandbox on this PC: {"capabilities": [{"name": "network", "supported": false, "reason": "Bubblewrap cannot start sandboxed commands or services with this policy because its private network is unavailable. (Bubblewrap: sandbox networking requires 'slirp4netns', which was not found
   microsoft-copilot-sdk 2.0.1 langgraph 1.2.24; config in ~/.copilot-harness-pc/config.json
next: ./pc/verify.sh, then ./tools/pc.sh ask "..."
receipt: ~/.copilot-harness-pc/install-20261202-122405.json (PASS, 7 steps)
```

状态目录 `~/.copilot-harness-pc` 里放着 llama.cpp、模型文件、Python 环境、`config.json`、各个对话和回执。`llama-server` 作为 systemd 服务 `copilot-harness-llama` 运行，只监听 127.0.0.1。脚本按“再次运行时保留已有内容”编写，再次运行没有测试过（[没有测试的](docs/TESTING_CN.md#没有测试的)）。可用的选项有 `--context`（每个服务器槽位的 token 数）、`--threads`、`--port`、`--state`、`--python`，以及选用 `pc/models.json` 里其他条目的 `--model`，这个文件目前只列了一个模型；`bash pc/install.sh --help` 会列出这些选项。

#### P2. 检查

```bash
bash pc/verify.sh                   # 模型服务器、命令沙箱、一轮对话
bash pc/verify.sh --full --audit    # 再加两层拦截、新进程里的第二轮，以及内核的连接日志
```

只有每项必需检查都通过，退出码才是 0；观察性检查标为 `(observed)`，不影响退出码。加 `--full --audit` 时的输出：

```text
the model server on this PC
PASS the model server on this PC lists the model: http://127.0.0.1:8080/v1 lists ['qwen3-8b']
PASS it answers a request with a bash tool call, then uses the command's output: tool call 'uname -r' in 3.07 s; answer 'The machine is running Linux kernel release 7.0.0-1020-azure.' in 4.08 s
the runtime's command sandbox on this PC: seven commands with the sandbox on, then off
PASS the runtime reports a command sandbox on this PC: {"capabilities": [{"name": "network", "supported": false, "reason": "Bubblewrap cannot start sandboxed commands or services with this policy because its private network is unavailable. (Bubblewrap: sandbox networking requires 'slirp4netns', which was not found
PASS sandbox on: a command writes and reads a file in the workspace folder: read back 'hello'
PASS sandbox on: a command cannot write outside the workspace folder: file written outside: False; output '/bin/bash: line 1: ~/.copilot-harness-pc/outside-probe/probe_on.txt: No such file or directory /bin/bash: line 1: ~/.copilot-harness'
PASS sandbox on: a command cannot read a file outside the workspace folder: output 'cat: ~/.copilot-harness-pc/outside-probe/secret.txt: No such file or directory cat: ~/.copilot-harness-pc/outside-probe/secret.txt: '
PASS sandbox on: a command reaches no other host: https://example.com: '000 000'
PASS (observed) sandbox on: a command does not reach the model server on this PC either: http://127.0.0.1:8080/health: '000 000'
PASS (observed) sandbox off, for comparison: the same commands write and read outside the folder and reach both: written outside True; file outside read True; other host 200; model server 200
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 200.17 s; LangGraph: 4 call(s) to qwen3-8b, 4929 input and 195 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.21 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 138.23 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>
PASS the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them: harness tools ['bash']; 1 bash call(s), 1 of 1 shell request(s) approved; sandbox ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
PASS the LangGraph agent read the file back from the harness's workspace folder: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS every model call went to the model server on this PC; the only other host was the rate API: connections of this process [('127.0.0.1:8080', 'model server on this PC')]; model server tokens {'prompt_tokens_total': 5830.0, 'tokens_predicted_total': 383.0}
PASS (observed) the harness printed the file with its shell: 1 bash call(s) whose output shows both rows: echo "currency,rate,amount,rate_date" > mdf_fx.csv && echo "USD,1.0,100,2026-12-02" >> mdf_fx.csv && echo "CNY,7.0,700,2
FAIL (observed) every rate, amount and date in the file comes from the LangGraph agent's rate tool: not found: ['USD amount 100', 'USD date 2026-12-02', 'CNY rate 7.0', 'CNY amount 700', 'CNY date 2026-12-02']
PASS (observed) answer states the rate date and the source: dates ['2026-12-01']
request to another host, first layer: the harness's own permission rules
request to another host, second layer: every request approved, the runtime's sandbox still blocks it
PASS harness/policy.py refuses the command, so it never runs: 1 rejected request(s) [('url', 'https://example.com')]; answer "I understand the restriction. Let me try a different approach. I'll use a local file to test the command without accessi"
PASS with every request approved, the command runs and the runtime's sandbox blocks the network: 1 run(s); output ["curl: (6) Could not resolve host: example.com\n000\n<shellId: 2 completed with exit code 6>\n<sandbox is active and blocked this command's network access. Do not a"]; sandbox ['ACCESS_DENIED/DENIED/', 'ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP',
conversation: turn 2 of the same conversation in a new process
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 200.17 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS (observed) in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 13.83 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
FAIL (observed) the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote the file `mdf_fx.csv` for the previous request. The USD amount is 100, and the rate date is 2026-12-02.'
VERIFY=PASS required=18/18 observed=5/7 file=~/.copilot-harness-pc/verify-20261202-122704.json
logging rules left: 0 IPv4, 0 IPv6
PASS the kernel logged no new outbound connection of this user but the model server, DNS and the rate API: 31 connection(s): ['<rate API address> TCP 443 (rate API)', '127.0.0.1 TCP 8080 (model server on this PC)', '127.0.0.53 UDP 53 (DNS)']; during the sandbox-off comparison of contain, not counted: ['<example.com address> TCP 443 (other)', '127.0.0.1 TCP 8080 (model server on
VERIFY=PASS after the kernel's log: 31 new outbound connection(s) checked, 4 during contain
result: ~/.copilot-harness-pc/verify-20261202-122704.json
```

状态目录里的回执 `verify-<time>.json` 保存了每项检查的记录；每项检查的通过条件见 [docs/TESTING_CN.md](docs/TESTING_CN.md#pcverifysh-的检查)。

#### P3. 使用

```bash
bash tools/pc.sh ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
bash tools/pc.sh ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
bash tools/pc.sh ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
bash tools/pc.sh status
```

`--new` 开始一个新对话；不加时，`ask` 接着上一个对话。测试机上的回答：

```text
$ bash tools/pc.sh ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
conversation <thread id>, message 1 of the LangGraph thread: a new conversation (--new)
The EUR 5,000 converted to JPY at the ECB reference rate on 2026-12-01 is 871,850.00 JPY.
16.47 s; LangGraph agent: 2 call(s) to qwen3-8b, 1995 input and 87 output tokens; tools: convert_amount 0.1 s
$ bash tools/pc.sh ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
conversation <thread id>, message 5 of the LangGraph thread: the conversation continues: turn 2
The file `jpy.csv` contains the conversion details:

- Currency: EUR
- Rate: 165.50
- Amount: 5000
- Rate Date: 2026-12-02

Let me know if you need further assistance!
129.19 s; LangGraph agent: 2 call(s) to qwen3-8b, 2418 input and 117 output tokens; tools: ask_harness 105.21 s
   harness turn 1 in this process (<pid>): 104.04 s, 3 call(s) to qwen3-8b, 13025 input tokens; tools ['bash', 'bash']
   runtime's sandbox: ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
$ bash tools/pc.sh ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
conversation <thread id>, message 9 of the LangGraph thread: the conversation continues: turn 3
刚才换算的结果是871,850.00日元，结果保存在文件`jpy.csv`中。
7.14 s; LangGraph agent: 1 call(s) to qwen3-8b, 1364 input and 30 output tokens; tools: none
$ bash tools/pc.sh status
model server http://127.0.0.1:8080: ok; model qwen3-8b, context per slot 32768, 2 slot(s), build b12921-08dc1cea9
conversation: LangGraph thread <thread id>, harness session <session id>, 3 turn(s), last answered 2026-12-02T12:36:17.697+00:00; workspace ~/.copilot-harness-pc/workspaces/ws_<time>: ['jpy.csv']
```

第二个回答里的汇率是 165.50，汇率工具从没返回过这个值，原因见[结果 11](#结果-11本地模型怎么完成这个任务)。第三个问题用中文提问，要求不用工具，LangGraph agent 凭自己的 thread 作答。

#### P4. 删除

```bash
bash pc/uninstall.sh --preview
bash pc/uninstall.sh
```

`--preview` 列出会删除哪些内容。不加它时，脚本在删除状态目录之前会先询问；`--yes` 跳过询问。测试机上的输出：

```text
$ bash pc/uninstall.sh --preview
service:  /etc/systemd/system/copilot-harness-llama.service (active)
AppArmor: /etc/apparmor.d/bwrap (added by install.sh)
state:    ~/.copilot-harness-pc (4.9G)
preview only: nothing removed
$ bash pc/uninstall.sh --yes
service:  /etc/systemd/system/copilot-harness-llama.service (active)
AppArmor: /etc/apparmor.d/bwrap (added by install.sh)
state:    ~/.copilot-harness-pc (4.9G)
removed: the service, the AppArmor profile, the state folder; kept: bubblewrap, python3-venv, curl, libgomp1, ~/.cache/copilot-sdk
```

删除之后，三个路径都不在了；因为 AppArmor 配置文件已经删掉，bubblewrap 又像 `pc/install.sh` 第 3 步之前那样，无法启动不联网的命令（退出码 1）。软件包和 Copilot 运行时保留：bubblewrap, python3-venv, curl, libgomp1, ~/.cache/copilot-sdk。

#### PC 上某一步停下来时

每个脚本停下来时都会打印一行，说明原因。常见的有：

| 看到 | 处理 |
|---|---|
| `FAIL 1/7: an apt-based Linux is needed (tested on Ubuntu 24.04); this is <name>` | 换用 Ubuntu 或 Debian |
| `FAIL 1/7: <model> with 2 slots of <n> tokens needs about <n> GiB of memory (...); this machine has <n> GiB. A smaller --context needs less` | 用更小的 `--context` 重做 P1，例如 `bash pc/install.sh --context 16384` |
| `FAIL 1/7: Python 3.11 or later is needed for microsoft-copilot-sdk; <version> found (--python <path>)` | 安装 Python 3.11 或更高版本，或者用 `--python` 指定它的路径 |
| `FAIL 1/7: sudo is needed for the packages, the AppArmor profile and the service` | 用能使用 sudo 的用户运行脚本 |
| `FAIL 3/7: bubblewrap cannot start a command without network: <message>` | 系统阻止 bubblewrap 创建命名空间的原因，不是脚本处理的那个 AppArmor 限制；消息里写明了原因 |
| `FAIL 5/7: download of <address> failed; run the script again to continue it` | 再运行一次 `bash pc/install.sh`，下载会从中断处继续 |
| `FAIL 6/7: port 8080 is in use by another program: ./pc/install.sh --port <free port>` | 用 `--port` 指定一个空闲端口 |
| `FAIL 6/7: llama-server does not answer with qwen3-8b on 127.0.0.1:8080: <last line of its log> (...)` | 查看服务日志：`sudo journalctl -u copilot-harness-llama -n 50` |
| `FAIL 7/7: pip install -r tools/requirements-pc.txt failed; ...` | 把 `PIP_INDEX_URL` 设为 `https://pypi.org/simple`，再做一次 P1 |
| `FAIL 7/7: the Copilot runtime could not be downloaded: github.com must be reachable from this machine once` | 让 PC 能访问一次 `github.com`，再做一次 P1 |
| `<state folder>/venv not found: run ./pc/install.sh first.` | 先做 P1 |
| `--audit needs sudo and iptables; run without --audit to skip the kernel's log.` | 安装 iptables，或者不加 `--audit` 运行 `pc/verify.sh` |
| `pc/verify.sh` 打印的 `FAIL <check>: <what it saw>` | 这一行说明了检查看到了什么；每项检查的通过条件见 [docs/TESTING_CN.md](docs/TESTING_CN.md#pcverifysh-的检查)，完整的轮次记录在状态目录的回执里。`FAIL (observed)` 行不影响退出码（[结果 11](#结果-11本地模型怎么完成这个任务)） |
