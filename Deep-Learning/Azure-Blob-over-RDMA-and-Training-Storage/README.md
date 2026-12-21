# Training Data on Azure: Blob over HTTP Against Azure Managed Lustre, and Guest RDMA Between VMs, Measured While Blob over RDMA Is in Preview

[![Region](https://img.shields.io/badge/region-Sweden%20Central-0078D4)](#purpose)
[![VMs](https://img.shields.io/badge/VMs-D96ds__v6%20%2B%20E48ds__v6%20(Azure%20Boost)-0078D4)](#purpose)
[![Storage](https://img.shields.io/badge/storage-AMLFS%20Premium--500%20%C2%B7%20Blob%20Hot%20%C2%B7%20local%20NVMe-0078D4)](#results)
[![Guest RDMA](https://img.shields.io/badge/Guest%20RDMA-public%20preview-0078D4)](#result-6-guest-rdma-works-between-vms-it-lowers-latency-not-bandwidth)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

A team that trains models on Azure GPU VMs keeps datasets and checkpoints in Azure Blob Storage and puts Azure Managed Lustre (AMLFS) in front of it because Blob over HTTP is too slow or too CPU-hungry for the GPUs. Microsoft announced **Blob over RDMA** (preview) at Ignite 2026: Blob data moves straight into GPU memory, host memory or local NVMe, and Microsoft reports up to 95% less CPU per gigabyte. Before the team changes its data path, it needs to know what can be used today and how far Blob over HTTP gets on the same VM. This test answers six questions:

1. Can Blob over RDMA be used now, and on which VMs?
2. Does Blob over HTTP feed big training files as fast as AMLFS?
3. Does it feed small files as fast?
4. Where should a checkpoint go: AMLFS, Blob directly, or local NVMe and then Blob?
5. How much CPU does the HTTP path take, and does the client make a difference?
6. What does Guest RDMA, the RDMA network that Blob over RDMA builds on, give between two VMs today?

The answers are under [Results](#results). How Guest RDMA and Blob over RDMA work, which VMs support them, Microsoft's statements set against the measurements, and what to do with the results are under [Guest RDMA and Blob over RDMA](#guest-rdma-and-blob-over-rdma). To repeat the test in your own subscription, follow the [Steps](#steps).

<img src="images/guest-rdma-tcp-vs-rdma-official.png" width="900" alt="Microsoft's diagram from the Guest RDMA announcement, two panels. TCP/IP: in each of two VMs the data goes from the application through TCP/IP and the MANA driver to Azure Boost, and up the same layers in the other VM. RDMA: in each VM the application uses the MANA RDMA library, and the data takes the RDMA data path through Azure Boost, around the TCP/IP stack and the MANA driver, which are greyed out.">

Source: Microsoft, [Announcing Public Preview of Guest RDMA for Azure Boost](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027), Microsoft Tech Community, 18 November 2026; the post's diagram, unchanged, read on 21 December 2026. What to look at: over TCP/IP the data passes the TCP/IP stack and the MANA driver in both VMs; with Guest RDMA the application's MANA RDMA library hands it to Azure Boost directly. Result 6 measures both paths between two VMs, and the same post, quoting Azure Blob Storage, calls Guest RDMA "the foundation for Blob over RDMA".

<img src="images/test-topology-en.png" width="900" alt="Test setup in Sweden Central, availability zone 1. Your machine reaches vm-brdma over SSH on port 33901, allowed only from sshSourceCidr. Inside vnet-brdma 10.81.0.0/16: subnet snet-vm holds vm-brdma, a Standard_D96ds_v6 with 96 vCPU, 384 GiB, an outbound network limit of 41 Gb/s, 6 local NVMe disks of 880 GiB in RAID 0, Ubuntu 24.04 with kernel 6.17.0-1022-azure, a NIC with Accelerated Networking and Guest RDMA, and the readers: reader.py with 64 threads, fio, BlobFuse2 2.5.6, azcopy 10.34.4, the Azure C++ SDK 12.19.1 and the Lustre client 2.17.0-28; Defender for Endpoint became active on it at 09:47:24 UTC. The same subnet holds vm-brdma2, a Standard_E48ds_v6 with a Guest RDMA NIC used for result 6 only, and the private endpoint pe-brdma-blob at 10.81.1.5. Subnet snet-amlfs holds Azure Managed Lustre, AMLFS-Durable-Premium-500 with 12 TiB and 6 GB/s, mounted at /mnt/amlfs, the reference for results 2 to 4. Arrows: Lustre over TCP from vm-brdma to AMLFS, results 2 to 4; HTTPS from vm-brdma through the private endpoint and Private Link to the storage account, results 2 to 5; RDMA and TCP on one NIC between vm-brdma and vm-brdma2, result 6. The storage account is StorageV2, Standard LRS, Hot, with public network access turned off by a policy and the containers data, ckpt and sdk. Blob over RDMA is shown as not tested: preview, access by request, no public client, result 1.">

What the figure shows: one Standard_D96ds_v6 reads the same test data from Azure Managed Lustre and from Blob Storage through a private endpoint, and uses its own local NVMe disks for azcopy copies and checkpoints; a second VM in the same subnet is the other end of the Guest RDMA tests. Both VMs run Ubuntu 24.04 with kernel 6.17.0-1022-azure, the kernel Microsoft recommends for Guest RDMA. Blob over RDMA is not in the picture as a tested path: it could not be enabled (result 1). The figure is an original explanatory diagram.

Three things to know before you start: Guest RDMA is a public preview and Blob over RDMA a preview with access by request, neither with a service-level agreement; the storage account was reachable only through a private endpoint, because a policy in the test subscription turned off public network access, and Private Link bills every gigabyte that passes through it; and Defender for Cloud installed Defender for Endpoint on the VM automatically (the MDE.Linux extension), active 24.1 minutes after the deployment started, after which the Blob paths ran at about half the speed (result 2).

## Results

Six results, in the order of the work:

1. [Blob over RDMA could not be tested](#result-1-blob-over-rdma-could-not-be-tested): access is by request through a preview form, which we submitted on 21 December 2026 and which had not been granted as of that date; neither the Azure C++ SDK nor NVIDIA NIXL's Azure Blob plugin has an RDMA path, and the VM sizes listed for Guest RDMA, on which Blob over RDMA builds, are CPU VMs only.
2. [Big files: Blob over HTTP matched AMLFS until Defender for Endpoint started, then reached about half](#result-2-big-files-blob-over-http-matched-amlfs-until-defender-for-endpoint-started-then-reached-about-half): BlobFuse2 read 256 × 1 GiB at 6.49 GB/s against 5.68 GB/s from AMLFS, then 3.19 GB/s once Defender for Endpoint was active; AMLFS did not change.
3. [Small files: BlobFuse2 reached 7.5% of AMLFS](#result-3-small-files-blobfuse2-reached-75-of-amlfs): 395 against 5,294 files per second for 50,000 files of 1 MiB; azcopy copying them to local NVMe reached 5,480 before and 2,639 after Defender for Endpoint started.
4. [Checkpoints: local NVMe first, then Blob](#result-4-checkpoints-local-nvme-first-then-blob): 160 GiB were saved in 29.1 seconds on local NVMe, 35.9 on AMLFS and 50.3 directly to Blob; the upload from NVMe to Blob afterwards took 36.7 seconds. A restore took 31.0 seconds from AMLFS and 55.6 directly from Blob; copying the checkpoint from Blob to local NVMe took 57.0.
5. [CPU: the client decides how many cores the HTTP path takes](#result-5-cpu-the-client-decides-how-many-cores-the-http-path-takes): with Defender for Endpoint active, BlobFuse2 kept 83.2 of 96 cores busy for 3.03 GB/s and the Azure C++ SDK 12.7 cores for 3.85 GB/s; AMLFS needed 7.1 cores for 5.59 GB/s.
6. [Guest RDMA works between VMs; it lowers latency, not bandwidth](#result-6-guest-rdma-works-between-vms-it-lowers-latency-not-bandwidth): RDMA write reached 36.83 Gb/s and TCP 38.33 Gb/s, both under the sending VM's 41 Gb/s limit; an 8-byte message took 35.42 µs one way over RDMA and 58.6 µs over TCP. NFS over RDMA did not mount.

Where they come from: result 1 comes from Microsoft's public pages, read on 20 and 21 December 2026, listed in [`data/public_statements.json`](data/public_statements.json), and from the preview form we submitted on 21 December 2026. Results 2 to 5 come from one Standard_D96ds_v6 in Sweden Central on 20 December 2026, with AMLFS Premium-500 of 12 TiB and a Blob account behind a private endpoint; every test ran 3 times, except the BlobFuse2 file-cache test and the CPU breakdown, once each. Result 6 comes from this VM and a second VM, a Standard_E48ds_v6, in the same subnet on the same day, every test 3 times. Each number is the median of the runs in its group. Full tables, per-run values and the cost model: [`docs/RESULTS.md`](docs/RESULTS.md). How each number was measured, the scripts and their changes since they ran: [`docs/TESTING.md`](docs/TESTING.md).

<img src="images/results-storage-en.png" width="900" alt="Four panels, median of the runs in each group. Big files, 256 × 1 GiB, read GB/s: AMLFS Premium-500 5.68 before and 5.68 after Defender for Endpoint started; BlobFuse2 block cache 6.49 before and 3.19 after; azcopy to local NVMe 5.87 before and 3.09 after; a dashed line marks the AMLFS provisioned throughput of 6 GB/s. Small files, 50,000 × 1 MiB in random order, files per second: AMLFS 5,294 and 5,297; BlobFuse2 block cache 395 and 389; BlobFuse2 file cache 238, after, 1 run; azcopy to local NVMe 5,480 and 2,639. Checkpoint, 8 × 20 GiB = 160 GiB, seconds, save and restore: AMLFS 35.9 and 31.0; BlobFuse2 50.3 and 55.6; local NVMe 29.1 and 14.3; azcopy from NVMe to Blob 36.7 and from Blob to NVMe 57.0. CPU while reading with Defender for Endpoint on, busy cores of 96: AMLFS 7.1 at 5.59 GB/s; Azure C++ SDK 12.7 at 3.85 GB/s; azcopy to local NVMe 79.3 at 2.57 GB/s; BlobFuse2 block cache 83.2 at 3.03 GB/s.">

What the chart shows: blue bars are the runs before Defender for Endpoint became active at 09:47:24 UTC, orange bars the runs after it; AMLFS is the same in both, the Blob paths drop to about half, except BlobFuse2 on small files, which is slow in both. The lower-right panel shows why: with Defender for Endpoint active, the FUSE and azcopy paths keep 79 to 83 of the 96 cores busy.

### Result 1: Blob over RDMA could not be tested

The Azure Storage blog of 9 December 2026 describes Blob over RDMA as a preview that "provides a direct path from storage to GPU memory, host memory, or attached NVMe", and reports that "in internal testing, it used upto 95% less CPU per gigabyte transferred and delivered up to six times faster transfer". On 20 and 21 December 2026 there was no way to try it:

| What is needed | What was found | Source |
|---|---|---|
| access | a preview sign-up form, linked from the Guest RDMA announcement as the entry to Blob over RDMA. We submitted it on 21 December 2026; its confirmation page says "Preview availability is currently limited, so we may not be able to offer a spot right away". Access had not been granted as of 21 December 2026 | [Tech Community, 18 November 2026](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027), [aka.ms/bloboverrdmapreview](https://aka.ms/bloboverrdmapreview); the form's confirmation page, 21 December 2026 |
| documentation | no Microsoft Learn article: a Learn search for "Blob over RDMA" returned 0 results | [`data/public_statements.json`](data/public_statements.json), `checks` |
| a client that speaks RDMA to Blob | none found: the Azure C++ SDK repository has no RDMA or GPUDirect code, and NVIDIA NIXL's Azure Blob plugin calls the Azure C++ SDK over HTTP | GitHub code search; NIXL `src/plugins/azure_blob` at commit `38a01095` |
| a VM with the RDMA network it builds on | Guest RDMA, which the Guest RDMA announcement, quoting Azure Blob Storage, calls "the foundation for Blob over RDMA", is listed for 27 CPU VM series and no GPU VM series | [Tech Community](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027), [Learn](https://learn.microsoft.com/en-us/azure/virtual-network/guest-rdma) |

What this means: the 95% and six-times figures are Microsoft's internal results and could not be checked here. The rest of the test measures what the same VM gets today over HTTP (results 2 to 5) and over Guest RDMA between two VMs (result 6). Result 5 gives the HTTP baseline that a 95% CPU reduction would be measured against.

### Result 2: big files: Blob over HTTP matched AMLFS until Defender for Endpoint started, then reached about half

The reader program `vm/reader.py` reads all 256 files of 1 GiB with 64 threads, in the same way from AMLFS and through BlobFuse2; the azcopy row copies the same files to local NVMe. Before each run the page cache is dropped, so every byte comes over the network.

| 256 × 1 GiB, read | Before Defender for Endpoint: GB/s | Share of AMLFS | After Defender for Endpoint: GB/s | Share of AMLFS | CPU after, core-seconds per GiB |
|---|---|---|---|---|---|
| AMLFS Premium-500, 12 TiB (6 GB/s provisioned) | 5.68 | reference | 5.68 | reference | 1.34 |
| BlobFuse2, block cache | 6.49 | 114.2% | 3.19 | 56.1% | 28.0 |
| azcopy to local NVMe | 5.87 | 103.3% | 3.09 | 54.4% | 28.1 |

Before: run 1 of 3. After: median of runs 2 and 3. GB/s is 10⁹ bytes per second.

What to look at:

- **Blob over HTTP was not the limit.** Before Defender for Endpoint, BlobFuse2 read faster than the 6 GB/s that AMLFS was provisioned for, and faster than the VM's network limit of 41 Gb/s, which [applies to outbound traffic only](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-machine-network-throughput).
- **The drop came at one point in time.** Defender for Cloud started installing Defender for Endpoint on the VM at 09:46:52 UTC and it was active from 09:47:24, between run 1 and run 2; its status shows real-time protection off and `supplementary_events_subsystem="ebpf"` ([`data/storage/env/defender_mde_check.txt`](data/storage/env/defender_mde_check.txt)). From run 2 on, both Blob paths needed about three times the CPU per GiB and ran at about half the speed; AMLFS ran at the same speed with the same CPU. The test did not switch Defender for Endpoint off again, so the link is in time and in CPU, not a controlled comparison.

### Result 3: small files: BlobFuse2 reached 7.5% of AMLFS

The same reader reads 50,000 files of 1 MiB in a random order that changes with each run, as a data loader that shuffles would.

| 50,000 × 1 MiB, random order | Before Defender for Endpoint: files per second | Share of AMLFS | After Defender for Endpoint: files per second | Share of AMLFS |
|---|---|---|---|---|
| AMLFS Premium-500 | 5,294 | reference | 5,297 | reference |
| BlobFuse2, block cache | 395 | 7.5% | 389 | 7.3% |
| BlobFuse2, file cache on local NVMe | not run | | 238 (1 run) | 4.5% |
| azcopy to local NVMe | 5,480 | 103.5% | 2,639 | 49.8% |

What to look at:

- **BlobFuse2 is slow on small files with or without Defender for Endpoint.** Each file is a separate HTTP request through the FUSE layer; 64 threads got 395 files per second. The file-cache mode, which downloads each file to local NVMe first, was slower still, so it was run once.
- **azcopy is fast on small files because it copies them all at once.** It reached AMLFS's rate before Defender for Endpoint and half of it after. That is a copy to local disk before the job, not a read during training.

### Result 4: checkpoints: local NVMe first, then Blob

A checkpoint here is 8 files of 20 GiB, 160 GiB in total, written and read by `fio` with 8 jobs in 16 MiB blocks; the save ends with `fsync`. All checkpoint runs ran with Defender for Endpoint active, except the first AMLFS save.

| 160 GiB checkpoint | Save: seconds | Restore: seconds |
|---|---|---|
| AMLFS Premium-500 | 35.9 | 31.0 |
| BlobFuse2, written directly to Blob | 50.3 | 55.6 |
| local NVMe | 29.1 | 14.3 |
| azcopy: local NVMe to Blob after the save, Blob to local NVMe before the restore | 36.7 | 57.0 |

What to look at:

- **The GPUs wait the shortest time when the checkpoint goes to local NVMe first.** Training resumes after 29.1 seconds, 6.8 seconds sooner than with AMLFS, and the 36.7-second upload to Blob runs in the background.
- **A restart from Blob is the slow part.** Reading the checkpoint back directly from Blob took 55.6 seconds and copying it to local NVMe 57.0, against 31.0 from AMLFS; keeping the last checkpoint on local NVMe makes a restart on the same VM take 14.3 seconds. Local NVMe is lost when the VM is deallocated, so the Blob copy is the durable one.

### Result 5: CPU: the client decides how many cores the HTTP path takes

`vm/diag.sh` read the same kind of data once more with each client while `mpstat` recorded every second, with Defender for Endpoint active:

| Reading with Defender for Endpoint active | GB/s | Busy cores of 96 | Kernel (sys) share of all CPU time | softirq share |
|---|---|---|---|---|
| AMLFS, 64 × 1 GiB | 5.59 | 7.1 | 6.7% | 0.6% |
| Azure C++ SDK, 2 × 20 GiB | 3.85 | 12.7 | 4.9% | 6.3% |
| azcopy to local NVMe, 2 × 20 GiB | 2.57 | 79.3 | 56.1% | 23.7% |
| BlobFuse2 block cache, 64 × 1 GiB | 3.03 | 83.2 | 65.1% | 19.5% |

Earlier, before Defender for Endpoint, the C++ SDK test `blobbench` downloaded objects from 1 MiB to 4 GiB:

| Azure C++ SDK download, before Defender for Endpoint | GB/s | Process CPU, core-seconds per GiB | Whole VM, core-seconds per GiB |
|---|---|---|---|
| 8,192 × 1 MiB | 1.92 | 1.08 | 1.24 |
| 1,638 × 5 MiB | 4.00 | 1.15 | 1.60 |
| 64 × 256 MiB | 3.91 | 1.16 | 1.73 |
| 32 × 512 MiB | 4.50 | 1.20 | 1.77 |
| 16 × 1 GiB | 4.77 | 1.24 | 1.82 |
| 4 × 4 GiB | 4.51 | 1.32 | 1.92 |

What to look at:

- **The busy cores of BlobFuse2 and azcopy are in the kernel.** 65.1% and 56.1% of all CPU time was kernel time, against 4.9% for the C++ SDK at a higher rate. The cost is in how those clients move data through the kernel with Defender for Endpoint watching, not in HTTP itself.
- **The C++ SDK is the client that Blob over RDMA would replace.** Before Defender for Endpoint it used 1.24 to 1.92 core-seconds per GiB across object sizes; BlobFuse2 used 8.55 before and 28.0 after (result 2, [`docs/RESULTS.md`](docs/RESULTS.md#big-files)). A 95% reduction, as Microsoft reports for Blob over RDMA, cannot be compared until both run on the same VM.

### Result 6: Guest RDMA works between VMs; it lowers latency, not bandwidth

The three scripts under `data/rdma/rdma2/`, joined in this repository as `rdma/rdma_bench.sh`, ran on vm-brdma, which sends, against vm-brdma2, which receives, in the same subnet. Both NICs have Guest RDMA switched on (`enableGuestRdma`, network interface API 2026-07-01); the RDMA device is `roceP30832p0s0`, RoCE v2 over the front-end NIC. The RDMA tests take the right-hand path of Microsoft's diagram under [Purpose](#purpose), the TCP tests the left-hand one.

<img src="images/results-rdma-en.png" width="900" alt="Two panels, median of 3 runs. Bandwidth in Gb/s: TCP with 1 stream 38.33, TCP with 8 streams 40.24, RDMA write with 1 queue pair 36.83, with 8 queue pairs 37.53, RDMA send with 1 queue pair 36.90, NFS over TCP with nconnect 16 39.66; NFS over RDMA: mount failed; a dashed line marks the sender's outbound limit of 41 Gb/s. One-way latency in microseconds: 8 bytes, RDMA 35.42 and TCP 58.6; 4 KiB, RDMA 46.15 and TCP 60.7.">

| From vm-brdma to vm-brdma2, 10 seconds per run, NFS 20 seconds | Gb/s | Share of the sender's 41 Gb/s | Busy cores, sender | Busy cores, receiver |
|---|---|---|---|---|
| TCP, 1 stream (`iperf3`) | 38.33 | 93.5% | 0.46 | 1.13 |
| TCP, 8 streams | 40.24 | 98.1% | 0.43 | 1.89 |
| RDMA write, 1 queue pair (`ib_write_bw`, 1 MiB messages) | 36.83 | 89.8% | 0.89 | 0.90 |
| RDMA write, 8 queue pairs | 37.53 | 91.5% | 0.88 | 0.88 |
| RDMA send, 1 queue pair (`ib_send_bw`) | 36.90 | 90.0% | 0.98 | 0.99 |
| NFS over TCP, `nconnect=16`, read by vm-brdma2 (`fio`) | 39.66 | 96.7% | 1.16 | 4.60 |
| NFS over RDMA | mount failed | | | |

| One-way latency, average per run (RDMA: 20,000 messages; TCP: 10 seconds) | RDMA (`ib_write_lat`): µs | TCP (`qperf tcp_lat`): µs | RDMA lower by |
|---|---|---|---|
| 8 bytes | 35.42 | 58.6 | 39.6% |
| 4 KiB | 46.15 | 60.7 | 24.0% |

What to look at:

- **Every protocol stayed under the VM's network limit.** Every test stayed under the 41 Gb/s outbound limit of the sending D96ds_v6; RDMA did not move more data than TCP, and with 8 queue pairs it moved 37.53 Gb/s against 40.24 for 8 TCP streams.
- **Latency is where RDMA helps.** An 8-byte message took 23.2 µs less one way; its 99th percentile was 37.41 µs. Both tools report half the round trip.
- **The CPU figures are not a fair RDMA saving.** `ib_write_bw` polls its completion queue, which keeps about one core busy on each side whatever the rate; perftest has no event mode for RDMA write and refuses it with a fixed duration for send (see [`docs/TESTING.md`](docs/TESTING.md#guest-rdma-tests)). TCP at the same rate needed 1.13 cores on the receiver.
- **NFS over RDMA does not work on this NIC yet.** The client's `mount -o proto=rdma` failed both times, and the kernel log says `rpcrdma: 'frwr' mode is not supported by device roceP30832p0s0`. The Guest RDMA announcement names NFS as a supported kernel use.

### Time and cost

| Stage | Measured |
|---|---|
| Deployment of the template to the first setup command on the VM | 3.9 minutes |
| Deployment to an AMLFS that can be mounted | 16.9 minutes |
| VM setup, kernel 6.17 with the Lustre client and a reboot, C++ SDK build | 1.0, 2.4 and 1.7 minutes |
| Upload of the test data to Blob through the private endpoint (256 GiB and 50,000 files) | 1.3 minutes |
| C++ SDK downloads, 3 runs | 2.0 minutes |
| Big files, small files and checkpoints, 3 runs | 40.4 minutes |
| CPU breakdown | 2.5 minutes |
| Second VM ready to the start of the RDMA tests | 3.6 minutes |
| RDMA tests, including two attempts that failed | 10.0 minutes |

At list price in Sweden Central the test cost 114.01 USD over 4.57 hours from deployment to the end of the RDMA tests: 63.17 USD for the D96ds_v6 and AMLFS at 13.83 USD per hour together, 0.95 USD for the E48ds_v6 during its 0.23 hours, and 49.89 USD for 4,989 GB through Private Link at 0.01 USD per GB. The 4.57 hours include a pause of 1.93 hours between the last storage test and the second VM; without it, as in the Steps below, the same work comes to 87.3 USD over 2.64 hours. The resources were kept for review after the test and deleted the next day; those hours are not counted. The bill was not read. Prices and the formulas: [`docs/RESULTS.md`](docs/RESULTS.md#time-and-cost).

## Guest RDMA and Blob over RDMA

Guest RDMA "extends Remote Direct Memory Access (RDMA) directly into guest VMs over the front-end Network Interface Card (NIC)": applications use RDMA verbs, and the Azure Boost NIC offloads the transport, "bypassing the guest networking stack for RDMA data paths". It is a public preview, "available in all regions", for standard general-purpose VMs, "without requiring specialized HPC VM families" ([announcement](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027), 18 November 2026; the diagram under [Purpose](#purpose) shows both data paths). Blob over RDMA is the Azure Blob Storage feature built on it: the same post quotes Azure Blob Storage, "Guest RDMA unlocks a high-speed data path directly within Azure VMs, providing the foundation for Blob over RDMA", and links the preview form, [aka.ms/bloboverrdmapreview](https://aka.ms/bloboverrdmapreview).

### VM series and settings

For the public preview the announcement lists Azure Boost VM sizes with 5th-generation Intel Xeon Platinum 8573C (Emerald Rapids) and 5th-generation AMD EPYC 9005 processors, in these families. No GPU VM series is among them; this test used Standard_D96ds_v6 (Ddsv6) and Standard_E48ds_v6 (Edsv6):

| CPU | VM family | VM series with Guest RDMA |
|---|---|---|
| Intel | General purpose | Dlsv6, Dldsv6, Dsv6, Ddsv6 |
| Intel | Memory optimized | Esv6, Edsv6 |
| Intel | Storage optimized | Lsv4 |
| Intel | Network optimized | Dnlsv6, Dnldsv6, Dnsv6, Dndsv6, Ensv6, Endsv6 |
| Intel | Remote storage optimized | Ebsv6, Ebdsv6 |
| Intel | Compute optimized | FXmsv2, FXmdsv2 |
| AMD | General purpose | Dalsv7, Daldsv7, Dasv7, Dadsv7 |
| AMD | Memory optimized | Easv7, Eadsv7 |
| AMD | Compute optimized | Falsv7, Faldsv7 |
| AMD | Storage optimized | Lasv5, Laosv5 |

The same post sets the requirements: Ubuntu 24.04 LTS, `rdma-core` 50.0-2ubuntu0.2 or later, kernel 6.8.0-1044-azure or later with 6.17 recommended, and on the network interface API version 2026-07-01 with `enableGuestRdma` set to `true` and Accelerated Networking on. Both test VMs ran kernel 6.17.0-1022-azure; [`infra/main.json`](infra/main.json) and [`infra/vm2.json`](infra/vm2.json) set both network interface properties.

### Blob over RDMA

<img src="images/azure-storage-demands-official.webp" width="900" alt="Microsoft's infographic Storage demands from evolving workloads, scale and performance requirements by application category, in three columns: cloud infrastructure, data platforms, and AI and agents. Each column has a small flow diagram, four demand figures and example workloads. AI and agents: 10s of Tbps read and write throughput for training and fine-tuning, EiB+ datasets for training and inference, under 5 ms P99 agent latency to enterprise data, 100s of millions of agents and users running AI workflows; example workloads model training, RAG and retrieval, agent memory and state, and inference caching.">

Source: Microsoft, [Azure Storage innovations built to evolve for AI, cloud-native and mission-critical applications](https://azure.microsoft.com/en-us/blog/azure-storage-innovations-built-to-evolve-for-ai-cloud-native-and-mission-critical-applications/), Azure blog, 9 December 2026; the post's infographic, unchanged, read on 21 December 2026. What to look at: the AI and agents column, where Microsoft puts the read and write throughput for training and fine-tuning at tens of terabits per second. The post introduces Blob over RDMA under its first priority, feeding GPUs at scale: "To move data to GPUs with less overhead, Blob over RDMA Preview, provides a direct path from storage to GPU memory, host memory, or attached NVMe." Results 2 to 5 show how far the HTTP path gets on one VM today.

### Microsoft's statements and what was measured

| Microsoft's statement | Source | Measured here | Holds in this test? |
|---|---|---|---|
| Blob over RDMA "used upto 95% less CPU per gigabyte transferred and delivered up to six times faster transfer" | [Azure blog, 9 December 2026](https://azure.microsoft.com/en-us/blog/azure-storage-innovations-built-to-evolve-for-ai-cloud-native-and-mission-critical-applications/) | not testable: no access, no public client (result 1). The HTTP baseline on the same VM: 1.24 core-seconds per GiB with the C++ SDK for 1 MiB objects, 28.0 with BlobFuse2 with Defender for Endpoint active (results 2 and 5) | not tested |
| Guest RDMA is "available in all regions" | [Tech Community, 18 November 2026](https://techcommunity.microsoft.com/blog/AzureCompute/announcing-public-preview-of-guest-rdma-for-azure-boost/4573027) | it worked in Sweden Central on Standard_D96ds_v6 and Standard_E48ds_v6; no other region was tried | holds for the one region tried |
| "up to 100 Gb/s single connection throughput (subject to the VM's configured network bandwidth limits)" | same | one queue pair reached 36.83 Gb/s, 89.8% of the sender's 41 Gb/s limit (result 6) | consistent: one connection stayed below the VM limit |
| "Lower tail latency and faster completion times through kernel bypass" | same | 8-byte one-way latency 35.42 µs against 58.6 µs over TCP; 99th percentile 37.41 µs over RDMA (result 6) | average latency lower; tail latency not compared, as `qperf` reports only the average |
| "Higher throughput per CPU core" | same | not shown: bandwidth was capped by the VM limit, and the RDMA tool polls a core (result 6) | not shown by this test |
| Azure Boost supports "kernel mode RDMA (e.g., NFS)" | same | NFS over RDMA did not mount: `rpcrdma: 'frwr' mode is not supported by device` (result 6) | does not hold on kernel 6.17.0-1022-azure with Ubuntu 24.04 |
| Kernel "6.8.0-1044-azure or later. Use 6.17 if available." | [Learn: Enable Guest RDMA](https://learn.microsoft.com/en-us/azure/virtual-network/guest-rdma) | with 6.17.0-1022-azure both VMs had a working RDMA device | holds |

### What to do with these results

For a team training on Azure GPU VMs. Every figure here comes from CPU VMs, so measure on your own GPU VM size before you change the data path:

| If you | Do this | Because |
|---|---|---|
| plan to replace AMLFS with Blob over RDMA | request preview access now and ask which GPU VM sizes and which client it supports; keep AMLFS until both are known | no public way to switch it on was found (result 1) |
| read big dataset shards, 1 GiB or more | Blob through BlobFuse2 or azcopy can replace AMLFS; measure first on a VM with your organization's security agents, because the rate halved once Defender for Endpoint was active | 6.49 GB/s before Defender for Endpoint started, 3.19 GB/s after (results 2 and 5) |
| read many small files | pack them into large shards, or copy them to local NVMe with azcopy before the job; do not read them through BlobFuse2 | BlobFuse2 reached 7.5% of AMLFS (result 3) |
| save checkpoints | write to local NVMe, then upload to Blob in the background; keep the last checkpoint on NVMe for a fast restart | the GPUs wait 29.1 seconds instead of 35.9 or 50.3 (result 4) |
| build your own loader | use the Azure C++ SDK rather than a FUSE mount | 12.7 against 83.2 busy cores, while reading faster, 3.85 against 3.03 GB/s (result 5) |
| move data between VMs, for example KV cache or a shared file system | use Guest RDMA for latency; for NFS use TCP with `nconnect` | RDMA cut 8-byte latency by 39.6% but not bandwidth, and NFS over RDMA did not mount (result 6) |

## Steps

These steps repeat the test in your own subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run the offline tests | `git clone`, `python -m unittest discover -s tests` | 2 minutes |
| 2 | your machine | sign in and set the names | `az login` | 1 minute |
| 3 | your machine | deploy the VM, AMLFS, the storage account and the network | `az deployment group create ... infra/main.json` | 17 minutes |
| 4 | your machine | create the private endpoint for Blob | `az network private-endpoint create` | 2 minutes |
| 5 | the VM, from your machine | install the tools, switch to kernel 6.17, reboot | `stage.sh`, `kernel_switch.sh` | 5 minutes |
| 6 | the VM | generate and upload the test data, build the C++ SDK test, mount AMLFS | `post_reboot.sh`, `lustre.sh mount` | 6 minutes |
| 7 | the VM | run the storage tests | `bench.py`, `t2_filecache.py`, `diag.sh` | 60 minutes |
| 8 | your machine | collect and summarize the storage results | `tools/analyze_storage.py` | 1 minute |
| 9 | your machine and both VMs | deploy the second VM and run the RDMA tests | `infra/vm2.json`, `rdma/rdma_bench.sh` | 20 minutes |
| 10 | your machine | remove everything; the charges stop | `az group delete` | 10 minutes |

Prerequisites:

- **Roles.** The template creates a role assignment (Storage Blob Data Contributor for the VM's managed identity), which needs Owner, or Contributor together with Role Based Access Control Administrator, on the resource group.
- **Quota.** 96 vCPUs of the DDSv6 family and 48 of the EDSv6 family in the region, and Azure Managed Lustre in the region.
- **Tools.** Azure CLI, an OpenSSH client, `tar` and Python 3.10 or newer for the offline tests and the analyzers, which use the standard library only. Tested with Azure CLI 2.91.0, PowerShell 7.7.0 and Python 3.12.10 on Windows. The commands below are PowerShell.
- **An SSH key pair** at `~/.ssh/id_ed25519`; create one with `ssh-keygen -t ed25519` if you have none.
- **Cost.** The D96ds_v6 and AMLFS together cost 13.83 USD per hour at the Sweden Central list price, the E48ds_v6 4.17 USD per hour; the steps move about 5 TB through Private Link at 0.01 USD per GB. Steps 3 to 9 took 2.64 hours in the test and cost 87.3 USD at list price ([Time and cost](#time-and-cost)).

What differs from the run behind the results: the scripts under `vm/` are those that ran, with the storage account passed as an argument to `stage.sh`, `post_reboot.sh`, `diag.sh` and `t2_filecache.py`; `infra/main.json` and `infra/vm2.json` are the templates that ran, with parameters in place of the region, the address range, the keys, the account name and the tags; `rdma/rdma_bench.sh` joins the three RDMA scripts that ran. In the test, the private endpoint was added after the first upload was refused, and the file-cache test ran once; here the private endpoint comes before the data, and the file-cache test runs 3 times. The steps as a whole have not been repeated in this order. Details: [`docs/TESTING.md`](docs/TESTING.md#changes-from-the-scripts-that-ran).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Azure-Blob-over-RDMA-and-Training-Storage
cd Deep-Learning/Azure-Blob-over-RDMA-and-Training-Storage
python -m unittest discover -s tests
```

The tests need no Azure access. They recompute every summary from the raw files, check the evidence hashes and the templates, and end with:

```text
OK
```

### 2. Sign in and set the names

```powershell
az login
az account set --subscription "<subscription name or ID>"
$rg   = "<resource group name>"
$loc  = "swedencentral"
$myIp = "<public IP address of your machine>"
$key  = "$HOME/.ssh/id_ed25519"
```

### 3. Deploy the VM, AMLFS, the storage account and the network

```powershell
az group create -n $rg -l $loc
az deployment group create -g $rg -n brdma --template-file infra/main.json `
  -p location=$loc sshSourceCidr="$myIp/32" adminPublicKey="$(Get-Content "$key.pub")"
$sa = az deployment group show -g $rg -n brdma --query properties.outputs.storageAccount.value -o tsv
$ip = az deployment group show -g $rg -n brdma --query properties.outputs.publicIp.value -o tsv
$sa; $ip
```

The deployment returns after about 17 minutes, when Azure Managed Lustre is ready; the last line prints the storage account name and the VM's public IP address. The VM's SSH listens on port 33901, open only to your address.

### 4. Create the private endpoint for Blob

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

From now on the VM reaches Blob through the private endpoint, whatever the account's public network access setting.

### 5. Install the tools, switch to kernel 6.17 and reboot

```powershell
$ssh = @("-o", "StrictHostKeyChecking=accept-new", "-i", $key, "-p", "33901", "azureuser@$ip")
scp -o StrictHostKeyChecking=accept-new -i $key -P 33901 -r vm "azureuser@${ip}:/tmp/brdma_src"
ssh @ssh "sudo bash /tmp/brdma_src/stage.sh $sa; sudo /opt/brdma/setup_base.sh > /dev/null 2>&1; tail -n 1 /opt/brdma/logs/setup_base.log"
ssh @ssh "sudo /opt/brdma/kernel_switch.sh | tail -n 1"
ssh @ssh "sudo systemctl reboot"
```

`setup_base.sh` installs the test tools, BlobFuse2, azcopy and the AMLFS client repository, and builds a RAID 0 of the local NVMe disks at `/mnt/nvme`; its last line is `=== setup_base done <time>`. `kernel_switch.sh` installs kernel 6.17.0-1022-azure with the Lustre client built for it and ends with `READY_TO_REBOOT <time>`. After about one minute, check the kernel:

```powershell
ssh @ssh "uname -r"
```

```text
6.17.0-1022-azure
```

### 6. Generate the test data, build the C++ SDK test and mount AMLFS

```powershell
ssh @ssh "sudo /opt/brdma/post_reboot.sh $sa | tail -n 1"
```

`post_reboot.sh` starts two background jobs: the C++ SDK build and `gen_data.sh`, which writes 256 files of 1 GiB and 50,000 files of 1 MiB to local NVMe and uploads them to Blob. Repeat the next command until both lines appear, about 3 minutes:

```powershell
ssh @ssh "ls /opt/brdma/build_sdk.DONE; grep '=== gen done' /opt/brdma/logs/gen_data.log"
```

Then mount AMLFS and copy the same data into it:

```powershell
$mgs = az resource show -g $rg -n amlfs-brdma --resource-type Microsoft.StorageCache/amlFilesystems `
  --query properties.clientInfo.mgsAddress -o tsv
ssh @ssh "sudo /opt/brdma/lustre.sh mount $mgs | tail -n 1; sudo /opt/brdma/gen_data.sh amlfs | tail -n 2"
```

The last lines are `amlfs big: 256  small: 50000` and `=== amlfs copy done <time>`.

### 7. Run the storage tests

```powershell
ssh @ssh "sudo /opt/brdma/launch.sh bench_t5 python3 /opt/brdma/bench.py --account $sa --tests t5 --runs 3"
```

This first test uploads objects of 1 MiB to 4 GiB with the C++ SDK and downloads them 3 times. Repeat the next command until it prints `BENCH_DONE <time>`, about 3 minutes:

```powershell
ssh @ssh "sudo tail -n 1 /opt/brdma/logs/bench_t5.nohup"
```

Then the big-file, small-file and checkpoint tests, 3 runs each against AMLFS, BlobFuse2, azcopy and local NVMe; repeat the second command until it prints `BENCH_DONE <time>`, about 41 minutes:

```powershell
ssh @ssh "sudo /opt/brdma/launch.sh bench_main python3 /opt/brdma/bench.py --account $sa --tests t1,t2,t3 --runs 3"
ssh @ssh "sudo tail -n 1 /opt/brdma/logs/bench_main.nohup"
```

Last, the BlobFuse2 file-cache test and the CPU breakdown; repeat the second command until it prints `=== diag done <time>`, about 14 minutes:

```powershell
ssh @ssh "sudo /opt/brdma/launch.sh extra bash -c 'python3 /opt/brdma/t2_filecache.py $sa; /opt/brdma/diag.sh $sa'"
ssh @ssh "sudo tail -n 1 /opt/brdma/logs/diag.log"
```

### 8. Collect and summarize the storage results

```powershell
ssh @ssh "sudo mkdir -p /opt/brdma/results/env; systemctl show mdatp -p ActiveEnterTimestamp | sudo tee /opt/brdma/results/env/defender_mde_check.txt; sudo tar -C /opt/brdma -czf /tmp/results.tgz results logs env"
New-Item -ItemType Directory -Force "runs/$rg" | Out-Null
scp -i $key -P 33901 "azureuser@${ip}:/tmp/results.tgz" "runs/$rg/"
tar -xzf "runs/$rg/results.tgz" -C "runs/$rg"
python tools/analyze_storage.py "runs/$rg/results" --out "runs/$rg/storage_summary.json"
```

The first command prints when Defender for Endpoint became active on your VM, or `ActiveEnterTimestamp=` if it is not installed; the analyzer then counts every run as "before Defender for Endpoint". The last command prints a line starting with `ANALYZE_STORAGE=PASS records=<n> groups=<n> failed=0`, and `runs/<resource group>/storage_summary.json` has the same layout as [`data/storage/summary.json`](data/storage/summary.json).

### 9. Deploy the second VM and run the RDMA tests

```powershell
$pub1 = ssh @ssh "test -f ~/.ssh/id_ed25519 || ssh-keygen -q -t ed25519 -N '' -f ~/.ssh/id_ed25519; cat ~/.ssh/id_ed25519.pub"
az deployment group create -g $rg -n brdma-vm2 --template-file infra/vm2.json `
  -p location=$loc adminPublicKey="$(Get-Content "$key.pub")" senderPublicKey="$pub1"
$ip2 = az deployment group show -g $rg -n brdma-vm2 --query properties.outputs.privateIp.value -o tsv
$jump = @("-o", "StrictHostKeyChecking=accept-new", "-i", $key, "-J", "azureuser@${ip}:33901")
scp @jump rdma/vm2_setup.sh "azureuser@${ip2}:vm2_setup.sh"
ssh @jump "azureuser@$ip2" "sudo bash ~/vm2_setup.sh | tail -n 1; sudo systemctl reboot"
```

The second VM gets the same kernel and the test tools and reboots into the kernel; its last line before the reboot is `=== READY <time>`. After about one minute, start the RDMA tests on the first VM; repeat the last command until it prints `=== done <time>`, about 10 minutes:

```powershell
scp -i $key -P 33901 rdma/rdma_bench.sh "azureuser@${ip}:rdma_bench.sh"
ssh @ssh "ssh -o StrictHostKeyChecking=accept-new $ip2 uname -r; setsid nohup bash ~/rdma_bench.sh $ip2 > ~/rdma_bench.nohup 2>&1 < /dev/null & sleep 2; echo started"
ssh @ssh "tail -n 1 ~/rdma2/bench.log"
```

Collect and summarize:

```powershell
ssh @ssh "tar -czf rdma2.tgz rdma2"
scp -i $key -P 33901 "azureuser@${ip}:rdma2.tgz" "runs/$rg/"
tar -xzf "runs/$rg/rdma2.tgz" -C "runs/$rg"
python tools/analyze_rdma.py "runs/$rg/rdma2" --out "runs/$rg/rdma_summary.json"
```

The last line starts with `ANALYZE_RDMA=PASS tests=<n> failed_dirs=0`.

### 10. Remove everything

```powershell
az group delete -n $rg --yes
az group exists -n $rg
```

```text
false
```

The charges for the VMs, AMLFS, the private endpoint and the storage account stop when the resource group is gone.

### If a step stops

| You see | Do |
|---|---|
| `ssh: connect to host <ip> port 33901` times out or is refused | wait a minute: cloud-init moves SSH to port 33901 after the VM starts. Check that `$myIp` is the address your machine uses on the internet |
| `azcopy` or BlobFuse2 reports `AuthorizationPermissionMismatch` | the VM's role assignment takes a few minutes to apply; wait 5 minutes and run the step again |
| `azcopy` reports `AuthorizationFailure` or `This request is not authorized` | the VM does not reach Blob through the private endpoint: run step 4, then check on the VM that `getent hosts $sa.blob.core.windows.net` returns a 10.81.1.x address |
| `NO_CLIENT_FOR_KERNEL` or `FAIL lustre client install` | the VM did not boot kernel 6.17.0-1022-azure, or the AMLFS client package for it is missing: run step 5 again and check `uname -r` |
| `/opt/brdma/build_sdk.FAILED` exists | read `/opt/brdma/logs/build_sdk.log`; the build downloads vcpkg and the SDK from GitHub |
| `ib_write_bw` reports `Failed to modify QP ... to RTR` | connect with `-R` (rdma_cm), as `rdma/rdma_bench.sh` does |
| `mount_rdma_rc=32` in `~/rdma2/bench.log` | NFS over RDMA does not mount on this NIC (result 6); the script skips its runs and measures NFS over TCP |
