# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明仓库中每一项验证门禁证明了什么、离线 `pytest` 各测试模块断言了哪些行为，以及 CI 明确不测试的范围。

## 四类检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 确定性预交付门禁 | `.\.venv\Scripts\python.exe scripts\pre_delivery_check.py` | Windows Python 3.11-3.13 与 `requirements-dev.txt`；无需 Azure 凭据或本机设备权限 | 源码编译（`app.py`、`src/`）、无秘密或私密标识、25 个工具含真实服务标记、已提交证据一致性、双语 README 对齐，以及全部 63 项离线 `pytest` 断言 | 实时 Azure 连通性、麦克风/摄像头硬件或本机桌面修改 |
| 离线会话干跑 | `.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive --dry-run` | 同一个本机 `.venv`；无需联网 | Voice Live `RequestSession` 能正常序列化并声明全部 24 个默认工具 | 你的 Foundry 资源或凭据是否接受该会话 |
| 真实后端与外部提供方冒烟 | `.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive` 与 `.\.venv\Scripts\python.exe -m scripts.smoke_tools` | 用户自备 `.env` 凭据与公网访问 | 真实 Voice Live WebSocket 返回 `session.updated` 并接受 24 个工具；IANA tzdata、Open-Meteo、行情接口、RSS/WebIQ 新闻、WebIQ 搜索与壁纸图片下载均返回真实结果 | 提供方长期 SLA 或模型质量评测 |
| 打包可执行文件自检 | `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec` 后运行 `dist\VoiceLiveAgent\VoiceLiveAgent.exe --self-check` | Windows 与 `requirements-dev.txt` | 冻结后的 onedir 可执行包通过全部 17 项无副作用代码与契约自检（`SELF_CHECK=PASS`），且不包含凭据文件 | 实时 GUI 语音循环或所有 PC 硬件兼容 |

## 预交付门禁脚本

`scripts/pre_delivery_check.py` 会先编译检查 `src/` 与 `app.py`，随后按顺序执行四个确定性脚本并运行 `pytest -q`：

| 脚本 | 强制检查的内容 |
|---|---|
| `scripts/audit_public_content.py` | 拒绝 `.env`、`.msal_token_cache.json`、`password`、`password.txt`、API Key、GitHub Token、私钥、Azure 资源 ID、非占位符 `*.azure.com` 主机、私密项目词、非示例邮箱、本机 Windows 用户路径，以及缺失的 `.gitignore` 规则 |
| `scripts/demo_code_validator.py` | 用 `ast` 解析 `app.py` 与 `src/**/*.py`；拒绝 `unittest.mock`、`faker`、未经允许的 `random` 和空 `@tool` 函数体；验证 25 个 `@tool` 定义、6 个工具模块的真实服务标记，以及 `scenario-manifest.json` 禁止 `mock external data` |
| `scripts/validate_evidence.py` | 验证 `evidence/live-validation.json`、`evidence/publication-validation.json`、`evidence/scenario-screenshots.json` 与 `scenario-manifest.json`：24 个接受工具、`gpt-realtime` 版本 `2025-08-28`、`6` 项冒烟通过、工作流 SHA-256、`17` 项打包自检 `0` 失败，以及 4 张场景 PNG 的尺寸、SHA-256、元数据清除、隐私标记与无 `.mp4` 文件 |
| `scripts/validate_readmes.py` | 验证 `README.md` 与 `README-CN.md` 的标题、代码块、表格形状和 6 张本地图片一致，校验本机链接、核心边界声明、`CUSTOMER-START-HERE.md` / `CUSTOMER-START-HERE-CN.md` 一致性、工作流配置、架构 SVG 标签（`1600x900`）与界面截图尺寸（`1136x739`） |

## 离线 pytest 套件

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

全部 63 项测试均在本机离线运行，不调用 Azure、不开启麦克风或摄像头、不改动桌面，也不发送邮件。

| 测试文件 | 数量 | 断言内容 |
|---|---|---|
| `tests/test_confirmation.py` | 7 | 受保护操作不能在首次请求轮次执行；确认 token 绑定精确参数摘要；非肯定回复拒绝执行；后续明确确认仅放行一次并阻止重放；仅受保护工具暴露 `confirmation_token`；token 在 `120` 秒后过期；存在待确认操作时拒绝竞争操作 |
| `tests/test_contracts.py` | 13 | 默认注册精确的 24 个工具；运行时指令强制执行显式语言选择且保持纯英文；面向模型的提示词与 schema 不含中文字符；Voice Live 会话配置 `gpt-4o-transcribe`、`zh-CN` 与 24 个工具；未知工具与非对象 JSON 参数拒绝执行；邮件白名单归一化与拒绝；腾讯股票代码映射；壁纸候选链接排序；进程内 PowrProf 电源超时读写且不调用 `powercfg`；`calc.exe`、`powershell.exe`、`taskkill.exe` 仅从 `%SystemRoot%` 解析 |
| `tests/test_evidence_provenance.py` | 2 | `source_snapshot` 计算具有确定性且排除 `evidence/publication-validation.json` 与 `dist/`；规范化 SHA-256 不受 CRLF 与 LF 换行符影响 |
| `tests/test_graph_cache_security.py` | 10 | 缓存原子写入且替换前先收紧 ACL；ACL 失败时保留旧缓存；Windows `icacls` 限制后当前用户仍可读写；不安全的主缓存或回退缓存直接拒绝；安全回退缓存经安全写入迁移并重新校验；SDDL 只允许当前 SID 与 `SYSTEM`；内置 Administrator 别名需要验证本机身份；`whoami.exe` 查找不受被篡改的 `SystemRoot` 影响 |
| `tests/test_mail_security.py` | 4 | 边界值邮件（`200` 字符主题、`100,000` 字符正文）允许通过；主题超 `200` 字符、正文超 `100,000` 字符或 UTF-8 字节超 `256` KiB 时在调用传输层前抛出 `ValueError` |
| `tests/test_public_tree.py` | 8 | 不存在禁止提交的凭据/日志/构建文件；`requirements.txt` 所有依赖均用 `==` 锁定版本；`VERSION`（`1.1.0`）、`pyproject.toml` 与 `CHANGELOG.md` 版本一致；所有 JSON 文件均为普通 Git 文本而非 LFS 指针；`.env.example` 保持 `AZURE_OPENAI_IMAGE_DEPLOYMENT` 为空；启用该项后注册 25 个纯英文工具；`scenario-manifest.json` 覆盖所有场景分类；核心入口文件存在 |
| `tests/test_self_check.py` | 2 | `app.py` 的 `_self_check` 不包含实时或修改型调用（`signed_in_user`、`get_power_timeouts`、`_ensure_hibernate_visible`）；运行 `python app.py --self-check` 返回 `0`、写出 `SELF_CHECK=PASS` 且不创建 `logs/` 目录 |
| `tests/test_tool_redaction.py` | 4 | 参数摘要仅暴露字段名（不含值或确认 token）；协调器事件与日志脱敏敏感报错、路径与 token；Voice Live 用户转写与摄像头识别结果只记录字符长度，不写入原文 |
| `tests/test_wallpaper_security.py` | 13 | 重定向到回环地址、链路本地元数据地址、RFC 1918 内网、CGNAT 与 IPv4 映射 IPv6 地址一律拒绝；超过 `5` 次重定向失败；非图片 `Content-Type` 与非法文件头失败；合法公网重定向正常下载 PNG；混合公网与非公网 DNS 记录整组拒绝；`_PinnedHTTPSConnection` 按已验证 IP 建连并保持原主机名 SNI；生图 URL 复用同一安全下载器 |

## CI 不测试的范围

GitHub Actions（`.github/workflows/voice-live-aipc-ci.yml`）在 `windows-latest` 上覆盖 Python `3.11`、`3.12`、`3.13`（运行 `pre_delivery_check.py`、`pip check`、`pip_audit --local`），以及 Python `3.11` 下的 PyInstaller 打包与 `--self-check`。以下内容有意不包含在 CI 中：

- 真实 Azure Voice Live、Azure OpenAI Realtime 或 Foundry Agent 在线连接。
- 真实麦克风采集、扬声器播放或摄像头硬件。
- Windows 音量、亮度、时区、电源计划或桌面壁纸修改。
- 真实 Microsoft Graph 或 SMTP 邮件投递。
