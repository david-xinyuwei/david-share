# 结果：测试环境、方法和每项测试

[README](../README_CN.md) · [测试](TESTING_CN.md) · [English](RESULTS.md)

本页放的是 README 概括掉的内容：每项测试及其结果、测试在哪里跑、我们相对 Microsoft Learn 的示例改了什么、每个阶段用了多长时间、运行中出过哪些问题，以及每项测试在 README 里没有展开的部分。所有数字都来自 [`results/summary.json`](../results/summary.json)，它由 [`scripts/build_results.py`](../scripts/build_results.py) 根据 [`results/console/`](../results/console/) 里的控制台日志和 [`results/raw/`](../results/raw/) 里保存的响应生成。

## 每项测试及其结果

全部测试，按阶段脚本的顺序编号，最后一列是 README 里报告它的结果编号：

| 测试 | 来源 | 检查什么 | 结果 | README 结果编号 |
|---|---|---|---|---|
| 1 | Learn，model router | 直接调用 model router：Responses API、多轮、工具、Chat Completions | 与文档一致 | 1 |
| 2 | Learn，model router | Auto（预览版） | 与文档一致：回答的是我们没有部署的模型 | 1 |
| 3 | Learn，model router | 优先使用自己的部署（预览版） | 11 月 30 日与文档一致：部署命令发出 11.1 分钟后，10 个请求没有一个用 router 容量；12 月 3 日没有复现 | 2 |
| 4 | Learn，model router | 用 Messages API 调 Claude（预览版） | 与文档一致，在第二个订阅上测 | 3 |

README 的结果 4，即经 AI Gateway 使用 model router，是配套仓库里的一项测试：[Azure-AI-Gateway 的结果 3](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Azure-AI-Gateway/README_CN.md#结果-3网关的模型选择把所有难题都交给了较大的模型)。

## 测试环境

| 组成部分 | 我们用的是 |
|---|---|
| 日期和时区 | 2026 年 11 月 30 日；控制台时间戳为 UTC+8，Azure Monitor 和下面各表为 UTC |
| 客户端 | 东亚的一台 Windows 11 电脑，经互联网访问；PowerShell 7.7.0，Azure CLI 2.93.0，Python 3.13.15 |
| 区域 | 瑞典中部（Sweden Central），一个资源组 |
| Foundry 资源 | 类型 AIServices，S0，关闭本地密钥认证 |
| 部署 | `router-practice`，模型 `model-router` 2025-11-18，容量 10，Balanced，路由子集 `gpt-5.4-mini`、`gpt-6-sol`、`gpt-5.4-nano`；`gpt-5.4-mini` 2026-03-17 和 `gpt-6-sol` 2026-09-22，Global Standard，各 50 容量，一开始就有；`gpt-5.4-nano` 2026-03-17，Global Standard，容量 50，为测试 3 而部署。同一个资源也服务了配套仓库的 AI Gateway 测试 |
| Messages API 测试 | 第二个订阅（East US 2）里已有的一个 Foundry 资源，带 13 个 Claude 部署；没有在那里创建任何东西 |
| 方法 | Microsoft Learn 的 model router 页面；提示词为 [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) 在提交 `feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65` 中 lab 28 的 10 道题 |

<img src="../images/test-setup-zh.png" width="900" alt="测试环境示意图：左边是测试电脑，运行阶段脚本、PowerShell 7 和 Azure CLI；右边是瑞典中部的一个资源组，里面有 Foundry 资源、它的 model router 部署和模型部署、Azure Monitor 以及 Microsoft Entra ID；下方是微软运营的 model router 和带 Claude 部署的第二个订阅。">

README 里的测试环境图，是一张原创的解释图：画出了上表的各个组成部分，以及请求走的路径。

## 方法

每个阶段脚本跑了什么，以及相对 Microsoft Learn 的示例改了什么。

| 测试 | 阶段脚本 | 来源 | 我们的改动 |
|---|---|---|---|
| 全部 | `s00_foundry.ps1` | Learn：创建 Foundry 资源并部署模型 | 本仓库新加的：我们的运行里，是 AI Gateway 测试的第一阶段用同样的命令创建了资源和两个部署 |
| 1、2 | `s04_router_setup.ps1`、`s04_router_calls.ps1` | Learn：部署 model router，用 Responses、Chat Completions 或 Messages 调用，获取路由细节 | 用 REST API 部署，带路由子集；用 Entra 令牌代替密钥 |
| 3 | `s04c_reuse.ps1`、`s04e_reuse_window_c.ps1`、`s04d_metrics.py` | Learn：路由请求优先交给自己的部署 | 同一批提示词分三个时间窗口发送；Azure Monitor 按部署统计 `ModelRequests` |
| 4 | `s04f_messages.ps1` | Learn：Messages API | 在第二个订阅上测，因为测试订阅部署不了 Claude |

## 每个阶段用了多长时间

按每份控制台日志的第一个和最后一个时间戳计算，时间为 UTC。

| 阶段 | 开始 | 分钟 |
|---|---|---|
| `s04_router_setup` | 03:39:34 | 0.5 |
| `s04_router_calls` | 03:41:24 | 1.2 |
| `s04c_reuse` | 03:43:15 | 3.2 |
| `s04e_reuse_window_c` | 03:54:19 | 0.8 |
| `s04f_messages` | 05:29:13 | 0.5 |

## 运行中出过哪些问题

把这些问题记下来，是为了让重复这些步骤的读者知道会遇到什么。每一条在 `results/console/` 里都有对应的日志。

| 时间（UTC） | 阶段 | 发生了什么 | 我们怎么处理 |
|---|---|---|---|
| 03:38 | `s04_router_setup`（第一份日志） | 部署 Claude 需要填组织、行业和国家；创建 router 部署时，路由子集里尚未部署的 Claude 模型被拒绝 | 不带 `-Claude` 重跑这一阶段 |
| 03:40 | `s04_router_calls`（第一份日志） | 列出 Foundry 密钥失败：`disableLocalAuth is set to be true` | 脚本改为用 Microsoft Entra 令牌调用 |
| 05:17 | `s04_router_setup`（第三份日志） | 填了组织信息后部署 Claude 仍然失败：Marketplace 不向这个内部订阅出售 | 测试 4 改在第二个订阅上跑 |

## 每项测试的更多细节

### 测试 3：三个时间窗口

| 窗口 | 请求 | 每个请求的秒数 | 回答的模型 |
|---|---|---|---|
| A，`s04_router_calls` | 16 个发给 `router-practice`，2 个发给 `auto` | lab 的 10 个提示词为 1.43 到 7.16 | 每个 `router-practice` 请求都由 `gpt-5.4-nano` 回答 |
| B，`s04c_reuse` | 10 个 Balanced，2 个要求 Quality | 1.54 到 7.80 | 12 个全部由 `gpt-5.4-nano-2026-03-17` 回答，最后 2 个的模式为 `quality` |
| C，`s04e_reuse_window_c` | 10 个 Balanced | 1.52 到 7.67 | 10 个全部由 `gpt-5.4-nano-2026-03-17` 回答，会话亲和为 `initialize` |

Azure Monitor 按分钟、按部署统计的 `ModelRequests`，保存在 `results/raw/s04d_metrics_*.json`：

| 分钟（UTC） | `router-practice` | `gpt-5.4-nano` | `auto` |
|---|---|---|---|
| 03:42 | 8 | 0 | 2 |
| 03:43 | 9 | 0 | 0 |
| 03:46 | 7 | 2 | 0 |
| 03:47 | 2 | 4 | 0 |
| 03:55 | 0 | 18 | 0 |
| 03:56 | 0 | 2 | 0 |

如果改按模型名拆分，`model-router` 和 `gpt-6-luna` 在 03:42 各有 1 个请求，就是那两个 `auto` 调用。

## 12 月 3 日的重放

2026 年 12 月 3 日，我们在同一订阅、瑞典中部的一个新资源组里，从零开始把第 2 到 5 步发布的脚本跑了一遍，等待时间相同；第 6 步没有跑。日志和原始文件在 [`results/replay/`](../results/replay/)，[`results/replay/summary.json`](../results/replay/summary.json) 是 `build_results.py --run results/replay` 对它们算出的结果。之后用 `s04e_reuse_window_c.ps1` 发出、用 `s04d_metrics.py` 统计的窗口 D 和 E，分别在 `results/replay/window_d/` 和 `results/replay/window_e/`。

| 结果 | 重放中 |
|---|---|
| 1，直接调用 model router | 复现：窗口 A 的每次调用都由和那次运行相同的模型回答，第二轮保持同一个模型（`retain`），工具调用返回 `get_weather`，难题由 Auto 交给 `gpt-6-luna`；每次调用的排序用时 23 到 37 ms |
| 2，优先用自己的部署 | 没有复现：无论在重放的资源上还是在那次运行的资源上，Azure Monitor 都把每个路由请求计在 `router-practice` 上（[README 结果 2](../README_CN.md#结果-211-月-30-日路由请求转到了我们自己的部署上12-月-3-日没有)） |

重放资源上 Azure Monitor 每分钟的 `ModelRequests`，按部署拆分，取自 `results/replay/raw/` 和 `results/replay/window_d/raw/`：

| 分钟（UTC） | `router-practice` | `gpt-5.4-nano` | `auto` |
|---|---|---|---|
| 07:22 | 7 | 0 | 2 |
| 07:23 | 10 | 0 | 0 |
| 07:25 | 4 | 0 | 0 |
| 07:26 | 8 | 0 | 0 |
| 07:34 | 6 | 0 | 0 |
| 07:35 | 4 | 0 | 0 |
| 07:41 | 10 | 0 | 0 |

按模型名拆分时，`model-router` 和 `gpt-6-luna` 在 07:22 各有 1 个请求，就是那两个 `auto` 调用，和那次运行一样。窗口 E 在那次运行的资源上：07:42 时 `router-practice` 上 10 个请求，`gpt-5.4-nano` 上 0 个。

## 发布的脚本和实际运行时的差别

`scripts/` 下就是实际运行过的脚本，差别如下；这些改动由一个导出脚本完成，并由离线测试检查：

- 名称、区域、lab 目录和输出目录从环境变量读取（README 第 2 步），不再写死在 `common.ps1` 里；临时文件放到这次运行的 `tmp` 目录。
- `common.ps1` 只保留 model router 各阶段用到的设置和函数。实际运行时的版本还包含配套仓库 AI Gateway 测试用的网关设置和函数；`s04_router_setup.ps1` 用过其中的 `GatewayContext`，只是为了读取 Foundry 资源 ID，现在改为调用 `FoundryContext`。
- `s04f_messages.ps1` 从环境变量读取 Claude 资源；实际运行时，资源名和资源组写在脚本里。
- `s04_router_calls.ps1` 里的一条注释改为指向 `s04d_metrics.py`，原来指向的是一个不存在的脚本。
- `preflight.py` 列出资源提供程序，以及步骤里部署的四个模型的配额行，包括 `OpenAI.GlobalStandard.ModelRouter`；实际运行时的版本还列出了 AI Gateway 的资源提供程序、区域和网关，以及两个步骤里用不到的模型。
- `s00_foundry.ps1` 是新加的：实际运行时，是 AI Gateway 测试的第一阶段用同样的命令创建了 Foundry 资源和两个部署。它还会在资源上给你授予 Foundry User 角色；实际运行时没有创建这个角色分配，我们的调用也被接受了。
- `remove.ps1` 是新加的；它的列出模式在重放中运行过，删除模式没有运行。
- 运行里没有第 6 步的日志时，`build_results.py` 跳过这一步，`messages_api_claude` 为 `null`。实际运行时的版本遇到这种情况会停下；重放跳过了第 6 步，发现了这一点。
- 没有收录：我们自己用来在各订阅里查找 Claude 部署的脚本。

哪些发布的脚本又跑了一遍、怎么跑的，见 README 的[执行边界](../README_CN.md#操作步骤)；离线测试检查什么，见 [`docs/TESTING_CN.md`](TESTING_CN.md)。

## 没有测试的内容

由预配吞吐量（PTU）部署承接路由请求、除要求 Quality 以外的按请求控制项、超过一次后续轮次的会话亲和、路由子集里的 Claude 模型、Foundry 门户里 model router 的 Monitor 选项卡和评估、model router 配合 agent 与编程工具使用、并行请求，以及这次运行的门户截图。通过 AI Gateway 使用 model router 的测试在配套仓库 [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway) 里。
