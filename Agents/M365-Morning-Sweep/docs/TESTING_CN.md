# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明 `Agents/M365-Morning-Sweep` 中每项检查证明了什么、如何在不依赖 M365 或 Azure 凭据的情况下运行离线测试，以及本公开目录未覆盖的验证范围。

## 两类检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.10+ 标准库（无需 `msal`、`morning_sweep.py` 或网络） | `live_server.py` 语法解析正常且保留了默认常量、13 个路由分支和内嵌回退 HTML；`get_data_hash`、`_delegated_scopes`、`_channel_model`、配置持久化以及 Basic Auth、POST 大小上限和非交互报错路径符合文档说明；5 张认证截图均为有效 PNG/JPEG 文件头；README 中的关键数字与 `live_server.py`、`docs/EXPLANATION.md` 一致 | 线上 Microsoft Graph、Entra ID 或 Azure OpenAI 请求一定成功，或私有配套模块联调正常 |
| 线上 Graph 冒烟测试 | `python morning_sweep.py --login --smoke-test --hours 24` | 配套私有仓库（`david-xinyuwei/M365-Morning-Sweep`）、`requirements.txt`、Entra ID 应用注册以及 M365 或个人微软账号 | 交互式设备码登录与 Graph 读取通路可用，并仅输出计数、不打印邮件正文 | Azure OpenAI 简报质量、Cosmos DB 持久化或 Foundry IQ 检索效果 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

`tests/test_offline.py` 中的 24 项测试不发起任何网络请求，也不依赖第三方 Python 包。为了在不改动工作区的前提下直接执行 `live_server.py` 里的辅助函数和 HTTP 处理逻辑，测试加载器会用内存 stub 临时替代 `msal` 和 `morning_sweep`，在模块顶层 `os.chdir` 后恢复当前目录，将 `.m365_connection.json` 重定向到临时目录，并通过 `io.BytesIO` 直接驱动 `Handler.do_GET` 与 `Handler.do_POST`，不监听本地端口。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TestLiveServerAstAndConstants` | 4 | `live_server.py` 可被 `ast.parse` 正常解析，且包含全部 14 个顶层函数与 `Handler` 方法；源码中的默认常量（`PORT=8088`、`AUTH_USER=admin`、`AUTH_PASS=changeme`、`POLL_INTERVAL=15`、`EMAIL_HOURS=168`、`MAX_POST_BODY=1048576`、消费租户 `9188040d-6c67-4c5b-b112-36a304b66dad`、刷新范围 `1..720`、`2025-04-01-preview`、`max_completion_tokens=500`、HTTP `202`）、13 个路由分支、`public_paths` 以及内嵌 `DASHBOARD_HTML`（`10000` ms 轮询）均与源码一致 |
| `TestPureHelpersAndAuthProfiles` | 8 | `get_data_hash` 具有确定性，能感知邮件主题与聊天 `lastMessagePreview` 前 50 个字符的变化、忽略第 50 个字符之后的改动，并在缺少预览时回退到聊天 `id`；`_delegated_scopes` 在 `personal` 下返回 6 个 scope 且不含 `Chat.Read`（即使传入 `enable_teams=True`），在 `enterprise` 下返回 7 个（`enable_teams=False` 时降为 6 个）；`_channel_model` 在个人模式下将 `teams` 标为不可用；`_apply_m365_runtime_config` 与 `_persist_m365_expected_account` 在临时目录中正确写入与清除 `.m365_connection.json`；`_current_m365_status` 能区分 `disconnected` 与 `app_only`；无缓存时 `_select_m365_account` 和 `_disconnect_m365_account` 行为正确 |
| `TestHttpHandlersOffline` | 9 | `GET /api/health` 公开可访问且状态可从 `warming_up` 切换为 `ok`；`GET /api/schema` 公开可访问并列出全部 13 个端点（2 个公开、11 个 Basic Auth，含 `POST /api/m365/select`）及核心数据字段；受保护的 GET/POST 路由在缺认证或密码错误时返回 HTTP 401 及 `Basic realm="Morning Sweep"`；有效 Basic Auth 访问 `/` 时返回内嵌 `DASHBOARD_HTML`；`POST /api/m365/connect/start` 在 `app-only` 下返回 `admin_configuration_required`、5 个环境变量和 4 项应用权限，并对非法 profile、缺失 `CLIENT_ID` 或无效邮箱返回 HTTP 400；`POST /api/send-mail` 校验 `MAX_POST_BODY` 上限及必填字段（`to`、`subject`、`body`）；无令牌缓存时 `_get_graph_token_for_web_action` 直接返回错误、不触发交互登录；未知 `connect/status` ID 返回 HTTP 404 |
| `TestAssetsAndEvidenceParity` | 3 | `images/graph-auth-flow/` 下 5 张截图均存在且具备合法 PNG 或 JPEG 文件头（其中 `01` 与 `02` 虽为 `.png` 扩展名，实际字节为 JPEG；`04`、`05`、`06` 为 PNG）；根 README 双语文件与全部 4 个 `docs/` 页面均存在且非空，中文文档页同时链接回 `../README-CN.md` 和 `../README.md`；`README.md` 与 `README-CN.md` 中的关键证据数值与 `live_server.py`、`docs/EXPLANATION.md` 一致 |

## 未在本目录测试的内容

- **线上 Microsoft Graph / Entra ID 流程**：真实的设备码登录、令牌刷新、`/me/messages`、`/me/calendarView`、`/me/chats` 与 `/me/sendMail` 需要真实账号与凭据，最近一次完整记录日期为 `2026-06-01`（见 [`EXPLANATION_CN.md`](EXPLANATION_CN.md)）。
- **私有配套模块**：`morning_sweep.py`、`dashboard.html`、`data_layer.py` 和 `setup_infra.py` 位于私有仓库 [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep)，不在本离线测试的执行范围内。
- **Azure OpenAI、AI Search、Cosmos DB 与 Foundry IQ**：`POST /api/optimize-draft`、`GET /api/insights` 以及后台模型分析在离线测试中不会调用云端服务。
