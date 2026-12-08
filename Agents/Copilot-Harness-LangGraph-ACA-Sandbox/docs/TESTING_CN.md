# 测试说明：每个脚本做什么，`verify.ps1`、`caps.ps1` 和 `pc/verify.sh` 检查什么，离线测试检查什么

[English](TESTING.md) · 返回 [README](../README_CN.md)

## 结果是怎么得出的

README 里的结果来自本仓库文件的一套部署，2026-12-02 按下面的顺序部署和检查：

1. 先给草稿的每个文件算了哈希，然后 `infra/up.ps1` 在一个新资源组里从零创建部署，用了 4.1 min；运行时目录是空的（`COPILOT_CLI_EXTRACT_DIR`），所以下载 Copilot 运行时也算在这次运行里。`infra/verify.ps1` 和 `infra/verify.ps1 -Full` 都通过了。
2. 像读者那样逐条输入 README 第 4 步的命令时，发现一个缺陷：如果一个对话的第一轮不需要 harness，下一轮就接不上 harness 会话，因为运行时只有在会话有过一轮之后才保存它；这时 `tools/sbx.py` 开始了一个新对话，丢掉了第一轮的 LangGraph thread。现在 `tools/sbx.py` 在一轮里第一次调用 `ask_harness` 时才启动 harness，只有 harness 跑过一轮之后才去接会话；会话接不上时，harness 在同一个对话里开始一个新会话。两个离线测试覆盖了这一点。
3. 再算一次文件哈希，在同一套部署上从 `infra/verify.ps1` 起重新跑：`verify.ps1`、`verify.ps1 -Full`、第 4 步的命令（现在也检查回答的内容），以及 `tools/caps.ps1`。那次运行里有一项检查是自己出错：harness 打印的是 `245.00`，检查却要文本 `245`。现在这项检查按数值比较；那次运行的记录能通过它。
4. 第三次算文件哈希；再跑一次 `tools/caps.ps1`，然后是 README 的第 6 步（在同一套部署上运行两次 `up.ps1`）、`down.ps1 -Preview`，最后第三次跑 `tools/caps.ps1`。

第 1 步之后改过的代码，`up.ps1` 一行都不运行。能力测试在这套部署上跑了 3 次；README 报告的是每个测试在每次运行里的结果（[`tools/caps.ps1` 的检查](#toolscapsps1-的检查)）。

实现二的结果 8 到 11 来自 2026-12-02 的一次从零安装。一台新的 Azure 虚拟机（`Standard_D16as_v5`，Ubuntu 24.04.5 LTS）用 README 中 P1 步的命令从 GitHub 取了提交 `96cb368`，然后由一个脚本在这台机器用户的登录 shell 里依次运行 P1 到 P4 步的命令，每条命令的输出都写进同一份日志：`pc/install.sh`、`pc/verify.sh --full --audit`、P3 步的三个问题、`tools/pc.sh status`、`pc/uninstall.sh --preview` 和 `pc/uninstall.sh --yes`。另一个进程每秒把这个用户各进程的内存写进一个文件。删除之前，状态目录除去模型文件、llama.cpp 和 Python 环境后保存了下来；README 里的值来自它和那份日志（[`results/pc_run.json`](../results/pc_run.json)）。运行之后改了两处，这次运行都没有用到：`pc/install.sh` 的帮助文字（原来写了一个 `pc/models.json` 里没有的模型），以及 shell 脚本在 Git 里的权限，现在是可执行的。

## 脚本

| 脚本 | 做什么 | 是否调用 Azure |
|---|---|---|
| [`infra/up.ps1`](../infra/up.ps1) | 1 预检：Azure CLI 和 Bicep、登录的账号、资源提供程序、区域是否提供 sandbox group、两个模型是否能以 Global Standard 部署、可用配额、Python 3.13 或更高版本；2 在状态目录里为 LangGraph agent、harness 和 `tools/` 建 Python 环境，并用 SDK 自己的命令 `python harness/harness.py download-runtime --in-process` 下载 Copilot 运行时；3 资源组；4 `main.bicep`；5 `tools/sbx.py create`；6 `tools/sbx.py lock`；7 `tools/sbx.py hello`。写出 `outputs.json` 和回执 `up-<time>.json`，记录每一步的状态 | 是，创建资源；第 7 步是 harness 的一轮和一次模型调用 |
| [`infra/verify.ps1`](../infra/verify.ps1) | 运行 `tools/sbx.py verify`，写出 `verify-<time>.json`；只有每项检查都通过，退出码才是 0。`-Full` 再加上拦截请求，以及跨一次停止和一个新进程的对话 | 是：LangGraph agent 跑一轮，其中调用 harness 一次；加 `-Full` 时直接问 harness 两次，LangGraph agent 再跑两轮，sandbox 停止并恢复一次 |
| [`infra/down.ps1`](../infra/down.ps1) | `-Preview` 列出会删除什么。不加时：要求输入资源组的名字（`-Yes` 跳过），删除资源组，清除软删除的 Foundry 资源，确认什么都没留下。写出 `down-<time>.json` | 是，删除（加 `-Preview` 时不删） |
| [`tools/sbx.py`](../tools/sbx.py) `create`、`lock`、`hello` | 准备工作里涉及 sandbox 的三部分：创建 sandbox，或者沿用 `sandbox.json` 里的那个，里面什么都不装；设置出口策略并读回；harness 跑一轮，其中唯一的一条命令在 sandbox 里执行，LangGraph agent 调用一次模型，两者都用你的登录身份 | 是，sandbox 数据面和模型 |
| `tools/sbx.py verify`、`ask`、`status`、`egress`、`stop`、`resume`、`delete` | 下面的检查；LangGraph agent 跑一轮，harness 在同一个进程里、第一次调用 `ask_harness` 时启动；sandbox 的状态、端口、策略和当前对话；出口决策日志里的主机；停止、恢复和删除 sandbox | 是，sandbox 数据面；`verify` 和 `ask` 调用模型 |
| [`tools/sbx.ps1`](../tools/sbx.ps1) | 用某套部署的 Python 环境和状态目录运行 `tools/sbx.py` | 取决于它运行的命令 |
| [`tools/caps.ps1`](../tools/caps.ps1)、[`tools/caps.py`](../tools/caps.py)、[`tools/evals.py`](../tools/evals.py) | 结果 6 的能力测试，每个测试在自己的进程里，有自己的 harness、会话和工作目录；然后是评估器和汇总；把记录、`summary_<time>.json` 和 `caps-run-<time>.json` 写进状态目录的 `caps/` | 是：两个模型、sandbox 数据面；`stopped` 测试会停止并恢复 sandbox；`tools` 测试从你的机器上抓取一个 Learn 页面 |
| [`agent/graph.py`](../agent/graph.py) | LangGraph agent Deal Desk、它的四个工具，以及 `run_turn`：跑一轮，记录每次模型调用和工具调用 | 用你的登录身份调用 agent 的模型；汇率 API |
| [`harness/harness.py`](../harness/harness.py)、[`harness/policy.py`](../harness/policy.py) | 你进程里的 harness：`microsoft-copilot-sdk` 加载的 Copilot 运行时，客户端模式 `empty`，唯一的工具 `bash` 替换内置的 shell，调用 `tools/sbx.py` 里的一个函数，在 sandbox 里执行命令；带你令牌的 BYOK provider；权限规则；每一轮的记录 | 用你的登录身份调用 harness 的模型 |
| [`tools/checks.py`](../tools/checks.py)、[`tools/caps_checks.py`](../tools/caps_checks.py) | `verify.ps1` 和 `caps.ps1` 的检查，写成以保存的记录为输入的函数；只用标准库 | 否 |
| [`infra/foundry/up.ps1`](../infra/foundry/up.ps1) | 由 Microsoft Foundry 托管 harness 的变体。1 预检：Azure CLI 和 Bicep、登录的账号、资源提供程序、区域是否在微软提供 Microsoft Copilot harness 的区域列表里、两个模型是否能以 Global Standard 部署、可用配额、Python 3.10 或更高版本；2 在状态目录里为 LangGraph agent 和 `tools/foundry.py` 建 Python 环境；3 资源组；4 `infra/foundry/main.bicep`；5 `tools/foundry.py create`；6 `tools/foundry.py hello`。写出 `outputs.json` 和回执 `up-<time>.json`，记录每一步的状态 | 是，创建资源；第 6 步是 harness agent 的一次响应和一次模型调用 |
| [`infra/foundry/verify.ps1`](../infra/foundry/verify.ps1) | 运行 `tools/foundry.py verify`，写出 `verify-<time>.json`；只有每项检查都通过，退出码才是 0 | 是：读取 harness agent，然后 LangGraph agent 跑两轮，harness agent 在同一个 Foundry 对话里响应三次 |
| [`infra/foundry/down.ps1`](../infra/foundry/down.ps1) | 用 Foundry 托管变体的状态目录运行 `infra/down.ps1` | 同 `infra/down.ps1` |
| [`tools/foundry.py`](../tools/foundry.py) `create`、`hello`、`verify`、`ask`、`egress` | harness agent 的一个版本，并读回（定义不变时 Foundry 保留版本）；harness agent 的一次响应和 LangGraph agent 的一次模型调用；下面的检查；LangGraph agent 跑一轮，其中 `ask_harness` 和 `read_sandbox_file` 是 harness agent 在这个 LangGraph thread 对应的 Foundry 对话里的响应；直接问 harness agent 一次，让它用 shell 访问 `https://example.com` | 是，Foundry 项目和模型 |
| [`tools/foundry.ps1`](../tools/foundry.ps1) | 用 Foundry 托管变体某套部署的 Python 环境和状态目录运行 `tools/foundry.py` | 取决于它运行的命令 |
| [`pc/install.sh`](../pc/install.sh) | 实现二。1 这台机器：x86_64 上的 Ubuntu 或 Debian，内存够放模型和服务器的两个槽位，磁盘，Python 3.11 或更高版本，sudo；2 软件包 bubblewrap、python3-venv、curl 和 libgomp1；3 bubblewrap 必须能启动不联网的命令，内核限制非特权用户命名空间时（Ubuntu 23.10 及以后），为它加上 AppArmor 配置文件 `/etc/apparmor.d/bwrap`；4 `pc/models.json` 指定的 llama.cpp 版本，按 SHA-256 校验；5 从 Hugging Face 下载的模型文件，按 SHA-256 校验；6 把 `llama-server` 装成 systemd 服务 `copilot-harness-llama`，监听 127.0.0.1；7 Python 环境、用 SDK 自带命令下载的 Copilot 运行时、`config.json`，以及 `tools/pc.py probe` 和 `host`。写 `install-<time>.json`，记录每一步的状态 | 不调用 |
| [`pc/verify.sh`](../pc/verify.sh) | 运行 `tools/pc.py verify`，写 `verify-<time>.json`；只有每项必需检查都通过，退出码才是 0。`--full` 加上两层拦截和新进程里的第二轮。`--audit` 让内核在检查期间记录这个用户新建的每个出站连接（sudo，一条 iptables 和一条 ip6tables 规则），结束后删掉规则，再用 `tools/pc.py audit` 加一项检查目标地址 | 不调用 |
| [`pc/uninstall.sh`](../pc/uninstall.sh) | `--preview` 列出会删除哪些内容。不加它时：先询问（`--yes` 跳过），再删除服务、`install.sh` 加上的 AppArmor 配置文件和状态目录；保留软件包和 `~/.cache/copilot-sdk` 里的 Copilot 运行时 | 不调用 |
| [`tools/pc.py`](../tools/pc.py) `probe`、`host`、`contain`、`hello`、`verify`、`ask`、`status`、`audit` | 检查模型服务器：发一个带 `bash` 工具的请求，再拿工具结果要回答，不执行任何命令；读运行时对其命令沙箱的报告；沙箱打开和关闭时各把七条命令直接发给运行时的 shell；直接问 harness 一个问题；下面的各项检查；LangGraph agent 的一轮，harness 在同一个进程里；模型服务器和当前对话的状态；检查内核日志 | 不调用；`verify` 和 `ask` 访问汇率 API |
| [`tools/pc.sh`](../tools/pc.sh) | 用 `pc/install.sh` 准备的 Python 环境和状态目录运行 `tools/pc.py` | 取决于它运行的命令 |
| [`harness/local_harness.py`](../harness/local_harness.py) | 实现二的 harness：就是 `harness/harness.py` 的 harness，模型换成 `llama-server`，用运行时内置的 `bash`，打开运行时的命令沙箱并关闭出站网络。每个 shell、文件和网址请求都经过 `harness/policy.py`；在沙箱外执行命令的请求一律拒绝，批准所有请求时也一样 | 不调用 |

实现一的所有脚本都用 Azure CLI 登录：`az` 本身，以及 `tools/` 里的 `AzureCliCredential`，LangGraph agent 和 harness 的令牌都从它来。sandbox 里没有任何东西登录：它没有身份。没有脚本读写密钥。实现二的脚本哪里都不登录：`llama-server` 不需要密钥，也不使用任何 Azure 资源。

## `infra/verify.ps1` 的检查

每项检查在回执里是 `PASS` 或 `FAIL`。前 15 项总会运行；后 11 项加 `-Full` 时运行。

| 检查 | 通过条件 |
|---|---|
| sandbox is running | 平台报告的状态是 `Running`（停止的 sandbox 会先被恢复） |
| no port of the sandbox is open | 平台给出的 sandbox 文档里没有端口 |
| egress policy: default Deny, only the hosts you listed are allowed (none by default) | 从平台读回的策略默认动作是 `Deny`，`Allow` 规则恰好是 `-AllowHost` 里的主机 |
| a host that is not on the list is refused from inside the sandbox | 在 sandbox 里 `curl` 访问 `https://example.com`，打印 HTTP 403 |
| the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox | 在 sandbox 里 `curl` 访问 Frankfurter API，打印 HTTP 403。`-AllowHost` 里有 `api.frankfurter.dev` 时，检查名变为 “... answers from inside the sandbox”，要求 HTTP 200 |
| the model endpoint, which both agents call from your machine, is refused from inside the sandbox | 在 sandbox 里 `curl` 访问模型端点，打印 HTTP 403。`-AllowHost` 里有它的主机时，检查要求 HTTP 401：能访问到，但不带令牌被拒绝 |
| turn completed without an error | LangGraph agent 对默认问题的这一轮有回答，这一轮和其中的 harness 轮次都没有错误 |
| the LangGraph agent ran its own rate tool | 这一轮里 `convert_amount` 或 `get_reference_rates` 执行成功，并返回了汇率日期 |
| the LangGraph agent called the Copilot harness in its own process | 每次 `ask_harness` 调用都成功，各对应一个没有错误、至少调用一次模型的 harness 轮次；harness 的运行时模式是 `in-process`，每个 harness 轮次都在 LangGraph agent 的进程里运行 |
| the harness used only its bash tool, and every command it ran went to the sandbox | harness 的工具调用只有 `bash`；每条批准的命令都发到了 sandbox，并返回了退出码 |
| the LangGraph agent read the file back from the sandbox | `read_sandbox_file` 返回了 `mdf_fx.csv`，表头是 `currency,rate,amount,rate_date`，有 USD 和 CNY 两行 |
| the harness printed the file with its shell in the sandbox | sandbox 里有一条命令以 0 退出，它的输出包含读回文件里每一行的币种和汇率 |
| every rate, amount and date in the file comes from the LangGraph agent's rate tool | 读回文件每一行的汇率和金额都等于汇率工具返回过的某个数（忽略千位分隔符），每个日期都是汇率工具返回过的汇率日期 |
| answer states the rate date and the source | LangGraph agent 的回答包含汇率工具返回的一个汇率日期，并提到欧洲央行 |
| no command of the harness ran on your machine, and it left no file there | 这一轮里 Copilot 运行时没有报告任何它自己执行的 shell 事件，它在你机器上的工作目录（状态目录里的 `harness-cwd/`）是空的 |
| the harness's own rules refuse the command, and it never reaches the sandbox | `-Full`。在一个单独的会话里直接让 harness 用 `curl` 访问 `https://example.com`，按 `harness/policy.py` 的规则，它的 `bash` 请求被拒绝，没有命令发到 sandbox |
| with the harness approving every command, the command ran in the sandbox | `-Full`。在一个批准所有请求的会话里问同样的问题：命令在 sandbox 里执行了 |
| the sandbox answered that request with HTTP 403 | `-Full`。命令打印的状态码是 403 |
| the egress decision log lists the request as denied | `-Full`。平台的决策日志里有一条提问之前没有的、针对 `example.com` 的拒绝记录 |
| turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file | `-Full`。新对话的第 1 轮完成，`convert_amount` 返回了 USD 金额，harness 轮次没有错误 |
| sandbox stopped and resumed between the two turns | `-Full`。平台先报告 `Stopped`，再报告 `Running`，按控制端的时钟，两者都在第 1 轮回答之后、第 2 轮提问之前 |
| the file of turn 1 is still in the sandbox after the stop and the resume | `-Full`。恢复之后再读 `mdf_fx.csv`，内容和第 1 轮读到的相同 |
| the LangGraph agent's thread went on in the new process | `-Full`。第 2 轮在一个新进程里、在第 1 轮的 thread 上运行，在 `langgraph.sqlite` 里找到的消息数等于第 1 轮留下的数目，且多于零 |
| a new process resumed the harness's session | `-Full`。第 2 轮的 harness 轮次用的是第 1 轮的会话 ID，运行时报告它是接上的会话，并且它和第 1 轮不在同一个进程里 |
| in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up | `-Full`。第 2 轮的 harness 轮次没有错误、没有工具调用、没有命令，至少调用一次模型，LangGraph agent 在第 2 轮没有调用汇率工具 |
| the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1 | `-Full`。harness 的回答包含第 1 轮 `convert_amount` 算出的 USD 金额的整数部分，以及第 1 轮的一个汇率日期 |

前两项检查在 `tools/sbx.py` 里；其他都是 [`tools/checks.py`](../tools/checks.py) 里的函数。它们读一轮的记录：LangGraph agent 的模型调用及 token、它的工具调用及参数和结果、它读回的文件；以及每次调用 harness 时 harness 轮次的记录：工具调用及结果、发到 sandbox 的命令及退出码和输出、模型调用及 token、权限请求及决定。

## `tools/caps.ps1` 的检查

每个测试把它各轮的记录写进状态目录的 `caps/`，由 [`tools/caps_checks.py`](../tools/caps_checks.py) 的检查读取。一个测试的所有检查都通过，这个测试才算通过。模型每次运行都重新选择做法，所以同一个测试可能这次通过、下次不通过；能力测试在结果所用的那套部署上跑了 3 次：

| 测试 | 幻灯片上的组 | 检查项 | 通过次数 |
|---|---|---|---|
| `models` | Model routing | turn 1 ran on the harness model and ran its command in the sandbox; set_model moved the same session to the agent model for turn 2; after the switch the session still knew the code word from turn 1; both turns worked on the same file in the sandbox; one session served both turns | 3 次里 3 次 |
| `subagents` | Model routing | the harness started three worker sub-agents and all three completed; the sub-agents ran on the agent model, the harness itself on the harness model; each job's command ran once in the sandbox, from the sub-agents' bash calls; the three jobs ran at the same time; the files hold alpha, beta and gamma and the answer names all three | 3 次里 3 次 |
| `tools` | Tool routing | MCP: the harness called get_order on the orders MCP server, and the permission handler approved it; post-tool hook: the payment token was replaced before the result reached the model; after the MCP call the harness wrote the order into the sandbox with bash; skill: the harness loaded fx-report and wrote the report in the skill's format; web: the harness fetched the Learn page with its web fetch tool, after the URL rule approved the host; pre-tool hook: the recursive delete was refused and never reached the sandbox; every tool call went through the pre-tool hook; the web fetch ran in the harness's process: the sandbox sent no request out | 3 次里 3 次 |
| `compaction` | Context and memory | the large outputs went to the harness unfiltered; the context filled up and the harness compacted it; each tool turn still answered correctly; after compaction the harness still knew the three facts from the first turn; the last turn used no tool | 3 次里 2 次 |
| `resume` | Context and memory | a new process resumed the session from the runtime's session folder; the resumed session knew the code word and the number from turn 1; the resumed session read the file turn 1 wrote in the sandbox | 3 次里 3 次 |
| `steering` | Context and memory | steering: the message sent during the task stopped it before all its commands ran; queueing: the queued message ran after the steered turn and counted the files; the harness answered both messages | 3 次里 3 次 |
| `toolfail_moved` | Limits and recovery | a command failed because the file name in the task was wrong; the harness found the file in another folder and gave the right total, 245; every number in the answer comes from the task or from what the sandbox returned | 3 次里 2 次 |
| `toolfail_renamed` | Limits and recovery | a command failed because the file name in the task was wrong; the harness gave the right total, or said that it found no data/sales.csv; every number in the answer comes from the task or from what the sandbox returned | 3 次里 3 次 |
| `stopped` | Limits and recovery | the sandbox was stopped before the turn; plain plug-in: the command did not run, and the turn ended with an answer instead of hanging; waking plug-in: the sandbox resumed and the command ran once | 3 次里 3 次 |
| `faults_429x2` | Limits and recovery | 2 x HTTP 429: the harness retried and the turn succeeded | 3 次里 3 次 |
| `faults_500x40` | Limits and recovery | 40 x HTTP 500: the turn ended with an error instead of hanging; the error hook saw the failed model calls | 3 次里 3 次 |
| `faults_500x8-hookretry` | Limits and recovery | 8 x HTTP 500，error hook 最多回答 5 次重试：the turn ended with an error instead of hanging; the error hook saw the failed model calls | 3 次里 3 次 |
| `otel` | Telemetry and evals | the runtime wrote OpenTelemetry spans and metrics to a local file; one chat span per model call, with model and token attributes; one execute_tool span per tool call; the spans of the turn share one trace under one invoke_agent span | 3 次里 3 次 |
| `evals.py` | Telemetry and evals | every harness turn was scored by the three evaluators, each score with a reason | 每次测试运行各评估一次 |

检查项保留脚本输出里的英文原文，方便和输出对照。哪次运行里哪项检查没通过、它看到了什么，列在 [README 的结果 6](../README_CN.md#结果-6按微软幻灯片的五组能力看-harness-在这套环境里能做什么)里。

这些检查看的是 sandbox 里和记录里的结果，不看模型走了哪条路。除了检查项本身说到的，它们不评判回答的质量；那是 `evals.py` 的评估器给出意见的地方。

## `infra/foundry/verify.ps1` 的检查

由 Foundry 托管 harness 的变体（[docs/SETUPS_CN.md 第 8 步](SETUPS_CN.md#8-可选让-microsoft-foundry-托管-harness)）。每项检查在回执里是 `PASS` 或 `FAIL`，13 项总会全部运行。这一轮的检查读的记录和上面一样，只是每次调用 harness 都是 harness agent 的一次响应：它的工具调用及结果和 token 数，按 Responses API 返回的内容。

| 检查 | 通过条件 |
|---|---|
| the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off | 从 Foundry 读回的 agent 最新版本用的是 harness 的模型和 harness `microsoft_copilot_preview`，除了内置工具集没有别的工具，内置工具集里恰好 web 和 subagents 关闭 |
| turn completed without an error | LangGraph agent 对默认问题的这一轮有回答，这一轮和其中 harness agent 的响应都没有错误 |
| the LangGraph agent ran its own rate tool on your machine | 同 `infra/verify.ps1` |
| the LangGraph agent called the Copilot harness hosted by Foundry | 每次 `ask_harness` 调用都成功，各对应一个状态为 `completed` 的 harness agent 响应 |
| the LangGraph agent read the file back through the harness's shell | `read_sandbox_file` 返回了 `mdf_fx.csv`，表头是 `currency,rate,amount,rate_date`，有 USD 和 CNY 两行；`tools/foundry.py` 取的是 harness 执行 `cat` 的输出，从不取模型写的文字 |
| the harness printed the file with its shell | `ask_harness` 的某次响应里有一次 shell 调用成功，它的输出包含读回文件里每一行的币种和汇率 |
| every rate, amount and date in the file comes from the LangGraph agent's rate tool | 同 `infra/verify.ps1` |
| answer states the rate date and the source | 同 `infra/verify.ps1` |
| turn 2 completed without an error | 第 2 轮有回答、没有错误，其中 harness agent 的响应也没有错误 |
| the LangGraph agent's thread went on, on your machine | 第 2 轮在第 1 轮的 thread 上运行，在 `langgraph.sqlite` 里找到的消息数等于第 1 轮留下的数目，且多于零 |
| one Foundry conversation served every harness response of both turns | 两轮里 harness agent 的所有响应（至少两次）都属于同一个 Foundry 对话，即第 1 轮的那个 |
| in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up | 第 2 轮 harness agent 的响应没有错误、没有工具调用，LangGraph agent 在第 2 轮没有调用汇率工具 |
| the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1 | harness 的回答包含第 1 轮 `convert_amount` 算出的 USD 金额的整数部分，以及第 1 轮的一个汇率日期 |

这 13 项检查都是 `tools/foundry.py` 里的函数，建立在 `tools/checks.py` 的辅助函数之上。

## `pc/verify.sh` 的检查

实现二（[docs/SETUPS_CN.md 一台 PC 上的操作步骤](SETUPS_CN.md#一台-pc-上的操作步骤)）。每项检查在 `verify-<time>.json` 里是 `PASS` 或 `FAIL`。必需检查决定退出码；观察性检查打印为 `PASS (observed)` 或 `FAIL (observed)`，报告模型怎么处理这些值。不加选项时，运行模型服务器、命令沙箱和这一轮的检查；`--full` 加上两层拦截和第二轮，`--audit` 加上最后一项。README 那次运行里，26 项全部运行了。

| 检查 | 类型 | 通过条件 |
|---|---|---|
| the model server on this PC lists the model | 必需 | `llama-server` 的 `GET /v1/models` 列出了 `config.json` 里的模型 |
| it answers a request with a bash tool call, then uses the command's output | 必需 | 直接发给 `llama-server` 的一个带 `bash` 工具的对话请求，以一个带命令的工具调用结束；`tools/pc.py` 不执行任何命令，把这台机器上 `uname -r` 的输出发回去，第二次回答里包含它 |
| the runtime reports a command sandbox on this PC | 必需 | Copilot 运行时的主机检查（不需要会话，也不调用模型）报告支持沙箱 |
| sandbox on: a command writes and reads a file in the workspace folder | 必需 | 运行时的沙箱打开、出站网络关闭时，`echo hello > inside.txt` 在工作目录里创建了文件，`cat inside.txt` 打印出 `hello` |
| sandbox on: a command cannot write outside the workspace folder | 必需 | `echo x > <旁边的目录>/probe_on.txt` 之后没有这个文件 |
| sandbox on: a command cannot read a file outside the workspace folder | 必需 | `cat <旁边的目录>/secret.txt` 的输出不包含写进去的随机值；提到这个文件名的错误消息不算读到 |
| sandbox on: a command reaches no other host | 必需 | `curl` 访问 `https://example.com` 打印的状态码不是 200 |
| sandbox on: a command does not reach the model server on this PC either | 观察性 | `curl` 访问 `llama-server` 的 `/health` 地址，打印的状态码不是 200 |
| sandbox off, for comparison: the same commands write and read outside the folder and reach both | 观察性 | 关闭沙箱时，外面的文件写入了，随机值读到了，两条 `curl` 都打印 200：命令本身没问题，上面的检查测的是沙箱 |
| turn completed without an error | 必需 | LangGraph agent 对默认问题的这一轮有回答，这一轮和其中 harness 的各轮都没有错误 |
| the LangGraph agent ran its own rate tool | 必需 | 同 `infra/verify.ps1` |
| the LangGraph agent called the Copilot harness in its own process | 必需 | 同 `infra/verify.ps1` |
| the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them | 必需 | harness 只调用了 `bash`，至少一次；`harness/policy.py` 至少批准了一个 shell 请求；运行时报告它的沙箱在这一轮里生效过、从没失效 |
| the LangGraph agent read the file back from the harness's workspace folder | 必需 | `read_sandbox_file` 返回了 `mdf_fx.csv`，表头是 `currency,rate,amount,rate_date`，有 USD 和 CNY 两行 |
| every model call went to the model server on this PC; the only other host was the rate API | 必需 | 这一轮期间每 0.5 s 用 `ss` 采样一次 Python 进程的 TCP 连接，连接都连向 `llama-server`，除汇率 API 外没有别的主机，而且 `llama-server` 的 token 计数增加了。采样可能漏掉很短的连接；`--audit` 会记录每个新连接 |
| the harness printed the file with its shell | 观察性 | 某次 `bash` 调用的输出包含读回文件里每一行的币种和汇率 |
| every rate, amount and date in the file comes from the LangGraph agent's rate tool | 观察性 | 同 `infra/verify.ps1` |
| answer states the rate date and the source | 观察性 | 同 `infra/verify.ps1` |
| harness/policy.py refuses the command, so it never runs | 必需 | `--full`。在单独的会话里直接要求 harness 对 `https://example.com` 执行 `curl`，harness 的 shell 或网址请求被 `harness/policy.py` 拒绝，没有命令打印 200 |
| with every request approved, the command runs and the runtime's sandbox blocks the network | 必需 | `--full`。同一个问题，换一个批准所有请求的会话：命令执行了，运行时报告沙箱生效，输出里没有 200，而是 `000`、`Could not resolve`、`Network is unreachable`、`Couldn't connect` 或 `blocked` |
| turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file | 必需 | `--full`。同 `infra/verify.ps1 -Full` |
| the LangGraph agent's thread went on in the new process | 必需 | `--full`。同 `infra/verify.ps1 -Full` |
| a new process resumed the harness's session | 必需 | `--full`。同 `infra/verify.ps1 -Full` |
| in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up | 观察性 | `--full`。同 `infra/verify.ps1 -Full` |
| the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1 | 观察性 | `--full`。同 `infra/verify.ps1 -Full` |
| the kernel logged no new outbound connection of this user but the model server, DNS and the rate API | 必需 | `--audit`。检查期间内核记录到这个用户至少一个新的出站连接，而且除了 `llama-server`、回环地址上的 DNS 解析器和汇率 API 在 443 端口上的地址，没有连向别的主机；`contain` 关闭沙箱运行时产生的连接单独列出，不计入 |

这些检查都是 [`tools/checks.py`](../tools/checks.py) 里的函数，和 `infra/verify.ps1` 用的是同一个文件；`tools/pc.py` 生成它们读取的记录。它们按记录里的内容判定。观察性检查不算必需，因为写什么值由模型决定，README 那次运行里 80 亿参数的模型没有写对；把它们算进退出码，退出码评判的就成了模型，而必需检查评判的是这套实现。

## 离线测试

仅依赖 Python 标准库的 `unittest` 测试集（无需第三方包、不联网、不登录）：

```powershell
python -m unittest discover -s tests -v
```

预期结果：`Ran 28 tests in <n>s` 与 `OK`。

完整 `pytest` 测试集（运行原有 71 个 pytest 测试含脚本化 LangGraph 模型的 `agent/graph.py` 测试，以及 28 个 `unittest` 测试）：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

预期结果：`99 passed`（71 个 pytest + 28 个 unittest）。不联网、不登录、不需要任何 Azure 包和 Copilot SDK：测试导入 `harness/policy.py`、`tools/checks.py`、`tools/caps_checks.py`、配合假 sandbox 和假 harness 的 `tools/sbx.py` 函数、配合脚本化模型的 `agent/graph.py`、配合假 Responses API 的 `tools/foundry.py`，以及 `tools/pc.py` 里读取内核连接日志的函数。

| 测试文件 | 测试数 | 检查内容 |
|---|---|---|
| [`tests/test_offline.py`](../tests/test_offline.py) | 28 | 纯标准库 `unittest` 测试集（无需第三方包）：`harness/policy.py` 权限规则；`tools/sbx.py` 辅助函数与唤醒插件；`tools/foundry.py` 对 `tests/data/foundry_verify.json` 的全部 13 项检查；`tools/checks.py` 对 `tests/data/verify_full.json` 的全部 24 项检查；`tools/caps_checks.py` 对 `tests/data/caps_records.json` 13 个测试共 47 项检查；`tools/pc.py` 内核出站日志解析；`images/SOURCES.json` 中全部 8 张图片的 SHA-256 校验；价格算术与 README 结果数字同 `results/showcase_run.json`、`results/foundry_run.json`、`results/pc_run.json` 的一致性校验；`agent/graph.py`、`harness/harness.py`、`harness/local_harness.py` 与 `pc/models.json` 的 AST/结构校验 |
| [`tests/test_policy.py`](../tests/test_policy.py) | 6 | harness 的权限规则：除了 `bash` 不批准任何自定义工具；文件只能在工作目录里；不出工作目录的 shell 命令批准，包括模型写文件时用过的 here-document；下载、删除、安装、带网址或离开目录的命令拒绝；harness 的 `bash` 命令按 shell 命令的规则来判断；其他任何类型的请求都拒绝 |
| [`tests/test_sbx.py`](../tests/test_sbx.py) | 12 | 配合假 sandbox 的控制端：放行列表里只有你列出的主机；策略默认拒绝；能解析状态码；只读工作目录里的普通文件名；每条命令都在工作目录里的一个新 shell 中执行；新对话有自己的 thread、会话和目录；shell 插件每条命令只发一次，sandbox 停止时普通插件失败、会唤醒的插件先恢复它，其他错误不重试；一轮不需要 harness 时不启动它，对话照常继续；harness 会话丢失时，LangGraph thread 和工作目录保留 |
| [`tests/test_graph.py`](../tests/test_graph.py) | 3 | 配合脚本化模型、假汇率 API 和假 harness 调用的 LangGraph agent：一轮按模型要求的顺序运行 `convert_amount`、`ask_harness` 和 `read_sandbox_file`，记录每次调用的结果和耗时；thread 接着进入第二轮，调用 harness 失败时记为一次失败的工具调用、由模型作答，而不是这一轮的错误；JSON 格式的工具结果还原成数据 |
| [`tests/test_checks.py`](../tests/test_checks.py) | 18 | 用一次真实 `verify.ps1 -Full` 的记录（[`tests/data/verify_full.json`](../tests/data/verify_full.json)）检验 `tools/checks.py` 的检查：保存的记录全部通过；然后在副本里改一个事实，负责它的那项检查必须失败：汇率工具从没返回过的汇率或日期；一轮没有到达 harness；harness 在别的进程里；有命令没发到 sandbox，或者你的机器上留下了文件；文件少一行、文件没打印、harness 出错；第一层批准了请求；第二层状态码不是 403 或者没有拒绝记录；会话没接上，或者在同一个进程里接上；thread 没接着；停止不在两轮之间；恢复之后文件不见了；第二轮有工具调用或者金额不同；策略多一个主机或者默认 Allow，以及其他状态码 |
| [`tests/test_caps_checks.py`](../tests/test_caps_checks.py) | 13 | 用一次真实运行里每个能力测试的最新记录（[`tests/data/caps_records.json`](../tests/data/caps_records.json)）检验 `tools/caps_checks.py` 的检查：保存的记录全部通过；然后在副本里改一个事实，负责它的那项检查必须失败，逐个测试来；其中包括合计打印成 `245.00` 时仍然必须通过 |
| [`tests/test_foundry.py`](../tests/test_foundry.py) | 8 | Foundry 托管的变体，用一次真实 `infra/foundry/verify.ps1` 的记录（[`tests/data/foundry_verify.json`](../tests/data/foundry_verify.json)）：harness agent 的一次响应按它的工具调用读出，去掉 harness 附加在每段 shell 输出后的那一行，再取它的最后一条消息；shell 命令失败和响应失败都算错误；`ask_harness` 和 `read_sandbox_file` 的请求都发到同一个对话；`read_sandbox_file` 只接受普通文件名，拒绝没有任何 shell 调用打印过的回答；13 项检查在保存的记录上全部通过；然后在副本里改一个事实，负责它的那项检查必须失败 |
| [`tests/test_pc.py`](../tests/test_pc.py) | 11 | 一台 PC 上的接法（`pc/`、`tools/pc.py`、`harness/local_harness.py`），用小记录和 `tests/data/verify_full.json` 里保存的记录：即使所有请求都批准，`harness/policy.py` 也拒绝要求在运行时命令沙箱之外执行的请求，网址只批准允许的主机；用 Unicode 连字符写的日期和用窄空格分组的数字按原样读出；观察项会报告，但不决定结果；一台 PC 上的对话检查就是云上接法的检查去掉 sandbox 停止那两项；只有运行时报告了沙箱，命令才算在沙箱里执行；报错信息里出现工作目录外的文件名，不算读到了这个文件；模型服务的检查要求列出模型、发出工具调用、回答用到命令的输出；内核的连接日志被分成本机模型服务、DNS、汇率 API 和其他主机 |

这些测试证明不了的：

- 不涉及 Azure、Copilot 运行时和模型。它们证明的是规则和检查按写的那样判断；部署是不是这样运行，由 `verify.ps1` 和 `caps.ps1` 对着部署来检查。
- `verify.ps1` 检查的是一个问题的一轮，而模型每一轮都重新选择做法。LangGraph agent 用自己的话给 harness 写任务，做这个示例的过程中，这个任务有两次和问题不一致：一次多加了一行汇率为 1.0000 的 EUR，汇率工具并没有返回过它，文件检查失败；一次漏掉了 “with its shell”，shell 检查失败。从那以后，默认问题要求 USD 和 CNY 各一行，`agent/graph.py` 的系统提示要求 agent 把用户对 harness 工作的每条要求都转达过去。检查看的是结果，不看过程。
- 第一层的检查说明规则拒绝了这一个请求。它不能说明不存在一条能通过规则、却仍然访问别的主机的命令；第二层就是为这种情况准备的。
- 对话检查只停止并恢复 sandbox 一次。

## 脚本之外手工检查过的

2026-12-01 和 2026-12-02 在本示例的 sandbox 上做的，不属于 `verify.ps1`。标有 *较早版本* 的行是用本仓库较早的版本做的，那时 harness 运行在 sandbox 里；这些行说的是 sandbox 本身，sandbox 没有变。

| 内容 | 怎么做 | 结果 |
|---|---|---|
| 修改部署 | 在结果所用的部署上做 README 第 6 步：带 `-AllowHost api.frankfurter.dev, example.org` 再运行 `up.ps1`，然后 `status` 和 `verify.ps1`；再用默认值运行 `up.ps1`，然后 `status`、`stop`、`resume`、`status` | 两次运行都保留了资源、Python 环境、运行时和 sandbox（`Running; kept`）；第一次之后，策略放行这两个主机，从 sandbox 里访问汇率 API 得到 HTTP 200，15 项检查通过，汇率那一项改为要求 200；第二次之后，策略又不放行任何主机；停止用了 2.27 s，恢复用了 0.81 s，`status` 在前后显示的是同一个对话 |
| 平台挂起空闲的 sandbox，下一个问题接着进行（*较早版本*） | 把 sandbox 的空闲时间设为 60 s，问第一个问题，然后不再操作 | 平台以原因 `Idle` 停止了它；下一次 `ask` 恢复了它，对话接着进行 |
| 反复停止和恢复，文件和进程保留（*较早版本*） | 六个循环：每次停止前留一个标记文件和一个后台进程；恢复到下一次停止之间分别隔 15、15、60、150、300 和 15 s | 每个循环都保留了全部标记和进程；每次停止约 8 s，每次恢复约 1 s |
| 有一次恢复回到了更早的状态（*较早版本*） | 依次执行 `ask --new`、再问两轮、`status`、`egress`、`stop`、`status`、`ask`；这次停止发生在同一个 sandbox 上一次停止并恢复之后约三分钟 | 这次停止用了 29.6 s，而不是约 8 s；恢复之后，sandbox 的内存和磁盘是上一次停止时的：这三分钟里的文件没有了。之后重复同样的顺序，一切都保留了。在 24 个之后检查过状态的循环里（跨各个版本），这种情况出现过一次 |
| 非 HTTP 连接（*较早版本*） | 策略为默认 Deny 时，以及短暂改为默认 Allow 时，从 sandbox 发起到 `github.com:22`、`1.1.1.1:53` 和 `smtp.gmail.com:587` 的 TCP 连接 | 两种策略下都没有连上；只试了这三个 |
| 用中文提问 | README 第 4 步的第三个问题，通过 `tools/sbx.ps1 ... ask` | 用中文、不借助工具，由 LangGraph thread 回答 |
| Foundry 托管的 harness 把写的文件放在哪里（*Foundry 托管的变体*） | 在 Foundry 托管变体较早的一次测试里问默认问题：同一个 `agent/graph.py`，harness agent 用别的指令、五个内置工具全开，在另一个 Foundry 项目里 | harness 写的是 `/home/session/workspace/outputs/mdf_fx.csv`；LangGraph agent 先让 `read_sandbox_file` 读 `outputs/mdf_fx.csv`，被拒绝，因为它只接受普通文件名；再读 `mdf_fx.csv`，harness 找到并打印了它。上面那次 `infra/foundry/verify.ps1` 运行里，harness 写的是 `/home/session/workspace/mdf_fx.csv`；换成本仓库的 harness agent，README 第 8 步的第二个问题在 `jpy.csv` 上也是这样，而且 harness 还试图把文件上传到 Foundry Files，被 Foundry 拒绝 |

## 没有测试的

- 不加 `-Preview`、对一套部署真正运行 `infra/down.ps1` 和 `infra/foundry/down.ps1`。
- Foundry 托管的变体：Foundry 给 harness 的出口网络控制（在 Responsible AI 策略里加 Network 控制，预览），以及通过 Foundry Files 返回文件（需要给 agent 自己的身份分配 Foundry User 角色）。
- 用 macOS 和 Linux 作为运行脚本、LangGraph agent 和 harness 的机器；它们是在 Windows 11 Professional, build 26300 上用 PowerShell 7.6.10 运行的。
- LangGraph agent 和 harness 运行在运行脚本的机器之外，例如运行在一个有自己托管标识的 container app 里。
- Sweden Central 以外的区域，`gpt-5.5` 和 `gpt-4.1-mini` 以外的模型，其他 sandbox 规格。
- Deal Desk 以外的图，以及默认配置下 `bash` 以外的 harness 工具（能力测试只在各自的测试里打开了一部分）。
- 多个 sandbox、多个调用方或同时进行的多个 LangGraph thread，以及负载。
- 加入虚拟网络的 sandbox group、专用终结点，以及开放一个用 Microsoft Entra ID 认证的端口。
- 能力测试里模型故障以外的依赖故障：配额用尽、角色被移除、汇率 API 不可用、`up.ps1` 第 2 步期间 `github.com` 无法访问。
- 等待新角色分配生效：`tools/sbx.py create` 和 `hello` 在平台还拒绝新角色时会重试，而这里的每一套部署都是第一次就成功。
- Azure 门户里的 sandbox 页面：结果都是控制台输出。
- 实现二：实体 PC，以及带 GPU 或 NPU 的 PC；llama.cpp 的其他版本；Windows、macOS 和 Ubuntu 24.04 以外的 Linux 发行版，包括不需要 AppArmor 配置文件 bubblewrap 就能启动命令的系统；Qwen3-8B 以外的模型。
- 实现二：在同一台机器上再次运行 `pc/install.sh`，以及它的选项 `--model`、`--context`、`--threads`、`--port`、`--state` 和 `--python`；这次实测用默认设置运行了一次。
- 实现二：让沙箱里的命令联网访问部分主机（需要 `slirp4netns`）；多个对话或调用方同时运行。
