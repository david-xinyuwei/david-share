# Foundry Hosted Agent 与 Azure Container Apps Sandboxes 对比：同一个容器在两边实测速度、恢复能力和日常操作

[![服务](https://img.shields.io/badge/%E6%9C%8D%E5%8A%A1-Foundry%20hosted%20agent%20%C2%B7%20ACA%20Sandboxes-0078D4)](#目的)
[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%20%E5%B9%B4%2012%20%E6%9C%88%2022%E2%80%9323%20%E6%97%A5%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![操作入口](https://img.shields.io/badge/%E6%93%8D%E4%BD%9C%E5%85%A5%E5%8F%A3-%E9%97%A8%E6%88%B7%20%C2%B7%20Python%20SDK%20%C2%B7%20%E5%91%BD%E4%BB%A4%E8%A1%8C%20%C2%B7%20REST-0078D4)](#结果-5沙箱用门户sdk命令行都能操作会话的启动开端口和空闲时限只有-rest)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-Python%203.13%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-27%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

为了让每个用户都用上互相隔离的一份 agent，团队有两种做法：交给 Foundry，作为 [hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#hosted-agents) 运行；或者放进自己管理的 [Azure Container Apps（ACA）Sandboxes](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)。我们把同一个装进容器的小程序原样放到两边，2026 年 12 月 22 日到 23 日在瑞典中部（Sweden Central）比了三件事：启动和应答有多快，停止或崩溃之后还剩什么，团队自己能操作什么。

两边底下的沙箱是[同一种](#两边逐项对比)，差别在谁来管。hosted agent 的沙箱里，代码归你，[端点、身份、扩缩和会话状态](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#how-it-works)归平台；ACA Sandboxes 自带挂起和恢复，创建、停止、恢复、删除都由你来做。小程序每走一步记两处，内存里加 1，`$HOME` 的文件里加一行，所以每次停止、崩溃或克隆之后，看它的回答就知道保留了什么。

<img src="images/official-learn-hosted-agent-architecture.png" width="700" alt="Microsoft Learn 的 hosted agent 架构图（英文）。客户端通过 Responses、Invocations、Invocations (WebSocket) 或 Activity 协议访问专用的 agent endpoint，用 Microsoft Entra ID 认证。Agent Service 保存容器镜像、agent 版本、agent 身份和对话，并为每个会话启动一个 VM 隔离的沙箱，沙箱在 active、idle、resumed 三种状态之间变化。沙箱可以调用模型、Toolbox 的 MCP 端点和你自己的 Azure 服务。">

来源：Microsoft Learn《[Hosted agents in Foundry Agent Service](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#how-it-works)》的架构图，2026 年 12 月 23 日的页面，外面加了一圈细灰框。每个请求先经过 agent endpoint，由它校验 Entra ID 令牌；每个会话有自己的 VM 隔离沙箱。沙箱外面的版本、agent 身份和会话状态都由平台管理。

<img src="images/official-aca-docs-anatomy.png" width="900" alt="Azure Container Apps Sandboxes 文档中的 Anatomy of a sandbox 图（英文）。Portal、ACA CLI 和 SDK 通过控制面和数据面访问一个 sandbox group。group 里的沙箱处于 Running 或 Stopped，例如带入口端口的 Web 应用、保留内存的 agent 工作区。共享资源包括磁盘镜像、带内存和磁盘的沙箱快照、数据卷、密钥、身份。入口代理把端口路由到一个沙箱，并能按请求唤醒它；出口代理对每个沙箱执行各自的策略。">

来源：[Azure Container Apps Sandboxes 文档](https://sandboxes.azure.com/docs/sandboxes/)的 Anatomy of a sandbox 图，2026 年 12 月 23 日的页面，外面加了一圈细灰框。group 里的每个沙箱，都可以从门户、`aca` 命令行或 SDK 访问。左边的代理给某个沙箱开端口，也能把它唤醒；右边的代理按沙箱执行出网规则；快照保存内存和磁盘。Microsoft Learn 的 [ACA Sandboxes 概述](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)讲的是同样的部件。

速度和中断测试在两边各跑了两次：每边 20 轮启动、停止和唤醒，50 次命令和请求，最多同时启动 50 个实例；任务运行中杀进程、停实例、放着不访问。针对单个实例的操作，又在门户、SDK、命令行和 REST 里逐个调用了一遍。

五个问题和答案在[实现效果](#实现效果)开头的表里；两边逐项对比、什么情况选哪个，以及限制、价格和区域，在[选型、限制和价格](#选型限制和价格)；想在自己的订阅里再测一遍，按[操作步骤](#操作步骤)做。

开始之前要知道四点：

1. ACA Sandboxes 已正式发布，但它的 Python SDK 1.0.0b3 和数据面 API 版本 2026-09-01-preview 还是预览。
2. hosted agent 这边，执行命令、开端口、启动已停止的会话都是[预览操作](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-agent-compute)，调用时要带一个请求头。
3. 测试程序不调用模型，所有数字都不含模型时间。
4. 每个数字都来自一个区域、一种规格和这两天。

<img src="images/test-setup-zh.png" width="900" alt="测试环境，都在 Azure 区域 Sweden Central。左侧是调用和计时的一方：同区域的客户端沙箱运行 perf.py，调用发出前开始计时，收完整个应答时停止；你的电脑运行 lifecycle.py 和 operations.py，负责杀掉应用、停止、启动、等待、读取。上面一排是 Microsoft Foundry 的 hosted agent：agent endpoint 校验 Entra 令牌、选定版本、找到会话；每个会话一个沙箱，1 vCPU、2 GiB，provider 是 aca_sandboxes；平台保存 HOME 里的文件、状态存储里的任务进度和每次调用的追踪记录。下面一排是 Azure Container Apps Sandboxes：8088 端口校验 Entra 令牌或调用方地址，并唤醒已停止的沙箱；sandbox group 里的一个沙箱，规格相同，由你创建、停止、删除；平台保存内存和磁盘、快照、放行和拦截的主机。两排之间是同一个容器镜像，每走一步记两处：内存和 HOME 里的文件。">

图里画的是：同一个容器镜像，一边在 hosted agent 的一个会话里运行，一边在一个 ACA 沙箱里运行，都在 Sweden Central，都是 1 vCPU、2 GiB。结果 1 到结果 3 的时间都由同区域的客户端沙箱测得，所以包含的是服务本身和区域内网络，不含从办公室到 Azure 的长途网络。结果 4 的杀进程、停止和等待，以及结果 5 的各项操作，从一台电脑发出。这是原创说明图。

## 实现效果

五个问题和答案，按测试的先后排列：

| 序号 | 问题 | 答案 | 测试日期和完整数据 |
|---|---|---|---|
| 1 | 新实例多久给出第一次应答？停掉的实例多久能回来？它还记得什么？ | [停掉的沙箱 0.40 秒后应答，内存还在；停掉的会话要 1.99 秒，只剩文件](#结果-1停掉的沙箱-040-秒后应答内存还在停掉的会话要-199-秒只剩文件)。新建实例差不多：1.74 秒和 1.96 秒，从内存快照新建是 0.45 秒和 0.73 秒 | 2026-12-22 和 2026-12-23：[每项计时动作](docs/RESULTS_CN.md#每项计时动作) |
| 2 | 在运行中的实例上，执行一条命令、发一个请求、传一个文件各要多久？ | [一条命令，沙箱 39 毫秒，会话 309 毫秒](#结果-2一条命令沙箱-39-毫秒会话-309-毫秒)。给程序发一个请求，9 毫秒和 112 毫秒；下载 45 MB，654 毫秒和 2,139 毫秒 | 同上：[每项计时动作](docs/RESULTS_CN.md#每项计时动作) |
| 3 | 同一时刻启动 50 个实例会怎样？ | [50 个会话里有 11 到 19 个先被拒绝](#结果-3同时要-50-个会话有-11-到-19-个先被拒绝总时间两边分不出高下)，因为一个 Foundry 项目每秒只接 30 个这类请求；被拒的再发一次，5.1 到 7.5 秒后 50 个全部应答。ACA 一个都没拒绝，但个别沙箱来得晚，一轮用了 4.2 到 11.9 秒 | 同上：[同一时刻新建很多实例](docs/RESULTS_CN.md#同一时刻新建很多实例) |
| 4 | 任务跑到一半，应用崩溃了、实例被停了，或者超过空闲时限没人访问，任务会怎样？ | [hosted agent 都能做完](#结果-4任务被杀被停没人管hosted-agent-都能做完)，前提是任务用官方库的 resilient task 来写。沙箱能把停下的任务原样留住，但应用死了不会自己拉起来 | 同上：[任务和它遇到的中断](docs/RESULTS_CN.md#任务和它遇到的中断) |
| 5 | 对单个实例，日常操作有哪些能做？从哪里做：门户、Python SDK、命令行，还是只能调 REST？ | [沙箱用门户、SDK、命令行都能操作；会话的启动、开端口和空闲时限只有 REST](#结果-5沙箱用门户sdk命令行都能操作会话的启动开端口和空闲时限只有-rest)。hosted agent 换来的是版本和调用追踪 | 同上：[各个入口和操作](docs/RESULTS_CN.md#各个入口和操作) |

数据来源：第一次运行在 2026 年 12 月 22 日到 23 日，Sweden Central，原始记录在 [`results/raw/`](results/raw/)，汇总在 [`results/summary.json`](results/summary.json)；第二次运行在 12 月 23 日，用本仓库的脚本，在一个新建的资源组里完成。没有特别说明的数字都来自第一次运行。日期是北京时间，原始记录里是 UTC 时间。

每项测量的最小值和最大值、调用过的全部操作，以及和文档不一致的现象，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；离线测试和怎样重新算出这些数字，见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。引用的 Microsoft 限制、价格和原文在 [`results/official_facts.json`](results/official_facts.json)，每张图的来源在 [`images/SOURCES.json`](images/SOURCES.json) 和 [`NOTICE.md`](NOTICE.md)。另有两个项目在别的条件下单独测过这两项服务：[东亚区域的 ACA Sandboxes](../ACA-Sandboxes-Performance/README_CN.md) 和 [hosted agent 的冷启动](../Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness/README_CN.md)。

### 结果 1：停掉的沙箱 0.40 秒后应答，内存还在；停掉的会话要 1.99 秒，只剩文件

<img src="images/speed-zh.png" width="900" alt="两组柱状图，紫色是 hosted agent，蓝色是 ACA Sandbox，数字为中位数，括号里是最小值和最大值。左图单位秒：新建到第一次应答 1.96 和 1.74；从内存快照新建 0.73 和 0.45；停止后由一个请求唤醒 1.99 和 0.40；停止 1.30 和 3.13；删除 1.30 和 1.35。右图单位毫秒：执行一条命令 309 和 39；发一个请求并校验 Entra 令牌 112 和 9；上传 45 MB 1,131 和 781；下载 45 MB 2,139 和 654。">

第一次运行的中位数，括号里是最小值和最大值。左图是本节的结果，单位秒；右图是[结果 2](#结果-2一条命令沙箱-39-毫秒会话-309-毫秒)，单位毫秒。原创图表，由 [`results/raw/speed.jsonl`](results/raw/speed.jsonl) 画出。

**输入。** 每边 20 轮，一次只有一个实例，两边轮流，先后顺序每轮交换。一轮的动作是：给一个还不存在的实例发请求，停止它，再给停掉的实例发请求，再停止，用接口启动后发请求，最后删除（[`life_hosted` 和 `life_aca`](scripts/perf.py)）。请求是 `POST /invocations`，正文 `{"note": "perf"}`，程序用两个计数作答。

**结果。**

| 单位秒，20 轮的中位数（最小–最大） | Hosted agent | ACA Sandbox | ACA 更快的轮数 |
|---|---|---|---|
| 新实例，到第一次应答 | 1.96（1.83–2.60） | 1.74（1.52–1.96） | 20/20 |
| 从内存快照新建，到第一次应答 | 0.73（0.63–1.29） | 0.45（0.42–0.70） | 19/20 |
| 已停止：一个请求把它唤醒并得到应答 | 1.99（1.87–2.25） | 0.40（0.35–5.49） | 19/20 |
| 已停止：先用接口启动，再发请求 | 2.11（2.02–2.28） | 0.34（0.30–2.89） | 19/20 |
| 停止 | 1.30（1.03–3.21） | 3.13（2.70–6.09） | 1/20 |

唤醒后的第一次应答说明了保留了什么，20 轮都一样：

```text
hosted agent   {"steps_in_memory": 1, "steps_on_disk": 2}     新进程：内存从头数，文件接着记
ACA sandbox    {"steps_in_memory": 2, "steps_on_disk": 2}     还是原来的进程，接着数
```

**说明什么。** 停止 hosted agent 的会话，程序就结束了。下一个请求会重新启动它，`$HOME` 里的文件还在，所以 agent 得从文件或状态存储里把状态读回来。因为没人访问而被挂起的会话也是这样；被挂起的沙箱则保留内存（两边各查过一次）。ACA 沙箱按默认方式停止时，会先[把内存和磁盘存成快照](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview#lifecycle-states)，所以停得慢，3.13 秒对 1.30 秒，回来得快。

hosted agent 也有一项叫“内存快照”的功能，但不是一回事：它是 agent 版本的设置，恢复的是程序刚启动好时的状态，能让新会话快到 0.73 秒，但[不保存会话做过的事](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-agent-compute#interpret-compute-state-and-capabilities)。

**限制。** ACA 唤醒不是每次都快：20 次里，14 次在 0.5 秒内应答，5 次用了 0.6 到 1.6 秒，还有一次 5.49 秒。第二次运行的先后顺序相同：新实例 1.72 秒对 1.95 秒，唤醒 0.43 秒对 1.99 秒；ACA 的 20 次唤醒里，又有一次用了 5.52 秒。测试程序很小；如果 agent 要加载大型框架，两边新建都会更慢，只有 ACA 的唤醒能跳过这段启动。

### 结果 2：一条命令，沙箱 39 毫秒，会话 309 毫秒

**输入。** 每边一个运行中的实例。命令是 `echo ok`，两边轮流，各 50 次。请求和结果 1 相同，各 50 次；每个请求两边都校验 Microsoft Entra ID 令牌，hosted agent 在端点校验，沙箱在端口校验，只放行一个身份。文件是 1、10、45 MB 的随机数据，每种上传、下载各 6 次（[`running`](scripts/perf.py)）。

**结果。**

| 单位毫秒，中位数（最小–最大） | Hosted agent | ACA Sandbox | 每边次数 |
|---|---|---|---|
| 执行一条命令（`echo ok`） | 309（268–397） | 39（34–99） | 50 |
| 给程序发一个请求，校验 Entra ID 令牌 | 112（90–193） | 9（8–15） | 50 |
| 读取实例状态 | 68（58–113） | 12（10–26） | 25 |
| 列出实例 | 60（51–113） | 19（17–22） | 25 |
| 上传 1 MB | 268（223–302） | 33（29–103） | 6 |
| 上传 45 MB | 1,131（982–1,311） | 781（710–967） | 6 |
| 下载 1 MB | 318（260–409） | 50（40–54） | 6 |
| 下载 45 MB | 2,139（1,793–2,388） | 654（503–1,157） | 6 |

**说明什么。** 第一次运行里，每一对比较都是 ACA 更快。hosted agent 会报告时间花在哪：这 50 个请求，平台在把请求交给容器之前用了 85 毫秒，容器用了 10 毫秒（响应头 `x-ms-debug-latency-*` 的中位数）。影响最大的是频繁跑短命令的 agent，例如编程助手：按中位数推算，连续 100 条命令，会话要 31 秒，沙箱要 4 秒。如果是聊天 agent，本来就要等模型几秒，每个请求多 0.1 秒几乎看不出来。

**限制。** 在实例里面做运算，反而是 hosted agent 快：同样是 Xeon Platinum 8573C 处理器，一个 Python 循环在会话里每秒 1,400 万次，在沙箱里 1,120 万次。不过这只是三个会话和一个沙箱的对比，另外两个沙箱用的是较旧的 8370C。完整的表在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#单个实例内部的速度)。

第二次运行里，每一对比较仍然都是 ACA 更快：一条命令 38 毫秒对 300 毫秒，一个请求 7 毫秒对 117 毫秒，下载 45 MB 是 0.96 秒对 2.60 秒。只有脚本的简版出现过一次相反的情况：每边上传 2 次 45 MB，ACA 1.62 秒，hosted agent 1.03 秒。

### 结果 3：同时要 50 个会话，有 11 到 19 个先被拒绝；总时间两边分不出高下

**输入。** 10 个或 50 个线程，各新建一个实例并发出结果 1 的请求；最后一个实例应答时停止计时（[`burst`](scripts/perf.py)）。会话被 HTTP 429 拒绝时，客户端按应答的提示等 1 秒再发。

**结果。**

| 同一时刻新建几个 | 哪次运行 | Hosted agent：每轮到全部应答的秒数 | Hosted agent：每轮先被 HTTP 429 拒绝的会话数 | ACA Sandbox：每轮到全部应答的秒数 |
|---|---|---|---|---|
| 10 | 第一次 | 2.46、2.62、2.47 | 0、0、0 | 2.47、2.14、3.50 |
| 10 | 第二次 | 2.60、3.05、2.39 | 0、0、0 | 3.42、2.20、2.52 |
| 50 | 第一次 | 5.26、5.09、6.10 | 18、17、17 | 4.50、6.03、4.80、4.22、4.25、4.22 |
| 50 | 第二次 | 5.74、5.51、7.48 | 19、11、19 | 6.70、5.05、11.85 |

每一轮里，ACA 都没有拒绝过请求。第一次运行还有 3 轮，客户端收到 HTTP 429 就放弃，这 3 轮都没有凑齐 50 个会话。拒绝信息如下（有删节）：

```text
HTTP 429
"code": "rate_limit_exceeded"
"message": "Request rate limit exceeded. Please retry after 1 seconds. ..."
"rate_limit_source": "agents_throttle"
```

**说明什么。** 一个 Foundry 项目默认[每秒接受 30 个新建会话的请求](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#request-rate-limits)，项目里所有 agent 合在一起算。一次启动很多会话的客户端，要读 `Retry-After`，等一下再发，这样 50 个都能应答。ACA 的上限是每个区域、每个订阅[每分钟 3,000 个请求](https://sandboxes.azure.com/docs/sandboxes/limits)，同时 50 个还碰不到。两个上限都可以提工单调高。

<img src="images/burst-zh.png" width="900" alt="点图：同一时刻新建 50 个实例，一行是一轮，一个点是一个实例，单位秒。上面六轮是 hosted agent（紫色）：第一群点在约 2.5 到 4 秒，隔开一段后，第二群点在约 4 到 5 秒，最慢的点依次是 4.64、4.73、5.41、5.47、4.79、6.84。下面九轮是 ACA Sandbox（蓝色）：一群点在约 2.5 到 4.5 秒，另有几个迟到的点，最慢的依次是 4.26、5.58、4.73、4.07、4.00、3.95、6.45、4.46、11.66。">

50 个实例各自什么时候应答：一行是一轮，紫色是 hosted agent，蓝色是 ACA Sandbox。多数紫色行中间断开，右边还有第二群点；6 轮里有 4 轮，第二群的个数正好等于先被拒绝的会话数，它们要等 1 秒才能再发。点从自己的请求发出时开始计时，表里的一轮从 50 个请求发出之前开始计时，所以表里的数比最慢的点大 0.1 到 0.8 秒。原创图表，由 [`burst50.jsonl`](results/raw/burst50.jsonl) 和 [`second_run_speed.jsonl`](results/raw/second_run_speed.jsonl) 画出。

一轮要等最慢的那个实例，也就是最右边的点，所以各轮差得很大。50 个里有一半，hosted agent 在 3.5 到 3.9 秒内应答，ACA 在 3.4 到 4.3 秒内应答。把这两天一起启动的实例全部加起来，370 个会话里有 10 个、520 个沙箱里有 7 个超过 5 秒；最慢的会话 6.8 秒，最慢的沙箱 11.7 秒。如果你的用户要同时等很多实例，两边都要预计会有几个迟到，比如提前留几个已经在运行的备用。

**限制。** 两边最多都只测到 50 个。另一个项目在东亚区域测过[一个 group 启动 1,000 个 ACA 沙箱](../ACA-Sandboxes-Performance/README_CN.md#结果-4一个-group-里-1000-个沙箱2968-秒总用时由发请求速度决定)。

### 结果 4：任务被杀、被停、没人管，hosted agent 都能做完

**输入。** 任务每秒走一步。在 hosted agent 上，它是官方 agent server 库的 [resilient task](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/long-running-agent-resilience)（可恢复任务），每走一步就把进度写进 Foundry 的状态存储。[`worker_job/main.py`](worker_job/main.py) 里最关键的几行：

```python
@task(name="count")
async def count(ctx: TaskContext[dict]) -> dict:
    store = await FoundryStateStore.get_or_create(STORE)
    item = await store.get_item(ctx.task_id)          # after a crash: the progress so far
    seen = item.value if item else {"done": 0, "lives": []}
```

在 ACA 沙箱里，任务是一个普通的 Python 进程，把进度追加到文件。然后由 [`lifecycle.py`](scripts/lifecycle.py) 对两边做三件事：`kill -9` 杀掉应用，80 秒不发任何请求；走了大约 10 步时停止实例，45 秒后再启动；空闲时限设成 120 秒，让 240 步的任务一直跑，中间没人访问。

**结果。**

| 任务运行中发生了什么 | Hosted agent | ACA Sandbox |
|---|---|---|
| 应用被杀掉 | 54、55、58、68 秒后平台启动新进程，任务从走到的那一步接着做，不需要任何请求 | 观察 180 秒，应用没有回来；沙箱仍显示 Running，停止再启动也没用 |
| 同样被杀，但事先用 REST 设了重启策略和健康检查 | 不需要 | 11 秒后有新进程；计数和文件都从 0 开始 |
| 实例被停 45 秒 | 新进程从第 10 步接着做 | 还是原来的进程，从下一步接着做 |
| 超过 120 秒没人访问 | 240 步全部做完；运行中的任务让会话一直保持活动 | 第 138 步之后被挂起；唤醒后从第 139 步接着做 |

12 月 23 日，公开脚本的输出，两边被杀后的对照，只留下这里要看的字段：

```text
   19 s  crash  hosted  application killed; nobody sends anything for 80 s
   99 s  crash  hosted  {'new_process_after_s': 54, 'continued_from_step': 9, 'step_when_asked': 33}
    5 s  crash  aca     application killed; nobody sends anything for 80 s
   89 s  crash  aca     {'answers_after_80_s': False, 'state': 'Running', 'answers_after_stop_and_start': False}
```

**说明什么。** hosted agent 会盯着程序和任务；沙箱默认两样都不管，要你自己设。有三个前提：

- **任务必须写成 resilient task。** Microsoft 关于它的页面在 2026 年 8 月还标着预览，现在已经没有这个标记。hosted agent 里的普通后台进程不算活动：空闲时限 120 秒，这样的会话在 128 到 143 秒后被挂起，和沙箱的 120 到 144 秒差不多。
- **调用方能感觉到 hosted agent 的崩溃。** 没有任务时，杀掉应用后的第一个请求等了 61 秒，收到 HTTP 424；10 秒后的下一个请求就正常了。
- **ACA 的恢复要自己搭。** 用 REST 创建沙箱，带上下面两项设置（有删节，完整的请求在 [`lifecycle.py`](scripts/lifecycle.py)）。进度要存到容器外面，例如卷；任务运行期间要关掉自动挂起；这两条没有和重启一起测过。Python SDK 1.0.0b3、`aca` 1.0.0-preview.5 和门户里，都没有这两项设置。

```json
{"sourcesRef": {"pod": {
  "restartPolicy": "Always",
  "containers": [{
    "name": "app",
    "diskImage": {"id": "<disk-image-id>"},
    "livenessProbe": {"httpGet": {"port": 3000, "path": "/"}, "periodSeconds": 5, "failureThreshold": 2}
  }]
}}}
```

设了健康检查之后，卡住但没有退出的程序也会被换掉，用了 64 秒。

**限制。** 最长的任务是 4 分钟。重启策略只测了两次杀进程、两次卡住。第二次运行的每一行都和第一次一致：新进程在 54 秒和 58 秒后出现，hosted agent 的 240 步全部做完，沙箱在第 144 步之后被挂起。

### 结果 5：沙箱用门户、SDK、命令行都能操作；会话的启动、开端口和空闲时限只有 REST

**输入。** 两个门户、两个 Python SDK、两个命令行和 REST 接口里，凡是针对实例的操作，都在专为测试创建的对象上调用一遍，并读回效果：停掉的实例必须报告已停止，被拦截的主机必须返回 HTTP 403。其中主要的操作可以用 [`operations.py`](scripts/operations.py) 重做。

**结果。** 表里的“命令行”，hosted agent 指 `azd ai agent`，沙箱指 `aca`。写了 REST 的，是直接调用过；SDK 方法和命令行用的是同一套接口。

| 对单个实例的操作 | Hosted agent 会话 | ACA Sandbox |
|---|---|---|
| 新建 | 门户、SDK、命令行、REST | 门户、SDK、命令行、REST |
| 停止、删除 | SDK、命令行、REST；门户只能删除或停用整个 agent | 门户、SDK、命令行、REST |
| 启动已停止的 | REST（预览）；发一个请求也能唤醒 | 门户、SDK、命令行、REST；端口设成 `OnDemand` 后，请求也能唤醒 |
| 运行中改空闲时限 | REST（预览），120 到 14,400 秒 | 门户、SDK、命令行、REST；也可以关掉 |
| 执行命令、打开终端 | 门户和 REST（预览），创建 agent 版本时必须先打开 `exec` | 门户、SDK、命令行、REST |
| 上传和下载文件 | 门户、SDK、命令行、REST；单个文件最多 50 MB | SDK、命令行、REST，60 MB 实测通过；门户能建目录、删文件 |
| 看程序日志 | 门户、SDK、命令行、REST | 门户、SDK |
| 看这个实例的 CPU 和内存 | 没有；门户只显示整个 agent 的合计 | 门户、SDK、命令行 |
| 开端口 | REST（预览），最多 8 个（开第 9 个被拒绝），停止后就关闭；浏览器直接打开是 HTTP 401 | 门户、SDK、命令行、REST；可以对所有人、对 IP 段或对 Entra ID 用户开放；停止后仍保留 |
| 改出网规则 | 门户（Guardrails）和 REST；只对新会话生效 | 门户、SDK、命令行、REST；运行中的沙箱立即按新规则走 |
| 看哪些主机被放行、被拦截 | 在 Application Insights 里查询 | 门户、SDK、命令行 |
| 快照、克隆、存成镜像 | 会话没有这项功能 | 门户、SDK、命令行、REST |

测得有多全，用“成功的操作数 / 提供的操作数”表示：

| 入口 | Hosted agent：成功 / 提供 | ACA Sandbox：成功 / 提供 |
|---|---|---|
| 门户，针对实例的操作 | 14/15 | 22/23 |
| Python SDK，公开方法 | 24/41；会话和文件的 10 个方法全部成功 | 70/70 |
| 命令行 | 39/46 | 84/90 |
| SDK 里没有的 REST 操作 | 16/16 | 13/19 |

没成功的和没调用的，都在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#各个入口和操作) 里逐个列出。hosted agent 这边主要是优化任务、发布到 Microsoft 365 和用户授权；ACA 这边是第三方服务的连接器。

<img src="images/portal-aca-sandbox-list.png" width="900" alt="Azure Container Apps Sandboxes 门户的沙箱列表（英文界面）。每行有 ID（已用灰块遮盖）、状态（Running 或 Stopped，旁边是停止或启动按钮）、标签、来源、规格和创建时间。">

ACA Sandboxes 门户，12 月 22 日：每个沙箱一行，状态旁边就是启动或停止按钮（红框是后加的）。ID 已用灰块遮盖。

<img src="images/portal-aca-one-sandbox.png" width="900" alt="Azure Container Apps Sandboxes 门户，一个运行中的沙箱的页面（英文界面）。右上角是 Stop 按钮；中间的终端里列出测试程序的三步；Egress 标签页列出出网请求，50 个放行、1 个拦截，被拦截的一行加了红框；底部是 CPU、内存、存储和网络用量。">

单个沙箱的页面，12 月 22 日：停止按钮、终端、出网请求（其中一条被拦截），以及这个沙箱自己的 CPU 和内存。红框是后加的。

<img src="images/portal-foundry-session-view.png" width="900" alt="Microsoft Foundry 门户，Traces 里某个 agent 的 Session view（英文界面）：列出会话的状态和版本。点一行会打开详情面板；没有停止、启动或删除会话的按钮。会话 ID 已用灰块遮盖。">

Microsoft Foundry 门户，12 月 23 日：一个 agent 的会话列表，有状态和版本。点一行会打开面板，里面有这个会话的日志和文件，但没有停止、启动或删除会话的按钮。

<img src="images/portal-foundry-terminal-http-400.png" width="900" alt="Microsoft Foundry 门户，会话的终端标签页（英文界面）：点 Connect 后显示 HTTP 400 错误，因为部署这个 agent 版本时没有打开 exec。">

第一次在 Foundry 门户里打开终端，12 月 22 日：HTTP 400，因为创建 agent 版本时没有写 `"compute_primitives": {"exec": true}`。这个开关属于版本，要打开就得发一个新版本，已经在运行的会话用不上。

<img src="images/portal-foundry-traces.png" width="900" alt="Microsoft Foundry 门户，某个 agent 的 Traces（英文界面）：每次调用一行，有状态、耗时、token 数和估算费用。">

只有 hosted agent 才有的功能，12 月 22 日：每次调用都有追踪记录，包括状态、耗时、token 和费用，程序里不用写代码。token 是 0，因为测试程序不调用模型。

**说明什么。** 如果你的团队或产品要管理单个实例，ACA 的操作在门户、SDK 和命令行里几乎都有，规则改了马上对运行中的沙箱生效。缺的有三样：门户不能上传文件，命令行看不到程序日志，重启策略只能用 REST 设。用 hosted agent，你管理的是 agent：版本、固定一个版本、停用、追踪。要管单个会话，就准备自己调用预览版 REST；[`common.py`](scripts/common.py) 里的 `hosted()` 写明了要用的地址、预览请求头和令牌。

**限制。** 产品会变，表里是 2026 年 12 月 22 日和 23 日的状态。hosted agent 报告的状态有延迟：空闲挂起后，接口和门户过了 205 秒和 211 秒才不再显示 running；ACA 最多 24 秒，每 15 秒读一次。这一条和另外 10 条现象，连同各自的绕过办法，都在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#要知道的现象)。

### 没有测的内容

- **规模和时长：** 同时 50 个以上的实例、持续几小时的负载、超过 4 分钟的任务。
- **其他条件：** 其他区域和规格、大镜像、接入自己虚拟网络的 hosted agent（文档写了支持，没有测），以及 JavaScript、TypeScript 和 .NET 的 SDK。
- **agent 自己的工作：** 没有模型、工具和框架参与，所以这些数字不说明 agent 的质量和总耗时。

### 耗时与费用

| 阶段 | 在哪里运行 | 实测时间 | 按目录价的费用 |
|---|---|---|---|
| 在新资源组里准备环境（第 2 步） | Azure，Sweden Central，从一台电脑发起 | 一次跑完 505 秒；其中构建两个镜像用了 236 秒，第二次运行时是 146 秒 | 注册表每天 0.17 美元；其余的空闲时不收费，存储的快照、镜像和日志除外 |
| 每项操作做一遍（第 3 步） | 电脑；每边一个实例 | 62 秒 | 不到 0.01 美元 |
| 速度，完整设置（第 4 步） | 客户端沙箱（2 vCPU、4 GiB），Sweden Central | 12 分 0 秒，678 条记录 | 不到 0.50 美元 |
| 任务和中断（第 5 步） | 电脑；最多同时 12 个实例 | 5 分 56 秒 | 不到 0.10 美元 |
| 离线测试（第 1 步） | 电脑，Windows 11，Python 3.13.17 | 测试 1.7 秒，虚拟环境和安装依赖 105 秒 | 没有 Azure 费用 |

这些数字的出处：时间都是 12 月 23 日测的，从脚本启动算到结束；准备环境和离线测试的时间来自对操作步骤的检查，其余来自第二次运行（[`stages.json`](results/raw/stages.json)）。1 vCPU、2 GiB 的实例，运行时的目录价：hosted agent 会话每小时 0.1353 美元，ACA 沙箱每小时 0.108 美元（[Azure 零售价接口](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices)和 [Container Apps 价格页](https://azure.microsoft.com/en-us/pricing/details/container-apps/)，12 月 23 日查询）；第 3 到第 5 步的费用是按这两个价格估的上限。

作为对照，Azure 成本管理显示，第一次运行所在的资源组 12 月 22 日（UTC）共花了 2.20 美元：hosted agent 计算 1.07 美元，沙箱 0.97 美元，注册表和镜像构建 0.08 美元，日志 0.08 美元。那一天还包含结果 5 的全部功能检查。

## 选型、限制和价格

### 两边逐项对比

两边底下是同一种沙箱，差别在每项服务把哪些操作交给你、又替你做了哪些事。

<img src="images/official-ignite-brk448-s09.png" width="900" alt="Microsoft Ignite 2026 场次 BRK448 公开演示文稿第 9 页，标题 Azure Container Apps Sandboxes（英文）。上半部分是 Trusted by，有六家机构的标志；下半部分是 Foundation Layer across，后面是五个产品名：Microsoft Foundry Agent Service、Microsoft Copilot Studio、GitHub Copilot experiences、Azure SRE Agent、Azure Container Apps Express。">

来源：Microsoft Ignite 2026 场次 [BRK448](https://ignite.microsoft.com/en-US/sessions/BRK448) 公开演示文稿第 9 页，原样展示。看下半部分：Azure Container Apps（ACA）Sandboxes 是 Microsoft Foundry Agent Service 和另外四个产品共用的底层。hosted agent 的接口也这样写：2026 年 12 月 23 日读取一个会话的 compute，返回 `"provider": "aca_sandboxes"`。（上半部分的机构是 Microsoft 列出的客户，和这次测试无关。）

| 对比项 | Foundry hosted agent | ACA Sandbox | 哪个更好 | 依据 |
|---|---|---|---|---|
| 新实例，到第一次应答 | 1.96 秒 | 1.74 秒 | ACA，快约 0.2 秒 | ACA 更快的轮数：第一次 20/20，第二次 20/20 |
| 给已停止的实例发一个请求，到应答 | 1.99 秒，内存清零，文件还在 | 0.40 秒，内存和文件都在 | ACA | ACA 更快的轮数：第一次 19/20，第二次 19/20；两次运行里，ACA 各有一次用了约 5.5 秒 |
| 在运行中的实例上执行一条命令（`echo`） | 309 毫秒 | 39 毫秒 | ACA | ACA 更快的轮数：第一次 50/50，第二次 50/50 |
| 给运行中的程序发一个请求，两边都校验 Entra ID 令牌 | 112 毫秒 | 9 毫秒 | ACA | ACA 更快的轮数：第一次 50/50，第二次 50/50 |
| 同一时刻新建 50 个实例，到最后一个应答 | 5.09 到 7.48 秒；50 个里有 11 到 19 个先收到 HTTP 429 | 4.22 到 11.85 秒；没有被拒绝的 | 时间上分不出高下；ACA 不需要重发 | 两次运行合计：hosted agent 6 轮，ACA 9 轮；被拒绝的原因与官方限制一致 |
| 任务运行中，应用被杀掉 | 54 到 68 秒后换上新进程，任务自己接着做 | 应用一直起不来，除非设置重启策略，而这项设置只有 REST 接口支持 | hosted agent | hosted agent 杀了 4 次，恢复 4 次；ACA 杀了 3 次，恢复 0 次 |
| 任务运行中，超过空闲时限没人访问 | 240 步全部做完 | 中途被挂起，下次访问后接着做 | hosted agent | 每边 2 个任务，2 个都是这样 |
| 对单个实例停止、启动、执行命令、开端口 | 一部分有 SDK 和命令行，一部分只有预览版 REST | 门户、SDK、命令行、REST 都能做 | ACA | 每项操作都调用过 |
| 版本、停用 agent、每次调用的追踪 | 自带 | 没有；单个沙箱可以用 REST 停用 | hosted agent | 每项操作都调用过 |

### 什么情况选哪个

| 你的情况 | 选哪个 | 依据 |
|---|---|---|
| 编程助手或代码执行，频繁跑短命令 | ACA Sandboxes | 一条命令 39 毫秒，hosted agent 309 毫秒；停止后内存还在 |
| 自己做平台，要逐个启动、停止、限制、查看实例 | ACA Sandboxes | 启动、停止、空闲时限、端口和出网规则，在门户、SDK、命令行都能做；规则对运行中的沙箱生效 |
| 给业务用户用的 agent，要有版本、能退回、每次调用可查 | Hosted agent | 版本、固定版本、停用和追踪都是自带的 |
| 长时间的后台任务，不想自己写恢复 | Hosted agent | 被杀、被停、没人访问之后，任务都自己接着做 |
| 要部署在香港（East Asia）、Mexico Central、North Europe 或 West US 2 | ACA Sandboxes | hosted agent 的区域清单里没有这些区域 |

两者也可以一起用：Microsoft 介绍过一种做法，agent 在一处运行，[它执行的命令放进 ACA 沙箱](https://techcommunity.microsoft.com/t5/core-infrastructure-and-security/isolating-ai-agent-code-execution-with-azure-container-apps/ba-p/4580819)；本仓库的 [Copilot-Harness-LangGraph-ACA-Sandbox](../Copilot-Harness-LangGraph-ACA-Sandbox/README_CN.md) 是可以直接部署的例子。

### 限制、价格和区域

<img src="images/official-ignite-brk448-s08.png" width="900" alt="Microsoft Ignite 2026 场次 BRK448 公开演示文稿第 8 页，标题 Azure Container Apps Sandboxes, Generally Available（英文）。三栏：安全的 microVM，硬件隔离、网络、身份；短时和长时运行的 agent 负载，保留上下文；极快的突发执行，空闲时没有计算费用。">

来源：同一份演示文稿的第 8 页，原样展示。ACA Sandboxes 已正式发布，产品组列出三个特点：硬件隔离的 microVM、保留上下文、空闲时不收计算费用。“保留上下文”具体保留什么，[结果 1](#结果-1停掉的沙箱-040-秒后应答内存还在停掉的会话要-199-秒只剩文件)和[结果 4](#结果-4任务被杀被停没人管hosted-agent-都能做完)测过：停止、崩溃、长时间没人访问之后，两边各留下了什么。

| Microsoft 文档怎么写 | Hosted agent | ACA Sandboxes |
|---|---|---|
| 状态 | [正式发布](https://learn.microsoft.com/en-us/agent-framework/hosting/foundry-hosted-agent)；会话级的命令、端口、启动和空闲时限是预览 | [正式发布](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/azure-container-apps-sandboxes-now-generally-available/ba-p/4559125)；Python SDK 是 1.0.0b3 |
| 单个实例最大规格 | [16 vCPU、32 GiB](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#sandbox-sizes) | [16 核、32 GiB](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview#resource-tiers) |
| Sweden Central 默认能同时运行多少 | 每个订阅 [2,000 个会话](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#default-service-limits) | 每个订阅、每个区域 [300 核](https://sandboxes.azure.com/docs/sandboxes/limits) |
| 请求频率 | 新建、启动、执行命令，每个项目[每秒 30 次](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#request-rate-limits) | 每个订阅、每个区域[每分钟 3,000 次](https://sandboxes.azure.com/docs/sandboxes/limits) |
| 空闲时限 | [2 到 240 分钟](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#scaling-and-right-sizing)，默认 15 | 每个沙箱自己定，也可以不设 |
| 能挂载的存储 | [没有](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#use-your-own-storage)；保留 `$HOME` 和键值形式的[状态存储](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/agent-state-store) | [Blob 卷](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview#volumes)可以多个沙箱共用，数据盘只能给一个用 |
| 1 vCPU、2 GiB 运行时的价格，Sweden Central | 每小时 0.1353 美元 | 每小时 0.108 美元，快照和镜像的存储另计 |
| 区域 | [31 个](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#region-availability) | [25 个](https://sandboxes.azure.com/docs/sandboxes/regions)，其中 21 个也有 hosted agent |

2026 年 12 月 23 日查阅。停止或挂起的实例，两边都不收计算费用。

## 操作步骤

在自己的订阅里再测一遍。每一步都写明在哪里运行、会看到什么。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约多久 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码、安装依赖、运行离线测试 | `git sparse-checkout`、`pip install -r requirements.txt`、`python -m unittest discover -s tests` | 2 分钟，下载代码另计 |
| 2 | 你的电脑，然后是 Azure | 创建资源组和测试需要的全部资源 | `python scripts/setup.py` | 6 到 9 分钟 |
| 3 | 你的电脑 | 两边各把日常操作做一遍 | `python scripts/operations.py` | 1 分钟 |
| 4 | 区域内的客户端沙箱，从你的电脑启动 | 测速度 | `python scripts/run_in_region.py` | 简版 4 分钟，完整版 12 分钟 |
| 5 | 你的电脑 | 杀掉、停止、放着不管一个运行中的任务 | `python scripts/lifecycle.py` | 6 分钟 |
| 6 | 你的电脑 | 把你的数字和公布的数字并排 | `python scripts/build_results.py --run runs/first` | 几秒 |
| 7 | 你的电脑，然后是 Azure | 全部删除 | `python scripts/remove.py --yes` | 没有计时 |

**前提条件。** Git 2.25 或更高、Python 3.13 或更高，以及 [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli)；实测用的是 Git 2.56、Python 3.13.17、Azure CLI 2.91.0，在 Windows 11 的 PowerShell 7 里运行。需要一个 Azure 订阅，你在里面能创建资源、分配角色：Owner，或者 Contributor 加 User Access Administrator。区域要同时有这两项服务，例如 Sweden Central。默认配额就够用：用量最大的一步，每边会有几秒钟用到 50 vCPU。

**执行边界。** 2026 年 12 月 23 日，第 1 到第 3 步在一个空目录里照原样跑过：用的是本项目的一份副本、新的虚拟环境和新的资源组；第 4 到第 6 步在第二次运行的资源组里跑过。发布之后，第 1 步又从 GitHub 重新克隆跑了一遍。第 7 步只跑了不带 `--yes` 的形式，它会列出要删除的资源；真正的删除没有执行，因为资源组还留着。

### 1. 获取代码，运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Hosted-Agent-vs-ACA-Sandboxes
cd Agents/Foundry-Hosted-Agent-vs-ACA-Sandboxes
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover -s tests
```

预期结果：最后几行是 `Ran 27 tests` 和 `OK`。这些测试不需要登录 Azure。它们用一个替身代替 Web 服务器启动测试程序，走三步，再启动一次，检查内存从 0 开始、文件里还是 3 行。

### 2. 创建资源

```powershell
az login
az account set --subscription "<subscription-id>"
python scripts/setup.py --resource-group rg-hosted-vs-aca --location swedencentral
```

脚本会创建容器注册表并在里面构建两个镜像，创建 Foundry 账户、项目、三个 hosted agent 和 Application Insights，创建 sandbox group，把同一个镜像导入成 group 的磁盘镜像，再准备一个快照和一个已停止的客户端沙箱。它还会分配 6 个角色：你自己的，以及让两项服务能拉取镜像、让客户端能调用两边的。预期结果如下，时间以你的为准：

```text
   32 s  resource group and registry ready
  138 s  Foundry project ready, traces go to Application Insights
  ...
  505 s  DONE, settings are in settings.json
```

`settings.json` 保存你的资源名和 ID，后面几步要用；Git 会忽略它。再跑一次脚本，会沿用已经有的资源。

### 3. 每项操作做一遍

```powershell
python scripts/operations.py
```

预期结果：35 行，最后是 `35 operations, 0 refused`。第二栏写明这项操作 Python SDK 里有，还是要用 REST。其中四行，12 月 23 日的输出，行尾有删节：

```text
hosted start                                 REST  ok   2.24 s  running
hosted memory and file after stop and start  REST  ok   0.56 s  {"steps_in_memory": 0, "steps_on_disk": 3, ...}
aca    start                                 SDK   ok   0.76 s  Running
aca    memory and file after stop and start  SDK   ok   0.32 s  {"steps_in_memory": 3, "steps_on_disk": 3, ...}
```

`python scripts/operations.py --sdk-methods` 会列出已安装 SDK 的方法，不调用 Azure。

### 4. 测速度

```powershell
python scripts/run_in_region.py --tag first
```

脚本启动客户端沙箱，把 [`perf.py`](scripts/perf.py) 复制进去，逐条打印测量结果，再把记录取回到 `runs/first/perf.jsonl`。预期结尾是 `EXIT 0`、一行类似 `678 records, 0 failed` 的统计，以及 `client sandbox: Stopped`。想先看一眼，可以用 4 分钟的简版：加上 `--rounds 5 --ops 10 --files 2 --burst 10 --bursts 1`，并换一个 `--tag`。

### 5. 打断运行中的任务

```powershell
python scripts/lifecycle.py --tag first
```

预期结果：每个发现一行，格式和[结果 4](#结果-4任务被杀被停没人管hosted-agent-都能做完) 里的四行一样，最后是 `12 results, 0 failed -> runs/first/lifecycle.json`。加 `--cases crash` 只跑杀进程的部分，用时 2 分钟。

### 6. 对照

```powershell
python scripts/build_results.py --run runs/first
```

预期结果：打印 `runs/first/report.md` 的路径。里面把你的中位数、最小值、最大值和公布的数字并排，还有你的任务各自怎样了。

### 7. 全部删除

```powershell
python scripts/remove.py
python scripts/remove.py --yes
```

第一条命令只列出资源，不删除。第二条删除资源组和里面的全部内容，再清除软删除的 Foundry 账户，最后一行是 `resource group exists: False`。删除之前，注册表每天 0.17 美元；停止的实例不收计算费用。

### 某一步停下来时

- **`register these resource providers first`**（第 2 步）：这个订阅还没用过其中某项服务。照提示运行 `az provider register`，等一分钟，再跑一次脚本。
- **`permission is not active yet, next try in 20 s`**（第 2 步）：新分配的角色要过一会儿才生效。脚本最多等 15 分钟，不用管它。如果出现 `failed:`，看后面的信息，最常见的原因是你没有分配角色的权限。
- **`settings.json is missing`**（第 3 到第 7 步）：先在同一个目录里运行第 2 步。
- **`runs/first/perf.jsonl exists`**（第 4、第 5 步）：每次运行都要换一个 `--tag`，这样不会覆盖已有结果。
- **hosted agent 返回 HTTP 424 `"code": "session_not_ready"`**：会话里的程序没有在运行，例如刚崩溃。等 10 秒再发。
- **第 4 步出现 HTTP 429 `rate_limit_exceeded`**：脚本会等 1 秒再试，并记下次数。如果一直出现，说明有别的客户端在用同一个 Foundry 项目。
