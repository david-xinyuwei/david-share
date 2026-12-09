# 面向 AIPC 的 Voice Live API 语音代理：Azure 实时语音与 24 个本机 Windows 工具

[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11--3.13-3776AB.svg)](#操作步骤)
[![Windows 10/11](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4.svg)](#目的)
[![Azure Voice Live](https://img.shields.io/badge/Azure-Voice%20Live-0078D4.svg)](#实现效果)
[![Offline tests](https://img.shields.io/badge/offline%20tests-63%20pytest-0078D4.svg)](docs/TESTING_CN.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/voice-live-aipc-ci.yml/badge.svg?branch=master)](https://github.com/david-xinyuwei/david-share/actions/workflows/voice-live-aipc-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-107C10.svg)](LICENSE)

作者：魏新宇 · [English](README.md) · [客户从这里开始](CUSTOMER-START-HERE-CN.md) · [源码](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Voice-Live-API-AIPC)

## 目的

桌面语音代理既需要云端的低延迟语音编排，也需要把真实的设备控制、摄像头抓拍和邮件发送留在用户自己的 PC 上执行，并且做到过程可见、安全失败。微软对 Voice Live 的原文定义是：**“a solution that enables low-latency, high-quality speech-to-speech interactions for voice agents.”** 它把语音识别、生成式 AI 和语音合成统一在一个接口中（来源：[Voice Live API Overview](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live)，访问日期 2026-12-09）。本仓库是一套可执行的 Windows AIPC 应用，将 **Azure Voice Live API** 与 24 个默认本机工具结合：语音编排运行在 Azure，所有设备操作在用户本机 Windows 执行并直接可见。用户可以明确指定助手的回复语言，该选择会持续生效，直到用户明确要求切换。本仓库验证以下五个问题：

1. Azure Voice Live 能否在 Microsoft Foundry 资源上接受配置好的 `gpt-realtime` 会话合同（`gpt-4o-transcribe`、多语言 Semantic VAD、深度降噪、服务端参考回声消除）以及全部 24 个默认本机工具 schema？
2. 摄像头感知、白名单 Microsoft Graph 邮件投递、Windows 音量控制与桌面壁纸更换能否在 Windows AIPC 上端到端完成，且不做 mock fallback？
3. 六个实时信息与搜索工具能否在真实外部提供方（IANA tzdata、Open-Meteo、行情接口、RSS 与 WebIQ）上通过检查，包括上游失败时的显式降级？
4. 离线契约与安全测试能否在代码层强制验证高影响确认、收件人白名单、SSRF 重定向 IP 固定、Graph token cache Windows ACL 与日志脱敏？
5. PyInstaller 构建的 Windows onedir 包（`VoiceLiveAgent-dir.spec`）能否在不打包凭据的前提下通过无副作用自检？

实测结论见[实现效果](#实现效果)。连接模式、调用路径、架构、可执行资产与 24 个工具清单见[技术栈与架构](#技术栈与架构)。在 Windows 本机安装、测试和运行的完整步骤见[操作步骤](#操作步骤)。详细测试范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，Microsoft Graph 邮件配置见 [docs/GRAPH-MAIL-SETUP_CN.md](docs/GRAPH-MAIL-SETUP_CN.md)，交付边界见 [docs/DELIVERY-CONTRACT_CN.md](docs/DELIVERY-CONTRACT_CN.md)。

<img src="images/voice-live-aipc-architecture.svg" width="900" alt="应用架构图，分三栏：Windows AIPC 一栏是 Tkinter 与 PyAudio 应用、Agent core、24 个已注册的本机工具、Windows API 和一次性确认边界；Azure 语音编排一栏以 Azure Voice Live WebSocket 为默认且经过验证的路径，Azure OpenAI Realtime 和 Foundry Agent 为可选路径；工具调用的外部服务一栏是 WebIQ Web Search、Microsoft Graph API、Azure OpenAI chat / image，以及 Open-Meteo、RSS 和行情接口。">

图里画的是应用的每一部分在哪里运行。左侧一栏是 Windows AIPC，也就是本机执行边界：Tkinter 与 PyAudio 应用（界面、PCM16 音频、摄像头）、Agent core、24 个已注册的本机工具，以及它们调用的 Windows API（Core Audio、WMI/CIM、PowrProf、Win32、OpenCV）；产生受保护的副作用之前，一次性确认边界要求用户在后续轮次用不变的参数确认。Azure 语音编排一栏里，蓝色实线是默认且经过验证的路径，从应用经过 Azure Voice Live WebSocket（`gpt-realtime`、神经音色、`gpt-4o-transcribe`、Semantic VAD）到本机工具；紫色虚线从 Agent core 通往可选的 Azure OpenAI Realtime 和 Foundry Agent 模式。工具调用的外部服务一栏里，绿色工具连线通往 WebIQ Web Search 和 Microsoft Graph API（MSAL delegated `Mail.Send`），这一栏还有 Azure OpenAI chat / image，以及 Open-Meteo、RSS 和行情接口。这是原创的解释图。

开始之前要知道 4 点：

- **验证日期与版本：** 实时服务验证采集于 2026-08-23，环境为 Windows 11、Python `3.11.9`、`azure-ai-voicelive==1.3.0`、`gpt-realtime` 部署版本 `2025-08-28`、API 版本 `2026-04-10`；`1.1.0` 发布与打包可执行文件自检采集于 2026-08-26，打包工具为 `pyinstaller==6.22.0`。
- **不做 mock fallback 且不是生产认证：** 生产工具绝不在外部服务不可用时返回静态数据或伪造成功；已提交的证据只记录一次有边界 Demo 验证，不代表 SLA、安全认证、模型质量 benchmark 或全硬件兼容保证。
- **显式语言选择与界面文字：** 用户明确说 “Please speak English” 后，助手语音、模型生成的进度说明、确认问题与错误解释都会保持英文，直到用户再次要求切换。当前 Tkinter 界面与确定性的 tool-card 标签仍以中文为主，不会动态本地化。
- **真实副作用与本机凭据：** 高影响操作必须在后续独立轮次按原参数确认（一次性 token 有效期 `120` 秒），确认后的 `send_email` 会实际发信，设备工具仅支持 Windows，且 `.env`、MSAL cache、endpoint、账号与原始日志均不入 Git。

### 哪些是真实能力，哪些需要用户提供

这是一套可执行的 Windows 应用，不是只有界面的模拟 Demo。

| 能力面 | 本仓库真实执行 | 用户需要提供 |
|---|---|---|
| 实时语音 | 建立真实 Voice Live WebSocket，流式传输 PCM16 音频，配置多语言 Semantic VAD、深度降噪、服务端参考回声消除、`gpt-realtime`、Azure 神经音色和持续生效的用户指定回复语言 | Microsoft Foundry 资源、受支持区域、endpoint，以及 Entra 权限或 API Key |
| Function calling | 向服务端声明 24 个默认工具 schema，并在本机执行模型选中的工具；高影响操作必须在后续轮次用绑定原参数的一次性 token 确认 | 对本机副作用的明确授权，以及可选服务所需的凭据 |
| AIPC 设备控制 | 通过 Windows API 查询/设置音量，启动白名单应用，修改时区、亮度、电源模式、关屏/睡眠/休眠时间和壁纸 | Windows 10/11 与兼容硬件 |
| 摄像头感知 | 只有用户明确请求相机/识图后，才抓取当前本机画面并调用用户配置的多模态模型 | 摄像头权限与 Azure OpenAI chat deployment |
| 实时信息 | 调用 Open-Meteo、行情提供方、RSS 与 WebIQ；失败时明确返回错误 | 搜索类功能需要 WebIQ Key |
| 邮件发送 | 默认走 Microsoft Graph，也可显式切换 SMTP；调用传输层前会校验收件人白名单、内容大小和后续轮次的精确操作确认 | Public Client 应用或 SMTP 凭据，以及收件人白名单 |
| CI 与 fixture | 验证 schema、拒绝路径、源码契约、README/evidence 一致性，以及不存在假运行路径（`scenario-manifest.json` 中的 `test-fixture` 范围） | 不需要云端凭据，也不访问设备 |

#### 重要边界

- **不做 mock fallback：** 生产工具不会在真实服务不可用时返回静态数据或伪造成功。
- **助手语言由用户指定：** 用户明确说 “Please speak English” 后，助手语音、模型生成的进度说明、确认问题和错误解释都会持续使用英文，直到用户明确要求换成另一种语言。引用或练习其他语言不会自动切换；只有尚未指定语言时才默认中文。当前 Tkinter 界面与确定性的 tool-card 标签仍以中文为主，不会动态本地化。
- **高影响操作需要两轮确认：** 邮件、打开/抓拍摄像头、时区、电源、壁纸和生图第一次只返回一次性 token。同一时刻只能有一个待确认操作，竞争操作会被拒绝。只有后续新一轮明确确认且参数完全一致时才会执行；重放、过期、取消或参数变化都会失败。
- **邮件有真实副作用：** `send_email` 不是只生成草稿；完成确认并通过收件人和内容大小校验后，它会实际发送邮件。
- **设备工具仅支持 Windows：** CI 只验证合同，不宣称实际移动了音量条、打开了摄像头或修改了电源设置。
- **不是生产认证：** 仓库中的证据是一次有边界 Demo 验证的脱敏记录，不代表 SLA、安全认证、模型质量 benchmark 或所有硬件都兼容。
- **凭据只留本机：** `.env`、MSAL cache、账号、endpoint、subscription、tenant 和原始日志均不进入 Git。

## 实现效果

按工作的先后顺序，5 个结果：

1. [Voice Live 接受会话合同与全部 24 个默认工具](#结果-1voice-live-接受会话合同与全部-24-个默认工具)：在 `gpt-realtime` 版本 `2025-08-28`（API `2026-04-10`）上收到 `session.updated`，本机注册 24 个工具，服务端接受 24 个。
2. [四个 Windows AIPC 场景端到端跑通并附脱敏截图](#结果-2四个-windows-aipc-场景端到端跑通并附脱敏截图)：摄像头识别出 200 tablets 包装的复合维生素，Microsoft Graph 投递含 4 个零售商链接的邮件，系统音量回读 47%，壁纸搜索并切换蓝天桌面。
3. [六项真实外部提供方冒烟检查通过且无 mock fallback](#结果-3六项真实外部提供方冒烟检查通过且无-mock-fallback)：2026-08-23 实测 6/6 项全部通过，包含 Yahoo HTTP 403 后走腾讯行情降级与 RSS 超时后走 WebIQ 降级。
4. [离线契约与安全测试强制执行确认、白名单、SSRF、ACL 与脱敏](#结果-4离线契约与安全测试强制执行确认白名单ssrfacl-与脱敏)：63 项离线 `pytest` 检查全部通过，覆盖 120 秒一次性 token、200 字符与 256 KiB 邮件上限以及 5 次重定向 SSRF 拦截。
5. [PyInstaller Windows onedir 打包通过无副作用自检](#结果-5pyinstaller-windows-onedir-打包通过无副作用自检)：2026-08-26 构建的 16,099,606 字节 `VoiceLiveAgent.exe` 通过 17 项自检、0 项失败、无副作用。

数据来源：结果 1 与结果 3 来自 2026-08-23 在 Windows 11 上采集的脱敏实时验证摘要 [evidence/live-validation.json](evidence/live-validation.json)；结果 2 来自同一次连续 Windows AIPC 录屏提取的四张脱敏截图及清单 [evidence/scenario-screenshots.json](evidence/scenario-screenshots.json)；结果 4 来自 [docs/TESTING_CN.md](docs/TESTING_CN.md) 记录的确定性测试与门禁脚本及 [scenario-manifest.json](scenario-manifest.json)；结果 5 来自 2026-08-26 单次打包验证记录 [evidence/publication-validation.json](evidence/publication-validation.json)。证据口径与脱敏边界见 [evidence/README.md](evidence/README.md) 与 [docs/DELIVERY-CONTRACT_CN.md](docs/DELIVERY-CONTRACT_CN.md)；本仓库不公开原始日志与私密录屏。

### 结果 1：Voice Live 接受会话合同与全部 24 个默认工具

公开的 [evidence 摘要](evidence/live-validation.json) 来自 2026-08-23 的真实 Windows 11 运行，所有资源标识都已移除。

| 检查项 | 实测结果 | 证据边界 |
|---|---|---|
| Voice Live 连接 | WebSocket 建立，收到 `session.updated` | 一个已配置的 Microsoft Foundry 资源 |
| 工具接受 | 本机注册 24 个，服务端接受 24 个 | 默认配置，不含生图工具 |
| Session 合同 | `gpt-realtime`、`gpt-4o-transcribe`、多语言 Semantic VAD | evidence 中记录的精确 SDK/配置 |
| Deployment metadata | 模型版本 `2025-08-28` | 脱敏的 Azure Resource Manager deployment metadata，资源标识已移除 |
| 外部 smoke | 时间、天气、股票、新闻、WebIQ 搜索、壁纸图片查询：6/6 PASS | 只证明采集时刻的提供方可用性 |
| 行情降级 | Yahoo 返回 HTTP 403 后，腾讯行情路径返回真实报价 | 提供方特定降级，不是行情 SLA |
| 新闻降级 | RSS 连接超时后，WebIQ 返回真实来源页面 | 搜索结果不保证包含精确发布时间 |
| 发布包自检 | 17 项通过，0 项失败 | [单次构建 package evidence](evidence/publication-validation.json)；artifact 不对外发布 |

仓库不发布原始日志，因为日志可能含 endpoint、账号、本机路径、摄像头产物或消息内容。CI 会从提交树重新计算确定性合同。Live run 与发布包的证据来源和适用范围见 [evidence/README.md](evidence/README.md)。

### 结果 2：四个 Windows AIPC 场景端到端跑通并附脱敏截图

本仓库不发布视频。下面四张截图来自同一次连续的 Windows 实测，并针对每个场景单独裁剪或用不透明色块永久替换像素。截图中不包含真人、人像或账号头像，不包含邮箱或账号标识，不包含桌面图标、目录、文件名，也不包含本机路径。[查看截图 evidence manifest](evidence/scenario-screenshots.json)。

| 场景 | 用户请求 | 实际调用路径 | 观察结果 |
|---|---|---|---|
| 药物/营养补充剂识别 | “Can you see what I'm holding in my hand?” | `open_camera` → `identify_object_with_camera` | 录屏中的模型回复识别为 Centrum Men multivitamin，并读到 200 tablets 标签 |
| 邮件收件 | “Please send me the purchase link to my email.” | `search_where_to_buy` → 受保护的 `send_email`，默认走 Microsoft Graph | New Outlook 中出现 `Purchase Links for Centrum Men Multivitamin 200 Tablets`，正文包含四个零售商链接 |
| 系统音量 | “Please also set the sound volume to half of now.” | `get_system_volume` → `set_system_volume` | Windows 回读与助手回复均报告 `47%` |
| 桌面壁纸 | “Search for a blue-sky picture and change it to my wallpaper.” | WebIQ 图片搜索 → 受保护的 `set_desktop_wallpaper` | 桌面切换为蓝天图片，工具执行成功 |

#### 药物/营养补充剂识别

![药物识别结果，完整移除摄像头和人像列](images/scenario-medication-recognition.png)

*整列摄像头画面和人像已裁掉。这张图只证明录屏中视觉工具给出了该回复，不证明医疗判断、产品安全性或购买建议正确。*

#### 邮件收件

![购买链接邮件已进入收件箱，发件人和账号身份已移除](images/scenario-email-delivery.png)

*只保留已收到的主题与正文。发件人、收件人、账号、日期和头像像素均已永久替换。这是一次实测收件结果，不代表邮件投递 SLA。*

#### 系统音量

![音量结果显示 47% 回读值和已完成工具调用](images/scenario-volume-control.png)

*界面同时显示 `get_system_volume`、`set_system_volume` 调用和 `47%` 结果；Windows 任务栏已裁掉。*

#### 桌面壁纸

![蓝天壁纸结果，桌面信息和本机路径已移除](images/scenario-wallpaper-change.png)

*所有桌面图标、目录、文件名以及工具返回的本机图片路径都已裁掉或永久替换。保留的画面只展示成功工具卡和已应用的蓝天背景。*

### 结果 3：六项真实外部提供方冒烟检查通过且无 mock fallback

2026-08-23 运行 `scripts/smoke_tools.py` 验证了六个非设备工具，结果记录在 [evidence/live-validation.json](evidence/live-validation.json)：`get_current_time`（IANA tzdata）、`get_weather`（Open-Meteo）、`get_stock_quote`（Yahoo 返回 HTTP `403` 后通过腾讯行情降级）、`get_news_headlines`（RSS 连接超时后通过 WebIQ 降级）、`web_search`（WebIQ）与 `search_wallpaper_image`（WebIQ 加 HTTPS 图片下载），共 `6/6` 通过。这些结果仅证明采集时刻的外部服务可用性，第三方服务可能随时限流或变更，失败时仍显式报错。

### 结果 4：离线契约与安全测试强制执行确认、白名单、SSRF、ACL 与脱敏

运行 `scripts/pre_delivery_check.py` 会依次执行四个确定性门禁脚本（`audit_public_content.py`、`demo_code_validator.py`、`validate_evidence.py`、`validate_readmes.py`）以及 `tests/` 下的 63 项离线 `pytest` 用例。测试覆盖 8 类受保护操作的两轮精确确认（120 秒过期、单待确认互斥）、邮件大小限制（主题 200 字符、正文 100,000 字符与 256 KiB UTF-8）、壁纸下载 5 次重定向 SSRF 限制与固定 IP TLS 建连、MSAL 缓存的非继承 Windows SDDL DACL（仅当前 SID 与 `SYSTEM`）、`%SystemRoot%` 可信可执行文件解析，以及事件和日志的参数/转写脱敏。完整测试清单见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 5：PyInstaller Windows onedir 打包通过无副作用自检

2026-08-26 在 Windows 上使用 Python `3.11.9` 与 `pyinstaller==6.22.0` 执行 `PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec`，产出 `dist/VoiceLiveAgent/VoiceLiveAgent.exe`（16,099,606 字节）。执行 `VoiceLiveAgent.exe --self-check` 通过 17 项检查、0 项失败（`SELF_CHECK=PASS`），无副作用（`side_effects: []`），记录见 [evidence/publication-validation.json](evidence/publication-validation.json)。可执行包不提交到 Git，所记哈希只证明该次构建结果，不代表跨机器逐字节可复现构建保证。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线门禁与 63 项 pytest 测试（第 1 步） | 你的 Windows PC；CI 在 GitHub 托管的 `windows-latest` 上用 Python 3.11、3.12、3.13 运行 | 未记录 | 无 Azure 费用：不调用 Azure |
| Voice Live 会话接受 24 个工具（结果 1，第 3 步），2026-08-23 | Windows 11 PC，Python 3.11.9，连接一个 Microsoft Foundry 资源上的 Azure Voice Live（`gpt-realtime` 版本 `2025-08-28`）；区域未记录 | 未记录 | 未记录：不用 Azure 虚拟机，也没有记录 Voice Live 的用量或价格 |
| 六项外部提供方冒烟检查，`scripts/smoke_tools.py`（结果 3，第 3 步），2026-08-23 | Windows 11 PC，Python 3.11.9；提供方为 IANA tzdata、Open-Meteo、腾讯行情（Yahoo 返回 HTTP 403 后的降级）和 WebIQ（含 RSS 超时后的降级） | 未记录 | 未记录：不用 Azure 虚拟机，也没有记录 WebIQ 的用量或价格 |
| 一次录屏运行中的四个 GUI 场景（结果 2，第 4 步） | Windows AIPC，调用 Azure Voice Live、识别摄像头画面用的 Azure OpenAI chat deployment、Microsoft Graph 和 WebIQ | 整次运行未记录；音量截图上 `get_system_volume` 用时 0.12 秒，`set_system_volume` 用时 0.33 秒 | 未记录：不用 Azure 虚拟机，也没有记录 Voice Live、Azure OpenAI 或 WebIQ 的用量或价格 |
| PyInstaller onedir 构建与 `--self-check`（结果 5，第 6 步），2026-08-26 | Windows PC，记录为 `Windows-10-10.0.26200-SP0`，Python 3.11.9，`pyinstaller==6.22.0` | 未记录 | 无 Azure 费用：本机构建，自检不发起实时调用 |

数据来源：实时会话和冒烟检查的日期、机器与版本来自 [evidence/live-validation.json](evidence/live-validation.json)；场景运行来自 [evidence/scenario-screenshots.json](evidence/scenario-screenshots.json)，其中两次工具调用的用时读自 [images/scenario-volume-control.png](images/scenario-volume-control.png) 上的工具卡片；打包构建来自 [evidence/publication-validation.json](evidence/publication-validation.json)；离线测试和 CI 矩阵来自 [docs/TESTING_CN.md](docs/TESTING_CN.md)。这些文件都没有记录各阶段的耗时、Azure 区域、Voice Live、Azure OpenAI 或 WebIQ 的用量，也没有记录价格。应用运行在你自己的 Windows PC 上，没有哪个阶段用到 Azure 虚拟机，因此不适用虚拟机目录价，表中也没有算出的费用；表中未计入 Voice Live、Azure OpenAI 和 WebIQ 的用量。

## 技术栈与架构

### 产品界面

![面向 AIPC 的 Voice Live API 应用](images/voice-live-aipc-ui.png)

*真实封版运行时的 Windows 应用窗口。画面中没有 endpoint、账号、tenant、subscription、本机路径或凭据。*

界面把对话、语音状态、摄像头预览和实时工具卡片放在同一工作区。右上角下拉框提供三种连接模式：

| 界面模式 | 服务路径 | 用途 |
|---|---|---|
| `voicelive` | Voice Live 模型连接 | 默认且完整验证的路径：`gpt-realtime` + Azure 神经音色 + Voice Live 增强能力 |
| `voicelive-agent` | Voice Live 连接 Foundry Agent | 可选的集中式人设/工具定义路径；设备工具仍由本机代码执行 |
| `realtime` | Azure OpenAI Realtime `/openai/v1/realtime` | 用于对比直连 Realtime 与 Voice Live 增强层的控制路径 |

2026-08-23 有边界验证所用的 Azure deployment 报告为 `gpt-realtime` 版本 `2025-08-28`，不是 `gpt-realtime-2.1`（Learn 的 [Voice Live 支持模型列表](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live#supported-models-and-regions)里有这个模型，访问日期 2026-12-09）；evidence 记录了 Azure Resource Manager metadata 来源，并移除了资源标识。用户字幕由 `gpt-4o-transcribe` 生成；模型理解音频和生成用户字幕是两个不同的协议能力面。

### 技术栈与调用路径

应用提供一条默认语音路径，以及两条可选的对照或托管路径。Voice Live 与 direct Realtime 复用仓库内的英文 runtime instructions 和本机 tool schema。Foundry Agent 模式的 persona 与 tool definition 来自用户提供的云端 Agent，本机只复用 dispatcher、确认边界、音频/事件处理和 Windows 执行层。

| 技术 | 本仓库中的真实作用 | 调用边界 | 源码证据 |
|---|---|---|---|
| Azure Voice Live API (`azure-ai-voicelive==1.3.0`) | 默认且完整验证的 Speech-to-Speech 路径：`gpt-realtime`、Azure 神经音色、`gpt-4o-transcribe`、多语言 Semantic VAD、降噪、服务端参考回声消除、流式音频与 function calling | Windows 应用 ↔ Voice Live WebSocket | [src/backends/voicelive.py](src/backends/voicelive.py)、[实测证据](evidence/live-validation.json) |
| Azure OpenAI GPT Realtime (`openai[realtime]==3.0.0`) | 可选的 direct Realtime 对照路径，用于比较基础 `/openai/v1/realtime` 协议与 Voice Live 增强层 | Windows 应用 ↔ Azure OpenAI Realtime | [src/backends/realtime.py](src/backends/realtime.py) |
| 通过 Voice Live 连接 Microsoft Foundry Agent | 可选路径：云端 Agent definition 负责 persona 与 tool schema；客户端不能注入 runtime instructions 或 tools，但声明的设备调用仍由本机 Windows 代码接收并执行 | Voice Live ↔ 用户提供的 Foundry Agent；仅支持 Entra 认证；不属于当前提交的默认路径 live evidence | [src/backends/voicelive_agent.py](src/backends/voicelive_agent.py) |
| WebIQ Web Search | 为通用查询、购物搜索、壁纸发现提供实时网页和图片结果，也用于 RSS 全部失败后的显式 news fallback | 本机工具 ↔ WebIQ 服务 | [src/tools/websearch.py](src/tools/websearch.py)、[src/tools/vision.py](src/tools/vision.py)、[src/tools/wallpaper.py](src/tools/wallpaper.py)、[src/tools/news.py](src/tools/news.py) |
| Microsoft Graph API + MSAL | 默认的真实邮件发送路径：使用 delegated `Mail.Send`、收件人 allowlist 与本机受保护的 token cache | 本机工具 ↔ `POST /v1.0/me/sendMail` | [src/graph_mail.py](src/graph_mail.py)、[src/tools/mailer.py](src/tools/mailer.py) |
| Azure OpenAI Chat 与 Image API | 可选的摄像头画面分析、Chat Completions 新闻简报，以及通过显式配置的 image deployment 生成壁纸 | 本机工具 ↔ 用户配置的 Azure OpenAI deployment | [src/aoai.py](src/aoai.py)、[src/tools/vision.py](src/tools/vision.py)、[src/tools/briefing.py](src/tools/briefing.py)、[src/tools/wallpaper.py](src/tools/wallpaper.py) |
| 公共数据提供方 | Open-Meteo 天气；RSS 新闻源与 WebIQ fallback；Yahoo Finance 行情与 Tencent Stock Quote fallback | 本机工具 ↔ 明确标注的数据提供方 | [src/tools/weather.py](src/tools/weather.py)、[src/tools/news.py](src/tools/news.py)、[src/tools/stocks.py](src/tools/stocks.py) |
| Windows AIPC runtime | Tkinter UI、PyAudio PCM16 采集/播放、OpenCV 摄像头、pycaw/Core Audio、WMI/CIM 亮度、PowrProf 电源控制、可信 Win32 进程与本机文件 | 本机进程与 Windows API；设备操作不经过云端代理 | [app.py](app.py)、[src/audio.py](src/audio.py)、[src/camera.py](src/camera.py)、[src/tools/desktop.py](src/tools/desktop.py)、[src/tools/power.py](src/tools/power.py) |

默认且经过验证的路径是 **Voice Live**，不是 direct Realtime，也不是 Foundry Agent 模式。Web Search 使用 **WebIQ**，不是 Bing。Microsoft Graph 是默认邮件传输方式；SMTP 只是用户显式选择的兼容路径。

### 架构

![面向 AIPC 的 Voice Live API 架构](images/voice-live-aipc-architecture.svg)

*实线蓝色表示默认且经过验证的 Voice Live 路径；紫色虚线表示可选的 direct Realtime 与 Foundry Agent 模式；绿色表示本机工具对 Windows API 或明确外部服务的真实调用。*

运行主线：

1. [src/audio.py](src/audio.py) 采集 PCM16 麦克风音频并播放流式响应音频。
2. [src/backends/voicelive.py](src/backends/voicelive.py) 建立默认 Voice Live WebSocket，并配置 `gpt-realtime`、`gpt-4o-transcribe`、多语言 Semantic VAD、深度降噪和服务端参考回声消除。[src/backends/realtime.py](src/backends/realtime.py) 与 [src/backends/voicelive_agent.py](src/backends/voicelive_agent.py) 是在 UI 中显式选择的可选路径。
3. [src/agent_core.py](src/agent_core.py) 关联 function call，并把调用交给共享 dispatcher；UI 事件和日志不记录完整参数或结果。
4. [src/confirmation.py](src/confirmation.py) 用参数摘要绑定受保护操作，只有后续明确确认并提供有效一次性 token 才会放行。
5. [src/tools](src/tools) 执行本机 Windows 操作，或调用代码中明确标注的外部提供方，再把结构化结果回传语音后端。
6. 界面通过 [src/events.py](src/events.py) 接收真实 session/tool 事件，不使用伪造的执行动画。

### 可执行资产

| 路径 | 合同 |
|---|---|
| [app.py](app.py) | Tkinter 应用入口、模式切换、语音状态、摄像头预览与工具卡片 |
| [src/backends/voicelive.py](src/backends/voicelive.py) | 主要 Voice Live WebSocket 路径 |
| [src/backends/realtime.py](src/backends/realtime.py) | Azure OpenAI Realtime 直连对照路径 |
| [src/agent_core.py](src/agent_core.py) | 共享提示词与 function call 编排 |
| [src/confirmation.py](src/confirmation.py) | 高影响操作的后续轮次、原参数一致性授权 |
| [src/tools](src/tools) | 共 25 个定义；默认启用 24 个；只有显式配置图像 deployment 才启用生图工具 |
| [scripts/preflight.py](scripts/preflight.py) | 离线 session 序列化，或真实 backend 接受性探针 |
| [scripts/smoke_tools.py](scripts/smoke_tools.py) | 真实外部提供方 smoke；部分 case 会修改桌面 |
| [scripts/graph_login.py](scripts/graph_login.py) | 邮件发送所需的一次性 Microsoft Graph delegated login |
| [VoiceLiveAgent-dir.spec](VoiceLiveAgent-dir.spec) | Windows EXE 使用的 PyInstaller onedir 构建入口 |
| [scenario-manifest.json](scenario-manifest.json) | dynamic-runtime 与 test-fixture 分类 |
| [evidence/live-validation.json](evidence/live-validation.json) | 有边界的脱敏实测证据 |
| [scripts/pre_delivery_check.py](scripts/pre_delivery_check.py) | Public、安全、真实性、证据、README 和源码 fail-closed gate |

### 本机工具面

默认公开配置会注册 24 个工具。只有配置 `AZURE_OPENAI_IMAGE_DEPLOYMENT` 后，才会额外注册第 25 个工具 `generate_wallpaper_image`。

| 领域 | 默认工具 |
|---|---|
| 语音与桌面 | `get_system_volume`、`set_system_volume`、`set_system_mute`、`open_windows_app` |
| 显示与电源 | `get_screen_brightness`、`set_screen_brightness`、`get_power_mode`、`set_power_mode`、`get_power_timeouts`、`set_power_timeout`、`set_system_timezone` |
| 摄像头与视觉 | `open_camera`、`close_camera`、`identify_object_with_camera`、`search_where_to_buy` |
| 实时信息 | `get_current_time`、`get_weather`、`get_stock_quote`、`get_news_headlines`、`web_search` |
| 内容与投递 | `create_news_briefing`、`send_email`、`search_wallpaper_image`、`set_desktop_wallpaper` |

主要拒绝路径：

- 听不清或意图不明确时不得调用工具。
- 视觉工具抓取画面前，模型不能声称看见摄像头内容。
- 只有用户明确问购买渠道或价格，才允许购物搜索。
- 邮件拒绝空白名单、未知收件人、邮件头换行、超大内容，以及缺失、重放、过期或参数变化的确认。
- 打开/抓拍摄像头、时区、电源、壁纸、生图和邮件不能在请求轮次直接执行，必须等下一轮明确确认。
- 壁纸修改拒绝配置目录之外的路径。
- 壁纸下载对每个 HTTPS hop 只解析一次 DNS，任何非公网地址都会整组拒绝；TLS 直接连接这个已验证 IP，同时仍按原 hostname 校验证书，并拒绝非标准端口、超大文件和无效图片。
- Windows 应用与 PowerShell 只从可信 `%SystemRoot%` 位置启动，不使用调用方可控制的 `PATH`。

## 操作步骤

在 Windows 上按顺序执行以下步骤：先通过离线门禁验证，再连接你自己的 Microsoft Foundry 资源运行 Voice Live 语音代理。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | Windows PC | 获取代码、创建 `.venv` 并运行离线门禁（`sideEffects: []`） | `git clone`、`pip install -r requirements-dev.txt`、`python scripts\pre_delivery_check.py` | 未记录 |
| 2 | Windows PC | 复制 `.env.example` 为 `.env` 并填写 Foundry endpoint 与认证 | `Copy-Item .env.example .env`，可选 `az login` | 未记录 |
| 3 | Windows PC | 运行真实 Voice Live WebSocket 预检（不开麦克风）与可选外部冒烟 | `.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive` | 未记录 |
| 4 | Windows PC | 启动 Tkinter 桌面语音代理（访问麦克风与本机设备） | `.\run.cmd` | 未记录 |
| 5 | Windows PC | 可选：完成 Microsoft Graph `Mail.Send` 一次性委托授权 | `.\.venv\Scripts\python.exe -m scripts.graph_login` | 未记录 |
| 6 | Windows PC | 可选：构建 PyInstaller onedir 可执行包并运行 `--self-check` | `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec` | 未记录 |
| 7 | Windows PC | 可选：在本地执行完整 CI 门禁序列 | `python scripts\pre_delivery_check.py`、`pip check`、`pip-audit` | 未记录 |

### 前置条件

- **系统与音频设备：** Windows 10/11（x64 或 ARM64），配备麦克风与扬声器（建议佩戴耳机）。
- **Python：** Python 3.11、3.12 或 3.13（实测验证使用 `3.11.9`，CI 矩阵覆盖 `3.11`/`3.12`/`3.13`）。
- **Azure 资源：** 位于 [Voice Live 支持区域](https://learn.microsoft.com/azure/ai-services/speech-service/regions?tabs=voice-live#regions) 的 [Microsoft Foundry 资源](https://learn.microsoft.com/azure/ai-services/multi-service-resource)。
- **Entra 角色（无密钥认证）：** 账号在目标 Foundry 资源上拥有 `Cognitive Services User` 与 `Foundry User`。
- **工具：** Git；无密钥认证还需要 Azure CLI。仓库没有记录这两个工具的版本。Python 依赖锁定在 `requirements.txt` 中，包括 `azure-ai-voicelive[aiohttp]==1.3.0`、`openai[realtime]==3.0.0` 和 `msal==1.37.0`；运行离线测试和打包时还要安装 `requirements-dev.txt`，包括 `pytest==9.0.3`、`pip-audit==2.9.0` 和 `pyinstaller==6.22.0`。
- **可选账号与密钥：** 摄像头画面分析和新闻简报需要一个 Azure OpenAI chat deployment；网页、购物和壁纸搜索需要 `WEBIQ_API_KEY`；Graph 邮件需要一个授予 delegated `Mail.Send` 的 Microsoft Entra Public Client 应用（第 5 步）。
- **费用：** 应用运行在你自己的 Windows PC 上，不产生 Azure 虚拟机费用；仓库没有记录 Voice Live 或 Azure OpenAI 的用量，也没有记录价格（见[耗时与费用](#耗时与费用)）。

### 1. 获取代码、安装依赖并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
Set-Location .\david-share
git sparse-checkout set Agents/Voice-Live-API-AIPC
Set-Location .\Agents\Voice-Live-API-AIPC
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive --dry-run
.\.venv\Scripts\python.exe scripts\pre_delivery_check.py
```

离线门禁不需要 Azure 凭据、麦克风或修改 Windows 设置，通过时输出以如下行结束：

```text
[PASS] voicelive 会话配置可序列化，已声明 24 个工具
dry-run 通过
PRE_DELIVERY_CHECK=PASS
```

**Done-When：** `.venv\Scripts\python.exe` 能导入 `azure.ai.voicelive`，`.env` 保持未跟踪，dry-run 报告 24 个工具，且 `scripts/pre_delivery_check.py` 以 `0` 退出并全部通过 63 项 `pytest` 检查。

### 2. 配置 Voice Live

编辑 `.env`（已被 Git 忽略），填写你自己的资源信息：

```ini
AZURE_VOICELIVE_ENDPOINT=https://<your-resource>.services.ai.azure.com/
AZURE_VOICELIVE_MODEL=gpt-realtime
AZURE_VOICELIVE_VOICE=zh-CN-XiaoxiaoMultilingualNeural
AZURE_VOICELIVE_API_KEY=<your-api-key>
```

API Key 是本机 Demo 最短路径。使用无密钥认证时，保持 `AZURE_VOICELIVE_API_KEY` 为空，为本项目设置独立 `AZURE_CONFIG_DIR`，通过 Azure CLI 登录并锁定目标订阅：

```powershell
$env:AZURE_CONFIG_DIR = "$HOME\.azure-voice-live-aipc"
az login
az account set --subscription <your-subscription-id>
az account show --query "{name:name,id:id,tenantId:tenantId}" -o table
```

**Done-When：** 当前身份在 `AZURE_VOICELIVE_ENDPOINT` 对应的同一个资源上拥有 `Cognitive Services User` 与 `Foundry User` 角色。

### 3. 运行真实后端预检

```powershell
.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive
```

这一步建立真实 Voice Live WebSocket 并等待 `session.updated`，不会开启麦克风采集。如需单独测试六个外部信息与搜索提供方，可运行 `.\.venv\Scripts\python.exe -m scripts.smoke_tools`。

**Done-When：** 服务端接受模型、音色、转写、VAD 和全部 24 个默认工具（返回 `session.updated`）。

### 4. 启动应用

```powershell
.\run.cmd
```

点击**开始对话**。为了提高 Demo 稳定性，建议佩戴耳机。

录英文视频时，第一句说：**“Please speak English for this demo and keep using English until I explicitly request another language.”** 后续即使引用或练习其他语言，也会保持英文。需要切回中文时明确说：**“Please switch to Chinese.”**

**Done-When：** 界面显示麦克风已打开，助手在后续轮次持续使用用户明确指定的语言，并且时间或天气这类无害工具在工具面板中完成。

### 5. 可选集成

#### Microsoft Graph 邮件

默认邮件传输方式是 Microsoft Graph，会实际发送邮件。完整配置步骤见 [docs/GRAPH-MAIL-SETUP_CN.md](docs/GRAPH-MAIL-SETUP_CN.md)。创建 Microsoft Entra Public Client 应用，启用 public client flow，授予 delegated `Mail.Send`，然后配置：

```ini
MAIL_TRANSPORT=graph
GRAPH_CLIENT_ID=<your-public-client-application-id>
GRAPH_AUTHORITY=https://login.microsoftonline.com/<your-tenant-id>
MAIL_DEFAULT_RECIPIENT=user@example.com
MAIL_ALLOWED_RECIPIENTS=user@example.com
```

个人 Microsoft 账号可使用 `GRAPH_AUTHORITY=https://login.microsoftonline.com/consumers`。完成一次 delegated login：

```powershell
.\.venv\Scripts\python.exe -m scripts.graph_login
```

MSAL cache 会以 `.msal_token_cache.json` 保存在本机，并被 Git 忽略。每次读取前都会验证 Windows DACL：禁止继承，且只能给当前 SID 与 `SYSTEM` Full Control；不安全的旧 cache 或 fallback cache 会被拒绝。更新时先写临时文件并 flush，设好 ACL 后再原子替换。Access token 到期后会静默续期；撤销授权、账号安全变更、长期不用或删除 cache 后，需要重新登录。

#### 搜索、视觉、生图与简报

- `WEBIQ_API_KEY` 用于通用搜索、购物查询和壁纸图片搜索。
- `AZURE_OPENAI_ENDPOINT` 与 `AZURE_OPENAI_CHAT_DEPLOYMENT` 用于摄像头画面分析和新闻简报。
- `AZURE_OPENAI_IMAGE_DEPLOYMENT` 用于注册可选的第 25 个生图工具。
- 对仍允许认证 SMTP 的提供方，可显式设置 `MAIL_TRANSPORT=smtp`。

任何可选依赖不可用时都会明确失败，不会变成 Demo 数据。

### 6. 构建 Windows onedir 包与运行 CI 门禁

构建 Windows onedir 可执行包：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec
```

运行 `dist\VoiceLiveAgent\VoiceLiveAgent.exe` 时必须保留完整 `VoiceLiveAgent` 目录，并把本机 `.env` 放在 EXE 同级。不得发布内含凭据的可执行包。

**Done-When：** `dist\VoiceLiveAgent\VoiceLiveAgent.exe --self-check` 退出码为 `0`，并在 `dist\VoiceLiveAgent\self_check.txt` 写入 `SELF_CHECK=PASS`。

运行时会导入 Windows 音频与设备 API，因此确定性 CI 只在 Windows 上执行（详见 [docs/TESTING_CN.md](docs/TESTING_CN.md)）：

```powershell
.\.venv\Scripts\python.exe scripts\audit_public_content.py
.\.venv\Scripts\python.exe scripts\demo_code_validator.py
.\.venv\Scripts\python.exe scripts\validate_evidence.py
.\.venv\Scripts\python.exe scripts\validate_readmes.py
.\.venv\Scripts\python.exe scripts\pre_delivery_check.py
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\pip-audit.exe --local --progress-spinner off --timeout 15
```

CI 不会调用 Azure、打开麦克风/摄像头、发送邮件、更换壁纸或修改电源设置。Live 验证必须由操作人员显式运行 `preflight`、`smoke_tools` 或 GUI。

### 某一步停下来时

| 现象 | 处理方法 |
|---|---|
| `MissingConfig`（`缺少环境变量 <NAME>`） | 确认 `.env` 位于 `app.py` 或打包 EXE 同级，并包含报错点名的配置项 |
| `[FAIL] 30 秒内未收到 session.updated` 或 Voice Live Entra 授权失败 | 核对隔离 `AZURE_CONFIG_DIR` 身份、目标订阅、`Cognitive Services User` 与 `Foundry User` |
| `GraphAuthRequired` 或 Graph 邮件要求重新登录 | 重跑 `.\.venv\Scripts\python.exe -m scripts.graph_login`，核对应用注册、delegated `Mail.Send`、authority 与收件人白名单 |
| `Confirmation token is invalid or expired` 或 `Action arguments changed` | 受保护操作 `120` 秒过期且绑定原参数，请重新发起并在独立轮次明确确认 |
| `未配置 MAIL_ALLOWED_RECIPIENTS` 或收件人被拒绝 | 在 `.env` 的 `MAIL_ALLOWED_RECIPIENTS` 中登记目标邮箱；空白名单会拒绝全部发信 |
| 壁纸下载报 `非公网地址` 或 `重定向超过 5 次` | 壁纸下载拒绝内网/非公网 IP 及超过 `5` 次重定向，请换一个公开图片查询重试 |
| 摄像头不可用或黑屏 | 检查 Windows 相机隐私、物理挡板、其他相机应用，以及 RDP 视频设备重定向 |
| 亮度工具失败 | WMI 亮度只适用于兼容内置屏幕；外接显示器通常需要 DDC/CI |
| RSS 或行情提供方失败 | 查看明确的提供方错误；真实降级提供方也可能被阻断或限流 |
| Windows 电源页面显示旧值 | 关闭并重新打开 Windows 设置；工具响应包含 PowrProf 回读值 |

### 官方来源、许可与安全

- [Voice Live API Overview](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live)
- [How to use the Voice Live API](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live-how-to)
- [Voice Live 支持区域](https://learn.microsoft.com/azure/ai-services/speech-service/regions?tabs=voice-live#regions)
- [Voice Live 官方样例](https://github.com/microsoft-foundry/voicelive-samples)
- [Azure OpenAI Realtime audio](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/realtime-audio)
- [Microsoft Graph `user: sendMail`](https://learn.microsoft.com/graph/api/user-sendmail)
- [Microsoft identity platform refresh tokens](https://learn.microsoft.com/entra/identity-platform/refresh-tokens)

本项目使用 [MIT License](LICENSE)。启用摄像头、设备控制或邮件前请先阅读 [SECURITY.md](SECURITY.md)，公开与排除边界见 [PUBLIC-MANIFEST.md](PUBLIC-MANIFEST.md)，提交修改前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，问题反馈见 [SUPPORT.md](SUPPORT.md)。
