# 测试说明：每个脚本做什么，`verify.ps1` 检查什么，离线测试检查什么

[README](../README_CN.md) · [English](TESTING.md)

## 脚本

| 脚本 | 做什么 | 是否调用 Azure |
|---|---|---|
| [`infra/up.ps1`](../infra/up.ps1) | 1 预检：Azure CLI 和 Bicep、登录的账号、资源提供程序、区域是否提供 sandbox group、两个模型是否提供 Global Standard 部署、剩余配额、Python 3.13 或更高版本；2 在状态目录里建 `tools/` 用的 Python 环境；3 资源组；4 `main.bicep`；5 `tools/sbx.py create`、`push`、`install`；6 `tools/sbx.py lock`；7 `tools/sbx.py hello`。写出 `outputs.json` 和回执 `up-<时间>.json`，回执里有每一步的状态 | 是，创建资源；第 7 步调用一次模型 |
| [`infra/verify.ps1`](../infra/verify.ps1) | 执行 `tools/sbx.py verify` 并写出 `verify-<时间>.json`；只有每项检查都通过，退出码才是 0。`-Full` 加上拦截检查和跨过停止的对话检查 | 是：一轮 harness 对话；加 `-Full` 再多四轮，sandbox 停止再恢复一次 |
| [`infra/down.ps1`](../infra/down.ps1) | `-Preview` 列出会删除什么。不加时：要求输入资源组的名字（`-Yes` 跳过这一问），删除资源组，清除软删除的 Foundry 资源，检查没有东西留下。写出 `down-<时间>.json` | 是，删除（加 `-Preview` 时不删除） |
| [`tools/sbx.py`](../tools/sbx.py) `create`、`push`、`install`、`lock`、`hello` | 安装的五个部分：创建 sandbox，或保留 `sandbox.json` 里的那个；上传 `app/` 并在 sandbox 里比对 SHA-256；建 Python 环境、装固定版本的包、启动一次 Copilot 运行时；设置出口策略并读回；用托管标识调用一次模型 | 是，sandbox 数据面 |
| `tools/sbx.py verify`、`ask`、`status`、`egress`、`stop`、`resume`、`delete` | 下面的各项检查；长时间运行的对话里的一轮；sandbox 的状态、端口、策略和对话进程；出口决策日志里的主机；停止、恢复和删除 sandbox | 是，sandbox 数据面；`verify` 和 `ask` 会调用模型 |
| [`tools/sbx.ps1`](../tools/sbx.ps1) | 用某个部署的 Python 环境和状态目录执行 `tools/sbx.py` | 取决于它执行的命令 |
| [`app/run_once.py`](../app/run_once.py) | 在 sandbox 里：`ping` 启动 Copilot 运行时；`hello`、`run` 和 `ask` 向一个新的 harness 会话发一个问题并写出记录 | 从 sandbox 里调用模型 |
| [`app/serve.py`](../app/serve.py) | 在 sandbox 里：一个 harness 会话，监听 `127.0.0.1:8080`，提供 `GET /health` 和 `POST /turn` | 从 sandbox 里调用模型 |

你机器上的脚本都用 Azure CLI 登录：`az` 本身，以及 `tools/sbx.py` 里的 `AzureCliCredential`。sandbox 里的应用用 sandbox group 的托管标识登录。没有脚本读取或写入密钥。

## `infra/verify.ps1` 的检查

每项检查在回执里是 `PASS` 或 `FAIL`。前 14 项每次都执行，后 9 项加 `-Full` 才执行。检查的名称是脚本打印的原文。

| 检查 | 通过的条件 |
|---|---|
| sandbox is running | 平台报告的状态是 `Running`（停止的 sandbox 会先被恢复） |
| no port of the sandbox is open | 平台返回的 sandbox 文档里没有列出任何端口 |
| egress policy: default Deny, only the model endpoint and the listed hosts allowed | 从平台读回的策略默认动作是 `Deny`，`Allow` 规则正好是模型端点和 `-AllowHost` 里的主机 |
| a host that is not on the list is refused from inside the sandbox | 在 sandbox 里用 `curl` 访问 `https://example.com`，打印 HTTP 403 |
| the rates API answers from inside the sandbox | 用 `curl` 访问 Frankfurter API，打印 HTTP 200 |
| the model endpoint is reachable from inside and refuses a call without a token | 不带令牌用 `curl` 访问模型端点，打印 HTTP 401 |
| turn completed without an error | 默认问题的那一轮 harness 对话有回答，没有错误 |
| harness called FX Desk through the in-process tool | 工具 `ask_fx_desk` 执行完成，并且 LangGraph 图是在同一个进程里运行的 |
| FX Desk answered with a rate date | FX Desk 的回答里有日期 |
| the LangGraph graph ran its own rate tool | 图的日志里有 `convert_amount` 或 `get_reference_rates` 的记录 |
| file written in the workspace with USD and CNY rows | 这一轮结束后从工作目录读回的 `mdf_fx.csv` 有表头 `currency,rate,amount,rate_date`，并有 USD 和 CNY 两行 |
| every rate, amount and date in the file comes from FX Desk's answer | 这两行里的每个汇率和金额都等于 FX Desk 回答里的某个数字（忽略千位分隔符），每个日期都是它给出的日期之一 |
| file printed with the shell | 这一轮里有一次 shell 调用执行完成，输出里有这两行 |
| answer states the rate date and the source | harness 的回答里有 FX Desk 的汇率日期，并提到欧洲央行 |
| the harness's own rules refuse the request and the command does not run | `-Full`。要求用 `curl` 访问 `https://example.com` 时，使用 `app/policy.py` 规则的会话至少拒绝了一个权限请求，并且没有 shell 命令执行 |
| with the harness approving every request, the agent's shell command ran | `-Full`。同一个问题发给批准所有权限请求的会话：shell 命令执行完成 |
| the sandbox answered that request with HTTP 403 | `-Full`。命令打印的状态码是 403 |
| the egress decision log lists the request as denied | `-Full`。平台的决策日志里有一条 `example.com` 的被拒记录，而且是提问之前没有的 |
| turn 1 finished and called FX Desk | `-Full`。新对话的第一轮完成，并用了 `ask_fx_desk` |
| sandbox stopped and resumed between the two turns | `-Full`。平台先后报告 `Stopped` 和 `Running`，按控制端的时钟，两者都在第 1 轮的回答和第 2 轮的问题之间 |
| turn 2 was served by the same process | `-Full`。进程号和启动时间与第 1 轮相同，轮次计数加一 |
| turn 2 called no tool | `-Full`。第二轮完成，没有工具调用 |
| turn 2 repeats the USD amount and the rate date of turn 1 | `-Full`。第二个回答里有 FX Desk 的工具在第 1 轮算出的美元金额，以及第一个回答里的汇率日期 |

针对一轮对话的检查是 [`app/checks.py`](../app/checks.py) 里的函数；它们读的是 harness 会话为这一轮写出的记录：工具调用及其结果、模型调用及其 token、权限请求及其决定、LangGraph 图自己的日志。

## 离线测试

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

预期结果：`23 passed`。不需要网络，不需要登录，也不需要 Azure 的包：测试导入的是 `app/policy.py`、`app/checks.py` 和 `tools/sbx.py` 里的纯函数。

| 测试文件 | 测试数 | 检查什么 |
|---|---|---|
| [`tests/test_policy.py`](../tests/test_policy.py) | 5 | 权限规则：只允许工具 `ask_fx_desk`；文件只能在工作目录里，名字前缀相同的旁边目录也在拒绝之列；留在工作目录里的 shell 命令被批准，包括模型用来写文件的 here-document；下载、删除、安装、带网址或离开工作目录的命令被拒绝；其他类型的请求（包括 `url`）一律拒绝 |
| [`tests/test_sbx.py`](../tests/test_sbx.py) | 6 | 控制脚本里的纯函数：放行名单把模型端点放在最前面且不重复；策略内容默认拒绝；状态码和最后一行 JSON 的解析；`run_once.py` 的命令行；以及 `continuity`，它区分接着进行的对话、新对话、回到旧状态的对话，和不是这台机器开始的对话 |
| [`tests/test_checks.py`](../tests/test_checks.py) | 12 | 把 `verify.ps1` 的检查用在一次真实的 `verify.ps1 -Full` 的记录上（[`tests/data/verify_full.json`](../tests/data/verify_full.json)）：在保存的记录上全部通过；然后在副本里改掉一个事实，负责这个事实的检查必须失败：FX Desk 没给过的汇率或日期；没有到达 LangGraph agent 的一轮；文件不存在、文件没有打印、这一轮出错；第一层里有一个被批准的请求；第二层里状态码不是 403，或者没有被拒记录；另一个进程、重启过的进程、不在两轮之间的停止、带工具调用或金额不同的第二轮；多一个主机或默认 Allow 的策略；其他状态码 |

测试不能证明什么：

- 不能证明 Azure、Copilot 运行时或模型的任何行为。它们证明的是规则和检查按写的那样判定；一个部署是否真的这样表现，由 `verify.ps1` 对着这个部署检查。
- `verify.ps1` 检查的是一个问题的一轮。模型每一轮走的路不一样：写文件有的轮次用文件工具，有的轮次用 shell 的 here-document。检查看的是结果，不是过程。
- 第一层的检查说明规则拒绝了这一个请求。它不能说明不存在这样的命令：能过规则，却仍然去访问别的主机；而且运行时执行有些命令时不发权限请求（默认那一轮里的 `cat mdf_fx.csv`），规则根本看不到它们。第二层就是为这些情况准备的。
- 对话检查只把 sandbox 停止再恢复一次。

## 脚本之外手工检查过的

2026-12-01 在这个样例的 sandbox 上用另外的脚本做的，不属于 `verify.ps1`。

| 检查什么 | 怎么做 | 结果 |
|---|---|---|
| 平台会挂起空闲的 sandbox，下一个问题接着原来的对话 | 把 sandbox 的空闲时间设成 60 s，问第一个问题，然后不再碰它 | 平台以 `Idle` 为原因把它停止；下一次 `ask` 把它恢复，回答的是同一个进程，是第 2 轮，没有工具调用；整个 `ask` 用了 9.02 s |
| 反复停止和恢复，文件和进程都还在 | 六个循环：每次停止前留一个标记文件和一个后台进程；恢复到下一次停止之间分别隔 15、15、60、150、300 和 15 s | 每个循环的标记和进程都在；每次停止约 8 s，每次恢复约 1 s |
| 有一次恢复回到了更早的状态 | 一串操作：`ask --new`、再问两轮、`status`、`egress`、`stop`、`status`、`ask`；这次停止发生在同一个 sandbox 上一次停止再恢复的大约三分钟之后 | 这次停止用了 29.6 s，而不是通常的约 8 s；恢复之后，sandbox 的内存和磁盘都是上一次停止时的样子：这三分钟里的文件和对话都没有了。之后重复同一串操作，全部保留。恢复后检查过状态的 18 个循环里，这种情况出现了一次 |
| agent 的 shell 能用托管标识 | 让 agent 执行 `printenv \| grep -c ^IDENTITY_` | `2`：sandbox 里的代码取令牌用的两个变量（只数了个数，没有打印内容） |
| 不是 HTTP 的连接 | 从 sandbox 向 `github.com:22`、`1.1.1.1:53` 和 `smtp.gmail.com:587` 发起 TCP 连接，策略分别是默认 Deny 和临时改成的默认 Allow | 两种策略下都没有连上；只试了这三个，而且是在设过策略的 sandbox 上 |
| 改过的部署 | 在 `-AllowHost` 里多加一个主机再执行 `up.ps1`，然后 `verify.ps1`；再用默认值执行 `up.ps1` | sandbox 被保留；策略里有三个主机，检查通过；之后又回到两个主机 |
| 在已经锁住出口的 sandbox 上重新安装 | 在部署好的 sandbox 上执行 `tools/sbx.ps1 ... install --force`，然后 `status` 和 `verify.ps1` | 出口策略为安装而放开，装完又设了回去；`status` 显示默认 Deny 和两个主机，14 项检查通过 |
| 用中文提问 | 用 `tools/sbx.ps1 ... ask` 问一个中文问题，输出保存到文件 | 回答是中文，保存下来的文字可以正常阅读 |

## 没有测试的

- 不加 `-Preview` 的 `infra/down.ps1`，没有对着一个部署执行过。
- 在 macOS 和 Linux 上执行这些脚本；它们是在 Windows 11 的 PowerShell 7.7.0 里执行的。
- Sweden Central 以外的区域，`gpt-5.5` 和 `gpt-4.1-mini` 以外的模型，其他大小的 sandbox。
- FX Desk 以外的图。
- 多个 sandbox、多个调用方同时访问、负载，以及长到填满模型上下文的对话。
- 加入虚拟网络的 sandbox group、专用终结点，以及用 Microsoft Entra ID 认证打开的端口。
- 依赖出问题的情况：配额用完、托管标识的角色被删除、汇率 API 不可用。
- 等待新角色分配生效的那段逻辑：平台还不认新角色时，`tools/sbx.py create` 和 `hello` 会重试；这里做过的每次部署里，角色都是第一次就能用。
- Azure 门户里 sandbox 的页面：实现效果里的内容都是控制台输出。
