# 详细结果

[README](../README_CN.md) · [测试方法](TESTING_CN.md) · [English](RESULTS.md)

所有存储数字都来自 2026 年 12 月 20 日 Sweden Central 可用区 1 的一台 Standard_D96ds_v6；Guest RDMA 数字来自同一天这台 VM 与同一子网的一台 Standard_E48ds_v6。每个值都是所在组各轮的中位数，多于一轮时括号里给出最低和最高的一轮。每一轮的原始输出都在 [`../data/`](../data/) 下；本页每个数字都由 [`../tools/analyze_storage.py`](../tools/analyze_storage.py)、[`../tools/analyze_rdma.py`](../tools/analyze_rdma.py) 和 [`../tools/time_and_cost.py`](../tools/time_and_cost.py) 从这些原始输出算出。每项测试怎么做的见 [TESTING_CN.md](TESTING_CN.md)。

“生效前”“生效后”指 Defender for Endpoint：Defender for Cloud 在测试过程中给 VM 装上了它，从 09:47:24 UTC 起生效（[`../data/storage/env/defender_mde_check.txt`](../data/storage/env/defender_mde_check.txt)）。一轮在这个时间之前结束算“生效前”，在它之后开始算“生效后”。

## 测试环境

| 部分 | 配置 |
|---|---|
| 测试 VM | Standard_D96ds_v6：96 vCPU、384 GiB，出站网络上限 41 Gb/s，6 块 880 GiB 本地 NVMe 组 RAID 0，挂在 `/mnt/nvme`；Ubuntu 24.04，内核 6.17.0-1022-azure；网卡开启加速网络和 Guest RDMA |
| Azure Managed Lustre | AMLFS-Durable-Premium-500，12 TiB，即预配 6 GB/s；3 个 OST；适配内核 6.17 的预编译 Lustre 客户端 2.17.0-28；走 TCP 挂载 |
| Blob Storage | StorageV2、Standard LRS、Hot；因策略关闭了公网访问，经专用终结点 `pe-brdma-blob` 和专用 DNS 区域 `privatelink.blob.core.windows.net` 访问；VM 用托管标识登录（Storage Blob Data Contributor） |
| Blob 客户端 | BlobFuse2 2.5.6（块缓存 64 GiB、16 MiB 块、预取 16、并行度 256；或缓存在本地 NVMe 的文件缓存），azcopy 10.34.4（默认并发），Azure C++ SDK azure-storage-blobs-cpp 12.19.1，配 azure-core-cpp 1.16.5 和 curl |
| 读写程序 | `vm/reader.py`：64 个线程，每个线程以 4 MiB 的 `readv` 读完整个文件；checkpoint 用 `fio` 3.36：8 个任务、16 MiB 块、`psync`，保存结束时 `fsync`；C++ SDK 用 `blobbench`（`vm/blobbench/blobbench.cpp`）；azcopy 各行是把文件拷到本地 NVMe |
| 测试数据 | 256 个 1 GiB 文件；50,000 个 1 MiB 文件，分在 100 个目录；checkpoint 为 8 个 20 GiB 文件，共 160 GiB |
| 第二台 VM，结果 6 | Standard_E48ds_v6：48 vCPU，出站上限 24 Gb/s，网卡开启 Guest RDMA，同一内核，无公网 IP |

## 大文件

256 个 1 GiB 文件，由 `vm/reader.py` 以 64 个线程读取，每轮前清空页缓存。

| 目标 | 轮次 | 读取 GB/s | 整台 VM 的 CPU：每 GiB 核秒 |
|---|---|---|---|
| AMLFS Premium-500 | 生效前（第 1 轮） | 5.68 | 1.34 |
| AMLFS Premium-500 | 生效后（第 2、3 轮） | 5.68 (5.68–5.68) | 1.34 (1.34–1.34) |
| BlobFuse2 块缓存 | 生效前（第 1 轮） | 6.49 | 8.55 |
| BlobFuse2 块缓存 | 生效后（第 2、3 轮） | 3.19 (3.17–3.21) | 28.01 (27.83–28.19) |
| azcopy 下载到本地 NVMe | 生效前（第 1 轮） | 5.87 | 9.02 |
| azcopy 下载到本地 NVMe | 生效后（第 2、3 轮） | 3.09 (3.03–3.15) | 28.10 (27.45–28.74) |

CPU 一列是 `/proc/stat` 中整台 VM 的忙碌 CPU 时间，减去运行前 3 秒基线测得的空闲负载，再除以读取的 GiB 数。6.49 GB/s 时 VM 接收了 51.9 Gb/s，超过 41 Gb/s 的网络上限，因为 Azure 的这个上限只限制出站流量。

## 小文件

50,000 个 1 MiB 文件，用同一个读取程序按随机顺序读取，每轮顺序不同（随机种子 = 轮次号）。

| 目标 | 轮次 | 每秒文件数 | 整台 VM 的 CPU：每 GiB 核秒 |
|---|---|---|---|
| AMLFS Premium-500 | 生效前（第 1 轮） | 5,294 | 1.80 |
| AMLFS Premium-500 | 生效后（第 2、3 轮） | 5,297 (5,297–5,297) | 1.83 (1.83–1.83) |
| BlobFuse2 块缓存 | 生效前（第 1 轮） | 395 | 4.97 |
| BlobFuse2 块缓存 | 生效后（第 2、3 轮） | 389 (386–392) | 5.37 (5.34–5.39) |
| BlobFuse2 文件缓存（缓存在本地 NVMe） | 生效后（第 1 轮） | 238 | 4.55 |
| azcopy 下载到本地 NVMe | 生效前（第 1 轮） | 5,480 | 7.61 |
| azcopy 下载到本地 NVMe | 生效后（第 2、3 轮） | 2,639 (2,630–2,649) | 29.57 (29.18–29.97) |

文件缓存测试只跑了一轮：每秒 238 个文件，比块缓存还慢，于是停掉第 2、3 轮，开始 CPU 去向分析。

## Checkpoint

一个 checkpoint 是 8 个 20 GiB 文件，共 160 GiB，由 `fio` 以 8 个任务写入并在结束时 `fsync`，再读回。azcopy 的上传和下载是本地 NVMe 方案多出来的步骤：本地保存后把 checkpoint 传到 Blob，换一台新 VM 重启前再把它取回。

| 步骤 | 目标 | 秒 | GB/s | 整台 VM 的 CPU：每 GiB 核秒 |
|---|---|---|---|---|
| 保存 | AMLFS Premium-500 | 35.9 (35.5–39.1) | 4.79 (4.39–4.84) | 1.65 (1.64–1.66) |
| 保存 | BlobFuse2，直接写 Blob | 50.3 (50.1–52.7) | 3.42 (3.26–3.43) | 1.78 (1.76–1.80) |
| 保存 | 本地 NVMe | 29.1 (29.0–29.4) | 5.91 (5.85–5.92) | 0.31 (0.30–0.36) |
| 保存后上传 | azcopy，本地 NVMe 上传 Blob | 36.7 (36.7–36.9) | 4.68 (4.65–4.69) | 1.35 (1.35–1.36) |
| 恢复 | AMLFS Premium-500 | 31.0 (30.9–31.0) | 5.55 (5.55–5.55) | 1.31 (1.29–1.32) |
| 恢复 | BlobFuse2，直接从 Blob 读 | 55.6 (55.2–57.3) | 3.09 (3.00–3.11) | 25.76 (25.69–26.26) |
| 恢复 | 本地 NVMe | 14.3 (14.2–15.2) | 11.97 (11.32–12.13) | 0.30 (0.28–0.32) |
| 恢复前下载 | azcopy，从 Blob 下载到本地 NVMe | 57.0 (56.9–57.1) | 3.02 (3.01–3.02) | 28.94 (28.22–29.08) |

本表所有轮次都在 Defender for Endpoint 生效后运行，只有第一次 AMLFS 保存发生在它安装的过程中（39.1 秒）。各条路径保存时 CPU 都不高；从 Blob 读回则不然，和大文件测试一样。

## Azure C++ SDK 下载

`blobbench` 用 Azure C++ SDK 从 `sdk` 容器下载同一大小的对象，每块 8 MiB；三轮都在 Defender for Endpoint 生效前运行。进程 CPU 是 `blobbench` 自身的 CPU 时间；整台 VM 的测法与上面各表相同。

| 对象大小 | 对象数 | 线程数 × 每对象并发 | GB/s | 每秒对象数 | 进程 CPU：每 GiB 核秒 | 整台 VM：每 GiB 核秒 |
|---|---|---|---|---|---|---|
| 1 MiB | 8,192 | 64 × 1 | 1.92 (1.83–2.02) | 1,832.7 (1,746.3–1,928.9) | 1.08 (1.07–1.09) | 1.24 (1.22–1.25) |
| 5 MiB | 1,638 | 64 × 1 | 4.00 (3.99–4.07) | 763.6 (760.4–775.9) | 1.15 (1.13–1.17) | 1.60 (1.58–1.61) |
| 256 MiB | 64 | 8 × 8 | 3.91 (3.83–3.99) | 14.6 (14.3–14.9) | 1.16 (1.15–1.17) | 1.73 (1.71–1.74) |
| 512 MiB | 32 | 8 × 8 | 4.50 (4.47–4.58) | 8.4 (8.3–8.5) | 1.20 (1.20–1.21) | 1.77 (1.76–1.79) |
| 1 GiB | 16 | 8 × 8 | 4.77 (4.68–4.78) | 4.4 (4.4–4.5) | 1.24 (1.23–1.28) | 1.82 (1.81–1.91) |
| 4 GiB | 4 | 4 × 16 | 4.51 (4.36–4.53) | 1.1 (1.0–1.1) | 1.32 (1.30–1.33) | 1.92 (1.86–1.93) |

将来有了客户端，同一张表可以在 RDMA 上重测：`blobbench` 的对象大小、数量、线程数和并发都由参数指定。

## CPU 去向

`vm/diag.sh` 让每个客户端再读一次，同时 `mpstat` 和 `pidstat` 每秒采样，此时 Defender for Endpoint 均已生效。各列取 VM 空闲低于 90% 的那些秒的平均值。

| 读取，Defender for Endpoint 已生效 | 数据 | GB/s | 96 核中忙碌的核数 | 用户态 | 内核态（sys） | softirq |
|---|---|---|---|---|---|---|
| AMLFS | 64 × 1 GiB | 5.59 | 7.1 | 0.1% | 6.7% | 0.6% |
| Azure C++ SDK | 2 × 20 GiB | 3.85 | 12.7 | 2.1% | 4.9% | 6.3% |
| azcopy 下载到本地 NVMe | 2 × 20 GiB | 2.57 | 79.3 | 2.7% | 56.1% | 23.7% |
| BlobFuse2 块缓存 | 64 × 1 GiB | 3.03 | 83.2 | 2.1% | 65.1% | 19.5% |

用户态、内核态和 softirq 都是占整台 VM 全部 CPU 时间的比例。原始采样在 [`../data/storage/cpu/`](../data/storage/cpu/)；`pidstat` 记录了 CPU 被哪些进程占用。

## 测试前的上传与拷贝

| 拷贝 | 数据 | 秒 | 结果 |
|---|---|---|---|
| azcopy，本地 NVMe 上传 Blob，专用终结点尚未创建 | 256 × 1 GiB | 3.5 | `Final Job Status: Cancelled`，0 字节：策略已关闭该账户的公网访问 |
| azcopy，本地 NVMe 上传 Blob，专用终结点尚未创建 | 50,000 × 1 MiB | 2.3 | `Cancelled`，0 字节，原因相同 |
| azcopy，本地 NVMe 经专用终结点上传 Blob | 256 × 1 GiB | 58.3 | 完成 |
| azcopy，本地 NVMe 经专用终结点上传 Blob | 50,000 × 1 MiB | 18.4 | 完成 |
| `cp`，64 个进程，本地 NVMe 拷到 AMLFS | 256 × 1 GiB | 56.8 | 完成 |
| `cp`，100 个进程，本地 NVMe 拷到 AMLFS | 50,000 × 1 MiB | 13.8 | 完成 |

## 两台 VM 之间的 Guest RDMA

vm-brdma（Standard_D96ds_v6）发送，vm-brdma2（Standard_E48ds_v6）接收；两者都用 RDMA 设备 `roceP30832p0s0`，即走前端网卡的 RoCE v2，内核 6.17.0-1022-azure；vm-brdma2 记录的版本是来自 Ubuntu 24.04 的 rdma-core 50.0-2ubuntu0.2 和 perftest 24.01.0。每轮带宽测试 10 秒，NFS 读取 20 秒；每轮 RDMA 时延测试发 20,000 条消息，`qperf` 每轮 10 秒。忙碌核数来自运行期间每台 VM 上的 `mpstat`。

| 测试 | Gb/s | 发送端忙碌核数（共 96） | 接收端忙碌核数（共 48） |
|---|---|---|---|
| TCP，1 条流，`iperf3` | 38.33 (37.19–38.40) | 0.46 (0.41–0.66) | 1.13 (1.00–1.14) |
| TCP，8 条流，`iperf3` | 40.24 (40.24–40.24) | 0.43 (0.39–0.43) | 1.89 (0.74–1.92) |
| RDMA 写，1 个 QP，1 MiB 消息，`ib_write_bw` | 36.83 (36.82–36.88) | 0.89 (0.89–0.89) | 0.90 (0.90–0.90) |
| RDMA 写，8 个 QP | 37.53 (37.27–37.55) | 0.88 (0.88–0.89) | 0.88 (0.88–0.88) |
| RDMA 发送，1 个 QP，`ib_send_bw` | 36.90 (36.89–36.92) | 0.98 (0.98–0.98) | 0.99 (0.99–1.00) |
| NFS over TCP，`nconnect=16`，在 vm-brdma2 上用 `fio` 读取 | 39.66 (39.62–39.66) | 1.16 (1.07–1.21) | 4.60 (3.92–4.92) |

| 单向时延 | 平均 µs | 典型 µs | 99 分位 µs | 99.9 分位 µs |
|---|---|---|---|---|
| RDMA 写，8 字节，`ib_write_lat` | 35.42 (35.11–38.35) | 35.12 (34.82–38.06) | 37.41 (37.03–40.28) | 38.66 (38.53–41.60) |
| RDMA 写，4 KiB | 46.15 (46.01–46.55) | 46.18 (46.05–46.59) | 50.21 (49.89–50.65) | 53.22 (52.66–53.66) |
| TCP，8 字节，`qperf tcp_lat` | 58.6 (57.5–60.6) | | | |
| TCP，4 KiB | 60.7 (58.1–63.1) | | | |

`qperf` 只报告平均值。perftest 把[往返时间的一半](https://github.com/linux-rdma/perftest/blob/master/README)作为单向时延报告，`qperf` 也一样。

没有产生结果的尝试，保留在 [`../data/rdma/rdma2/raw/`](../data/rdma/rdma2/raw/)：

| 尝试 | 次数 | 错误 |
|---|---|---|
| 第一个脚本中带 `--use_event` 的带宽测试 | 9 | `unrecognized option '--use_event'`：这个 perftest 版本没有该选项 |
| 带 `-e`（等待完成事件）的带宽测试 | 9 | RDMA 写报 `Events feature not available on WRITE verb`；发送报 `Duration mode doesn't work with events.` |
| NFS over RDMA，`mount -o vers=4.2,proto=rdma,port=20049` | 2 次挂载 | 退出码 32；内核日志 `rpcrdma: 'frwr' mode is not supported by device roceP30832p0s0` |

该设备不支持原子操作（`ATOMIC_NONE`），没有共享接收队列（`max_srq` 为 0），每个 QP 最多 2,048 个工作请求，当前 MTU 1,024 字节（[`../data/storage/env/mana_rdma_caps.txt`](../data/storage/env/mana_rdma_caps.txt)）；依赖其中任一项的软件不改动就跑不起来。

## 100 TiB 存储一个月的费用

Sweden Central 2026 年 12 月 20 日的零售价（[`../data/prices/`](../data/prices/)），每月按 730 小时计。

| 存 100 TiB | 每月美元 | 所有客户端合计吞吐 |
|---|---|---|
| AMLFS Premium-40 | 9,045 | 4.0 GB/s |
| AMLFS Premium-125 | 19,286 | 12.5 GB/s |
| AMLFS Premium-250 | 27,882 | 25.0 GB/s |
| AMLFS Premium-500 | 45,449 | 50.0 GB/s |
| Blob Hot LRS，仅存储 | 1,980 | 由客户端及其网络决定 |

| 随读取量变化的 Blob 费用 | 美元 |
|---|---|
| Private Link 数据处理，完整读一遍 100 TiB | 1,100 |
| Private Link 数据处理，完整读十遍 100 TiB | 11,000 |
| 读操作，以 16 MiB 请求完整读一遍 100 TiB | 2.62 |

使用专用终结点时，Private Link 对其处理的数据在每个方向按每 GB 0.01 美元收费，所以一个把 100 TiB 数据集读十遍的训练任务，付给 Private Link 的钱比存储本身还多。服务终结点没有这项费用；测试订阅里的策略只留下了专用终结点这一条路。

## 耗时与费用

| 阶段 | 分钟 |
|---|---|
| 部署开始到 VM 上第一条安装命令 | 3.9 |
| 部署开始到 Defender for Endpoint 生效 | 24.1 |
| 部署开始到 AMLFS 挂载 | 16.9 |
| VM 安装 | 1.0 |
| 内核 6.17 加 Lustre 客户端，以及重启 | 2.4 |
| C++ SDK 编译 | 1.7 |
| 经专用终结点上传 Blob | 1.3 |
| C++ SDK 下载，3 轮 | 2.0 |
| 大文件、小文件和 checkpoint，3 轮 | 40.4 |
| CPU 去向分析 | 2.5 |
| 第二台 VM 部署完成到 RDMA 测试开始 | 3.6 |
| RDMA 测试 | 10.0 |

| Sweden Central 零售价 | 美元 |
|---|---|
| Standard_D96ds_v6，每小时 | 6.354 |
| Standard_E48ds_v6，每小时 | 4.174 |
| AMLFS Premium-500，每 GiB 每小时 | 0.000608 |
| 12 TiB 的 AMLFS Premium-500，每小时 | 7.471 |
| D96ds_v6 加 AMLFS，每小时 | 13.825 |
| Private Link 数据处理，每 GB | 0.01 |

按零售价计算的测试费用：从部署到 RDMA 测试结束 4.57 小时 × 13.825 美元 = 63.17 美元；E48ds_v6 运行 0.23 小时，0.95 美元；经 Private Link 4,989 GB，49.89 美元；合计 114.01 美元。这段时间里包含存储测试与第二台 VM 之间 1.93 小时的等待；去掉它，同样的工作为 87.3 美元、2.64 小时。没有读取账单。
