# 实现效果详情：ACA Sandboxes 实测的每一项测量

[English](RESULTS.md) · 返回 [README](../README_CN.md) · [测试](TESTING_CN.md)

本页列出这次运行的每个数字，包括最小值、最大值，100 个以上数值时还有 P90 和 P99，以及参数、费用估算和测到但没有专门测量的现象。README 给出五个结论，本页供你逐项核对。所有数值来自 [`results/summary.json`](../results/summary.json)，由 [`scripts/build_results.py`](../scripts/build_results.py) 根据 [`results/raw/`](../results/raw/) 里的记录生成。

<a id="test-setup"></a>
## 测试环境

| 项目 | 内容 |
|---|---|
| 日期和时间 | 2026 年 11 月 28 日北京时间 22:34 到 23:19（UTC 14:34 到 15:19） |
| 区域和资源 | 东亚（`eastasia`），一个订阅，一个资源组，里面两个 sandbox group：被测 group 和编排沙箱所在的 group |
| 数据面 | `https://management.eastasia.azuredevcompute.io`，API 版本 2026-09-01-preview |
| Python 包 | `azure-containerapps-sandbox` 1.0.0b1、`azure-identity` 1.27.0、`aiohttp` 3.14.5 |
| group、身份、角色 | `aca` CLI 1.0.0-preview.5：`sandboxgroup create`、`sandboxgroup identity assign --system-assigned`、`sandboxgroup role create` |
| 客户端 1 | 北京的笔记本，Windows 11 on Arm，Python 3.13.15，用 Azure CLI 登录，网络经过 Microsoft Global Secure Access |
| 客户端 2 | 放在单独 group 里的编排沙箱，镜像 `python-3.14`（Python 3.14.10），1 核 2 GiB，Intel Xeon Platinum 8370C，系统分配托管标识，在被测 group 上有 `Container Apps SandboxGroup Data Owner` |
| 被测沙箱 | 公共镜像 `ubuntu`：Ubuntu 26.04.1 LTS，内核 6.12.115-adc.6，`/dev/shm` 为 tmpfs，用户 `root`。新建、停止与恢复、快照复制和唤醒用 M 规格（1 核、2 GiB、20 GiB 磁盘）；突发用 XS 规格（0.25 核、0.5 GiB、5 GiB 磁盘） |
| 网络距离 | 一次 list 调用：北京 135.8 毫秒，区域内 11.0 毫秒（5 次的中位数）。对运行中的沙箱执行一次 `true`：163.6 毫秒和 39.4 毫秒（30 次的中位数） |
| 计时 | 客户端进程里的 `time.perf_counter()`。起点：SDK 调用或 HTTP 请求发出之前。终点：调用返回、第一次报告目标状态的 `get()`、第一条 `exec` 返回，或 HTTP 响应头到达。`get()` 每 0.1 秒查一次，状态变化的时刻精确到一次查询 |
| 预热 | 每项测试开始前先做 list 调用（不计时），取得令牌并建立连接 |

README 里的测试拓扑图 [`images/test-topology-zh.png`](../images/test-topology-zh.png) 画的是同一套布置。

## 脚本调用了什么

[`scripts/aca_sbx_perf.py`](../scripts/aca_sbx_perf.py) 的每项测试都用 `azure-containerapps-sandbox` 1.0.0b1 的 `SandboxGroupClient` 连接该区域的数据面端点；快照复制和突发另外用同一个包里的异步客户端。开始计时前，先调一次 `list_sandboxes()` 取得令牌，再调 5 次测网络距离。调用顺序如下：

| 测试 | 按顺序的 SDK 调用 |
|---|---|
| `boot` | 每个沙箱：`create_sandbox(disk, cpu, memory, auto_suspend_seconds=60, labels)`；每 0.1 秒 `get()` 一次直到 Running；`exec()` 执行 guest 状态命令；`exec("true")` 三次；第一个沙箱再多一次 `exec()`，读取操作系统、内核和 CPU；`get()` 和 `get_stats()`；`delete()`；停 2 秒 |
| `suspend` | 每种模式：`create_sandbox(..., auto_suspend_mode="Memory" 或 "Disk")`；两次 `exec()` 启动内存计数器、写磁盘标记。每个周期：`exec()` 执行 guest 状态命令；`stop()`；`get()` 直到 Stopped；停 2 秒；`resume()`；`get()` 直到 Running；`exec()` 执行 guest 状态命令 |
| `fork` | 源沙箱 `create_sandbox()`；同上启动计数器；`create_snapshot(name)`；`get()`。每轮复制 10 个和 25 个：每个复制体一次 `create_sandbox(snapshot_id, disk=None, auto_suspend_seconds=120)`，每秒 35 个请求；每 0.5 秒 `list_sandboxes(states=["Running"])` 直到全部复制体都列出；每个复制体 `exec()`；每个复制体 `delete_sandbox()`。最后 `delete()` 源沙箱并 `delete_snapshot()` |
| `burst` | 每种规模：每个沙箱一次 `create_sandbox(disk, cpu="250m", memory="512Mi", auto_suspend_seconds=60, labels)`，每秒 35 个请求，收到 HTTP 429 就等待后重试，最多 8 次；每 1 秒 `list_sandboxes(labels, states=["Running"])` 直到全部列出；随机抽 10 个 `exec()`；本次运行让 1,000 个保留 180 秒给门户截图（`--hold 180 --hold-min 1000`）；按同样的速度逐个 `delete_sandbox()`；每 5 秒 `list_sandboxes(labels)` 直到一个不剩 |
| `wake` | `create_sandbox(..., ports=[AddPortRequest(port=8080, auth=PortAuthConfig(anonymous=True), activation_mode="OnDemand")])`；启动计数器；`exec()` 启动 HTTP 服务器；`get()` 读取端口地址；Running 时发三次 HTTP GET。每个周期：一次 HTTP GET；`stop()`；`get()` 直到 Stopped；停 3 秒；`get()`；计时的 HTTP GET；`get()` 直到 Running |
| `cleanup` | `list_sandboxes()`，逐个 `delete_sandbox()`；`list_snapshots()`，逐个 `delete_snapshot()` |

[`scripts/inregion.py`](../scripts/inregion.py) 在编排沙箱里运行同一个脚本：`start` 用 `create_sandbox()` 创建沙箱，用 `write_file()` 上传脚本，用 `exec("pip install ...")` 安装依赖；`launch` 用 `exec()` 在后台启动一个阶段；`watch` 每 10 秒用 `exec()` 读一次阶段日志；`pull` 用 `read_file()` 取回每个文件，并和沙箱里算出的 SHA-256 比对。

<a id="r1"></a>
## 结果 1：新建沙箱

每个客户端依次创建 10 个沙箱，间隔 2 秒，每个测完即删除。

| 新建沙箱，M 规格，`ubuntu` | 北京的客户端：中位数（最小–最大） | 东亚区域内客户端：中位数（最小–最大） |
|---|---|---|
| 创建调用返回 | 877.8 毫秒（806.6–1163.7） | 820.7 毫秒（720.3–1466.9） |
| 第一次 `get()` 报告 Running | 1017.0 毫秒（942.9–1313.0） | 835.7 毫秒（742.3–1482.2） |
| 第一条命令完成，从发起创建算起 | 1227.8 毫秒（1125.4–1504.1） | 920.6 毫秒（807.3–1557.2） |
| 1 秒内返回的创建调用 | 8/10 | 7/10 |
| 调用返回后第一次 `get()` 已是 Running | 10 次中 10 次 | 10 次中 10 次 |
| 第一条命令需要的尝试次数（最大值） | 1 | 1 |
| 第一条命令时 guest 内的 `/proc/uptime` | 0.83 秒（0.76–1.09） | 0.64 秒（0.55–1.05） |
| 10 个沙箱里互不相同的 boot ID 个数 | 10 | 10 |
| 对运行中的沙箱执行 `true`，30 次 | 163.6 毫秒（149.6–196.1） | 39.4 毫秒（31.8–81.0） |

"第一次 `get()` 报告 Running"比创建调用晚一次 `get()` 往返；创建调用本身在沙箱 Running 之后才返回。

<a id="r2"></a>
## 结果 2：停止与恢复

每种模式、每个客户端一个沙箱，各循环 10 次：读 guest 状态，`stop()`，查询到 Stopped，等 2 秒，`resume()`，查询到 Running，再读一次 guest 状态。guest 状态是一行 shell 输出：内核运行时长、boot ID、保存在 `/dev/shm` 里的计数器值、计数进程是否还在，以及 home 目录里的标记文件。

| 每种模式、每个客户端 10 次 | 内存模式，北京 | 内存模式，东亚 | 磁盘模式，北京 | 磁盘模式，东亚 |
|---|---|---|---|---|
| 停止 → Stopped，毫秒 | 1747.9（1621.1–3215.7） | 1444.5（1384.9–2463.3） | 939.8（921.8–1116.2） | 782.4（683.0–1140.7） |
| 恢复调用返回，毫秒 | 433.0（399.3–740.4） | 352.2（311.6–446.1） | 811.2（763.4–847.7） | 742.7（698.3–818.3） |
| 恢复 → Running，毫秒 | 580.8（539.7–873.5） | 387.1（325.9–460.1） | 965.6（912.3–993.8） | 758.5（712.2–833.4） |
| 恢复 → 第一条命令完成，毫秒 | 756.6（721.2–1059.2） | 437.0（375.2–538.3） | 1162.0（1092.7–1188.6） | 823.2（772.0–898.2） |
| 1 秒内恢复的次数 | 10/10 | 10/10 | 10/10 | 10/10 |
| boot ID 不变 | 10/10 | 10/10 | 0/10 | 0/10 |
| 同一个计数进程仍在运行 | 10/10 | 10/10 | 0/10 | 0/10 |
| 标记文件还在 | 10/10 | 10/10 | 10/10 | 10/10 |
| 一个周期里计数器的增量 | 5 到 6 | 2 到 3 | 进程已不在 | 进程已不在 |
| 恢复后的 `/proc/uptime`，秒 | 18.55（6.07–30.99） | 15.43（4.73–25.84） | 0.8（0.76–0.84） | 0.55（0.51–0.56） |
| 从停止调用到恢复后第一条命令的墙钟时间，秒 | 4.55（4.35–5.94） | 3.95（3.78–4.92） | 4.11（4.02–4.27） | 3.62（3.46–4.0） |
| 两次读取之间 `/proc/uptime` 的增量，秒 | 0.58（0.56–0.93） | 0.27（0.22–0.37） | guest 已重启 | guest 已重启 |

数值为中位数（最小–最大）。内存模式下，uptime 随周期逐次增长，因为 guest 每次恢复后都会继续运行；但在一个周期之内，它只增加停止冻结前和恢复后实际运行的那一点时间：区域内一个 3.95 秒的周期里只增加 0.27 秒。按每秒加 10 计算，计数器的增量和它一致。磁盘模式下，每次恢复后 uptime 都从 1 秒以下重新开始，因为 guest 重新开机，所以它在一个周期里的增量没有意义。

<a id="r3"></a>
## 结果 3：从内存快照复制

每个客户端一个源沙箱运行计数器；3 秒后 `create_snapshot()` 在源沙箱继续运行的同时做快照。然后同时复制 10 个、删除，再从同一个快照同时复制 25 个。复制由异步客户端发出，每秒 35 个请求，同时最多 64 个未返回请求；每 0.5 秒用一次 list 调用查看哪些已 Running；然后每个复制体执行一次 guest 状态命令。

| 快照 | 北京的客户端 | 东亚区域内客户端 |
|---|---|---|
| `create_snapshot()` 调用 | 1110.4 毫秒 | 1463.7 毫秒 |
| 快照大小 | 56 MB | 56 MB |
| 快照后源沙箱的状态 | Running | Running |
| 快照前源计数器的读数 | 39 | 36 |

| 复制体 | 复制 10 个，北京 | 复制 10 个，东亚 | 复制 25 个，北京 | 复制 25 个，东亚 |
|---|---|---|---|---|
| 复制在快照步骤之后多久开始，秒 | 0.98 | 0.23 | 6.4 | 2.68 |
| 每个复制体的创建调用，毫秒：中位数（最小–最大） | 3579.3（3432.6–3762.7） | 619.1（375.8–1452.0） | 542.6（406.6–1540.1） | 522.1（310.1–1673.2） |
| 1 秒内返回的创建调用 | 0/10 | 6/10 | 23/25 | 18/25 |
| 全部复制体都执行完一条命令的时间，秒 | 4.32 | 1.56 | 2.72 | 2.09 |
| boot ID 与源沙箱相同 | 10/10 | 10/10 | 25/25 | 25/25 |
| 复制体里计数进程在运行 | 10/10 | 10/10 | 25/25 | 25/25 |
| 第一次检查时的计数器读数 | 46 到 48 | 43 到 48 | 50 到 63 | 39 到 54 |

从快照恢复不接受标签（SDK 1.0.0b1 会拒绝），所以脚本按 ID 跟踪复制体。每个复制体的计数器从快照里的值接着往上数，一直数到被检查的那一刻；越晚检查的复制体读数越大。

<a id="r4"></a>
## 结果 4：一个 group 里的突发

从编排沙箱发起：依次创建 10 个、100 个、1,000 个 XS 规格的 `ubuntu` 沙箱，每秒 35 个请求，同时最多 64 个未返回请求，每个设置 `auto_suspend_seconds=60`。创建调用收到 HTTP 429 时会等待后重试；本次一次都没有。全部 Running 后，随机抽 10 个执行 guest 状态命令；然后以同样的速度全部删除。1,000 个沙箱在删除前保留了 180 秒，以便在门户里查看。

| 突发，XS 规格 | 突发规模：10 个 | 突发规模：100 个 | 突发规模：1,000 个 |
|---|---|---|---|
| Running（创建调用已返回） | 10 | 100 | 1000 |
| 失败 / HTTP 429 重试 | 0 / 0 | 0 / 0 | 0 / 0 |
| 发出全部创建请求用时，秒 | 0.3 | 2.8 | 28.5 |
| 最后一个创建调用返回，秒 | 1.05 | 4.02 | 29.68 |
| list 调用看到全部 Running，秒 | 1.08 | 4.17 | 31.07 |
| 每个沙箱的创建调用，毫秒：中位数（最小–最大） | 789.5（714.2–971.8） | 768.0（681.4–1688.1） | 763.5（631.3–1790.0） |
| 每个沙箱的创建调用，毫秒：P90 / P99 | 数值太少 | 954.1 / 1590.9 | 1018.8 / 1543.2 |
| 1 秒内返回的创建调用 | 10/10 | 92/100 | 889/1000 |
| 前 100 个 / 后 100 个创建调用的中位数，毫秒 | 789.5 / 789.5 | 768.0 / 768.0 | 774.9 / 749.2 |
| 抽样沙箱执行命令成功 | 10/10 | 10/10 | 10/10 |
| 全部删除用时，秒 | 2.0 | 3.3 | 29.0 |

P90 和 P99 用最近秩法计算。文档写明的限制是：每个区域每个订阅每分钟 3,000 个 API 请求，每个区域每个订阅默认 300 个活动核，每个 group 100,000 个沙箱（[限制说明](https://sandboxes.azure.com/docs/sandboxes/limits)）；本订阅在东亚的沙箱核上限是 2,000。1,000 个 XS 沙箱用了 250 个核，门户的 Running Cores 图显示的峰值就是这个数。

<a id="r5"></a>
## 结果 5：HTTP 请求唤醒

只从笔记本测。一个 M 规格的沙箱发布 8080 端口，激活方式 `OnDemand`，匿名访问；沙箱里的 Python HTTP 服务器返回计数器、自己的进程号、boot ID 和运行时长。循环 10 次：`stop()`，查询到 Stopped，等 3 秒，确认状态，然后发一个带 `Cache-Control: no-cache` 的 HTTP GET。

| HTTP 唤醒，10 次 | 数值 |
|---|---|
| 请求前一刻的状态 | 10/10 为 Stopped |
| 请求 → 响应头到达，毫秒：中位数（最小–最大） | 809.0（661.8–1334.9） |
| HTTP 状态 200 | 10/10 |
| 与停止前是同一个服务器进程 / 同一个 boot ID | 10/10 / 10/10 |
| 循环开始前向运行中的沙箱发请求，毫秒：3 次的中位数（最小–最大） | 425.9（387.4–731.0） |

端口地址的形式是 `https://<sandbox-id>--8080.eastasia.adcproxy.io`；记录里保留了这个地址，沙箱 ID 已截短。这个沙箱和它的地址都已不存在。

<a id="cost"></a>
## 费用

整次运行按目录价估算约 $1.7；写本文时 Cost Management 里还看不到这次运行。[价格页面](https://azure.microsoft.com/zh-cn/pricing/details/container-apps/)写明 "Azure Container Apps Express and Sandboxes follow the same pay-per-second pricing as Consumption Plan"（与消耗计划一样按秒计费）：每 vCPU 秒 $0.000024，每 GiB 秒 $0.000003。因此一个 XS 沙箱每秒 $0.0000075。突发的 1,000 个沙箱平均每个运行约 210 秒（30 秒创建时段的一半、为门户保留的 180 秒、29 秒删除时段的一半），约 $1.58；其他测试的 M 规格沙箱和编排沙箱只运行了几分钟，只增加几美分。README 的步骤不为门户保留这 1,000 个沙箱：按同样的估算，平均每个只运行约 30 秒，突发约 $0.23，全部步骤约 $0.35。快照存储将按 Premium Blob ZRS 价格收费，GA 公告里标注为 "coming soon"（即将推出）。已停止的沙箱和空的 group 不产生计算费用。

<a id="other-observations"></a>
## 其他观察

- **复制体的自动挂起时间。** 脚本从快照创建复制体时请求的是 `auto_suspend_seconds=120`，复制体报告的却是 300 秒。见 [`results/raw/fork_laptop.jsonl`](../results/raw/fork_laptop.jsonl) 里的 `fork10_clone_doc` 和 `fork25_clone_doc` 两行。只出现在这一次运行里，没有进一步调查。
- **新 group 里的第一个沙箱。** 编排沙箱是它所在新 group 里的第一个沙箱，镜像是 `python-3.14`，创建用了 5.64 秒。只有这一个观察；测试用的 `ubuntu` 沙箱创建用时 0.6 到 1.8 秒。

## 记录文件

| `results/raw/` 里的文件 | 每一行或每一项的内容 |
|---|---|
| `boot_<client>.jsonl` | 每个沙箱一条 `sample`：创建调用、Running、第一条命令、guest 状态、后续 `exec` 用时 |
| `suspend_<client>.jsonl` | 每次停止和恢复一条 `cycle`：用时、前后的 guest 状态、计数器增量 |
| `fork_<client>.jsonl` | 快照，然后一条 `fork<k>_result`，每个复制体一行 |
| `burst_inregion.jsonl`、`burst<n>_inregion_per_sandbox.json` | 突发的各个步骤；每个沙箱一项，含请求和返回时间 |
| `wake_laptop.jsonl` | 每次停止和 HTTP 请求一条 `cycle` |
| `<test>_<client>_summary.json` | 脚本自己对每项测试的汇总 |
| `public_disk_images.json` | 测试当天服务列出的公共磁盘镜像 |

`<client>` 是 `laptop` 或 `inregion`。沙箱、快照和 boot ID 截为前 8 位十六进制；记录里没有订阅、租户或主体 ID。
