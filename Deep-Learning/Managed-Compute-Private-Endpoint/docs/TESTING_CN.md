# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 CI 与本地可执行的 6 项离线校验、各个单元测试类的断言内容，以及离线测试无法替代的线上验证边界。

## 6 项离线校验

所有离线校验均不需要 Azure 凭据、GPU 或线上推理端点。GitHub Actions（`.github/workflows/managed-compute-private-endpoint-ci.yml`）在 Ubuntu 与 Windows 的 Python 3.11 和 3.13 环境中运行全部 6 条命令，并在 Ubuntu Python 3.13 作业中额外执行 `az bicep build` 编译 `infra/main.bicep`。

| 校验项 | 命令 | 依赖 | 能证明什么 | 不能证明什么 |
|---|---|---|---|---|
| 字节码编译 | `python -m compileall -q scripts tests` | Python 3.11+ 标准库 | `scripts/` 与 `tests/` 下全部 Python 文件语法正确 | 对真实 Azure 服务的运行时行为 |
| 单元测试 | `python -m unittest discover -s tests -v` | Python 3.11+ 标准库 | 94 个离线测试覆盖 URL 与 DNS 分类、探针契约、仅创建 ACI 提交、零 PATCH 公网访问拒绝门禁、流式负载测试解析、证据血缘、双语回译校验与规则合同变异 | 真实 Azure ARM 或数据面拦截行为 |
| 派生证据同步 | `python scripts/build_evidence.py --check` | Python 3.11+ 标准库 | `evidence/connectivity-run.json` 与 `evidence/cli-transcript.txt` 同已入库的 `evidence/raw/*.json` 及当前脚本 SHA-256 一致 | 对未公开原始 Azure 日志的独立真实性认证 |
| 回译与数字一致性 | `python scripts/azure_translator_backtranslate.py --check` | Python 3.11+ 标准库 | `evidence/translator-back-translation.json` 与 2026-09-04 Azure AI Translator 基线快照（`evidence/translator-source/`）哈希一致、具备 HTTP 200 回执且数字漂移为 0，同时当前 `README.md` 与 `README-CN.md` 之间数字漂移为 0 | 重构后的文本重新调用过在线 Azure AI Translator |
| 公开内容审计 | `python scripts/validate_repo.py --public-content-only` | Python 3.11+ 标准库 | 仓库文本文件中不包含真实 UUID、非示例邮箱、自动生成的 Foundry 账号名、真实资源组名、JWT、明文 Bearer 凭据或真实 Azure AI 端点 | 仓库外部环境的密钥管理 |
| 仓库总校验 | `python scripts/validate_repo.py` | Python 3.11+ 标准库 | 必选文件、`.gitattributes`、图片 SHA-256 与尺寸、全部 15 条 `RUN-001`..`RUN-015` 规则、负向变异与 `evidence/rule-results.json` 同步均通过 | 线上 ETag 生效情况或容器 Pod 位置 |

## 离线单元测试

```bash
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/build_evidence.py --check
python scripts/azure_translator_backtranslate.py --check
python scripts/validate_repo.py --public-content-only
python scripts/validate_repo.py
```

这 94 个测试不发起任何网络请求。它们向脚本输入典型 ARM 响应、Chat Completions 载荷、SSE 流式片段和被篡改的证据文档，验证正常路径与 fail-closed 拒绝路径均符合契约。

| 测试类 | 文件 | 测试数 | 断言内容 |
|---|---|---:|---|
| `AzureTranslatorBackTranslationTests` | [`tests/test_azure_translator_backtranslate.py`](../tests/test_azure_translator_backtranslate.py) | 7 | 中文正文提取跳过代码块；分批受条数与字符数上限约束；数字漂移检查能捕获漏数与多数并归一化阶段词；LF/CRLF 哈希一致；已入库的 `evidence/translator-back-translation.json` 校验通过；即使 2026-09-04 基线快照哈希匹配，当前 README 出现数字漂移也会 fail closed |
| `EvidenceBuilderTests` | [`tests/test_build_evidence.py`](../tests/test_build_evidence.py) | 20 | 已入库原始观测构成有效 5 阶段差分；生成的调用记录保留必需字段与阶段行；LF/CRLF 哈希一致；篡改 HTTP 状态、派生指纹泄露进原始观测、派生时间早于探测、非网络策略 403、私网阶段用公网 DNS、重复或乱序场景、错误运行或模型标识、虚假清理声明及探针源码哈希漂移均抛出 `ValueError` |
| `LoadTestEndpointTests` | [`tests/test_load_test_endpoint.py`](../tests/test_load_test_endpoint.py) | 8 | SSE 解析以首个正文或 `reasoning` 增量计算 TTFT，优先使用 `usage.completion_tokens` 并在缺失时回退事件计数；跨 chunk 分片正确重组；并发档位汇总正确计算 p50/p95 与单请求/聚合 tok/s；请求数随并发扩展；短行标记序列化可往返还原并检出截断日志；ACI 压测命令嵌入准确脚本 SHA-256 与并发参数 |
| `ProbeEndpointTests` | [`tests/test_probe_endpoint.py`](../tests/test_probe_endpoint.py) | 14 | 私有、公网与混合 IP 分类；错误与成功摘要剥离生成文本及内部字段；非 Azure 域名、userinfo、非 443 端口和查询参数在认证前拒绝；非网络策略 403 与非 `chat.completion` 的 200 判失败；Entra JWT 身份哈希不泄露租户与主体原值；API key 优先于 Entra 且不调用 `az`；CLI `--output` 写出脱敏 JSON |
| `PublicNetworkAccessTests` | [`tests/test_set_public_network_access.py`](../tests/test_set_public_network_access.py) | 17 | 选择最新稳定版 `accounts` API；只计入 `Approved` 且 `Succeeded` 的 `account` 组 Private Endpoint；缺少 PE、未确认独立账号、资源非 Succeeded 以及 7 种无效或过期私网探针变异均执行零次 `PATCH`；关闭时保存 `priorState` 与 ETag，恢复时发送 `If-Match`；轮询异步操作并拒绝跨域名 URL 与重定向；伪造、未完成（`prepared`）或并发/ABA 改变 ETag 的恢复均 fail closed |
| `SubmitPrivateAciProbeTests` | [`tests/test_submit_private_aci_probe.py`](../tests/test_submit_private_aci_probe.py) | 7 | 容器组载荷请求私有 IP 且仅通过 `secureValue` 注入凭据；脱敏提交输出剥离凭据与命令；跨订阅子网拒绝；启动引导在容器内执行原始探针字节并现场计算 SHA-256；拒绝更新已有容器组；创建请求携带 `If-None-Match: *` |
| `RepositoryValidatorTests` | [`tests/test_validate_repo.py`](../tests/test_validate_repo.py) | 21 | 生成的 `RUN-001`..`RUN-015` 规则文档结构有效；缺失、重复、未知、错误 N/A、伪造 PASS、重复检查、绝对路径、父目录逃逸、缺失证据与符号链接逃逸变异均 fail closed；README 复现阶段、中英文读者动线、金标准锁（`Meeting-Agent@f1c72653`）、README 变异、图片哈希/尺寸/来源检查及公开内容密钥/邮箱扫描均符合预期 |

## 离线测试未覆盖的范围

- **真实 Azure 控制面与数据面行为：**要证明您自己的 Foundry 资源在关闭公网后返回 `403` 且私网返回 `200`，仍需按 [`docs/reproduction_CN.md`](reproduction_CN.md) 在独立的非生产 Foundry 资源上实测。
- **实测后新增的 ETag `If-Match` 保护与容器内源码哈希：**在 `2026-08-31` 实测（`762b6978`）之后加入，目前只有单元测试覆盖（`LIVE_STATUS=NOT_RUN`）。
- **API key（`api-key` 请求头）线上路径：**已在 `ProbeEndpointTests` 中完成单元测试；`2026-08-31` 与 `2026-09-04` 实测因为测试资源启用了 `disableLocalAuth=true`，所以只实测了 Microsoft Entra 令牌路径。
- **无 Azure CLI 环境下的本地 Bicep 编译：**CI 在 Ubuntu Python 3.13 环境中通过 `az bicep build` 验证 `infra/main.bicep`，仅执行上述 Python 离线测试不会编译 Bicep 模板。
