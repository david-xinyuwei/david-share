# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) / [English README](../README.md)

本页说明本仓库每一项离线检查证明了什么、根目录单元测试与完整仓库门禁的关系、门禁下运行的各组件测试套件，以及哪些内容不在离线测试范围内。

## 离线检查项

| 检查项 | 命令 | 依赖条件 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 根目录离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python（标准库） | 公开边界脱敏规则对私有标识、已部署主机名、真实端点和密码表严格失败关闭；根目录 README 结构、双语一致性与本地链接通过；`RUN-001` 至 `RUN-015` 规则状态严格由检查项推导 | 实时 Azure OpenAI 行为或组件报告是否最新 |
| 完整仓库门禁 | `python scripts/validate_repo.py` | Python 3.10+、`requirements.txt`（`openai==3.10.0`、`azure-identity==1.25.3`）、已拉取 Git LFS 对象 | 目录布局、公开边界、阅读与双语契约、本地链接、脱敏契约、全部 `.py` 文件 AST 语法、60,808 个去标识数值叶节点一致、全部 289 项单元测试（根目录 18 项 + 5 个组件目录 271 项）、全文哈希校验器、报告生成器 `--check` 模式以及 `evidence/rule-results.json` 一致性 | 你的订阅内的在线模型时延、配额或可用性 |
| 工作树洁净检查（CI） | `git diff --exit-code -- Agents/Model-And-Router-Benchmark` | 运行 `validate_repo.py` 后的 Git 工作树 | 门禁以只读方式运行，不会产生已跟踪文件的生成物漂移 | 仓库已跟踪文件之外的任何状态 |

## 根目录离线测试

```bash
python -m unittest discover -s tests -v
```

`tests/test_repository_gate.py` 中的 18 项测试不发起任何网络或 Azure 调用。每项负向测试都会在临时目录里破坏一条不变量，并断言 `scripts/validate_repo.py` 抛出 `GateError`。

| 测试类 | 数量 | 断言内容 |
|---|---:|---|
| `PublicBoundaryGate` | 8 | 干净文本与 `YOUR-ENDPOINT` 占位符通过；正文或路径中的私有标识、公开密码表、已部署主机名与真实端点主机均失败关闭；已跟踪的项目目录树通过检查 |
| `ReaderAndBilingualContract` | 7 | 当前 `README.md` 与 `README-CN.md` 通过；删除徽章、打乱 H2 顺序、删去 `max_retries=0`、引入数字或链接目标漂移、或加入失效本地链接均失败关闭 |
| `RuleResultSemantics` | 3 | 适用规则的状态由检查项推导；没有检查项的规则不能通过；不适用规则必须标为 `N/A` 且附非空理由 |

## `scripts/validate_repo.py` 运行的组件测试套件

除根目录 18 项测试外，`python scripts/validate_repo.py` 还会运行 5 个组件目录下的 271 项离线单元测试，以及确定性证据校验器与报告生成器：

| 组件目录 | 测试文件数 | 测试数 | `validate_repo.py` 追加执行的门禁命令 |
|---|---:|---:|---|
| [`scenario-model-benchmark/`](../scenario-model-benchmark/README-CN.md) | 3 | 19 | `scripts/verify_fulltext.py`（748 个单元的哈希与撤回单元校验） |
| [`model-router-validation/`](../model-router-validation/README-CN.md) | 4 | 39 | `scripts/build_router_readme.py --check`、`scripts/validate_router_readme.py`、`scripts/verify_router_fulltext.py` |
| [`throughput-recalibration/`](../throughput-recalibration/README-CN.md) | 3 | 21 | `scripts/build_followup_report.py --check` |
| [`production-readiness/`](../production-readiness/README-CN.md) | 2 | 21 | `scripts/build_readiness_report.py --check` |
| [`live-benchmark-console/`](../live-benchmark-console/README-CN.md) | 4 | 171 | `scripts/build_replay_pack.py --check` |

门禁还会执行 `python scripts/build_deid_manifest.py --check`，将 17 个脱敏证据文件中的 60,808 个数值叶节点与 `evidence/baseline-blobs.json` 固定的基线提交逐一比对，要求 0 处不匹配。

## 离线测试未覆盖的范围

- **实时 Azure OpenAI 推理**：所有离线检查均不向 Azure OpenAI 发起请求，也不创建任何云资源。在线实测需要你自己的 Azure 订阅、部署与 Entra ID 权限，具体命令见各研究目录 README。
- **未来服务端时延或路由概率**：离线检查只证明已发布表格、CSV 与哈希与 2026-09-09 至 2026-10-03 留存记录一致，不保证未来的模型时延、退役日期或路由选择。
- **托管部署与 API Management 网关**：本仓库不发布托管控制台实例、Endpoint 或凭据，参考 APIM 策略 XML 也未在 CI 中部署或执行。
