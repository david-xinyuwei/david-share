# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录每项检查证明了什么、如何运行离线测试、每个测试类断言什么，以及哪些内容没有在离线测试中覆盖。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.11+ 标准库 | 目录与文档结构、Shell 脚本契约及内嵌 Python 语法（`ast.parse`）、精确配额匹配与私有 IP 判断逻辑、章节 RBAC/Policy JSON 合法性，以及 README 与源文件之间的证据数字一致 | Azure 是否接受 Bicep 模板、RBAC 角色分配或 Assistants API 调用 |
| BYO VNET 部署 | `./scripts/deploy.sh --region <region> --name <name> --resource-group <rg> --template-dir <dir>` | Azure CLI、`az login`、已注册的 Resource Provider、已克隆的 `foundry-samples` 模板 15、足够的模型配额 | 部署前精确配额检查（`OpenAI.<sku>.<model>`）、资源组创建，以及 VNet、Foundry 账户、CapabilityHost、4 个 Private Endpoint 和 6 个 Private DNS Zone 的 Bicep 部署 | 从 VNet 内部调用 Agent API 是否通畅 |
| VNet 内部验证 | `./scripts/verify.sh --resource-group <rg> --vnet-name <vnet> --account-name <account>` | 已部署的 BYO VNET 环境、Azure CLI 以及有效的 OpenAI Contributor 角色分配（见下文已知脚本问题） | 在 `pe-subnet` 创建跳板机、私有 DNS 解析（`192.168.x.x`）、Managed Identity 获取令牌，以及通过 Private Link 创建和删除 Agent | 高并发下的控制平面限流表现或生产 SLA |
| 清理与 purge | `./scripts/cleanup.sh --resource-group <rg> --account-name <account> --region <region>` | 现有资源组和 Azure CLI | 删除资源组并 purge 软删除的 Cognitive Services 账户，释放被锁定的子网 | 异步资源组删除已立即完成 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

[`tests/test_offline.py`](../tests/test_offline.py) 中的 17 项测试只使用 Python 标准库，不发起网络、Azure 或模型调用。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：`python -m unittest discover -s tests` 跑 3 次，从启动到退出用了 0.41 到 0.58 秒，unittest 报告 0.03 到 0.19 秒。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ProjectStructureTests` | 4 | 根目录保留精确文件名 `README.md` 和 `README-CN.md`；`AI-Agent-Private-Endpoint/` 包含 `readme.md`、`README-CN.md` 以及全部 23 张有效 PNG 截图；`docs/GUIDE*.md` 和 `docs/TESTING*.md` 存在且链回对应双语页与根目录 README；根目录 README 嵌入的每张本地图片都存在且为有效 PNG |
| `ScriptContractTests` | 6 | `scripts/deploy.sh`、`scripts/verify.sh`、`scripts/cleanup.sh` 均存在且非空、首行为 `#!/bin/bash`、启用 `set -e`、Shell 控制块（`if`/`fi`、`case`/`esac`、`do`/`done`）成对平衡；`deploy.sh` 和 `verify.sh` 内嵌的 Python 代码块通过 `ast.parse`；必需参数、默认值、8 个 Resource Provider、错误提示和 purge 命令保持完整；`tests/test_offline.py` 仅导入 Python 标准库模块 |
| `LogicAndChapterConfigTests` | 3 | 精确配额匹配 `OpenAI.<sku>.<model>` 在检查 `gpt-4o` 时不会误匹配 `gpt-4o-mini` 和 `gpt-4o-finetune`；私有 IP 前缀判定将 `192.168.1.8`、`192.168.1.9`、`172.16.0.4`、`10.1.0.5` 判为 `PRIVATE`，将公网 IP 判为 `PUBLIC`；`AI-Agent-Private-Endpoint/readme.md` 中的 `role.json`（6 条 `Actions`、14 条 `NotActions`、3 条 `DataActions`）、Azure Policy `policyRule`（`effect: deny`）和 `allowedModels` 都是合法 JSON |
| `EvidenceParityTests` | 4 | `docs/GUIDE.md` 和 `docs/GUIDE_CN.md` 保留全部 4 次演练输出、子网类别、速率限制数字与模板说明；根目录 `README.md` 和 `README-CN.md` 中的每个关键数字都能在源文件逐字找到；文档中声明的测试数（`17`）与四份顶层文档及实际发现的测试数一致；`AI-Agent-Private-Endpoint/` 双语 README 保留原有网络加固参数 |

## 保留未改动的已有脚本与章节问题

为避免破坏外部引用，已有脚本与并入的子章节目录保持原样：

- **`scripts/verify.sh` 第 77 行**：`--role "<resource-id>"` 是历史脱敏占位符，实际应为 `Cognitive Services OpenAI Contributor`（或其角色定义 ID）。线上运行 `verify.sh` 前，请在本地替换 `<resource-id>` 或在 Foundry 账户作用域手动分配 `Cognitive Services OpenAI Contributor`。
- **`scripts/deploy.sh` 第 150–151 行**：部署完成后的提示信息漏掉了 `./verify.sh` 必需的 `--account-name`，并引用了本目录不存在的 `./test_agent.sh`。实际执行请以[操作步骤](../README-CN.md#操作步骤)中的 `./scripts/verify.sh` 命令为准。
- **`AI-Agent-Private-Endpoint/readme.md`**：保持原文件未改动；其中 Azure Policy 示例检查的是 `Microsoft.CognitiveServices/accounts/deployments/model.name`，但参数示例写为带逗号的 `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]`。在生产环境分配策略前，请对照当前 Azure Policy 实际字段格式核对。

## 离线测试未覆盖的范围

- **Azure 线上执行。** 17 项测试均不调用 Azure Resource Manager，不部署 Bicep 模板，不创建 VM，也不调用 Foundry Assistants API。
- **后续区域与预览状态变化。** A 类区域白名单（`2026-06-03` 时的 `18` 个区域）、工具支持表（`2026-05-26` / `2026-06-05`）、Managed VNET 预览报错与限流观测均对应首次提交日期（`2026-06-15`）时的记录。
- **Windows 上的实时 Bash 执行。** 脚本检查校验了 shebang、控制块配对、契约字符串与内嵌 Python 抽象语法树，未启动真实 `bash` 进程。
