# Microsoft Foundry model router 实测（Ignite 2026）：Responses API、Auto、优先用自己的部署、Messages API

[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%E5%B9%B411%E6%9C%8830%E6%97%A5%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![方法](https://img.shields.io/badge/%E6%96%B9%E6%B3%95-Microsoft%20Learn%20%E7%9A%84%20model%20router%20%E9%A1%B5%E9%9D%A2-0078D4)](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-router)
[![测试](https://img.shields.io/badge/%E6%B5%8B%E8%AF%95-4%20%E9%A1%B9%20%C2%B7%204%20%E9%A1%B9%E4%B8%8E%E6%96%87%E6%A1%A3%E4%B8%80%E8%87%B4%20%C2%B7%201%20%E9%A1%B9%2012%E6%9C%883%E6%97%A5%E6%9C%AA%E5%A4%8D%E7%8E%B0-0078D4)](docs/RESULTS_CN.md#每项测试及其结果)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-PowerShell%207%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-15%20%E4%B8%AA%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

为了弄清应用调用 model router 时实际会怎样，我们不经网关，直接调用了它，测了四件事：用 Responses API 和 Chat Completions 发多轮、带工具的请求；什么都不部署时用 Auto；资源里有自己的部署时，路由请求会不会先交给它；用 Messages API 路由 Claude 模型。

应用照常发请求，model router 从一个模型池里为这个提示词选一个模型，返回所选模型的回答。Ignite 2026 上它多了几种调用方式（Microsoft Learn，[What's new in model router](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/whats-new-model-router)）：原生支持 Responses API；以及预览版的 Auto（`"model": "auto"`，不用部署）、给 Claude 模型用的 Messages API、按单个请求设置的路由控制项、Responses API 的会话亲和、路由请求优先交给你自己的部署，还有 Azure AI Gateway 里的自动选模型。

测试回答四个问题：

1. model router 能不能处理多轮、带工具的 Responses API 请求，以及 Chat Completions？什么都不部署时，Auto 会怎么做？（[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)）
2. 如果你的资源里有 router 所选模型的部署，路由请求会不会交给这个部署？（[结果 2](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)）
3. Messages API 能不能路由 Claude 模型？（[结果 3](#结果-3messages-api-能路由-claude-模型)）
4. 通过 Azure AI Gateway 使用 model router，和直接调用相比有什么不同？（[结果 4](#结果-4通过-ai-gateway-时model-router-只负责排序回答的是我们自己的部署)）

测试照着 Microsoft Learn 的 model router 页面来做，提示词用 [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) 在提交 `feac191` 中 lab 28 的 10 道题。2026 年 11 月 30 日在瑞典中部（Sweden Central）的一个订阅里跑了 4 项直接调用 model router 的测试，其中 Messages API 那项用的是另一个有 Claude 部署的订阅；表现全部和 Learn 的描述一致。12 月 3 日用发布的脚本重放，测试 1 和 2 复现了，测试 3 没有：Azure Monitor 把路由请求计在 `router-practice` 上，而不是我们的部署上。经网关的用法在配套仓库 [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway) 里实测，[结果 4](#结果-4通过-ai-gateway-时model-router-只负责排序回答的是我们自己的部署) 概括了它的结果 3。答案见[实现效果](#实现效果)；Ignite 的说法与我们实测的对照见 [Ignite 2026 的说法与我们的实测](#ignite-2026-的说法与我们的实测)；每项测试的输入和输出见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。要在自己的订阅里跑同样的测试，按[操作步骤](#操作步骤)做。

<img src="images/official_blog_model-router-whats-new.png" width="900" alt="微软配图，标题为 What's new in model router，分三行。Start and build：Auto（Preview），把 model 设为 auto，无需部署；Responses and Messages APIs（Preview），Responses API 和给 Claude 模型用的 Messages API；Agents and coding tools。Route and steer：来自 OpenAI、Anthropic、Microsoft AI、xAI、DeepSeek 等的新模型；Per-request controls（Preview）；Session affinity（Preview）。Evaluate and extend：Your deployments first（Preview），先用 PTU，再用按量付费部署；Evaluate and monitor；AI Gateway（Preview），为网关的模型别名自动选模型。">

来源：Microsoft Foundry 博客文章《Model router in Foundry Models》（2026 年 11 月 18 日，[文章](https://techcommunity.microsoft.com/t5/microsoft-foundry-blog/model-router-in-foundry-models-start-in-one-line-route/ba-p/4573543)）的第一张图，原样展示。本测试覆盖了 Auto、Responses 和 Messages API、一项按请求的控制、会话亲和、优先用自己的部署，以及通过配套仓库覆盖的 AI Gateway；没有覆盖 agent 与编程工具、逐个新模型，以及评估与监控。

<img src="images/test-setup-zh.png" width="900" alt="测试环境示意图。左框是一台经互联网连接的 Windows 11 测试电脑：PowerShell 7 运行阶段脚本，使用 Azure CLI；每个请求带 Microsoft Entra 令牌和 Foundry-Features 请求头；客户端记录 HTTP 状态、秒数、回答的模型和路由详情，并读取 Azure Monitor 按部署统计的请求数。右框是我们的订阅，瑞典中部的一个资源组：关闭本地密钥的 Foundry 资源，里面有 model router 部署 router-practice（model-router 2025-11-18，Balanced，路由子集 gpt-5.4-mini、gpt-6-sol 和 gpt-5.4-nano，容量 10），以及部署 gpt-5.4-mini、gpt-6-sol 和 gpt-5.4-nano；Azure Monitor；Microsoft Entra ID。下方是微软运营的 model router：给模型排序，资源里没有所选模型的部署时由 router 管理的容量提供服务；以及位于 East US 2 的第二个订阅，带 13 个 Claude 部署，只用于 Messages API 测试。">

图里画的是每个请求走的路径，以及我们在哪里取数。脚本用 Microsoft Entra 令牌调用 Foundry 资源自己的端点 `https://<foundry-account>.services.ai.azure.com/openai/v1/...`，因为资源关闭了本地密钥；中间没有网关。这是一张原创的解释图。

依据这里的数字下结论之前，先了解四件事：

- **正式发布还是预览版。** model router 版本 `2025-11-18` 已正式发布。Microsoft Learn 的 [What's new in model router](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/whats-new-model-router) 把 Auto、Messages API、按请求的控制项、Responses API 的会话亲和、路由请求优先交给自己的部署，以及 AI Gateway 里的自动选模型标为预览版；原生的 Responses API 支持没有标预览。上面那张博客配图则在 Responses 和 Messages 两个 API 上共用一个 Preview 标记。
- **一次运行，一次一个请求。** 每个数字都是 2026 年 11 月 30 日的一次观测，从东亚的一台电脑经互联网发到瑞典中部。计时从发出请求到收完整个回答，包含这段网络传输时间。这些数字是单次观测，不是基准测试。
- **占位符。** `results/` 里的订阅、租户、用户、资源组和 Foundry 资源名都换成了 `<foundry-account>` 这类占位符；请求 ID 保留。记录里没有任何密钥或令牌。
- **提示词。** 大多数请求用的是微软 AI Gateway 实验 lab 28 的 10 道题，5 道简单、5 道难；两轮对话和工具调用是我们自己的。相对 Learn 示例的改动列在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#方法)。

## 实现效果

按阶段脚本的顺序，4 项结果：

1. [直接调用 model router，多轮和工具都能用，Auto 不需要部署](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)：每次调用的排序（ranking）用时 23 到 34 ms。
2. [11 月 30 日路由请求转到了我们自己的部署上，12 月 3 日没有](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)：11 月 30 日计入统计的 20 次全部记在我们的部署上，router 容量上为 0；12 月 3 日无论在新资源还是在 11 月 30 日的资源上，每个请求都计在 `router-practice` 上。
3. [Messages API 能路由 Claude 模型](#结果-3messages-api-能路由-claude-模型)：两个提示词 Auto 都选了 `claude-opus-5-5`。
4. [通过 AI Gateway 时，model router 只负责排序，回答的是我们自己的部署](#结果-4通过-ai-gateway-时model-router-只负责排序回答的是我们自己的部署)：所有难题都交给了 `gpt-6-sol`；门户 trace 里排序用了 31 ms。

数据来源：结果 1 到 3 来自直接调用 model router 的 4 项测试，2026 年 11 月 30 日在瑞典中部（Sweden Central）的一个订阅里运行，用的是 lab 28 的 10 道题：测试 1 和 2 合成结果 1；测试 4 用 Messages API，在另一个有 Claude 部署的订阅上运行。结果 4 概括的是配套仓库里的一项测试，即 [Azure-AI-Gateway 的结果 3](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Azure-AI-Gateway/README_CN.md#结果-3网关的模型选择把所有难题都交给了较大的模型)，它的脚本和原始响应都在那里。12 月 3 日用发布的脚本重放，复现了结果 1，没有复现结果 2；[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#12-月-3-日的重放) 逐个窗口列出了重放结果，日志和原始文件在 [`results/replay/`](results/replay/)。[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#每项测试及其结果) 还列出了每项测试的结果、测试环境、每个阶段的用时和运行中出过的问题。11 月 30 日运行的控制台日志和保存的响应在 [`results/`](results/)，各项结果的数字在 [`results/summary.json`](results/summary.json)；[`docs/TESTING_CN.md`](docs/TESTING_CN.md) 说明每个脚本和离线测试做什么；图片的来源见 [`NOTICE.md`](NOTICE.md) 和 [`images/SOURCES.json`](images/SOURCES.json)。

### 结果 1：直接调用 model router，多轮和工具都能用，Auto 不需要部署

做法（Learn 的 model router 页面）：用 REST API 部署 `router-practice`，模型 `model-router` 版本 `2025-11-18`，路由模式 Balanced，路由子集（routing subset）为 `gpt-5.4-mini`、`gpt-6-sol` 和 `gpt-5.4-nano`，容量 10。资源关闭了本地密钥，所以我们在 Foundry 资源上用 Microsoft Entra 令牌调用它，并带上 `Foundry-Features: ModelRouterControls=V1Preview`，让每个响应都附带路由细节。最后调用不需要部署的 `model=auto`。控制台输出如下：

```text
PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  input='Is 17 a prime number? Answer yes or no.'  (Foundry-Features: ModelRouterControls=V1Preview)
HTTP 200  2.75 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  input='Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.'  (Foundry-Features: ModelRouterControls=V1Preview)
HTTP 200  6.03 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  input='Suggest a name for a hiking app.'
HTTP 200  1.73 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  previous_response_id=<turn 1 id>  input='Now write a one-line tagline for it.'
HTTP 200  1.86 s  model: gpt-5.4-nano
🤖 **“Find your next path, one step at a time.”**

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  tools=[get_weather]  input='What is the weather in Stockholm right now?'
HTTP 200  1.88 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions  model=router-practice  'What is 12 times 12?'
HTTP 200  1.86 s  model: gpt-5.4-nano-2026-03-17

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=auto  input='Is 17 a prime number? Answer yes or no.'
HTTP 200  3.22 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=auto  input='Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.'
HTTP 200  6.72 s  model: gpt-6-luna
```

| 调用 | 回答的模型 | 排序用时（ms） | 会话亲和 |
|---|---|---|---|
| `router-practice`，简单题 | `gpt-5.4-nano` | 25 | initialize |
| `router-practice`，难题 | `gpt-5.4-nano` | 29 | initialize |
| `router-practice`，第 1 轮 | `gpt-5.4-nano` | 34 | initialize |
| `router-practice`，带 `previous_response_id` 的第 2 轮 | `gpt-5.4-nano` | 29 | retain |
| `router-practice`，工具 `get_weather` | `gpt-5.4-nano` | 25 | initialize |
| `router-practice`，Chat Completions | `gpt-5.4-nano` | 27 | initialize |
| `auto`，简单题 | `gpt-5.4-nano` | 26 | initialize |
| `auto`，难题 | `gpt-6-luna` | 26 | initialize |

排序用时和会话亲和取自每个响应的 `model_selection_details`。lab 28 的 10 个提示词用 Chat Completions 发给 `router-practice`，全部由 `gpt-5.4-nano` 回答，每个用时 1.43 到 7.16 s。

要点：

- **多轮和工具都能用。** 用 `previous_response_id` 串起来的第二轮保持了同一个模型（会话亲和为 `retain`）。工具调用返回了函数调用 `get_weather`，参数为 `{"city":"Stockholm"}`。
- **用这个路由子集时，Balanced 模式每次都选了其中最小的模型。** `router-practice` 给每个提示词都选了 `gpt-5.4-nano`，包括[结果 4](#结果-4通过-ai-gateway-时model-router-只负责排序回答的是我们自己的部署)里网关模型选择交给 `gpt-6-sol` 的那些难题。两边的候选模型不同（网关别名后面没有 `gpt-5.4-nano`），所以这两个结果不能用来比较两种路由方式。
- **Auto 从 router 自己的模型池里挑选。** 难题由 `gpt-6-luna` 回答，而我们的资源并没有部署这个模型。Learn 给出的模型池规模是 45 个模型（截至 2026 年 11 月 18 日）。
- **本测试全部 18 次调用，每次排序用时 23 到 34 ms。**

### 结果 2：11 月 30 日路由请求转到了我们自己的部署上，12 月 3 日没有

做法（Learn，“路由请求优先交给自己的部署”，预览版）：在[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)里，`router-practice` 选了 `gpt-5.4-nano`，而当时我们的资源没有这个部署，所以那些请求用的是 router 自管的容量。UTC 03:43:15 我们部署了 `gpt-5.4-nano` 2026-03-17，等了 120 s，再次把 lab 28 的提示词发给 `router-practice`：Balanced 模式 10 个，要求 Quality 的 2 个（窗口 B）；稍后再发那 10 个（窗口 C）。没有一个请求点名 `gpt-5.4-nano` 部署。Azure Monitor 按部署、按分钟统计的 `ModelRequests`：

| 窗口（UTC，11 月 30 日） | 时间点 | 发给 `router-practice` 的请求 | 计在 `router-practice` 上 | 计在我们的 `gpt-5.4-nano` 上 |
|---|---|---|---|---|
| A，03:41–03:42 | 部署之前 | 16 | 17 | 0 |
| B，03:45–03:46 | 部署命令发出 2.2 分钟后 | 12 | 9 | 6 |
| C，03:54–03:55 | 部署命令发出 11.1 分钟后 | 10 | 0 | 20 |

要点：

- **到窗口 C，所有路由请求都跑在我们的部署上。** `router-practice` 上的计数为 0，说明没有请求用 router 自管的容量。按 Learn 的说明，由你的部署回答的请求按该部署的用量计费，另加 model router 的路由费。
- **切换是逐步生效的。** 部署命令发出 2.2 分钟后，12 个请求里有 3 个用上了它，前提是我们的部署回答的请求会被计两次（见下一条）。
- **被计了两次（我们的推断）。** 窗口 C 的 10 个请求在我们的部署上计成 20；窗口 B 也能用这个解释对上：假设 9 个由 router 容量回答、各在 `router-practice` 名下计一次，3 个由我们的部署回答、各计两次。也就是说，我们的部署回答的请求看起来被计了两次，两次都记在我们的部署名下。窗口 A 的 16 个请求计成 17，多出的一个我们无法解释。
- **一个请求计几次可能取决于 API（同样是推断）。** 窗口 B 和 C 只发了 Chat Completions 请求。当天稍后，在我们的部署已经存在时，我们把窗口 A 的调用（其中有 Responses API 请求）又发了一遍：发给 `router-practice` 的 16 个请求，我们部署上的计数少于这批请求数的两倍，`router-practice` 上又出现了一次无法解释的计数。这个指标适合用来看是哪个部署回答了请求，不适合用来数请求。

**12 月 3 日的重放没有复现这一点。** 我们在同一订阅的一个新资源组里，从零开始把发布的脚本又跑了一遍，等待时间相同（[`results/replay/`](results/replay/)）；之后把 10 个提示词再发了两次，一次发到这个资源上（窗口 D），一次发到我们 11 月 30 日那次运行的资源上（窗口 E），那里的 `gpt-5.4-nano` 在 11 月 30 日计下了窗口 C 的全部请求。窗口 B 到 E 的每个响应都写着 `gpt-5.4-nano-2026-03-17`，和 11 月 30 日一样，但 Azure Monitor 把每个路由请求都计在 `router-practice` 上：

| 窗口（UTC，12 月 3 日） | 时间点 | 发给 `router-practice` 的请求 | 计在 `router-practice` 上 | 计在我们的 `gpt-5.4-nano` 上 |
|---|---|---|---|---|
| A，07:21–07:22 | 部署之前 | 16 | 17 | 0 |
| B，07:24–07:25 | 部署命令发出 2.1 分钟后 | 12 | 12 | 0 |
| C，07:33–07:34 | 部署命令发出 11.0 分钟后 | 10 | 10 | 0 |
| D，07:40 | 窗口 C 之后，同一个资源 | 10 | 10 | 0 |
| E，07:40–07:41 | 在我们 11 月 30 日那次运行的资源上 | 10 | 10 | 0 |

所以 12 月 3 日，两个资源都没有把路由请求计在我们的部署上。从客户端看，分不清是 model router 不再让我们的部署处理这些请求，还是 Azure Monitor 不再把它们计在我们的部署名下：两种情况下响应里的模型名都一样。Learn 的 [Use your own deployments for routed requests](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-configure#use-your-own-deployments-for-routed-requests) 说这项功能不需要开启，没有给出新部署多久之后生效，并指出从响应里看不出处理请求的是你的部署还是 router 管理的容量。在指望用上自己部署的容量和价格之前，先像第 5 步那样，用 Azure Monitor 按部署统计的 `ModelRequests` 核对你自己的资源。

<img src="images/official_learn_model-router-request-flow.png" width="900" alt="Microsoft Learn 的示意图，说明 model router 如何路由一个请求。请求里的 model 是 model-router。第 1 步，找出符合条件的模型：模型池或子集、区域，以及请求需要的工具、JSON schema 或图片。第 2 步，按路由模式 Balanced、Quality 或 Cost 为提示词排序。第 3 步，在本资源里为排第一的模型选择容量：先用你的 PTU 部署；没有，或遇到可重试的错误时，用你的按量付费部署；再不行用 router 管理的容量；仍然失败就换排名下一位的模型。响应里写明回答的模型。">

来源：Microsoft Learn 页面 [How model router works in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-router-how-it-works) 的配图，原样展示。本结果测的就是第 3 步“选择容量”：我们的 `gpt-5.4-nano` 是按量付费（Global Standard）部署，在这个顺序里排第二，排在 router 管理的容量前面。

### 结果 3：Messages API 能路由 Claude 模型

做法（Learn 的 model router 页面，Messages API，预览版）：我们的测试订阅部署不了 Claude，Marketplace 拒绝购买，提示 `This subscription is internal or sandbox. Only $0.00 products or test products can be purchased.`（大意：内部或沙盒订阅只能购买免费产品或测试产品）。所以我们改用第二个订阅（East US 2）里已有的一个 Foundry 资源，上面有 13 个 Claude 部署，用 Microsoft Entra 令牌直接调用 `/anthropic/v1/messages`：

```text
PS> POST https://<claude-foundry-account>.services.ai.azure.com/anthropic/v1/messages  model=auto  max_tokens=1024  'Is 17 a prime number? Answer yes or no.…'
HTTP 200  4.22 s  model: claude-opus-5-5  usage in/out: 26/5
routing: mode balanced  attempts claude-opus-5-5=200  latency_ms 2
🤖 Yes

PS> POST https://<claude-foundry-account>.services.ai.azure.com/anthropic/v1/messages  model=auto  max_tokens=1024  'Prove that the square root of 2 is irrational, then generali…'
HTTP 200  9.56 s  model: claude-opus-5-5  usage in/out: 47/1024
routing: mode balanced  attempts claude-opus-5-5=200  latency_ms 2
🤖 # Part 1: √2 is irrational **Claim.** There are no integers $a, b$ with $b \neq 0$ such that $\left(\tfrac{a}{b}\right)^2 = 2$. **Lemma.** If $a^2$ is even, then $a$ is even. *Proof.* We prove the contrapositive. If $a$

PS> POST https://<claude-foundry-account>.services.ai.azure.com/anthropic/v1/messages  model=claude-opus-5-5-fast  max_tokens=1024  'Is 17 a prime number? Answer yes or no.…'
HTTP 200  1.14 s  model: claude-opus-5-5  usage in/out: 26/5
```

要点：

- **两个提示词 Auto 都选了 `claude-opus-5-5`**，模式为 Balanced；每次排序用时 2 ms。
- **难题的回答停在我们设的上限**：1,024 个输出 token，`max_tokens` 为 1,024。
- **直接调用部署 `claude-opus-5-5-fast` 用了 1.14 s**，响应体里的模型名是 `claude-opus-5-5`。
- Learn 对网关的说明：Claude 模型不能和 OpenAI 模型放在同一个别名下，因为同一别名背后的模型必须使用同一种 API 格式。

### 结果 4：通过 AI Gateway 时，model router 只负责排序，回答的是我们自己的部署

做法（微软 AI Gateway 实验的 lab 28，在配套仓库里实测并记录，见 [Azure-AI-Gateway 的结果 3](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Azure-AI-Gateway/README_CN.md#结果-3网关的模型选择把所有难题都交给了较大的模型)；脚本和原始响应都在那里）：网关别名 `auto` 下面是我们的两个部署 `gpt-5.4-mini` 和 `gpt-6-sol`，优先级都是 0，开启自动选模型（预览版）。在门户里，这对应 **Choose a model based on the prompt** 选项：

<img src="images/ui_create_alias_choose_model.png" width="620" alt="AI Gateway 门户，Create alias 的 Auto model selection (preview) 步骤：勾选了 Choose a model based on the prompt。提示：预览期间模型选择不额外收费，后端模型的用量照常计费，正式发布后将收取 Microsoft Foundry model router 的费用。Objective 选中 Balanced，另有 Quality 和 Cost 可选。">

我们在 AI Gateway 门户里的截图，2026 年 11 月 25 日截于同一订阅里的一个网关；做了裁剪，其他没有改动。配套仓库那次运行里，lab 28 的 10 个提示词（5 道简单题、5 道难题）在三种目标下经这个别名发出：

| 目标（objective） | 简单题：`gpt-5.4-mini` / `gpt-6-sol` | 难题：`gpt-5.4-mini` / `gpt-6-sol` |
|---|---|---|
| Balanced，设在别名上 | 2 / 3 | 0 / 5 |
| Cost，设在别名上 | 2 / 3 | 0 / 5 |
| Quality，别名设为 Cost 时由调用方指定 | 2 / 3 | 0 / 5 |

要点：

- **三种目标下，所有难题都交给了 `gpt-6-sol`**，简单题每次的分法也一样。在这两个候选模型和这 10 个提示词上，换目标没有带来任何变化。
- **网关只借用了排序这一步。** 整个过程没有 model router 部署：网关把提示词和别名里的模型发给 model router，model router 给它们排序，回答请求的是我们自己的部署，按它自己的价格计费。
- **候选模型由你决定。** 在[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)里直接调用时，`router-practice` 给同样的难题选了 `gpt-5.4-nano`；那个路由子集里有 `gpt-5.4-nano`，网关别名里没有，所以这两个结果不能用来比较两种路由方式。

<img src="images/official_learn_model-router-ai-gateway.png" width="900" alt="Microsoft Learn 中 AI Gateway 自动选模型的示意图：应用调用一个模型别名；网关执行它的控制策略；model router 给别名下的模型排序；优先顺序和权重选出一个后端；由这个后端回答请求。">

来源：Microsoft Learn 页面 [Use model router with AI Gateway](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway) 的配图，原样展示。model router 负责给模型排序；真正回答请求的是你自己的后端，按它自己的价格计费。

<img src="images/ui_trace_hard_prompt.png" width="900" alt="AI Gateway 门户中发给别名 auto 的一个请求的 trace：POST /default/models/*，inbound 37 ms，其中 routing selection 33 ms、model-router.rank 31 ms；随后 backend 5.71 s，其中 chat gpt-6-sol 5.70 s、HTTP POST /openai/v1/chat/completions 5.70 s。">

我们在 AI Gateway 门户里截的一个难题请求的 trace，2026 年 11 月 26 日，同一个网关：**routing selection** 用了 33 ms，其中 `model-router.rank` 31 ms；调用后端 `gpt-6-sol` 用了 5.71 s。

Learn 对两种用法的比较（截至 2026 年 11 月 17 日，引自[该页面](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway#when-to-use-ai-gateway-or-model-router-directly)）：

| 考虑因素 | 直接调用 model router | AI Gateway 自动选模型（预览版） |
|---|---|---|
| 能选的模型 | model router 的模型池 | 别名背后的模型，可来自 model router 支持的任何提供方 |
| 谁来回答每个请求 | 同一 Foundry 资源里如果有选中模型的部署，就由你自己的这个部署回答（预览版）：OpenAI 模型先用预配吞吐量（provisioned throughput），再用按需付费；没有这样的部署时，用 router 自管的容量 | 始终是你的某个后端；由别名的优先顺序、优先级和权重决定是哪一个 |
| 多轮 Responses API | model router 每一轮都重新排序 | 带 `previous_response_id` 的后续轮次直接交给上一轮的后端，不再排序 |
| 工具和参数 | 丢掉选中模型不支持的可选参数 | 选中的模型不支持某个参数时返回错误 |
| 计费 | 每 100 万输入 token 收一笔路由费，加上选中模型的用量 | AI Gateway 自己的费用，加上后端的用量；预览期间不收 model router 的费用 |

### 耗时与费用

| 阶段 | 2026 年 11 月 30 日运行中的实测值 |
|---|---|
| model router 部署和窗口 A 的调用（第 4 步） | 1.7 分钟 |
| 优先用自己的部署（第 5 步） | 脚本共 4.0 分钟，前后跨 11.8 分钟，因为窗口 C 要在部署大约 10 分钟后才发 |
| 自己的部署接手路由请求 | 11 月 30 日，部署命令发出 11.1 分钟后的窗口 C 全部计在它上面，2.2 分钟后的窗口 B 只有一部分（[结果 2](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)）；12 月 3 日，没有一个窗口计在它上面 |
| 排序，每次调用 | 23 到 34 ms |
| Messages API 调用（第 6 步） | 0.5 分钟 |

每个阶段的开始和结束时间见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#每个阶段用了多长时间)。

费用：Azure Cost Management 对运行所用的资源组，2026 年 11 月 30 日（UTC）计费 0.17 美元。这个资源组里还有配套仓库 [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway) 的测试；本测试那一行是 0.0138 美元：

| 账单项目，2026 年 11 月 30 日（UTC） | 测试 | 美元 |
|---|---|---|
| `gpt-6-sol` 的 token | AI Gateway | 0.1159 |
| `gpt-5.4-mini` 的 token | AI Gateway | 0.0319 |
| `gpt-5.4-nano` 和 `gpt-6-luna` 的 token，model router 路由费 | model router | 0.0138 |
| Microsoft Defender for AI Services：我们订阅开启的安全方案，步骤不会开启它 | 两项都有 | 0.0020 |
| Log Analytics 接入网关的 OpenTelemetry 数据 | AI Gateway | 0.0020 |
| Azure AI Gateway | AI Gateway | 账单里没有这一项 |
| 合计 | 两项都有 | 0.1658 |

不在这份账单里的：[结果 3](#结果-3messages-api-能路由-claude-模型) 的 Messages API 调用，计在第二个订阅上；12 月 3 日的重放，我们 12 月 3 日查询时 Cost Management 里还没有它的记录。按天、按计量项的全部费用见 [`results/cost.json`](results/cost.json)。

### 本测试没有覆盖的内容

- 由预配吞吐量（PTU）部署承接路由请求、除要求 Quality 以外的按请求控制项、超过一次后续轮次的会话亲和，以及路由子集里的 Claude 模型：测试订阅部署不了 Claude。
- 逐个新模型、Foundry 门户里 model router 的 Monitor 选项卡和评估，以及 model router 配合 agent 与编程工具使用。
- 并发压力：每个请求都是从一台电脑单独发出的。
- 11 月 30 日的运行没有门户截图：本页的两张门户截图来自我们较早在同一订阅一个网关上的运行。

## Ignite 2026 的说法与我们的实测

| 说法 | 来源 | 我们的实测 | 本次运行中成立吗？ |
|---|---|---|---|
| Auto（预览版）：把 `"model"` 设为 `"auto"`，不用部署 | Foundry 博客配图；Learn | 在没有为它做任何部署的资源上，`auto` 给出了回答；难题由我们没有部署的 `gpt-6-luna` 回答（[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)） | 成立 |
| 原生支持 Responses API，包括多轮和工具 | Learn | 经 `router-practice` 完成了带 `previous_response_id` 的第二轮和一次函数调用（[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)） | 成立 |
| 给 Claude 模型用的 Messages API（预览版） | Foundry 博客配图；Learn | 两个提示词 Auto 都选了 `claude-opus-5-5`（[结果 3](#结果-3messages-api-能路由-claude-模型)） | 成立 |
| 按请求的控制项（预览版） | Foundry 博客配图；Learn | 两个请求用 `routing_config` 要求 Quality，响应里的模式是 `quality`（[结果 2](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)） | 就模式而言成立 |
| 会话亲和（预览版），现在也支持 Responses API | Foundry 博客配图；Learn | 第二轮保持了同一个模型，判定为 `retain`（[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)） | 就一次后续轮次而言成立 |
| 优先用你自己的部署（预览版）：先 PTU，再按量付费 | Foundry 博客配图；Learn | 我们把 `gpt-5.4-nano` 部署为 Global Standard 之后，10 个路由请求没有一个用 router 容量（[结果 2](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)）；PTU 没有测 | 11 月 30 日就按量付费部署而言成立；12 月 3 日没有复现 |
| AI Gateway（预览版）：为网关的模型别名自动选模型 | Foundry 博客配图；Learn | 三种目标下所有难题都交给了 `gpt-6-sol`（[结果 4](#结果-4通过-ai-gateway-时model-router-只负责排序回答的是我们自己的部署)） | 成立 |
| 新模型、agent 与编程工具、评估与监控 | Foundry 博客配图；Learn | 没有测 | 没有测 |

## 操作步骤

这些步骤在你自己的订阅里跑同样的测试。它们会创建一个资源组，里面有一个 Foundry 资源及其部署，以及给你的一个角色分配；最后一步删除这个资源组。第 6 步调用你已有的一个 Foundry 资源。要通过 AI Gateway 使用 model router，按 [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway) 的第 1 到 5 步做。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取本仓库和官方 labs 的提示词，跑离线测试 | `git clone`、`python -m unittest` | 没有测 |
| 2 | 你的电脑 | 登录、设置变量、检查配额 | `az login`、`python scripts/preflight.py` | 没有测 |
| 3 | Azure | Foundry 资源、两个部署、给你的 Foundry User 角色 | `scripts/s00_foundry.ps1` | 没有测：11 月 30 日由 AI Gateway 测试的第一阶段创建 |
| 4 | Foundry | model router 部署；Responses API、多轮、工具、Chat Completions、Auto | `scripts/s04_router_setup.ps1`、`s04_router_calls.ps1` | 1.7 分钟 |
| 5 | Foundry、Azure Monitor | 优先用自己的部署 | `scripts/s04c_reuse.ps1`、`s04e_reuse_window_c.ps1`、`s04d_metrics.py` | 脚本共 4.0 分钟，前后跨 11.8 分钟 |
| 6 | Foundry，可选 | 用 Messages API 调 Claude | `scripts/s04f_messages.ps1` | 0.5 分钟 |
| 7 | 你的电脑 | 把你的运行结果汇总成数字 | `python scripts/build_results.py --run out --out out/summary.json` | 几秒 |
| 8 | Azure | 删除所有资源 | `scripts/remove.ps1 -Delete` | 没有测：我们没有运行 |

前提条件：

- **一个可以使用 model router 的订阅和区域**，并有以下 Global Standard 配额：`gpt-5.4-mini`（2026-03-17）、`gpt-6-sol`（2026-09-22）和 `gpt-5.4-nano`（2026-03-17）容量各 50，`model-router`（2025-11-18）容量 10。`scripts/preflight.py` 会列出你的配额。我们用的是瑞典中部。
- **权限。** `s00_foundry.ps1` 会在新资源上给你授予 Foundry User 角色，需要资源组上的 Owner 或 User Access Administrator 角色；各阶段用你的 Microsoft Entra 令牌调用这个资源。我们以订阅 Owner 的身份运行。
- **工具。** PowerShell 7、Azure CLI、Python 3.10 或更高版本（只用标准库）和 Git。测试环境：Windows 11，PowerShell 7.7.0，Azure CLI 2.93.0，Python 3.13.15；下面那次重放用的是 PowerShell 7.6.10、Azure CLI 2.91.0 和 Python 3.12.10。
- **官方 AI Gateway labs 的提示词**，提交 `feac191`：脚本从你的克隆里读取 lab 28 的 `prompts.json`。第 1 步会获取它。
- **只有第 6 步需要**：一个带 Claude 部署的 Foundry 资源，所在订阅能购买 Marketplace 产品，并且你有用 Microsoft Entra ID 调用它的角色。
- **费用。** 模型调用按部署的价格、按 token 计费，model router 还按每 100 万个输入 token 收路由费（见[结果 4](#结果-4通过-ai-gateway-时model-router-只负责排序回答的是我们自己的部署)里 Learn 的表格）。步骤里没有预配（provisioned）类的部署。实测那次运行的费用见[耗时与费用](#耗时与费用)。

执行边界。结果来自 2026 年 11 月 30 日实际运行的脚本。为了发布本仓库，脚本改成从环境变量读取名称和目录，`common.ps1` 只保留 model router 各阶段用到的部分，`s00_foundry.ps1` 和 `remove.ps1` 是新加的（[清单](docs/RESULTS_CN.md#发布的脚本和实际运行时的差别)）。2026 年 12 月 3 日，我们在同一订阅的一个新资源组里，从零开始把发布的脚本跑了一遍：

- **按发布版本运行**：`preflight.py`（第 2 步）；`s00_foundry.ps1`（第 3 步）；`s04_router_setup.ps1` 和 `s04_router_calls.ps1`（第 4 步）；`s04c_reuse.ps1`、`s04e_reuse_window_c.ps1` 和 `s04d_metrics.py`（第 5 步）；不带 `-Delete` 的 `remove.ps1`（第 8 步）。每个都以 PASS 或 DONE 行结束，或退出码为 0。重放复现了结果 1，没有复现结果 2（[各个窗口](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)）；它的日志、原始文件和汇总在 [`results/replay/`](results/replay/)。
- **重放后修正**：`build_results.py`（第 7 步）在重放的目录上输出 `BUILD_RESULTS=FAIL no s04f_messages_*.log with STAGE4F=PASS/DONE` 并停止，因为可选的第 6 步不在这次重放里。现在它会跳过第 6 步，并生成了 `results/replay/summary.json`；离线测试两种情况都检查。
- **没有再跑**：第 1 步（本仓库发布后才能克隆）、`s04f_messages.ps1`（第 6 步，需要另一个带 Claude 部署的订阅），以及 `remove.ps1` 的删除模式。

### 1. 获取代码和提示词，跑离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Model-Router
cd Agents/Foundry-Model-Router
python -m unittest discover -s tests

git clone https://github.com/Azure/aigateway.git $HOME/aigateway
git -C $HOME/aigateway checkout feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65
```

这些测试不需要登录，最后输出：

```text
Ran 15 tests in <n>s

OK
```

### 2. 登录、设置变量

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:ROUTER_LABS            = "$HOME/aigateway/labs"
$env:ROUTER_RESOURCE_GROUP  = "<new resource group, used only for this test>"
$env:ROUTER_LOCATION        = "swedencentral"
$env:ROUTER_FOUNDRY_ACCOUNT = "<globally unique name for the Foundry resource>"
python scripts/preflight.py
```

`preflight.py` 不做任何改动。它打印登录的账号、资源提供程序、上述四个模型的配额（model router 那一行名为 `OpenAI.GlobalStandard.ModelRouter`）、该区域提供的版本，以及资源组是否存在，并把同样的内容存到 `out/raw/preflight.json`。可选：`ROUTER_OUT` 设置输出目录（默认为 `out`）。命令里尖括号中的值换成你自己的：新资源组只用于本测试，Foundry 资源名要全局唯一。脚本使用 Azure CLI 的登录状态，不读取任何密钥。

### 3. 创建 Foundry 资源

```powershell
./scripts/s00_foundry.ps1
```

它创建资源组和带部署 `gpt-5.4-mini`、`gpt-6-sol` 的 Foundry 资源，并在资源上给你授予 Foundry User 角色。最后输出：

```text
🔐 You have the Foundry User role on <foundry-account>; it can take a few minutes to apply
[<time>] STAGE0=PASS
```

每个阶段脚本都把控制台日志写到 `out/console/`，把要保留的响应写到 `out/raw/`，最后一行是 `STAGE<n>=PASS` 或 `STAGE<n>=DONE`。阶段编号沿用 11 月 30 日的运行，那次运行里第 4 阶段是 model router 部分。

### 4. 部署 model router 并调用

```powershell
./scripts/s04_router_setup.ps1          # model router deployment router-practice
./scripts/s04_router_calls.ps1          # window A: Responses, turns, a tool, Chat Completions, Auto
```

`s04_router_setup.ps1` 用 REST API 部署 `router-practice`，并列出资源上的部署。`s04_router_calls.ps1` 发出[结果 1](#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)的那些调用，再发 lab 28 的 10 个提示词；第 3 步的角色还没生效时，它遇到 HTTP 401 或 403 会每 20 s 重试一次。最后打印自己的时间窗口，例如 `STAGE4B=DONE window 2026-11-30T03:41:24Z .. 2026-11-30T03:42:35Z`。如果你的订阅能购买 Claude，`s04_router_setup.ps1 -Claude -Org <organization> -Industry <industry> -Country <country>` 还会把两个 Claude 模型部署进路由子集。

### 5. 优先用自己的部署

```powershell
./scripts/s04c_reuse.ps1                # deploys gpt-5.4-nano, waits 120 s, window B
./scripts/s04e_reuse_window_c.ps1       # run it about 10 minutes later: window C
python scripts/s04d_metrics.py <start of window A, UTC> <end of window C plus 5 minutes, UTC>
```

Azure Monitor 大约 2 分钟后才能看到这些请求；`s04d_metrics.py` 按分钟和部署打印它们，并存到 `out/raw/`。预期看到[结果 2](#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)的规律：部署 `gpt-5.4-nano` 之前，请求记在 `router-practice` 上；`gpt-5.4-nano` 开始承接路由请求后，请求记在 `gpt-5.4-nano` 上。

### 6. 可选：用 Messages API 调 Claude

```powershell
az account set --subscription <subscription of the Foundry resource with Claude deployments>
$env:ROUTER_CLAUDE_ACCOUNT        = "<that Foundry resource>"
$env:ROUTER_CLAUDE_RESOURCE_GROUP = "<its resource group>"
$env:ROUTER_CLAUDE_DIRECT_DEPLOYMENT = "<a Claude deployment to call directly, default claude-opus-5-5-fast>"
./scripts/s04f_messages.ps1
az account set --subscription <your test subscription>
```

它列出该资源的 Claude 部署，并发出[结果 3](#结果-3messages-api-能路由-claude-模型)的三个调用。

### 7. 把你的运行结果汇总成数字

```powershell
python scripts/build_results.py --run out --out out/summary.json
```

```text
BUILD_RESULTS=WRITTEN out\summary.json (<n> chars)
```

`out/summary.json` 的键和 [`results/summary.json`](results/summary.json) 相同，可以逐项对比你的运行和我们的运行。对每个阶段，脚本取以 PASS 或 DONE 行结束的最新日志；缺少所需的日志、表格或数值时，它停下并输出 `BUILD_RESULTS=FAIL` 和缺少的内容，不会自行补上空缺。只有可选的第 6 步可以缺少，这时 `messages_api_claude` 为 `null`。不带参数时，它从 `results/` 重建 `results/summary.json`；`--check` 检查已提交的文件是否最新。

### 8. 删除这些步骤创建的资源

```powershell
./scripts/remove.ps1           # lists what is in the resource group
./scripts/remove.ps1 -Delete   # deletes the group and purges the Foundry resource
```

资源组已删除、且没有残留软删除的 Foundry 资源时，它以 `REMOVE=PASS` 结束。它会删除整个资源组，所以 `ROUTER_RESOURCE_GROUP` 要指向一个只放本测试资源的资源组。我们保留了资源，没有运行删除模式。

### 某一步停下来时

| 你看到的 | 含义 | 怎么办 |
|---|---|---|
| `Set the environment variable <NAME> (README, step 2)` | 缺少第 2 步的某个变量 | 设置后重跑这一步 |
| 刚做完第 3 步，Foundry 资源返回 HTTP 401 或 403 | 你的 Foundry User 角色还没生效 | `s04_router_calls.ps1` 每 20 s 重试一次；如果它放弃了，等几分钟再跑一次 |
| `Failed to list key. disableLocalAuth is set to be true` | Foundry 资源关闭了本地密钥 | 正常现象：脚本用 Entra 令牌调用它 |
| `s04_router_setup.ps1 -Claude` 停下：部署 Claude 需要填组织、行业和国家，或者 router 部署拒绝了没有部署的 Claude 模型 | 11 月 30 日是 Claude 部署先失败了 | 先把 Claude 模型部署成功，再把它们加进路由子集；或者不带 `-Claude` 运行 |
| 部署 Claude 时出现 Marketplace 错误 `This subscription is internal or sandbox` | 这个订阅不能购买 Marketplace 产品 | 去掉 `-Claude` 并跳过第 6 步，或者换一个订阅 |
