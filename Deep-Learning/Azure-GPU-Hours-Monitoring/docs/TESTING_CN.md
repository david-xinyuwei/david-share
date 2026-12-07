# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明仓库里每项离线校验和单元测试类验证了什么、如何在不连 Azure 的情况下本地跑完全部 CI 检查、实网检查覆盖什么，以及哪些范围尚未测试。

## 八项 CI 检查

工作流 [`.github/workflows/azure-gpu-hours-monitoring-ci.yml`](../../../.github/workflows/azure-gpu-hours-monitoring-ci.yml) 在 Ubuntu 和 Windows 上使用 Python 3.10 与 3.12 运行以下 8 条命令（`CHECK_MONOREPO_LINKS=1`、`PYTHONDONTWRITEBYTECODE=1`）：

| 检查项 | 命令 | 证明了什么 | 证明不了什么 |
|---|---|---|---|
| Python 语法编译 | `python -m compileall -q vm examples tools tests` | `vm/`、`examples/`、`tools/`、`tests/` 下所有 Python 文件均可正常编译 | Azure 线上运行行为 |
| 离线单元测试 | `python -m unittest discover -s tests -v` | 覆盖采集器、KQL 视图、客户端、Shell 脚本、报表模板、实测证据、SOP-68 规则目录与公开内容护栏的全部 126 个测试通过 | Azure 实网 API 返回或多卡遥测 |
| 证据校验 | `python tools/build_evidence.py --check` | 提交的 `evidence/measurements.json` 与原始数据 Python 重算、KQL 一致性及 `configure-2` 回执一致 | 未实测硬件或大规模集群 |
| 规则目录校验 | `python tools/build_rule_results.py --check` | `evidence/rule-results.json` 与适用 SOP-68 运行规则的最新评估一致，且所有证据路径留在仓库内并存在 | 实测记录之外的长期稳定性 |
| README 渲染校验 | `python tools/build_readme.py --check` | `README.md`、`README_CN.md`、`VALIDATION.md`、`VALIDATION_CN.md` 中的全部生成块与证据和脚本一致 | 生成块之外正文表述的准确性 |
| 报表模板校验 | `python tools/build_workbook.py --check` | `azure/workbook.json` 与 `kql/`、`azure/workbook/` 重新构建的结果一致 | 其他区域门户中的渲染效果 |
| 配图台账校验 | `python tools/draw_diagrams.py --check` | `images/` 下每张图与其在 `images/SOURCES.json` 中的 SHA-256 一致 | 所有屏幕尺寸下的可读性 |
| 公开内容审计 | `python tools/check_repo.py` | 相对链接、页内锚点、章节顺序、表格列数限制、顶层目录登记、双语生成数字与隐私脱敏护栏全部通过 | 翻译的语义地道程度 |

## 离线测试

安装参考客户端依赖（需要 Python 3.10 及以上），无需登录 Azure 或联网即可运行全套测试：

```bash
pip install -r examples/requirements.txt
python -m unittest discover -s tests -v
```

全部 126 个测试都在本地运行，输入来自已提交的脱敏样本、真实 `dcgmi dmon` 输出与替身 `az`/`curl` 脚本：

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `test_auth.AuthScriptTests` | 8 | `create-query-identity.sh` 创建应用注册、服务主体、仅工作区范围的 `Log Analytics Reader` 角色和 600 权限凭据文件且不打印密钥；重跑复用已有凭据；`-r` 追加轮换密钥；同名冲突在改动前停止；`query-gpu-hours.sh` 换令牌查询并返回 JSON，HTTP 401 退 4、HTTP 403 退 5、缺配置项退 1 |
| `test_auth.PythonCredentialTests` | 2 | `examples/gpu_hours_client.py` 能从 `gpu-hours.query.env` 构造 `ClientSecretCredential`，并拒绝缺失字段的凭据文件 |
| `test_collector.ParseTests` | 4 | `vm/gpu_collector.py` 跳过 `dcgmi dmon` 表头、解析 `N/A` 采样、解析全部 9 个字段并忽略无关行；按 10,000 ms 间隔采集 9 个指定字段 ID |
| `test_collector.AggregateTests` | 5 | 分钟均值跳过缺失样本、空分钟输出空值、仅从 `/proc/<pid>/environ` 读取 `AZUREML_RUN_ID`、`nvidia-smi` 查询失败不误报空闲、GPU 列表获取失败时报错 |
| `test_collector.ContractTests` | 2 | 采集器输出 JSON 的字段和类型与 `azure/dcr-rule.json` 流声明及 `scripts/setup-workspace.sh` 建表列完全一致；规则读取 `/var/log/gpumon/*.json` 并输出 `Custom-GpuMetrics_CL` |
| `test_configure.ConfigureTests` | 16 | 用替身 `az` 端到端验证 `scripts/configure.sh`、`scripts/offboard-vm.sh` 与 `scripts/remove-workspace.sh`：预检零变更；完整流程支持 Flexible 规模集、并行接入、扩展只装一次、CRLF 配置文件和只读授权；未就绪 VM 默认中止（`SKIP_NOT_READY_VMS=1` 时跳过）；拒绝 Uniform 规模集；缺数据、错资源组或部分查询报错均退 3；保留他用 DCE；删除默认演练且不删资源组 |
| `test_evidence.SemanticsTests` | 5 | UTC 分钟分桶与 KQL 一致；分配、占用、有效计算与空闲卡时符合口径；共用分钟按 1/N 拆分给 Linux 属主；多卡数量乘入分配卡时；分钟状态准确区分 idle、held、partial 与 full |
| `test_evidence.JobSemanticsTests` | 3 | 共用 GPU 分钟按 `RunId` 拆分并解析首个提交人与最新状态；KQL 与 Python 数值偏差、字段偏差或 `NaN` 均 fail-closed |
| `test_evidence.SetupRunTests` | 19 | 验证 `configure-2` 控制台输出、回执耗时、源码 SHA-256、行数、重跑复用、安全下线和覆盖率视图；篡改任一项都会报 `SETUP_EVIDENCE` |
| `test_evidence.FailClosedTests` | 6 | `tools/build_evidence.py --check` 通过；篡改数据行触发 `HASH_MISMATCH`；心跳契约偏差、KQL 偏差和 `NaN` 均被拦截；公开 JSONL 行不含时间戳、资源 ID 或 GPU UUID |
| `test_public_content.ReadmeTests` | 14 | README 和 VALIDATION 生成块保持最新；`check_repo.py` 通过；章节顺序、客户命令、配置项、退出码、变量规范、实测记录、VALIDATION 结构、配图清单、官方 Azure 图标 SHA-256 台账和已下线文件清理全部通过 |
| `test_public_content.GuardTests` | 6 | 拒绝私密名称、GUID、账号、IP、日历日期、折叠块、旧文件名、SHA-256 哈希私密词、双语生成块数字不一致、错误标题顺序和超过 4 列的普通宽表 |
| `test_rules.RuleResultTests` | 10 | `tools/build_rule_results.py --check` 通过且无 `FAIL` 规则；变异测试拒绝缺失/重复/未知规则、伪造 `PASS`、无理由 `N/A`、绝对或越界证据路径及缺失证据文件 |
| `test_scripts.ScriptTests` | 5 | 全部 Shell 脚本为 LF 换行、开启严格模式（`set -euo pipefail`）并通过 bash 语法检查；`dcr-rule.json` 保留唯一工作区占位符；AML 诊断设置使用资源专用表；脚本引用的仓库文件均存在 |
| `test_scripts.StorageTests` | 2 | 所有 `.json` 文件均为真实 JSON 而非 Git LFS 指针，且未被 LFS 过滤 |
| `test_views.ViewTests` | 7 | `kql/` 下 8 个视图齐全、共享 `let` 默认值一致、`summary` 汇总 `per_vm`、不写死时间窗口、按 `RunId` 关联 `AzureActivity` 和 `AmlRunStatusChangedEvent`、按 `1.0 / RunCount` 拆分共用分钟，并将缺失遥测记为 `UnknownGpuHours` 而非空闲 |
| `test_views.ClientTests` | 4 | `examples/gpu_hours_client.py` 精确替换单条 `let` 定义、拒绝缺失默认值或未知视图、以 `timespan` 传入 `(start, end)` 并在 `PartialError` 时抛错 |
| `test_workbook.WorkbookTests` | 8 | `azure/workbook.json` 为最新构建、嵌入全部面板、将每个 KQL 视图绑定到报表参数、绑定失效时报错、展示覆盖率磁贴、按作业跟踪状态控制作业视图显示并从 `azure/workbook/` 加载运维面板 |

## 实网检查

以下检查需要 Azure 订阅，完整输入、结果和边界见 [VALIDATION_CN.md](../VALIDATION_CN.md)：

- `./scripts/configure.sh -c gpu-hours.env -p`：对目标 VM 做只读预检。
- `./scripts/configure.sh -c gpu-hours.env -v`：只读验证每台 VM 是否已向 `GpuMetrics_CL` 上报数据。
- `./scripts/query-gpu-hours.sh -c gpu-hours.query.env -q kql/summary.kql -t P1D` 与 `python examples/gpu_hours_client.py`：用 Entra ID 应用注册或 `DefaultAzureCredential` 验证实时查询。
- `./tests/load/run-load.sh -g "$VM_RG" -n "$VM_NAME" -u <user>`：在装有 PyTorch 的 GPU VM 上运行合成负载（测完用 `-x` 删除测试账号）。

## 尚未测试的范围

- 超过 1 张卡的 GPU VM（如 8 卡节点），以及在真实 Azure 上执行多台 VM 或 Flexible 规模集批量接入（规模集枚举和并行接入仅在 `tests/test_configure.py` 中用替身 `az` 测过）。
- NVIDIA MIG 实例、DCGM 4.x、Azure Private Link 与主权云。
- `per_submitter` 中超过一个 Entra 提交人账号的场景。
- 以 Azure Cloud Shell 作为操作终端（实测在 Windows Git Bash 下用 Azure CLI 2.88.0 完成）。
- Azure 内部托管身份的实时查询、证书凭据与联合工作负载凭据（`auth-1` 仅实测了应用注册客户端密钥登录）。
- 已装有 Azure Monitor Agent 的 VM 开机到首条 `Heartbeat` 的延迟。
