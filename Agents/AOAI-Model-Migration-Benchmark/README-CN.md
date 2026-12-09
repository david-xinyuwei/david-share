# Azure OpenAI 模型迁移基准测试与 PTU 流量管理：gpt-4o-mini 到 gpt-5.4-nano、WebIQ、gpt-5.6-luna 与 Priority Processing

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-gpt--4o--mini%20%E2%86%92%20gpt--5.4--nano%20%C2%B7%20gpt--5.6--luna-0078D4)](#目的)
[![搜索增强](https://img.shields.io/badge/%E6%90%9C%E7%B4%A2%E5%A2%9E%E5%BC%BA-web__search__preview%20%2B%20WebIQ-0078D4)](#结果-2webiq-显式检索将联网-ttft-降低-3660)
[![流量管理](https://img.shields.io/badge/%E6%B5%81%E9%87%8F%E7%AE%A1%E7%90%86-PTU%20%2B%20APIM%20%E4%B8%BB%E5%8A%A8%E8%B7%AF%E7%94%B1-0078D4)](#结果-4azure-monitor-与-apim-主动路由消除-429-重试延迟)
[![测试时间](https://img.shields.io/badge/%E6%B5%8B%E8%AF%95%E6%97%B6%E9%97%B4-2026%E5%B9%B41%E2%80%939%E6%9C%88-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

将低延迟 Azure OpenAI 助手从即将退役的 `gpt-4o-mini` 迁移到新一代模型，要同时面对四个瓶颈：模型推理与思考开销、联网搜索延迟、高峰期容量池挂起与重试，以及 Provisioned Throughput Unit（PTU）内置溢出（spillover）在 HTTP 429 之后才触发重试的问题。2026 年 1 月至 9 月，我们在 Azure OpenAI East US 2 和 Sweden Central 完成了 6 组基准测试与工程验证，回答以下 6 个问题：

1. 在 Responses API 加内置 Bing 搜索（`web_search_preview` 与 Foundry Agent V2 + `BingGroundingAgentTool`）路径下，哪个继任模型能追平 `gpt-4o-mini` 的延迟？Prompt caching 对 TTFT 和月度 TCO 有什么影响？
2. 用 Microsoft WebIQ（`web.search()`）把网页检索移出模型工具调用循环，相比内置 `web_search_preview` 能降低多少用户体感延迟？
3. 为什么不带工具的 `gpt-5.6-luna` 请求循环会出现约 2 s 中位数配 15–60 s 长尾？在 GlobalStandard 和 DataZoneStandard 对齐的 21 格 effort 矩阵下，`gpt-5.6-luna`、`gpt-5.4-nano` 与 `gpt-4o-mini` 怎么排序？
4. 如何用 Azure Monitor 告警、Azure API Management（APIM）主动路由策略（`apim-policy-ptu-routing.xml`）和 Node.js 监控代理，消除被动 PTU spillover 带来的 1–10 s HTTP 429 重试惩罚？
5. Azure OpenAI Priority Processing（预览，按 Standard PAYGO 1.75–2 倍计价）在什么条件下能给 `gpt-5.4` 带来可测量的吞吐与延迟收益（[`AOAI-Priority-Processing-Benchmark/`](AOAI-Priority-Processing-Benchmark/)）？
6. 2026 年 1 月 22 日的早期 `gpt-4o` 与 `gpt-5.1` 对比测试在 7 个开启 prompt caching 的流式场景下测出了什么结果（[`gpt4o-to-gpt51-migration/`](gpt4o-to-gpt51-migration/)）？

核心结论见[实现效果](#实现效果)，复现命令见[操作步骤](#操作步骤)。完整的 130 KB 基准报告、方法学、58 张数据表和附录已迁至 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；Bicep 与 KQL 的 PTU 监控启动套件说明见 [`ptu-monitoring/README.md`](ptu-monitoring/README.md)。2026 年 12 月 7 日，两个早期相关项目已合并为本目录的子章节并保留原有文件：[`AOAI-Priority-Processing-Benchmark/`](AOAI-Priority-Processing-Benchmark/README-CN.md) 与 [`gpt4o-to-gpt51-migration/`](gpt4o-to-gpt51-migration/README.md)。Lenovo Qira Chicago 模型性能与 Model Router 研究独立保存在 [`Model-And-Router-Benchmark`](../Model-And-Router-Benchmark/README-CN.md)。

<img src="images/ttft_by_scenario.png" width="900" alt="分组柱状图，对比五个 Azure OpenAI 模型（gpt-4o-mini、gpt-5.4-nano、gpt-5.4-mini、gpt-5-nano、gpt-5-mini）在五个场景（S1 直连 AOAI、S2 Foundry 无 Bing、S3 Foundry 加 Bing、S4 web_search_preview、S5 WebIQ 端到端）下的 TTFT P50（单位秒）。gpt-4o-mini、gpt-5.4-nano 和 gpt-5.4-mini 直连在 0.57 到 0.62 s，内置搜索在 1.75 到 2.45 s，WebIQ 端到端降到 0.84 到 1.10 s；gpt-5-nano 和 gpt-5-mini 内置搜索达到 3.56 到 4.70 s。">

图里画的是全部五种架构的 TTFT P50（S1 直连 AOAI、S2 Foundry 无 Bing、S3 Foundry + Bing 取自 2026 年 3 月 5 轮合并数据；S4 `web_search_preview` 与 S5 WebIQ 端到端取自 2026 年 6 月 17 日 7 轮对比数据）。将 `gpt-5.4` 系列的 `reasoning.effort` 设为 `"none"` 后，延迟与 `gpt-4o-mini` 处于同一档位；用 WebIQ 把检索移出模型工具循环后，TTFT 降到 0.84–1.10 s。该图为作者基于实测基准数据绘制。

开始之前要知道 5 点：

- **测试日期与网络路径。** 全部测试分布在 2026 年 1 月 22 日（`gpt-4o` vs `gpt-5.1`）、2026 年 3 月 24 至 30 日（East US 2 迁移与 PTU 监控）、2026 年 4 月 5 日（Sweden Central Priority Processing）、2026 年 6 月 16 至 17 日（East US 2 WebIQ）以及 2026 年 9 月 2 至 3 日（Sweden Central `gpt-5.6-luna` / `sol` / `terra`）。测试客户端均位于东亚，所有绝对延迟数字包含跨区往返网络耗时（到 East US 2 约 100–200 ms）。
- **记录时的退役与预览状态。** [Azure OpenAI 模型退役文档](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirements)在 2026 年 3 月将 `gpt-4o-mini`（`2024-07-18`）Global/PTU 退役日期列为 `2026-10-01`；到 2026 年 9 月 2 日，GlobalStandard 已拒绝新建 `gpt-4o-mini` 部署（`ServiceModelDeprecating`），仅 DataZoneStandard 仍可新建。`web_search_preview` 与 [Priority Processing](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/priority-processing) 在测试时为预览功能；截至 2026 年 6 月 17 日，[Microsoft WebIQ](https://www.microsoft.com/en-us/webiq) 处于候补名单限流访问阶段，官网未公布单价表。
- **GUARDRAILS 词元数更正（2026 年 9 月）。** 2026 年 3 月标为 `~1066 tokens` 的 12 节 `GUARDRAILS` 系统提示词，2026 年 9 月经 Responses API `usage` 实测在 `gpt-5.4`、`gpt-5.4-nano` 与 `gpt-5.6-luna` 上只有 `536` 个输入 tokens（含 15 token 问题），4.3 节实测为 `596` tokens，低于 1,024 tokens 的 [prompt caching](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/prompt-caching) 触发门槛。静态前缀超过 1,024 tokens 后缓存正常命中，已在 2026 年 9 月 2 日使用 `guardrails-long`（1,202 输入 tokens）验证。
- **原始数据与 Git LFS。** 根目录测试的逐请求原始 JSON 留在私有源仓库中未公开（见 [`data/README.md`](data/README.md)）；本地运行脚本会把新记录写入被 `.gitignore` 忽略的 `outputs/`。子章节 JSON 数据集和 `ptu-monitor-server/package*.json` 使用 Git LFS 存储，未运行 `git lfs pull` 时本地为指针文件。
- **评测边界。** 本仓库测量延迟（TTFT、推导 TPOT、E2E）、生成吞吐（TPS）、限流响应头和计费 TCO；内置的 sanity 检查只校验回答非空及关键要素存在，不构成人工回答质量评测。

## 实现效果

按工作的先后顺序，6 个结果：

1. [gpt-5.4-nano 追平内置 Bing 延迟并降低短输出成本](#结果-1gpt-54-nano-追平内置-bing-延迟并降低短输出成本)：直连 P50 TTFT `0.59 s` 对 `0.57 s`（`gpt-4o-mini`），`web_search_preview` `2.08 s` 对 `1.57 s`，Foundry+Bing `1.85 s` 对 `1.99 s`；短输出缓存月成本 `$2,533` 对 `$4,912`（降低 48%）。
2. [WebIQ 显式检索将联网 TTFT 降低 36–60%](#结果-2webiq-显式检索将联网-ttft-降低-3660)：单独检索 P50 `183 ms`（P95 `194 ms`，24/24 校验通过），端到端 TTFT 在 `gpt-5.4-mini` 降至 `0.84 s`（快 52.3%）、`gpt-5.4-nano` 降至 `0.99 s`（快 59.8%）、`gpt-4o-mini` 降至 `1.10 s`（快 40.0%）。
3. [gpt-5.6-luna 解码最快，15–62 秒长尾来自容量池挂起与重试](#结果-3gpt-56-luna-解码最快1562-秒长尾来自容量池挂起与重试)：`max_retries=0` 时流式解码 P50 达 `175 tok/s`（25 次请求最大 E2E `3.89 s`）；无缓存对齐矩阵中 DataZone `gpt-5.6-luna`（`none`）E2E `2.354 s` 快于 `gpt-4o-mini` 的 `3.741 s`，而零重试服务端挂起在 `gpt-5.6-terra` 出现 `21/75` 次（中位数 `62.16 s`），在 Luna 1,422 次请求中出现 1 次（`29.48 s` TTFT）。
4. [Azure Monitor 与 APIM 主动路由消除 429 重试延迟](#结果-4azure-monitor-与-apim-主动路由消除-429-重试延迟)：`50` 并发 `300` 次压测的限流响应头可用率 `100%`（`5.7 req/s`，0 次 HTTP 429），Azure Monitor 验证 8 项平台指标（5 分钟峰值 `64,425` tokens，占 950K TPM 的 `6.78%`），代理端到端路由 `6/6` 通过。
5. [输出达到 50 个 token 时，Priority Processing 提升 gpt-5.4 速度](#结果-5输出达到-50-个-token-时priority-processing-提升-gpt-54-速度)：`216` 条 IQR 去噪记录显示 TTFT 从 `1296 ms` 降至 `1221 ms`（-5.8%），长输入 500-token 输出的 TPS 从 `38.2` 升至 `63.6`（+67%，E2E 从 `14.4 s` 降至 `9.1 s`），10 并发下 TTFT P95 从 `3296 ms` 降至 `1590 ms`（-52%）。
6. [早期 GPT-4o 与 GPT-5.1 对比中，gpt-4o 更低延迟而 gpt-5.1 更低成本](#结果-6早期-gpt-4o-与-gpt-51-对比中gpt-4o-更低延迟而-gpt-51-更低成本)：每模型 `35` 次开启缓存的流式请求均 `35/35` 正确，`gpt-4o` 平均 TTFT `0.54 s` / E2E `1.45 s` 低于 `gpt-5.1` 的 `0.97 s` / `1.72 s`，`gpt-5.1` 将 35 次请求总成本从 `$0.0603` 降至 `$0.0258`。

数据来源：结果 1 至 4 汇总自完整基准报告 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)（2026 年 3 月 24 至 30 日 East US 2 迁移与 PTU 验证；2026 年 6 月 16 至 17 日 East US 2 WebIQ 基准；2026 年 9 月 2 至 3 日 Sweden Central `gpt-5.6` 15 个文件 2,976 条记录），以及 [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml)、[`ptu-monitoring/README.md`](ptu-monitoring/README.md)、[`ptu-monitoring/infra/ptu-monitoring.bicep`](ptu-monitoring/infra/ptu-monitoring.bicep)、[`ptu-monitoring/kql-queries.kql`](ptu-monitoring/kql-queries.kql)、[`ptu-monitor-server/src/index.js`](ptu-monitor-server/src/index.js) 和 [`data/README.md`](data/README.md)。结果 5 来自 2026 年 4 月 5 日 Sweden Central 章节 [`AOAI-Priority-Processing-Benchmark/README-CN.md`](AOAI-Priority-Processing-Benchmark/README-CN.md)。结果 6 来自 2026 年 1 月 22 日章节 [`gpt4o-to-gpt51-migration/README.md`](gpt4o-to-gpt51-migration/README.md)。离线验证清单与未测边界见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：gpt-5.4-nano 追平内置 Bing 延迟并降低短输出成本

测试于 2026 年 3 月 24 至 28 日完成（最早的[数据文件](docs/RESULTS_CN.md#c-数据文件)是 3 月 24 日的，原始报告在 commit `0f9ffd4b` 中注明日期为 3 月 28 日；东亚到 East US 2，Responses API + `stream=True`，5 轮独立测试合并，每模型每场景 120 个有效样本；`gpt-5.4` 设 `reasoning.effort="none"`，`gpt-5` 直连设 `"minimal"`、联网设 `"low"`）。Responses API 的直连 TTFT 比 Chat Completions 快约 2 倍（`gpt-5.4-nano` 为 `0.56–0.58 s` 对 `1.20–1.53 s`）。

| 模型（East US 2，Responses API 流式） | 直连 AOAI P50 TTFT（S1，N=120） | `web_search_preview` P50 TTFT（S4，N=119–120） | Foundry + Bing P50 TTFT（S3，N=120） | 月度 TCO：100M 缓存输入 + 20M 输出 | 短输出月成本：100M 缓存请求（约 4–7 输出 token） |
|---|---:|---:|---:|---:|---:|
| `gpt-4o-mini`（基线，无 effort 参数） | 0.57 s | 1.57 s | 1.99 s | $19,500 | $4,912 |
| `gpt-5.4-nano`（`effort=none`） | 0.59 s | 2.08 s | 1.85 s | $27,000 (+38%) | $2,533 (-48%) |
| `gpt-5.4-mini`（`effort=none`） | 0.62 s | 1.90 s | 1.95 s | $98,000 (+403%) | 未测 |
| `gpt-5-nano`（`effort=minimal/low`） | 1.01 s | 8.93 s | 3.56 s | 未建模 | 未测 |
| `gpt-5-mini`（`effort=minimal/low`） | 1.09 s | 6.75 s | 3.80 s | 未建模 | 未测 |

边界与要点（完整表格见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)）：

- `gpt-5-mini` 和 `gpt-5-nano` 在 `web_search_preview` 下不支持 `reasoning_effort="minimal"`（返回 HTTP 400），必须改用 `"low"`，导致 TTFT 升至 6.75–8.93 s；`gpt-5-mini` 在 Foundry+Bing 中因偶发多步搜索出现 `σ=6.27 s`。
- `web_search_preview` 搭配 `tool_choice="required"` 会触发 `gpt-4o-mini`（128K 上下文）上下文溢出；保持 `tool_choice="auto"` 并在系统提示词要求单次搜索即可实现 100% 触发率（每模型 120 样本验证）。
- Prompt caching 对 `gpt-5.4-nano` 的 S3 TTFT 影响仅 `-0.01 s`（缓存 `1.84 s` 对未缓存 `1.85 s`），处于测量噪声范围内。缓存作用在于计费：`gpt-5.4-nano` 缓存输入单价 `$0.020/1M` 低于 `gpt-4o-mini` 的 `$0.075/1M`，单次输出约 `50` tokens 时成本打平。

### 结果 2：WebIQ 显式检索将联网 TTFT 降低 36–60%

测试于 2026 年 6 月 16 至 17 日在 East US 2 完成（`outputs/benchmark_websearch_guardrails_20260617_103004.json`，7 轮测试去除 2 轮预热，每模型 S1/S5 共 15 个有效样本；S4 仅计入搜索已触发的成功记录，`gpt-4o-mini` 和 `gpt-5.4` N=15，`gpt-5-nano` N=13，`gpt-5-mini` N=10）。独立的 WebIQ 纯检索测试测得 **183 ms P50 / 194 ms P95**，**24/24** 项检索检查通过。

<img src="images/webiq_s1_s4_s5.png" width="900" alt="2026 年 6 月 17 日 7 轮基准测试的分组柱状图，对比五个模型在 S1 直连 AOAI、S4 内置 web_search_preview 和 S5 WebIQ 端到端路径下的 TTFT P50。WebIQ 端到端在 gpt-4o-mini 快 40%（1.10 s 对 1.83 s），在 gpt-5.4-mini 快 52%（0.84 s 对 1.75 s），在 gpt-5.4-nano 快 60%（0.99 s 对 2.45 s），在 gpt-5-nano 快 57%（2.02 s 对 4.70 s），在 gpt-5-mini 快 36%（3.02 s 对 4.70 s），其中 WebIQ 检索仅占 184 到 195 ms。">

| 模型（2026 年 6 月 17 日，7 轮测试） | S1 直连 P50 TTFT | S4 `web_search_preview` P50 TTFT | S5 WebIQ 端到端 P50 TTFT（对比 S4） | WebIQ 检索 P50 |
|---|---:|---:|---:|---:|
| `gpt-4o-mini` | 0.66 s | 1.83 s | 1.10 s (-40.0%) | 195 ms |
| `gpt-5.4-mini` | 0.68 s | 1.75 s | 0.84 s (-52.3%) | 184 ms |
| `gpt-5.4-nano` | 0.75 s | 2.45 s | 0.99 s (-59.8%) | 186 ms |
| `gpt-5-nano` | 0.69 s | 4.70 s | 2.02 s (-57.0%) | 184 ms |
| `gpt-5-mini` | 0.81 s | 4.70 s | 3.02 s (-35.8%) | 188 ms |

边界说明：S5 需要应用层自行调用 `WebIQClient.web.search(max_results=5)` 并将检索片段注入在静态系统提示词之后，而 S4 将搜索编排保留在 Responses API 内部。使用 `ContentFormat.passage` 相比 `html` 分别减少 1%（pricing）、23%（news）和 28%（weather）估算上下文 tokens。截至 2026 年 6 月 17 日，WebIQ 公开页面未列出价格表；6 个 WebIQ API 的冒烟测试与细节见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。

### 结果 3：gpt-5.6-luna 解码最快，15–62 秒长尾来自容量池挂起与重试

测试于 2026 年 9 月 2 至 3 日在 Sweden Central 完成（Responses API v1，纯知识问答无工具，`max_retries=0`，共 15 个 JSON 文件、2,976 条记录）。默认参数下 25 次流式请求（`seven_wonders`）中，`gpt-5.6-luna` 25/25 成功，TTFT P50 `2.04 s`、E2E P50 `3.14 s`、最大 E2E `3.89 s`，解码速度 P50 达 `175 tok/s`；显式设置 `reasoning.effort="none"` 后，Luna TTFT P50 从 `2.04 s` 降至 `0.92 s`（E2E P50 `2.24 s`）。

2026 年 9 月 2 日同一时段，`gpt-5.6-sol` 遇到线上容量池饱和事件（04:04–04:20 UTC 期间 34/54 次请求失败，同资源其余模型成功率 100%）：

```text
429 too_many_requests, code: no_capacity
"The system is currently experiencing high demand and cannot process your request.
 Your request exceeds the maximum usage size allowed during peak load.
 For improved capacity reliability, consider switching to Provisioned Throughput."
```

开启 SDK 默认的 `max_retries=2` 后，10 次 Sol 请求中有 4 次变成耗时 `15.2 s`、`16.7 s`（0 重试，服务端挂起）、`20.8 s` 和 `25.7 s` 的 HTTP 200“成功”。同批测试还观测到零重试的服务端挂起：`gpt-5.6-terra` 有 `21/75` 次请求（28%）在 5 s 内返回响应头但首 token 停在 `62.16 s` 中位数（标准差 `0.96 s`），`gpt-5.6-sol` 出现一次 `62.5 s` 首 token 挂起，`gpt-5.6-luna` 在 1,422 次请求中出现 1 次 `29.48 s` TTFT / `29.91 s` E2E 零重试挂起。1,200-token `guardrails-long` 交错测试在 `58/59` 次请求命中缓存，但 4 个模型的 TTFT 均未下降（`p = 0.06–0.85`）。

对齐的无缓存 21 格平衡矩阵（2026 年 9 月 3 日，随机种子 `20260903`，420 次有效流式请求，0 失败，每行缓存命中均为 `0/20`；完整缓存版与无缓存版矩阵见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)）：

| SKU 与模型（无缓存，每行 N=20） | 配置 effort | 平均不可见推理 tokens | 平均可见输出 tokens | 缓存命中 | TTFT P50 / 推导 TPOT P50 | E2E P50 |
|---|---:|---:|---:|---:|---:|---:|
| DataZone `gpt-4o-mini` | N/A | 0.0 | 191.9 | 0/20 | 0.808 s / 16.52 ms | 3.741 s |
| DataZone `gpt-5.6-luna` | `none` | 0.0 | 117.6 | 0/20 | 0.908 s / 12.34 ms | 2.354 s |
| DataZone `gpt-5.6-luna` | `medium` | 67.6 | 145.6 | 0/20 | 1.960 s / 8.50 ms | 3.248 s |
| DataZone `gpt-5.6-luna` | `max` | 231.8 | 140.6 | 0/20 | 3.963 s / 8.21 ms | 5.319 s |
| Global `gpt-5.4-nano` | `none` | 0.0 | 121.5 | 0/20 | 0.998 s / 11.11 ms | 2.316 s |
| Global `gpt-5.6-luna` | `none` | 0.0 | 124.7 | 0/20 | 1.061 s / 8.06 ms | 2.236 s |
| Global `gpt-5.4-nano` | `medium` | 0.0 | 122.7 | 0/20 | 1.033 s / 10.34 ms | 2.264 s |
| Global `gpt-5.6-luna` | `medium` | 60.4 | 148.8 | 0/20 | 1.785 s / 7.12 ms | 2.816 s |

缓存与无缓存两轮平衡矩阵复现一致的结论：DataZone 上 `gpt-5.6-luna`（`none`）完成自然回答更快（E2E P50 `2.354 s` 对 `3.741 s`；`gpt-4o-mini` TTFT 略快 0.05–0.10 s，未通过双检验门控）；GlobalStandard 上 `gpt-5.4-nano` 在 `low`/`medium`/`high` 档首字更快，而 `gpt-5.6-luna` 在所有档位推导 TPOT 更低；同模型 DataZone 与 GlobalStandard 对比未发现系统性 SKU 性能惩罚（默认档 `p >= 0.36`，平衡矩阵中随 effort 档位方向互换）。

### 结果 4：Azure Monitor 与 APIM 主动路由消除 429 重试延迟

PTU 内置溢出（spillover）仅在请求收到 HTTP 429 失败后才触发，每次溢出需承担 `retry-after-ms` 延迟（通常 1–10 s）。三层架构结合 Azure Monitor 告警（`80%` 警告 / `95%` 严重 / HTTP 429）、基于 [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml) 的 APIM 主动路由（读取 `x-ratelimit-remaining-tokens`、将 `ptu-utilization` 缓存 60 s、利用率 `>= 95%` 时直切 `paygo-backend`、429 时以 `buffer-response="false"` 重试一次以保持流式 TTFT），并保留内置 spillover 作为兜底安全网。

<img src="images/azure_monitor_full_dashboard.png" width="900" alt="标题为 Sample Azure Monitor Data 的八格 Azure Monitor 仪表板图：总请求数、Token Transaction、平均延迟、TPM 利用率等八个面板，数值为示例（总请求数峰值 60、5 分钟 Token Transaction 约 51,000、TPM 利用率约占 950K 的 5.4%）。">

图里画的是监控入门套件绘制的八个面板。图中数值是示例数据，图的副标题就是 Sample Azure Monitor Data，不是 2026 年 3 月 30 日的实测值；实测值见下表。

| 验证层（2026 年 3 月 30 日，East US 2 `gpt-5.4-nano`） | 测试输入与范围 | 实测结果 | 资产 |
|---|---|---|---|
| 限流头并发压测 | `300` 次流式请求，`50` 并发 | `100%` HTTP 200（0 次 HTTP 429），`100%` 响应头可用，`5.7 req/s` | `scripts/stress_test_tpm_utilization.py` |
| Azure Monitor 平台指标 | PAYGO 部署上运行 `az monitor metrics list` | 验证 8 项指标：`85` 请求、5 分钟峰值 `64,425` tokens（占 950K TPM 的 `6.78%`）、`300–380 ms` 延迟 | [`ptu-monitoring/infra/ptu-monitoring.bicep`](ptu-monitoring/infra/ptu-monitoring.bicep) |
| Log Analytics KQL 与实时指标 | 诊断设置（`AllMetrics` + `allLogs`）+ OpenTelemetry 代理 | 06:05 UTC 记录 `74` 请求（`avg=307 ms`，`P95=476 ms`）；Live Metrics 延迟 `< 1 s`（入站峰值约 20/s，失败 0/s） | [`ptu-monitoring/kql-queries.kql`](ptu-monitoring/kql-queries.kql) |
| 代理路由端到端测试 | `ptu-monitor-server` 6 项接口检查 | `6/6` 通过：`0%` 走 `ptu`（`TTFT=1226 ms`），模拟 `96%` 切 `paygo`，`50%` 回 `ptu`，`POST /api/stress` 10/10 | [`ptu-monitor-server/src/index.js`](ptu-monitor-server/src/index.js) |

2026 年 3 月 30 日验证的 Log Analytics 原始查询输出：

```text
KQL: AzureDiagnostics | where Category == 'RequestResponse'
     | summarize reqs=count(), avg_ms=avg(DurationMs), p95_ms=percentile(DurationMs,95) by bin(TimeGenerated,5m)

Results:
  2026-03-30T06:05:00  74 requests  avg=307ms  P95=476ms
  2026-03-30T06:10:00  16 requests  avg=418ms  P95=1413ms
```

边界：`AzureOpenAIProvisionedManagedUtilizationV2` 仅适用于 PTU，在 PAYGO 上无数据属设计行为；上线 [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml) 前，应对真实 PTU 部署执行 `scripts/stress_test_tpm_utilization.py` 确认限流响应头行为。

### 结果 5：输出达到 50 个 token 时，Priority Processing 提升 gpt-5.4 速度

测试于 2026 年 4 月 5 日在 Sweden Central 使用 `gpt-5.4`（`2026-03-05`，GlobalStandard，`reasoning_effort=none`，`stream=True`，Standard 与 Priority 交替发送，`216` 条记录 IQR 去噪）完成。完整表格、SLA 核验与成本效益分析见 [`AOAI-Priority-Processing-Benchmark/README-CN.md`](AOAI-Priority-Processing-Benchmark/README-CN.md)。

<img src="AOAI-Priority-Processing-Benchmark/images/priority_processing_benchmark.png" width="900" alt="2026 年 4 月 5 日 gpt-5.4 Standard PAYGO 与 Priority Processing 基准对比图，展示不同输出长度下的 TPS 和 E2E 延迟，Priority 将 TPS 稳定保持在 49.8 tokens/s 及以上，并降低 E2E 延迟。">

| 输入与输出长度（`gpt-5.4`，2026 年 4 月 5 日） | Standard TPS | Priority TPS（变化） | Standard E2E | Priority E2E（变化） | 并发 TTFT P95（10 并发，200 tokens） |
|---|---:|---:|---:|---:|---:|
| 短输入，50 tokens | 34.9 | 48.4 (+39%) | 2.6 s | 2.2 s (-18%) | — |
| 短输入，200 tokens | 42.7 | 58.4 (+37%) | 5.8 s | 4.6 s (-21%) | 3296 ms -> 1590 ms (-52%) |
| 短输入，500 tokens | 45.1 | 60.9 (+35%) | 11.9 s | 9.4 s (-21%) | — |
| 短输入，1000 tokens | 43.1 | 59.7 (+39%) | 24.5 s | 17.9 s (-27%) | — |
| 长输入，200 tokens | 40.1 | 59.8 (+49%) | 6.1 s | 4.6 s (-25%) | — |
| 长输入，500 tokens | 38.2 | 63.6 (+67%) | 14.4 s | 9.1 s (-37%) | — |

关键边界：全长度合并（每档 N=99，IQR 去噪）显示 Priority 将 TTFT P50 从 `1296 ms` 降至 `1221 ms`（-5.8%），标准差从 `±81 ms` 收敛到 `±34 ms`。当输出 `<= 30` tokens 时，解码阶段仅约 `97 ms`（占 E2E 7%），TPS 无可测量收益（`±2%`）。Standard 在 6 个场景中有 5 个低于 50 TPS 门槛（`38.2–45.7` TPS），Priority 保持在 `49.8–63.1` TPS。Priority 价格为 Standard 的 1.75–2 倍（GPT-5.4 为 2 倍），截至 2026 年 4 月 `gpt-5.4` 仅在 3 个区域可用，且超过 128K tokens 或 15 分钟内 TPM 增幅超 50% 会降级为 Standard。

### 结果 6：早期 GPT-4o 与 GPT-5.1 对比中，gpt-4o 更低延迟而 gpt-5.1 更低成本

记录于 2026 年 1 月 22 日的 [`gpt4o-to-gpt51-migration/README.md`](gpt4o-to-gpt51-migration/README.md)，覆盖 7 个流式场景 × 5 轮 = 每模型 `35` 次请求（每条请求附带约 1,030 tokens 固定缓存键前缀）。生成脚本未收录在该子目录中，原始结果通过 Git LFS 保存在 `gpt4o-to-gpt51-migration/benchmark_results.json`。

| 指标（每模型 35 次流式请求，2026 年 1 月 22 日） | `gpt-4o` | `gpt-5.1` |
|---|---:|---:|
| 正确回答数 | 35 / 35 | 35 / 35 |
| 平均端到端延迟 | 1.45 s | 1.72 s |
| 平均首字延迟（TTFT） | 0.54 s | 0.97 s |
| 命中 prompt cache 的输入 token 占比 | 95.9% | 74.3% |
| 35 次请求总成本（美元） | $0.0603 | $0.0258 |

7 个场景中 `gpt-4o` 在 6 个场景平均延迟更低；在长英文产品描述场景下，`gpt-5.1` 更快（`2.01 s` 对 `2.67 s`）。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 结果 1 的延迟测试，2026 年 3 月：S1 至 S3 跑了 5 轮（2,250 次 API 调用），S4 跑了 5 轮，另有 2 轮 prompt caching 测试 | 客户端：东亚的一台 Windows VM；East US 2 的 Azure OpenAI GlobalStandard（PAYGO）部署，既直接调用，也通过带 Bing grounding 的 Foundry Agent V2 项目调用 | 未记录 | 客户端 VM 规格未记录；Azure OpenAI tokens 和 Bing grounding 的用量未记录 |
| 结果 1 的意图分类测试：每个模型 10 条查询 × 10 轮 | Azure OpenAI；区域未记录 | 未记录 | Azure OpenAI tokens：不用缓存时每 1,000 次请求 0.092 美元（`gpt-4o-mini`）和 0.127 美元（`gpt-5.4-nano`）；整次测试的用量未记录 |
| 结果 2 的 WebIQ 测试，2026 年 6 月 16 日和 17 日：一次纯检索测试，以及 S1、S4、S5 各 7 轮（含 2 轮预热） | 东亚的客户端；WebIQ API；East US 2 的 Azure OpenAI GlobalStandard（PAYGO） | 未记录 | Azure OpenAI tokens 用量未记录；截至 2026 年 6 月 17 日，WebIQ 没有公开价格 |
| 结果 3 的其他 `gpt-5.6` 测试，2026 年 9 月 2 日和 3 日：默认设置、SDK 重试、effort 阶梯、能力横向对比、同场 `gpt-4o-mini` 基线，以及有缓存的 21 格矩阵 | 客户端：东亚的一台 Windows 工作站；Sweden Central 的 Azure OpenAI GlobalStandard 和 DataZoneStandard 部署 | 未记录 | Azure OpenAI tokens 用量未记录 |
| 结果 3 的 1,200-token 系统提示词测试，三个条件依次运行（3 × 68 条记录），2026 年 9 月 2 日 | 同一客户端；GlobalStandard 上的 `gpt-5.6-luna`、`gpt-5.6-sol`、`gpt-5.6-terra` 和 `gpt-5.4-nano` | 13 分钟，06:20 至 06:33 UTC | Azure OpenAI tokens 用量未记录 |
| 结果 3 的 1,200-token 系统提示词测试，三个条件交错运行（204 条记录），2026 年 9 月 2 日 | 同一客户端和部署 | 15 分钟，07:30 至 07:45 UTC | Azure OpenAI tokens 用量未记录 |
| 结果 3 的缓存未命中检查：四个单元格，有缓存和永不缓存各测一遍（176 条记录，计入统计 160 条），2026 年 9 月 3 日 | 同一客户端；DataZoneStandard 上的 `gpt-4o-mini` 和 `gpt-5.6-luna`，GlobalStandard 上的 `gpt-5.4-nano` 和 `gpt-5.6-luna` | 11 分钟，12:57 至 13:08 UTC | Azure OpenAI tokens 用量未记录 |
| 结果 3 的永不缓存 21 格矩阵（462 条记录，计入统计 420 条），2026 年 9 月 3 日 | 同一客户端和这四个部署 | 29 分钟，13:34 至 14:03 UTC | Azure OpenAI tokens 用量未记录 |
| 结果 4 的 PTU 监控验证，2026 年 3 月 30 日：50 并发、300 次请求的压测，Azure Monitor 指标，Log Analytics KQL，Live Metrics 和 6 项路由检查 | East US 2 的 Azure OpenAI `gpt-5.4-nano` PAYGO，加上 Azure Monitor、Log Analytics 和 Application Insights；路由代理 `ptu-monitor-server` 跑在一台 Azure VM 上 | 未记录 | VM 规格未记录；Azure OpenAI tokens 和各项监控服务的费用未记录 |
| 结果 5 的 Priority Processing 测试，2026 年 4 月 5 日：Standard 与 Priority 交替发送，216 条记录 | 客户端：东亚的一台 Windows VM；Sweden Central 的 Azure OpenAI `gpt-5.4` GlobalStandard | 未记录 | 客户端 VM 规格未记录；Azure OpenAI tokens 用量未记录；`gpt-5.4` 的 Priority 按 Standard 的 2 倍计费 |
| 结果 6 的对比测试，2026 年 1 月 22 日：每个模型 35 次流式请求 | Azure OpenAI；区域和客户端未记录 | 未记录 | 文件里记录的 35 次请求总成本：`gpt-4o` 0.0603 美元，`gpt-5.1` 0.0258 美元 |
| 第 1 步的离线测试 | 本机；2026 年 12 月 8 日在 Windows 上用 Python 3.13.17 实测 | 不到 1 秒：跑了 3 次，每次 0.27 到 0.34 秒，`Ran 14 tests`，`OK` | 不产生 Azure 费用 |

数据来源：四个实测耗时是 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 为这几次测试记录的 UTC 时间窗，在 3.5.6 节（交错运行，以及它之前按条件依次运行的第一遍）和 3.5.8 节（缓存未命中检查和永不缓存矩阵）；本目录里的其他测试都没有记录用时。日期、记录数和运行位置来自同一文件的 WebIQ 补充测试、第 2、3.4、3.5、4.1、4.3、7.6、7.7 节和附录 C，以及 [`AOAI-Priority-Processing-Benchmark/README-CN.md`](AOAI-Priority-Processing-Benchmark/README-CN.md) 的第 8 节（测试方法论）和 [`gpt4o-to-gpt51-migration/README.md`](gpt4o-to-gpt51-migration/README.md)；结果 6 的请求成本也记录在后者里。没有哪个阶段记录了 Azure VM 规格，所以没有套用 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）。Azure OpenAI 按 token 计费：结果 1 计算 TCO 用的每百万 token 单价在 `docs/RESULTS_CN.md` 第 4.2 节，每 1,000 次意图分类请求的费用在第 4.3 节；但这些测试都没有记录 token 总量，只有结果 6 记录了请求的总成本。表里没有计入：客户端机器、Bing grounding、WebIQ、Azure Monitor、Log Analytics、Application Insights、存储、网络和空闲时间。离线测试的用时是 2026 年 12 月 8 日在本目录运行 3 次 `python -m unittest discover -s tests` 的挂钟时间。

## 操作步骤

按以下步骤离线验证本仓库，或在自己的订阅中复现各项基准测试与 PTU 监控链路。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏拉取项目、安装 Python 依赖并运行离线测试 | `git sparse-checkout set Agents/AOAI-Model-Migration-Benchmark`，`python -m unittest discover -s tests -v` | 数秒（离线测试） |
| 2 | 本机 | 运行 S1 直连、S4 `web_search_preview` 与可选 S5 WebIQ 基准 | `python scripts/benchmark_websearch_guardrails.py --endpoint ... --api-key ... [--webiq-key ...]` | 未记录 |
| 3 | 本机 | 运行 `gpt-5.6` 知识型直连延迟基准并校验本地结果表 | `python scripts/benchmark_luna_knowledge_qa.py --endpoint ... --models ... --max-retries 0` | 11 分钟（160 请求缓存实验）；29 分钟（420 请求矩阵）；其余未记录 |
| 4 | Azure + 本机 | 部署 Azure Monitor + APIM Bicep 套件、应用 `apim-policy-ptu-routing.xml` 并压测限流头 | `./deploy.sh ...`，`python scripts/stress_test_tpm_utilization.py ...` | Log Analytics KQL 数据出现约 5 分钟；部署与压测耗时未记录 |
| 5 | 本机 | 对 `gpt-5.4` 复现 Priority Processing 章节基准 | `python AOAI-Priority-Processing-Benchmark/scripts/benchmark_priority_processing.py --endpoint ... --api-key ... --deployment ...` | 未记录 |

前置条件：

- **Python 与依赖。** Python 3.10+ 及 `requirements.txt`（`openai==2.14.0`、`httpx==0.28.1`、`numpy==2.2.1`、`requests==2.32.3`、`azure-ai-projects==2.0.0b2`、`azure-identity==1.19.0`、`webiq==0.1.0`）。离线测试仅使用标准库。
- **Azure OpenAI 部署与认证。** 已创建部署的 Azure OpenAI 资源和 API key（`scripts/benchmark_luna_knowledge_qa.py` 同时支持 `az login` Microsoft Entra ID），并开通 Responses API（`2025-04-01-preview` 或 `/openai/v1/responses`）。Foundry Agent 脚本（`benchmark_3s_detective.py`、`benchmark_3s_cached.py`）还需 `AZURE_AI_PROJECT_ENDPOINT` 和 `BING_CONNECTION_NAME`。
- **可选 WebIQ 访问。** 运行 S5 显式检索和 `benchmark_webiq_personal_search.py` 时，需提供来自 WebIQ 门户的 `WEBIQ_API_KEY`（或 `--webiq-key`）。
- **可选 PTU 监控与代理。** 运行 `ptu-monitoring/deploy.sh` 需安装 Azure CLI（`az`）并拥有目标资源组部署权限；运行 `ptu-monitor-server/` 需 Node.js 18+ 和 Application Insights 连接字符串。
- **Git LFS。** 如需读取 `AOAI-Priority-Processing-Benchmark/data/`、`gpt4o-to-gpt51-migration/benchmark_results.json` 或 `ptu-monitor-server/package.json` 的真实内容，先执行 `git lfs pull`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/AOAI-Model-Migration-Benchmark
cd Agents/AOAI-Model-Migration-Benchmark
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

最后一条命令不依赖 Azure 凭据或第三方库，结束时输出：

```text
Ran 14 tests in <n>s

OK
```

### 2. 运行 web_search_preview 与 WebIQ 联网检索基准

```bash
python scripts/benchmark_websearch_guardrails.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --api-key YOUR_API_KEY \
  --webiq-key YOUR_WEBIQ_API_KEY \
  --iterations 7 --warmup 2

export WEBIQ_API_KEY="YOUR_WEBIQ_API_KEY"
python scripts/benchmark_webiq_personal_search.py \
  --mode search --iterations 5 --warmup 1
```

`benchmark_websearch_guardrails.py` 会打印分模型汇总，并将结果写入 `outputs/benchmark_websearch_guardrails_<timestamp>.json`：

```text
======================================================================
  GRAND SUMMARY — S1 vs S4 (web_search_preview) vs S5 (WebIQ)
======================================================================
  Model            |   S1 P50 |   S4 P50 |   S5 P50 |    WS OH | WebIQ OH |  S5 faster
  ------------------------------------------------------------------------------------------
  gpt-5.4-nano     |    0.75s |    2.45s |    0.99s |   +1.71s |   +0.24s |      59.8%

Saved: outputs/benchmark_websearch_guardrails_<timestamp>.json
DONE.
```

### 3. 运行 gpt-5.6 知识型直连延迟基准

```bash
python scripts/benchmark_luna_knowledge_qa.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --models gpt-5.6-luna,gpt-5.6-sol,gpt-5.6-terra,gpt-5.4,gpt-5.4-nano \
  --queries seven_wonders --mode both --iterations 27 --warmup 2 --max-retries 0

python scripts/benchmark_luna_knowledge_qa.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --models gpt-5.6-luna,gpt-5.6-terra,gpt-5.4-nano,gpt-5.6-sol \
  --conditions guardrails-long,guardrails-long+bust,none --iterations 17 --warmup 2

python scripts/benchmark_luna_knowledge_qa.py --report-from outputs/benchmark_luna_knowledge_qa_<timestamp>.json
python scripts/verify_luna_readme_numbers.py outputs/ docs/RESULTS.md docs/RESULTS_CN.md
```

每条 JSON 记录都会保存 HTTP 状态码、`x-request-id` / `apim-request-id`、`retries_taken`、`auth_seconds`、`cached_tokens`、TTFT、推导 TPOT 和 E2E；`verify_luna_readme_numbers.py` 基于本地 `outputs/` 文件重算 3.5 节全部表格，全部一致时输出 `README_NUMBER_CHECK=PASS` 并以 0 退出。

### 4. 部署 PTU 监控、应用 APIM 策略并运行 TPM 压测

```bash
cd ptu-monitoring
chmod +x deploy.sh
./deploy.sh \
  --resource-group rg-<your-resource-group> \
  --aoai-name your-aoai-resource \
  --ptu-endpoint https://<your-resource>.openai.azure.com \
  --paygo-endpoint https://<your-resource>.openai.azure.com \
  --email ops-team@company.com

cd ..
python scripts/stress_test_tpm_utilization.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --api-key YOUR_API_KEY \
  --deployment gpt-5.4-nano \
  --concurrency 50 --total 300 \
  --output results.json
```

`./deploy.sh` 完成后，将 [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml) 粘贴到 APIM API 操作策略编辑器中，并核对最终上游 URL 只含一段 `/openai/deployments/...`。`stress_test_tpm_utilization.py` 会逐条打印限流头并在结束时输出：

```text
============================================================
SUMMARY:
  Total time:    <n>s
  Success (200): 300
  HTTP 429:      0
  Other errors:  0
  Throughput:    5.7 req/s
  429 Rate:      0.0%
```

### 5. 运行 Priority Processing 章节基准

```bash
python AOAI-Priority-Processing-Benchmark/scripts/benchmark_priority_processing.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --api-key YOUR_API_KEY \
  --deployment YOUR_DEPLOYMENT_NAME \
  --iterations 8 --warmup 2
```

支持的模型、区域和 IQR 去噪方法见 [`AOAI-Priority-Processing-Benchmark/README-CN.md`](AOAI-Priority-Processing-Benchmark/README-CN.md)。

### 某一步停下来时

| 看到的内容 | 处理方式 |
|---|---|
| `Missing required environment variables: ...` | 先在终端导出 `AZURE_OPENAI_ENDPOINT` 和 `AZURE_OPENAI_API_KEY`（运行 `benchmark_3s_*.py` 还需 `AZURE_AI_PROJECT_ENDPOINT` 与 `BING_CONNECTION_NAME`）。 |
| `Set WEBIQ_API_KEY or pass --webiq-key. Do not hardcode keys.` 或 `E2E mode requires AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY.` | 运行 `benchmark_webiq_personal_search.py` 前先设置 `WEBIQ_API_KEY`（`--mode e2e` 同时设置 AOAI 变量）。 |
| `benchmark_websearch_guardrails.py is required because this benchmark reuses its GUARDRAILS prompt and model metadata.` | 在项目根目录运行 personal-search 脚本，并保持脚本都位于 `scripts/` 内。 |
| `--endpoint or AZURE_OPENAI_ENDPOINT is required`、`Unknown query id '...'` 或 `'none+bust' is meaningless` | 传入有效的 `--endpoint`；`--queries` 仅可从 `seven_wonders`、`tcp_udp`、`palindrome_py`、`speed_math`、`json_capitals` 或 `all` 中选取；`+bust` 只能搭配非空系统提示词预设。 |
| `gpt-5-mini` / `gpt-5-nano` 搭配 `web_search_preview` 返回 HTTP 400 | `gpt-5` 系列在 `web_search_preview` 下拒绝 `reasoning_effort="minimal"`；最低改用 `effort="low"`，或切换至 `gpt-5.4-nano`（`none`）或 WebIQ 显式检索。 |
| `gpt-4o-mini` 搭配 `web_search_preview` 报错 `Your input exceeds the context window` | 移除 `tool_choice="required"`，保留默认的 `tool_choice="auto"` 并在系统提示词要求单次搜索。 |
| `429 too_many_requests, code: no_capacity` 或 15–62 s 的 HTTP 200 卡顿 | 改用 `--max-retries 0` 复测，记录 `x-request-id` / `apim-request-id` 上报容量池事件，并将低延迟流量迁至 PTU 加 APIM 主动路由。 |
| 在 GlobalStandard 新建 `gpt-4o-mini` 报 `ServiceModelDeprecating` | 仅作基线对比时改用 `DataZoneStandard`，或直接部署 `gpt-5.4-nano`。 |
| 12 节 `GUARDRAILS` 提示词下 `cached_tokens` 一直为 `0` | 该提示词在 `gpt-5.4` / `gpt-5.6-luna` 上只有 `536` tokens（低于 1,024 门槛）；核对 `usage.input_tokens_details.cached_tokens`，改用 `--conditions guardrails-long,guardrails-long+bust,none` 验证。 |
| `ptu-monitoring/deploy.sh` 报 `Unknown: <arg>` 或上游路径出现 `/openai/openai/...` | 仅传入 `--resource-group`、`--aoai-name`、`--ptu-endpoint`、`--paygo-endpoint`、`--email` 和 `--location`，并检查 APIM 后端基地址与操作路径拼接。 |
| 章节 JSON 文件或 `ptu-monitor-server/package.json` 内容为 `version https://git-lfs.github.com/spec/v1` | 执行 `npm install` 或读取章节原始 JSON 之前，先运行 `git lfs pull`。 |
