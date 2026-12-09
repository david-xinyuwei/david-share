# Azure Container Apps Sandboxes 实测：新建、恢复、快照复制、突发和唤醒，从调用方测量

[![Service](https://img.shields.io/badge/Azure%20Container%20Apps-Sandboxes-0078D4)](https://learn.microsoft.com/zh-cn/azure/container-apps/sandboxes-overview)
[![Measured](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026--11--28%20%C2%B7%20%E4%B8%9C%E4%BA%9A-0078D4)](docs/RESULTS_CN.md#test-setup)
[![Burst](https://img.shields.io/badge/%E7%AA%81%E5%8F%91-%E4%B8%80%E4%B8%AA%20group%201%2C000%20%E4%B8%AA%E6%B2%99%E7%AE%B1-0078D4)](#r4)
[![Run it](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-Python%203.13%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-22%20%E4%B8%AA%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

一个给每个任务分配独立沙箱的 Agent 平台，用户会在五个地方等待：等新沙箱起来，等停止的沙箱恢复，等一个准备好的沙箱复制出多份，等一大批沙箱同时起来，以及等空闲的沙箱响应请求。Microsoft Ignite 2026 上，微软说 Azure Container Apps Sandboxes 能在 1 秒内启动、带着内存在 1 秒内恢复、从一个准备好的沙箱复制出多份、一个 group 突发到几千个，并且能被网络流量唤醒。

<img src="images/official_docs_anatomy.png" width="900" alt="官方图 Anatomy of a sandbox。Portal、ACA CLI 和 SDK 通过控制面和数据面访问一个 sandbox group。group 里的沙箱处于 Running 或 Stopped，例如带入口端口的 Web 应用、保留内存的 Agent 工作区、多 Agent 扇出、从快照复制出的工具服务器，每个 group 还能有几千个。共享资源：磁盘镜像、带内存和磁盘的沙箱快照、数据卷、密钥、身份。入口代理把一个端口路由到一个沙箱并能按请求唤醒它；出口代理执行每个沙箱的策略。">

图里画的是一个 sandbox group 的组成。顶部的 Portal、`aca` CLI 和 SDK（经 ARM 的控制面，以及数据面）都作用在这个 group 上。group 里放沙箱，每个处于 Running 或 Stopped，图中的例子都标了规格：入口后面、端口 8080 上按用户预览的 Web 应用（M，Running），多 Agent 扇出（L，2 核、4 GiB，Running），端口 8080 上保留内存的 Agent 工作区（M，Stopped），以及从快照复制出的工具服务器（S，Stopped），并注明“and thousands more per group”（每个 group 还能有几千个）。group 里还有共享资源：磁盘镜像、带内存和磁盘的沙箱快照、数据卷、密钥和托管标识。左侧的入口代理默认关闭，可以按沙箱、按端口开启，并可选 Entra ID 认证；它把来自互联网或 VNet 的流量转给沙箱，请求到来时还会唤醒已停止的沙箱。右侧的出口代理默认开启，对出站流量执行每个沙箱的策略，例如主机白名单、拒绝策略和凭据注入。这是微软的官方图：[Azure Container Apps Sandboxes 文档](https://sandboxes.azure.com/docs/sandboxes/)里的“Anatomy of a sandbox”。

sandbox group 是什么：[官方文档](https://sandboxes.azure.com/docs/sandboxes/)里的 "Anatomy of a sandbox" 图，整图原样展示。sandbox group 是一个区域级 Azure 资源，里面放沙箱；每个沙箱处于 Running 或 Stopped；快照保存内存和磁盘；入口代理把某个沙箱的某个端口映射到一个公网主机名，并能在请求到来时唤醒这个沙箱。本次测试把被测沙箱都放在一个 group 里，用 SDK 操作它们。

本次测试在 2026 年 11 月 28 日、东亚区域，用官方 Python SDK 从两个位置测量了这五种操作：北京的一台笔记本，以及区域内的一个沙箱。它回答五个问题：

1. 从发起创建到新沙箱能执行命令，要多久？
2. 停止后再恢复，沙箱里正在跑的进程还在吗？恢复要多久？
3. 从一个内存快照复制出沙箱有多快？复制出的沙箱带着快照里的进程吗？
4. 一个 group 能同时起多少个沙箱？总用时由什么决定？
5. 一个 HTTP 请求能唤醒已停止的沙箱吗？多久得到响应？

答案在[实现效果](#实现效果)；Ignite 2026 的每条说法和对应的实测结果，在[Ignite 2026 官方说法与实测对照](#ignite-2026-官方说法与实测对照)里逐条并排。每项测量的最小值、最大值和方法在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。想在自己的订阅里测，按[操作步骤](#操作步骤)做。

本仓库提供什么、各部分由谁提供：

| 部分 | 由谁提供 | 内容 |
|---|---|---|
| 沙箱服务 | 微软 | sandbox group、沙箱、快照、端口，以及带调用限制的数据面 API。Ignite 2026 上宣布正式发布（GA）；Python SDK `azure-containerapps-sandbox` 1.0.0b1 仍是预览版 |
| 测量脚本和数据 | 本仓库 | [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) 跑五项测试，每一步写一行 JSON；[`scripts/inregion.py`](scripts/inregion.py) 在区域内的一个沙箱里跑同样的测试；[`scripts/build_results.py`](scripts/build_results.py) 把记录变成数字、表格和图。另有 2026 年 11 月 28 日这次运行的记录和 22 个离线测试 |
| 在你的订阅里跑一次 | 你 | 订阅和区域、一个含两个 sandbox group 的资源组、`Container Apps SandboxGroup Data Owner` 角色、突发所需的核心配额，以及测完后删除剩下的资源 |

用这些数字之前要知道三件事：

- **调用方的计时包含网络。** 一次 list 调用在区域内要 11 毫秒，从北京要 136 毫秒。区域内的数字就是部署在同一 Azure 区域的 Agent 平台会看到的数字。
- **一个区域、一个订阅、一个晚上：** 东亚，2026 年 11 月 28 日北京时间 22:34 到 23:19，公共镜像 `ubuntu`，M 规格（1 核、2 GiB）和 XS 规格（0.25 核、0.5 GiB）。每个客户端每项测量 10 次，第二轮快照复制 25 个，最大一次突发 1,000 个。换区域、镜像或时段，数字可能不同。
- **SDK 是预览版：** `azure-containerapps-sandbox` 1.0.0b1 调用数据面 API 版本 2026-09-01-preview。整个测试按目录价估算约 $1.7，估算方法见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#cost)。

<a id="results"></a>
## 实现效果

五个结果，除非另有说明，都是东亚区域内客户端的中位数：

1. [创建调用返回时新沙箱已在 Running，用时 0.82 秒](#结果-1创建调用返回时新沙箱已在运行082-秒)。第一条命令在发起后 0.92 秒完成；10 次中有 7 次创建调用在 1 秒内返回。从北京：0.88 秒、1.23 秒、10 次中 8 次。
2. [内存模式停止会保留进程，恢复用时 0.39 秒](#结果-2内存模式保留进程恢复用时-039-秒)。两个客户端各 10 次恢复后都是同一个 boot ID、同一个正在运行的进程，且全部在 1 秒内。磁盘模式恢复用时 0.76 秒，但 guest 会重新开机：文件还在，进程没了。
3. [从一个内存快照复制 25 个沙箱，每个创建调用 0.52 秒](#结果-3从内存快照复制-25-个每个-052-秒都带着源进程)，每个复制体里都跑着源沙箱的进程。11 月 28 日从北京的第一次复制每个用了 3.58 秒，区域内那次没有出现这个延迟；11 月 29 日重新走一遍步骤时，新快照后的第一次复制在两个客户端上都比第二次慢得多。
4. [一个 group 里的 1,000 个沙箱在第一个请求发出后 29.68 秒全部 Running](#结果-4一个-group-里-1000-个沙箱2968-秒总用时由发请求速度决定)，0 失败、0 次 HTTP 429。每个创建调用 0.76 秒；总用时由本测试选择的发请求速度决定：每秒 35 个，低于每分钟 3,000 个的限制。
5. [HTTP 请求发给已停止的沙箱，0.81 秒后得到响应](#结果-5http-请求唤醒已停止的沙箱081-秒)（从北京），10 次都是 HTTP 200，响应来自停止前的同一个服务器进程。

数据来源：2026 年 11 月 28 日东亚区域的实测记录，保存在 [`results/raw/`](results/raw/)，汇总见 [`results/summary.json`](results/summary.json) 和 [`results/tables_zh.md`](results/tables_zh.md)；引用的微软说法、限制和价格保存在 [`results/official_facts.json`](results/official_facts.json)，每张图的来源和 SHA-256 见 [`images/SOURCES.json`](images/SOURCES.json)。每项测量的最小值、最大值、P90、P99、每次运行的参数和费用估算见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；运行离线测试与从记录重建表格和图见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；对比 Azure 托管 Agent 沙箱的五种方式（在美国东部 2 实测）见 [`Agents/Azure-Agent-Sandbox-Hosting`](../Azure-Agent-Sandbox-Hosting/)。

<img src="images/test-topology-zh.png" width="900" alt="测试拓扑。客户端 1 是北京的笔记本，Python 3.13、SDK 1.0.0b1，用 Azure CLI 登录，一次 list 调用 136 毫秒，通过 HTTPS 调用东亚的 ACA Sandboxes 数据面 management.eastasia.azuredevcompute.io，API 版本 2026-09-01-preview。客户端 2 是放在单独 sandbox group 里的编排沙箱，镜像 python-3.14，1 核 2 GiB，用系统分配托管标识，该标识在被测 group 上有 SandboxGroup Data Owner；一次 list 调用 11 毫秒。数据面在被测 group 里创建、停止、恢复沙箱：M 规格沙箱用公共镜像 ubuntu，做新建、停止/恢复、快照复制和唤醒；XS 规格沙箱做 10、100、1,000 个的突发，创建请求每秒 35 个。唤醒测试从笔记本经 HTTPS 访问入口代理的 8080 端口，激活方式 OnDemand。计时用客户端进程里的 time.perf_counter，从调用发出前到调用返回、第一次 get 报告 Running、第一条 exec 返回或 HTTP 响应头到达。">

测试怎么跑的：同一个脚本 [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) 在笔记本上跑一遍，再在同区域的一个编排沙箱里跑一遍（即 [Azure-Samples/azure-container-apps-sandboxes](https://github.com/Azure-Samples/azure-container-apps-sandboxes/tree/main/python/samples/04-swarms) 的 "sandbox inception" 模式）。两者调用同一个 group、同一个数据面端点，只有网络距离不同。突发只从区域内测，唤醒只从笔记本测。此图为原创说明图，不是微软官方图。

每个时间怎么计：所有计时都用客户端进程里的 `time.perf_counter()`；`get()` 每 0.1 秒轮询一次，所以状态变化的时刻误差在一次轮询以内。

| 测量 | 开始计时 | 停止计时 | [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) 里的代码 |
|---|---|---|---|
| 新建：创建调用 | 调用 `create_sandbox()` 之前 | 调用返回 | `t_boot` |
| 新建：第一条命令 | 调用 `create_sandbox()` 之前 | 第一次 `exec()` 返回 | `t_boot` |
| 停止 | 调用 `stop()` 之前 | 第一次报告 Stopped 的 `get()` | `t_suspend` |
| 恢复 | 调用 `resume()` 之前 | 第一次报告 Running 的 `get()`，或第一次 `exec()` 返回 | `t_suspend` |
| 快照复制和突发：每个沙箱的创建调用 | 这个沙箱的 `create_sandbox()` 发出之前 | 这次调用返回 | `_create_many` |
| 快照复制：全部执行完命令；突发：全部 Running | 第一个创建请求发出之前 | 最后一次 `exec()` 返回；最后一个创建调用返回 | `_fork`、`_burst` |
| 唤醒 | 发出 HTTP GET 之前 | 响应头到达 | `t_wake` 里的 `http_get` |

<img src="images/time-to-ready-zh.png" width="900" alt="点图，横轴 0 到 4 秒，每行一项测量，橙点是北京的客户端，蓝点是东亚区域内客户端，黑色竖线是中位数，虚线在 1 秒。中位数：新建创建调用 0.88 和 0.82；新建到第一条命令 1.23 和 0.92；内存模式恢复到 Running 0.58 和 0.39；内存模式恢复到第一条命令 0.76 和 0.44；磁盘模式恢复到 Running 0.97 和 0.76；快照复制 10 个，北京 3.58、区域内 0.62；快照复制 25 个 0.54 和 0.52；突发 1,000 个，每个创建调用 0.76（区域内）；HTTP 唤醒 0.81（北京）。">

每个点是一次测量，黑色竖线是中位数，虚线是 1 秒。同样的数值列成表（中位数，括号内最小到最大）：

| 测量（中位数，括号内最小–最大） | 北京的笔记本客户端 | 东亚区域内客户端 | 次数（笔记本 + 区域内） |
|---|---|---|---|
| 新建：创建调用返回（此时已 Running） | 0.88 秒（0.81–1.16） | 0.82 秒（0.72–1.47） | 10 + 10 |
| 新建：到第一条命令完成 | 1.23 秒（1.13–1.50） | 0.92 秒（0.81–1.56） | 10 + 10 |
| 内存模式恢复：到 Running | 0.58 秒（0.54–0.87） | 0.39 秒（0.33–0.46） | 10 + 10 |
| 内存模式恢复：到第一条命令完成 | 0.76 秒（0.72–1.06） | 0.44 秒（0.38–0.54） | 10 + 10 |
| 内存模式停止（做内存+磁盘快照） | 1.75 秒（1.62–3.22） | 1.44 秒（1.38–2.46） | 10 + 10 |
| 磁盘模式恢复：到 Running（重新开机） | 0.97 秒（0.91–0.99） | 0.76 秒（0.71–0.83） | 10 + 10 |
| 从快照同时复制 10 个（快照后第一次恢复）：每个创建调用 | 3.58 秒（3.43–3.76） | 0.62 秒（0.38–1.45） | 10 + 10 |
| 从同一快照再同时复制 25 个：每个创建调用 | 0.54 秒（0.41–1.54） | 0.52 秒（0.31–1.67） | 25 + 25 |
| 已停止的沙箱收到 HTTP 请求：到响应 | 0.81 秒（0.66–1.33） | 未测 | 10 + 0 |

<a id="r1"></a>
### 结果 1：创建调用返回时新沙箱已在运行，0.82 秒

**问题。** 从发起创建到新沙箱能执行命令，要多久？

**输入。** 每个客户端依次做 10 次、每次间隔 2 秒：用公共镜像 `ubuntu` 以 M 规格创建沙箱，每 0.1 秒调一次 `get()` 直到报告 Running，执行一条 shell 命令，然后删除（[`t_boot`](scripts/aca_sbx_perf.py)）：

```python
sb = c.create_sandbox(disk="ubuntu", cpu="1000m", memory="2048Mi", auto_suspend_seconds=60, labels=...)
# 然后每 0.1 秒 sb.get() 一次，直到 state == "Running"，再执行：
sb.exec("u=$(cut -d' ' -f1 /proc/uptime); b=$(cat /proc/sys/kernel/random/boot_id); ...")
```

**结果。**

| 新建沙箱，M 规格 | 北京的笔记本客户端 | 东亚区域内客户端 |
|---|---|---|
| 创建调用返回（中位数） | 0.88 秒 | 0.82 秒 |
| 1 秒内返回的创建调用 | 8/10 | 7/10 |
| 调用返回后第一次 `get()` 已是 Running | 10 次中 10 次 | 10 次中 10 次 |
| 第一条命令完成，从发起创建算起（中位数） | 1.23 秒 | 0.92 秒 |
| 对运行中的沙箱再执行一次 `exec`（30 次的中位数） | 163.6 毫秒 | 39.4 毫秒 |
| 第一条命令时 guest 内的 `/proc/uptime`（中位数） | 0.83 秒 | 0.64 秒 |
| 10 个沙箱里互不相同的 boot ID 个数 | 10 | 10 |

**说明什么。** 创建调用在沙箱跑起来之后才返回，客户端不需要再写轮询等它。从区域内发起，0.92 秒后沙箱就执行完第一条命令；和笔记本的差距主要是网络，一次 `exec` 往返从北京要 163.6 毫秒，区域内 39.4 毫秒。每个沙箱的 boot ID 都不同，第一条命令执行时内核已运行 0.64 秒：每次创建调用都启动了一个新的 guest。微软说的"1 秒以内"对两个位置的创建调用中位数都成立；区域内 10 次中有 3 次超过 1 秒，最慢 1.47 秒。

**记录。** [`results/raw/boot_laptop.jsonl`](results/raw/boot_laptop.jsonl) 和 [`boot_inregion.jsonl`](results/raw/boot_inregion.jsonl)，每个沙箱一行 `sample`；每个值的范围见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#r1)。

<a id="r2"></a>
### 结果 2：内存模式保留进程，恢复用时 0.39 秒

<img src="images/official_docs_lifecycle.png" width="900" alt="官方图 Lifecycle at a glance。Create 进入 Running。Idle timeout or stop command 把 Running 变为 Stopped，标注 stopping 和 snapshotting。Network traffic or start command 把 Stopped 变回 Running，标注 resuming。Auto-delete policy 把 Stopped 变为 Delete。Running 和 Stopped 在一个标着 Lifecycle policy 的圈里。">

文档怎么描述停止和恢复：[官方生命周期页面](https://sandboxes.azure.com/docs/sandboxes/sandbox/lifecycle)的 "Lifecycle at a glance" 图，整图原样展示。页面写着停止时 "snapshots disk and memory (optional)"（保存磁盘，内存可选），"While resuming it returns to running state under a second"（恢复在 1 秒内回到 Running）。SDK 把这两种选择叫作 `Memory`（保留内存和磁盘）和 `Disk`（只保留磁盘）。

<img src="images/official_BRK448_counter_demo.png" width="900" alt="BRK448 演示 00:24:30 的画面：一个名为 The Matrix 的网页上有 25 个格子，每个格子显示一个沙箱当前的计数。演示中演讲者停止这些沙箱再启动。">

微软自己的演示：Ignite 2026 会话 BRK448（[会话页面](https://ignite.microsoft.com/en-US/sessions/BRK448)，录像 00:24:30）里，25 个沙箱各跑一个计数器；停止再启动后，"they will automatically pick up where you left it off"（它们会自动从停下的地方接着跑）。本次测试照这个思路做，用了一个只把数值保存在内存里的计数器。

**问题。** 停止后再恢复，沙箱里正在跑的进程还在吗？恢复要多久？

**输入。** 每种模式一个 M 规格的 `ubuntu` 沙箱，`auto_suspend_mode` 设为 `Memory` 或 `Disk`。一个计数进程每秒 10 次把 `/dev/shm`（内存）里的数加 1，同时在 home 目录（磁盘）写一个标记文件。然后循环 10 次：读取 guest 状态，`stop()`，等到 Stopped，再等 2 秒，`resume()`，等到 Running，再读一次 guest 状态（[`t_suspend`](scripts/aca_sbx_perf.py)）。

**结果。**

| 每个客户端 10 次 | 内存模式，北京 | 内存模式，东亚 | 磁盘模式，北京 | 磁盘模式，东亚 |
|---|---|---|---|---|
| 恢复 → Running（中位数） | 0.58 秒 | 0.39 秒 | 0.97 秒 | 0.76 秒 |
| 恢复 → 第一条命令完成（中位数） | 0.76 秒 | 0.44 秒 | 1.16 秒 | 0.82 秒 |
| 1 秒内恢复到 Running 的次数 | 10/10 | 10/10 | 10/10 | 10/10 |
| 停止 → Stopped（中位数） | 1.75 秒 | 1.44 秒 | 0.94 秒 | 0.78 秒 |
| 恢复后 boot ID 不变 | 10/10 | 10/10 | 0/10 | 0/10 |
| 计数进程仍在运行 | 10/10 | 10/10 | 0/10 | 0/10 |
| 磁盘上的标记文件还在 | 10/10 | 10/10 | 10/10 | 10/10 |
| 从停止前到恢复后计数器增加了多少 | 5 到 6 | 2 到 3 | 进程已不在 | 进程已不在 |

**说明什么。** 内存模式把整个 guest 冻结再恢复：同一个内核（boot ID 不变）、同一个进程号、计数器停在原处。一个周期在区域内经过 3.95 秒墙钟时间（北京 4.55 秒，均为中位数），而运行时每秒加 10 的计数器只增加了 2 到 6，guest 自己的时钟只走了 0.27 秒（0.58 秒）：沙箱停止期间进程没有运行。区域内恢复用时 0.39 秒，20 次恢复全部在微软说的"1 秒以内"。内存模式的停止更慢，1.44 秒对 0.78 秒，因为要写内存快照。磁盘模式同样在 1 秒内恢复，但 guest 会重新开机（恢复后 `/proc/uptime` 为 0.55 秒）：Agent 的文件还在，进程要重新启动。

**记录。** [`results/raw/suspend_laptop.jsonl`](results/raw/suspend_laptop.jsonl) 和 [`suspend_inregion.jsonl`](results/raw/suspend_inregion.jsonl)，每次停止和恢复一行 `cycle`；详见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#r2)。

<a id="r3"></a>
### 结果 3：从内存快照复制 25 个，每个 0.52 秒，都带着源进程

**问题。** 从一个内存快照复制出沙箱有多快？复制出的沙箱带着快照里的进程吗？

**输入。** 一个 M 规格的源沙箱运行内存计数器；`create_snapshot()` 在源沙箱继续运行的同时做一个 56 MB 的快照。然后同时复制 10 个、删除，再从同一个快照同时复制 25 个；复制用异步客户端发出，每秒 35 个请求（[`_fork`](scripts/aca_sbx_perf.py)）：

```python
snap = src.create_snapshot(name="<run>-fork")
await ac.create_sandbox(snapshot_id=snap_id, disk=None, auto_suspend_seconds=120)   # 每个复制体一次，并发发出
```

**结果。**

| 从一个快照复制 | 复制 10 个，北京 | 复制 10 个，东亚 | 复制 25 个，北京 | 复制 25 个，东亚 |
|---|---|---|---|---|
| 每个复制体的创建调用（中位数） | 3.58 秒 | 0.62 秒 | 0.54 秒 | 0.52 秒 |
| 1 秒内返回的创建调用 | 0/10 | 6/10 | 23/25 | 18/25 |
| 全部复制体都执行完一条命令的时间 | 4.32 秒 | 1.56 秒 | 2.72 秒 | 2.09 秒 |
| boot ID 与源沙箱相同 | 10/10 | 10/10 | 25/25 | 25/25 |
| 复制体里源沙箱的计数进程在运行 | 10/10 | 10/10 | 25/25 | 25/25 |

**说明什么。** 每个复制体都是运行中的源沙箱的一份拷贝：boot ID 相同，计数进程活着，并从它在源沙箱里的值接着往上数。快照前源计数器读数为 39（北京这轮）和 36（东亚这轮）；复制体第一次读到的是 39 到 63，而不是从 1 重新开始。25 个复制体的创建调用中位数 0.52 秒，从第一个请求起 2.09 秒全部执行完一条命令。从笔记本的第一次复制在快照步骤后 0.98 秒开始，每个复制体用了 3.43 到 3.76 秒；6.4 秒后从同一个快照复制的 25 个只用了 0.54 秒。区域内那次复制在自己的快照后 0.23 秒就开始了，更早，却只用了 0.62 秒，所以"紧跟在快照之后"本身并不会造成这个延迟。文档写着 "A restore needs a short warm-up"（恢复需要一段短暂的预热）；11 月 28 日这个延迟只出现了一次，本次测试判断不了它的来源。11 月 29 日按操作步骤重走时，新快照之后的第一次复制又比第二次慢得多，而且这次两个客户端都是如此，所以做完新快照后的第一次恢复要预留时间；重走的记录不在本仓库里。

**记录。** [`results/raw/fork_laptop.jsonl`](results/raw/fork_laptop.jsonl) 和 [`fork_inregion.jsonl`](results/raw/fork_inregion.jsonl)，`fork10_result` 和 `fork25_result` 两行里每个复制体一条；详见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#r3)。

<a id="r4"></a>
### 结果 4：一个 group 里 1,000 个沙箱，29.68 秒，总用时由发请求速度决定

**问题。** 一个 group 能同时起多少个沙箱？总用时由什么决定？

**输入。** 从区域内的编排沙箱发起：在同一个 group 里依次创建 10 个、100 个、1,000 个 XS 规格（0.25 核、0.5 GiB）的 `ubuntu` 沙箱，用异步客户端每秒发 35 个创建请求，同时最多 64 个未返回的请求；用 list 调用确认全部 Running，随机抽 10 个执行一条命令，然后全部删除（[`_burst`](scripts/aca_sbx_perf.py)）。文档写明的限制是每个区域每个订阅每分钟 3,000 个 API 请求，即每秒 50 个；每秒 35 个给 list 和 exec 调用留了余量。

<img src="images/burst-1000-zh.png" width="900" alt="左图：从第一个创建请求起的秒数上两条阶梯线。灰线：已发出的创建请求，每秒 35 个均匀上升，约 28.5 秒到 1,000。蓝线：已 Running 的沙箱，即创建调用已返回，比灰线晚约 0.8 秒，29.7 秒时 1,000 个全部 Running。右图：每个沙箱创建调用用时的直方图，大多在 0.65 到 1.0 秒之间，中位数 0.76 秒，长尾到 1.8 秒。">

左图：已发出的请求（灰）和已 Running 的沙箱（蓝）随时间的变化；从第一个到最后一个沙箱，蓝线都比灰线晚约 0.8 秒。右图：1,000 个创建调用各自的用时。

| 一次突发（区域内客户端，XS 规格） | 突发规模：10 个 | 突发规模：100 个 | 突发规模：1,000 个 |
|---|---|---|---|
| 全部 Running 用时 | 1.05 秒 | 4.02 秒 | 29.68 秒 |
| 每个创建调用（中位数） | 0.79 秒 | 0.77 秒 | 0.76 秒 |
| 1 秒内返回 | 10/10 | 92/100 | 889/1000 |
| 发出全部创建请求用时 | 0.3 秒 | 2.8 秒 | 28.5 秒 |
| 失败 / HTTP 429 重试 | 0 / 0 | 0 / 0 | 0 / 0 |
| 全部删除用时 | 2.0 秒 | 3.3 秒 | 29.0 秒 |

<img src="images/portal_burst_metrics.png" width="900" alt="Azure Container Apps Sandboxes 门户里 sandbox group sbg-perf-1128（eastasia）的概览页。计数显示 500 total sandboxes、500 running、0 not running。来自 Azure Monitor 的最近一小时运行指标：Running Cores 每个区间最大值 250 cores，约 23:13 出现一个台阶；Running Memory 每个区间最大值 500 GiB，同一个台阶。">

产品自己看到的同一次突发：[Azure Container Apps Sandboxes 门户](https://sandboxes.azure.com/)里这个 group 的概览页，运行指标来自 Azure Monitor。峰值 250 个运行核、500 GiB，正是 1,000 个沙箱 × 0.25 核、× 0.5 GiB。顶部计数显示 500，是因为页面在 23:16 左右加载（[`images/SOURCES.json`](images/SOURCES.json)），当时 1,000 个沙箱正在删除；本次测试没有查明页面为什么显示 500 而不是实时数量。截图裁到页面本身，含订阅 ID 的浏览器地址栏已裁掉。

**说明什么。** 这个 group 接下了 1,000 个沙箱，没有失败，也没有被限流，每个沙箱的创建调用从头到尾都是 0.76 秒左右：前 100 个调用的中位数 774.9 毫秒，最后 100 个 749.2 毫秒。29.68 秒的总用时就是以每秒 35 个的速度发完 1,000 个请求的 28.5 秒，再加一个创建调用；group 变满时服务没有变慢。更快的发送速度受每秒 50 个请求的 API 限制，本次测试没有去试这个上限。这次突发用了 250 个核；每个区域每个订阅默认配额是 300 个核，所以更大的 XS 突发、或 1,000 个更大规格的沙箱，要先申请提高配额（本订阅是 2,000）。

**记录。** [`results/raw/burst1000_inregion_per_sandbox.json`](results/raw/burst1000_inregion_per_sandbox.json)，每个沙箱一条，含请求和返回时间；以及 [`burst_inregion.jsonl`](results/raw/burst_inregion.jsonl)；详见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#r4)。

<a id="r5"></a>
### 结果 5：HTTP 请求唤醒已停止的沙箱，0.81 秒

**问题。** 一个 HTTP 请求能唤醒已停止的沙箱吗？多久得到响应？

**输入。** 一个 M 规格的 `ubuntu` 沙箱在 8080 端口运行一个小 Python HTTP 服务器，返回自己的进程号、boot ID 和内存计数器。端口以激活方式 `OnDemand`、匿名访问发布。从笔记本循环 10 次：`stop()`，等到 Stopped，再等 3 秒，确认状态仍是 Stopped，然后向端口的公网地址发一个 HTTP GET（[`t_wake`](scripts/aca_sbx_perf.py)）：

```python
port = AddPortRequest(port=8080, auth=PortAuthConfig(anonymous=True), activation_mode="OnDemand")
sb = c.create_sandbox(disk="ubuntu", cpu="1000m", memory="2048Mi", auto_suspend_seconds=3600, ports=[port], labels=...)
# https://<sandbox-id>--8080.eastasia.adcproxy.io
```

**结果。**

| HTTP 唤醒，北京的客户端 | 数值 |
|---|---|
| 请求前一刻的状态 | 10/10 为 Stopped |
| 请求 → 响应头到达（中位数，最小–最大） | 0.81 秒（0.66–1.33） |
| HTTP 状态 200 | 10/10 |
| 与停止前是同一个服务器进程、同一个 boot ID | 10/10 和 10/10 |
| 沙箱 Running 时发同样的请求（3 次的中位数） | 425.9 毫秒 |

**说明什么。** 已停止的沙箱不需要先调用启动：第一个 HTTP 请求就会唤醒它，由停止前的那个服务器进程在 0.81 秒后响应；同一台笔记本向运行中的沙箱发同样的请求是 425.9 毫秒。测试的 10 个周期里这个端口是公开且不需要认证的；服务器只返回计数器、进程号、boot ID 和运行时长，测试结束后沙箱已删除。真实服务请使用[端口文档](https://sandboxes.azure.com/docs/sandboxes/sandbox/ports)里介绍的 Microsoft Entra ID 认证。

**记录。** [`results/raw/wake_laptop.jsonl`](results/raw/wake_laptop.jsonl)，每次停止和 HTTP 请求一行 `cycle`；详见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#r5)。

### 本次测试没有覆盖什么

- **沙箱内部的负载：** CPU、磁盘和网络吞吐，更大的规格，自定义磁盘镜像和数据卷。
- **其他调用方式和位置：** 门户和 `aca` CLI 作为调用方、其他区域、加入 VNet 的 group、私有终结点、出口策略。
- **时间：** 只测了一个晚上；没有持续几小时的负载。每种规模的突发只跑了一次。11 月 29 日按操作步骤重走了一遍，只验证步骤走得通，不算第二次测量；除了结果 3 里提到的观察和操作步骤里的用时，它的数字不发布。
- **费用：** $1.7 是按目录价的估算；写本文时 Cost Management 里还看不到这次运行。
- **一个没有深入调查的现象：** 从快照复制出的沙箱报告的自动挂起时间是 300 秒，而请求的是 120 秒（[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#other-observations)）。

### 仓库文件

| 路径 | 内容 |
|---|---|
| [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) | 测量脚本：`images`、`boot`、`suspend`、`fork`、`burst`、`wake`、`cleanup`；每一步写一行 JSON |
| [`scripts/inregion.py`](scripts/inregion.py) | 在区域内的编排沙箱里运行同一个测量，再把记录取回 |
| [`scripts/build_results.py`](scripts/build_results.py) | 用已发布的记录生成 `results/summary.json`、表格和图；也能检查一次新运行的记录，并为它单独生成报告 |
| [`results/raw/`](results/raw/) | 2026 年 11 月 28 日运行的记录，沙箱 ID 和 boot ID 截为前 8 位十六进制 |
| [`results/summary.json`](results/summary.json)、[`results/tables_zh.md`](results/tables_zh.md) | 本页的全部数字 |
| [`results/official_facts.json`](results/official_facts.json) | 本页引用的微软说法、限制和价格，附链接 |
| [`tests/test_offline.py`](tests/test_offline.py) | 离线测试：解析、统计，记录和页面是否一致；新运行单独生成报告，两次运行的记录会被拒绝 |
| [`requirements.txt`](requirements.txt) | 固定版本的 Python 包：测量用的 SDK、Azure Identity 和 aiohttp，作图用的 matplotlib 和 NumPy |
| [`NOTICE.md`](NOTICE.md) | 数据、四张微软图片、门户截图和引文的来源，以及按什么条件展示 |

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 新建（`boot`）：每个客户端依次创建 10 个沙箱 | 客户端：北京的笔记本（Windows 11 on Arm）和东亚区域内的编排沙箱；被测沙箱：M 规格（1 核、2 GiB、20 GiB 磁盘），东亚 | 笔记本 44.9 秒，区域内 34.1 秒 | M 规格：每个沙箱每秒 0.00003 美元，即每小时 0.108 美元 |
| 停止与恢复（`suspend`）：每个客户端在内存模式和磁盘模式下各循环 10 次 | 两个客户端；每种模式一个 M 规格沙箱 | 笔记本 155.1 秒，区域内 136.1 秒 | M 规格，同上 |
| 快照复制（`fork`）：每个客户端从一个内存快照先复制 10 个，再复制 25 个 | 两个客户端；M 规格的源沙箱和复制体 | 笔记本 19.2 秒，区域内 13.7 秒 | M 规格，同上，源沙箱和每个复制体分别计费 |
| HTTP 唤醒（`wake`）：循环 10 次 | 笔记本；一个 M 规格沙箱 | 95.3 秒 | M 规格，同上 |
| 突发（`burst`）：依次 10 个、100 个、1,000 个沙箱 | 编排沙箱；XS 规格（0.25 核、0.5 GiB、5 GiB 磁盘） | 255.2 秒，其中包括 1,000 个沙箱为门户截图保留的 180 秒 | 1,000 个的突发约 1.58 美元；XS 规格：每个沙箱每秒 0.0000075 美元，即每小时 0.027 美元 |
| 编排沙箱（客户端 2） | 单独的 sandbox group；镜像 `python-3.14`，1 核、2 GiB，Intel Xeon Platinum 8370C | 创建用了 5.64 秒；运行了多久没有记录 | 1 核、2 GiB，费率与 M 规格相同：每小时 0.108 美元 |
| 整次运行（以上全部阶段） | 东亚，两个客户端 | 北京时间 22:34 到 23:19，45 分钟 | 约 1.7 美元：1,000 个的突发 1.58 美元，其他测试和编排沙箱约 0.12 美元 |
| 步骤 1 的离线测试 | 你的电脑；2026 年 12 月 8 日在 Windows、Python 3.13.17 上实测 | 不到 3 秒：`Ran 22 tests`、`OK (skipped=1)` | 不产生 Azure 费用 |

数据来源：每个阶段的耗时，是这项测试的记录文件里第一行和最后一行的时间戳之差，文件都在 [`results/raw/`](results/raw/)：笔记本是 [`boot_laptop.jsonl`](results/raw/boot_laptop.jsonl)、[`suspend_laptop.jsonl`](results/raw/suspend_laptop.jsonl)、[`fork_laptop.jsonl`](results/raw/fork_laptop.jsonl) 和 [`wake_laptop.jsonl`](results/raw/wake_laptop.jsonl)，区域内是 [`boot_inregion.jsonl`](results/raw/boot_inregion.jsonl)、[`suspend_inregion.jsonl`](results/raw/suspend_inregion.jsonl)、[`fork_inregion.jsonl`](results/raw/fork_inregion.jsonl) 和 [`burst_inregion.jsonl`](results/raw/burst_inregion.jsonl)；第一行之前获取令牌的时间和测试之间的间隔都不在其中。编排沙箱的创建用时见 `docs/RESULTS_CN.md` 的[其他观察](docs/RESULTS_CN.md#other-observations)，整次运行的时段见[测试环境](docs/RESULTS_CN.md#test-setup)。价格是 [`results/official_facts.json`](results/official_facts.json) 在 2026 年 11 月 28 日从 [Container Apps 价格页面](https://azure.microsoft.com/zh-cn/pricing/details/container-apps/)记下的按秒计费目录价：每 vCPU 秒 0.000024 美元，每 GiB 秒 0.000003 美元。1.58、0.12 和 1.7 美元是 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#cost) 里说明的估算，不是从 Cost Management 读到的金额，写本文时那里还看不到 11 月 28 日的运行。不包括：快照存储（将按 Premium Blob ZRS 费率计费）、网络流量、11 月 29 日的重走，以及记录没有覆盖的部分，例如编排沙箱的准备。按[操作步骤](#操作步骤)运行、不为门户保留那 180 秒时，按同样的估算约 0.35 美元。

<a id="claims"></a>
## Ignite 2026 官方说法与实测对照

<img src="images/official_BRK448_ga_slide.png" width="900" alt="Ignite 2026 BRK448 会话的微软幻灯片，标题 Azure Container Apps Sandboxes, Generally Available。三栏：Secure microVMs, hardware-isolated, networking, identity；Short-lived and long running agentic workloads with context preserved；Run ultrafast bursty executions with no idle compute cost。">

微软发布的内容：Ignite 2026 会话 BRK448《Run secure agent loops in production with isolated sandboxes at scale》公开幻灯片的第 8 页，即录像 00:03:42 处的画面，整页原样展示（[会话页面](https://ignite.microsoft.com/en-US/sessions/BRK448)，可下载录像和幻灯片；[录像](https://medius.microsoft.com/Embed/video-nc/d8734a1a-bcf5-4871-ab79-ddfed898b641)）。本次测试要核实的两条说法都在这页上：工作负载 "with context preserved"（保留上下文，对应结果 2 和 3），以及 "ultrafast bursty executions with no idle compute cost"（极快的突发执行、空闲不收计算费，对应结果 1、4 和 5）。下表把每条书面说法和 2026 年 11 月 28 日的实测并排放在一起。

| 官方说法（出处） | 2026 年 11 月 28 日实测 | 本次是否成立 |
|---|---|---|
| "Sandboxes boot from cached images in under a second"（从缓存镜像启动不到 1 秒；[Learn：沙箱概述](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)） | 创建调用返回时沙箱已在 Running：区域内 0.82 秒、北京 0.88 秒（中位数）；10 次中分别有 7 次和 8 次在 1 秒内，最慢 1.47 秒（[结果 1](#r1)） | 中位数成立，不是每次都成立 |
| "and resume from snapshots even faster"（从快照恢复更快；同一页面） | 区域内内存模式恢复到 Running 用时 0.39 秒，新建是 0.82 秒（[结果 2](#r2)） | 成立 |
| "suspended with its full memory and disk state snapshotted, and resumes in under a second"（挂起时保存完整的内存和磁盘状态，恢复不到 1 秒；[Tech Community，2026 年 11 月 17 日](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/what-s-new-in-azure-container-apps-at-ignite-26/ba-p/4573042)） | 内存模式：每个客户端的 10 次恢复都在 1 秒内（10/10），boot ID 和进程也 10/10 不变（[结果 2](#r2)） | 内存模式成立；磁盘模式保留文件，但 guest 会重新开机 |
| "Fork a primed sandbox into many replicas, restoring full memory and disk in under a second"（把准备好的沙箱复制成多份，不到 1 秒恢复完整的内存和磁盘；[Sandboxes 文档](https://sandboxes.azure.com/docs/sandboxes)） | 25 个复制体，每个创建调用 0.52 秒（中位数），18/25 在 1 秒内；25/25 都跑着源沙箱的进程（[结果 3](#r3)） | 中位数成立；从北京的第一次复制每个用了 3.58 秒。[快照页面](https://sandboxes.azure.com/docs/sandboxes/snapshots)写着 "A restore needs a short warm-up"（恢复需要短暂预热），本次测试判断不了是不是这个原因 |
| "a single sandbox group can burst to thousands of concurrent sandboxes"（一个 sandbox group 能突发到几千个并发沙箱；[Tech Community，2026 年 11 月 17 日](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/what-s-new-in-azure-container-apps-at-ignite-26/ba-p/4573042)） | 1,000 个沙箱 29.68 秒全部 Running，0 失败，0 次 HTTP 429（[结果 4](#r4)） | 1,000 个成立；更多没有测 |
| "It can resume on a start command or automatically on arriving network traffic"（收到启动命令或网络流量时自动恢复；[GA 公告](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/azure-container-apps-sandboxes-now-generally-available/ba-p/4559125)） | 10 次 HTTP 请求都唤醒了已停止的沙箱，由停止前的同一个服务器进程在 0.81 秒后响应（中位数；10/10；[结果 5](#r5)） | 成立 |
| "Stopped sandboxes incur no compute charges"（已停止的沙箱不收计算费；[Learn：沙箱概述](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)） | 没有测：写本文时 Cost Management 里还看不到这次运行 | 未测 |

这些说法、出处和读取日期都记在 [`results/official_facts.json`](results/official_facts.json)。

<a id="steps"></a>
## 操作步骤

在自己的订阅里测量。每一步写明在哪里运行、应该看到什么。

**执行边界：** 2026 年 11 月 29 日，用 run tag `replay1129` 把这些步骤重新走了一遍：在北京的一台 Windows 11 笔记本上运行，用的是 11 月 28 日建好的资源组和 sandbox group。按原文执行、结束时与“预期”一致的有：步骤 1 的 `python -m venv`、`Activate.ps1` 和两条检查命令，步骤 2 的 `az account set` 和配额查询，步骤 3 全部，步骤 4 的 `inregion.py` 命令，步骤 5，以及步骤 6 的两次清理。有三处不同：`pip install -r requirements.txt` 停在公司的包镜像上，因为镜像里没有 `azure-containerapps-sandbox` 1.0.0b1，而这台笔记本上的 `pip` 也无法从 PyPI 下载，于是按[某一步停下来时](#某一步停下来时)里的办法从本地文件夹安装；突发加了 `--extra "--sizes 10 100"`，只跑到 100 个沙箱；代码用的是本目录的副本，步骤 1 的 `git clone` 和 `sparse-checkout` 另外从 GitHub 执行过。没有重跑的有：Azure CLI 和 `aca` CLI 的安装（两者事先已装好）、`az login`（沿用已有登录）、`az group create`、步骤 2 和 4 里的 `aca sandboxgroup` 命令（group 和角色已经存在），以及 `az group delete`（资源组保留）。这次重走验证了步骤走得通，下表的用时也来自它；它的测量数字不发布。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码，安装 Python 3.13 或更高版本、SDK 和 `aca` CLI，并运行离线测试 | `git sparse-checkout`、`pip install -r requirements.txt`、`python -m unittest discover -s tests -v` | 约 1 分钟，另加 pip 下载 |
| 2 | 你的电脑 | 登录，创建资源组和 sandbox group | `az login`、`az group create`、`aca sandboxgroup create` | 登录后不到半分钟 |
| 3 | 你的电脑 | 从电脑测量：新建、停止与恢复、快照复制、唤醒 | `python scripts/aca_sbx_perf.py boot` 等 | 6 到 7 分钟 |
| 4 | 你的电脑和区域内 | 可选：从区域内测量，包括突发 | `aca sandboxgroup identity assign`、`aca sandboxgroup role create`、`python scripts/inregion.py` | 约 7 分钟 |
| 5 | 你的电脑 | 为自己这次运行单独生成表格和图 | `python scripts/build_results.py import`，然后 `build --records ... --out ...` | 不到 3 秒 |
| 6 | 你的电脑 | 删除测试创建的资源 | `python scripts/aca_sbx_perf.py cleanup`、`az group delete` | 约 3 分钟，另加删除资源组 |

用时取自 11 月 29 日的重走；步骤 2、步骤 4 的 `aca` 命令和 1,000 个的突发取自 11 月 28 日的运行，突发不含当时为门户保留的 180 秒。登录、从 PyPI 下载包和 `az group delete` 没有计时。步骤 5 的用时是 2026 年 12 月 9 日在已发布记录的副本上实测的（[`docs/TESTING_CN.md`](docs/TESTING_CN.md#核对一次新的测量)）；其余步骤的用时在本仓库的文件里都没有记录，请当作首次运行的估计，不要当作实测。命令按 Windows 上的 PowerShell 7 写，也只在这里运行过；bash 和其他系统里，变量、数组、循环、虚拟环境和路径都要换成各自的写法。

**前提条件。** Git 2.25 或更高版本（用于 `sparse-checkout`）、Python 3.13 或更高版本、[Azure CLI](https://learn.microsoft.com/zh-cn/cli/azure/install-azure-cli)，以及按 [CLI 快速入门](https://sandboxes.azure.com/docs/sandboxes/quickstart/setup-cli)安装的 `aca` CLI。用 `git --version`、`python --version`、`az version` 和 `aca --version` 检查；两次运行用的都是 `aca` 1.0.0-preview.5，11 月 29 日重走时用的是 Git 2.56.1、Python 3.13.15 和 Azure CLI 2.93.0。还需要一个 Azure 订阅，并且你有权在其中创建资源组和 sandbox group、在其上分配角色：所有者（Owner），或者参与者（Contributor）加上用户访问管理员（User Access Administrator）或基于角色的访问控制管理员（Role Based Access Control Administrator）。`aca sandboxgroup create` 会把新 group 上的 `Container Apps SandboxGroup Data Owner` 授予当前登录的用户，步骤 4 的 `role create` 把它授予编排沙箱的托管标识；两者都是角色分配。每个区域每个订阅默认 300 个沙箱核心的配额够跑全部步骤；1,000 个 XS 沙箱的突发用其中 250 个。你的电脑要能通过 HTTPS 访问数据面 `management.<region>.azuredevcompute.io`，唤醒测试还要访问 `<sandbox-id>--8080.<region>.adcproxy.io`。按目录价，2026 年 11 月 28 日的运行约 $1.7，其中 $1.58 是 1,000 个的突发，这 1,000 个沙箱为了门户截图多保留了 180 秒。下面的步骤不做这一保留；按同样的估算，突发约 $0.23，全部步骤约 $0.35（[费用](docs/RESULTS_CN.md#cost)）。

### 1. 获取代码、安装并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/ACA-Sandboxes-Performance
cd Agents/ACA-Sandboxes-Performance
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

按 [CLI 快速入门](https://sandboxes.azure.com/docs/sandboxes/quickstart/setup-cli)安装 `aca` CLI，并安装 [Azure CLI](https://learn.microsoft.com/zh-cn/cli/azure/install-azure-cli)。预期：`python -c "import azure.containerapps.sandbox"` 没有输出，`aca --version` 打印版本号，`python -m unittest discover -s tests -v` 以 `Ran 22 tests` 和 `OK` 结束（未安装 Azure SDK 时为 `OK (skipped=1)`；详见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。如果包镜像里没有 `azure-containerapps-sandbox` 1.0.0b1，`pip` 会停在 `No matching distribution found`，处理办法见[某一步停下来时](#某一步停下来时)。

### 2. 登录并创建 group

```powershell
$S = "<subscription-id>"; $G = "rg-aca-sbx-perf"; $R = "eastasia"; $GROUP = "sbg-perf"
az login
az account set --subscription $S
az group create --name $G --location $R
aca sandboxgroup create --name $GROUP --location $R -s $S -g $G
```

预期：出现 `Created sandbox group: sbg-perf`，以及一行说明已给你授予该 group 上的 `Container Apps SandboxGroup Data Owner`。做突发前先看核心配额：`az rest --method get --url "https://management.azure.com/subscriptions/$S/providers/Microsoft.App/locations/$R/usages?api-version=2024-03-01"` 会列出 `SandboxCores` 及其上限；1,000 个 XS 沙箱需要 250 个核。

### 3. 从电脑测量

```powershell
$A = @("--subscription", $S, "--resource-group", $G, "--group", $GROUP, "--region", $R, "--run-tag", "perf1", "--out", "runs\perf1\raw")
python scripts/aca_sbx_perf.py boot -n 10 @A
python scripts/aca_sbx_perf.py suspend -n 10 --modes Memory Disk @A
python scripts/aca_sbx_perf.py fork --ks 10 25 --poll-list 0.5 @A
python scripts/aca_sbx_perf.py wake -n 10 --gap 3 @A
```

每项测试每一步打印一行，最后输出 `summary -> runs\perf1\raw\<test>_laptop_summary.json`。四项合计 6 到 7 分钟，并会删除自己创建的所有沙箱和快照。`wake` 测试运行期间会把沙箱的 8080 端口不带认证地公开；那里的服务器只返回计数器、进程号、boot ID 和运行时长。

### 4. 可选：从区域内测量

编排沙箱放在单独的 group 里，这个 group 的托管标识被授权管理被测 group，所以不需要把任何凭据复制进去：

```powershell
aca sandboxgroup create --name "$GROUP-orch" --location $R -s $S -g $G
aca sandboxgroup identity assign --group "$GROUP-orch" --system-assigned -s $S -g $G --region $R
$P = "<principal-id>"  # 上一条命令打印的 Principal ID
aca sandboxgroup role create --group $GROUP --role "Container Apps SandboxGroup Data Owner" --principal-id $P -s $S -g $G --region $R
$B = @("--subscription", $S, "--resource-group", $G, "--group", $GROUP, "--orch-group", "$GROUP-orch", "--region", $R, "--run-tag", "perf1")
python scripts/inregion.py start @B
foreach ($ph in "boot", "suspend", "fork", "burst") {
  python scripts/inregion.py launch --phase $ph @B
  python scripts/inregion.py watch --phase $ph --every 10 --max-seconds 900 @B
}
python scripts/inregion.py pull --dest runs\perf1\raw_inregion @B
```

预期：`identity assign` 打印 `Principal ID: <id>`，把它填进 `$P`；`role create` 打印 `Assigned role: Container Apps SandboxGroup Data Owner`；`start` 打印编排沙箱的 ID、`pip install ... exit=0` 和 `IDENTITY_ENDPOINT`；每次 `watch` 以 `PHASE_DONE <phase> exit=0` 结束；`pull` 列出每个文件及其 SHA-256。突发会创建 10 个、100 个、1,000 个 XS 沙箱，再全部删除。

### 5. 为这次运行生成表格和图

```powershell
python scripts/build_results.py import --raw runs\perf1
python scripts/build_results.py build --records runs\perf1\records --out runs\perf1\report
```

预期：先出现 `imported <n> files of run perf1 into runs\perf1\records`，然后是 `summary.json, tables_en.md, tables_zh.md, time-to-ready-en.png, ... -> runs\perf1\report`。报告按本页的版式放你自己的数字：把 `runs\perf1\report\tables_zh.md` 和 [`results/tables_zh.md`](results/tables_zh.md) 对照着看。本仓库自己的记录和结果保持不变。如果一个文件夹里不是恰好一次跑完的运行，导入会拒绝：例如同一项测试两次写进同一个 `--out`，文件里出现两行 warm-up；出现两个 run tag；或某项测试缺少它的 summary 文件。每次运行都用新的 `--run-tag` 和 `--out`。没有区域内记录时，区域内那一列显示“未测”，也不生成突发图。

### 6. 清理

```powershell
python scripts/aca_sbx_perf.py cleanup --all-in-group @A
python scripts/aca_sbx_perf.py cleanup --all-in-group --subscription $S --resource-group $G --group "$GROUP-orch" --region $R --run-tag perf1 --out runs\perf1\raw
az group delete --name $G
```

预期：每次清理都以一行 `cleanup/done` 结束，统计它删除的沙箱和快照数量；如果测试已经自己删干净了，就是 0 和 0。已停止的沙箱和空的 group 不产生计算费用；删除资源组会一并删除 group。

<a id="stuck"></a>
### 某一步停下来时

- **`ModuleNotFoundError: azure.containerapps.sandbox` 或 `No matching distribution found for azure-containerapps-sandbox==1.0.0b1`：** SDK 需要 Python 3.13 或更高版本，`1.0.0b1` 要从 PyPI 安装；较旧的内部镜像可能只有 `0.1.0b4`。只能访问内部镜像时，先在能访问 PyPI 的机器上运行 `pip download azure-containerapps-sandbox==1.0.0b1 --no-deps --index-url https://pypi.org/simple -d wheels`，把 `wheels` 文件夹拷过来，再运行 `pip install --find-links wheels -r requirements.txt`。
- **`build_results.py import` 报 `records rejected: ...`：** 文件夹里不止一次运行，或有测试没跑完，提示里会写出文件名。把每次运行的记录分开放，或者用新的 `--run-tag` 和 `--out` 重新跑这项测试。
- **数据面返回 `AuthorizationFailed` 或 403：** 登录的用户或编排沙箱的托管标识需要被测 group 上的 `Container Apps SandboxGroup Data Owner`。角色分配可能要一分钟才生效。
- **突发时出现 HTTP 429：** 脚本会退避重试并记录重试次数；如果订阅里还有别的工作在分享每分钟 3,000 个请求的额度，就调低 `--rate`。
- **编排沙箱在某个阶段中途停了：** 沙箱只把收到的调用算作活动；`inregion.py watch` 每隔几秒发一次 `exec`，让它保持运行。一直运行 `watch` 直到出现 `PHASE_DONE`。
