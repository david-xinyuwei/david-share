# Results in Detail

[README](../README.md) · [Testing](TESTING.md) · [中文](RESULTS_CN.md)

All storage figures come from one Standard_D96ds_v6 in Sweden Central, availability zone 1, on 20 December 2026; the Guest RDMA figures from that VM and a Standard_E48ds_v6 in the same subnet the same day. Every value is the median of the runs in its group, with the lowest and highest run in brackets when there is more than one. The raw output of every run is under [`../data/`](../data/); [`../tools/analyze_storage.py`](../tools/analyze_storage.py), [`../tools/analyze_rdma.py`](../tools/analyze_rdma.py) and [`../tools/time_and_cost.py`](../tools/time_and_cost.py) compute every figure on this page from it. How each test works is in [TESTING.md](TESTING.md).

"Before" and "after" refer to Defender for Endpoint, which Defender for Cloud installed on the VM during the test and which was active from 09:47:24 UTC ([`../data/storage/env/defender_mde_check.txt`](../data/storage/env/defender_mde_check.txt)). A run counts as "before" when it ended before that time and as "after" when it started after it.

## Test setup

| Part | Setting |
|---|---|
| Test VM | Standard_D96ds_v6: 96 vCPU, 384 GiB, outbound network limit 41 Gb/s, 6 local NVMe disks of 880 GiB in RAID 0 at `/mnt/nvme`; Ubuntu 24.04, kernel 6.17.0-1022-azure; NIC with Accelerated Networking and Guest RDMA |
| Azure Managed Lustre | AMLFS-Durable-Premium-500, 12 TiB, so 6 GB/s provisioned; 3 OSTs; Lustre client 2.17.0-28 for kernel 6.17; mounted over TCP |
| Blob Storage | StorageV2, Standard LRS, Hot; reached through the private endpoint `pe-brdma-blob` and the private DNS zone `privatelink.blob.core.windows.net`, because a policy turned off public network access; the VM signs in with its managed identity (Storage Blob Data Contributor) |
| Blob clients | BlobFuse2 2.5.6 (block cache of 64 GiB, 16 MiB blocks, prefetch 16, parallelism 256; or file cache on local NVMe), azcopy 10.34.4 (default concurrency), Azure C++ SDK azure-storage-blobs-cpp 12.19.1 with azure-core-cpp 1.16.5 and curl |
| Readers and writers | `vm/reader.py`: 64 threads, each reads whole files in 4 MiB `readv` calls; `fio` 3.36 for checkpoints: 8 jobs, 16 MiB blocks, `psync`, `fsync` at the end of a save; `blobbench` (`vm/blobbench/blobbench.cpp`) for the C++ SDK; the azcopy rows copy the files to local NVMe |
| Test data | 256 files of 1 GiB; 50,000 files of 1 MiB in 100 folders; checkpoints of 8 files of 20 GiB, 160 GiB in total |
| Second VM, result 6 | Standard_E48ds_v6: 48 vCPU, outbound limit 24 Gb/s, NIC with Guest RDMA, same kernel, no public IP |

## Big files

256 files of 1 GiB, read by `vm/reader.py` with 64 threads, page cache dropped before each run.

| Target | Runs | Read GB/s | CPU of the whole VM, core-seconds per GiB |
|---|---|---|---|
| AMLFS Premium-500 | before (run 1) | 5.68 | 1.34 |
| AMLFS Premium-500 | after (runs 2, 3) | 5.68 (5.68–5.68) | 1.34 (1.34–1.34) |
| BlobFuse2, block cache | before (run 1) | 6.49 | 8.55 |
| BlobFuse2, block cache | after (runs 2, 3) | 3.19 (3.17–3.21) | 28.01 (27.83–28.19) |
| azcopy to local NVMe | before (run 1) | 5.87 | 9.02 |
| azcopy to local NVMe | after (runs 2, 3) | 3.09 (3.03–3.15) | 28.10 (27.45–28.74) |

The CPU column is busy CPU time of the whole VM from `/proc/stat`, minus the idle load of a 3-second baseline taken before the run, divided by the GiB read. At 6.49 GB/s the VM received 51.9 Gb/s, more than its 41 Gb/s limit, which Azure applies to outbound traffic only.

## Small files

50,000 files of 1 MiB, read by the same reader in a random order that changes with each run (seed = run number).

| Target | Runs | Files per second | CPU of the whole VM, core-seconds per GiB |
|---|---|---|---|
| AMLFS Premium-500 | before (run 1) | 5,294 | 1.80 |
| AMLFS Premium-500 | after (runs 2, 3) | 5,297 (5,297–5,297) | 1.83 (1.83–1.83) |
| BlobFuse2, block cache | before (run 1) | 395 | 4.97 |
| BlobFuse2, block cache | after (runs 2, 3) | 389 (386–392) | 5.37 (5.34–5.39) |
| BlobFuse2, file cache on local NVMe | after (run 1) | 238 | 4.55 |
| azcopy to local NVMe | before (run 1) | 5,480 | 7.61 |
| azcopy to local NVMe | after (runs 2, 3) | 2,639 (2,630–2,649) | 29.57 (29.18–29.97) |

The file-cache test ran once: at 238 files per second it was slower than the block cache, and its second and third runs were stopped to start the CPU breakdown.

## Checkpoints

A checkpoint is 8 files of 20 GiB, 160 GiB in total, written by `fio` with 8 jobs and `fsync` at the end, then read back. The upload and the download by azcopy are the extra steps of the local NVMe path: after a local save the checkpoint goes to Blob, before a restart on a new VM it comes back.

| Step | Target | Seconds | GB/s | CPU of the whole VM, core-seconds per GiB |
|---|---|---|---|---|
| save | AMLFS Premium-500 | 35.9 (35.5–39.1) | 4.79 (4.39–4.84) | 1.65 (1.64–1.66) |
| save | BlobFuse2, directly to Blob | 50.3 (50.1–52.7) | 3.42 (3.26–3.43) | 1.78 (1.76–1.80) |
| save | local NVMe | 29.1 (29.0–29.4) | 5.91 (5.85–5.92) | 0.31 (0.30–0.36) |
| upload after the save | azcopy, local NVMe to Blob | 36.7 (36.7–36.9) | 4.68 (4.65–4.69) | 1.35 (1.35–1.36) |
| restore | AMLFS Premium-500 | 31.0 (30.9–31.0) | 5.55 (5.55–5.55) | 1.31 (1.29–1.32) |
| restore | BlobFuse2, directly from Blob | 55.6 (55.2–57.3) | 3.09 (3.00–3.11) | 25.76 (25.69–26.26) |
| restore | local NVMe | 14.3 (14.2–15.2) | 11.97 (11.32–12.13) | 0.30 (0.28–0.32) |
| download before the restore | azcopy, Blob to local NVMe | 57.0 (56.9–57.1) | 3.02 (3.01–3.02) | 28.94 (28.22–29.08) |

All runs on this table ran after Defender for Endpoint became active, except the first AMLFS save, which ran while it was being installed (39.1 seconds). Saving was cheap in CPU on every path; reading from Blob was not, in the same way as in the big-file test.

## Azure C++ SDK downloads

`blobbench` downloads objects of one size from the `sdk` container with the Azure C++ SDK, in 8 MiB chunks; all three runs ran before Defender for Endpoint was active. Process CPU is the CPU time of `blobbench` itself; whole VM is measured as in the tables above.

| Object size | Objects | Threads × concurrency per object | GB/s | Objects per second | Process CPU, core-seconds per GiB | Whole VM, core-seconds per GiB |
|---|---|---|---|---|---|---|
| 1 MiB | 8,192 | 64 × 1 | 1.92 (1.83–2.02) | 1,832.7 (1,746.3–1,928.9) | 1.08 (1.07–1.09) | 1.24 (1.22–1.25) |
| 5 MiB | 1,638 | 64 × 1 | 4.00 (3.99–4.07) | 763.6 (760.4–775.9) | 1.15 (1.13–1.17) | 1.60 (1.58–1.61) |
| 256 MiB | 64 | 8 × 8 | 3.91 (3.83–3.99) | 14.6 (14.3–14.9) | 1.16 (1.15–1.17) | 1.73 (1.71–1.74) |
| 512 MiB | 32 | 8 × 8 | 4.50 (4.47–4.58) | 8.4 (8.3–8.5) | 1.20 (1.20–1.21) | 1.77 (1.76–1.79) |
| 1 GiB | 16 | 8 × 8 | 4.77 (4.68–4.78) | 4.4 (4.4–4.5) | 1.24 (1.23–1.28) | 1.82 (1.81–1.91) |
| 4 GiB | 4 | 4 × 16 | 4.51 (4.36–4.53) | 1.1 (1.0–1.1) | 1.32 (1.30–1.33) | 1.92 (1.86–1.93) |

The same table can be repeated over RDMA once a client exists: `blobbench` takes the object size, the count, the threads and the concurrency as arguments.

## Where the CPU goes

`vm/diag.sh` read one more time with each client while `mpstat` and `pidstat` sampled every second, all with Defender for Endpoint active. The columns average the seconds in which the VM was less than 90% idle.

| Read, Defender for Endpoint active | Data | GB/s | Busy cores of 96 | User | Kernel (sys) | softirq |
|---|---|---|---|---|---|---|
| AMLFS | 64 × 1 GiB | 5.59 | 7.1 | 0.1% | 6.7% | 0.6% |
| Azure C++ SDK | 2 × 20 GiB | 3.85 | 12.7 | 2.1% | 4.9% | 6.3% |
| azcopy to local NVMe | 2 × 20 GiB | 2.57 | 79.3 | 2.7% | 56.1% | 23.7% |
| BlobFuse2, block cache | 64 × 1 GiB | 3.03 | 83.2 | 2.1% | 65.1% | 19.5% |

User, kernel and softirq are shares of all CPU time of the VM. The raw samples are in [`../data/storage/cpu/`](../data/storage/cpu/); `pidstat` shows which processes held the CPU.

## Uploads and copies before the tests

| Copy | Data | Seconds | Result |
|---|---|---|---|
| azcopy, local NVMe to Blob, before the private endpoint existed | 256 × 1 GiB | 3.5 | `Final Job Status: Cancelled`, 0 bytes: a policy had turned off the account's public network access |
| azcopy, local NVMe to Blob, before the private endpoint existed | 50,000 × 1 MiB | 2.3 | `Cancelled`, 0 bytes, same cause |
| azcopy, local NVMe to Blob through the private endpoint | 256 × 1 GiB | 58.3 | done |
| azcopy, local NVMe to Blob through the private endpoint | 50,000 × 1 MiB | 18.4 | done |
| `cp` with 64 processes, local NVMe to AMLFS | 256 × 1 GiB | 56.8 | done |
| `cp` with 100 processes, local NVMe to AMLFS | 50,000 × 1 MiB | 13.8 | done |

## Guest RDMA between two VMs

vm-brdma (Standard_D96ds_v6) sends, vm-brdma2 (Standard_E48ds_v6) receives; both use the RDMA device `roceP30832p0s0`, RoCE v2 over the front-end NIC, and kernel 6.17.0-1022-azure; vm-brdma2 recorded rdma-core 50.0-2ubuntu0.2 and perftest 24.01.0 from Ubuntu 24.04. Each bandwidth run lasts 10 seconds and each NFS read 20 seconds; each RDMA latency run sends 20,000 messages and each `qperf` run lasts 10 seconds. Busy cores come from `mpstat` on each VM during the run.

| Test | Gb/s | Busy cores, sender (of 96) | Busy cores, receiver (of 48) |
|---|---|---|---|
| TCP, 1 stream, `iperf3` | 38.33 (37.19–38.40) | 0.46 (0.41–0.66) | 1.13 (1.00–1.14) |
| TCP, 8 streams, `iperf3` | 40.24 (40.24–40.24) | 0.43 (0.39–0.43) | 1.89 (0.74–1.92) |
| RDMA write, 1 queue pair, 1 MiB messages, `ib_write_bw` | 36.83 (36.82–36.88) | 0.89 (0.89–0.89) | 0.90 (0.90–0.90) |
| RDMA write, 8 queue pairs | 37.53 (37.27–37.55) | 0.88 (0.88–0.89) | 0.88 (0.88–0.88) |
| RDMA send, 1 queue pair, `ib_send_bw` | 36.90 (36.89–36.92) | 0.98 (0.98–0.98) | 0.99 (0.99–1.00) |
| NFS over TCP, `nconnect=16`, `fio` read on vm-brdma2 | 39.66 (39.62–39.66) | 1.16 (1.07–1.21) | 4.60 (3.92–4.92) |

| One-way latency | Average µs | Typical µs | 99th percentile µs | 99.9th percentile µs |
|---|---|---|---|---|
| RDMA write, 8 bytes, `ib_write_lat` | 35.42 (35.11–38.35) | 35.12 (34.82–38.06) | 37.41 (37.03–40.28) | 38.66 (38.53–41.60) |
| RDMA write, 4 KiB | 46.15 (46.01–46.55) | 46.18 (46.05–46.59) | 50.21 (49.89–50.65) | 53.22 (52.66–53.66) |
| TCP, 8 bytes, `qperf tcp_lat` | 58.6 (57.5–60.6) | | | |
| TCP, 4 KiB | 60.7 (58.1–63.1) | | | |

`qperf` reports only the average. perftest reports [half the round trip](https://github.com/linux-rdma/perftest/blob/master/README) as one-way latency, and so does `qperf`.

Attempts that produced no result, kept under [`../data/rdma/rdma2/raw/`](../data/rdma/rdma2/raw/):

| Attempt | Runs | Error |
|---|---|---|
| bandwidth tests with `--use_event`, the first script | 9 | `unrecognized option '--use_event'`: this perftest build has no such option |
| bandwidth tests with `-e` (sleep on completion events) | 9 | `Events feature not available on WRITE verb` for RDMA write; `Duration mode doesn't work with events.` for send |
| NFS over RDMA, `mount -o vers=4.2,proto=rdma,port=20049` | 2 mounts | exit code 32; kernel log `rpcrdma: 'frwr' mode is not supported by device roceP30832p0s0` |

The device reports no atomic operations (`ATOMIC_NONE`), no shared receive queue (`max_srq` 0), up to 2,048 work requests per queue pair and an active MTU of 1,024 bytes ([`../data/storage/env/mana_rdma_caps.txt`](../data/storage/env/mana_rdma_caps.txt)); software that needs one of these will not run on it unchanged.

## Storage cost for 100 TiB a month

List prices in Sweden Central on 20 December 2026 ([`../data/prices/`](../data/prices/)), 730 hours a month.

| Storage for 100 TiB | USD per month | Throughput for all clients together |
|---|---|---|
| AMLFS Premium-40 | 9,045 | 4.0 GB/s |
| AMLFS Premium-125 | 19,286 | 12.5 GB/s |
| AMLFS Premium-250 | 27,882 | 25.0 GB/s |
| AMLFS Premium-500 | 45,449 | 50.0 GB/s |
| Blob Hot LRS, storage only | 1,980 | set by the clients and their network |

| Blob costs that depend on reads | USD |
|---|---|
| Private Link data processing, one full read of 100 TiB | 1,100 |
| Private Link data processing, ten full reads of 100 TiB | 11,000 |
| read operations, one full read of 100 TiB in 16 MiB requests | 2.62 |

With a private endpoint, Private Link charges 0.01 USD per GB in each direction it processes, so a training job that reads a 100 TiB dataset ten times pays more for Private Link than for the storage. A service endpoint has no such charge; in the test subscription a policy left only the private endpoint.

## Time and cost

| Stage | Minutes |
|---|---|
| deployment started to the first setup command on the VM | 3.9 |
| deployment started to Defender for Endpoint active | 24.1 |
| deployment started to AMLFS mounted | 16.9 |
| VM setup | 1.0 |
| kernel 6.17 with the Lustre client, and the reboot | 2.4 |
| C++ SDK build | 1.7 |
| upload to Blob through the private endpoint | 1.3 |
| C++ SDK downloads, 3 runs | 2.0 |
| big files, small files and checkpoints, 3 runs | 40.4 |
| CPU breakdown | 2.5 |
| second VM deployed to the start of the RDMA tests | 3.6 |
| RDMA tests | 10.0 |

| List price, Sweden Central | USD |
|---|---|
| Standard_D96ds_v6, per hour | 6.354 |
| Standard_E48ds_v6, per hour | 4.174 |
| AMLFS Premium-500, per GiB-hour | 0.000608 |
| AMLFS Premium-500 of 12 TiB, per hour | 7.471 |
| D96ds_v6 and AMLFS together, per hour | 13.825 |
| Private Link data processing, per GB | 0.01 |

Cost of the test at list price: 4.57 hours from deployment to the end of the RDMA tests × 13.825 USD = 63.17 USD; the E48ds_v6 for 0.23 hours, 0.95 USD; 4,989 GB through Private Link, 49.89 USD; together 114.01 USD. The window includes 1.93 hours of waiting between the storage tests and the second VM; without it the same work comes to 87.3 USD over 2.64 hours. The bill was not read.
