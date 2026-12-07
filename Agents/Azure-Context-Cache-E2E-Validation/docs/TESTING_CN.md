# 测试说明

[English](TESTING.md) · 返回 [README（中文）](../README-CN.md) · [English README](../README.md)

本页说明本仓库每一项检查证明了什么、每个测试类断言什么，以及离线测试覆盖不到的范围。

## 五项 CI 检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 字节码编译检查 | `python -m compileall -q scripts tests` | 只要 Python | 所有脚本和测试文件语法有效、可编译 | 对 Azure 的实际运行行为 |
| 离线单元测试 | `python -m unittest discover -s tests -v` | 只要 Python（其中 12 项 PowerShell 行为测试还需要 Windows 上的 64 位 CPython 3.11 AMD64 与 `pwsh`） | 解析器算术与 fail-closed 规则、ARM 绑定契约、上游 Git blob 源码锁校验、双前缀隔离与门禁检查、公共边界扫描、运行脚本契约，以及（在 Windows CPython 3.11 AMD64 上）使用模拟 `az` 的 `-WhatIf` 前置检查行为 | 你的 Azure 订阅是否接受部署，或服务端是否跨天保留前缀 |
| 静态真实性门禁 | `python scripts/demo_code_validator.py` | 只要 Python | `run_official_e2e.ps1`、`verify_upstream.py`、`parse_demo_output.py` 走真实官方路径，不含 mock、`az login`、API key 回退或 `Start-Sleep` | 在线 API 行为 |
| 公共内容边界扫描 | `python scripts/audit_public_content.py --extra ../../Agents/README.md --extra ../../.gitattributes` | 只要 Python | 公共目录树中不存在凭据、Azure UUID、资源 ID、工作邮箱、本地用户路径、符号链接、重解析点或不支持的文件格式 | 被扫描文件之外的脱敏完整性 |
| 仓库完整性门禁 | `python scripts/validate_repo.py` | 只要 Python | 必需文件齐全、中英文 README 与方法文档结构一致、本地链接有效、SVG 契约满足、`UPSTREAM_LOCK.json` 与 `requirements-live-win-py311.lock` 保持锁定、证据文件 SHA-256 与算术复算一致、CI workflow 使用 commit 锁定与只读权限 | 全产品范围的 Context Cache 保留表现或生产 SLA |

在 CI（`.github/workflows/azure-context-cache-e2e-validation-ci.yml`）中，Windows + Python 3.11 任务还会额外运行 `python -m pip install --dry-run --require-hashes --only-binary=:all: -r requirements-live-win-py311.lock`、`python -m pip check`，以及 `scripts/run_official_e2e.ps1` 的 PowerShell 语法解析检查。

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 58 项测试不调用任何在线 Azure 服务。在非 Windows 64 位 CPython 3.11 AMD64 运行时中，`RunnerBehaviorTests` 的 12 项测试自动跳过，其余 46 项正常执行。

| 测试类 | 数量 | 断言内容 |
|---|---:|---|
| `PairedPrefixEvidenceTests`（`tests/test_paired_prefix_evidence.py`） | 5 | `evidence/paired-prefix-follow-up.json` 记录了等长隔离前缀、独立 `0 -> 2304` Warm 跃迁（`2513` input tokens）、超过 `24` 小时后的已完成 Verify（`26.012` 小时、`2512` input tokens、两组均为 `0`）及预先冻结的判定矩阵；`markdown_shape` 能检出表格漂移；manifest 哈希会把 CRLF 归一化为 LF |
| `PairedPrefixProbeTests`（`tests/test_paired_prefix_probe.py`） | 9 | `build_prefixes` 生成等长且在前 1,024 字节内即出现差异的前缀，并拒绝过短前缀（`< 4,000` 字节）和非法 `run-id`；`valid_endpoint` 要求 `https://*.openai.azure.com`；`validate_warm_rows` 要求两臂各自独立先未命中再命中；`read_rows` 按 `run_id` 过滤；`validate_arm_documents` 强制仅绑定组关联容器且端点一致；`require_private_output` 拒绝把输出写到公共目录树内 |
| `ParseDemoOutputTests`（`tests/test_parse_demo_output.py`） | 11 | `parse_rows` 和 `summarize` 从样例数据复算全命中（`5/5`）和默认门槛（`3/5`）场景，并拒绝零命中、零门槛、零延迟、HTTP/传输错误、Demo 非零退出、Python traceback、不可能的 cached token 数、不一致的命中百分比以及缺行 |
| `PublicBoundaryTests`（`tests/test_public_boundary.py`） | 6 | `audit_public_content.findings` 放行安全占位符，拒绝 Azure UUID、资源 ID、本地用户路径、工作邮箱、OpenAI/GitHub/JWT/Azure 存储密钥、非法 UTF-8、嵌套同名 `audit_public_content.py` 脚本以及符号链接或 Windows junction |
| `RunnerBehaviorTests`（`tests/test_runner_behavior.py`） | 12 | 在 Windows CPython 3.11 AMD64 上用模拟 `az` 可执行文件运行 `scripts/run_official_e2e.ps1 -WhatIf`：验证只读前置检查、profile 租约释放，以及拒绝零命中门槛、已存在资源组、未注册资源提供程序、未注册 `OpenAI.ContextCacheAllowed`、未记录区域、尾部句点、超时、并发租约占用与工作区 junction |
| `RunnerContractTests`（`tests/test_runner_contract.py`） | 5 | `scripts/run_official_e2e.ps1` 保持固定上游校验、独立解析与 ARM 校验、`SupportsShouldProcess`、有界超时、唯一运行目录且不含具体 UUID，并禁止 `az login`、`feature register`、`--api-key`、`AOAI_API_KEY` 和 `Start-Sleep` |
| `UpstreamLockTests`（`tests/test_upstream_lock.py`） | 5 | `UPSTREAM_LOCK.json` 锁定 commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a` 及全部 25 个 Git blob（含全部 20 个 `demo/diffs/*.diff` 文件）；`verify_upstream.py` 接受精确字节、拒绝哈希不匹配、落盘已验证字节，且忽略上游脏工作树文件 |
| `ArmSummaryTests`（`tests/test_validate_arm_summary.py`） | 5 | `validate_arm_summary.validate` 归一化完整的 `Succeeded` 绑定（`gpt-5.4` / `2026-03-05-contextcache`，7 天 TTL），并拒绝部署失败、输出字段缺失、`contextCacheContainerId` 不匹配以及 TTL 变化 |

## 离线测试不覆盖的范围

- **在线 Azure 控制面与配额。** 离线检查不登录 Azure，不验证你订阅中的 Private Preview 注册状态，也不部署 `Microsoft.Storage/contextCaches` 和 Azure OpenAI 资源。
- **在线数据面缓存保留。** 离线检查只复算已入库的 `2026-08-18` 至 `2026-08-24` 观测数据的算术、哈希与预设判定矩阵；不会发送在线 Responses API 请求，也不代表更新的服务版本、其他区域或模型。
- **Azure Monitor 容器指标上线状态。** `2026-08-23` 在 `centralus` 测得的 rollout 缺口（`BadRequest` / `ResourceTypeNotSupported`）来自实测，离线测试不会重新查询。
