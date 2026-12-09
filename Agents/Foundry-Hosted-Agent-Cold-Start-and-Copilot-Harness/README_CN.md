# Foundry hosted agent 与 Copilot harness：冷启动、内存快照与空闲恢复实测

[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%E5%B9%B411%E6%9C%8828%E6%97%A5%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![冷启动](https://img.shields.io/badge/%E5%86%B7%E5%90%AF%E5%8A%A8%E4%B8%AD%E4%BD%8D%E6%95%B0-2.39%20s%20%E2%86%92%200.84%20s%EF%BC%88%E5%BC%80%E5%86%85%E5%AD%98%E5%BF%AB%E7%85%A7%EF%BC%89-0078D4)](#结果-1内存快照把新会话的冷启动压到-1-秒左右)
[![记录的请求](https://img.shields.io/badge/%E8%AE%B0%E5%BD%95%E7%9A%84%E8%AF%B7%E6%B1%82-463-0078D4)](results/summary.json)
[![运行方式](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-Python%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E4%B8%AA%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

Ignite 2026 上，微软为跑在 Microsoft Foundry 里的智能体发布了两样东西：一是 hosted agent 的内存快照（memory snapshot），新会话直接从一份准备好的进程副本启动；二是 Microsoft Copilot harness，由微软托管的沙箱来运行带 skills、shell 和文件的 prompt agent。团队要在“自带代码的 hosted agent”和“配置即可的托管 harness 智能体”之间做选择，需要能自己核对的数字：

1. 一个 hosted agent 的新会话要多久才能开始干活？开不开内存快照差多少？和微软说的“P90 1.3 秒”对得上吗？
2. 这段时间花在哪里？
3. 内存快照是在什么时候拍的？多个会话共享同一个准备好的进程吗？
4. hosted agent 会话空闲一段时间后再回来，它还留着什么：文件、进程内存？
5. Copilot harness 对话的第一轮、后续轮次和空闲之后表现如何？
6. Copilot harness 智能体能调用 hosted agent 吗？微软的 BRK240 样例照抄能直接跑通吗？

本仓库用 2026 年 11 月 28 日在瑞典中部（Sweden Central）一个 Foundry 项目里的实测回答这些问题：5 个 hosted agent（一个小的探针智能体和微软 BRK240 样例里的 Deal Economics 智能体，各有开、关内存快照两个版本，另加一个“恢复后钩子”故意失败的探针版本），以及 1 个用同一样例搭建的 Copilot harness 智能体。答案在[实现效果](#实现效果)；测试环境、方法、每一次运行和没有覆盖的范围在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；想在自己的项目里重做一遍，按[操作步骤](#操作步骤)。

<img src="images/official_BRK243_slide8.png" width="900" alt="微软幻灯片，标题 Prompt agents or hosted agents。左侧 Prompt agents：定义智能体，编排由微软维护；右侧 Hosted agents：自带代码和 harness。三行，列为 What you supply、Orchestration、Best fit。第一行 Responses API-based，正式发布：instructions、tools 加知识源；微软托管的循环，跑在 Foundry 托管的基础设施上；最快路径。第二行 Copilot harness，公共预览：skills 和 agent 文件，加 instructions、tools，脚本打包成 skills；托管 harness，由微软维护，你不改它；长时间任务、skills、沙箱或用源代码管理的智能体。第三行 Hosted agents，正式发布：智能体代码和 harness，加依赖，用你的框架；编排由你维护，基础设施由 Foundry 运行；自定义编排、框架选择或需要控制 harness。">

微软怎么划分智能体类型：Ignite 2026 场次 BRK243“How much should you own? Choosing the right agent architecture”的第 8 页（[场次页面](https://ignite.microsoft.com/en-US/sessions/BRK243)、[幻灯片](https://medius.microsoft.com/video/asset/PPT/8ed62341-3a6a-4d9d-af8d-ffecad34b07f)），整页原样展示。录像里讲者把 Copilot harness 这一类叫作 managed（托管）：“we manage the harness for you is why I tend to call this side managed. On the right, you see hosted. That is where we host the harness that you provide to us”（4:58–5:11，[录像字幕](https://medius.microsoft.com/video/asset/Caption/8ed62341-3a6a-4d9d-af8d-ffecad34b07f)），意思是 harness 由微软管，所以叫 managed；hosted 则是微软托管你自己提供的 harness。本测试覆盖表中 Copilot harness 和 Hosted agents 两行。

<img src="images/official_BRK240_recording_23m44s.png" width="900" alt="BRK240 录像截帧：幻灯片标题 Hosted agents announcements，四项。正式发布：共享子网 IP 下更多并发会话。公共预览：用内存快照加快冷启动。即将公共预览：把 hosted agent 部署到自己的 AKS。公共预览：用 Microsoft 365 账号发布自主智能体。">

微软发布了什么：Ignite 2026 场次 BRK240“Build and scale the next generation of AI agents in Microsoft Foundry”公开录像 23:44 的原样截帧（[场次页面](https://ignite.microsoft.com/en-US/sessions/BRK240)、[录像](https://medius.microsoft.com/Embed/video-nc/350e7c06-2901-4dbc-9559-2dd70e8999c1)）。讲者原话：“Next, we're announcing faster cold start time with memory snapshots, now in public preview. Based on our benchmark, our cold start time with memory snapshots for P90 is 1.3 seconds.”（23:35–23:50，[录像字幕](https://medius.microsoft.com/video/asset/Caption/350e7c06-2901-4dbc-9559-2dd70e8999c1)），即内存快照进入公共预览，按微软的基准测试，开快照后冷启动 P90 为 1.3 秒。该场次的[代码仓库](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry)里有本测试复用的 Deal Economics 智能体和 Deal Desk harness 智能体。

<img src="images/test-topology-zh.png" width="900" alt="测试拓扑图。左框：在中国、经公网访问的 Windows 测试 PC，运行 Python 脚本（azure-ai-projects 2.11.0）；虚线框“客户端计时”：从发出请求到第一个和最后一个流式事件；证据每请求一行，经 analyze.py 汇总成 summary.json。右框：瑞典中部的 Microsoft Foundry 项目：项目端点和每个智能体的 Responses 协议；hosted agent 5 个版本（探针智能体快照关、开、开且恢复后钩子失败；BRK240 Deal Economics 快照关、开），每个会话在独立的微型虚拟机里，快照在版本准备阶段为每个版本拍一次；Copilot harness 智能体（gpt-5.5，skills pricing-policy 和 counterproposal，shell 与文件工具，每个对话一个工作区）经项目连接以项目托管标识调用 hosted agent；模型部署 gpt-5.5；虚线框“服务端计时”：x-ms-debug-latency 响应头给出的平台分段。">

图中可以看到：每个请求发往哪里、在哪里计时。客户端计时是调用方看到的时间；服务端计时来自微软在 [Debug a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/debug-hosted-agent#diagnose-invocation-latency) 里说明的 `x-ms-debug-latency-*` 响应头，把一次启动拆成平台处理、微型虚拟机准备、容器就绪和智能体自身响应四段。这是本仓库的原创解释图。

开始之前要知道四件事：

- **一个项目、一个区域、一天、一台客户端。** 每个 hosted agent 都是 1 vCPU、2 GiB，空闲超时 120 秒。每个脚本内的请求逐个发送，但不同脚本的运行相互穿插，有两次两个运行的请求同时在途（见[同时进行的测量](docs/RESULTS_CN.md#同时进行的测量)）。冷启动按“同一会话内相减”计算，连接已建好时 PC 到瑞典中部的网络时间相互抵消；但没有测负载、其他区域和更大的镜像。
- **新建连接的请求不计入。** 脚本把一轮测量的请求都放在同一个 HTTPS 连接上发送。每轮的第一个请求，以及客户端停顿 300 秒以上后的第一个请求，还要新建连接：客户端等到响应头的时间比服务端自己的计时多出 1.8 到 4.5 秒，其他请求只多 0.32 秒（中位数）。这 13 个请求不计入本页的延迟统计，列在[客户端连接](docs/RESULTS_CN.md#客户端连接)。从同一台 PC 另行测量：新连接上的 GET 要 2.30 秒，已建连接上 0.40 秒；客户端停顿 180 秒后原来的连接已经不在（停顿 120 秒时还在）。调用间隔比这更长的调用方，每次都要在下面的启动时间之外再付这笔时间；这是我们的解读，只测了这一台 PC。
- **两个功能都处于公共预览**（见上面 BRK240 和 BRK243 的幻灯片）。Microsoft Learn 的 [Enable memory snapshots for hosted agents](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-hosted-agent-memory-snapshots) 页面带预览声明，Copilot harness 是 prompt agent 的一个预览选项。
- **这是时延和行为测试，不是成本测试。** 2026 年 11 月 28 日的实测共记录 463 个请求（hosted agent 315 个、harness 34 轮、读回存储的延迟值 106 次、读会话状态 8 次），另有 3 次门户运行；模型 token 和活动会话都会计费，2026 年 11 月 28 日这次运行花了多少没有统计。

## 实现效果

六个结果：

1. [内存快照把新会话的冷启动压到 1 秒左右](#结果-1内存快照把新会话的冷启动压到-1-秒左右)：探针智能体中位数从 2.39 秒降到 0.84 秒，微软的 Deal Economics 智能体从 3.88 秒降到 1.08 秒；开快照后 P90 为 1.48 秒和 1.37 秒，微软给的是 1.3 秒。
2. [省下的是容器自己启动的时间](#结果-2省下的是容器自己启动的时间)：按服务端的统计，容器就绪从 1,114 毫秒降到 85 毫秒（探针）、从 2,704 毫秒降到 70 毫秒（Deal Economics）。
3. [快照只拍一次，在版本部署时拍](#结果-3快照只拍一次在版本部署时拍)：开快照版本的 62 个请求都由同一个进程处理，这个进程在第一个请求前 87.5 秒、部署过程中就已启动。
4. [hosted 会话空闲后会重启进程；开了快照，文件也会丢](#结果-4hosted-会话空闲后会重启进程开了快照文件也会丢)：不开快照时 `$HOME` 里的文件 4 次都在，开快照 0 次；进程内存两种都是 0 次。恢复后钩子失败会返回 `session_restore_failed`。
5. [Copilot harness 的对话空闲时被暂停，回来时接着跑](#结果-5copilot-harness-的对话空闲时被暂停回来时接着跑)：9 次空闲恢复全部接着原来的沙箱运行（文件 5 次都在，后台进程 2 次都还在跑）；客户端连接已建好时，空闲后第一个事件中位数 1.90 秒（4 轮）。
6. [harness 智能体能调用 hosted agent，但要改微软样例的一处](#结果-6harness-智能体能调用-hosted-agent但要改微软样例的一处)：OpenAPI 工具必须走项目连接；样例里的内联托管标识认证会被拒绝。

数据来源：2026 年 11 月 28 日在瑞典中部（Sweden Central）一个 Microsoft Foundry 项目里记录的实测数据（463 个 API 请求和 3 次门户运行）。完整环境、方法和逐轮明细见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)，脚本与离线检查见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)，原始数据见 [`results/summary.json`](results/summary.json)、[`results/rows/`](results/rows/) 和 [`results/portal_runs.json`](results/portal_runs.json)。

### 结果 1：内存快照把新会话的冷启动压到 1 秒左右

<img src="images/cold-start-zh.png" width="900" alt="每个会话冷启动的点图，单位秒，0 到 6。探针智能体快照关：19 个会话，中位数 2.39 秒，P90 2.63 秒；另有一个空心点 5.14 秒，是这一轮的第一个会话，它的请求同时建立了客户端连接。探针智能体快照开：20 个会话，中位数 0.84 秒，P90 1.48 秒。Deal Economics 快照关：7 个会话，中位数 3.88 秒，P90 4.55 秒；另有一个空心点 5.72 秒。Deal Economics 快照开：8 个会话，中位数 1.08 秒，P90 1.37 秒。红色虚线在 1.3 秒处，标出 BRK240 给出的开快照 P90。">

一个点代表一个会话。一个会话的冷启动 = 它第一个请求收到第一个流式事件的时间，减去同一会话后两个热请求的平均值。第一个事件在智能体调用模型之前发出，所以不含模型时间。空心点是每轮测量的第一个会话，它的请求同时建立了客户端连接，不计入下表（见[客户端连接](docs/RESULTS_CN.md#客户端连接)）。

| 智能体，内存快照 | 计入统计的会话 | 冷启动中位数 | 冷启动 P90 | 冷启动最慢 | 超过 2 秒的会话 |
|---|---|---|---|---|---|
| 探针智能体，关 | 20 个中 19 个 | 2.39 秒 | 2.63 秒 | 2.93 秒 | 19 |
| 探针智能体，开 | 20 个中 20 个 | 0.84 秒 | 1.48 秒 | 2.36 秒 | 1 |
| Deal Economics（BRK240），关 | 8 个中 7 个 | 3.88 秒 | 4.55 秒 | 5.06 秒 | 7 |
| Deal Economics（BRK240），开 | 8 个中 8 个 | 1.08 秒 | 1.37 秒 | 1.44 秒 | 0 |

看点：

- **启动越重，快照省得越多。** 探针智能体只导入两个包；Deal Economics 还要加载 Agent Framework、定价引擎和交易登记表，不开快照时冷启动更长（3.88 秒对 2.39 秒）。开快照后两者都在 1 秒左右。
- **微软的 P90 1.3 秒和我们的数接近，但不是同一种测法。** BRK240 没公布测法。我们的是客户端相减、去掉网络后的值；服务端对同类启动的统计（从收到请求到发出响应头）见结果 2。我们的 P90 在按快慢排好序的会话之间线性插值；Deal Economics 只有 7 或 8 个会话，P90 落在最慢的两个会话之间，按最近秩（nearest-rank）法则就是最慢的那个：开快照 1.44 秒，不开 5.06 秒。探针智能体的 1.48 秒由同一项目里创建 harness 智能体期间测的两个会话决定（见[同时进行的测量](docs/RESULTS_CN.md#同时进行的测量)）。
- **调用方总共要等多久。** Deal Economics 新会话回答“Model Northwind's ask.”，不开快照 8.81 秒、开快照 6.22 秒（会话第一个请求的中位数，含模型调用）；同一会话后续请求为 4.54 秒和 4.70 秒。快照缩短的是启动，不是模型调用。
- **部署后的第一个会话**：开快照 2.18 秒（探针智能体，1 个会话）。不开快照的版本在那一轮里第一个被调用，走的是新建连接，它的 5.77 秒不能拿来比较。
- **部署本身**（从创建调用到 `active`）5 个版本用了 81.2 到 115.9 秒；开快照的版本没有更慢（81.2 秒、105.5 秒，不开的是 115.9 秒、94.2 秒），各只部署一次。

### 结果 2：省下的是容器自己启动的时间

<img src="images/latency-breakdown-zh.png" width="900" alt="堆叠条形图，单位毫秒，取 n 个请求的平均值，来自 x-ms-debug-latency 响应头。探针智能体快照关新会话，n=9：预处理 104，基础设施准备 1,352，容器就绪 1,114，容器响应 280，合计 2,849 毫秒。探针智能体快照开，n=10：110、585、85、424，合计 1,203 毫秒。Deal Economics 快照关，n=4：106、1,111、2,704、266，合计 4,186 毫秒。Deal Economics 快照开，n=5：256、618、70、394，合计 1,338 毫秒。探针快照关空闲后恢复，n=1：合计 2,465 毫秒。探针快照开空闲后恢复，n=2：合计 1,313 毫秒。已在运行的会话里的热请求，n=20：合计 220 毫秒。">

这一组请求都带 `x-ms-debug-latency-enabled: true`，服务端在响应里给出自己的分段，单位毫秒。四段相加等于 `x-ms-debug-latency-response-begin-ms`，即从服务端接受请求到发出响应头的时间，所以条形图用平均值。事后用 GET 按响应 ID 读回，106 个响应的存储值和原始响应头全部一致。同时建立了客户端连接的请求不计入：两组快照关的新会话各 1 个，空闲后恢复 1 个。

| 会话启动类型（服务端报告） | 请求数 | 平台预处理 | 基础设施准备（微型虚拟机） | 容器就绪 | 容器响应 | 到发出响应头的总时间 |
|---|---|---|---|---|---|---|
| 探针智能体，快照关：新会话（`cold`） | 9 | 104 毫秒 | 1,352 毫秒 | 1,114 毫秒 | 280 毫秒 | 2,849 毫秒 |
| 探针智能体，快照开：新会话（`cold`） | 10 | 110 毫秒 | 585 毫秒 | 85 毫秒 | 424 毫秒 | 1,203 毫秒 |
| Deal Economics，快照关：新会话（`cold`） | 4 | 106 毫秒 | 1,111 毫秒 | 2,704 毫秒 | 266 毫秒 | 4,186 毫秒 |
| Deal Economics，快照开：新会话（`cold`） | 5 | 256 毫秒 | 618 毫秒 | 70 毫秒 | 394 毫秒 | 1,338 毫秒 |
| 探针智能体，快照关：空闲后恢复（`resume`） | 1 | 101 毫秒 | 901 毫秒 | 1,096 毫秒 | 367 毫秒 | 2,465 毫秒 |
| 探针智能体，快照开：空闲后恢复（`resume`） | 2 | 127 毫秒 | 596 毫秒 | 51 毫秒 | 540 毫秒 | 1,313 毫秒 |
| 探针智能体：已在运行的会话里的请求（`warm`） | 20 | 103 毫秒 | 无 | 无 | 117 毫秒 | 220 毫秒 |

看点：

- **快照去掉的是“容器就绪”这一段**，即从微型虚拟机创建到容器报告就绪。不开快照时这一段是 Python 进程启动和导入；开快照后变成一次恢复，平均 51 到 85 毫秒。
- **开快照的版本，微型虚拟机准备也更快**（585 毫秒对 1,352 毫秒，618 毫秒对 1,111 毫秒）。原因文档没有说明，这里只记录服务端报告的数字。
- **空闲后恢复和新会话的代价差不多**，因为进程要重新起来（见结果 4）。

### 结果 3：快照只拍一次，在版本部署时拍

探针智能体在开始服务之前生成一个随机值 `startup_nonce`，并记下进程启动时间。Learn 原文：“Memory snapshots move reusable initialization into agent-version preparation. Foundry captures the initialized process as a shared startup baseline, then restores that baseline for new session sandboxes.”，即内存快照把可复用的初始化挪到版本准备阶段，Foundry 把初始化好的进程拍成共享的启动基线，新会话的沙箱都从这份基线恢复。

| 探针智能体版本 | 请求数 | 看到的不同进程启动时间 | 进程启动时间 | 部署窗口（创建调用到 `active`） |
|---|---|---|---|---|
| 快照开 | 62 | 1 | 13:58:42 UTC，比第一个请求早 87.5 秒 | 13:57:25–13:58:46 UTC |
| 快照关 | 62 | 21 | 每个会话一个新的，都在该会话第一个请求到达之后 | 13:56:50–13:58:46 UTC |

<img src="images/ui_hosted_snapshot_on_playground.png" width="900" alt="Foundry 门户，智能体 ha-echo-on 的 Playground。发送 ping，回复 JSON：echo ping，file_token null，memory_token null，memory_writes 0，restored_at 一个时间戳，restores 1，startup_nonce 243b91cfdb0ed559，startup_wall 一个时间戳，proc_uptime_s 3，pid 36，host adc-sandbox，home /root。右侧 Logs 面板显示该会话的 Log stream，会话 ID 已遮盖。">

在 Foundry 门户里做同样的检查（API 测试约一小时后）：开快照版本在 Playground 新开的会话，回复的 `startup_nonce` 仍是 API 测试 62 个请求看到的 243b91cfdb0ed559，`restores: 1` 由恢复后钩子写入。会话 ID 已遮盖。

<img src="images/ui_hosted_snapshot_off_playground.png" width="900" alt="Foundry 门户，智能体 ha-echo-off 的 Playground。发送 ping，回复 JSON：restored_at null，restores 0，startup_nonce d9121cccf26900d1，proc_uptime_s 2.62，home /home/session。">

不开快照的版本在同一个 Playground 里：`startup_nonce` 是其他会话都没出现过的新值，`restores: 0`，进程只运行了 2.62 秒，因为它是为这个会话启动的。它的主目录是 `/home/session`，即会话的持久文件系统；开快照的版本以 `/root` 运行。

### 结果 4：hosted 会话空闲后会重启进程；开了快照，文件也会丢

每个会话先把一个随机令牌写进 `$HOME/state.txt` 和进程内存，空闲一段时间（中位数 326 秒和 328 秒；空闲超时是 120 秒），再用同一个 `agent_session_id` 调用。Learn 的提醒：“A memory snapshot is a prepared starting point, not a checkpoint of an ongoing session.”以及“Snapshot-enabled sessions don't preserve changes to process memory or local files, including `$HOME`, across this idle-and-resume cycle.”，即内存快照只是准备好的起点，不是会话进行中的检查点；开快照的会话经历“空闲—恢复”后，进程内存和本地文件（包括 `$HOME`）的改动都不保留。

| 探针智能体，内存快照 | 会话数 | 空闲后第一个事件（中位数） | 下一个请求 | `$HOME` 文件保留 | 进程内存里的值保留 | 恢复后的进程 |
|---|---|---|---|---|---|---|
| 关 | 4 | 3.03 秒 | 0.55 秒 | 4 次中 4 次 | 4 次中 0 次 | 新进程，已运行 1.84 秒（中位数） |
| 开 | 4 | 1.95 秒 | 0.63 秒 | 4 次中 0 次 | 4 次中 0 次 | 又回到版本快照：启动值与原来相同 4 次中 4 次 |

看点：

- **两种都不保留进程。** 不开快照，会话保留文件但进程重新启动；开快照，会话从版本快照重新开始，会话期间写的文件也没了。要跨空闲保留的状态应该放在沙箱外面，这也是 Learn 的建议。
- **会话接口一直显示 `active`。** 空闲等待之后对 8 个会话做 GET，8 个都返回 `active`，尽管下一个请求实际启动了新进程。
- **恢复后钩子失败，会话就停在那里。** 恢复后钩子会抛异常的版本，第一个请求 3.84 秒后返回 HTTP 400：`session_restore_failed`，“The agent's after-restore hook failed, so the restored session cannot serve requests. The hook returned HTTP status 500.”（恢复后钩子失败，恢复出来的会话不能处理请求；钩子返回 HTTP 500）。这是 Learn 检查清单（[Check latency and restore behavior](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-hosted-agent-memory-snapshots#check-latency-and-restore-behavior)）的第 6 步。

### 结果 5：Copilot harness 的对话空闲时被暂停，回来时接着跑

<img src="images/harness-idle-zh.png" width="900" alt="点图。横轴：对话空闲时长，0 到 26 分钟。纵轴：沙箱 /proc/uptime 走了多少秒，0 到 1,600 秒。虚线表示沙箱一直运行时点应落的位置。9 个点都在 128 到 195 秒之间，对应空闲约 4、7、10、20、25 分钟。图例：场景对话空闲 20、25 分钟，文件仍在；3 个新对话空闲 10 分钟，令牌文件仍在；2 个新对话空闲 7、4 分钟，后台进程仍在运行。">

harness 智能体的每一轮都按 Learn 的要求，带着对话（conversation）发到它的智能体端点。空闲后的那一轮里，智能体在沙箱中执行 `cat /proc/uptime`，并读取同一对话早先创建的文件，或检查早先启动的后台进程。

| Copilot harness 的一轮 | 轮数 | 第一个事件（中位数） | 服务端报告的会话启动类型 |
|---|---|---|---|
| 新对话的第一轮 | 12 | 2.69 秒 | `cold` |
| 对话活跃时的后续轮次 | 5 | 0.62 秒 | |
| 对话空闲 4 到 10.5 分钟后的一轮，客户端连接已建好 | 4 | 1.90 秒（最快 1.78 秒，最慢 2.00 秒） | `resume` |
| 对话空闲 4 到 25 分钟后的一轮，且是客户端自己停顿后的第一个请求（新建连接） | 5 | 4.88 秒（最快 4.54 秒，最慢 8.03 秒） | `resume` |
| 恢复之后紧接着的一轮 | 5 | 0.94 秒 | `warm` |

看点：

- **沙箱是被暂停，不是被重启。** 9 段空闲长 257 到 1,507 秒，沙箱的 uptime 只走了 128 到 195 秒（中位数 142 秒），一次也没归零。也就是说，每轮结束后沙箱再运行两三分钟，然后停止计时，直到下一轮；这是我们从数字得出的解读。Learn 只说 Foundry 可以让沙箱空闲和恢复，没有给出时间。
- **哪些保留了，Learn 承诺了什么。** 空闲前写的文件 5 次都读回来了；空闲前启动的 `sleep` 进程 2 次都还在运行，进程号不变。Learn 只承诺工作区：“Foundry can idle, resume, or replace the sandbox without changing the conversation. Workspace state survives normal idle, resume, and replacement operations.”（[Use the Microsoft Copilot harness with prompt agents](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#understand-conversations-workspaces-and-sandboxes)），即 Foundry 可以让沙箱空闲、恢复或换一个新的，对话不变，工作区状态在这些操作后都保留。沙箱若被换掉，进程不会保留；Learn 建议把重要的产出放到 Foundry Files 或其他持久服务。开快照的 hosted agent 连文件都不保留（结果 4）。
- **唤醒一个被暂停的对话约 2 秒。** 客户端连接已建好时，空闲后的一轮 1.78 到 2.00 秒就有第一个事件，对话活跃时是 0.62 秒。另外 5 轮更慢，它们是客户端自己停顿 4 到 25 分钟后的第一个请求，还要新建连接。其中带延迟响应头的 3 轮，服务端自己计了 2,621 到 3,573 毫秒（连接已建好时是 1,467 到 1,683 毫秒），多出来的主要是平台预处理（1,227 到 2,061 毫秒）；其余时间花在服务端计时之外。
- **新对话也不是从零开始。** 在第一条 shell 命令执行时，沙箱的 uptime 比对话存在的时间多 6 到 8 秒；服务端报告容器就绪平均 143 毫秒（n=5）；沙箱里 `data` 和 `outputs` 两个目录的时间是 14:03:46 UTC，正是创建这个智能体版本的时候。Learn 没有说明 harness 如何准备沙箱；“从快照恢复”和“预先准备好的沙箱池”都与这些现象相符。
- **对话之间相互隔离。** 新对话去找场景对话写的文件，找不到。
- **不用构建容器。** harness 智能体在创建调用后 28.9 秒就是 `active`；hosted agent 版本用了 81.2 到 115.9 秒。

### 结果 6：harness 智能体能调用 hosted agent，但要改微软样例的一处

<img src="images/ui_harness_tools_skills.png" width="900" alt="Foundry 门户，智能体 deal-desk-harness：Tools 区域有 deal_economics（OpenAPI tool）和 Harness tools（Built-in tool），下面是 skills counterproposal 和 pricing-policy。">

本测试的 harness 智能体在 Foundry 门户里的样子：OpenAPI 工具 `deal_economics`（调用 hosted agent `deal-economics-on`）、内置的 harness 工具（与 BRK240 一样，shell 和文件读写开，网页和子智能体关），以及 BRK240 仓库里的两个 skills。

<img src="images/ui_harness_playground_reply.png" width="900" alt="Foundry 门户 deal-desk-harness 的 Playground。回答：Decision，反报价或升级给人审批；Deal System toolbox 在本环境未连接。Ask：18% 返利、Net-90、24 个月价格保护、120 万美元 MDF，毛利率 26.4%，低于 32.0% 底线 5.6 个点；需 CFO Morgan 审批。推荐反报价：12% 返利加 2% 增长激励、Net-60、带 CPI 上限的 12 个月价格保护、90 万美元 MDF，毛利率 33.1%，保留客户所要价值的 85.1%；需 VP Finance Dana 审批。回答下方：gpt-5.5、25s、95565t，以及步骤 skill、function、message、openapi_call、openapi_call_output、view。">

<img src="images/ui_harness_trace.png" width="900" alt="同一次运行在 Foundry 门户里的 trace：状态 Completed，耗时 25 秒，按顺序列出步骤 skill、function、message、skill、function、openapi_call、openapi_call_output、view 等，以及这次运行的输入和输出。">

在门户 Playground 里问同一个问题，以及门户给这次运行记录的 trace：harness 加载 skills，经 OpenAPI 工具调用 hosted agent 并轮询结果；这次回答用了 25 秒、95,565 个 token。通过 API 问同一个问题用了 28.9 秒、11 次工具调用、144,442 个输入 token，其中 119,808 个命中提示缓存。两次都给出：报价方案毛利率 26.4%，底线 32%，推荐反报价 33.1%。对话 ID 和响应 ID 已遮盖。

看点：

- **需要改的一处。** BRK240 给 OpenAPI 工具配的是 `managed_identity` 认证。对 harness 智能体，服务端拒绝了：“OpenAPI tools on an agent with kind 'prompt' and a managed Copilot harness do not support 'managed_identity' auth. Use 'project_connection' auth with a project managed identity connection instead.”，即带托管 harness 的 prompt agent，其 OpenAPI 工具不支持 `managed_identity` 认证，要改用基于项目托管标识连接的 `project_connection` 认证。改法：建一个 OpenAPI 项目连接（认证类型 `ProjectManagedIdentity`，audience `https://ai.azure.com`），给项目的托管标识在项目上分配 Foundry Agent Consumer 角色，工具改用 `project_connection` 认证（[`scripts/harness_connection.py`](scripts/harness_connection.py)、[`scripts/harness_setup.py`](scripts/harness_setup.py)）。
- **没有部署的部分。** 样例里的 Deal System toolbox 跑在讲者电脑上、经 dev tunnel 暴露，本测试没有部署；指令里告诉了智能体，回答里也写着“The Deal System toolbox is not connected in this environment”。harness 用的模型是 gpt-5.5，样例用的是 gpt-6.1-sol。

| 想看 | 去哪里 |
|---|---|
| 测试环境、方法、每一次运行、没有测试的范围 | [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) |
| 每个脚本做什么，离线测试查什么、证明不了什么 | [`docs/TESTING_CN.md`](docs/TESTING_CN.md) |
| 本页每个数字对应的数据 | [`results/summary.json`](results/summary.json)，每个请求一行的 [`results/rows/`](results/rows/)，门户运行记录 [`results/portal_runs.json`](results/portal_runs.json) |
| hosted agent 的配置 | [`config/hosted_agents.json`](config/hosted_agents.json)；探针智能体在 [`agents/echo_state/`](agents/echo_state/) |
| 图片从哪里来 | [`images/SOURCES.json`](images/SOURCES.json)、[`NOTICE.md`](NOTICE.md) |

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 你的电脑；2026 年 12 月 8 日在 Windows 11、Python 3.13.17 上实测 | 不到 1 秒：`Ran 20 tests`、`OK (skipped=2)`；两个 `CodePackage` 测试需要 azure-ai-projects，实测时没有安装 | 不产生 Azure 费用 |
| 获取微软 BRK240 样例（第 3 步） | 你的电脑，从 GitHub 获取 | 未记录 | 不产生 Azure 费用 |
| 部署 5 个 hosted agent 版本（第 4 步） | 瑞典中部的 Foundry 项目；远程构建，每个版本 1 vCPU、2 GiB | 5 个版本共 2.6 分钟，13:56:50–13:59:26 UTC；每个版本从创建调用到 `active` 用了 81.2 到 115.9 秒 | 没有记录虚拟机规格和价格 |
| 部署后立即开的新会话，然后测冷启动（第 5 步） | 同一个项目，从在中国的 Windows 11 PC 调用；探针智能体和 Deal Economics，每个会话 1 vCPU、2 GiB；Deal Economics 调用 `gpt-5.5`（Global Standard） | 部署后的 9 个请求不到 1 分钟；冷启动的 168 个请求用了 8 分钟 | 没有记录虚拟机规格；活动会话和 `gpt-5.5` 的 token 计费，没有记录价格 |
| hosted 空闲后恢复（第 5 步） | 同一个项目和 PC；探针智能体 | 32 个请求加 8 次会话状态读取，共 6 分钟，其中 300 秒是等会话空闲 | 没有记录虚拟机规格；活动会话计费，没有记录价格 |
| 服务端分段，以及读回存储值（第 5 步） | 同一个项目和 PC；探针智能体和 Deal Economics | 106 个请求加 106 次读回，共 14 分钟，含恢复部分的 300 秒等待 | 没有记录虚拟机规格；活动会话和 `gpt-5.5` 的 token 计费，没有记录价格 |
| 连接探测（第 5 步） | 同一台 PC；只读 GET 项目的智能体列表 | 6 分钟，15:50–15:56 UTC，大部分是被测的客户端停顿 | 没有记录价格 |
| harness 准备：skills、项目连接、角色分配、智能体（第 6 步） | 同一个项目 | 1.5 分钟，14:02:30–14:03:58 UTC；智能体在创建调用后 28.9 秒变为 `active` | 没有记录价格 |
| harness 的各轮（第 6 步） | 同一个项目和 PC；harness 沙箱（规格未记录），模型 `gpt-5.5` | 共 34 轮，大部分时间在等空闲：`coldwarm` 和 `scenario` 7 分钟，场景对话的两次恢复加 `isolate` 26 分钟，`persist` 11 分钟，`procs` 和 `procs_check` 12 分钟 | 没有记录虚拟机规格；`gpt-5.5` 的 token 计费（仅 Northwind 那一轮就用了 144,442 个输入 token），没有记录价格 |
| 门户 Playground 运行 | Foundry 门户，同一个项目 | 3 次运行，15:10–15:15 UTC；harness 那次用了 25 秒、95,565 个 token | 没有记录价格 |
| 把逐请求记录汇总成数字（第 7 步） | 你的电脑 | 未记录；离线测试会用 `analyze.py` 处理已发布的记录，整套离线测试不到 1 秒 | 不产生 Azure 费用 |
| 删除这些步骤创建的东西（第 8 步） | 你的电脑，操作 Foundry 项目 | 未记录；测试结束后运行过列出模式，删除模式没有运行 | 没有记录价格 |
| 整次测试，第 4 到 6 步 | 瑞典中部，从一台在中国的 Windows 11 PC 调用 | 88 分钟，13:56:50–15:24:25 UTC，第 5、6 步的运行相互穿插；连接探测在 15:50 开始 | 没有统计 |

数据来源：部署时间取自 [`results/rows/deploy.json`](results/rows/deploy.json) 里的创建时间和 `active` 时间，harness 智能体的 28.9 秒取自 [`results/rows/harness_agent.json`](results/rows/harness_agent.json)。其他时间取自对应运行的逐请求记录，从第一个请求开始算到最后一个请求结束，按分钟取整：[`canary_echo.jsonl`](results/rows/canary_echo.jsonl) 和 [`canary_deal.jsonl`](results/rows/canary_deal.jsonl)；[`cold_echo.jsonl`](results/rows/cold_echo.jsonl) 和 [`cold_deal.jsonl`](results/rows/cold_deal.jsonl)；[`resume_echo.jsonl`](results/rows/resume_echo.jsonl)；[`lat_canary.jsonl`](results/rows/lat_canary.jsonl)、[`lat_echo.jsonl`](results/rows/lat_echo.jsonl)、[`lat_deal.jsonl`](results/rows/lat_deal.jsonl) 和 [`lat_resume.jsonl`](results/rows/lat_resume.jsonl)，以及读回记录 [`lat_canary_stored.jsonl`](results/rows/lat_canary_stored.jsonl)、[`lat_echo_stored.jsonl`](results/rows/lat_echo_stored.jsonl)、[`lat_deal_stored.jsonl`](results/rows/lat_deal_stored.jsonl) 和 [`lat_resume_stored.jsonl`](results/rows/lat_resume_stored.jsonl)；[`connection_probe.jsonl`](results/rows/connection_probe.jsonl)；[`harness_turns.jsonl`](results/rows/harness_turns.jsonl)。harness 准备没有逐请求记录，它的时间段和每次运行的时刻见[每一次运行](docs/RESULTS_CN.md#每一次运行)。门户运行的时间取自 [`images/SOURCES.json`](images/SOURCES.json) 里截图的拍摄时间，门户显示的数字在 [`results/portal_runs.json`](results/portal_runs.json)。离线测试的时间来自 2026 年 12 月 8 日运行 3 次 `python -m unittest discover -s tests`，unittest 每次报告 0.078 到 0.088 秒。没有哪个阶段记录了 Azure 虚拟机规格，所以用不上 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）。hosted agent 会话和 `gpt-5.5` 的 token 都计费；本目录没有文件记录它们的价格，2026 年 11 月 28 日这次运行花了多少钱也没有汇总（见[没有覆盖的范围](docs/RESULTS_CN.md#没有覆盖的范围)）。这些时间包含第 5、6 步的空闲等待，不包含每次运行第一个请求之前的几秒和运行之间的间隔。费用一栏没有计入存储、网络、`gpt-5.5` 的 token 和活动会话。

## 操作步骤

以下步骤在你自己的 Foundry 项目里重做本测试。它们会创建 5 个 hosted agent、1 个 harness 智能体、2 个 skills、1 个项目连接和 1 个角色分配，最后一步把它们删掉。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码，跑离线测试 | `git clone`、`python -m unittest` | 2 分钟 |
| 2 | 你的电脑 | 登录，设置四个变量 | `az login` | 2 分钟 |
| 3 | 你的电脑 | 按测试用的提交获取微软 BRK240 样例 | `pwsh -File scripts/get_brk240.ps1` | 1 分钟 |
| 4 | Foundry | 部署 5 个 hosted agent 并核对配置 | `python scripts/deploy_agents.py`、`python scripts/show_versions.py` | 3 分钟 |
| 5 | Foundry | 计时新会话、服务端分段、空闲后恢复和客户端连接 | `python scripts/measure_cold.py`、`measure_latency_headers.py`、`resume_test.py`、`connection_probe.py` | 35 分钟 |
| 6 | Foundry | 创建 harness 智能体并跑它的各轮 | `python scripts/harness_connection.py`、`harness_setup.py`、`harness_measure.py` | 60 分钟，大部分在等待 |
| 7 | 你的电脑 | 把逐请求记录汇总成数字 | `python scripts/analyze.py` | 几秒 |
| 8 | Foundry | 删除这些步骤创建的东西 | `python scripts/remove_test_resources.py --delete` | 1 分钟 |

这些时间是首次运行的估计；第 5、6 步大部分时间花在等会话空闲上。

前提条件：

- **一个同时支持 hosted agent 和 Copilot harness 预览的区域里的 Foundry 项目。** 本测试用瑞典中部；请到 Microsoft Learn 核对区域列表（[hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions)、[Copilot harness](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview)）。项目需要系统分配的托管标识和一个模型部署；本测试用 `gpt-5.5`，Global Standard。
- **权限。** 本测试以订阅 Owner 身份运行。创建智能体需要项目上允许该操作的 Foundry 角色（[Deploy a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent) 列出了角色）；第 6 步还要在项目上建项目连接和角色分配，需要该处的 Owner 或 User Access Administrator。
- **工具。** Windows 或 Linux，Python 3.13、Azure CLI、Git，第 3 步还要 PowerShell 7（`pwsh`）。实测环境：Windows 11，Python 3.13.15，azure-ai-projects 2.11.0，azure-identity 1.27.0。
- **费用。** 第 4 到 6 步会调用模型部署（Deal Economics 和 harness 智能体都调用 `gpt-5.5`），并让会话短时间处于活动状态，两者都计费。步骤结束后没有东西持续运行：会话在空闲超时后被挂起。

### 1. 获取代码，跑离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness
cd Agents/Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness

python -m venv .venv
.venv\Scripts\activate          # Linux: source .venv/bin/activate
python -m pip install azure-ai-projects==2.11.0 azure-identity==1.27.0 requests
python -m unittest discover -s tests
```

离线测试不需要登录，最后输出：

```text
Ran 20 tests in <n>s

OK
```

### 2. 登录并设置变量

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:FOUNDRY_PROJECT_ENDPOINT = "https://<account>.services.ai.azure.com/api/projects/<project>"
$env:AZURE_RESOURCE_GROUP     = "<resource group of the Foundry account>"
$env:MODEL_DEPLOYMENT         = "gpt-5.5"     # 你项目里的部署名
$env:HARNESS_MODEL            = "gpt-5.5"
```

项目端点在 Foundry 门户的项目概览页上。脚本从 Azure CLI 取令牌，不读取任何密钥。

### 3. 获取微软 BRK240 样例

```powershell
pwsh -File scripts/get_brk240.ps1
```

```text
BRK240 commit 6e62b97599969a24d566557f6ffac467250e6076 -> <repo>\agents\deal_economics (24 files)
```

脚本按本测试用的提交检出场次仓库的 `src/deal-economics` 和 `src/deal-desk`，把 Deal Economics 智能体，即该提交下 [`src/deal-economics`](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry/tree/6e62b97599969a24d566557f6ffac467250e6076/src/deal-economics) 里的 24 个文件，复制到 `agents/deal_economics/`，并在它的 `requirements.txt` 末尾加两行：`azure-ai-agentserver-core==2.3.0` 和 `azure-ai-agentserver-responses==2.4.0`，即 Learn 列出的支持快照的包版本。这是对微软代码的唯一改动。

### 4. 部署 hosted agent

```powershell
python scripts/deploy_agents.py config/hosted_agents.json out/deploy
python scripts/show_versions.py
```

`deploy_agents.py` 把每个智能体目录打包，从代码创建版本（远程构建、Python 3.13、1 vCPU、2 GiB、空闲超时 120 秒、`enable_memory_snapshot` 为 true 或 false），并等到每个版本变成 `active`：

```text
<time> STATUS agent=ha-echo-on version=1 status=active t+81s
<time> DONE {"ha-echo-off": ["active", 115.9], "ha-echo-on": ["active", 81.2], ...}
```

Foundry 门户不显示版本的内存快照设置，`show_versions.py` 从服务端读出来：

```text
{"agent": "ha-echo-on", "version": "1", "status": "active", "kind": "hosted", "enable_memory_snapshot": true, "cpu": "1", "memory": "2Gi", "idle_timeout_seconds": 120, "runtime": "python_3_13"}
```

### 5. 计时新会话和空闲后恢复

```powershell
python scripts/measure_cold.py out/rows canary_echo 1 1 scripts/prompt_echo.txt ha-echo-off ha-echo-on ha-echo-badhook
python scripts/measure_cold.py out/rows cold_echo 20 2 scripts/prompt_echo.txt ha-echo-off ha-echo-on
python scripts/measure_cold.py out/rows cold_deal 8 2 scripts/prompt_deal.txt deal-economics-off deal-economics-on
python scripts/measure_latency_headers.py cold out/rows lat_echo 10 2 scripts/prompt_echo.txt ha-echo-off ha-echo-on
python scripts/measure_latency_headers.py cold out/rows lat_deal 5 2 scripts/prompt_deal.txt deal-economics-off deal-economics-on
python scripts/measure_latency_headers.py resume out/rows lat_resume 2 300 ha-echo-off ha-echo-on
python scripts/resume_test.py out/rows resume_echo 4 300 ha-echo-off ha-echo-on
foreach ($l in 'lat_echo', 'lat_deal', 'lat_resume') { python scripts/measure_latency_headers.py stored out/rows $l }
python scripts/connection_probe.py out/rows
```

每个请求打印一行，例如：

```text
<time> r9 ha-echo-on cold 200 first_event=1.2079s total=1.2083s | pre=105 start=cold begin=882 resp=193 infra=511 ready=73
```

第一条命令在部署后立即给每个探针版本各开一个会话；`ha-echo-badhook` 应当返回 `400` 和 `session_restore_failed`。每个请求都追加到 `out/rows` 下的 `.jsonl` 文件；中途停下的运行可以换一个标签继续，再把记录合并。

### 6. 创建 harness 智能体并跑各轮

```powershell
python scripts/harness_connection.py out/harness
$env:HARNESS_CONNECTION_ID = "<the CONNECTION_ID line printed by the previous command>"  # 上一条命令打印的 CONNECTION_ID
python scripts/harness_setup.py .brk240 out/harness
python scripts/harness_measure.py coldwarm out/rows 5
python scripts/harness_measure.py scenario out/rows
python scripts/harness_measure.py persist out/rows 3 600
python scripts/harness_measure.py procs out/rows 2 420
python scripts/harness_measure.py procs_check out/rows       # 空闲 5 分钟后再执行一次
python scripts/harness_measure.py isolate out/rows
```

`harness_connection.py` 创建结果 6 里的项目连接和角色分配；`harness_setup.py` 上传两个 skills、创建智能体，并写出 `out/harness/harness_agent.json`（不含 ID 的配置）。`scenario` 的四轮依次问政策问题、问 Northwind 报价、写 `notes/northwind.md`、读沙箱 uptime；等待一段时间后，用 `python scripts/harness_measure.py resume out/rows out/rows/scenario_state.json resume1` 在同一对话里再问一次。

看到下面这样的行，说明这一步成功了（取自本次测试，时间和 ID 换成了占位符）：

```text
CONNECTION_ID=/subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.CognitiveServices/accounts/<account>/projects/<project>/connections/deal-economics-mi
<time> AGENT deal-desk-harness version=1 status=active after 28.91s
<time> coldwarm1_turn1 200 response.completed first_event=2.8294s first_text=4.1216s total=4.2861s tools=[]
<time> scenario_hosted 200 response.completed first_event=0.6318s first_text=5.4408s total=28.8684s tools=['function_call:skill', ..., 'openapi_call:deal_economics', ...]
```

`scenario_hosted` 这一行的 tools 里必须有 `openapi_call:deal_economics`，说明 harness 智能体调用了托管智能体。

### 7. 把逐请求记录汇总成数字

```powershell
python scripts/record_environment.py out/rows <region> "<where your PC is>"  # 填写你的电脑所在位置
Copy-Item out/deploy/deploy.json out/rows/
Copy-Item out/harness/harness_agent.json out/rows/
python scripts/analyze.py out/rows out/summary.json
python scripts/publish_rows.py out/rows out/public_rows     # 去掉会话、对话和请求 ID 的副本
```

`out/summary.json` 的键与 [`results/summary.json`](results/summary.json) 相同，可以逐行对比。缺少任何一个记录文件时，`analyze.py` 会报出文件名并停止。

### 8. 删除这些步骤创建的东西

```powershell
python scripts/remove_test_resources.py            # 只列出存在的项
python scripts/remove_test_resources.py --delete   # 删除
```

列出模式检查 10 项：6 个智能体、2 个 skills、项目连接和角色分配（[`scripts/remove_test_resources.py`](scripts/remove_test_resources.py)）。本测试结束后运行过列出模式，输出没有记录。删除模式没有运行：本次测试的资源保留着。

### 某一步停下来时

| 看到 | 处理 |
|---|---|
| `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'`（或 `AZURE_RESOURCE_GROUP`、`HARNESS_CONNECTION_ID`） | 在运行脚本的同一个终端里设置第 2 步的变量，以及第 6 步的 `HARNESS_CONNECTION_ID` |
| `deal-economics-off: environment variable not set for ['AZURE_AI_MODEL_DEPLOYMENT_NAME']` | 设置 `MODEL_DEPLOYMENT`（第 2 步） |
| `deal-economics-off: source folder ...agents\deal_economics not found` | 先做第 3 步 |
| `ha-echo-badhook` 返回 `400`，带 `session_restore_failed` | 正常：这个版本的恢复后钩子是故意失败的（结果 4） |
| 每次运行的第一个请求比其他请求慢几秒 | 正常：它还要新建 HTTPS 连接，`analyze.py` 不把它计入统计 |
| `OpenAPI tools on an agent with kind 'prompt' and a managed Copilot harness do not support 'managed_identity' auth` | 智能体是按 BRK240 样例原来的工具定义创建的；改用第 6 步的 `harness_connection.py` 和 `harness_setup.py` 创建 |
| `project has no managed identity` | 打开项目的系统分配托管标识（见前提条件），再运行一次 `harness_connection.py` |
| `"role_assignment_put": 409`，带 `RoleAssignmentExists` | 角色在之前的运行里已经分配过；直接用它下面打印的 `CONNECTION_ID` 那一行 |
| `missing in out\rows: ['deploy.json']` | 把 `out/deploy/deploy.json` 复制到 `out/rows`（第 7 步），或者重跑写出列表中那个文件的步骤 |
