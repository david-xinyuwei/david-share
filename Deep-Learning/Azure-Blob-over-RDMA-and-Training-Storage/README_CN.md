# Azure 上的训练数据：Blob over RDMA 预览期间，实测 Blob over HTTP 对比 Azure Managed Lustre，以及 VM 之间的 Guest RDMA

[![Region](https://img.shields.io/badge/region-Sweden%20Central-0078D4)](#目的)
[![VMs](https://img.shields.io/badge/VMs-D96ds__v6%20%2B%20E48ds__v6%20(Azure%20Boost)-0078D4)](#目的)
[![Storage](https://img.shields.io/badge/storage-AMLFS%20Premium--500%20%C2%B7%20Blob%20Hot%20%C2%B7%20local%20NVMe-0078D4)](#测试结果)
[![Guest RDMA](https://img.shields.io/badge/Guest%20RDMA-public%20preview-0078D4)](#结果-6guest-rdma-在-vm-之间可用降低的是时延不是带宽)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇（Xinyu Wei）· [English](README.md)

## 目的

在 Azure GPU VM 上训练模型的团队，把数据集和 checkpoint 放在 Azure Blob Storage，再在前面加一层 Azure Managed Lustre（AMLFS），因为直接走 HTTP 读 Blob，对 GPU 来说太慢或太耗 CPU。微软在 Ignite 2026 发布了 **Blob over RDMA**（预览）：Blob 数据直接进 GPU 显存、主机内存或本地 NVMe，微软给出的数字是每 GB 最多少用 95% 的 CPU。团队改数据路径之前，需要知道今天能用上什么，以及同一台 VM 上 Blob over HTTP 能做到什么程度。本测试回答六个问题：

1. Blob over RDMA 现在能用吗？哪些 VM 能用？
2. Blob over HTTP 读大训练文件，能不能和 AMLFS 一样快？
3. 读小文件呢？
4. checkpoint 该写到哪里：AMLFS、直接写 Blob，还是先写本地 NVMe 再传 Blob？
5. HTTP 路径要占多少 CPU？换客户端有没有区别？
6. Blob over RDMA 所依托的 RDMA 网络 Guest RDMA，今天在两台 VM 之间能带来什么？

答案见[测试结果](#测试结果)。Guest RDMA 和 Blob over RDMA 怎么工作、哪些 VM 支持、微软的说法与实测的对照，以及结果怎么用，见[Guest RDMA 与 Blob over RDMA](#guest-rdma-与-blob-over-rdma)。要在自己的订阅里重复本测试，按[操作步骤](#操作步骤)执行。

<img src="images/guest-rdma-tcp-vs-rdma-official.png" width="900" alt="微软 Guest RDMA 公告里的示意图，分两部分。TCP/IP：两台 VM 里，数据都从应用经 TCP/IP 和 MANA 驱动到 Azure Boost，再在另一台 VM 里经同样几层上到应用。RDMA：每台 VM 里应用使用 MANA RDMA 库，数据走经 Azure Boost 的 RDMA 数据路径，绕开灰掉的 TCP/IP 协议栈和 MANA 驱动。">

来源：微软，[Announcing Public Preview of Guest RDMA for Azure Boost](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027)，Microsoft Tech Community，2026 年 11 月 18 日；该文的示意图，未作改动，2026 年 12 月 21 日读取。看什么：走 TCP/IP 时，数据在两台 VM 里都要经过 TCP/IP 协议栈和 MANA 驱动；走 Guest RDMA 时，应用通过 MANA RDMA 库把数据直接交给 Azure Boost。结果 6 在两台 VM 之间实测了这两条路径；同一篇文章引用 Azure Blob Storage 的话，称 Guest RDMA 是 "the foundation for Blob over RDMA"（Blob over RDMA 的基础）。

<img src="images/test-topology-zh.png" width="900" alt="测试环境，Sweden Central，可用区 1。你的电脑通过 SSH 端口 33901 连接 vm-brdma，只放行 sshSourceCidr。vnet-brdma 10.81.0.0/16 内：子网 snet-vm 里是 vm-brdma，Standard_D96ds_v6，96 vCPU、384 GiB，出站网络上限 41 Gb/s，本地 NVMe 6 × 880 GiB 组 RAID 0，Ubuntu 24.04，内核 6.17.0-1022-azure，网卡开启加速网络和 Guest RDMA，读写程序为 reader.py（64 线程）、fio、BlobFuse2 2.5.6、azcopy 10.34.4、Azure C++ SDK 12.19.1 和 Lustre 客户端 2.17.0-28；Defender for Endpoint 从 09:47:24 UTC 起在其上生效。同一子网里还有 vm-brdma2，Standard_E48ds_v6，网卡开启 Guest RDMA，只用于结果 6；以及专用终结点 pe-brdma-blob，10.81.1.5。子网 snet-amlfs 里是 Azure Managed Lustre，AMLFS-Durable-Premium-500，12 TiB，预配 6 GB/s，挂载在 /mnt/amlfs，是结果 2–4 的对照基准。箭头：vm-brdma 到 AMLFS 是走 TCP 的 Lustre，结果 2–4；vm-brdma 经专用终结点和 Private Link 到存储账户是 HTTPS，结果 2–5；vm-brdma 与 vm-brdma2 之间是走同一块网卡的 RDMA 与 TCP，结果 6。存储账户为 StorageV2、Standard LRS、Hot，公网访问由策略关闭，容器 data、ckpt、sdk。Blob over RDMA 标为未测：预览，需申请资格，尚无公开客户端，结果 1。">

图中内容：一台 Standard_D96ds_v6 从 Azure Managed Lustre 和经专用终结点访问的 Blob Storage 读同一份测试数据，本机的本地 NVMe 用于 azcopy 拷贝和 checkpoint；同一子网的第二台 VM 是 Guest RDMA 测试的另一端。两台 VM 都是 Ubuntu 24.04、内核 6.17.0-1022-azure，即微软为 Guest RDMA 推荐的内核。Blob over RDMA 在图上没有作为被测路径出现：它无法启用（结果 1）。本图为原创说明图。

开始之前要知道三件事：Guest RDMA 是公开预览，Blob over RDMA 是需申请资格的预览，两者都没有 SLA；测试订阅里有一条策略关闭了存储账户的公网访问，所以存储账户只能经专用终结点访问，而 Private Link 对经过它的每 GB 数据计费；Defender for Cloud 自动给 VM 装上了 Defender for Endpoint（MDE.Linux 扩展），在部署开始 24.1 分钟后生效，此后 Blob 路径的速度降到约一半（结果 2）。

## 测试结果

六个结果，按工作顺序排列：

1. [Blob over RDMA 无法测试](#结果-1blob-over-rdma-无法测试)：使用资格要通过预览表单申请，我们已于 2026 年 12 月 21 日提交，截至当天尚未获批；Azure C++ SDK 和 NVIDIA NIXL 的 Azure Blob 插件都没有 RDMA 路径，Blob over RDMA 所依托的 Guest RDMA 列出的支持机型全是 CPU VM。
2. [大文件：Defender for Endpoint 生效前 Blob 与 AMLFS 持平，生效后约一半](#结果-2大文件defender-for-endpoint-生效前-blob-与-amlfs-持平生效后约一半)：BlobFuse2 读 256 × 1 GiB 达到 6.49 GB/s，AMLFS 为 5.68 GB/s；Defender for Endpoint 生效后 BlobFuse2 降到 3.19 GB/s，AMLFS 不变。
3. [小文件：BlobFuse2 只有 AMLFS 的 7.5%](#结果-3小文件blobfuse2-只有-amlfs-的-75)：50,000 个 1 MiB 文件，每秒 395 个对 5,294 个；用 azcopy 把它们拷到本地 NVMe，Defender for Endpoint 生效前每秒 5,480 个，生效后 2,639 个。
4. [Checkpoint：先写本地 NVMe，再传 Blob](#结果-4checkpoint-先写本地-nvme再传-blob)：160 GiB 写本地 NVMe 用 29.1 秒，写 AMLFS 35.9 秒，直接写 Blob 50.3 秒；随后从 NVMe 上传到 Blob 用 36.7 秒。恢复时从 AMLFS 读 31.0 秒，直接从 Blob 读 55.6 秒；把 checkpoint 从 Blob 拷到本地 NVMe 要 57.0 秒。
5. [CPU：HTTP 路径占多少核由客户端决定](#结果-5cpuhttp-路径占多少核由客户端决定)：Defender for Endpoint 生效后，BlobFuse2 读 3.03 GB/s 占用 96 核中的 83.2 核，Azure C++ SDK 读 3.85 GB/s 占 12.7 核；AMLFS 读 5.59 GB/s 只要 7.1 核。
6. [Guest RDMA 在 VM 之间可用，降低的是时延不是带宽](#结果-6guest-rdma-在-vm-之间可用降低的是时延不是带宽)：RDMA 写 36.83 Gb/s，TCP 38.33 Gb/s，都在发送端 VM 41 Gb/s 的上限之下；8 字节消息单向时延 RDMA 35.42 µs，TCP 58.6 µs。NFS over RDMA 挂载失败。

数据来源：结果 1 来自微软的公开页面，2026 年 12 月 20、21 日读取，清单见 [`data/public_statements.json`](data/public_statements.json)，以及我们 2026 年 12 月 21 日提交的预览申请表单。结果 2–5 来自 2026 年 12 月 20 日 Sweden Central 的一台 Standard_D96ds_v6，配 12 TiB 的 AMLFS Premium-500 和一个经专用终结点访问的 Blob 账户；每项测试跑 3 轮，只有 BlobFuse2 文件缓存测试和 CPU 去向分析各跑了 1 轮。结果 6 来自这台 VM 和同一天同一子网里的第二台 VM（Standard_E48ds_v6），每项测试 3 轮。每个数字都是所在组各轮的中位数。完整表格、每轮数值和费用算法见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；每个数字怎么测的、脚本以及运行之后做过的改动见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

<img src="images/results-storage-zh.png" width="900" alt="四个子图，每组取各轮中位数。大文件，256 × 1 GiB，读取 GB/s：AMLFS Premium-500 在 Defender for Endpoint 生效前 5.68、生效后 5.68；BlobFuse2 块缓存生效前 6.49、生效后 3.19；azcopy 下载到本地 NVMe 生效前 5.87、生效后 3.09；虚线为 AMLFS 预配吞吐 6 GB/s。小文件，50,000 × 1 MiB，随机顺序，每秒文件数：AMLFS 5,294 和 5,297；BlobFuse2 块缓存 395 和 389；BlobFuse2 文件缓存生效后 238，1 轮；azcopy 下载到本地 NVMe 5,480 和 2,639。Checkpoint，8 × 20 GiB = 160 GiB，秒，保存与恢复：AMLFS 35.9 和 31.0；BlobFuse2 50.3 和 55.6；本地 NVMe 29.1 和 14.3；azcopy 从本地 NVMe 上传 Blob 36.7，从 Blob 下载到本地 NVMe 57.0。读取时的 CPU，Defender for Endpoint 已生效，96 核中忙碌的核数：AMLFS 7.1 核，5.59 GB/s；Azure C++ SDK 12.7 核，3.85 GB/s；azcopy 下载到本地 NVMe 79.3 核，2.57 GB/s；BlobFuse2 块缓存 83.2 核，3.03 GB/s。">

图中内容：蓝色柱是 Defender for Endpoint 在 09:47:24 UTC 生效之前的轮次，橙色柱是之后的轮次；AMLFS 前后一样，Blob 路径降到一半左右，只有小文件的 BlobFuse2 前后都慢。右下子图说明了原因：Defender for Endpoint 生效后，FUSE 和 azcopy 路径让 96 核中的 79 到 83 核处于忙碌。

### 结果 1：Blob over RDMA 无法测试

2026 年 12 月 9 日的 Azure Storage 博客把 Blob over RDMA 描述为预览功能，原文是 "provides a direct path from storage to GPU memory, host memory, or attached NVMe"（提供从存储到 GPU 显存、主机内存或挂载的 NVMe 的直达路径），并称 "in internal testing, it used upto 95% less CPU per gigabyte transferred and delivered up to six times faster transfer"（内部测试中，每传输 1 GB 最多少用 95% 的 CPU，传输速度最高快六倍）。2026 年 12 月 20、21 日，没有任何办法试用它：

| 需要什么 | 查到的情况 | 出处 |
|---|---|---|
| 使用资格 | 一个预览报名表单，Guest RDMA 公告把它作为 Blob over RDMA 的入口。我们于 2026 年 12 月 21 日提交了申请，确认页写的是 "Preview availability is currently limited, so we may not be able to offer a spot right away"（预览名额有限，可能无法马上提供名额）；截至 2026 年 12 月 21 日尚未获得资格 | [Tech Community，2026 年 11 月 18 日](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027)，[aka.ms/bloboverrdmapreview](https://aka.ms/bloboverrdmapreview)；表单确认页，2026 年 12 月 21 日 |
| 文档 | Microsoft Learn 没有相关文章：在 Learn 搜索 "Blob over RDMA" 返回 0 条结果 | [`data/public_statements.json`](data/public_statements.json) 的 `checks` |
| 能用 RDMA 访问 Blob 的客户端 | 没有找到：Azure C++ SDK 代码库里没有 RDMA 或 GPUDirect 代码，NVIDIA NIXL 的 Azure Blob 插件通过 HTTP 调用 Azure C++ SDK | GitHub 代码搜索；NIXL `src/plugins/azure_blob`，提交 `38a01095` |
| 具备其所依托 RDMA 网络的 VM | Guest RDMA 公告引用 Azure Blob Storage 的话，称 Guest RDMA 是 "the foundation for Blob over RDMA"（Blob over RDMA 的基础），它的支持清单列了 27 个 CPU VM 系列，没有任何 GPU VM 系列 | [Tech Community](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027)，[Learn](https://learn.microsoft.com/en-us/azure/virtual-network/guest-rdma) |

这意味着：95% 和六倍是微软的内部测试结果，本测试无法验证。测试的其余部分测的是同一台 VM 今天走 HTTP 能得到什么（结果 2–5），以及两台 VM 之间走 Guest RDMA 能得到什么（结果 6）。结果 5 给出了 HTTP 路径的 CPU 基线，将来衡量“少用 95% CPU”要以它为参照。

### 结果 2：大文件，Defender for Endpoint 生效前 Blob 与 AMLFS 持平，生效后约一半

读取程序 `vm/reader.py` 用 64 个线程读完全部 256 个 1 GiB 文件，从 AMLFS 和经 BlobFuse2 读取的方式完全相同；azcopy 一行是把同样的文件拷到本地 NVMe。每轮开始前清空页缓存，保证每个字节都经网络读取。

| 读 256 × 1 GiB | Defender for Endpoint 生效前：GB/s | 占 AMLFS 的比例 | 生效后：GB/s | 占 AMLFS 的比例 | 生效后 CPU：每 GiB 核秒 |
|---|---|---|---|---|---|
| AMLFS Premium-500，12 TiB（预配 6 GB/s） | 5.68 | 基准 | 5.68 | 基准 | 1.34 |
| BlobFuse2 块缓存 | 6.49 | 114.2% | 3.19 | 56.1% | 28.0 |
| azcopy 下载到本地 NVMe | 5.87 | 103.3% | 3.09 | 54.4% | 28.1 |

生效前：3 轮中的第 1 轮。生效后：第 2、3 轮的中位数。GB/s 指每秒 10⁹ 字节。

要点：

- **瓶颈不在 Blob over HTTP。** Defender for Endpoint 生效前，BlobFuse2 的读取速度超过了 AMLFS 的预配吞吐 6 GB/s，也超过了 VM 41 Gb/s 的网络上限，因为这个上限[只限制出站流量](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-machine-network-throughput)。
- **速度下降发生在一个确定的时间点。** Defender for Cloud 在 09:46:52 UTC 开始给 VM 安装 Defender for Endpoint，09:47:24 起生效，正好在第 1 轮和第 2 轮之间；其状态显示实时防护关闭、`supplementary_events_subsystem="ebpf"`（[`data/storage/env/defender_mde_check.txt`](data/storage/env/defender_mde_check.txt)）。从第 2 轮起，两条 Blob 路径每 GiB 的 CPU 都增加到约三倍，速度降到约一半；AMLFS 速度和 CPU 都不变。测试没有再把 Defender for Endpoint 关掉复测，所以两者的关联来自时间点和 CPU 数据，不是对照实验。

### 结果 3：小文件，BlobFuse2 只有 AMLFS 的 7.5%

同一个读取程序读 50,000 个 1 MiB 文件，顺序随机且每轮不同，模拟会打乱顺序的数据加载器。

| 50,000 × 1 MiB，随机顺序 | Defender for Endpoint 生效前：每秒文件数 | 占 AMLFS 的比例 | 生效后：每秒文件数 | 占 AMLFS 的比例 |
|---|---|---|---|---|
| AMLFS Premium-500 | 5,294 | 基准 | 5,297 | 基准 |
| BlobFuse2 块缓存 | 395 | 7.5% | 389 | 7.3% |
| BlobFuse2 文件缓存（缓存在本地 NVMe） | 未测 | | 238（1 轮） | 4.5% |
| azcopy 下载到本地 NVMe | 5,480 | 103.5% | 2,639 | 49.8% |

要点：

- **不管有没有 Defender for Endpoint，BlobFuse2 读小文件都慢。** 每个文件都是一次经过 FUSE 层的单独 HTTP 请求；64 个线程每秒读 395 个文件。文件缓存模式先把每个文件下载到本地 NVMe，更慢，所以只跑了 1 轮。
- **azcopy 读小文件快，是因为它把文件一次性并发批量拷贝。** Defender for Endpoint 生效前它达到 AMLFS 的水平，生效后约为一半。这是训练任务开始前拷到本地盘，不是训练过程中边读边用。

### 结果 4：Checkpoint 先写本地 NVMe，再传 Blob

这里一个 checkpoint 是 8 个 20 GiB 文件，共 160 GiB，由 `fio` 以 8 个任务、16 MiB 块写入和读取；保存以 `fsync` 结束。除第一次 AMLFS 保存外，所有 checkpoint 轮次都在 Defender for Endpoint 生效后运行。

| 160 GiB checkpoint | 保存：秒 | 恢复：秒 |
|---|---|---|
| AMLFS Premium-500 | 35.9 | 31.0 |
| BlobFuse2，直接写 Blob | 50.3 | 55.6 |
| 本地 NVMe | 29.1 | 14.3 |
| azcopy：保存后从本地 NVMe 上传 Blob，恢复前从 Blob 下载到本地 NVMe | 36.7 | 57.0 |

要点：

- **checkpoint 先写本地 NVMe，GPU 等待时间最短。** 29.1 秒后训练即可继续，比写 AMLFS 早 6.8 秒；上传 Blob 的 36.7 秒在后台进行。
- **从 Blob 重启是慢的一环。** 直接从 Blob 读回 checkpoint 用 55.6 秒，拷到本地 NVMe 用 57.0 秒，AMLFS 用 31.0 秒；把最近一个 checkpoint 留在本地 NVMe 上，同一台 VM 重启只要 14.3 秒。VM 释放（deallocate）后本地 NVMe 的数据会丢失，所以 Blob 上的那一份才是持久副本。

### 结果 5：CPU，HTTP 路径占多少核由客户端决定

`vm/diag.sh` 在 Defender for Endpoint 已生效的情况下，让每个客户端再读一次同类数据，同时用 `mpstat` 每秒记录：

| Defender for Endpoint 已生效时读取 | GB/s | 96 核中忙碌的核数 | 内核态（sys）占全部 CPU 时间的比例 | softirq 占比 |
|---|---|---|---|---|
| AMLFS，64 × 1 GiB | 5.59 | 7.1 | 6.7% | 0.6% |
| Azure C++ SDK，2 × 20 GiB | 3.85 | 12.7 | 4.9% | 6.3% |
| azcopy 下载到本地 NVMe，2 × 20 GiB | 2.57 | 79.3 | 56.1% | 23.7% |
| BlobFuse2 块缓存，64 × 1 GiB | 3.03 | 83.2 | 65.1% | 19.5% |

更早，在 Defender for Endpoint 生效前，C++ SDK 测试程序 `blobbench` 下载了 1 MiB 到 4 GiB 的对象：

| Azure C++ SDK 下载，Defender for Endpoint 生效前 | GB/s | 进程 CPU：每 GiB 核秒 | 整台 VM：每 GiB 核秒 |
|---|---|---|---|
| 8,192 × 1 MiB | 1.92 | 1.08 | 1.24 |
| 1,638 × 5 MiB | 4.00 | 1.15 | 1.60 |
| 64 × 256 MiB | 3.91 | 1.16 | 1.73 |
| 32 × 512 MiB | 4.50 | 1.20 | 1.77 |
| 16 × 1 GiB | 4.77 | 1.24 | 1.82 |
| 4 × 4 GiB | 4.51 | 1.32 | 1.92 |

要点：

- **BlobFuse2 和 azcopy 的 CPU 主要耗在内核态。** 内核态分别占全部 CPU 时间的 65.1% 和 56.1%，而 C++ SDK 速率更高，内核态只占 4.9%。开销来自这两个客户端在 Defender for Endpoint 监视下经内核搬运数据的方式，不在 HTTP 本身。
- **Blob over RDMA 将来要替换的会是 C++ SDK 这类客户端。** Defender for Endpoint 生效前，它在各种对象大小下每 GiB 用 1.24 到 1.92 核秒；BlobFuse2 生效前用 8.55，生效后用 28.0（结果 2，[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#大文件)）。微软给出的 Blob over RDMA“少用 95%”要等两者在同一台 VM 上都能跑时才能比较。

### 结果 6：Guest RDMA 在 VM 之间可用，降低的是时延不是带宽

`data/rdma/rdma2/` 下的三个脚本（本仓库合并为 `rdma/rdma_bench.sh`）在发送端 vm-brdma 上运行，接收端是同一子网的 vm-brdma2。两块网卡都开启了 Guest RDMA（`enableGuestRdma`，网卡 API 版本 2026-07-01）；RDMA 设备是 `roceP30832p0s0`，即走前端网卡的 RoCE v2。RDMA 测试走的是[目的](#目的)下微软示意图右侧的路径，TCP 测试走左侧的路径。

<img src="images/results-rdma-zh.png" width="900" alt="两个子图，3 轮中位数。带宽，Gb/s：TCP 1 条流 38.33，TCP 8 条流 40.24，RDMA 写 1 个 QP 36.83，8 个 QP 37.53，RDMA 发送 1 个 QP 36.90，NFS over TCP（nconnect=16）39.66；NFS over RDMA 挂载失败；虚线为发送端出站上限 41 Gb/s。单向时延，µs：8 字节 RDMA 35.42、TCP 58.6；4 KiB RDMA 46.15、TCP 60.7。">

| vm-brdma 到 vm-brdma2，每轮 10 秒（NFS 20 秒） | Gb/s | 占发送端 41 Gb/s 上限的比例 | 发送端忙碌核数 | 接收端忙碌核数 |
|---|---|---|---|---|
| TCP，1 条流（`iperf3`） | 38.33 | 93.5% | 0.46 | 1.13 |
| TCP，8 条流 | 40.24 | 98.1% | 0.43 | 1.89 |
| RDMA 写，1 个 QP（`ib_write_bw`，1 MiB 消息） | 36.83 | 89.8% | 0.89 | 0.90 |
| RDMA 写，8 个 QP | 37.53 | 91.5% | 0.88 | 0.88 |
| RDMA 发送，1 个 QP（`ib_send_bw`） | 36.90 | 90.0% | 0.98 | 0.99 |
| NFS over TCP，`nconnect=16`，由 vm-brdma2 读取（`fio`） | 39.66 | 96.7% | 1.16 | 4.60 |
| NFS over RDMA | 挂载失败 | | | |

| 单向时延，每轮平均值（RDMA 20,000 条消息，TCP 10 秒） | RDMA（`ib_write_lat`）：µs | TCP（`qperf tcp_lat`）：µs | RDMA 低多少 |
|---|---|---|---|
| 8 字节 | 35.42 | 58.6 | 39.6% |
| 4 KiB | 46.15 | 60.7 | 24.0% |

要点：

- **所有协议都在 VM 的网络上限之下。** 所有测试都在发送端 D96ds_v6 41 Gb/s 的出站上限之下；RDMA 搬的数据并不比 TCP 多，8 个 QP 为 37.53 Gb/s，8 条 TCP 流为 40.24 Gb/s。
- **RDMA 的好处在时延。** 8 字节消息的单向时延少了 23.2 µs；其 99 分位为 37.41 µs。两个工具报告的都是往返时间的一半。
- **这里的 CPU 数字不能算作 RDMA 省下的 CPU。** `ib_write_bw` 轮询完成队列，不管速率多少，两端各占约一个核；perftest 对 RDMA 写不提供事件模式，对固定时长的发送也拒绝事件模式（见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md#guest-rdma-测试)）。同样速率下，TCP 在接收端用了 1.13 个核。
- **这块网卡上 NFS over RDMA 目前不能用。** 客户端 `mount -o proto=rdma` 两次都失败，内核日志是 `rpcrdma: 'frwr' mode is not supported by device roceP30832p0s0`。而 Guest RDMA 公告把 NFS 列为支持的内核态用法。

### 耗时与费用

| 阶段 | 实测 |
|---|---|
| 模板部署开始到 VM 上第一条安装命令 | 3.9 分钟 |
| 部署开始到 AMLFS 可挂载 | 16.9 分钟 |
| VM 安装；内核 6.17 加 Lustre 客户端并重启；C++ SDK 编译 | 1.0、2.4、1.7 分钟 |
| 测试数据经专用终结点上传 Blob（256 GiB 加 50,000 个文件） | 1.3 分钟 |
| C++ SDK 下载，3 轮 | 2.0 分钟 |
| 大文件、小文件、checkpoint，3 轮 | 40.4 分钟 |
| CPU 去向分析 | 2.5 分钟 |
| 第二台 VM 就绪到 RDMA 测试开始 | 3.6 分钟 |
| RDMA 测试，含两次失败的尝试 | 10.0 分钟 |

按 Sweden Central 零售价，从部署开始到 RDMA 测试结束共 4.57 小时，花费 114.01 美元：D96ds_v6 加 AMLFS 每小时合计 13.83 美元，计 63.17 美元；E48ds_v6 运行 0.23 小时，计 0.95 美元；经 Private Link 的 4,989 GB 按每 GB 0.01 美元，计 49.89 美元。这 4.57 小时里包含最后一项存储测试与第二台 VM 之间 1.93 小时的等待；去掉它，即按下面的操作步骤连续执行，同样的工作为 87.3 美元、2.64 小时。测试后资源为复核保留，第二天删除，这段时间没有计入。未核对实际账单。价格和算法见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#耗时与费用)。

## Guest RDMA 与 Blob over RDMA

Guest RDMA "extends Remote Direct Memory Access (RDMA) directly into guest VMs over the front-end Network Interface Card (NIC)"（经前端网卡把 RDMA 直接延伸到来宾 VM）：应用使用 RDMA verbs，由 Azure Boost 网卡卸载传输处理，"bypassing the guest networking stack for RDMA data paths"（RDMA 数据路径绕开来宾系统的网络协议栈）。它是公开预览，"available in all regions"（所有区域可用），用在标准的通用 VM 上，"without requiring specialized HPC VM families"（不需要专门的 HPC VM 系列）。以上出自 2026 年 11 月 18 日的[公告](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027)，[目的](#目的)下的示意图画出了两条数据路径。Blob over RDMA 是建在它之上的 Azure Blob Storage 功能：同一篇文章引用 Azure Blob Storage 的话，"Guest RDMA unlocks a high-speed data path directly within Azure VMs, providing the foundation for Blob over RDMA"（Guest RDMA 在 Azure VM 内打开一条高速数据路径，是 Blob over RDMA 的基础），并给出预览申请表 [aka.ms/bloboverrdmapreview](https://aka.ms/bloboverrdmapreview)。

### 支持的 VM 系列和设置

公开预览期间，公告列出的是采用第 5 代 Intel Xeon Platinum 8573C（Emerald Rapids）和第 5 代 AMD EPYC 9005 处理器的 Azure Boost VM，分属下表这些类别，其中没有 GPU VM 系列；本测试用的是 Standard_D96ds_v6（Ddsv6）和 Standard_E48ds_v6（Edsv6）：

| CPU | VM 类别 | 支持 Guest RDMA 的 VM 系列 |
|---|---|---|
| Intel | 通用 | Dlsv6, Dldsv6, Dsv6, Ddsv6 |
| Intel | 内存优化 | Esv6, Edsv6 |
| Intel | 存储优化 | Lsv4 |
| Intel | 网络优化 | Dnlsv6, Dnldsv6, Dnsv6, Dndsv6, Ensv6, Endsv6 |
| Intel | 远程存储优化 | Ebsv6, Ebdsv6 |
| Intel | 计算优化 | FXmsv2, FXmdsv2 |
| AMD | 通用 | Dalsv7, Daldsv7, Dasv7, Dadsv7 |
| AMD | 内存优化 | Easv7, Eadsv7 |
| AMD | 计算优化 | Falsv7, Faldsv7 |
| AMD | 存储优化 | Lasv5, Laosv5 |

同一篇文章给出的要求：Ubuntu 24.04 LTS；`rdma-core` 50.0-2ubuntu0.2 及以上；内核 6.8.0-1044-azure 及以上，推荐 6.17；网卡用 API 版本 2026-07-01，`enableGuestRdma` 设为 `true`，并开启加速网络。两台测试 VM 的内核都是 6.17.0-1022-azure；[`infra/main.json`](infra/main.json) 和 [`infra/vm2.json`](infra/vm2.json) 设置了这两个网卡属性。

### Blob over RDMA

<img src="images/azure-storage-demands-official.webp" width="900" alt="微软的信息图 Storage demands from evolving workloads（不断演进的工作负载对存储的要求），按应用类别列出规模和性能要求，共三栏：云基础设施、数据平台、AI 与智能体。每栏有一张小流程图、四个需求数字和示例工作负载。AI 与智能体：训练和微调的读写吞吐每秒数十 Tb，训练和推理数据集 EiB 级以上，智能体访问企业数据的 P99 时延低于 5 毫秒，运行 AI 工作流的智能体和用户数以亿计；示例工作负载为模型训练、RAG 与检索、智能体记忆与状态、推理缓存。">

来源：微软，[Azure Storage innovations built to evolve for AI, cloud-native and mission-critical applications](https://azure.microsoft.com/en-us/blog/azure-storage-innovations-built-to-evolve-for-ai-cloud-native-and-mission-critical-applications/)，Azure 博客，2026 年 12 月 9 日；该文的信息图，未作改动，2026 年 12 月 21 日读取。看什么：AI 与智能体一栏，微软把训练和微调的读写吞吐写成每秒数十 Tb。文章在第一项重点“feeding GPUs at scale”（大规模喂饱 GPU）下介绍 Blob over RDMA："To move data to GPUs with less overhead, Blob over RDMA Preview, provides a direct path from storage to GPU memory, host memory, or attached NVMe."（为了以更低开销把数据送进 GPU，预览中的 Blob over RDMA 提供一条从存储直达 GPU 显存、主机内存或本地 NVMe 的路径。）结果 2–5 是今天同一台 VM 上 HTTP 路径能做到的程度。

### 微软的说法与本测试的实测

| 微软的说法 | 出处 | 本测试实测 | 在本测试中是否成立 |
|---|---|---|---|
| Blob over RDMA "used upto 95% less CPU per gigabyte transferred and delivered up to six times faster transfer"（每 GB 最多少用 95% CPU，传输最高快六倍） | [Azure 博客，2026 年 12 月 9 日](https://azure.microsoft.com/en-us/blog/azure-storage-innovations-built-to-evolve-for-ai-cloud-native-and-mission-critical-applications/) | 无法测试：没有资格，没有公开客户端（结果 1）。同一台 VM 上的 HTTP 基线：C++ SDK 读 1 MiB 对象每 GiB 1.24 核秒，Defender for Endpoint 生效后 BlobFuse2 每 GiB 28.0 核秒（结果 2、5） | 未测 |
| Guest RDMA "available in all regions"（所有区域可用） | [Tech Community，2026 年 11 月 18 日](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027) | 在 Sweden Central 的 Standard_D96ds_v6 和 Standard_E48ds_v6 上可用；没有试其他区域 | 在所试的一个区域成立 |
| "up to 100 Gb/s single connection throughput (subject to the VM's configured network bandwidth limits)"（单连接最高 100 Gb/s，受 VM 网络带宽上限约束） | 同上 | 1 个 QP 达到 36.83 Gb/s，为发送端 41 Gb/s 上限的 89.8%（结果 6） | 一致：单连接在 VM 上限之下 |
| "Lower tail latency and faster completion times through kernel bypass"（绕过内核，尾时延更低、完成更快） | 同上 | 8 字节单向时延 35.42 µs，TCP 为 58.6 µs；RDMA 的 99 分位 37.41 µs（结果 6） | 平均时延更低；尾时延未对比，因为 `qperf` 只报告平均值 |
| "Higher throughput per CPU core"（每个 CPU 核的吞吐更高） | 同上 | 未体现：带宽被 VM 上限封顶，RDMA 测试工具又轮询占满一个核（结果 6） | 本测试未体现 |
| Azure Boost 支持 "kernel mode RDMA (e.g., NFS)"（内核态 RDMA，例如 NFS） | 同上 | NFS over RDMA 挂载失败：`rpcrdma: 'frwr' mode is not supported by device`（结果 6） | 在内核 6.17.0-1022-azure、Ubuntu 24.04 上不成立 |
| 内核 "6.8.0-1044-azure or later. Use 6.17 if available."（6.8.0-1044-azure 及以上，有 6.17 就用 6.17） | [Learn：Enable Guest RDMA](https://learn.microsoft.com/en-us/azure/virtual-network/guest-rdma) | 用 6.17.0-1022-azure，两台 VM 都有可用的 RDMA 设备 | 成立 |

### 结果怎么用

对在 Azure GPU VM 上训练的团队，建议这样做。这里的数字都来自 CPU VM，改数据路径之前请在自己的 GPU 机型上复测：

| 如果你要 | 建议 | 原因 |
|---|---|---|
| 用 Blob over RDMA 替换 AMLFS | 现在就申请预览资格，问清支持哪些 GPU 机型、用哪个客户端；两点都确定之前保留 AMLFS | 没有找到能启用它的公开途径（结果 1） |
| 读 1 GiB 以上的大数据分片 | 用 BlobFuse2 或 azcopy 走 Blob 可以替代 AMLFS；先在装有你们组织安全代理的 VM 上实测，因为 Defender for Endpoint 生效后速率减半 | Defender for Endpoint 生效前 6.49 GB/s，生效后 3.19 GB/s（结果 2、5） |
| 读大量小文件 | 打包成大分片，或在训练任务开始前用 azcopy 拷到本地 NVMe；不要经 BlobFuse2 逐个读 | BlobFuse2 只有 AMLFS 的 7.5%（结果 3） |
| 保存 checkpoint | 先写本地 NVMe，再在后台上传 Blob；最近一个 checkpoint 留在 NVMe 上，便于快速重启 | GPU 只等 29.1 秒，而不是 35.9 或 50.3 秒（结果 4） |
| 自己写数据加载器 | 用 Azure C++ SDK，不用 FUSE 挂载 | 忙碌核数 12.7 对 83.2，读得还更快，3.85 对 3.03 GB/s（结果 5） |
| 在 VM 之间搬数据，例如 KV cache 或共享文件系统 | 要低时延用 Guest RDMA；NFS 用 TCP 加 `nconnect` | RDMA 把 8 字节时延降低了 39.6%，带宽没有提高，NFS over RDMA 挂不上（结果 6） |

## 操作步骤

以下步骤在你自己的订阅里重复本测试。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码，运行离线测试 | `git clone`、`python -m unittest discover -s tests` | 2 分钟 |
| 2 | 你的电脑 | 登录并设置名称 | `az login` | 1 分钟 |
| 3 | 你的电脑 | 部署 VM、AMLFS、存储账户和网络 | `az deployment group create ... infra/main.json` | 17 分钟 |
| 4 | 你的电脑 | 为 Blob 创建专用终结点 | `az network private-endpoint create` | 2 分钟 |
| 5 | 从你的电脑操作 VM | 安装工具，切换到内核 6.17，重启 | `stage.sh`、`kernel_switch.sh` | 5 分钟 |
| 6 | VM | 生成并上传测试数据，编译 C++ SDK 测试程序，挂载 AMLFS | `post_reboot.sh`、`lustre.sh mount` | 6 分钟 |
| 7 | VM | 运行存储测试 | `bench.py`、`t2_filecache.py`、`diag.sh` | 60 分钟 |
| 8 | 你的电脑 | 收集并汇总存储测试结果 | `tools/analyze_storage.py` | 1 分钟 |
| 9 | 你的电脑和两台 VM | 部署第二台 VM，运行 RDMA 测试 | `infra/vm2.json`、`rdma/rdma_bench.sh` | 20 分钟 |
| 10 | 你的电脑 | 删除全部资源，停止计费 | `az group delete` | 10 分钟 |

前提条件：

- **角色。** 模板会创建一个角色分配（给 VM 的托管标识分配 Storage Blob Data Contributor），需要资源组上的 Owner，或 Contributor 加 Role Based Access Control Administrator。
- **配额。** 该区域 DDSv6 系列 96 个 vCPU、EDSv6 系列 48 个 vCPU，且该区域提供 Azure Managed Lustre。
- **工具。** Azure CLI、OpenSSH 客户端、`tar`，以及 Python 3.10 或更新版本（离线测试和分析脚本只用标准库）。测试环境为 Windows 上的 Azure CLI 2.91.0、PowerShell 7.7.0、Python 3.12.10。下面的命令为 PowerShell。
- **SSH 密钥对**，位于 `~/.ssh/id_ed25519`；没有的话用 `ssh-keygen -t ed25519` 生成。
- **费用。** 按 Sweden Central 零售价，D96ds_v6 加 AMLFS 每小时 13.83 美元，E48ds_v6 每小时 4.17 美元；这些步骤经 Private Link 搬运约 5 TB，每 GB 0.01 美元。第 3–9 步在测试中用了 2.64 小时，按零售价为 87.3 美元（[耗时与费用](#耗时与费用)）。

与产生上述结果的那次运行相比，有以下不同：`vm/` 下的脚本就是运行过的脚本，只是 `stage.sh`、`post_reboot.sh`、`diag.sh` 和 `t2_filecache.py` 改为把存储账户名作为参数传入；`infra/main.json` 和 `infra/vm2.json` 就是运行过的模板，把区域、地址范围、密钥、账户名和标签换成了参数；`rdma/rdma_bench.sh` 把运行过的三个 RDMA 脚本合成一个。测试中，专用终结点是在第一次上传被拒之后才加上的，文件缓存测试只跑了 1 轮；这里专用终结点在生成数据之前创建，文件缓存测试跑 3 轮。这些步骤作为一个整体没有按此顺序重新跑过。详见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md#与运行过的脚本相比的改动)。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Azure-Blob-over-RDMA-and-Training-Storage
cd Deep-Learning/Azure-Blob-over-RDMA-and-Training-Storage
python -m unittest discover -s tests
```

离线测试不需要访问 Azure。它们从原始文件重新计算每个汇总，核对证据文件的哈希和模板，最后输出：

```text
OK
```

### 2. 登录并设置名称

```powershell
az login
az account set --subscription "<subscription name or ID>"
$rg   = "<resource group name>"
$loc  = "swedencentral"
$myIp = "<public IP address of your machine>"
$key  = "$HOME/.ssh/id_ed25519"
```

### 3. 部署 VM、AMLFS、存储账户和网络

```powershell
az group create -n $rg -l $loc
az deployment group create -g $rg -n brdma --template-file infra/main.json `
  -p location=$loc sshSourceCidr="$myIp/32" adminPublicKey="$(Get-Content "$key.pub")"
$sa = az deployment group show -g $rg -n brdma --query properties.outputs.storageAccount.value -o tsv
$ip = az deployment group show -g $rg -n brdma --query properties.outputs.publicIp.value -o tsv
$sa; $ip
```

约 17 分钟后 Azure Managed Lustre 就绪，部署命令返回；最后一行打印存储账户名和 VM 的公网 IP。VM 的 SSH 监听 33901 端口，只对你的地址开放。

### 4. 为 Blob 创建专用终结点

```powershell
$z = "privatelink.blob.core.windows.net"
$said = az storage account show -g $rg -n $sa --query id -o tsv
az network private-dns zone create -g $rg -n $z
az network private-dns link vnet create -g $rg -z $z -n link-brdma -v vnet-brdma -e false
az network private-endpoint create -g $rg -n pe-brdma-blob -l $loc --vnet-name vnet-brdma --subnet snet-vm `
  --private-connection-resource-id $said --group-id blob --connection-name pec-brdma-blob
az network private-endpoint dns-zone-group create -g $rg --endpoint-name pe-brdma-blob -n default `
  --private-dns-zone $z --zone-name blob
```

此后不管账户的公网访问设置如何，VM 都经专用终结点访问 Blob。

### 5. 安装工具，切换到内核 6.17 并重启

```powershell
$ssh = @("-o", "StrictHostKeyChecking=accept-new", "-i", $key, "-p", "33901", "azureuser@$ip")
scp -o StrictHostKeyChecking=accept-new -i $key -P 33901 -r vm "azureuser@${ip}:/tmp/brdma_src"
ssh @ssh "sudo bash /tmp/brdma_src/stage.sh $sa; sudo /opt/brdma/setup_base.sh > /dev/null 2>&1; tail -n 1 /opt/brdma/logs/setup_base.log"
ssh @ssh "sudo /opt/brdma/kernel_switch.sh | tail -n 1"
ssh @ssh "sudo systemctl reboot"
```

`setup_base.sh` 安装测试工具、BlobFuse2、azcopy 和 AMLFS 客户端软件源，并把本地 NVMe 组成 RAID 0 挂在 `/mnt/nvme`；最后一行是 `=== setup_base done <time>`。`kernel_switch.sh` 安装内核 6.17.0-1022-azure 和适配该内核的预编译 Lustre 客户端，最后一行是 `READY_TO_REBOOT <time>`。约一分钟后检查内核：

```powershell
ssh @ssh "uname -r"
```

```text
6.17.0-1022-azure
```

### 6. 生成测试数据，编译 C++ SDK 测试程序，挂载 AMLFS

```powershell
ssh @ssh "sudo /opt/brdma/post_reboot.sh $sa | tail -n 1"
```

`post_reboot.sh` 启动两个后台任务：编译 C++ SDK，以及 `gen_data.sh`，后者在本地 NVMe 上写 256 个 1 GiB 文件和 50,000 个 1 MiB 文件并上传 Blob。重复执行下一条命令，直到两行都出现，约 3 分钟：

```powershell
ssh @ssh "ls /opt/brdma/build_sdk.DONE; grep '=== gen done' /opt/brdma/logs/gen_data.log"
```

然后挂载 AMLFS，并把同一份数据拷进去：

```powershell
$mgs = az resource show -g $rg -n amlfs-brdma --resource-type Microsoft.StorageCache/amlFilesystems `
  --query properties.clientInfo.mgsAddress -o tsv
ssh @ssh "sudo /opt/brdma/lustre.sh mount $mgs | tail -n 1; sudo /opt/brdma/gen_data.sh amlfs | tail -n 2"
```

最后两行是 `amlfs big: 256  small: 50000` 和 `=== amlfs copy done <time>`。

### 7. 运行存储测试

```powershell
ssh @ssh "sudo /opt/brdma/launch.sh bench_t5 python3 /opt/brdma/bench.py --account $sa --tests t5 --runs 3"
```

第一项测试用 C++ SDK 上传 1 MiB 到 4 GiB 的对象，再下载 3 轮。重复执行下一条命令，直到打印 `BENCH_DONE <time>`，约 3 分钟：

```powershell
ssh @ssh "sudo tail -n 1 /opt/brdma/logs/bench_t5.nohup"
```

然后是大文件、小文件和 checkpoint 测试，分别对 AMLFS、BlobFuse2、azcopy 和本地 NVMe 各跑 3 轮；重复执行第二条命令，直到打印 `BENCH_DONE <time>`，约 41 分钟：

```powershell
ssh @ssh "sudo /opt/brdma/launch.sh bench_main python3 /opt/brdma/bench.py --account $sa --tests t1,t2,t3 --runs 3"
ssh @ssh "sudo tail -n 1 /opt/brdma/logs/bench_main.nohup"
```

最后是 BlobFuse2 文件缓存测试和 CPU 去向分析；重复执行第二条命令，直到打印 `=== diag done <time>`，约 14 分钟：

```powershell
ssh @ssh "sudo /opt/brdma/launch.sh extra bash -c 'python3 /opt/brdma/t2_filecache.py $sa; /opt/brdma/diag.sh $sa'"
ssh @ssh "sudo tail -n 1 /opt/brdma/logs/diag.log"
```

### 8. 收集并汇总存储测试结果

```powershell
ssh @ssh "sudo mkdir -p /opt/brdma/results/env; systemctl show mdatp -p ActiveEnterTimestamp | sudo tee /opt/brdma/results/env/defender_mde_check.txt; sudo tar -C /opt/brdma -czf /tmp/results.tgz results logs env"
New-Item -ItemType Directory -Force "runs/$rg" | Out-Null
scp -i $key -P 33901 "azureuser@${ip}:/tmp/results.tgz" "runs/$rg/"
tar -xzf "runs/$rg/results.tgz" -C "runs/$rg"
python tools/analyze_storage.py "runs/$rg/results" --out "runs/$rg/storage_summary.json"
```

第一条命令打印 Defender for Endpoint 在你的 VM 上何时生效；如果没有安装，打印 `ActiveEnterTimestamp=`，分析脚本会把所有轮次都算作“生效前”。最后一条命令输出以 `ANALYZE_STORAGE=PASS records=<n> groups=<n> failed=0` 开头的一行，`runs/<resource group>/storage_summary.json` 的结构与 [`data/storage/summary.json`](data/storage/summary.json) 相同。

### 9. 部署第二台 VM，运行 RDMA 测试

```powershell
$pub1 = ssh @ssh "test -f ~/.ssh/id_ed25519 || ssh-keygen -q -t ed25519 -N '' -f ~/.ssh/id_ed25519; cat ~/.ssh/id_ed25519.pub"
az deployment group create -g $rg -n brdma-vm2 --template-file infra/vm2.json `
  -p location=$loc adminPublicKey="$(Get-Content "$key.pub")" senderPublicKey="$pub1"
$ip2 = az deployment group show -g $rg -n brdma-vm2 --query properties.outputs.privateIp.value -o tsv
$jump = @("-o", "StrictHostKeyChecking=accept-new", "-i", $key, "-J", "azureuser@${ip}:33901")
scp @jump rdma/vm2_setup.sh "azureuser@${ip2}:vm2_setup.sh"
ssh @jump "azureuser@$ip2" "sudo bash ~/vm2_setup.sh | tail -n 1; sudo systemctl reboot"
```

第二台 VM 装上同样的内核和测试工具后重启进入该内核；重启前最后一行是 `=== READY <time>`。约一分钟后在第一台 VM 上启动 RDMA 测试；重复执行最后一条命令，直到打印 `=== done <time>`，约 10 分钟：

```powershell
scp -i $key -P 33901 rdma/rdma_bench.sh "azureuser@${ip}:rdma_bench.sh"
ssh @ssh "ssh -o StrictHostKeyChecking=accept-new $ip2 uname -r; setsid nohup bash ~/rdma_bench.sh $ip2 > ~/rdma_bench.nohup 2>&1 < /dev/null & sleep 2; echo started"
ssh @ssh "tail -n 1 ~/rdma2/bench.log"
```

收集并汇总：

```powershell
ssh @ssh "tar -czf rdma2.tgz rdma2"
scp -i $key -P 33901 "azureuser@${ip}:rdma2.tgz" "runs/$rg/"
tar -xzf "runs/$rg/rdma2.tgz" -C "runs/$rg"
python tools/analyze_rdma.py "runs/$rg/rdma2" --out "runs/$rg/rdma_summary.json"
```

最后一行以 `ANALYZE_RDMA=PASS tests=<n> failed_dirs=0` 开头。

### 10. 删除全部资源

```powershell
az group delete -n $rg --yes
az group exists -n $rg
```

```text
false
```

资源组删除后，VM、AMLFS、专用终结点和存储账户都停止计费。

### 如果某一步停下

| 看到 | 处理 |
|---|---|
| `ssh: connect to host <ip> port 33901` 超时或被拒绝 | 等一分钟：VM 启动后由 cloud-init 把 SSH 改到 33901 端口。并确认 `$myIp` 是你的电脑在互联网上的地址 |
| `azcopy` 或 BlobFuse2 报 `AuthorizationPermissionMismatch` | VM 的角色分配需要几分钟才生效；等 5 分钟后重跑该步 |
| `azcopy` 报 `AuthorizationFailure` 或 `This request is not authorized` | VM 没有经专用终结点访问 Blob：执行第 4 步，再在 VM 上确认 `getent hosts $sa.blob.core.windows.net` 返回 10.81.1.x 地址 |
| `NO_CLIENT_FOR_KERNEL` 或 `FAIL lustre client install` | VM 没有启动到内核 6.17.0-1022-azure，或缺少对应的 AMLFS 客户端包：重跑第 5 步并检查 `uname -r` |
| 存在 `/opt/brdma/build_sdk.FAILED` | 查看 `/opt/brdma/logs/build_sdk.log`；编译要从 GitHub 下载 vcpkg 和 SDK |
| `ib_write_bw` 报 `Failed to modify QP ... to RTR` | 用 `-R`（rdma_cm）建立连接，`rdma/rdma_bench.sh` 就是这样做的 |
| `~/rdma2/bench.log` 中出现 `mount_rdma_rc=32` | 这块网卡上 NFS over RDMA 挂不上（结果 6）；脚本跳过这几轮，继续测 NFS over TCP |
