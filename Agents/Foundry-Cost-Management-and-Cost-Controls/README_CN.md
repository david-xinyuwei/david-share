# Microsoft Foundry 成本管理实测：Cost 页、账单与 cost control（预览版）

[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%E5%B9%B411%E6%9C%8828%E2%80%9329%E6%97%A5%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![到线拦截](https://img.shields.io/badge/cost%20control-4%20%E8%BD%AE%E9%83%BD%E5%9C%A8%E9%A2%84%E7%AE%97%E5%A4%84%E6%8B%A6%E6%88%AA-0078D4)](#结果-3cost-control-四轮都在预算处拦截)
[![记录](https://img.shields.io/badge/%E8%AE%B0%E5%BD%95-124%20%E4%B8%AA%E8%AF%B7%E6%B1%82%20%C2%B7%2038%20%E6%9D%A1%E5%91%8A%E8%AD%A6-0078D4)](results/summary.json)
[![运行方式](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-Python%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E4%B8%AA%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

为了弄清预算用完时到底会发生什么，我们在瑞典中部的一个 Microsoft Foundry 资源上设了一个 cost control（成本控制，公共预览版），让它管一个 `gpt-4.1-mini` 部署，然后一直发请求，直到预算用完。每日预算先后是 0.05、0.06、0.07 美元，一共跑了四轮，记录了 124 个请求和 38 条告警事件。第二天又读了同一部署的账单，并拿 Foundry 门户的 Cost 页和 Azure Cost Management 对了数。

[cost control](https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls) 是给 Foundry 资源或项目设的金额或 token 预算：用量到一个阈值就发告警，到另一个阈值就拦截请求，调用方会收到 HTTP 429。Foundry 的成本管理一共三件事：看得见花费、把它降下来、用预算把它管住，在账单来之前就告警或拦截。这次测的是第一件和第三件。

<img src="images/official_BRK247_slide48.png" width="900" alt="微软幻灯片，标题 See it. Fix it. Keep it in bounds.，三栏。See it：按 agent、项目、运行看成本。Fix it：Model、Traffic、Offer shape、Scale。Keep it in bounds：在账单到来之前就告警或拦截的预算。">

来源：Ignite 2026 场次 BRK247“Token economics: Get more from your production AI budget”的第 48 页（[场次页面](https://ignite.microsoft.com/en-US/sessions/BRK247)，[录像](https://medius.microsoft.com/Embed/video-nc/67297ad2-a05f-44b5-96dd-3c742107e1e0) 45:35），取录像一帧里的幻灯片区域，外面加了一圈细灰框。本测试覆盖“See it”（Cost 页与账单）和“Keep it in bounds”（cost control），“Fix it”不在范围内。

测试在 2026 年 11 月 28 日、29 日进行，四轮用的是同一个 cost control。六个问题和答案在[实现效果](#实现效果)开头的表里；测试环境、方法、每一轮的明细和没测到的内容在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；想在自己的订阅里重做，按[操作步骤](#操作步骤)走。

开始之前要知道四点：

1. **cost control 是公共预览版。** Microsoft Learn 的 [Create and manage cost controls](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls) 页面带预览声明，行为可能会变。
2. **一个资源、一个模型、一次一个请求。** 所有请求都发给瑞典中部的同一个 `gpt-4.1-mini` Global Standard 部署，上一个回答回来后才发下一个。测的是 Foundry 资源上带部署筛选的金额预算；token 预算、项目级 cost control、按 agent 分预算、agent、流式和并发请求都没测。并发时，拦截之前可能有更多请求越线，具体多少没测。
3. **时间都是上限。** “48 秒内生效”指改完 48 秒后发出的第一个请求已经看到新预算，实际生效可能更早。
4. **按零售价计。** 这个订阅按零售价付费。cost control 用订阅协议价的快照给用量定价（Learn）；有折扣时，cost control 记的金额和账单可能不一致。四轮的模型用量按 cost control 自己的计数，11 月 28 日为 0.0621392 美元，11 月 29 日为 0.0710948 美元。

<img src="images/test-topology-zh.png" width="900" alt="测试拓扑图。左框：经公网访问的 Windows 11 测试 PC，Python 脚本用 Azure CLI 令牌；客户端记录每个请求的 HTTP 状态码、token 数和 cost control 的响应头，再读出队列里的告警事件；第二天读账单和 token 指标；证据从 results/rows 经 build_results.py 汇总成 results/summary.json。右框：我们在瑞典中部的 Azure 订阅：Foundry 资源上的 cost control 在每个请求之前检查（Spending，每天 0.05 美元，后改为 0.06、0.07，筛选部署 finops-cc-test，80% 告警，100% 拦截），受管部署 finops-cc-test 与不受管部署 gpt-4.1-mini，以及门户自动建的两个连接；CloudEvents 架构的 Event Grid 主题用托管标识把 costControl.alert 事件投递到 Service Bus 队列，该命名空间的本地认证被策略关掉；Application Insights 记录用量数据；第二天读 Cost Management 账单和 Azure Monitor 指标。">

图中可以看到：每个请求和每条告警走到哪里，我们在哪里读数。cost control 挂在 Foundry 资源上，只管一个部署 `finops-cc-test`；发往第二个部署 `gpt-4.1-mini` 的请求作为对照。这是本仓库的原创解释图。

## 实现效果

六个问题和答案：

| 序号 | 问题 | 答案 | 测试日期和完整数据 |
|---|---|---|---|
| 1 | Foundry 门户的 Cost 页能不能按项目、agent、模型看花费，总数是不是账单？ | [能，总数就是账单](#结果-1cost-页能按项目agent模型看花费总数就是账单)：页面上近 7 天约 2.69 美元，Azure Cost Management 里是 2.694 美元 | 2026 年 11 月 28 日：[账单与 THR979 的估算](docs/RESULTS_CN.md#账单与-thr979-的估算) |
| 2 | Ignite 场次 THR979 的估算方法（token 指标乘零售价）算得出账单吗？ | [没有缓存命中时算得出，有缓存命中时偏高](#结果-2用量乘零售价在提示词命中缓存时会高于账单)：两个有缓存命中的部署分别高出账单 43.8% 和 19.5%，没有缓存命中的部署与账单相等 | 11 月 29 日，查 24 日和 28 日的用量：[账单与 THR979 的估算](docs/RESULTS_CN.md#账单与-thr979-的估算) |
| 3 | 预算用完后，cost control 会不会拦它管的请求？用量会超出预算多少？调用方收到什么？ | [四轮都拦了](#结果-3cost-control-四轮都在预算处拦截)：最终用量超出预算 1.07% 到 3.57%；调用方收到 HTTP 429，带 `x-ms-budget-cause: budget_exceeded` | 11 月 28 日、29 日：[每一轮](docs/RESULTS_CN.md#每一轮) |
| 4 | 告警能不能收到，收到几条，里面有什么？ | [能收到，共 38 条](#结果-4越过阈值的每个请求都有告警投递失败的晚到-71-分钟)：越过 80% 后每个放行的请求一条，带已用金额、预算、剩余金额、模型和部署名；投递要用主题的托管标识，第 1 轮投递失败的晚到 71 分钟 | 同上：[告警事件](docs/RESULTS_CN.md#告警事件) |
| 5 | 新建 cost control、调高预算、每日重置，各要多久生效？ | [调高预算一分钟内生效](#结果-5改预算一分钟内生效预算在-utc-零点重置)：门户修改后 48 秒、REST API 修改后 28 秒；新建后 2 分 45 秒发的第一个请求已经受管；每日预算在 UTC 零点重置 | 同上：[每一轮](docs/RESULTS_CN.md#每一轮) |
| 6 | 预算用完并开始拦截之后，Foundry 门户的 cost control 列表能不能反映实际用量和拦截状态？ | [没有反映](#结果-6门户在拦截期间仍显示-on-track)：拦截 43.4 分钟后重新加载，列表仍显示 On track、用量约为 0% | 同上：[门户显示了什么](docs/RESULTS_CN.md#门户显示了什么) |

数据来源：2026 年 11 月 28 日和 29 日在瑞典中部一个 Foundry 资源上的实测，由 `scripts/` 下的 Python 标准库脚本从 [`results/rows/`](results/rows/) 中的原始记录汇总到 [`results/summary.json`](results/summary.json)。测试环境、方法、每一轮、每条告警事件和账单查询见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；每个脚本的作用以及 `tests/` 下的离线测试检查什么见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；`images/` 中图片的出处与许可见 [`images/SOURCES.json`](images/SOURCES.json) 和 [`NOTICE.md`](NOTICE.md)。

### 结果 1：Cost 页能按项目、agent、模型看花费，总数就是账单

<img src="images/ui_cost_overview.png" width="900" alt="Foundry 门户 Manage、Cost、Overview，近 7 天，2026/11/21 至 2026/11/28。估算成本约 2.69 美元。花费构成：agent 成本 0.03 美元，占 1.53%；直接模型成本 2.15 美元，占 98.47%。Cost controls：1 个已过期。花费随时间的折线图。花费最高的资产：gpt-5.6-sol 0.92 美元，gpt-5.5 0.37 美元，gpt-4.1-mini 0.19 美元。灰框遮住了资源名。">

2026 年 11 月 28 日 23:26（UTC+8）实测：Foundry 门户 **Manage › Cost › Overview**，近 7 天。灰框遮住了资源名。页面注明数据来自 Azure Cost Management，最多可能晚 24 小时。

| 花费 | Foundry 门户 Cost 页 | Azure Cost Management，同一资源，11 月 20 日至 27 日（UTC） |
|---|---|---|
| 总数 | 约 2.69 美元 | 2.694 美元：带 `project` 标签（我们的项目）1.549 美元，没有项目标签 1.145 美元 |
| agent | 0.03 美元（1.53%） | `agent.name` 标签为 `contoso-air-rebooking` 的 0.0333 美元，另一个 agent 不到 0.0001 美元 |
| 按模型 | gpt-5.6-sol 0.92 美元，gpt-5.5 0.37 美元，gpt-4.1-mini 0.19 美元 | （没有按模型查） |

要看的点：

- **页面和账单按同一套 Foundry 标签拆分。** Foundry 会给模型费用打上项目、agent、部署标签（[Plan and manage costs](https://learn.microsoft.com/en-us/azure/foundry/concepts/manage-costs)），我们的账单查询也按这些标签分组。这个资源 11 月 23 日才创建，两个时间窗口里的用量是同几天。
- **agent 成本加直接模型成本是 2.18 美元，比总数少 0.51 美元。** 页面没说差额是什么。

<img src="images/official_learn_cost-finops-overview.png" width="760" alt="Microsoft Learn 插图：Foundry 中的成本管理。面向工程：Foundry 门户的 Cost、Fleet、Operations、Cost control。面向财务：Azure Cost Management 的 Cost analysis、Chargeback、Budgets、Exports。FinOps 循环：Plan、Track、Control、Optimize。Foundry 给模型费用打上 project、name、deployment 标签。">

来源：Microsoft Learn 页面 [Plan and manage costs for Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/manage-costs) 的插图，原样展示。Cost 页和 cost control 属于工程一侧；Azure Cost Management 里的预算只告警、不拦截。

### 结果 2：用量乘零售价，在提示词命中缓存时会高于账单

<img src="images/official_THR979_page21.png" width="760" alt="THR979 演示文稿第 21 页，The Token Cost Formula：输入 token 减缓存 token、加缓存 token、加输出 token、加工具用量，各乘每百万 token 的单价，得到 token 成本。">

来源：Ignite 2026 场次 THR979“Follow the Tokens: Finding the Real Cost of Your Foundry AI Models”演示文稿第 21 页，取自其[公开仓库](https://github.com/microsoft/ignite26-THR979-follow-the-tokens-finding-the-real-cost-of-your-foundry-ai-models)提交 `039a26448b`（CC BY-SA 4.0），原样展示。

公式把缓存 token 单独计价；但该场次的样例代码（`src/dotnet/Program.cs`）只从 Azure Monitor 读 `InputTokens` 和 `OutputTokens` 两个指标，而 11 月 24 日我们资源上所有 OpenAI 部署的 `cacheReadInputTokens` 指标都是 0，所以估算把每个输入 token 都按未缓存的单价算。

| 部署，UTC 日期 | 请求数 | 输入 token（指标） | 其中缓存（账单） | 输出 token | THR979 估算 | 账单 | 估算高出账单 |
|---|---|---|---|---|---|---|---|
| `gpt-4.1-mini`，11 月 24 日 | 536 | 497,599 | 272,256（54.7%） | 43,139 | 0.268062 美元 | 0.1863852 美元 | +43.8% |
| `gpt-5.5`，11 月 24 日 | 24 | 48,471 | 16,128（33.3%） | 6,761 | 0.445185 美元 | 0.372609 美元 | +19.5% |
| `finops-cc-test`（gpt-4.1-mini），11 月 28 日 | 55 | 1,900 | 0 | 38,362 | 0.0621392 美元 | 0.0621392 美元 | 0.0% |

要看的点：

- **token 数对得上，单价对不上。** 账单里未缓存和缓存两个输入计费项加起来等于指标（`gpt-4.1-mini`：225,343 + 272,256 = 497,599），输出计费项等于输出指标。缓存输入 token 的单价，gpt-4.1-mini 是输入的四分之一（每 1,000 token 0.0001 美元对 0.0004 美元），gpt-5.5 是十分之一（每百万 0.5 美元对 5 美元）。缓存占比越高，估算高出账单越多。
- **没有缓存命中时，估算就是账单。** 11 月 28 日 cost control 测试部署没有缓存 token，估算、账单和 cost control 当天自己的计数都是 0.0621392 美元。
- **THR979 的取价脚本原样跑不起来。** `src/powershell/get-prices.ps1` 在第 34 行报 `ParserError`，因为第 32 行多了一个 `s`。删掉这一行后，它在瑞典中部取到 `gpt 4.1 mini` 14 条、`5.5` 30 条价格记录。我们的 [`scripts/usage_vs_bill.py`](scripts/usage_vs_bill.py) 直接读同一个 Retail Prices API，按账单里的计费项名称取单价。

### 结果 3：cost control 四轮都在预算处拦截

<img src="images/official_learn_cost-control-request-flow.png" width="760" alt="Microsoft Learn 插图：cost control 的工作方式。请求进来后，Foundry 找出匹配的 cost control，逐个检查预算；有一个到了拦截阈值，就以 429 和 budget_exceeded 拒绝请求；否则请求照常运行，用量计入每个匹配的 cost control，到达告警阈值时向 Event Grid 发告警。">

来源：Microsoft Learn 页面 [Cost controls in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls) 的插图，原样展示。每个请求在运行之前都要对照预算检查。

<img src="images/ui_create_thresholds.png" width="900" alt="Foundry 门户 Create cost control 的 Threshold actions：Send alert，预算的 80%，发到 Azure Event Grid 主题 egt-finops-1128-swc，提示只支持 CloudEvents v1.0 输入架构的主题、保存时会创建共享连接；Block usage，预算的 100%。Usage data：Application Insights 资源 appi-finops-1128-swc。">

我们在门户 **Create cost control** 表单里的设置：80% 发告警到 Event Grid 主题，100% 拦截，用量数据记到 Application Insights。表单上方的部分设定只管一个部署、金额预算 0.05 美元、每日重置（[表单截图](images/ui_create_budget.png)）。

<img src="images/console_run1_block.png" width="900" alt="第 1 轮脚本的控制台：第 1 到 40 个请求返回 HTTP 200，每个都显示 budget-state normal，调用前剩余预算从 0.05 美元降到 0.0021 美元；第 41 个请求返回 HTTP 429 BLOCKED，x-ms-budget-cause budget_exceeded，type Cost，reset 2026-11-29T00:00:00Z，Retry-After 30；标题“B2. Three more requests after the block, 10 s apart”下，第 42 个请求也被拦，截图到此为止。">

第 1 轮脚本的输出：每个请求一行，带 cost control 自己的计数 `x-ms-available-pre-call-budget`，每个请求减少 0.0013 美元，直到第 41 个请求被拦。

| 轮次，开始时间（UTC） | 每日预算 | 拦截前放行的请求 | 被拦的请求 | 拦截时已计用量 | 超出预算 |
|---|---|---|---|---|---|
| 1，11 月 28 日 15:42 | 0.05 美元 | 40 | #41 | 0.0505356 美元 | +1.07% |
| 2，11 月 28 日 16:09，门户改预算后 | 0.06 美元 | 10 | #11 | 0.0621392 美元 | +3.57% |
| 3，11 月 29 日 04:59，第二天 | 0.06 美元 | 48 | #49 | 0.0607756 美元 | +1.29% |
| 3b，11 月 29 日 05:10，REST API 改预算后 | 0.07 美元 | 9 | #11 | 0.0710948 美元 | +1.56% |

每个花钱的请求用 39 个 token 的提示词、最多要 800 个输出 token，按零售价 0.0012956 美元；前后的探测请求最多要 5 个输出 token。“拦截时已计用量”是 cost control 自己的数：取它最后一条告警事件，第 1 轮另有 Application Insights 里的 `costControl.block` 事件。第 2 轮和第 3b 轮开始时，预算已被同一天前面的轮次用掉一部分。

第 1 轮第 41 个请求收到的响应（响应头和正文按记录原样）：

```text
HTTP 429
x-ms-budget-cause: budget_exceeded
x-ms-budget-state: degraded
x-ms-available-pre-call-budget: 0
x-ms-allotted-budget: 0.05
x-ms-cost-control-type: Cost
x-ms-budget-window-reset: 2026-11-29T00:00:00.0000000+00:00
retry-after: 30

{"error": {"message": "Budget exceeded for cost control.", "type": "too_many_requests", "param": null, "code": "budget_exceeded"}}
```

要看的点：

- **调用前剩余预算大于零就放行，放行后跑完。** 每轮最后两个放行的请求看到的调用前剩余预算相同（第 1 轮两次都是 0.0020556 美元，第 2 轮 0.000428 美元，第 3 轮 0.0018156 美元）：响应头还没算上前一个请求。这种情况在第 1、2、3、3b 轮分别出现 9、3、7、1 次。所以最多有两个约 0.0013 美元的请求越线，用量最多超出预算 3.57%。Learn 的一般说法相同：越过阈值的那个请求会跑完。
- **拦截立即生效，一直持续到重置。** 第 1、3、3b 轮拦截后再隔 10 秒发的三个请求也被拒，耗时 1.31 到 3.3 秒；第 2 轮拦截后没有再发请求，改为读告警队列。`retry-after: 30` 不代表 30 秒后预算回来了；`x-ms-budget-window-reset` 给出下一次重置时间，UTC 零点。
- **只拦受管的部署。** 第 1、3、3b 轮在这三个请求之后紧接着发给 `gpt-4.1-mini` 的请求返回 HTTP 200，也不带预算响应头。
- **`x-ms-budget-state` 直到拦截前都是 `normal`**，越过 80% 告警阈值的请求也一样；被拦的请求上是 `degraded`。

### 结果 4：越过阈值的每个请求都有告警；投递失败的晚到 71 分钟

<img src="images/console_run2_alerts.png" width="900" alt="第 2 轮脚本的控制台：预算调到 0.06 美元后，十个请求返回 200，第 11 个被拦；随后从 Service Bus 队列读出十条告警事件，每条都是 costControl.alert，subject 为 Cost control warning，threshold 80.0%，已计用量从 0.0505428 美元到 0.0621392 美元，limit 0.06，剩余降到 0，每条带本请求费用 callCost，部署 finops-cc-test。">

第 2 轮脚本的输出：拦截后读队列，读到十条 `costControl.alert` 事件，每个放行的请求一条。

| 轮次 | 告警阈值 | 告警事件 | 达到或越过阈值的放行请求 | 第一条告警时的用量 | 从产生到进入队列 |
|---|---|---|---|---|---|
| 1 | 0.04 美元 | 9 | 9 | 80.3% | 71.3 到 71.6 分钟（先投递失败，见下） |
| 2 | 0.048 美元 | 10 | 10 | 84.2% | 不超过 0.8 秒 |
| 3 | 0.048 美元 | 10 | 10 | 81.9% | 不超过 0.1 秒 |
| 3b | 0.056 美元 | 9 | 9 | 86.8% | 不超过 0.1 秒 |

第 2 轮的一条事件，按 Event Grid 投递的原样（省略了 `source`、`id`、`traceparent` 字段）：

```json
{"type": "costControl.alert", "subject": "Cost control warning", "time": "2026-11-28T16:09:09.8767594+00:00",
 "data": {"unit": "usd", "threshold": "80.0%", "action": "alert", "severity": "warning",
          "windowEnd": "2026-11-29T00:00:00.0000000+00:00", "costBasis": "estimate",
          "inputTokens": 14, "outputTokens": 1, "cachedTokens": 0, "reasoningTokens": 0,
          "model": "gpt-4.1-mini", "deploymentName": "finops-cc-test", "deploymentType": "GlobalStandard",
          "region": "swedencentral", "startDate": "2026-11-27T16:00:00.0000000+00:00",
          "endDate": "2026-11-29T16:00:00.0000000+00:00", "callCost": 7.2e-06,
          "totalConsumed": 0.0505428, "limit": 0.06, "remaining": 0.0094572}}
```

要看的点：

- **每个请求一条，不是每个阈值一条。** 用量达到阈值后，每个放行的请求都发自己的事件，和 Learn 说的一样；做通知时要按阈值和周期只保留第一条。事件里没有 cost control 的名字。
- **第 1 轮的告警先投递失败，71 分钟后才到。** 第 1 轮结束时队列是空的。主题的指标显示匹配到 9 条事件、投递失败 10 次，错误是 `Unauthorized`：订阅策略把 Service Bus 命名空间的本地（密钥）认证关掉了，而事件订阅用的是密钥投递。UTC 15:51:54 我们把它改成用主题的系统分配托管标识投递，该标识在命名空间上有 Azure Service Bus Data Sender 角色。第 2 轮的事件一秒内就到。第 1 轮的 9 条在 UTC 16:58:05 到 16:59:09 进入队列，第一条比修复晚 66.2 分钟；每条都比产生时晚 71.3 到 71.6 分钟：Event Grid 一直在重试。
- **[`scripts/setup_alert_path.py`](scripts/setup_alert_path.py) 一开始就建托管标识投递。** 11 月 29 日在新资源组里运行，它建好了主题、队列和角色分配；新命名空间同样被关掉了本地认证，测试事件发出后 10 秒就进了队列。

### 结果 5：改预算一分钟内生效，预算在 UTC 零点重置

| 改动 | 保存时间（UTC） | 仍按旧设置的请求 | 第一个按新设置的请求 |
|---|---|---|---|
| 门户新建 cost control，每天 0.05 美元 | 11 月 28 日 15:39:54 | 没有发 | 2 分 45 秒后，已带预算响应头 |
| 门户把预算从 0.05 美元改为 0.06 美元 | 11 月 28 日 16:08:18 | 没有发 | 48 秒后，放行，剩余 0.0094644 美元 |
| REST API `PATCH` 把预算从 0.06 美元改为 0.07 美元 | 11 月 29 日 05:10:10 | 17 秒后，仍被拦 | 28 秒后，放行，剩余 0.0092244 美元 |
| 每日重置 | 11 月 29 日 00:00 | — | 第 3 轮第一个请求看到完整的 0.06 美元 |

<img src="images/ui_after_portal_edit.png" width="900" alt="改完之后的 Foundry 门户：列表里 finops-ui-usd-1128 为每天 0.06 美元，finops-test-block 为每天 3,000 个 token；finops-ui-usd-1128 的详情窗格显示模型部署 finops-cc-test、预算 0.06 美元、每日、重置时间 8:00 AM GMT+8、按资源计预算、80% 告警和 100% 拦截，当天还没有用量。灰框遮住了资源名。">

改为 0.06 美元之后的门户，2026 年 11 月 29 日 00:08（UTC+8）（Learn：改动在 15 分钟内生效）。详情窗格按本地时间显示重置时间 8:00 AM GMT+8，即 UTC 零点。

要看的点：

- **所有改动都远早于文档说的 15 分钟就生效了**，门户改和 REST API 改（[`scripts/cost_control.py`](scripts/cost_control.py) `set-amount`）都一样。
- **重置响应头没有显示结束日期。** 11 月 29 日被拦的请求带的是 `x-ms-budget-window-reset: 2026-11-30T00:00:00Z`，即下一次每日重置，而 cost control 在 2026-11-29T16:00:00Z 就结束。Learn 对这个响应头的描述是：重置时间，或在 cost control 先结束时给出结束时间。到了结束日期会怎样，没有测。

### 结果 6：门户在拦截期间仍显示 On track

<img src="images/ui_list_reload.png" width="900" alt="Foundry 门户 cost control 列表，11 月 29 日拦截 43 分钟后重新加载：finops-ui-usd-1128，每天 0.07 美元，Closest to limit（估算）约 0%，不到 0.07 美元中的 0.01 美元，状态 On track；finops-test-block，每天 3,000 token，Not tracking。灰框遮住了资源名。">

11 月 29 日 UTC 05:55:13 重新加载的 cost control 列表，距第 3b 轮被拦 43.4 分钟：**Closest to limit (estimated)** 为 `~0% · <$0.01 of $0.07`，状态 **On track**，页面汇总行说已加载 2 个 cost control 的用量和状态：“0 limit reached, 0 near threshold, 0 scheduled, 1 expired, 0 usage unknown.”（0 个达到上限，0 个接近阈值……）。42 秒后发给受管部署的一个请求，返回 HTTP 429 和 `budget_exceeded`。

11 月 28 日第 1 轮被拦 4.7 分钟后，列表显示 `~0% · <$0.01 of $0.05`，这个页面自 UTC 15:40:28 起没有重新加载过；4.8 分钟时重新打开的详情窗格显示“No usage yet this day”（今天还没有用量）（[截图](images/ui_list_after_block.png)）。Learn 说详情窗格里的用量大约要 15 分钟才反映最新请求；这里过了 43.4 分钟仍没有。

拦截并不依赖这个数字：看响应头或告警事件，它们当时就有用量。

门户还有一处：第一次 **Create** 失败，提示“Couldn't configure Application Insights. Request failed with status code 504”（[截图](images/ui_create_504.png)），但 Application Insights 连接其实已经建好；43 秒后第二次 **Create** 保存成功。

### 本测试没有覆盖的内容

- token 预算、项目级 cost control、按 agent、项目或会话分预算，以及 Agent Service、Responses API、流式请求。Learn 列出了预览版的已知缺口：项目级 cost control 会计入 chat completions 请求但不拦截，且只支持 GPT 和 OpenAI o 系列部署。
- 并发请求。所有请求都是逐个发的；同时有多个请求在跑时，拦截之前可能有更多请求越线。
- 协议价。这个订阅按零售价付费；有折扣时，cost control 的估算和账单可能不一致（Learn）。
- cost control 到达结束日期时会怎样，以及多个告警阈值。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 你的 PC；2026 年 12 月 8 日在 Windows 11、Python 3.13.17 上实测 | 不到 2 秒：14 项测试，跑了 3 次，每次 1.33 到 1.41 秒 | 不产生 Azure 费用 |
| 建告警链路和用量存储，再发一条测试事件（第 3 步），11 月 29 日 | Azure 瑞典中部，一个新资源组 | 2 分 36 秒：从脚本记录的开始时间 UTC 05:14:56，到 UTC 05:17:32 从队列读到测试事件 | 未记录；主题和命名空间按操作次数计费，工作区按写入的 GB 计费 |
| 在门户里新建 cost control（第 4 步），11 月 28 日 | Foundry 门户 | 未记录；UTC 15:39:54 第二次 **Create** 保存成功，第一次在 43 秒前以状态码 504 失败 | 未记录 |
| 第 1 轮（第 5 步），11 月 28 日，预算 0.05 美元 | 测试 PC（Windows 11）调用瑞典中部的 Foundry 资源：44 个请求发给 `finops-cc-test`，1 个发给 `gpt-4.1-mini` | 5 分 43 秒，UTC 15:42:39 到 15:48:22；5 分 5 秒后被拦 | 0.05 美元 |
| 第 2 轮，11 月 28 日，门户把预算改为 0.06 美元之后 | 同上；11 个请求发给 `finops-cc-test` | 1 分 13 秒，UTC 16:09:06 到 16:10:19；1 分 12 秒后被拦 | 0.01 美元 |
| 第 3 轮（第二天再做一次第 5 步），11 月 29 日，0.06 美元 | 同上；52 个请求发给 `finops-cc-test`，1 个发给 `gpt-4.1-mini` | 7 分 32 秒，UTC 04:59:26 到 05:06:58；6 分 43 秒后被拦 | 0.06 美元 |
| 第 3b 轮（第 6 步），11 月 29 日，REST API 把预算改为 0.07 美元之后 | 同上；14 个请求发给 `finops-cc-test`，1 个发给 `gpt-4.1-mini` | 2 分 3 秒，UTC 05:10:28 到 05:12:31；1 分 24 秒后被拦 | 0.01 美元 |
| 比较 THR979 的估算和账单（第 7 步），11 月 29 日查 24 日和 28 日 | 测试 PC 调用 Azure Monitor、Azure Cost Management 和 Retail Prices API | 未记录 | 不产生模型用量 |
| 把记录汇总成数字（第 8 步） | 测试 PC，不调用 Azure | 未记录 | 不产生 Azure 费用 |
| 删除这些步骤创建的东西（第 9 步） | Azure Resource Manager | 列出模式：未记录；删除模式没有运行 | 不产生模型用量 |

数据来源：

- **耗时。** 每一轮从第一个请求的发出时间算到最后一个回答，“被拦”算到被拦请求的发出时间，都取自 [`results/rows/requests.jsonl`](results/rows/requests.jsonl)。A 阶段的探测请求算在内；D 阶段读队列不算在内，它在最后一个回答之后开始，队列连续 60 秒为空才结束。
- **其他步骤的时间。** 第 3 步的耗时取自 [`results/rows/setup_check.json`](results/rows/setup_check.json)，门户的时间取自 [`results/rows/cost_control.json`](results/rows/cost_control.json) 和 [`results/rows/portal_observations.json`](results/rows/portal_observations.json)，离线测试的耗时是 2026 年 12 月 8 日运行 3 次 `python -m unittest discover -s tests` 实测的。
- **费用。** 每一轮的费用取自 [`results/summary.json`](results/summary.json) 里的 `est_model_spend_usd`（0.050558、0.011607、0.060797、0.010329 美元），表中按美分取整。它把每个请求的输入和输出 token 乘以瑞典中部 `gpt-4.1-mini` Global Standard 的零售价再相加：每 1,000 个输入 token 0.0004 美元，每 1,000 个输出 token 0.0016 美元（[`results/rows/usage_vs_bill.json`](results/rows/usage_vs_bill.json)），这个订阅付的就是零售价。四轮合计 0.13 美元。
- **和账单比。** 受管部署 11 月 28 日（第 1、2 轮那天）的账单是 0.0621392 美元（[结果 2](#结果-2用量乘零售价在提示词命中缓存时会高于账单)）。
- **不包括。** 告警链路和用量存储的费用（Event Grid 和 Service Bus 的操作次数、Log Analytics 的数据写入）没有从账单里读；步骤之间的间隔也不算在内。

## 操作步骤

按这些步骤可以在你自己的订阅里重做本测试。它们会创建一个 Event Grid 主题、一个 Service Bus 命名空间、带 Log Analytics 工作区的 Application Insights、两个角色分配和一个 cost control，最后一步删除它们。你的 Foundry 资源和部署不会被改动。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的 PC | 获取代码，跑离线测试 | `git clone`、`python -m unittest` | 2 分钟 |
| 2 | 你的 PC | 登录，设置变量 | `az login` | 2 分钟 |
| 3 | Azure | 建告警链路和用量存储，发一条测试事件走一遍 | `python scripts/setup_alert_path.py --check` | 3 分钟 |
| 4 | Foundry 门户 | 新建 cost control | 门户 | 5 分钟 |
| 5 | Foundry | 花到被拦，再读告警 | `python scripts/burn_budget.py --label run1` | 10 分钟，约 0.05 美元 |
| 6 | Foundry | 用 REST API 调高预算，再花一次 | `python scripts/cost_control.py set-amount`、`burn_budget.py` | 5 分钟，约 0.01 美元 |
| 7 | 你的 PC，第二天 | 比较 THR979 的估算和账单 | `python scripts/usage_vs_bill.py` | 1 分钟 |
| 8 | 你的 PC | 把记录汇总成数字 | `python scripts/build_results.py --rows out` | 几秒 |
| 9 | Azure | 删除这些步骤创建的东西 | `python scripts/remove_test_resources.py --delete` | 3 分钟 |

### 前提条件

- **一个 Foundry 资源，带一个 cost control 支持的部署。** Learn 的 [What's supported in this preview](https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls) 列出了 GPT 和 OpenAI o 系列部署。本测试用的是瑞典中部的 `gpt-4.1-mini`（2025-04-14），Global Standard。第二个部署可选，第 5 步会给它发一个请求作对照。
- **权限。** 在资源上建 cost control 需要 Foundry Account Owner 或 Foundry Owner（Owner、Contributor 也可以），把它连到主题需要主题上的 EventGrid Contributor（[Prerequisites](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls#prerequisites)）。第 3 步会建两个角色分配，需要该资源组上的 Owner 或 User Access Administrator。本测试以订阅 Owner 身份运行。
- **工具。** Python 3.10 或更高、Azure CLI、Git；不用装任何 Python 包。测试环境：Windows 11，Python 3.13.15，Azure CLI 2.93.0；2026-12-09 运行离线测试的虚拟机上 Git 为 2.56.0（[docs/TESTING_CN.md](docs/TESTING_CN.md#离线测试)）。
- **费用。** 模型用量按 token 计费：第 5 步预算 0.05 美元，加上最多两个越线请求，按 `gpt-4.1-mini` 零售价约 0.05 美元。主题和命名空间按操作次数计费，工作区按写入的 GB 计费，没有按小时计费的资源。

### 1. 获取代码，跑离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Cost-Management-and-Cost-Controls
cd Agents/Foundry-Cost-Management-and-Cost-Controls
python -m unittest discover -s tests
```

测试不需要登录，最后输出：

```text
Ran 14 tests in <n>s

OK
```

### 2. 登录并设置变量

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:AZURE_SUBSCRIPTION_ID = "<your subscription ID>"
$env:AZURE_RESOURCE_GROUP  = "<resource group of the Foundry resource>"
$env:FOUNDRY_RESOURCE      = "<name of the Foundry resource>"
$env:COVERED_DEPLOYMENT    = "<deployment the cost control will cover>"
$env:UNCOVERED_DEPLOYMENT  = "<another deployment, optional>"
$env:COST_CONTROL          = "<name you will give the cost control in step 4>"
$env:EVENTGRID_TOPIC       = "<name of a new Event Grid topic>"
$env:SERVICEBUS_NAMESPACE  = "<globally unique name of a new Service Bus namespace>"
$env:APPINSIGHTS           = "<name of a new Application Insights resource>"
$env:LOG_ANALYTICS         = "<name of a new Log Analytics workspace>"
```

可选变量：`ALERT_RESOURCE_GROUP` 把告警链路放到另一个资源组（默认与 Foundry 资源相同），`ALERT_LOCATION` 放到另一个区域（默认与 Foundry 资源相同），`SERVICEBUS_QUEUE`（默认 `costcontrol-alerts`），`EVENT_SUBSCRIPTION`（默认 `costcontrol-to-queue`），`OUT_DIR`（默认 `out`）。Linux 或 macOS 上用 `export NAME=value`。脚本的令牌来自 Azure CLI，不从环境变量读任何密钥。

### 3. 建告警链路和用量存储

```powershell
python scripts/setup_alert_path.py --check
```

```text
Log Analytics workspace: Succeeded
Application Insights: Succeeded
Event Grid topic: Succeeded
Service Bus namespace: Succeeded
Service Bus queue: ready
role Azure Service Bus Data Sender for the topic's identity: created; waiting 60 s
event subscription (identity delivery): Succeeded
role Azure Service Bus Data Receiver for you: created

In the Foundry portal, when you create the cost control:
  Send alert -> Azure Event Grid topic: <EVENTGRID_TOPIC>
  Usage data -> Application Insights: <APPINSIGHTS>

check: test event published to the topic: HTTP 200
SETUP_CHECK=PASS (published <time>, read <time>)
```

主题用 CloudEvents v1.0 架构并允许密钥认证，这是 Learn 对 cost control 告警的要求。事件订阅用主题的托管标识把 `costControl.alert` 事件投递到队列，所以命名空间的密钥认证被策略关掉时也能用。再次运行会保留已有资源。

### 4. 在门户里新建 cost control

1. 登录 [Microsoft Foundry](https://ai.azure.com)，打开 **New Foundry** 开关，选 **Manage**，再选 **Cost** 和 **Cost Control** 选项卡，然后选 **Create**。
2. **Cost control name** 填 `COST_CONTROL` 的值，**Resource** 选你的 Foundry 资源。
3. **Add filter** › **Deployment** 选 `COVERED_DEPLOYMENT` 的值；**How should the budget be shared** 选 **One budget for everything**。
4. **Set the budget**：**Spending**，**Amount (USD)** 填 `0.05`，**Resets** 选 **Daily**，开始日期选今天，结束日期至少在两天之后。
5. **Threshold actions**：**Send alert** 在 **80%**，发到第 3 步的主题；**Block usage** 在 **100%**。
6. **Usage data** 选第 3 步的 Application Insights，然后选 **Create**。如果门户像我们遇到的那样提示“Couldn't configure Application Insights”和状态码 504，再选一次 **Create**。

要在门户里建，不要用 REST API 建：告警需要门户在保存 **Send alert** 时自动建的 Event Grid 连接（Learn，[Troubleshoot cost controls](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls#troubleshoot-cost-controls)）。建好后读回：

```powershell
python scripts/cost_control.py show
```

```text
<COST_CONTROL>: Cost 0.05 per daily period, <start> to <end>; applies to deployment In ['<COVERED_DEPLOYMENT>']; alert 80% (Event Grid connection <connection>), block 100%; created <time>, last modified <time>
```

### 5. 花到被拦，再读告警

```powershell
python scripts/burn_budget.py --label run1
```

脚本每 30 秒发一个探测请求，直到响应带上 cost control 的响应头；然后连续发请求直到被拦，拦截后再发三个，再给 `UNCOVERED_DEPLOYMENT` 发一个，最后读队列。下面是 2026 年 11 月 29 日第 3 轮输出的节选（时间和金额每次不同）：

```text
A. Probe every 30 s until responses carry the budget headers
[04:59:29Z] #01 finops-cc-test   HTTP 200    2.5 s  in  14 out   1  ~$0.0000 (sum ~$0.0000)  | budget-state=normal  pre-call budget left=$0.0600

B. Spend until the cost control blocks (800 output tokens per request)
[04:59:37Z] #02 finops-cc-test   HTTP 200    7.8 s  in  39 out 800  ~$0.0013 (sum ~$0.0013)  | budget-state=normal  pre-call budget left=$0.0600
...
[05:06:09Z] #48 finops-cc-test   HTTP 200    8.1 s  in  39 out 800  ~$0.0013 (sum ~$0.0608)  | budget-state=normal  pre-call budget left=$0.0018
[05:06:16Z] #49 finops-cc-test   HTTP 429    6.6 s  BLOCKED  x-ms-budget-cause=budget_exceeded  type=Cost  reset=2026-11-30T00:00:00.0000000+00:00  Retry-After=30

C. Deployment gpt-4.1-mini, which the cost control does not cover
[05:06:58Z] #53 gpt-4.1-mini     HTTP 200    2.0 s  in  14 out   1  ~$0.0000 (sum ~$0.0608)  | no budget headers

D. Alert events that Event Grid delivered to the Service Bus queue
  2026-11-29T05:04:53Z  costControl.alert  Cost control warning  threshold=80.0%  consumed=$0.0491664  limit=$0.06  remaining=$0.0108336  callCost=$0.0012956  deployment=finops-cc-test
  ...
```

每个请求追加到 `out/run1_requests.jsonl`，每条告警追加到 `out/run1_alerts.jsonl`。脚本一次只发一个请求、不自动重试，这是 Learn 对被拦请求的建议；自己的估算超过 `--max-usd`（默认 0.15 美元）就停止花钱。退出码 0 表示如预期被拦。

### 6. 用 REST API 调高预算，再花一次

```powershell
python scripts/cost_control.py set-amount 0.07
python scripts/burn_budget.py --label run2 --wait-until admitted --probe-every 10
```

```text
PATCH amount=0.07: HTTP 200
<COST_CONTROL>: Cost 0.07 per daily period, ...; last modified <time>
...
A. Probe every 10 s until requests are admitted again
[05:10:30Z] #01 finops-cc-test   HTTP 429    1.7 s  BLOCKED  x-ms-budget-cause=budget_exceeded  ...
[05:10:42Z] #02 finops-cc-test   HTTP 200    2.6 s  in  14 out   1  ~$0.0000 (sum ~$0.0000)  | budget-state=normal  pre-call budget left=$0.0092
```

用第一个放行请求的时间减去 `last modified`，就是改动生效用了多久。

### 7. 第二天：比较 THR979 的估算和账单

```powershell
python scripts/usage_vs_bill.py --day <UTC day of step 5, for example 2026-11-28>
```

```text
finops-cc-test (gpt-4.1-mini 2025-04-14, GlobalStandard, swedencentral), UTC day 2026-11-28
  metrics: 55 requests, 1,900 input tokens, 38,362 output tokens
  bill: gpt 4.1 mini Inp glbl Tokens             input               1,900 tokens  $0.000760   retail 0.0004 per 1K
  bill: gpt 4.1 mini Outp glbl Tokens            output             38,362 tokens  $0.061379   retail 0.0016 per 1K
  THR979 estimate $0.062139   bill $0.062139   estimate - bill: +0.0%
```

加 `--deployment <名字>` 可以比较别的部署，例如提示词命中缓存的部署。Azure Cost Management 的数据在使用后 8 到 24 小时才到；在那之前脚本会提示还没有费用。

### 8. 把记录汇总成数字

```powershell
python scripts/build_results.py --rows out --out out/summary.json
```

下面是我们第 3、3b 轮的输出，文件标签为 `run3`、`run3b`；你的输出显示你自己的标签：

```text
run3: budget $0.06, admitted 48, blocked at request #49, usage $0.0607756 (+1.29%), alerts 10
run3b: budget $0.07, admitted 9, blocked at request #11, usage $0.0710948 (+1.56%), alerts 9
BUILD_RESULTS=WRITTEN out\summary.json (<n> chars)
```

`out/summary.json` 里 `runs` 下的键和 [`results/summary.json`](results/summary.json) 相同，可以逐行和我们的结果对比。不带参数时，脚本从 `results/rows/` 重建 `results/summary.json`；`--check` 检查已提交的文件是否最新。

### 9. 删除这些步骤创建的东西

```powershell
python scripts/remove_test_resources.py            # 列出现有的
python scripts/remove_test_resources.py --delete   # 删除
```

删除模式会删掉 cost control、事件订阅、主题、两个角色分配、命名空间、Application Insights 和工作区；加 `--connections` 还会删掉门户在 Foundry 资源上建的两个连接，资源上的其他 cost control 也在用它们。列出模式在本测试之后运行过，找到了这些资源；删除模式没有运行，因为本次发布的测试资源保留着。

### 某一步停下来时

| 看到什么 | 意思 | 怎么办 |
|---|---|---|
| `Set the environment variable <NAME>` | 缺第 2 步的某个变量 | 设置后重跑这一步 |
| 第 5 步以 `The condition did not hold in time` 结束 | cost control 对这个部署还没生效 | 新建后最多等 15 分钟，并用 `cost_control.py show` 核对筛选里的部署名 |
| HTTP 429 但没有 `x-ms-budget-cause` | 配额或速率限制，不是 cost control | 脚本会按 `Retry-After` 等待后继续 |
| `Service Bus read: HTTP 401` | Data Receiver 角色还没生效 | 脚本会重试；新的角色分配可能要几分钟 |
| 拦截后没有告警事件 | 投递到队列失败 | 看主题的 `DeliveryAttemptFailCount` 指标；重跑第 3 步恢复托管标识投递 |
| `no charges yet for this deployment and day` | Cost Management 还没收到这一天的数据 | 第二天再跑第 7 步 |
