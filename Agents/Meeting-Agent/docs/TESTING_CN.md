# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页记录 `Agents/Meeting-Agent` 中每项自动化检查的执行命令、证明范围，以及离线测试未覆盖的边界。

## 检查项总览

| 检查项 | 命令 | 运行条件 | 证明内容 | 不证明的内容 |
|---|---|---|---|---|
| 静态发信安全审计 | `python scripts/audit_no_send.py` | 仅需 Python | `src/`、`scripts/`、`ui/src/`、`ui/server/` 中不存在 SMTP 客户端、Graph `sendMail`、Outlook `.Send`、发送路由或 UI Send 按钮激活代码 | 本机 Outlook 客户端策略或用户在 New Outlook 中的手动操作 |
| 公开内容脱敏审计 | `python scripts/audit_public_content.py` | 仅需 Python | 公开文本文件不含泄露的 API Key、token、私有路径、非示例邮箱、Azure 资源 ID 或私有项目词，且 `.gitignore` 已忽略 `password.txt` | 运行时客户自带会议内容的合规分类 |
| 证据一致性校验 | `python scripts/validate_evidence.py` | Python 与 `Pillow` | `evidence/outlook-draft-probe.json`、`evidence/aoai-live-validation.json`、`evidence/meeting-agent-demo-video.json`、`evidence/aoai-runtime-differential.json` 与磁盘上的图片/视频字节数、尺寸、SHA-256 及内部断言一致 | 当前机器能否连通实时 Azure Endpoint 或已安装 New Outlook |
| 已提交样例运行校验 | `python scripts/validate_sample_runs.py` | 已安装 `meeting-agent` 包 | 两份已提交的 `test-fixture` 样例（`product-planning`、`operations-review`）与源 JSONL 事件数、SHA-256、合法 `MeetingAnalysis` JSON 以及 `X-Unsent: 1` EML 头部和附件一致 | 实时 Azure OpenAI 模型质量或可用性 |
| 双语 README 校验 | `python scripts/validate_readmes.py` | Python 与 `Pillow` | `README.md` 与 `README-CN.md` 的行数、标题层级、代码块语言、表格列数、必需图片、演示视频链接、样例 SHA-256 表格、本地链接和必选声明一致 | 云端实时部署状态 |
| 交付前结构门禁 | `python scripts/pre_delivery_check.py` | Python 与 `PyYAML` | 锁定依赖版本、包元数据、客户启动脚本、演示媒体体积、`ui/package.json` 脚本、全英文代码注释以及 CI 工作流不变量 | 生产 SLA 或模型评测质量 |
| Python 单元与契约测试 | `pytest` | Python 3.11+、`requirements-dev.txt` 与 `pip install -e .` | 事件 schema、Session 排序与幂等、Azure v1 Responses 契约、确定性产物生成、EML 草稿交接、Hosted invocation API/流式阶段、CLI 文件锁与客户打包 | 实时云端 Responses API 调用或真实拉起 `olk.exe` |
| 代码规范与打包检查 | `ruff check src tests scripts main.py`、`pip-audit -r requirements.txt --progress-spinner off`、`python -m build --wheel`、`python -m pip check` | `requirements-dev.txt` 中的开发工具 | 代码风格与导入规范、依赖漏洞扫描、wheel 可构建性及环境依赖一致性 | 云端服务功能正确性 |
| 浏览器 UI 与 BFF 测试 | `cd ui && npm ci --no-audit --no-fund && npm test && npm run build && npm run test:e2e && npm audit --omit=dev --audit-level=high` | Node.js 22+、Playwright Chromium 与已安装的 Python 后端 | 输入转换、loopback BFF 路由、路径穿越拦截、TypeScript 与 Vite 生产构建、基于 fixture 测试桩的桌面/移动端浏览器 E2E 以及生产依赖审计 | 多用户云端托管或实时 Azure OpenAI 输出质量 |

## Python 自动化测试

先安装开发依赖和可编辑包，再在 `Agents/Meeting-Agent` 目录下运行测试：

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e .
pytest
```

全部 10 个测试模块均可离线运行，不依赖网络、Azure 凭据或 New Outlook。`tests/` 下的模拟 Responses 客户端和静态 `test-fixture` 分析数据以确定性方式覆盖整条本地流水线。

| 测试模块 | 用例数 | 断言内容 |
|---|---:|---|
| `tests/test_models.py` | 23 | 接收全部声明的 `MeetingEvent` 字段与 4 种事件类型；拒绝空 ID、负序号、无时区时间戳、未知字段、缺少载荷的视觉事件、`data:` 或多行 `image_uri` 以及空白 `MeetingAnalysis` 字段 |
| `tests/test_session.py` | 3 | 乱序事件确定性排序、忽略完全相同的重复事件、拒绝同 `event_id` 不同内容、排除 partial 转写，并写入 LF 换行符 |
| `tests/test_azure_analyzer.py` | 10 | 构造 `/openai/v1/` 基础地址、拒绝非 HTTPS 地址、强制要求 `AZURE_OPENAI_API_KEY`、向 `responses.parse` 传入 `MeetingAnalysis` 且设 `store=False` 与 `reasoning={"effort": "medium"}`、透传真实 `response.output_text.delta`、包装网络异常、单行化多行文本、强制要求 `transcript.final` 并限制字符上限 |
| `tests/test_artifacts.py` | 4 | 生成非空 `1280x720` 思维导图 PNG、`1280x720` 六卡片 SVG、Mermaid 源码与可编辑 6 页 PPTX（文本产物为 LF 换行）；验证原子写入失败时不覆盖旧文件；按显示宽度换行与截断中文；检查下排卡片连线路径 |
| `tests/test_draft.py` | 6 | 生成带 `X-Unsent: 1`、正文内嵌 PNG 和 2 个附件（`mind-map.png`、`meeting-summary.pptx`）的 MIME EML，支持零收件人或多收件人、拦截收件人换行头注入、清晰报错缺少 `olk.exe` 或非 Windows 主机，并写入 LF 格式 `evidence.json` |
| `tests/test_hosted_pipeline.py` | 3 | 生成带源 hash 前缀的唯一 `run_id` 目录，在 session 目录下写入完整产物与 `X-Unsent: 1` EML，仅在各产物落盘后才发出流式阶段事件（`accepted`、`analysis_started`、`model_delta`、`analysis_ready`、`mind_map_ready`、`presentation_ready`、`complete`） |
| `tests/test_hosted_api.py` | 6 | 校验 `/invocations` 与 `/invocations_stream` 返回 HTTP 200 NDJSON，拒绝非 Azure 分析器覆盖（HTTP 503），拒绝未知字段（HTTP 422），强制 5,000 事件上限，拒绝非整数 `PORT` |
| `tests/test_cli.py` | 5 | 两份不同输入生成不同 hash 的可追溯产物，透传多个 `--recipient` 参数，缺失输入文件时无 traceback 报错，通过 `.meeting-agent.lock` 拦截同目录并发 build，不暴露 `--analyzer` 参数 |
| `tests/test_cross_input.py` | 2 | 确认已提交的 `product-planning` 与 `operations-review` 样例在标题、摘要和思维导图上存在实质差异，并验证 `StaticFixtureAnalyzer` 原样返回传入分析对象 |
| `tests/test_customer_package.py` | 1 | 确认 `scripts/build_customer_package.py` 排除 `tests/` 目录，同时保留 Foundry Portal 文档和全部 7 张 Portal 证据截图 |

`pytest` 共收集 63 个 Python 测试用例。

## 静态审计与证据校验脚本

交付修改前，在 `Agents/Meeting-Agent` 目录下运行全部 6 个脚本：

```bash
python scripts/audit_no_send.py
python scripts/audit_public_content.py
python scripts/validate_evidence.py
python scripts/validate_sample_runs.py
python scripts/validate_readmes.py
python scripts/pre_delivery_check.py
```

每个脚本通过时退出码为 `0` 并打印 `PASS:` 摘要，出现偏差即以非零退出码终止。在 GitHub Actions（`.github/workflows/meeting-agent-ci.yml`）中，这 6 个脚本与 `ruff`、`pytest`、`pip-audit`、`python -m build --wheel`、`python -m pip check` 会在 Ubuntu 和 Windows 的 Python 3.11、3.12、3.13 矩阵上运行。

## 离线测试未覆盖的范围

- **实时 Azure OpenAI 调用**：针对真实 Azure OpenAI 资源（`disableLocalAuth=false`）的 Key 认证、GPT-5.4 实际生成质量以及配额与延迟表现。脱敏历史实测证据见 [evidence/aoai-live-validation.json](../evidence/aoai-live-validation.json) 和 [evidence/aoai-runtime-differential.json](../evidence/aoai-runtime-differential.json)。
- **实时 Foundry Managed Agent 部署**：Portal 或 `azd` 部署 `true-meeting-managed-agent`、Entra ID 与 `AgenticIdentityToken` 认证、Toolbox MCP Skill 解析及 Hand Sandbox 容量。脱敏实测证据见 [managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json](../managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json)。
- **真实 New Outlook 窗口拉起**：在 Windows 11 上启动 `olk.exe` 并查看可编辑撰写窗口。脱敏 Windows 探测证据见 [evidence/outlook-draft-probe.json](../evidence/outlook-draft-probe.json)。
- **音视频与屏幕采集**：麦克风 ASR 与桌面截屏由仓库外的外部适配器负责。
