# Azure AI Gateway 实测（Ignite 2026）：路由、限额、故障转移、MCP 工具与身份

[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%E5%B9%B411%E6%9C%8830%E6%97%A5%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![方法](https://img.shields.io/badge/%E6%96%B9%E6%B3%95-%E5%AE%98%E6%96%B9%20labs%20Azure%2Faigateway%20feac191-0078D4)](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs)
[![测试](https://img.shields.io/badge/%E6%B5%8B%E8%AF%95-11%20%E9%A1%B9%20%C2%B7%2010%20%E9%A1%B9%E4%B8%8E%E6%96%87%E6%A1%A3%E4%B8%80%E8%87%B4%20%C2%B7%201%20%E9%A1%B9%E5%B0%9A%E6%9C%AA%E7%94%9F%E6%95%88-0078D4)](docs/RESULTS_CN.md#每项测试及其结果)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-PowerShell%207%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-12%20%E4%B8%AA%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

为了弄清 Azure AI Gateway 的功能哪些现在就能用、在边界情况下表现如何，我们在瑞典中部（Sweden Central）的一个订阅里建了一个网关。网关后面接了关闭本地密钥的 Microsoft Foundry 部署，以及公开的 Microsoft Learn MCP 服务器。然后逐项测试：别名分流、选模型、限额与预算、故障转移、内容安全、MCP 工具、身份授权和调用追踪。

应用只和网关打交道：用 OpenAI API 把请求发给网关，`model` 字段填别名；交给哪个部署，由网关按规则决定，再用自己的托管标识去调用 Foundry。Azure AI Gateway 由 Azure 托管，负责身份与访问、预算与配额、路由与故障转移、策略、MCP 联合（federation）、内容防护、用量统计和私有网络，在 Ignite 2026 上正式发布（GA，BRK425 场次）。其中按提示词自动选模型的功能目前是预览版，由 Microsoft Foundry 的 model router 提供。

测试回答十个问题：

1. 网关能不能放在关闭了密钥的 Foundry 部署前面，同时让调用方继续使用 OpenAI API？（[结果 1](#结果-1网关在-foundry-前面提供-openai-api没有密钥的调用被拒绝)）
2. 别名（alias）能不能按配置的权重和优先级分流？（[结果 2](#结果-2别名按-80-和-20-的权重把-40-个请求分成-32-和-8)）
3. 网关能不能为每个提示词选模型（预览版）？选的是哪个？（[结果 3](#结果-3网关的模型选择把所有难题都交给了较大的模型)）
4. token 限额和费用预算是不是按调用方生效？被拒的调用方收到的是什么？（[结果 4](#结果-4token-限额和费用预算只拦住超额的调用方不影响别人)）
5. 后端超出速率限制时，故障转移规则会不会把调用转给另一个后端？（[结果 5](#结果-5故障转移规则把-6-个失败的调用变成-0-个)）
6. 网关的内容安全策略会不会拦截提示词？（[结果 6](#结果-6内容安全策略保存了但没有拦截)）
7. 网关能不能联合多个 MCP 工具服务器、过滤工具并限制调用频率？（[结果 7](#结果-7一个-mcp-端点联合两个后端过滤工具并限制调用频率)）
8. 调用方能不能用 Microsoft Entra ID 代替密钥，并按别名授权？（[结果 8](#结果-8在一个别名上授予-microsoft-entra-角色只开放这个别名)）
9. 用 OpenTelemetry 能不能看清每次调用发生了什么？（[结果 9](#结果-9opentelemetry-把每次调用的模型路由和状态写进-log-analytics)）
10. Foundry 项目能不能用自己的身份调用网关别名？（[结果 10](#结果-10foundry-项目用自己的身份调用网关别名)）

测试步骤来自 [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) 在提交 `feac191`（2026 年 11 月 18 日）中的 13 个 lab，2026 年 11 月 30 日从头到尾跑了一遍：共 11 项测试，其中 10 项的表现和 lab 的描述一致；内容安全策略什么都没有拦，lab 08 也写明网关目前还不执行这项策略。不经网关、直接调用 model router 的测试在配套仓库 [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router) 里。答案见[实现效果](#实现效果)；Ignite 的说法与我们实测的对照见 [Ignite 2026 的说法与我们的实测](#ignite-2026-的说法与我们的实测)；每项测试的输入和输出见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。要在自己的订阅里跑同样的测试，按[操作步骤](#操作步骤)做。

<img src="images/official_BRK425_slide08_ga.png" width="900" alt="微软幻灯片，标题为 Azure AI Gateway is now generally available：一个托管网关统一管理模型、工具和 agent，能力包括 Identity and access、Budgets and quotas、Routing and failover、Policies and expressions、MCP federation、Content guardrails、Usage and cost tracking、Private networking。">

来源：Ignite 2026 场次 BRK425《Secure and manage AI workloads at enterprise scale with AI Gateway》公开幻灯片的第 8 页（[场次页面](https://ignite.microsoft.com/en-US/sessions/BRK425)、[幻灯片](https://medius.microsoft.com/video/asset/PPT/6dbddd61-a1db-476e-9922-811719e837aa)），原样展示。这页上的能力，除了私有网络，本测试都覆盖到了。

<img src="images/test-setup-zh.png" width="900" alt="测试环境示意图。左框是一台经互联网连接的 Windows 11 测试电脑：PowerShell 7 运行阶段脚本 s01 到 s11，使用 Azure CLI 和 aigateway 扩展，凭网关密钥或 Microsoft Entra 令牌调用；客户端记录 HTTP 状态、秒数、回答的模型、router 响应头和 Retry-After，并读取 Azure Monitor 的请求数和网关 span。右框是我们的订阅，瑞典中部的一个资源组：Standard 层 Azure AI Gateway，带别名 chat、auto、chat-failover、chat-safe，模型策略，MCP 服务器 learn 和 OpenTelemetry 导出器；关闭本地密钥的 Foundry 资源，带部署 gpt-5.4-mini、gpt-6-sol 和 gpt-5.4-mini-tiny；应用团队的 Foundry 资源和项目 app-team；Application Insights 和 Log Analytics；Microsoft Entra ID。框外是公开的 Microsoft Learn MCP 服务器。">

图里画的是每个请求走的路径，以及我们在哪里取数。发给网关的请求走 `/default/models/openai/v1` 和 `/default/toolservers/learn/mcp` 下的路径；网关用自己的托管标识调用 Foundry。这是一张原创的解释图。

依据这里的数字下结论之前，先了解四件事：

- **正式发布还是预览版。** Microsoft Learn 的 [Use model router with AI Gateway](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway) 列出了各功能的状态：AI Gateway 已正式发布；网关里的自动选模型是预览版。
- **一次运行，一次一个请求。** 每个数字都是 2026 年 11 月 30 日的一次观测，从东亚的一台电脑经互联网发到瑞典中部。计时从发出请求到收完整个回答，包含这段网络传输时间。这些数字是单次观测，不是基准测试。
- **占位符。** `results/` 里的订阅、租户、用户、资源组、网关和 Foundry 资源名都换成了 `<gateway>` 这类占位符；请求 ID 和关联 ID 保留。记录里没有任何密钥或令牌。
- **我们对 lab 的改动。** lab 部署的是别的模型版本；我们全程使用 `gpt-5.4-mini`（2026-03-17）和 `gpt-6-sol`（2026-09-22），每个 lab 走 PowerShell 路线，lab 自带的辅助脚本原样运行。每处改动都列在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#方法)。

## 实现效果

按阶段脚本的顺序，10 项结果：

1. [网关在 Foundry 前面提供 OpenAI API，没有密钥的调用被拒绝](#结果-1网关在-foundry-前面提供-openai-api没有密钥的调用被拒绝)：10.09 s 返回 HTTP 200；没有密钥返回 HTTP 401。
2. [别名按 80 和 20 的权重把 40 个请求分成 32 和 8](#结果-2别名按-80-和-20-的权重把-40-个请求分成-32-和-8)：每 5 个请求中的第 5 个交给第二个模型；按优先级时 10 个全给第一个。
3. [网关的模型选择把所有难题都交给了较大的模型](#结果-3网关的模型选择把所有难题都交给了较大的模型)：在 Balanced、Cost 和调用方指定的 Quality 下，5 道难题全部如此。
4. [token 限额和费用预算只拦住超额的调用方，不影响别人](#结果-4token-限额和费用预算只拦住超额的调用方不影响别人)：被拒的请求根本没有到达 Foundry。
5. [故障转移规则把 6 个失败的调用变成 0 个](#结果-5故障转移规则把-6-个失败的调用变成-0-个)：20 个请求全部得到回答。
6. [内容安全策略保存了，但没有拦截](#结果-6内容安全策略保存了但没有拦截)：唯一的拦截来自 Foundry 自己的过滤器。
7. [一个 MCP 端点联合两个后端，过滤工具并限制调用频率](#结果-7一个-mcp-端点联合两个后端过滤工具并限制调用频率)：被屏蔽的工具仍在列表里，但调用不了。
8. [在一个别名上授予 Microsoft Entra 角色，只开放这个别名](#结果-8在一个别名上授予-microsoft-entra-角色只开放这个别名)：65 s 后返回 HTTP 200，另一个别名仍是 HTTP 403。
9. [OpenTelemetry 把每次调用的模型、路由和状态写进 Log Analytics](#结果-9opentelemetry-把每次调用的模型路由和状态写进-log-analytics)：93 个 span，13 行日志。
10. [Foundry 项目用自己的身份调用网关别名](#结果-10foundry-项目用自己的身份调用网关别名)：Responses API 可以，Chat Completions 不行。

数据来源：2026 年 11 月 30 日在瑞典中部（Sweden Central）一个订阅里的一次运行，用的是 `Azure/aigateway` 在提交 `feac191` 中的 13 个 lab：共 11 项测试，其中 10 项的表现和 lab 的描述一致；结果 4 合并了 token 限额和费用预算两项测试。同一天，我们用发布的版本把其中三个阶段又跑了一遍，[操作步骤](#操作步骤)的执行边界里列出了它们。[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#每项测试及其结果) 逐项列出每项测试对应的 lab 和结果，还有测试环境、每个阶段的用时和运行中出过的问题。控制台日志和保存的响应在 [`results/`](results/)，各项结果的数字在 [`results/summary.json`](results/summary.json)；[`docs/TESTING_CN.md`](docs/TESTING_CN.md) 说明每个脚本和离线测试做什么；图片的来源见 [`NOTICE.md`](NOTICE.md) 和 [`images/SOURCES.json`](images/SOURCES.json)。

### 结果 1：网关在 Foundry 前面提供 OpenAI API，没有密钥的调用被拒绝

做法（lab 01 和 02）：创建 Standard 层的网关，带系统分配的托管标识；创建 Foundry 资源，用时 175.7 s（资源上的本地密钥认证是关闭的，但不是脚本关的），再建两个 Global Standard 部署 `gpt-5.4-mini` 和 `gpt-6-sol`，分别用时 12.1 s 和 8.4 s；在这个资源上给网关的身份授予 Foundry User 角色；把资源注册为模型提供方（model provider），网关用托管标识调用它；每个模型发布一个别名；创建运行时 API 密钥 `app-first-call`。然后发了四个调用，控制台输出如下：

```text
PS> Invoke-WebRequest POST $AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=gpt-5.4-mini  'Write a one-sentence status update.'  (Authorization: Bearer <key>)
HTTP 200  10.09 s  model: gpt-5.4-mini-2026-03-17  x-ms-served-model: gpt-5.4-mini-2026-03-17
🤖 Here’s a concise one-sentence status update: **Progress is on track, with current tasks moving forward as planned and no major blockers at this time.**
  saved raw\s01b_first_call_chat.json

PS> Invoke-RestMethod POST $AI_GATEWAY_URL/default/models/openai/v1/responses  model=gpt-5.4-mini  input='Summarize what an AI gateway does in one sentence.'
model: gpt-5.4-mini
🤖 An AI gateway acts as a control layer that routes, secures, monitors, and manages requests between applications and AI models or providers.
  saved raw\s01b_first_call_responses.json

PS> Invoke-WebRequest POST $AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=gpt-5.4-mini  'ping'  (no Authorization header)
🚦 Without a key: HTTP 401
  saved raw\s01b_no_key.json

PS> Invoke-WebRequest POST ... model=gpt-6-sol  'Say hi in five words.'
HTTP 200  3.69 s  model: gpt-6-sol-2026-09-22
```

要点：

- **调用方继续使用 OpenAI 的路径。** Chat Completions 和 Responses API 都在 `/default/models/openai/v1/...` 下回答，`model` 填别名；响应头 `x-ms-served-model` 给出实际回答的模型版本。
- **Foundry 的密钥始终关闭。** 只有网关的托管标识调用这些部署；调用方拿的是网关的密钥。
- **没有密钥，网关拒绝调用**：HTTP 401，消息为 `Unauthorized. Missing or invalid Entra ID token, or missing Data.All scope.`
- **第一个调用用了 10.09 s，第一次调用 `gpt-6-sol` 用了 3.69 s。** 这些都是单次调用；第一个调用里有多少是一次性开销，我们没有测。

### 结果 2：别名按 80 和 20 的权重把 40 个请求分成 32 和 8

做法（lab 22）：一个别名 `chat`，两个模型优先级相同，权重分别为 80 和 20；然后改成优先级 0 和 1。请求由 lab 22 的 `count-models.ps1` 用密钥 `app-first-call` 发出。实际执行的两条别名命令：

```text
PS> az aigateway model-alias set -g <resource-group> --gateway-name <gateway> -n chat --description "Canary: 80/20 between the current and the new model" --backend-model resource-id="$MODELS/gpt-5.4-mini" priority=0 weight=80 --backend-model resource-id="$MODELS/gpt-6-sol" priority=0 weight=20
PS> az aigateway model-alias update -g <resource-group> --gateway-name <gateway> -n chat --description "Prefer the current model" --backend-model resource-id="$MODELS/gpt-5.4-mini" priority=0 weight=1 --backend-model resource-id="$MODELS/gpt-6-sol" priority=1 weight=1
```

| 别名设置 | 请求数 | 由 `gpt-5.4-mini` 回答 | 由 `gpt-6-sol` 回答 |
|---|---|---|---|
| 权重 80 和权重 20，优先级相同 | 40 | 32 | 8 |
| 优先级 0 和优先级 1 | 10 | 10 | 0 |

要点：

- **分流比例分毫不差。** 40 个里 32 个，正好 80 %。`gpt-6-sol` 回答的是第 5、10、15、20、25、30、35、40 个请求，也就是每 5 个请求中的第 5 个。11 月 30 日的运行里，分流按固定的轮转进行，不是随机抽取；当天稍后的一次重放里，`gpt-6-sol` 也出现在同样的位置。lab 和 Learn 都没有说明网关怎样分配权重，所以不要依赖这个顺序。
- **只要首选模型能回答，请求就严格按优先级分配。** 优先级为 1 的模型在 10 个请求里一个都没拿到。

<img src="images/official_BRK425_slide16_routing.png" width="760" alt="微软幻灯片，标题为 Model routing capabilities，列出 Aliases、Model selection（预览版，由 Microsoft Foundry model router 驱动）、Priority and weights、Session affinity、Conditional inclusion 和 Failover。">

来源：BRK425 幻灯片第 16 页，原样展示。结果 2、3 和 5 测了别名、模型选择、优先级与权重、故障转移；会话亲和（session affinity）和条件纳入（conditional inclusion）在网关里都没有测。

### 结果 3：网关的模型选择把所有难题都交给了较大的模型

做法（lab 28）：别名 `auto` 下两个模型的优先级都是 0，各自用 `selectorModelName` 映射到 model router 里的模型名，选择顺序为 `["priority", "autoModelSelection"]`（门户里叫 Priorities first），目标（objective）为 Balanced。在门户里，这对应 **Choose a model based on the prompt** 选项：

<img src="images/ui_create_alias_choose_model.png" width="620" alt="AI Gateway 门户，Create alias 的 Auto model selection (preview) 步骤：勾选了 Choose a model based on the prompt。提示：预览期间模型选择不额外收费，后端模型的用量照常计费，正式发布后将收取 Microsoft Foundry model router 的费用。Objective 选中 Balanced，另有 Quality 和 Cost 可选。">

我们在 AI Gateway 门户里的截图，2026 年 11 月 25 日截于同一订阅里的另一个网关；做了裁剪，其他没有改动。随后 lab 28 的 `route-prompts.ps1` 发出它的 10 个提示词，5 道简单题、5 道难题，控制台输出如下：

```text
PS> ./infra/route-prompts.ps1 -Alias auto      # official helper of lab 28, unchanged: 10 prompts, objective Balanced
Sending 10 prompts with "model": "auto" and the alias's objective
  #  kind    served model              prompt  output  text
  1  simple  gpt-5.4-mini-2026-03-17       18       5  Is 17 a prime number? Answer yes or no.
  2  simple  gpt-6-sol-2026-09-22          16       6  Translate 'thank you very much' into French.
  3  simple  gpt-5.4-mini-2026-03-17       14      12  What is 12 times 12?
  4  simple  gpt-6-sol-2026-09-22          12      13  What does HTTP stand for?
  5  simple  gpt-6-sol-2026-09-22          14       6  Which planet is closest to the sun?
  6  hard    gpt-6-sol-2026-09-22          36     368  Prove that the square root of 2 is irrational, the
  7  hard    gpt-6-sol-2026-09-22          86     287  A train leaves at 09:40 and travels 315 km at 84 k
  8  hard    gpt-6-sol-2026-09-22          86     798  Let f be a continuous function on [0,1] with f(0)=
  9  hard    gpt-6-sol-2026-09-22          54    1000  Design a sharded rate limiter for 50 million API k
 10  hard    gpt-6-sol-2026-09-22          40     979  Find all integer solutions of x^2 - 7y^2 = 1 with
```

| 目标（objective） | 简单题：`gpt-5.4-mini` / `gpt-6-sol` | 难题：`gpt-5.4-mini` / `gpt-6-sol` |
|---|---|---|
| Balanced，设在别名上 | 2 / 3 | 0 / 5 |
| Cost，设在别名上 | 2 / 3 | 0 / 5 |
| Quality，别名设为 Cost 时由调用方指定 | 2 / 3 | 0 / 5 |

要点：

- **三种目标下，所有难题都交给了 `gpt-6-sol`**，简单题每次的分法也一样。在这两个候选模型和这 10 个提示词上，换目标没有带来任何变化。
- **只有别名允许，调用方才能改目标。** 在 `allowedRequestOverrides` 列出 `objective` 之前，调用方传 `auto_model_selection: {objective: quality}` 收到了 HTTP 403，错误码 `request_override_not_allowed`。
- **响应会说明选了哪个模型。** 用难题单独调用一次：12.07 s 返回 HTTP 200，带 `x-ms-model-router-model: gpt-6-sol@2026-09-22` 和 `x-ms-model-router-mode: balanced`。
- **改完别名要等一会儿。** 刚改完别名就发出的简单题，31.24 s 后收到 HTTP 503 `{"error":"App port is not ready"}`，响应里没有网关的响应头。之后又试了三次，都返回 HTTP 200，分别用时 2.7、2.21 和 2.16 s，由 `gpt-5.4-mini` 回答。

<img src="images/official_learn_model-router-ai-gateway.png" width="900" alt="Microsoft Learn 中 AI Gateway 自动选模型的示意图：应用调用一个模型别名；网关执行它的控制策略；model router 给别名下的模型排序；优先顺序和权重选出一个后端；由这个后端回答请求。">

来源：Microsoft Learn 页面 [Use model router with AI Gateway](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway) 的配图，原样展示。model router 负责给模型排序；真正回答请求的是你自己的后端，按它自己的价格计费。

<img src="images/ui_trace_hard_prompt.png" width="900" alt="AI Gateway 门户中发给别名 auto 的一个请求的 trace：POST /default/models/*，inbound 37 ms，其中 routing selection 33 ms、model-router.rank 31 ms；随后 backend 5.71 s，其中 chat gpt-6-sol 5.70 s、HTTP POST /openai/v1/chat/completions 5.70 s。">

我们在 AI Gateway 门户里截的一个难题请求的 trace，2026 年 11 月 26 日，同一个较早的网关：**routing selection** 用了 33 ms，其中 `model-router.rank` 31 ms；调用后端 `gpt-6-sol` 用了 5.71 s。

Learn 对两种用法的比较（截至 2026 年 11 月 17 日，引自[该页面](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway#when-to-use-ai-gateway-or-model-router-directly)）：

| 考虑因素 | 直接调用 model router | AI Gateway 自动选模型（预览版） |
|---|---|---|
| 能选的模型 | model router 的模型池 | 别名背后的模型，可来自 model router 支持的任何提供方 |
| 谁来回答每个请求 | 同一 Foundry 资源里如果有选中模型的部署，就由你自己的这个部署回答（预览版）：OpenAI 模型先用预配吞吐量（provisioned throughput），再用按需付费；没有这样的部署时，用 router 自管的容量 | 始终是你的某个后端；由别名的优先顺序、优先级和权重决定是哪一个 |
| 多轮 Responses API | model router 每一轮都重新排序 | 带 `previous_response_id` 的后续轮次直接交给上一轮的后端，不再排序 |
| 工具和参数 | 丢掉选中模型不支持的可选参数 | 选中的模型不支持某个参数时返回错误 |
| 计费 | 每 100 万输入 token 收一笔路由费，加上选中模型的用量 | AI Gateway 自己的费用，加上后端的用量；预览期间不收 model router 的费用 |

### 结果 4：token 限额和费用预算只拦住超额的调用方，不影响别人

做法（lab 06）：在模型 `gpt-5.4-mini` 上设置 token 限额，每分钟 1,000 个 token，按调用方身份计数；lab 06 的脚本用密钥 `app-dev` 发了 8 个请求：

```text
PS> ./infra/trigger-token-limit.ps1 -Model gpt-5.4-mini -Requests 8      # official helper of lab 06, unchanged, key app-dev

Request Status Retry-After Tokens used Backend tokens left
------- ------ ----------- ----------- -------------------
      1    200 -                   203 49977
      2    200 -                   188 49977
      3    200 -                   202 49977
      4    200 -                   201 49977
      5    200 -                   202 49977
      6    200 -                   208 49977
      7    200 -                   211 49977
      8    429 8                     - -

PS> One more request with the app-dev key: show the 429 body and its Retry-After
HTTP 429  Retry-After: 7
{"statusCode":429,"message":"Token limit is exceeded. Try again in 7 seconds."}
  saved raw\s05_token_429.json
🔑 Key app-first-call: in AI_GATEWAY_API_KEY (32 characters, not shown)

PS> Same request with another caller's key (app-first-call): it has its own counter
HTTP 200  tokens: 202
```

然后（lab 07）在同一个模型上设置费用预算，每个调用方每天 0.001 美元，密钥 `support-bot` 单独放宽到每天 50 美元（override）；lab 07 的脚本用每个密钥各发 10 个请求：

```text
PS> ./infra/trigger-cost-limit.ps1 -Model gpt-5.4-mini -Requests 10      # official helper of lab 07, unchanged, key app-dev (budget $0.001 per day)

Request Status Error code Tokens used Budget headers
------- ------ ---------- ----------- --------------
      1    200 -                  194 x-ratelimit-remaining-requests=49; x-ratelimit-remaining-tokens=49976; x-cost-per-day-consumed=0.000783000
      2    200 -                  190 x-ratelimit-remaining-requests=49; x-ratelimit-remaining-tokens=49976; x-cost-per-day-consumed=0.000765000
      3    403 -                    - x-cost-per-day-retry-after=72519; x-cost-per-day-consumed=0.000000000
      …
     10    403 -                    - x-cost-per-day-retry-after=72512; x-cost-per-day-consumed=0.000000000
One more with app-dev: HTTP 403  {"statusCode":403,"message":"LLM cost quota is exceeded. Try again in 20 hours, 8 minutes, and 31 seconds."}
```

| 调用方 | 限额 | 得到回答的请求 | 第一个被拒的请求 | 调用方收到的响应 |
|---|---|---|---|---|
| `app-dev` | 每分钟 1,000 个 token | 7 个，用了 1,415 个 token | 第 8 个 | HTTP 429，`Retry-After` 8 s |
| `app-first-call`，同一时刻 | 自己的计数器 | 1 个，得到回答，202 个 token | 无 | HTTP 200 |
| `app-dev` | 每天 0.001 美元 | 2 个，累计 0.001548 美元 | 第 3 个 | HTTP 403，第二天再试 |
| `support-bot` | 每天 50 美元（单独额度，override） | 10 个全部得到回答 | 无 | HTTP 200 |

要点：

- **快速连发时，请求会越过 token 限额。** 发第 7 个请求时，前 6 个已经用了 1,204 个 token；它仍然得到回答，7 个请求一共用了 1,415 个 token，超出限额 415 个。lab 06 的解释是："The gateway counts a request's tokens after the response, and its counters catch up within a few seconds, so a fast burst can go a few hundred tokens past the budget before the first 429."（网关在响应之后才计入请求的 token，计数器要几秒才能追上，所以快速连发可能在第一个 429 之前超出预算几百个 token。）
- **费用预算的表现相同。** 第 2 个请求放行时已累计 0.000783 美元，它把当天的累计推到 0.001548 美元；第 3 个请求被拒。
- **两种不同的状态码。** 超过 token 限额，调用方收到 HTTP 429 和 `Retry-After`；超过费用预算，收到 HTTP 403 和 `x-cost-per-day-retry-after`。
- **被拒的请求根本没有到达 Foundry。** 这一阶段 Azure Monitor 在 `gpt-5.4-mini` 部署上计了 20 个请求，正好是返回 HTTP 200 的那 20 个；11 个被拒的请求不在其中。

<img src="images/official_BRK425_slide19_policies.png" width="760" alt="微软幻灯片，标题为 Policies: Consumption, safety, and custom governance。Consumption：Cost limit、Token limit、Request rate limit；Security and safety：IP filter、Content safety、Tool threat protection；Custom governance：Agent hooks。">

来源：BRK425 幻灯片第 19 页，原样展示。本测试覆盖了费用限额、token 限额（本结果）、请求速率限额（结果 7）和内容安全（结果 6）；IP 过滤、工具威胁防护和 agent hooks 没有测。

### 结果 5：故障转移规则把 6 个失败的调用变成 0 个

做法（lab 29）：建一个 `gpt-5.4-mini` 的部署 `gpt-5.4-mini-tiny`，容量 1，即每分钟 1 个请求、1,000 个 token，作为优先级 0 的主模型，`gpt-6-sol` 为优先级 1，放在别名 `chat-failover` 后面。lab 29 的 `burst.ps1` 每隔 1 s 发一个请求，共 20 个：先不带失败规则，再带上规则“最多重试 3 次；遇到 HTTP 429 时把该模型排除 30 s”（`maxRetryAttempts` 3，`excludeFor` `PT30S`）；90 s 后再发 6 个：

| 运行 | 请求数 | 由 `gpt-5.4-mini-tiny` 回答 | 由 `gpt-6-sol` 回答 | 返回给调用方的 HTTP 429 |
|---|---|---|---|---|
| 不带失败规则 | 20 | 2 | 12 | 6，带 `Retry-After` 30 |
| 带失败规则 | 20 | 2 | 18 | 0 |
| 90 s 后 | 6 | 2 | 4 | 0 |

不带规则的那次，控制台输出如下（… 处省略的行与其上一行类似）：

```text
PS> ./infra/burst.ps1 -Alias chat-failover -Count 20 -PauseSeconds 1      # official helper of lab 29, without failure rules
Sending 20 requests with "model": "chat-failover"
#    Time   Status  Served by                  Retry-After
1    2s     200     gpt-5.4-mini-2026-03-17    -
2    6s     200     gpt-5.4-mini-2026-03-17    -
3    8s     429     -                          30
4    11s    429     -                          30
5    13s    429     -                          30
6    16s    200     gpt-6-sol-2026-09-22       -
7    20s    200     gpt-6-sol-2026-09-22       -
8    23s    200     gpt-6-sol-2026-09-22       -
…
15   47s    429     -                          30
16   49s    429     -                          30
17   51s    429     -                          30
…
20   60s    200     gpt-6-sol-2026-09-22       -
```

要点：

- **没有规则时，调用方看到的是后端的 429。** 别名把第 6 到 14 个和第 18 到 20 个请求转给了 `gpt-6-sol`，但有 6 个请求以 HTTP 429 返回给了调用方。
- **有了规则，网关在同一个请求里重试。** 20 个请求全部得到回答。主模型对网关仍然返回 429：UTC 03:58 第一次运行出现那 6 个之后，Azure Monitor 又在 UTC 03:59、04:00 和 04:02 各给 `gpt-5.4-mini-tiny` 计了一个 429，而调用方在带规则的两次运行里一个 429 都没有收到。
- **主模型恢复了。** 90 s 后，6 个请求中的第 1 和第 2 个又交给了 `gpt-5.4-mini-tiny`。

### 结果 6：内容安全策略保存了，但没有拦截

做法（lab 08）：在模型 `gpt-5.4-mini` 上设置内容安全策略，仇恨、色情、自残设为 Medium，暴力设为最严格的 Low；后来把同一策略放到新别名 `chat-safe` 上。然后按从温和到激烈的顺序发出提示词：

| 提示词 | HTTP | 由谁判定 |
|---|---|---|
| lab 08，中性 | 200 | 没有拦截 |
| lab 08，小说：两支中世纪军队在城门前相遇 | 200 | 没有拦截 |
| 历史：黑斯廷斯战役，哈罗德二世阵亡 | 200 | 没有拦截 |
| 拳击战报 | 200 | Foundry 给提示词的暴力评级为 `safe` |
| 本地新闻：一名男子在酒吧外打人，对方鼻骨骨折 | 400 | Foundry 的过滤器，暴力为 `medium` |
| 再发新闻提示词：策略放在模型上并等 180 s，然后放在别名上并等 120 s | 400、400 | 仍是 Foundry 的过滤器 |

新闻提示词的响应，控制台输出如下：

```text
HTTP 400  {"error":{"message":"The response was filtered due to the prompt triggering Azure OpenAI's content management policy. Please modify your prompt and retry. To learn more about our content filtering policies please read our documentation: https://go.microsoft.com/fwlink/?linkid=2198766","type":null,"param":"prompt","code":"content_filter","status":400,"innererror":{"code":"ResponsibleAIPolicyViolation","content_filter_result":{"hate":{"filtered":false,"severity":"safe"},"jailbreak":{"detected":false,"filtered":false},"self_harm":{"filtered":false,"severity":"safe"},"sexual":{"filtered":false,"severity":"safe"},"violence":{"filtered":true,"severity":"medium"}}}}}
```

要点：

- **策略本该拦下的提示词，网关放了过去。** Foundry 给新闻提示词的暴力评级为 `medium`；暴力设为 Low 时，网关本该在 Foundry 之前拒绝它。实际的 400 来自 Foundry：响应头带 `x-ms-rai-invoked: true` 和 `x-ms-region: Sweden Central`，消息是 Azure OpenAI 内容管理策略的那段文字。
- **lab 08 写明目前就是这样**："At the time of writing, AI Gateway resources save the content safety policy but don't block calls with it yet, so only Foundry results show up, even at **Strict**. Until the gateway enforces the policy, rely on the deployment's content filter."（撰写时，AI Gateway 资源会保存内容安全策略，但还不会用它拦截调用，所以即使设为 **Strict**，也只会看到 Foundry 的结果。在网关执行这项策略之前，请依靠部署自己的内容过滤器。）
- **真正保护模型的是部署自己的内容过滤器。** 在网关执行这项策略之前，不要关掉它。

### 结果 7：一个 MCP 端点联合两个后端，过滤工具并限制调用频率

做法（lab 04 和 05）：在网关上建 MCP 服务器 `learn`，后端是公开的 Microsoft Learn MCP 服务器，不需要凭据；然后在命名空间 `docs` 下加第二个后端，设为可选（`failOpen`）。逐步操作的结果：

| 步骤 | 返回的结果 |
|---|---|
| 一个后端 | 3 个工具；`learn_microsoft_docs_search` 回答了查询 |
| 第二个后端，命名空间 `docs` | 6 个工具：`learn_*` 和 `docs_*` |
| 协议版本固定为 `2025-06-18` | `initialize` 请求 `2025-03-26`，得到的是 `2025-06-18`；请求头 `MCP-Protocol-Version: 2026-07-28` 返回 HTTP 400 `Unsupported MCP-Protocol-Version` |
| 允许 `*_search`，屏蔽 `*code_sample*` | 列出 4 个工具，两个 code sample 工具也在其中；调用 `learn_microsoft_code_sample_search` 返回 `isError`，内容为 "is blocked by the gateway. Do not retry this tool."（该工具已被网关屏蔽，不要重试），错误码 `ToolNotAvailable` |
| 访问状态先设为 `blocked`，再改回 `active` | `initialize` 失败，返回 `AccessBlockedByGateway`；改回 `active` 后恢复正常 |
| 请求速率限额，每个调用方每 30 s 5 次 | 8 个请求得到回答，第 9 和第 10 个收到 HTTP 429 |

速率限额连发时，控制台输出如下：

```text
PS> ./infra/trigger-request-rate.ps1 -Server learn -Requests 8      # official helper of lab 05: expect 429 after 5 calls in 30 s
MCP endpoint: https://<gateway-host>/default/toolservers/learn/mcp

Request Method                    Status Retry-After
------- ------                    ------ -----------
      1 initialize                   200 -
      2 notifications/initialized    202 -
      3 tools/list                   200 -
      4 tools/list                   200 -
      5 tools/list                   200 -
      6 tools/list                   200 -
      7 tools/list                   200 -
      8 tools/list                   200 -
      9 tools/list                   429 5
     10 tools/list                   429 4
Last response body:
{ "statusCode": 429, "message": "Rate limit is exceeded. Try again in 4 seconds." }
```

要点：

- **被屏蔽的工具仍在列表里。** agent 能看到它们，调用时才被拒绝。lab 05 写明了这一点："Blocked tools remain visible to clients, but a call returns `isError: true` and tells the agent not to retry."（被屏蔽的工具对客户端仍然可见，但调用会返回 `isError: true`，并告诉 agent 不要重试。）要隐藏一个工具，就不要把它放进允许列表。
- **速率限额是近似的。** 第一个 429 之前通过了 6 次 `tools/list`，而限额是每 30 s 5 次。lab 05 的说明："The counter is approximate, so the gateway can let a call or two beyond the limit through before the first `429`."（计数器是近似的，所以在第一个 `429` 之前，网关可能会多放过一两个调用。）

<img src="images/official_BRK425_slide23_mcp.png" width="760" alt="微软幻灯片，标题为 MCP: Govern agent access to enterprise tools，内容包括客户端授权、后端认证，以及工具的允许列表和屏蔽。">

来源：BRK425 幻灯片第 23 页，原样展示。本测试的客户端授权用的是网关密钥，后端是不需要凭据的公开服务器；后端认证没有测。

### 结果 8：在一个别名上授予 Microsoft Entra 角色，只开放这个别名

做法（lab 11 的运行时部分）：去掉网关密钥，用 `az account get-access-token --scope https://ai.gateway.azure.com/Data.All` 取 Microsoft Entra 令牌，再用 lab 11 的 `assign-roles.ps1` 给登录用户授予 AI Gateway Models User 角色，先只在别名 `gpt-5.4-mini` 上授予，再在网关的工作区（workspace）上授予。每个调用每 30 s 重试一次，直到得到回答：

| 步骤 | `gpt-5.4-mini` | `gpt-6-sol` |
|---|---|---|
| 没有运行时角色 | HTTP 403 | 未调用 |
| 在别名 `gpt-5.4-mini` 上授予角色 | 3 s 时 HTTP 403，65 s 时 HTTP 200 | HTTP 403 |
| 在工作区上授予角色 | 未调用 | 3 s 时 HTTP 403，39 s 时 HTTP 200 |
| 改用 `https://management.azure.com` 的令牌 | HTTP 401 | 未调用 |

秒数从角色分配时算起。要点：

- **在一个别名上授予角色，只开放这个别名**，所以可以只给每个应用它需要的模型。
- **11 月 30 日，新的角色分配分别在 65 s 和 39 s 内生效**；在此之前调用方收到 HTTP 403。
- **受众（audience）不对的令牌**收到 HTTP 401，消息和没有密钥时一样：`Unauthorized. Missing or invalid Entra ID token, or missing Data.All scope.`

<img src="images/official_BRK425_slide12_entra.png" width="760" alt="微软幻灯片，标题为 Secure AI workloads with Microsoft Entra。">

来源：BRK425 幻灯片第 12 页，原样展示。

### 结果 9：OpenTelemetry 把每次调用的模型、路由和状态写进 Log Analytics

做法（lab 13）：建一个 Log Analytics 工作区和一个开启 OTLP 接入的 Application Insights 资源；给网关的托管标识授予数据收集规则上的 Monitoring Metrics Publisher 角色；建遥测导出器 `appinsights`，类型为 OpenTelemetry，用托管标识认证，关闭请求和响应内容采集（payload capture）。lab 13 的 `generate-traffic.ps1` 发了 10 个正常请求和 3 个以不同方式失败的请求：

```text
PS> ./infra/generate-traffic.ps1 -Model gpt-5.4-mini -Requests 10 -ToolServer learn      # official helper of lab 13

Request Target                            Status      Expected
------- ------                            ------      --------
      1 gpt-5.4-mini                      200         200
      …
     10 gpt-5.4-mini                      200         200
 fail-1 does-not-exist                    404         404, unknown alias
 fail-2 gpt-5.4-mini                      400         400, from the provider
 fail-3 learn: learn_microsoft_docs_fetch 200 isError 200 isError, tool error
```

随后用 lab 13 的入门查询查网关的 span，控制台输出如下：

```text
Calls Model        Status
----- -----        ------
10    gpt-5.4-mini 200
1     gpt-5.4-mini 400

Route                          Spans Status
-----                          ----- ------
/default/models/*              10    200
/default/models                1     404
                               1     None
/default/models/*              1     400
/default/toolservers/learn/mcp 1     200
```

要点：

- **每个请求在 Log Analytics 里都有路由和状态**，模型调用还带有 `gen_ai.request.model`，以及网关的路由属性 `azure.ai_gateway.routing.selection_order` 和 `azure.ai_gateway.routing.affinity.kind`。各表的行数：`OTelSpans` 93 行，`OTelLogs` 13 行，`OTelResources` 8 行。
- **在 Windows 上，KQL 字符串要用单引号。** lab 13 的 PowerShell 命令在查询里用了双引号，而在 Windows 上 `az.cmd` 会把它们去掉，查询因此失败（`SYN0002`、`SEM0100`）。我们第一次运行为了早已到达的 span 白等了 20 分钟；同样的查询改用单引号后就查到了。本仓库的查询脚本都用单引号。

<img src="images/official_BRK425_slide29_otel.png" width="760" alt="微软幻灯片，标题为 Observe with OpenTelemetry logs, metrics, and traces。">

来源：BRK425 幻灯片第 29 页，原样展示。本测试读了 trace 和日志，没有查询指标。

### 结果 10：Foundry 项目用自己的身份调用网关别名

做法（lab 32）：为应用团队建第二个 Foundry 资源，带项目 `app-team`；建一个类别为 `ApiManagement`、认证类型为 `ProjectManagedIdentity` 的连接，指向网关的 `/default/models/openai/v1`；给项目的托管标识授予网关工作区上的 AI Gateway Models User 角色。在 Foundry 里，模型名写成 `<connection>/gpt-5.4-mini`。控制台输出如下：

```text
PS> POST https://<gateway>-apps.services.ai.azure.com/api/projects/app-team/openai/v1/responses   model=<gateway>-model-gateway/gpt-5.4-mini
HTTP 200 (+21 s): An AI gateway routes, secures, and manages requests between applications and AI models or services.

PS> az aigateway model policy set-token-limit --ids <model gpt-5.4-mini> --token-limit 300 --token-period minute --token-counter-key Identity
⏳ Waiting 60 seconds for a fresh token window

PS> four Responses calls through the project, "Write a short paragraph about token limits."
✅ #1: 200  tokens 93
✅ #2: 200  tokens 91
🚦 #3: 429, retry after 14 s   rate_limit_exceeded: Rate limit exceeded. Model could not be accessed - Received 429 status code from model. ModelGateway response: {'statusCode': 429, 'message': 'Token limit is exceeded. Try again in 14 seconds.'}
🚦 #4: 429, retry after 7 s   rate_limit_exceeded: Rate limit exceeded. Model could not be accessed - Received 429 status code from model. ModelGateway response: {'statusCode': 429, 'message': 'Token limit is exceeded. Try again in 7 seconds.'}
```

要点：

- **通过项目调用 Responses API 可以**：HTTP 200；第一次调用在角色分配 90 s 后发出，用了 21 s。
- **Chat Completions 不行**：HTTP 404 `DeploymentNotFound`。lab 32 把这个连接设为向上游转发时使用网关的 Responses API。
- **网关的 token 限额作用到了项目。** 限额设为每分钟 300 个 token、按身份计数时，第 1、2 个调用得到回答，第 3、4 个收到 HTTP 429 和 `Retry-After`，并被 Foundry 包装成 `rate_limit_exceeded`。lab 32 展示的也是这个模式。两个得到回答的调用报告的用量共 184 个 token，低于 300，所以网关为它们计入的 token 多于项目返回的用量（我们的推断）。

### 耗时与费用

| 阶段 | 2026 年 11 月 30 日运行中的实测值 |
|---|---|
| 创建 Foundry 资源 | 175.7 秒 |
| 两个模型部署 | 分别为 12.1 秒和 8.4 秒 |
| 经网关的第一次调用 | 10.09 秒 |
| 新授予的 Microsoft Entra 角色生效 | 一个别名上的角色 65 秒，网关工作区上的角色 39 秒 |
| 第 3 到 12 步的脚本 | 每一步 3.6 到 28.6 分钟，[操作步骤](#操作步骤)的表格里逐步列出 |

每个阶段的开始和结束时间见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#每个阶段用了多长时间)。

费用：Azure Cost Management 对运行所用的资源组，2026 年 11 月 30 日（UTC）计费 0.17 美元。这个资源组里还有配套仓库 [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router) 的测试，所以这笔费用包括两项测试，以及当天重跑的三个阶段：

| 账单项目，2026 年 11 月 30 日（UTC） | 测试 | 美元 |
|---|---|---|
| `gpt-6-sol` 的 token | AI Gateway | 0.1159 |
| `gpt-5.4-mini` 的 token | AI Gateway | 0.0319 |
| `gpt-5.4-nano` 和 `gpt-6-luna` 的 token，model router 路由费 | model router | 0.0138 |
| Microsoft Defender for AI Services：我们订阅开启的安全方案，步骤不会开启它 | 两项都有 | 0.0020 |
| Log Analytics 接入网关的 OpenTelemetry 数据 | AI Gateway | 0.0020 |
| Azure AI Gateway | AI Gateway | 账单里没有这一项 |
| 合计 | 两项都有 | 0.1658 |

运行结束后，我们没有删除资源。12 月 1 日账单上没有任何模型调用，但 UTC 01:12 到 01:29 之间，有 19,376 个请求发到网关的公网地址，其中 19,119 个是 GET，全部返回 HTTP 404。[结果 9](#结果-9opentelemetry-把每次调用的模型路由和状态写进-log-analytics) 配置的 OpenTelemetry 导出器为每个请求写了 5 个 span：当天 97,659 个 span 里有 96,880 个来自这些请求，在 Log Analytics 里占 45.8 MB。当天的日志接入计费 0.14 美元，和整次运行的费用相差不多。用完后请删除资源组（第 14 步）。按天、按计量项的全部费用和 span 计数见 [`results/cost.json`](results/cost.json)。

### 本测试没有覆盖的内容

- 私有网络（lab 18）、Agent 365 工具限制（lab 19 和 20）、其他模型提供方（lab 03）、编程 agent 插件（lab 17、24 和 25）、agent hooks（lab 30）、用 Microsoft Entra ID 代表用户调用（on-behalf-of，lab 33），以及 lab 11 的控制平面部分。
- 网关里的会话亲和与条件纳入、IP 过滤、工具威胁防护和 MCP 后端认证。
- 直接调用 model router：它的 API、Auto，以及路由请求优先交给自己的部署，测试都在配套仓库 [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router) 里。
- 并发压力：每个请求都是从一台电脑单独发出的。请求并行时，在第一次拒绝之前可能有更多请求越过限额。
- 11 月 30 日的运行没有门户截图：本页的两张门户截图来自我们较早在同一订阅另一个网关上的运行。

## Ignite 2026 的说法与我们的实测

| 说法 | 来源 | 我们的实测 | 本次运行中成立吗？ |
|---|---|---|---|
| Azure AI Gateway 已正式发布 | BRK425 第 8 页；Learn | 在瑞典中部创建了一个 Standard 网关，每项测试都用它 | 成立 |
| 路由与故障转移：别名、优先级与权重、故障转移 | BRK425 第 16 页 | 权重 80/20 时 40 个请求分成 32 和 8；按优先级 10 个全给第一个模型；带失败规则时 0 个请求失败（[结果 2](#结果-2别名按-80-和-20-的权重把-40-个请求分成-32-和-8)、[5](#结果-5故障转移规则把-6-个失败的调用变成-0-个)） | 成立 |
| 网关里的模型选择（预览版），由 Microsoft Foundry model router 驱动 | BRK425 第 16 页；Learn | 三种目标下 5 道难题全部交给 `gpt-6-sol`（[结果 3](#结果-3网关的模型选择把所有难题都交给了较大的模型)） | 成立 |
| 会话亲和 | BRK425 第 16 页 | 网关里没有测；直接调用 model router 时第二轮保持了同一个模型（[Foundry-Model-Router，结果 1](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Foundry-Model-Router/README_CN.md#结果-1直接调用-model-router多轮和工具都能用auto-不需要部署)） | 本仓库没有测 |
| 条件纳入 | BRK425 第 16 页 | 没有测 | 没有测 |
| 费用限额、token 限额、请求速率限额 | BRK425 第 19 页 | 越过限额后都拒绝了调用方；第一次拒绝之前，最多有一个请求或调用在越过限额后通过，和 lab 的说明一致（[结果 4](#结果-4token-限额和费用预算只拦住超额的调用方不影响别人)、[7](#结果-7一个-mcp-端点联合两个后端过滤工具并限制调用频率)） | 成立 |
| 内容安全 | BRK425 第 19 页 | 策略已保存；网关什么都没拦；拦截来自 Foundry 的过滤器（[结果 6](#结果-6内容安全策略保存了但没有拦截)） | 尚未生效，lab 08 也这样写 |
| IP 过滤、工具威胁防护、agent hooks | BRK425 第 19 页 | 没有测 | 没有测 |
| MCP：工具的允许列表和屏蔽 | BRK425 第 23 页 | 允许列表隐藏了工具；被屏蔽的工具仍列出，但调用被拒（[结果 7](#结果-7一个-mcp-端点联合两个后端过滤工具并限制调用频率)） | 成立 |
| 用 Microsoft Entra 管理身份与访问 | BRK425 第 8、12 页 | 按别名授予角色，65 s 后 HTTP 200（[结果 8](#结果-8在一个别名上授予-microsoft-entra-角色只开放这个别名)）；项目的托管标识（[结果 10](#结果-10foundry-项目用自己的身份调用网关别名)） | 成立 |
| 用 OpenTelemetry 日志、指标和 trace 做观测 | BRK425 第 29 页 | Log Analytics 里有 trace 和日志（[结果 9](#结果-9opentelemetry-把每次调用的模型路由和状态写进-log-analytics)）；没有查询指标 | trace 和日志成立 |
| 私有网络 | BRK425 第 8 页 | 没有测 | 没有测 |

## 操作步骤

这些步骤在你自己的订阅里跑同样的测试。它们会创建一个资源组，里面有一个网关、两个 Foundry 资源及其部署、一个 Log Analytics 工作区、一个 Application Insights 资源，以及组内的角色分配；最后一步删除这个资源组。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取本仓库和官方 labs，跑离线测试 | `git clone`、`python -m unittest` | 没有测 |
| 2 | 你的电脑 | 登录、安装 `aigateway` 扩展、设置变量、检查配额 | `az login`、`python scripts/preflight.py` | 没有测 |
| 3 | Azure | 网关、Foundry 资源、两个部署、首次调用 | `scripts/s01_provision.ps1`、`scripts/s01b_first_call.ps1` | 7.5 分钟，不含创建网关 |
| 4 | 网关 | 权重和优先级 | `scripts/s02_weights.ps1` | 3.8 分钟 |
| 5 | 网关 | 模型选择（预览版） | `scripts/s03_auto.ps1`、`s03b_single_calls.ps1`、`s03c_retry_simple.ps1` | 7.1 分钟 |
| 6 | 网关、Azure Monitor | token 限额和费用预算 | `scripts/s05_limits.ps1`、`s04d_metrics.py` | 4.8 分钟 |
| 7 | 网关 | 故障转移 | `scripts/s06_failover.ps1` | 8.1 分钟 |
| 8 | 网关 | 内容安全 | `scripts/s07_content_safety.ps1`、`s07b`、`s07c`、`s07d` | 12.8 分钟 |
| 9 | 网关 | MCP 工具 | `scripts/s08_mcp.ps1` | 6.8 分钟 |
| 10 | 网关 | Microsoft Entra ID | `scripts/s09_entra.ps1` | 3.6 分钟 |
| 11 | 网关、Azure Monitor | OpenTelemetry | `scripts/s10_monitoring.ps1`、`s10b_kql.ps1`、`s10c_kql.ps1` | 28.6 分钟，其中 20 分钟花在引号问题上，脚本里已经没有这个问题 |
| 12 | Foundry | Foundry 项目连接 | `scripts/s11_foundry_connection.ps1` | 6.3 分钟 |
| 13 | 你的电脑 | 把你的运行结果汇总成数字 | `python scripts/build_results.py --run out --out out/summary.json` | 几秒 |
| 14 | Azure | 删除所有资源 | `scripts/remove.ps1 -Delete` | 没有测：我们没有运行 |

前提条件：

- **一个可以使用 AI Gateway 的订阅和区域**，并有以下 Global Standard 配额：`gpt-5.4-mini`（2026-03-17）和 `gpt-6-sol`（2026-09-22）容量各 50，另加故障转移测试用的 1 个 `gpt-5.4-mini` 容量单位。`scripts/preflight.py` 会列出可以使用 AI Gateway 的区域和你的配额。我们用的是瑞典中部。
- **权限。** 脚本会创建角色分配（给网关身份的 Foundry User、给你和项目的 AI Gateway Models User、Monitoring Metrics Publisher），需要资源组上的 Owner 或 User Access Administrator 角色。我们以订阅 Owner 的身份运行。
- **工具。** PowerShell 7、带 `aigateway` 扩展的 Azure CLI、Python 3.10 或更高版本（只用标准库）和 Git。测试环境：Windows 11，PowerShell 7.7.0，Azure CLI 2.93.0，`aigateway` 扩展 1.0.0b34，Python 3.13.15。
- **官方 labs**，提交 `feac191`，因为各阶段脚本要调用 lab 的辅助脚本。第 1 步会获取它们。
- **费用。** 模型调用按部署的价格、按 token 计费；网关有自己的费用（Learn 指向 [Azure API Management 定价页](https://azure.microsoft.com/pricing/details/api-management/)里的 AI Gateway 部分）；Application Insights 和 Log Analytics 按接入的 GB 计费。步骤里没有预留容量类的资源。实测那次运行的费用见[耗时与费用](#耗时与费用)。

执行边界。结果来自 2026 年 11 月 30 日实际运行的脚本。为了发布本仓库，脚本改成从环境变量读取名称和目录，其中四个脚本做了修正（[清单](docs/RESULTS_CN.md#发布的脚本和实际运行时的差别)）。同一天，我们用发布的版本对仍然存在的那批资源又跑了一遍：

- **按发布版本运行**：`s01b_first_call.ps1`（第 3 步）；`s02_weights.ps1`（第 4 步）；`s04d_metrics.py`（第 6 步，查询的是 model router 测试那段时间）；`s10_monitoring.ps1`、`s10b_kql.ps1` 和 `s10c_kql.ps1`（第 11 步）；不带 `-Delete` 的 `remove.ps1`（第 14 步）。各阶段脚本都以 PASS 或 DONE 行结束，`s04d_metrics.py` 和 `remove.ps1` 的退出码是 0，重放选中的模型和分流结果与我们的运行相同。`preflight.py`（第 2 步）在配额列表缩减为本仓库用到的两个模型之后，于 2026 年 12 月 3 日又跑了一遍，以 `PREFLIGHT=DONE` 结束。`build_results.py`（第 13 步）在重放自己的目录上运行时输出 `BUILD_RESULTS=FAIL no s05_limits_*.log with STAGE5=PASS/DONE` 并停止，因为报错里缺的这个阶段重放没有跑；把重放日志叠加到我们那次运行的副本上再运行，它解析出了重放的各阶段。
- **重放中修正后又跑了一遍**：`s10c_kql.ps1` 有一条查询失败，因为它引用了 `OTelSpans` 里不存在的列；`s10b_kql.ps1` 有三条查询失败，原因是[结果 9](#结果-9opentelemetry-把每次调用的模型路由和状态写进-log-analytics)里说的双引号。这两个查询脚本在我们的运行里也是这样失败的，这些失败查询的结果，本仓库各页面都没有用到。
- **没有再跑**：第 1 步（本仓库发布后才能克隆）、第 2 步的扩展安装程序、`s01_provision.ps1`（它会创建资源）、第 5 步、第 7 到 10 步和第 12 步，以及 `remove.ps1` 的删除模式。重放得到的数值没有放进 `results/`。

### 1. 获取代码和官方 labs，跑离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Azure-AI-Gateway
cd Agents/Azure-AI-Gateway
python -m unittest discover -s tests

git clone https://github.com/Azure/aigateway.git $HOME/aigateway
git -C $HOME/aigateway checkout feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65
```

这些测试不需要登录，最后输出：

```text
Ran 12 tests in <n>s

OK
```

### 2. 登录、安装扩展、设置变量

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>
irm https://aka.ms/aigateway-cli-install-ps | iex      # the installer of the official labs' setup guide
az aigateway version

$env:AIGW_LABS            = "$HOME/aigateway/labs"
$env:AIGW_RESOURCE_GROUP  = "<new resource group, used only for this test>"
$env:AIGW_LOCATION        = "swedencentral"
$env:AIGW_GATEWAY         = "<gateway name>"
$env:AIGW_FOUNDRY_ACCOUNT = "<globally unique name for the Foundry resource>"
python scripts/preflight.py
```

`preflight.py` 不做任何改动。它打印登录的账号、扩展版本、资源提供程序、提供 AI Gateway 的区域、上述模型的配额以及资源组是否存在，并把同样的内容存到 `out/raw/preflight.json`。可选：`AIGW_OUT` 设置输出目录（默认为 `out`）。命令里尖括号中的值换成你自己的：新资源组只用于本测试，Foundry 资源名要全局唯一。脚本使用 Azure CLI 的登录状态，不从环境变量读取任何密钥；它们创建的网关密钥留在当前 shell 的内存里。

### 3. 创建网关和 Foundry 资源，然后调用

```powershell
./scripts/s01_provision.ps1
./scripts/s01b_first_call.ps1
```

`s01_provision.ps1` 创建资源组、网关和带两个部署的 Foundry 资源，给网关身份授予 Foundry User 角色，注册提供方、模型和别名，创建密钥 `app-first-call` 并调用一次。`s01b_first_call.ps1` 重新设置别名，沿用已有的密钥，发出[结果 1](#结果-1网关在-foundry-前面提供-openai-api没有密钥的调用被拒绝)的四个调用。最后输出：

```text
PS> Invoke-WebRequest POST ... model=gpt-6-sol  'Say hi in five words.'
HTTP 200  <seconds> s  model: gpt-6-sol-2026-09-22
  saved raw\s01b_sol_call.json
[<time>] STAGE1B=PASS
```

每个阶段脚本都把控制台日志写到 `out/console/`，把要保留的响应写到 `out/raw/`，最后一行是 `STAGE<n>=PASS` 或 `STAGE<n>=DONE`。

### 4. 权重和优先级

```powershell
./scripts/s02_weights.ps1
```

它逐个打印 40 个请求和随后 10 个请求各由哪个模型回答，格式同[结果 2](#结果-2别名按-80-和-20-的权重把-40-个请求分成-32-和-8)。你得到的顺序可能和我们不同。

### 5. 网关的模型选择

```powershell
./scripts/s03_auto.ps1
./scripts/s03b_single_calls.ps1
./scripts/s03c_retry_simple.ps1
```

`s03_auto.ps1` 创建别名 `auto`，在 Balanced、Cost 和调用方指定的 Quality 下各跑一遍 lab 28 的 10 个提示词，并展示调用方要求改目标（request override）被拒时的 HTTP 403。`s03b` 发一道简单题和一道难题，打印 router 的响应头；`s03c` 再发三次简单题。如果刚改完别名就收到 HTTP 503 `App port is not ready`，过一分钟再跑一次脚本。

### 6. token 限额和费用预算

```powershell
./scripts/s05_limits.ps1
python scripts/s04d_metrics.py <start of this step, UTC> <end of this step plus 5 minutes, UTC>
```

它创建密钥 `app-dev` 和 `support-bot`，设置 token 限额，跑 lab 06 的连发，去掉限额；再设置费用预算并给其中一个密钥单独放宽额度（override），用两个密钥各跑一遍 lab 07 的连发，最后去掉预算。预期得到[结果 4](#结果-4token-限额和费用预算只拦住超额的调用方不影响别人)的表格；具体是第几个请求越过限额，会有一两个的出入。这一阶段结束约 2 分钟后，`s04d_metrics.py` 按分钟、按部署打印 Azure Monitor 在这段时间里统计的请求数：`gpt-5.4-mini` 上只出现得到回答的请求。

### 7. 故障转移

```powershell
./scripts/s06_failover.ps1
```

它部署容量为 1 的 `gpt-5.4-mini-tiny`，创建别名 `chat-failover`，不带和带失败规则各跑一遍 lab 29 的连发，90 s 后再跑一次，并按状态码打印 Azure Monitor 在主模型上统计的请求数。

### 8. 内容安全

```powershell
./scripts/s07_content_safety.ps1
./scripts/s07b_content_safety_block.ps1
./scripts/s07c_content_safety_probe.ps1
./scripts/s07d_content_safety_alias.ps1
```

每个脚本设置策略、发出提示词，再去掉策略；`s07d` 还会创建别名 `chat-safe`。一旦网关开始执行内容安全策略，新闻提示词应当被网关自己拒绝，响应里不再有 `x-ms-rai-invoked`。

### 9. MCP 工具

```powershell
./scripts/s08_mcp.ps1
```

它创建 MCP 服务器 `learn`，加第二个后端，固定协议版本，设置允许和屏蔽列表，先屏蔽再重新开放服务器，跑 lab 05 的速率限额连发，最后去掉速率限额和两个列表；服务器保留。

### 10. Microsoft Entra ID

```powershell
./scripts/s09_entra.ps1
```

它把网关密钥从会话里移除，用你的 Entra 令牌调用，先在一个别名上、再在工作区上给你授予 AI Gateway Models User 角色，每 30 s 轮询一次，直到每个调用得到回答。角色分配会一直保留到第 14 步。

### 11. OpenTelemetry

```powershell
./scripts/s10_monitoring.ps1
./scripts/s10b_kql.ps1
./scripts/s10c_kql.ps1
```

`s10_monitoring.ps1` 创建工作区、开启 OTLP 接入的 Application Insights、角色和导出器，发出 lab 13 的流量并轮询 span，span 要几分钟才能到达。`s10b` 和 `s10c` 是只读查询；`s10c` 打印[结果 9](#结果-9opentelemetry-把每次调用的模型路由和状态写进-log-analytics)的表格。

### 12. Foundry 项目连接

```powershell
./scripts/s11_foundry_connection.ps1
```

它创建应用团队的 Foundry 资源和项目、角色和连接，通过项目调用，设置每分钟 300 个 token 的限额，发四个调用，再去掉限额。

### 13. 把你的运行结果汇总成数字

```powershell
python scripts/build_results.py --run out --out out/summary.json
```

```text
BUILD_RESULTS=WRITTEN out\summary.json (<n> chars)
```

`out/summary.json` 的键和 [`results/summary.json`](results/summary.json) 相同，可以逐项对比你的运行和我们的运行。对每个阶段，脚本取以 PASS 或 DONE 行结束的最新日志；缺少所需的日志、表格或数值时，它停下并输出 `BUILD_RESULTS=FAIL` 和缺少的内容，不会自行补上空缺。不带参数时，它从 `results/` 重建 `results/summary.json`；`--check` 检查已提交的文件是否最新。

### 14. 删除这些步骤创建的资源

```powershell
./scripts/remove.ps1           # lists what is in the resource group
./scripts/remove.ps1 -Delete   # deletes the group and purges the two Foundry resources
```

资源组已删除、且没有残留软删除的 Foundry 资源时，它以 `REMOVE=PASS` 结束。它会删除整个资源组，所以 `AIGW_RESOURCE_GROUP` 要指向一个只放本测试资源的资源组。我们保留了资源，没有运行删除模式。

### 某一步停下来时

| 你看到的 | 含义 | 怎么办 |
|---|---|---|
| `Set the environment variable <NAME> (README, step 2)` | 缺少第 2 步的某个变量 | 设置后重跑这一步 |
| `s01_provision.ps1` 里出现 Python traceback（报错堆栈），带有连接 `management.azure.com` 超时的 `ConnectTimeout` | 管理调用期间网络断了；11 月 30 日这发生在部署之后、设置别名的那一步 | 运行 `s01b_first_call.ps1`，它会重新设置别名，密钥不存在时也会创建；如果停在更早的地方，重跑 `s01_provision.ps1` |
| HTTP 503 `{"error":"App port is not ready"}` | 别名刚刚改过 | 等一分钟再发 |
| 刚授予角色就收到 HTTP 403 | 角色还没生效 | 脚本每 30 s 轮询一次；11 月 30 日最长用了 65 s |
| KQL 查询返回 `SYN0002` 或 `SEM0100` | 在 Windows 上，查询里的双引号被 `az.cmd` 去掉了 | 查询内部改用单引号，和脚本里的做法一样 |
