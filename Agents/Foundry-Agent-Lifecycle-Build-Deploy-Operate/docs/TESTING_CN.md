# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录中各项检查分别证明什么、如何运行、离线测试集断言了哪些内容，以及哪些内容不在离线测试覆盖范围内。

## 各项检查

| 检查项 | 命令 | 依赖条件 | 证明什么 | 不证明什么 |
|---|---|---|---|---|
| 根目录离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.11+ 标准库 | 目录与文档结构、4 个章节全部 55 个 `.py` 文件语法（`ast.parse`）、ModelOps API 形态校验逻辑、Toolbox 契约与图片阈值换算公式、LRA 证据清单 SHA-256 与场景/规则/trace 一致性，以及根 README 数字溯源一致性 | Azure Foundry 线上接口行为、模型回答质量，或未拉取的 Git LFS 实体 JSON 内容 |
| ModelOps API 形态检查 | `python Foundry-Agent-ModelOps-Governance/scripts/validate_api_surface.py --check` | Python 3.9+ 且已通过 `git lfs pull` 拉取 `data/api-surfaces.json` | 文档记录的 4 个 API 形态具有独立操作、覆盖至少 3 个 SDK 家族，且结论为 `unified_context_specialized_operations` | ARM 或 Foundry 线上服务可用性 |
| Toolbox Demo 静态检查 | `python Foundry-Hosted-Agent-Toolbox-Demo/scripts/repo_check.py` | Python 3.11+ | 章节声明的全部 51 个必需文件齐全、Python 文件可编译、manifest 与 `.env.example` 关键字段齐全、无明显凭据模式 | Toolbox MCP 实时调用或 Hosted Agent 线上执行 |
| 长运行恢复章节测试集 | `python -m unittest discover -s Foundry-Long-Running-Agent-Resilience/tests -v` | Python 3.13 及 `Foundry-Long-Running-Agent-Resilience/demo-portal/requirements.txt`（`fastapi`） | 章节内回放校验器、门户编排 mock、规则结果重算（`RUN-001`–`RUN-015`）及观测校验器 fail-closed 检查 | Foundry 线上容器替换或生产 SLA |
| 各章节实测复现 | 见[操作步骤](../README-CN.md#操作步骤)及各章节 README | Azure 订阅、Foundry 项目、`az login` / `azd`、Translator S1 或相应 API 密钥 | 在用户自有 Azure 订阅中的真实端到端行为 | 重复试验可靠性或生产级 SLA |

2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：Toolbox Demo 静态检查跑 3 次，分别用了 0.30 到 0.32 秒。

## 根目录离线测试

```powershell
python -m unittest discover -s tests -v
```

[`tests/test_offline.py`](../tests/test_offline.py) 中的 21 项测试只使用 Python 标准库，不发起任何网络、Azure 或模型调用。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：上面的命令跑 3 次，从启动到退出用了 0.55 到 1.27 秒，unittest 报告 0.17 到 0.19 秒。

| 测试类 | 用例数 | 断言内容 |
|---|---|---|
| `ProjectStructureTests` | 5 | 根目录保留精确文件名 `README.md` 与 `README-CN.md`；4 个章节目录及各自双语 README 存在；`docs/EXPLANATION*.md` 与 `docs/TESTING*.md` 存在且链回双语孪生页和根 README；根 `images/` 下全部 14 张 BRK241 图片为有效 PNG；根 README 引用的本地图片均存在 |
| `PythonSyntaxTests` | 2 | 4 个章节目录内全部 55 个 `.py` 文件均通过 `ast.parse` 语法检查；`tests/test_offline.py` 仅导入 Python 标准库模块 |
| `ModelOpsGovernanceTests` | 3 | `Foundry-Agent-ModelOps-Governance/scripts/validate_api_surface.py` 中的 `validate_matrix()` 接受合法的 4-surface 矩阵，拒绝重复操作或错误结论；章节 README 锚定全部 4 个 API 形态与 `2026-06-07` 验证日期 |
| `ToolboxAndImageLimitTests` | 4 | `Foundry-Hosted-Agent-Toolbox-Demo/scripts/repo_check.py` 声明的全部 51 个文件及关键 manifest 字段齐全；章节 README 包含 `2026-05-09` 实测延迟与探针数据；base64 的 4/3 膨胀加约 220 B JSON 开销得出约 48 KB 原图上限且 `max_body_kb=60` 位于安全阈值内；Image Size Limit README 包含 `65,661 B` / `65,725 B` 阈值、`2/9` 对比 `9/9` 及 `8/8` `file_id` 矩阵 |
| `LongRunningResilienceEvidenceTests` | 4 | `evidence/scenario-matrix.json` 含 13 条记录（11 条 `PASS`、2 条 `NOT_VERIFIED`），8 个进程/实例丢失恢复场景全部 `PASS`；`evidence/manifest.json` 所列全部 41 个文件存在且字节数与 SHA-256 完全一致；已提交的本地/线上/steering/approval trace 与报告时长一致（`1.415 s`、`25.936 s`、`89.199 s`、`49.555 s`、`73.868 s`、`75.249 s`、`52.411 s`）；`evidence/rule-results.json` 全部 15 条规则 `RUN-001`–`RUN-015` 均为 `PASS` |
| `ReadmeEvidenceParityTests` | 3 | 根 `README.md` 与 `README-CN.md` 的全部关键数字与各自源文档及证据文件逐字一致；`docs/EXPLANATION.md` 与 `docs/EXPLANATION_CN.md` 完整保留全部 14 张 `../images/*.png` 图片引用与 BRK241 数字；4 份顶层文档声明的离线测试数量（`21`）与实际发现的测试用例数一致 |

## 离线测试未覆盖的范围

- **Azure 线上调用。** 全部 21 项测试均不调用 Microsoft Foundry、Azure OpenAI、Azure Translator S1、Bing grounding 或 `azd`。
- **Git LFS 指针文件。** 7 个章节数据/媒体文件（`Foundry-Agent-ModelOps-Governance/data/api-surfaces.json`、`Foundry-Agent-Service-Image-Size-Limit/data/test-results.json`、`Foundry-Agent-Service-Image-Size-Limit/data/agent-service-threshold.json`、`Foundry-Hosted-Agent-Toolbox-Demo/app/aoai-openapi-spec.json`、`Foundry-Hosted-Agent-Toolbox-Demo/examples/requests/*.json` 以及 `Foundry-Long-Running-Agent-Resilience/media/lra-interruption-demo-2x.mp4`）由 Git LFS 管理；直接运行依赖这些文件的章节脚本前，需先执行 `git lfs pull`。
- **未验证的预览边界。** `Foundry-Long-Running-Agent-Resilience` 中的 Windows 优雅关机交接与先 steer 后崩溃顺序仍为 `NOT_VERIFIED`；BRK241 客户案例数字（`80,000`、`33%`、`12x`、`100+`）和现场 Agent Optimizer 分数（`0.574` 到 `0.639`）为演讲披露数据，并非本目录独立复现的基准测试。
