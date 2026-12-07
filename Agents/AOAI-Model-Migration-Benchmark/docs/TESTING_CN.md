# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) / [English README](../README.md)

本页说明项目里每项检查验证什么、各个离线测试类的断言内容、Git LFS 文件与未公开原始数据的处理方式，以及离线测试覆盖不到的范围。

## 检查总览

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 只要 Python 3.10+ 标准库 | 根目录文件与合并章节完整存在；全部 11 个 Python 脚本语法无误；纯函数校验与统计逻辑正确；`apim-policy-ptu-routing.xml` 可解析且包含阈值主动路由、非缓冲流式传输与 429 重试；KQL 和 Bicep 资产定义完整；JSON 或 Git LFS 指针合法；README 核心数字与详情页一致 | 在线 Azure OpenAI、WebIQ 或 APIM 端点是否接受请求 |
| 3.5 节数字复核脚本 | `python scripts/verify_luna_readme_numbers.py outputs/ docs/RESULTS.md docs/RESULTS_CN.md` | Python 3.10+ 以及一次实测后保存在本地 `outputs/benchmark_luna_knowledge_qa_2026*.json` 的原始记录 | 3.5 节的延迟、token、重试与置换检验数字与原始 JSON 文件逐格一致 | 缺少本地原始 JSON 时的任意运行 |
| 在线 grounding 与迁移基准脚本 | `python scripts/benchmark_websearch_guardrails.py ...` 与 `python scripts/benchmark_luna_knowledge_qa.py ...` | Azure OpenAI 部署、`requirements.txt` 中的依赖包、可选 `WEBIQ_API_KEY` | 在你的订阅与区域中的实时 TTFT、TPOT、E2E 延迟、缓存命中与搜索触发情况 | 其他区域或不同容量池负载下的表现 |
| PTU 限流头与路由检查 | `python scripts/stress_test_tpm_utilization.py ...` 与 `ptu-monitor-server` | Azure OpenAI PTU 或 PAYGO 部署、可选 Node.js 18+ 与 Application Insights | 并发负载下限流响应头可用性、利用率计算及代理层 PTU 到 PAYGO 切换逻辑 | 策略 XML 真正贴到 APIM API 操作后的运行时表现 |

## 离线测试

在 `Agents/AOAI-Model-Migration-Benchmark` 目录运行：

```powershell
python -m unittest discover -s tests -v
```

这 14 项测试不需要 Azure 凭据、网络访问或第三方 Python 包。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TestProjectStructureAndChapters` | 4 | 根目录文档、图片、脚本和 `data/README.md` 均存在且非空；两个合并章节子目录（`AOAI-Priority-Processing-Benchmark/` 和 `gpt4o-to-gpt51-migration/`）保留了全部文件；`ptu-monitoring/` 与 `ptu-monitor-server/` 资产完整；根目录 `apim-policy-ptu-routing.xml` 与 `ptu-monitoring/apim-policy-ptu-routing.xml` 逐字节一致 |
| `TestPythonScriptsSyntaxAndFunctions` | 4 | 全部 11 个 Python 脚本（`scripts/` 下 10 个与 `AOAI-Priority-Processing-Benchmark/scripts/` 下 1 个）均可通过 `ast.parse`；`benchmark_websearch_guardrails.py` 导出了 5 个候选模型、3 个查询和 12 节 `GUARDRAILS` 提示词；`benchmark_luna_knowledge_qa.py` 中 5 个知识问答 sanity 检查函数在 AST 隔离环境下通过正常样本、拒绝异常样本；`verify_luna_readme_numbers.py` 的 `pct`、`permutation_p` 和 `cells()` 正确剔除 warmup、失败记录和 `auth_seconds > 0.5` 的客户端刷新样本 |
| `TestApimPolicyAndMonitoringAssets` | 2 | `apim-policy-ptu-routing.xml` 可通过 `xml.etree.ElementTree` 解析，按 `{{ptu-routing-threshold}}` 在 `paygo-backend` 和 `ptu-backend` 间切换，在 HTTP 429 时重试 1 次且保持 `buffer-response="false"`，缓存 `ptu-utilization` 60 秒，并在 `AOAI-PTU` 命名空间上报 `PTU Utilization`；`ptu-monitoring/kql-queries.kql` 包含全部 7 条编号查询，`ptu-monitoring/infra/ptu-monitoring.bicep` 设置了 80% / 95% 阈值与诊断/告警资源 |
| `TestDataFilesAndGitLfsHandling` | 2 | `data/README.md` 记录了 4 类 `outputs/*.json` 输出命名；章节 JSON（`AOAI-Priority-Processing-Benchmark/data/*.json`、`gpt4o-to-gpt51-migration/benchmark_results.json`）以及 `ptu-monitor-server/package*.json` 为合法 JSON 或合法 Git LFS 指针（含 `version https://git-lfs.github.com/spec/v1`、64 位 SHA-256 `oid` 和正整数 `size`） |
| `TestEvidenceNumberParity` | 2 | 月度 TCO 算术（`$19,500`、`$27,000`、`$98,000`）与 TPM 利用率百分比（`6.78%`、`1.36%`）与表格一致；`README.md` 和 `README-CN.md` 的核心指标数字全部可回溯到 `docs/RESULTS.md` 和两个章节 README |

## Git LFS 文件与未公开原始数据

- **公开仓库边界（`data/README.md`）。** 2026 年 3 月、6 月和 9 月根目录运行的逐请求原始 JSON 记录未放入公开仓库，以避免暴露客户追踪数据。本地运行基准脚本后，新的 JSON 输出默认写入已被 `.gitignore` 忽略的 `outputs/` 目录。
- **Git LFS 指针。** 在未执行 `git lfs pull` 的检出环境中，`AOAI-Priority-Processing-Benchmark/data/` 下的 JSON、`gpt4o-to-gpt51-migration/benchmark_results.json` 以及 `ptu-monitor-server/package.json`、`package-lock.json` 是约 130 字节的 LFS 指针文件。离线测试在指针状态下校验指针格式，在拉取真实对象后直接解析 JSON。

## 离线测试未覆盖的范围

- 当前 Azure OpenAI、Microsoft Foundry 和 Microsoft WebIQ 在线接口的实时兼容性。
- 真实 PTU 部署上的限流响应头表现（2026 年 3 月 30 日验证使用的是 PAYGO `gpt-5.4-nano`，`AzureOpenAIProvisionedManagedUtilizationV2` 在 PAYGO 上无数据属预期行为）。
- Bicep 端到端部署（`ptu-monitoring/deploy.sh`）、APIM 运行时策略表达式编译，以及 Node.js `ptu-monitor-server` 的实际 HTTP 执行。
- 超出 [`docs/RESULTS_CN.md`](RESULTS_CN.md) 所记录轻量 sanity 检查范围的人工回答质量评测。
