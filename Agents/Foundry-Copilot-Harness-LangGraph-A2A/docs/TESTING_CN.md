# 测试说明：每个脚本做什么，离线测试查什么

[English](TESTING.md) · 返回 [README](../README_CN.md)

## 脚本

| 脚本 | 做什么 | 是否调用 Azure |
|---|---|---|
| [`infra/up.ps1`](../infra/up.ps1) | 1 预检：Azure CLI 和 Bicep、登录账号、资源提供程序、两个模型在该区域是否以 Global Standard 提供、订阅列出配额时是否够用、Python 3.10 及以上；2 资源组；3 不含应用的 `main.bicep`；4 对 `agent/` 执行 `az acr build`，镜像标签取这些文件的哈希；5 含应用和 RemoteA2A 连接的 `main.bicep`；6 从外部取 agent card，并确认不带 key 返回 HTTP 401；7 为 `tools/` 建 Python 环境，执行 `tools/harness.py create`。写出 `outputs.json` 和记录每一步状态的回执 `up-<时间>.json` | 是，创建资源 |
| [`infra/verify.ps1`](../infra/verify.ps1) | 从外部检查 A2A 端点（agent card、不带 key 返回 HTTP 401、带 key 发一次 `SendMessage`），再用 `tools/harness.py ask` 跑一轮 harness，并用 `tools/harness.py check` 核对。写出 `verify-<时间>.json`；全部检查通过时退出码才为 0 | 是：调用 FX Desk 一次、harness 一轮，token 计费 |
| [`infra/down.ps1`](../infra/down.ps1) | 要求输入资源组名确认（`-Yes` 跳过），删除资源组，清除软删除状态的 Foundry 资源，确认没有残留，删除 key 文件。写出 `down-<时间>.json` | 是，删除资源 |
| [`tools/harness.py`](../tools/harness.py) `create` | 创建 harness agent 的一个版本：`PromptAgentDefinition` 带 `MicrosoftCopilotHarness()`、指令和指向项目连接的 `A2ATool`（A2A 1.0） | 是 |
| `tools/harness.py ask` | 新建一个 conversation，经 agent endpoint 以流式方式发一个问题；打印每个事件及其时间，保存最终响应 | 是 |
| `tools/harness.py check` | 对保存的响应做下表六项检查；带 `--app` 和 `--resource-group` 时，用 `az containerapp logs show` 读取容器的控制台日志 | 只读 |

`tools/harness.py check` 的检查项，回执里每项为 `PASS` 或 `FAIL`：

| 检查项 | 通过条件 |
|---|---|
| harness response completed | 响应的 `status` 为 `completed` |
| harness called FX Desk through the A2A tool | 至少一个名为 `<connection>___SendMessage` 的 `mcp_call` 项完成且没有报错 |
| FX Desk answered with a rate date | FX Desk 的回答（这次调用的 `output`）里有日期 |
| file printed with USD and CNY rows | 最终回答或某次 shell 输出里有含 USD 和 CNY 两行的 `currency,rate,amount,rate_date` 表 |
| every rate, amount and date in the file comes from the A2A answer | 这两行的每个汇率和金额都等于 FX Desk 回答里的某个数字（忽略千分位），每个日期都在它的回答里 |
| the container logged the same A2A call | `server.py` 写的某条日志记录里，问题等于 harness 发出的消息，回答等于 FX Desk 返回的内容（日志只保留前 500 和前 800 个字符） |

所有脚本都用 Azure CLI 登录：`az` 本身，以及 `tools/harness.py` 里的 `AzureCliCredential`。没有脚本读取模型 key；唯一的 key 是 `up.ps1` 生成的 A2A key。

## 离线测试

### 标准库测试套件（无需额外安装包）

```powershell
python -m unittest discover -s tests -v
```

预期结果：`Ran 16 tests in <n>s`、`OK`。不联网，不需要登录，不需要第三方包。

`tests/test_offline.py` 运行三个测试类：

| 测试类 | 测试数 | 检查内容 |
|---|---|---|
| `TestHarnessChecks` | 9 | 用 `verify.ps1` 保存的响应和容器日志（[`tests/data/`](../tests/data)）验证 `tools/harness.py` 的核对逻辑：六项检查全过、`mcp_call` 提取、篡改汇率恰好失败一项、无 A2A 调用或调用失败时失败、不匹配日志失败、无日志跳过日志项、千分位和中文紧邻日期解析、回答省略 CSV 表时回退到 shell 输出 |
| `TestEvidenceParity` | 4 | 核对 `results/showcase_run.json` 中的算术一致性（欧元换算、4 次 `gpt-5.5` 合计 13.18 s、LangGraph 之外 256 ms、60,355 + 675 = 61,030 token）；核对引用数值同时出现在 `README.md` 和 `README_CN.md`；核对 `images/SOURCES.json` 所列全部图片存在且 SHA-256 一致；核对 `tests/data/container_log.txt` 与 `verify_turn` 一致 |
| `TestCodeAndTemplateStructure` | 3 | 用 AST 检查 `agent/server.py`（`BearerKeyMiddleware`、`LangGraphExecutor`、`build_agent_card`、`build_app`、`PUBLIC_PATHS`）与 `agent/graph.py`（`get_reference_rates`、`convert_amount`、`build_model`、`build_graph`），并核对 `infra/main.bicep`（`disableLocalAuth: true`、`RemoteA2A`、`CustomKeys`、8080 端口、内置角色 ID） |

### 完整 pytest 套件（含 A2A 服务端接线）

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r agent/requirements.txt pytest
python -m pytest -q tests
```

预期结果：`30 passed`（下方 14 项 pytest 测试加上述 16 项 unittest 测试；未安装 `agent/requirements.txt` 时，`tests/test_server.py` 会自动跳过）。不联网，不需要登录。

| 测试文件 | 测试数 | 检查内容 |
|---|---|---|
| [`tests/test_server.py`](../tests/test_server.py) | 5 | 用 `agent/` 里真实的 Starlette 应用、a2a-sdk 请求处理器、Bearer key 中间件和 LangGraph 图，只把 gpt-4.1-mini 换成按脚本回复的模型、把汇率 API 换成桩：agent card 公开，声明 A2A 1.0 和 JSON-RPC；不带 key 或 key 错误的消息返回 HTTP 401，且什么都不运行（2 个测试）；带 key 的消息会对桩 API 运行真实的 `convert_amount` 工具，返回带请求 `contextId` 的回答，并写一条 `a2a_call` 日志；同一 `contextId` 的两条消息共用一个 LangGraph thread |
| [`tests/test_harness_checks.py`](../tests/test_harness_checks.py) | 9 | 用 `verify.ps1` 保存的一份 harness 响应和容器日志（[`tests/data/`](../tests/data)，只保留检查要读的字段）检查 `tools/harness.py` 的核对逻辑：六项检查在这份数据上全部通过；A2A 调用从 `mcp_call` 项里读出；FX Desk 从未给过的汇率恰好让一项检查失败；没有 A2A 调用或调用失败时检查失败；另一次调用的日志记录不算数；没有日志记录时不做日志检查；回答里省略表格时，从 shell 输出里找到文件的行；带千分位的数字和紧跟在中文后面的日期都能找到 |

测试证明不了的：Microsoft Foundry 和模型的任何行为。测试只检查 FX Desk 服务端和图的接线，以及核对逻辑本身；服务的实际行为由 `verify.ps1` 对真实部署来检查。

## 没有测过的情况

- 对真实部署运行 `infra/down.ps1`。
- macOS 和 Linux；脚本只在 Windows 11 上用 PowerShell 7.7.0 运行过。
- 其他模型：harness agent 只用过 gpt-5.5，FX Desk 只用过 gpt-4.1-mini。
- 一个 conversation 里连续多轮，以及这时 harness 是否沿用同一个 A2A `contextId`；一轮里多次 A2A 调用。
- 负载：多个 conversation 同时进行，或大量调用 FX Desk。
