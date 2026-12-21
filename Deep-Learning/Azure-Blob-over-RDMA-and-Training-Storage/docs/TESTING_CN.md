# 测试方法

[README](../README_CN.md) · [详细结果](RESULTS_CN.md) · [English](TESTING.md)

本页说明 README 中每个数字是怎么测出来的、离线测试检查什么、脚本运行之后做过哪些改动，以及哪些没有测。

## 检查项

| 检查 | 命令 | 说明什么 |
|---|---|---|
| 离线测试 | `python -m unittest discover -s tests` | 每个汇总都能从原始文件重新算出，证据文件与 VM 上或 `PROJECTION.json` 中记录的哈希一致，模板完整，中英文页面结构一致，仓库里没有私有信息 |
| 存储汇总 | `python tools/analyze_storage.py --check` | [`data/storage/summary.json`](../data/storage/summary.json) 就是分析脚本从 [`data/storage/`](../data/storage/) 算出的结果 |
| Guest RDMA 汇总 | `python tools/analyze_rdma.py --check` | [`data/rdma/summary.json`](../data/rdma/summary.json) 就是分析脚本从 [`data/rdma/rdma2/`](../data/rdma/rdma2/) 算出的结果 |
| 耗时与费用 | `python tools/time_and_cost.py --check` | [`data/time_and_cost.json`](../data/time_and_cost.json) 就是日志中的阶段时间和保存下来的零售价算出的结果 |
| 图 | `python tools/make_figures.py` | [`images/`](../images/) 中的图由汇总数据画出；[`images/SOURCES.json`](../images/SOURCES.json) 记录各图的 SHA-256 |

## 离线测试

[`tests/test_offline.py`](../tests/test_offline.py) 只用 Python 标准库。

| 测试类 | 检查什么 |
|---|---|
| `AnalyzerTests` | 三个分析脚本逐字节重现已发布的 JSON |
| `ReaderLayoutTests` | 分析脚本能读按 README 第 8、9 步从 VM 收集回来的目录结构：带 `diag/` 和一行 Defender for Endpoint 时间的存储结果得到已发布的汇总；没有 Defender for Endpoint 的运行全部算作“生效前”；没有失败尝试的 RDMA 运行得到相同的数字 |
| `RunningExampleTests` | 两个值从原始输出一路追到页面：第一轮 RDMA 写，`rdmaw1_r1.client.out` 中为 36.88 Gb/s，三轮中位数 36.83；第一轮 BlobFuse2 大文件，读取程序输出 256 × 2³⁰ 字节，6.485 GB/s |
| `EvidenceTests` | VM 上写出的 `data/rdma/rdma2/manifest.sha256` 列出的 189 个文件哈希一致；[`data/storage/PROJECTION.json`](../data/storage/PROJECTION.json) 列出的每个文件与其发布哈希一致；图标与其清单一致，图与 `images/SOURCES.json` 一致；存储运行共 61 条记录，没有失败的轮次 |
| `TemplateTests` | 模板用到的每个参数都已声明；两块网卡都用 API 2026-07-01 并开启 `enableGuestRdma` 和加速网络；VM 规格和镜像；`infra/cloud-init.yaml` 就是 VM 的 `customData`；AMLFS 为 12 TiB 的 Premium-500 |
| `PageTests` | 中英文页面标题层级相同，两个 README 都有六个结果，每个相对链接和图片都存在 |
| `PrivacyTests` | 所有文件中都没有公网 IPv4 地址、具体的存储账户名、订阅路径和 SSH 公钥 |

## 存储数字是怎么测的

[`vm/bench.py`](../vm/bench.py) 运行全部存储测试，每轮向 `results.jsonl` 写一行 JSON。每一轮它：

1. 清空页缓存（`echo 3 > /proc/sys/vm/drop_caches`），并清空 Lustre 锁缓存，保证每个字节都来自存储；
2. 采样 `/proc/stat` 3 秒，得到 VM 的空闲负载；
3. 运行测试命令，记录耗时和整台 VM 的忙碌 CPU 时间（user、nice、system、irq、softirq、steal）；
4. 写出 GB/s（每秒 10⁹ 字节）和每 GiB 净核秒：忙碌时间减去同样时长的空闲负载，再除以搬运的 GiB 数。

| 测试 | 命令 | GB/s 来自 |
|---|---|---|
| T1 大文件 | [`vm/reader.py`](../vm/reader.py) `--threads 64`，读 256 个 1 GiB 文件 | 读取程序自己统计的字节数和时间 |
| T2 小文件 | `reader.py --threads 64 --shuffle-seed <轮次>`，读 50,000 个 1 MiB 文件 | 读取程序自己统计的字节数和时间 |
| azcopy 的 T1 和 T2 | `azcopy copy <container>/big` 或 `/small` 到本地 NVMe，随后删除 | 256 GiB 或 48.8 GiB 除以耗时 |
| T3 保存 checkpoint | `fio --rw=write --bs=16M --size=20G --numjobs=8 --ioengine=psync --end_fsync=1` | 160 GiB 除以耗时 |
| T3 上传 | `azcopy copy` 把保存好的 checkpoint 从本地 NVMe 传到 `ckpt` 容器 | 160 GiB 除以耗时 |
| T4 恢复 checkpoint | 同一条 `fio`，改为 `--rw=read` | 160 GiB 除以耗时 |
| T4 下载 | `azcopy copy` 把上传的 checkpoint 下载到本地 NVMe | 160 GiB 除以耗时 |
| T5 C++ SDK | [`vm/blobbench/blobbench.cpp`](../vm/blobbench/blobbench.cpp) `--mode download`，每块 8 MiB | 程序自己统计的字节数和时间；它还报告自身进程的 CPU |

BlobFuse2 用 [`vm/bf2.yaml.tpl`](../vm/bf2.yaml.tpl)（块缓存）或 [`vm/bf2_fc.yaml.tpl`](../vm/bf2_fc.yaml.tpl)（文件缓存）挂载，每轮之后卸载，不留下任何缓存。azcopy 和 BlobFuse2 用 VM 的托管标识登录。AMLFS 以 `noatime,flock` 挂载；其默认布局把文件的前 1 GiB 放在一个 OST 上，其余按 1 MiB 条带分布到所有 OST（[`data/storage/env/amlfs_layout.txt`](../data/storage/env/amlfs_layout.txt)）。

一轮在 `mdatp` 服务的 `ActiveEnterTimestamp` 之前结束算“Defender for Endpoint 生效前”，之后开始算“生效后”，其余算“生效过程中”。分析脚本从 [`data/storage/env/defender_mde_check.txt`](../data/storage/env/defender_mde_check.txt) 读取这个时间。

结果 5 的 CPU 去向来自 [`vm/diag.sh`](../vm/diag.sh)：每个客户端读取时运行 `mpstat 1` 和 `pidstat -u 1`，分析脚本取 VM 空闲低于 90% 的那些秒的平均值。`diag.sh` 第一次启动几秒后就被停掉，因为被停止的文件缓存测试留下了挂载点和读取进程；这次的输出被丢弃，等到没有 BlobFuse2 挂载、读取进程和 `mpstat` 进程残留后，重新启动了 `diag.sh`。

## Guest RDMA 测试

[`rdma/rdma_bench.sh`](../rdma/rdma_bench.sh) 在 vm-brdma 上运行，通过 SSH 控制 vm-brdma2。每项测试先在 vm-brdma2 上启动服务端，两台 VM 都启动 `mpstat 1`，在 vm-brdma 上运行客户端，再把服务端输出和 `mpstat` 文件拷回。忙碌核数取 `mpstat` 的平均值：vCPU 数 × (100 − idle − iowait) / 100。

- **建立连接。** 每条 perftest 命令都带 `-R`，即通过 `rdma_cm` 连接 QP。第一次冒烟测试不经 `rdma_cm`、由 perftest 经 TCP 交换连接信息（`-x 1`），没能连上；那次输出没有保留。改用 `-R` 后，第一次冒烟测试就通了。
- **轮询而不是事件。** 第一个脚本用了 `--use_event`，这个 perftest 版本不认识；第二个用了 `-e`，perftest 对 RDMA 写拒绝（`Events feature not available on WRITE verb`），对固定时长的发送也拒绝（`Duration mode doesn't work with events.`）。两组输出都保留在 `data/rdma/rdma2/raw/failed_first_try/` 和 `failed_events_mode/`。带宽结果来自第三个脚本，使用 perftest 默认的轮询模式，不管速率多少，两端各占约一个核。
- **NFS。** vm-brdma 在本地 NVMe 上导出一个目录，内有 8 个 8 GiB 文件，启动 NFS 服务的 RDMA 监听（端口 20049），vm-brdma2 分别以 `proto=rdma` 和 `proto=tcp,nconnect=16` 挂载一次；`fio` 以 8 个任务、队列深度 16 读 1 MiB 块，持续 20 秒。两次尝试 RDMA 挂载都失败；第二次尝试先在 vm-brdma2 上安装了 `linux-modules-extra`，让 `rpcrdma` 模块能够加载，随后内核日志为 `rpcrdma: 'frwr' mode is not supported by device roceP30832p0s0`。

## 与运行过的脚本相比的改动

运行过的脚本都保留在仓库里，要么原样发布，要么带有下表所列的改动。[`data/storage/PROJECTION.json`](../data/storage/PROJECTION.json) 列出每个发布文件对应的运行文件的 SHA-256、发布文件的 SHA-256，以及替换了什么。

| 文件 | 改动 | 原因 |
|---|---|---|
| `vm/stage.sh`、`vm/post_reboot.sh`、`vm/diag.sh`、`vm/t2_filecache.py` | 运行时写死在脚本里的存储账户名改为参数 | 这个名字属于测试订阅 |
| `vm/stage.sh` | 同时写出 `bf2_data_fc.yaml`；运行时这个文件是文件缓存测试之前手工敲同一条 `sed` 命令写出的 | README 少一步 |
| `infra/main.json`、`infra/vm2.json` | 区域、SSH 地址范围、SSH 密钥、存储账户名和标签改为参数；NSG 规则名改为 `Allow-SSH-33901` | 模板是用这些值生成的；把运行时的值代回去，两个模板都还原为运行过的模板，只有标签和规则名不同 |
| `infra/cloud-init.yaml` | 从模板的 `customData` 解码得到 | 与 VM 实际收到的内容完全一致 |
| `rdma/rdma_bench.sh` | 把运行过的三个脚本（`data/rdma/rdma2/rdma2_bench.sh`、`_v2.sh`、`_v3.sh`）合成一个：第一个的套接字和时延测试，第三个去掉事件模式后的 RDMA 带宽测试，第二个的 NFS 部分；以第二台 VM 的 IP 为参数，并在 vm-brdma 上安装 `qperf`、`iperf3` 和 `nfs-kernel-server`，运行时这些是在第一个脚本之前手工装的 | 用一个脚本代替三次尝试。合成后的脚本没有作为一个整体运行过 |
| 数据文件 | 存储账户名和 Defender for Cloud 服务主体的对象 ID 替换为 `<storage-account>` 和 `<defender-for-cloud-service-principal>` | 两者都能识别出测试订阅 |

README 的步骤与运行还有两处不同：专用终结点在生成测试数据之前创建，而运行时它是在第一次上传被拒之后才加上的（随后 `vm/upload.sh` 经它重新上传）；文件缓存测试跑 3 轮，运行时只跑了 1 轮。

## 文件在哪里

| 路径 | 内容 |
|---|---|
| [`data/storage/results.jsonl`](../data/storage/results.jsonl) | 每轮存储测试一行：命令、秒、GB/s、CPU、工具输出 |
| [`data/storage/runs/`](../data/storage/runs/) | 每轮存储测试的完整输出，按测试、目标和轮次各一个文件 |
| [`data/storage/cpu/`](../data/storage/cpu/) | CPU 去向分析的 `mpstat`、`pidstat` 和输出 |
| [`data/storage/env/`](../data/storage/env/) | 内核、设备、Guest RDMA 设备、AMLFS 布局、客户端版本、Defender for Endpoint 状态 |
| [`data/storage/logs/`](../data/storage/logs/) | VM 上每个安装和测试脚本的日志，以及部署日志 |
| [`data/rdma/rdma2/`](../data/rdma/rdma2/) | VM 写出的 Guest RDMA 运行结果：`bench.log`、每个客户端和服务端输出、两台 VM 的 `mpstat`、三个脚本、设备能力和 `manifest.sha256` |
| [`data/prices/`](../data/prices/) | 从 Azure Retail Prices API 读取的零售价 |
| [`data/public_statements.json`](../data/public_statements.json) | 结果 1 和 README「Guest RDMA 与 Blob over RDMA」一节引用的微软说法，附每个页面的读取日期，以及结果 1 依据的检索 |

## 与文档不一致或原因不明的现象

- **Defender for Endpoint 在测试中途出现。** Defender for Cloud 在测试没有请求的情况下安装了 MDE.Linux 扩展，Defender for Endpoint 在部署开始 24.1 分钟后生效；此后 Blob 路径每 GiB 的 CPU 增加到约三倍。测试没有再把它卸掉，所以因果关系只由时间点和 CPU 数据支持，不是对照实验。
- **NFS over RDMA 挂不上**，尽管 Guest RDMA 公告把 NFS 列为支持的内核态用法。内核日志指出设备不支持 `frwr` 内存注册方式。
- **BlobFuse2 的读取速度超过了 VM 的网络上限。** 这与文档一致：上限只限制出站流量。

## 没有测的

- Blob over RDMA 本身，因为没有资格也没有客户端（结果 1）。
- GPU VM；所有数字都来自 Dv6、Ev6 系列的 CPU VM。
- 装上 Defender for Endpoint 后再卸掉，或者从一开始就带 Defender for Endpoint 跑 Blob 路径。
- 用服务终结点代替专用终结点；Hot 以外的 Blob 存储层，包括预览中的 Turbo 层。
- 多台 VM 同时读 AMLFS 或 Blob；Premium-500 以外的 AMLFS 层级。
- 本测试两种配置以外的 BlobFuse2 设置；非默认并发的 azcopy。
- RDMA 读、网络上限高于 41 Gb/s 的 VM，以及换其他内核跑 NFS over RDMA。
- 按顺序完整执行一遍 README 步骤，以及把 `rdma/rdma_bench.sh` 作为一个整体运行。
