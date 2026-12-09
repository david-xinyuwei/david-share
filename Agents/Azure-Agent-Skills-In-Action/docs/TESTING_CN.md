# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本仓库各项检查的验证范围、离线测试套件的断言内容，以及离线测试未覆盖的部分。

## 3 项检查

| 检查项 | 命令 | 前置条件 | 证明内容 | 未证明内容 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 全部 Python 文件语法可解析；JSON、CSV、`SKILL.md`、幻灯片预览图、架构图和 WAV/字幕文件符合预期结构；评估产物与根目录 README 满足脱敏边界；README 中引用的汇总数与单工具指标与原始评估文件一致 | 当前线上 Azure API 或最新版 `@azure/mcp@latest` 是否仍返回相同结果 |
| 63 工具实跑评估 | `node scripts/run_full_value_evaluation.js` | 已登录 Azure CLI（`az login`）、Node.js 18+（`npx`），并将脚本顶部 `YOUR-SUBSCRIPTION-ID` 替换为自己的订阅 ID | `@azure/mcp@latest` 在只读安全过滤下对你所在订阅全部顶层工具的真实响应 | 写操作或部署行为（破坏性命令已按安全策略拦截） |
| 重新生成架构图（可选） | `python images/generate_diagrams.py` | Python 3 + `Pillow` | PNG 架构图可由脚本正常生成 | 静态图中写死的早期统计数字是否与上游仓库最新计数一致 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 18 项测试不发网络请求、不启动 MCP Server、不依赖任何第三方 Python 包。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：上面的命令跑 3 次，从启动到退出用了 0.47 到 0.86 秒，unittest 报告 0.09 到 0.45 秒。

| 测试类 | 用例数 | 断言内容 |
|---|---|---|
| `TestPythonSyntax` | 3 | 项目内全部 Python 文件均通过 `ast.parse`；`skill-demos/mcp-builder/evaluation_mcp_server.py` 定义了 5 个带 `readOnlyHint: True` 注解的 `eval_*` 工具，且内置兜底汇总与 `full_value_evaluation.json` 一致；`skill-demos/sdk-python/07_pydantic_models.py` 定义了 `AgentBase`、`AgentCreate`、`AgentUpdate`、`AgentResponse` 并使用 `@field_validator` |
| `TestDataAndSkillArtifacts` | 6 | 全部 JSON 文件可合法解析（或为有效 Git LFS 指针）；`skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md` 包含必需的 YAML frontmatter（`name`、含 `USE FOR:` 与 `DO NOT USE FOR:` 的 `description`、`compatibility`）与核心章节；`skill-demos/foundry-source-deploy/agent-code/metadata.json` 声明 `kind=hosted`、`runtime=python_3_13`、`remote_build`；`evaluation-podcast.wav` 为 24 kHz 16-bit 单声道（约 126 秒）且字幕含 10 轮对话；14 张幻灯片预览图与 5 张 PNG 架构图存在且具备合法 PNG 文件头；`full_value_matrix.csv` 具备预期的 9 列与 63 个唯一工具 |
| `TestRedactionBoundary` | 3 | `evaluation/results/` 与 `evaluation/cli_baseline/` 保留脱敏占位符且不含未脱敏的订阅/租户/对象 GUID（仅豁免公开的 Azure 内置 RoleDefinition GUID `25fbc0a9-bd7c-42a3-aa1a-3b75d497ee68`）；根目录 `README.md` 与 `README-CN.md` 不含裸 GUID 或旧 8 位十六进制前缀；`scripts/*.js` 不含真实订阅 GUID |
| `TestEvidenceParity` | 6 | `full_value_evaluation.json`（`summary` 与 63 条 `records`）、`full_value_matrix.csv` 与 `full_value_summary.md` 三方完全一致（`45 EXECUTED`、`9 SCHEMA_VERIFIED`、`5 TOOL_ERROR`、`2 BLOCKED_UNSAFE`、`2 FAILED`）；运行时间戳对应 `2026-05-12` 且耗时 64 秒；12 个代表性工具的延迟与输出长度与 `README.md` 和 `README-CN.md` 精确匹配；技能交付件与引用计数一致（5.7/10 审计分、3 个 Issue、7 条 KQL、16 条经验、5 个 SDK 目录）；两份根目录 README 均包含基准数字与 `docs/` 链接；`run_full_value_evaluation.js` 保留破坏性词拦截清单与只读偏好清单 |

## 离线测试未覆盖的范围

- 针对真实 Azure 订阅运行最新版 Azure MCP Server（`@azure/mcp@latest`）的在线发现与执行（2026-05-12 的实测留证见 [docs/RESULTS_CN.md](RESULTS_CN.md) 与 `evaluation/results/`）。
- `.cs`、`.java`、`.rs`、`.ts` SDK 示例的编译执行，以及第三方 Python 包（`mcp`、`pydantic`、`fastapi`、`azure.*`、`python-pptx`、`Pillow`）的运行时导入。
- Foundry Source Code Deploy（`skill-demos/foundry-source-deploy/deploy.sh`）、Entra Agent ID Graph `/beta` 接口调用，以及 Azure OpenAI TTS/Realtime 音频合成。
