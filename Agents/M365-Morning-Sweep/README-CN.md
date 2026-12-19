# M365 Morning Sweep：个人微软账号与企业 Microsoft Graph 认证及 Azure OpenAI 实时简报服务

[![Graph API](https://img.shields.io/badge/Microsoft_Graph-%E4%B8%AA%E4%BA%BAMSA%20%2B%20%E4%BC%81%E4%B8%9A%20%2B%20SP-0078D4)](#实现效果)
[![运行时](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C%E6%97%B6-Python%203.10%2B%20%C2%B7%20Azure%20OpenAI-0078D4)](#操作步骤)
[![验证日期](https://img.shields.io/badge/%E9%AA%8C%E8%AF%81%E6%97%A5%E6%9C%9F-2026--06--01-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-24%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

团队或个人想用 Azure OpenAI 整理 Microsoft 365 邮件、日历、Teams 聊天和联系人时，经常遇到三种情况：没有 Copilot for M365 许可、个人 Outlook.com 账号没有租户管理员、或者应用需要自定义的 JSON 结构和桌面仪表盘。本目录记录了直接走 Microsoft Graph API 的认证路径和实测边界，并包含公开的实时仪表盘服务端 [`live_server.py`](live_server.py)（完整采集脚本和富前端页面在私有仓库 [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) 中）。本文回答 4 个问题：

1. 个人 Microsoft 账号（Outlook.com、Hotmail 或 Live）能不能在不经过租户管理员同意的情况下登录 Microsoft Graph？哪些端点和渠道可用？
2. 同一个服务端如何在个人微软账号、企业委派和 App-only Service Principal 3 种认证模式之间切换，同时不在浏览器里输入密钥？
3. `live_server.py` 如何在不引入 Web 框架的情况下提供实时仪表盘，并避免重复调用 Azure OpenAI？
4. 服务端暴露了哪些结构化简报字段、人设草稿改写、邮件发送和可选 Azure 数据层能力？

4 个问题的答案在[实现效果](#实现效果)。完整架构图、仪表盘功能拆解、Entra ID 配置和环境变量清单见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)，离线测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)，完整界面的端到端演示见下方录屏。要在本目录运行离线测试，或结合配套私有仓库复现线上部署，按[操作步骤](#操作步骤)执行。

https://github.com/user-attachments/assets/b1e512de-10fe-458b-863d-4edbbc043288

视频里展示的是作者录制的仪表盘操作（1 分 21 秒，无声）。开头连接的是 Microsoft Entra ID 租户里的工作账号，简报里有 Teams 聊天；随后用 Connect M365 向导，经设备码页面和 Microsoft 登录加入一个个人 Outlook.com 账号，向导把这个账号的 Microsoft Teams 渠道标为不可用。途中还演示了 Briefing、Insights、Drafts & History 三个标签页和 Compact Launcher。画面中的灰色块遮住了账号地址、浏览器地址栏、账号安全事项里的应用名和登录地点，以及一条桌面通知。

<img src="images/graph-auth-flow/01-device-code-enter-code.png" width="900" alt="microsoft.com/link 上的 Microsoft 设备码登录页面，显示 Enter code 输入框，用户在此输入命令行或 Connect M365 向导给出的设备码。">

图里展示的是个人微软账号设备码登录的第 1 步：用户在 `microsoft.com/link` 输入面向 `consumers` authority 签发的设备码，全程无需填写租户 ID。这是作者在 2026-06-01 验证时截取的实测图。

开始之前要知道 4 点：

- **验证日期与未记录项。** Microsoft Graph 实测、OpenID 元数据核验以及 M365 Personal/Family 定价均记录于 2026-06-01；当时使用的 Azure 区域、操作系统版本、Python 修订版号和各步骤线上耗时均未记录，且 2026-06-01 之后微软定价或接口行为可能已变化。
- **公开文件与私有仓库边界。** 本公开目录包含 [`live_server.py`](live_server.py)、[`images/graph-auth-flow/`](images/graph-auth-flow/) 下的 5 张脱敏截图，以及 [`tests/test_offline.py`](tests/test_offline.py) 中的 24 项离线单元测试。配套模块（`morning_sweep.py`、`dashboard.html`、`data_layer.py`、`setup_infra.py`、`requirements.txt`、`.env.example`）位于私有仓库 [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep)（可通过 [issues 申请访问](https://github.com/david-xinyuwei/david-share/issues)）；仅在本公开目录单独运行 `live_server.py` 会报 `ModuleNotFoundError`。
- **方案定位。** 本项目是可编程的 Microsoft Graph API 补充与回退路径，不是 Microsoft 365 Copilot 或 WorkIQ 的替代品。
- **预览 API 与默认凭据。** `live_server.py` 默认使用 Azure OpenAI API 版本 `2025-04-01-preview`（截至 2026-06-01 为预览版）、模型部署 `gpt-4o` 以及 Basic Auth 默认账密 `admin` / `changeme`；将 8088 端口暴露到本机之外前必须修改 `DASHBOARD_PASSWORD`。

## 实现效果

按工作的先后顺序，4 个结果：

1. [个人微软账号无需管理员同意即可完成 Graph 设备码认证](#结果-1个人微软账号无需管理员同意即可完成-graph-设备码认证)：2026-06-01 在真实 Outlook.com 账号上通过 `consumers`（共享消费租户 `9188040d-6c67-4c5b-b112-36a304b66dad`）验证通过，`/me` 返回 HTTP 200，`/me/messages` 返回 5 封邮件，`/me/calendarView` 返回 0 个当前事件，覆盖 6 项委派权限和 4 个渠道中的 3 个（Teams 返回 HTTP 403；设备码有效期 15 分钟）。
2. [一套代码切换 3 种认证模式且不在浏览器中输入密钥](#结果-2一套代码切换-3-种认证模式且不在浏览器中输入密钥)：`live_server.py` 仅靠切换 authority URL 就能在 6 项权限（`personal`）与 7 项权限（`enterprise`，增加 `Chat.Read`）间切换，覆盖免费 Outlook.com、M365 Personal（99.99 USD/年）和 M365 Family（129.99 USD/年）；`app-only` 模式返回 5 个服务端环境变量和 4 项应用权限，不在浏览器里收集密钥。
3. [live_server.py 提供 13 个 REST 端点并结合 MD5 门控轮询与 Basic Auth](#结果-3live_serverpy-提供-13-个-rest-端点并结合-md5-门控轮询与-basic-auth)：1,192 行纯标准库服务端监听 8088 端口，暴露 2 个公开端点（`/api/health`、`/api/schema`）和 11 个 Basic Auth 保护端点，每 15 秒轮询 Graph（默认回溯 168 小时，支持 1 到 720 小时），限制 POST 请求体不超过 1,048,576 字节（1 MB），回退 HTML 每 10 秒（`10,000` ms）轮询 `/api/data`。
4. [结构化简报字段、人设草稿改写、Graph sendMail 与可选数据层](#结果-4结构化简报字段人设草稿改写graph-sendmail-与可选数据层)：`/api/schema` 定义 7 组核心简报结构，`POST /api/optimize-draft` 支持 4 种沟通风格改写（`gpt-4o`、`max_completion_tokens=500`、API `2025-04-01-preview`），`POST /api/send-mail` 调用 Graph `/me/sendMail`（HTTP 202 成功、30 秒超时，前端支持单附件最大 3 MB），`/api/insights` 读取最近 20 条 Cosmos DB 分析历史并可搭配 3,072 维 AI Search 索引。

数据来源：结果 1 与个人账号定价来自 2026-06-01 对真实 Outlook.com 账号的实测、Microsoft identity platform OpenID 元数据、Microsoft Learn 文档以及 [`images/graph-auth-flow/`](images/graph-auth-flow/) 中的 5 张脱敏截图，详细说明见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。结果 2 到结果 4 直接出自 [`live_server.py`](live_server.py)，并由 [`tests/test_offline.py`](tests/test_offline.py) 的 24 项离线单元测试核对（覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。

### 结果 1：个人微软账号无需管理员同意即可完成 Graph 设备码认证

<img src="images/graph-auth-flow/05-personal-account-consent-real-redacted.png" width="420" alt="脱敏后的真实 Outlook.com Microsoft Graph 授权同意页面，列出 Mail.Read、Calendars.Read、Contacts.Read、People.Read、User.Read 和 offline access 委派权限及 Deny/Accept 按钮。">

<img src="images/graph-auth-flow/06-personal-account-all-done-redacted.png" width="900" alt="完成个人微软账号设备码登录后的 Microsoft 确认页：标题 All done!，正文说已登录 sample Graph API app。">

两张图均为 2026-06-01 Outlook.com 实测的脱敏截图（完整 5 步见 [`images/graph-auth-flow/`](images/graph-auth-flow/)）。每个个人微软账号底层都归属微软共享消费租户 `9188040d-6c67-4c5b-b112-36a304b66dad`；MSAL 将 `consumers` 展开为 `https://login.microsoftonline.com/consumers`，终端用户点击同意即可生效，不需要租户管理员审批。

| 验证项（2026-06-01） | 实测结果 | 来源 |
|---|---|---|
| OpenID 元数据（`consumers`） | 返回 issuer `https://login.microsoftonline.com/9188040d-6c67-4c5b-b112-36a304b66dad/v2.0` | Microsoft identity platform OpenID 元数据，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |
| 设备码有效期与租户参数 | 支持 `/common`、`/consumers`、`/organizations` 或租户 GUID；用户码默认 15 分钟过期 | [Microsoft Learn — device code flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code) |
| Outlook.com 实时 Graph 读取 | `/me` 返回 HTTP 200，`/me/messages` 返回 5 封邮件，`/me/calendarView` 返回 0 个当前事件 | 2026-06-01 实测，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |
| 个人委派权限与渠道 | 6 项权限（`User.Read`、`Mail.Read`、`Mail.Send`、`Calendars.Read`、`Contacts.Read`、`People.Read`）；4 个渠道中 3 个可用（`Mail`、`Calendar`、`People`）；`Teams` 关闭，因为消费账号调用 `/me/chats` 会返回 HTTP 403 | [`live_server.py`](live_server.py)，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |
| 个人 MSA 上使用 ROPC（账号密码直登） | MSAL Python 报错 `Unable to find wstrust endpoint from MEX`，不可用；必须使用设备码、授权码或交互式登录 | 2026-06-01 实测，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |
| 用 Gmail 别名登录个人 MSA | `/me` 返回 HTTP 200，但 `emails_count=0`，因为 Graph 只读取微软消费邮箱，不读取 Gmail 收件箱 | [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |

文档记录的个人微软账号 `--smoke-test` 预期输出形态（仅打印计数，不输出邮件主题和正文）：

```json
{
    "auth_profile": "personal",
    "authority_tenant": "consumers",
    "teams_enabled": false,
    "scopes": ["User.Read", "Mail.Read", "Mail.Send", "Calendars.Read", "Contacts.Read", "People.Read"],
    "profile_ok": true,
    "emails_count": 5,
    "calendar_count": 3,
    "chats_count": 0,
    "people_count": 5,
    "result": "PASS"
}
```

### 结果 2：一套代码切换 3 种认证模式且不在浏览器中输入密钥

在 [`live_server.py`](live_server.py) 中，个人委派与企业委派之间只差 authority URL（`consumers` 对比 `organizations` 或 `<tenant_id>`）和是否请求 `Chat.Read`；后续 Graph 端点（`/me/messages`、`/me/calendarView`、`/me/people`）完全一致。免费和付费个人微软账号共用 `consumers` authority，代码零改动（定价于 2026-06-01 查自 [Microsoft 365 Personal 定价](https://www.microsoft.com/en-us/microsoft-365/buy/microsoft-365) 和 [Graph 认证 tenant 参数](https://learn.microsoft.com/en-us/graph/auth-v2-user)）。

| 模式或账号类型 | Authority | 权限集合 | 可用渠道 | 浏览器密钥与说明 |
|---|---|---|---|---|
| `personal` — 免费 Outlook.com / Hotmail / Live（免费，5 GB OneDrive） | `consumers` | 6 项委派权限（不含 `Chat.Read`） | 4 个中的 3 个（`Mail`、`Calendar`、`People`；`Teams` 关闭） | 仅需用户本人同意，无租户 ID 输入框；应用注册的 `signInAudience` 必须支持个人账号（[受支持账号说明](https://learn.microsoft.com/en-us/entra/identity-platform/supported-accounts-validation)） |
| `personal` — M365 Personal（99.99 USD/年，1 TB）/ M365 Family（129.99 USD/年，1 TB/人） | `consumers` | 与免费 MSA 同一套身份路径，代码零改动 | 邮件、日历、联系人；订阅用户另含个人版 Teams | 截至 2026-06-01 的定价；`live_server.py` 在 `profile="personal"` 下固定不请求 `Chat.Read` |
| `enterprise` — 工作或学校 M365 | `organizations` 或 `<tenant_id>` | 7 项委派权限（含 `Chat.Read`；设 `enable_teams=false` 时为 6 项） | 4 个全开（`Mail`、`Calendar`、`Teams`、`People`） | 终端用户或租户管理员同意；`Chat.Read` 最常触发管理员审批 |
| `app-only` — Service Principal | `<SP_TENANT>` | 4 项应用权限（`Mail.Read`、`Calendars.Read`、`User.Read.All`、`Chat.Read.All`） | 按应用权限读取目标用户邮箱、日历、聊天 | 返回 `admin_configuration_required` 与 5 个环境变量（`USE_SP_AUTH=true`、`SP_TENANT`、`SP_CLIENT_ID`、`SP_CLIENT_SECRET`、`SP_TARGET_USER`），绝不在浏览器输入密钥 |

服务端在枚举已缓存的委派账号时，最多检查 4 个 authority（`consumers`、`organizations`、`AUTHORITY_TENANT`、`TENANT_ID`），当 `realm` 为 `consumers` 或 `9188040d-6c67-4c5b-b112-36a304b66dad` 时归类为 `personal`，把运行配置持久化到 `.m365_connection.json`，并通过 `POST /api/m365/select` 与 `POST /api/m365/disconnect` 按账号切换或解绑，不影响浏览器里的微软全局登录态。

### 结果 3：live_server.py 提供 13 个 REST 端点并结合 MD5 门控轮询与 Basic Auth

[`live_server.py`](live_server.py)（1,192 行）基于 Python 标准库 `http.server.ThreadingHTTPServer`（默认端口 `8088`，Basic Auth 默认 `admin` / `changeme`，realm 为 `Morning Sweep`）。后台线程每 `15` 秒轮询一次 Graph（默认回溯 `EMAIL_HOURS=168` 小时即 7 天，`/api/refresh` 允许 `1` 到 `720` 小时），用 `get_data_hash` 对邮件主题列表及每个聊天的 `lastMessagePreview` 时间戳和前 `50` 个字符（无预览时回退到聊天 `id`）计算 MD5 摘要，仅在摘要变化时异步调用 Azure OpenAI。所有 POST 接口校验 `0 < Content-Length <= 1,048,576` 字节（`1` MB）。当同目录缺少 `dashboard.html` 时，`GET /` 返回内嵌 `DASHBOARD_HTML`，每 `10` 秒（`10,000` ms，通过 `setInterval`）轮询 `/api/data`（注：文件顶部注释写了 SSE，而实际内嵌回退页面采用定时轮询）。

| 端点 | 方法 | 认证 | 在 `live_server.py` 中的实际行为 |
|---|---|---|---|
| `/`（含 `/dashboard.html`、`/morning_sweep_dashboard.html`） | GET | Basic Auth | 存在 `dashboard.html` 时注入 `window.__M365_DEFAULTS__` 返回，否则回退到内嵌 `DASHBOARD_HTML` |
| `/api/data` | GET | Basic Auth | 加锁返回当前 `current_data` JSON |
| `/api/health` | GET | 公开 | 返回 `status`（`warming_up` 或 `ok`）、`email_hours`、`poll_interval`、`emails_count`、`contacts_count`、`uptime_check` |
| `/api/schema` | GET | 公开 | 返回全部 13 个 API 端点说明及完整 JSON 数据结构 |
| `/api/insights` | GET | Basic Auth | 查询 Cosmos DB `analyses`（最新 20 条）和 `profiles` 容器 |
| `/api/m365/status` | GET | Basic Auth | 返回当前 profile、authority、缓存账号列表、`connection_state` 及 4 个渠道状态 |
| `/api/m365/connect/start` | POST | Basic Auth | 为 `personal` / `enterprise` 发起设备码流程，或为 `app-only` 返回管理员配置要求 |
| `/api/m365/connect/status` | GET | Basic Auth | 轮询待完成的设备码流程状态（`pending`、`connected`、`expired`、`failed` 或 HTTP 404 `not_found`） |
| `/api/m365/select` | POST | Basic Auth | 切换当前使用的已缓存账号、写回 `.m365_connection.json`、清空哈希并触发立即刷新（原 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 的 12 行表格漏列了此端点） |
| `/api/m365/disconnect` | POST | Basic Auth | 从 MSAL 缓存移除指定账号（省略 `username` 时移除全部） |
| `/api/send-mail` | POST | Basic Auth | 校验 `to`、`subject`、`body`，静默获取 Graph 令牌并向 `/me/sendMail` 或 `/users/{SP_TARGET_USER}/sendMail` 发送邮件 |
| `/api/optimize-draft` | POST | Basic Auth | 调用 Azure OpenAI（`gpt-4o`）按收件人沟通风格改写草稿 |
| `/api/refresh` | POST | Basic Auth | 可选更新 `EMAIL_HOURS`（`1` 到 `720`），清空 `last_hash` 并启动异步 Graph + LLM 刷新 |

### 结果 4：结构化简报字段、人设草稿改写、Graph sendMail 与可选数据层

| 能力 | 端点或模块 | 配置参数与边界 | 来源 |
|---|---|---|---|
| 结构化简报 JSON | `GET /api/schema`、`run_analysis` | 7 组核心输出字段（`priority_emails`、含 `P0`/`P1`/`P2` 的 `action_items`、`cross_check_insights`、`contact_profiles`、`relationship_network`、`draft_replies`，外加 `greeting` 与 `_meta` token 统计；完整 Agent 另含 `today_schedule`）；`recent_chats` 每个聊天最多保留 10 条去 HTML 标签后的消息，单条截断为 200 字符 | [`live_server.py`](live_server.py)，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |
| 人设草稿改写 | `POST /api/optimize-draft` | 支持 4 种沟通风格（`direct`、`formal`、`detail-oriented`、`casual`），默认模型 `gpt-4o`、API 版本 `2025-04-01-preview`、`temperature=0.5`、`max_completion_tokens=500` | [`live_server.py`](live_server.py) |
| 带附件发送邮件 | `POST /api/send-mail` | 仅用静默缓存委派令牌或 SP 凭据（绝不触发交互登录）；请求 Graph `/me/sendMail` 或 `/users/{SP_TARGET_USER}/sendMail`，HTTP `202` 判定成功，超时 `30` 秒；支持 base64 `fileAttachment`（前端文档标注单文件上限 `3` MB，服务端 POST 请求体上限 `1` MB） | [`live_server.py`](live_server.py)，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |
| 可选 Azure 数据层 | `GET /api/insights`、`setup_infra.py`（`USE_DATA_LAYER=true`） | Cosmos DB 数据库 `morning_sweep`（`analyses` 返回最新 20 条，`profiles` 记录联系人画像）；Azure AI Search `emails` 与 `chats` 索引（`text-embedding-3-large`，HNSW `3,072` 维）；Foundry IQ Knowledge Base `morning-sweep-kb` | [`live_server.py`](live_server.py)，[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) |

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 在一个真实 Outlook.com 账号上实测 Microsoft Graph 登录与读取，2026-06-01（`consumers` 设备码、`/me`、`/me/messages`、`/me/calendarView`；结果 1；第 2 步用 `--smoke-test` 做的就是这项检查） | 未记录（机器、操作系统版本和 Python 修订版号都没有记录） | 未记录 | 不产生 Azure 费用：只调用了 Microsoft Graph 和微软登录接口 |
| 调用 Azure OpenAI 生成命令行简报（第 3 步） | 本机，配合私有仓库；Azure OpenAI 默认部署 `gpt-4o`，区域未记录 | 未记录 | 未计算：Azure OpenAI 调用要付费，本目录没有记录 token 数、部署类型和价格 |
| 实时仪表盘服务（第 4 步） | 本机，配合私有仓库，`http://localhost:8088` | 未记录 | 未计算：只有轮询到的 Graph 数据变化时才调用 Azure OpenAI（结果 3）；没有记录 token 数和价格 |
| 可选的 Azure 数据层：AI Search 索引、Cosmos DB 容器和 Foundry IQ 知识库（第 5 步） | 本机，配合私有仓库，连接 Azure AI Search、Azure Cosmos DB 和 Foundry IQ；SKU 和区域未记录 | 未记录 | 未计算：没有用虚拟机；AI Search、Cosmos DB 和 `text-embedding-3-large` 调用各按自己的计量方式计费，本目录没有记录价格 |
| 第 1 步的 24 项离线测试，不含克隆 | 本机，只用 Python 标准库；实测环境是 Windows 11 和 Python 3.13.17 | 2 秒以内：2026-12-08 跑了 3 次，每次 0.89 到 1.16 s，含 Python 启动时间；unittest 报告 0.56 到 0.71 s | 不产生 Azure 费用 |

数据来源：[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 记录了 2026-06-01 实测的结果和日期，没有记录用了多长时间；[目的](#目的)下的说明也写明各步骤的线上耗时没有记录；本目录没有文件记录第 2 步到第 5 步的耗时。离线测试的耗时来自 2026-12-08 运行 3 次 `python -m unittest discover -s tests`，用 PowerShell 的 `Measure-Command` 计时。没有哪个阶段用到 Azure 虚拟机，所以 Azure Retail Prices API（Linux 按需付费，2026-12-08 读取）的目录价都用不上。第 3 步到第 5 步的 Azure OpenAI 调用，以及第 5 步的 Azure AI Search、Azure Cosmos DB 和 Foundry IQ 资源都要付费，本目录没有记录其中任何一项的价格或用量。这些数字不含存储、网络和空闲时间。

## 操作步骤

第 1 步仅用 Python 标准库即可在本公开目录离线执行。第 2 步到第 5 步需要私有仓库 [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) 中的配套脚本以及你自己的 Entra ID 和 Azure OpenAI 资源。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏检出本目录并运行 24 项离线单元测试 | `git sparse-checkout set Agents/M365-Morning-Sweep`、`python -m unittest discover -s tests -v` | 不到 1 分钟 |
| 2 | 本机（配合私有仓库） | 安装依赖、配置 `.env` 并运行 Graph `--smoke-test` | `pip install -r requirements.txt`、`python morning_sweep.py --login --smoke-test --hours 24` | 未记录 |
| 3 | 本机（配合私有仓库） | 运行命令行简报并缓存 MSAL 令牌 | `python morning_sweep.py --login --hours 24` | 未记录 |
| 4 | 本机（配合私有仓库） | 启动监听 8088 端口的实时仪表盘服务 | `python live_server.py` | 未记录 |
| 5（可选） | 本机（配合私有仓库） | 创建 AI Search 索引、Cosmos DB 容器和 Foundry IQ 知识库 | `python setup_infra.py --all` | 未记录 |

前置条件：

- **工具。** Python 3.10+（第 1 步仅依赖标准库；2026-06-01 验证时的 Python 修订版号与操作系统未记录）。
- **配套私有源码仓库（仅第 2 步到第 5 步）。** [`live_server.py`](live_server.py) 会导入 `msal` 和 `morning_sweep`。运行第 2 步到第 5 步前，需通过 [david-share issues](https://github.com/david-xinyuwei/david-share/issues) 申请访问 [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep)，以获取 `morning_sweep.py`、`dashboard.html`、`data_layer.py`、`setup_infra.py`、`requirements.txt` 和 `.env.example`。
- **Microsoft Entra ID 应用注册（第 2 步到第 4 步）。** 个人账号需将 `signInAudience` 设为 `PersonalMicrosoftAccount` 或 `AzureADandPersonalMicrosoftAccount`，配置委派权限 `User.Read`、`Mail.Read`、`Mail.Send`、`Calendars.Read`、`Contacts.Read`、`People.Read`（企业账号另加 `Chat.Read`）。Service Principal 模式需授予应用权限 `Mail.Read`、`Calendars.Read`、`Chat.Read.All`、`User.Read.All` 并完成租户管理员同意。
- **Azure OpenAI 与可选数据层（第 3 步到第 5 步）。** 需具备带聊天补全模型部署的 Azure OpenAI 资源（默认 `gpt-4o`，API 版本 `2025-04-01-preview`）。第 5 步还需 Azure AI Search（`text-embedding-3-large`，3,072 维）、Azure Cosmos DB 与 Foundry IQ 凭据。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/M365-Morning-Sweep
cd Agents/M365-Morning-Sweep

python -m unittest discover -s tests -v
```

最后一条命令不访问任何 M365 或 Azure 接口，运行结束输出：

```text
Ran 24 tests in <n>s

OK
```

### 2. 配置环境变量并验证 Microsoft Graph 认证

在完整的配套私有仓库目录中安装依赖、配置 `.env`，并按目标认证模式运行 `--smoke-test`（仅输出计数，不打印邮件正文）：

```bash
pip install -r requirements.txt
cp .env.example .env

# 个人微软账号（Outlook.com / Hotmail / Live）
export GRAPH_AUTH_PROFILE=personal
export AUTHORITY_TENANT=consumers
export TENANT_ID=
export ENABLE_TEAMS=false
python morning_sweep.py --login --smoke-test --hours 24

# 企业委派模式（工作/学校 M365）
export GRAPH_AUTH_PROFILE=enterprise
export AUTHORITY_TENANT=organizations
export TENANT_ID=your-tenant-id
export ENABLE_TEAMS=true
python morning_sweep.py --login --smoke-test --hours 24

# App-only / Service Principal 模式
export USE_SP_AUTH=true
export SP_TENANT=your-tenant-id
export SP_CLIENT_ID=your-sp-client-id
export SP_CLIENT_SECRET=your-sp-client-secret
export SP_TARGET_USER=user@yourtenant.com
python morning_sweep.py --smoke-test --hours 24
```

预期输出与[结果 1](#结果-1个人微软账号无需管理员同意即可完成-graph-设备码认证)中的 JSON 形态一致，包含 `"profile_ok": true` 和 `"result": "PASS"`。

### 3. 运行命令行简报

```bash
export $(grep -v '^#' .env | xargs)

# 首次运行：交互式设备码登录，令牌缓存在 ~/.morning_sweep_token_cache.json
python morning_sweep.py --login --hours 24

# 后续运行：复用缓存令牌，回溯 48 小时并输出 JSON 文件
python morning_sweep.py --hours 48 -o briefing.json

# 仅拉取 Graph 数据，不调用 Azure OpenAI
python morning_sweep.py --no-ai

# 开启 AI Search + Cosmos DB + Foundry IQ 数据层（回溯 168 小时）
python morning_sweep.py --data-layer --hours 168
```

### 4. 启动实时仪表盘服务

```bash
export $(grep -v '^#' .env | xargs)
python live_server.py
```

配套模块齐全时，`live_server.py` 会在 `http://localhost:8088` 启动，控制台打印如下。`DASHBOARD_PASSWORD` 还是默认值 `changeme`（用户 `admin`）时，会先打印 WARNING 这一行；以后再启动时，`morning_sweep_output.json` 已经存在，最前面还会多一行 `Loaded existing data`：

```text
⚠️  WARNING: DASHBOARD_PASSWORD is set to default. Change it in .env before production use!

============================================================
🌅 Morning Sweep — LIVE Dashboard
   👉 http://localhost:8088
   Poll: every 15s | Azure OpenAI: only on data change
============================================================

🌐 Server running → open http://localhost:8088
   Press Ctrl+C to stop
```

调用 `GET http://localhost:8088/api/health`（免认证）可查看 `status`（首次轮询完成前为 `warming_up`，完成后变为 `ok`），调用 `GET http://localhost:8088/api/schema` 可查看全部 13 个路由。

### 5. 可选：初始化 Azure 数据层

```bash
# 需要 SEARCH_ENDPOINT、SEARCH_KEY、COSMOS_ENDPOINT、COSMOS_KEY
python setup_infra.py --setup
python setup_infra.py --ingest
python setup_infra.py --all
```

### 某一步停下来时

| 看到报错或现象 | 怎么处理 |
|---|---|
| `ModuleNotFoundError: No module named 'morning_sweep'` 或 `'msal'` | 仅在本公开目录运行时只执行第 1 步离线测试；执行第 2 步到第 5 步需先获取私有仓库 [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) 并执行 `pip install -r requirements.txt` |
| 访问 `/` 或 `/api/*` 返回 `401 Unauthorized` | 传入与 `DASHBOARD_USER` / `DASHBOARD_PASSWORD` 一致的 HTTP Basic Auth（默认 `admin` / `changeme`）；只有 `/api/health` 和 `/api/schema` 公开 |
| `Invalid Content-Length (max 1048576)` 或 `Invalid request body` | 确认 POST JSON 请求体非空且不超过 `1,048,576` 字节（`1` MB） |
| `/api/send-mail` 报 `Missing required field: <to\|subject\|body>` | 在 JSON 请求体中补齐非空的 `to`、`subject` 和 `body` 字段 |
| `No cached M365 login found` 或 `Cached M365 token is expired or missing Mail.Send` | 先通过 Connect M365 向导或 `python morning_sweep.py --login` 完成登录（Web 动作绝不主动弹出交互式设备码），并确认已授予 `Mail.Send` 权限 |
| `CLIENT_ID is not configured`、`Enter the email address you want to connect.` 或 `Unsupported M365 connection profile` | 传入合法的 profile（`personal`、`enterprise`、`app-only`），配置 `CLIENT_ID`，并在委派模式下填入含 `@` 的邮箱地址 |
| `Connection flow not found or expired` 或 `Device code expired. Start a new connection.` | 重新调用 `/api/m365/connect/start` 发起设备码流程；Microsoft Entra 设备码默认 15 分钟过期 |
| `/api/m365/select` 报 `Account is not connected in this app` | 先通过 `GET /api/m365/status` 查看已缓存账号，并确保该账号已完成连接 |
| `Unable to find wstrust endpoint from MEX` | 个人 MSA 不可使用 ROPC（账号密码直登）；改用 `AUTHORITY_TENANT=consumers` 的设备码流程 |
| `AADSTS65001` 或 `/me/chats` 返回 HTTP `403` | 个人账号请设 `ENABLE_TEAMS=false` 且不要请求 `Chat.Read`；企业租户请联系租户管理员在 Azure Portal 授予管理员同意 |
| 使用 Gmail 登录别名时 `/me` 返回 HTTP `200` 但 `emails_count=0` | 换用 Outlook.com / Hotmail / Live 邮箱登录；Microsoft Graph 不读取 Gmail 收件箱 |
| Cosmos DB 报 `(Forbidden) Request originated from IP...` | 将客户端 IP 加入 Cosmos DB 防火墙白名单，并同时确保 `publicNetworkAccess` 为 `Enabled` |
| 仪表盘一直停留在 `Loading...` | 检查 `/api/health`；`status: "warming_up"` 表示首次 Graph 轮询尚未完成 |

