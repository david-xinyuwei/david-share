# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明 CI 中的 7 项离线检查、`tests/` 下全部 15 个测试类的断言范围、文字渲染评分与账单单价的计算口径，以及离线检查不覆盖的内容。

## CI 中的七项离线检查

以下七条命令全部配置在 `.github/workflows/mai-image-benchmark-ci.yml`，只需 Python 3.13、`requirements.txt` 锁定的依赖、`pytest`，以及已拉取的 Git LFS JSON/CSV/TXT 证据文件。全部命令不调用 Azure 端点、不需要凭据。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测，各运行 3 次：`python -m pytest tests -q` 用了 4.95 到 5.11 秒，`python scripts/render_paired_report.py --check` 用了 1.82 到 4.27 秒，dry-run `python scripts/benchmark_5way_v2.py --mai-model MAI-Image-2.6 --gpt-model gpt-image-2.5-flare:medium,high --dry-run` 用了 0.32 到 0.34 秒。

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试套件 | `python -m pytest tests -q` | Python、`requirements.txt`、`pytest`、LFS JSON/CSV/TXT | 95 个测试（1,230 个子测试）：覆盖执行器请求契约、归档 SHA-256 完整性、评分规则、账单计算、公开边界脱敏和渲染后的 README 版式 | Azure 在线端点是否接受请求或重现相同耗时 |
| 报告与证据一致性 | `python scripts/render_paired_report.py --check` | Python 与 LFS JSON/CSV | `README.md` 和 `README_CN.md` 与 `data/` 当前证据重新渲染的结果逐字节一致 | 画面主观美感或人工通读质量 |
| 账单单价重算 | `python scripts/effective_prices.py data/billing-20260920 --check` | Python 与账单 JSON | `effective-prices.json` 与归档的 Azure Cost Management `ActualCost` 原始响应（`PreTaxCost` 除以计费 token）一致 | 未来公布目录价或客户协议折扣 |
| 文字渲染评分（常规集） | `python scripts/score_text_rendering.py --check data/text-rendering-20260918/text-scoring.json` | Python 与文字评分 JSON | 全部 120 个样本得分可从归档转录按忽略空白规则离线重算 | 判读器在扭曲艺术字上零误差 |
| 文字渲染评分（难题集） | `python scripts/score_text_rendering.py --check data/text-hard-20260919/text-scoring.json` | Python 与文字评分 JSON | 全部 382 个样本得分按同一规则离线重算一致 | MAI-Image-2.6 官方承诺支持中文 |
| 换帽图像编辑（GPT-Image-2） | `python scripts/summarize_edit_hat_swap.py data/edit-hat-swap-20260909-auto --check` | Python 与编辑归档 | 2 轮共 8 张输出、第 2 轮顺序反转、`size=auto` 契约、SHA-256 一致、5 项保持清单完整 | 审美偏好胜负 |
| 换帽图像编辑（GPT-Image-2.5） | `python scripts/summarize_edit_hat_swap.py data/edit-hat-swap-gpt25-20260921 --check` | Python 与编辑归档 | 2 轮共 6 张输出、第 2 轮顺序反转、`size=auto` 契约、SHA-256 一致、5 项保持清单完整 | 审美偏好胜负 |

## 离线测试类清单

```powershell
python -m pytest tests -q
```

全部 95 个测试不调用在线服务；模拟 HTTP 响应仅用于 `tests/test_runner.py` 的单元测试。

| 测试文件 | 测试类 | 数量 | 断言的内容 |
|---|---|---|---|
| `tests/test_edit_hat_swap.py` | `EditHatSwapEvidenceTests` | 8 | 两轮反转顺序；输入 JPEG 的 SHA-256 与尺寸（553x311）；5 项保持清单完整；宽高比标记由像素实测算出；篡改输出被拒；第 12 题渲染与被作废归档边界 |
| `tests/test_layout_gates.py` | `LayoutGateTests` | 8 | 每个文内 `#anchor` 指向真实标题；必需的 目的 / 实现效果 / 操作步骤 与各子节存在；调用路径与实测拓扑为两张独立 Mermaid 图；锁定 `requirements.txt` 安装；步骤覆盖全部模型版本；已退役路径与模型不复现；每个脚本与顶层目录均有文档说明 |
| `tests/test_paired_summary.py` | `PairedSummaryTests` | 1 | 未到终态（`WARMUP`）的运行不能生成正式报告 |
| `tests/test_paired_summary.py` | `CompleteMatrixTests` | 8 | 88 样本矩阵剔除 4 次预热；失败样本留在计划分母中；预热 usage 与响应元数据一致；错误 provider 被拒；非有限耗时被拒；第 2 轮顺序锁定；源码快照与公开脱敏投影 hash 校验 |
| `tests/test_public_artifacts.py` | `PublicArtifactTests` | 5 | 非账单归档不含金额字段（`price`、`cost`、`usd`）；账单归档严格源自 Azure Cost Management `ActualCost` 计量项；执行器与归档源码不含价格常量；文字评分归档使用忽略空白规则；归档 Python 文件不含本机路径或凭据标记 |
| `tests/test_report.py` | `ComparisonReportTests` | 11 | 每轮包含全部配置；失败样本不被旧图替换；缺失或错位图片被拒；跨会话单元格表头带日期；耗时表保留失败格；复现步骤覆盖每个归档；异常保留计划分母；列标签人类可读；重复渲染幂等且清除退役模型 |
| `tests/test_report.py` | `TierCoverageClaimTests` | 6 | 仅当每个已测 GPT 部署接受的全部档位均已实测时标题才可声明全质量档位；未知模型抛 `ValueError`；MAI 无质量档位 |
| `tests/test_report.py` | `AutoTierAttributionTests` | 2 | 不允许用 `TOKENS_TO_TIER` 反推档位；`auto` 排在最后且要求 `OFFICIAL_TIERS` 含显式档位 |
| `tests/test_run_edit_hat_swap.py` | `PublicEditRunnerTests` | 9 | 第 2 轮顺序反转且仅向 GPT 传 `size=auto`；兼容早先 GPT-Image-2 标签；非 JPEG 被拒；两轮输出核验与篡改拦截；两份 README 完整暴露编辑复现命令与锚点；强制正方形输出永不渲染 |
| `tests/test_runner.py` | `RequestEvidenceTests` | 8 | 6 个 GPT 质量档位保留 usage、900 秒超时与 SHA-256；`quality=auto` 记录服务端回显的 `service_quality`；MAI 不传 `quality`；`web_grounding` 对照仅改该布尔值且拒绝字符串布尔值；记录 HTTP 429 退避；拒绝异常尺寸 PNG；API Key 模式不调用 Entra CLI |
| `tests/test_scoring_and_prices.py` | `ScoringRuleTests` | 8 | 换行排版不判拼写错误；分母不含空白；字符级最优窗口匹配与整段完整子串匹配；多行分段计分；`"NONE"` 得 0 分；归档文字得分与判读器校准可离线重算且目标一致 |
| `tests/test_scoring_and_prices.py` | `InvoiceDerivationTests` | 4 | 归档单价可从 Cost Management 原始 JSON 重算；浮点单价精确舍入到美分；每 1,000 张成本采用实测固定 token 数；零用量与未知计量项被忽略 |
| `tests/test_section_readability.py` | `SectionReadabilityTests` | 11 | 联网与图像编辑小节逐字引用冻结提示词；本项目输入与结果不放进 `<details>` 折叠块；能力结论与无画质评分边界位于图片对比之前；图片位于指标与联网之前；文字小节展示被打分原图；输入位于首个指标表之前；声明保持标准与无 alpha 通道边界；标签人类可读且附输入图 SHA-256 |
| `tests/test_summary.py` | `SummaryTests` | 3 | 描述性均值、P50、线性插值 P95 与样本标准差；拒绝未到终态的运行；MAI 专用汇总器拒绝其他模型 |
| `tests/test_web_grounding.py` | `GroundingPublicationTests` | 3 | 出处 hash 与完整 12 样本记录一致；8 张选例原图内联渲染于主 README 且不建卫星页；选例 4 对 4 指标与原始样本一致（`4/4` 对 `1/4`、`0` 对 `3` 次 HTTP 408） |

## 评分与测量口径

- **请求耗时与任务耗时**：请求耗时从 `requests.post` 调用前到完整 HTTP 响应返回，仅统计返回图片的成功尝试（不含 JSON/base64 解码、写盘和 `pacing_wait_seconds`）。任务耗时覆盖重试、退避等待与响应处理，按全部计划样本统计。
- **文字渲染评分**：每张图由 `gpt-5.6-terra` 转录文字，去掉全部空白后与目标串比对。字符准确率取整段转录中与目标等长的最优匹配窗口；整段正确要求目标串作为连续子串完整出现。判读器校准使用微软雅黑（`msyh.ttc`）把同样目标渲染为清晰图，按同一套评分规则复测误差下限。
- **账单每千张成本**：有效单价取自 Azure Cost Management `ActualCost`（`data/billing-20260920/cost-query-response.json`）的 `PreTaxCost / UsageQuantity`，再乘以各配置在 1024x1024 下实测恒定的输出图 token 数。

## 离线测试未覆盖的内容

- Azure 在线部署状态、配额余量、不同区域的耗时可复现性，以及对在线端点的 Microsoft Entra 或 API Key 认证。
- 画面审美质量、主观画质打分或人工盲评（本仓库通过并排原图交由读者自行判断）。
- 文生图 1024x1024 以外的分辨率（并入的 `GPT-Image-2-Token-Bucket-Benchmark/` 专题另测了 1024x1536 与 1536x1024）、多图参考输入或大于 1 的并发压测。
- 两个并入的子目录（`Image-Generation-US-Region-Benchmark/` 与 `GPT-Image-2-Token-Bucket-Benchmark/`）保留原有归档文件，不由 `scripts/render_paired_report.py` 改写。
