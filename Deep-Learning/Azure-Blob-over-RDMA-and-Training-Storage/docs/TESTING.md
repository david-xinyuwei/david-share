# Testing

[README](../README.md) · [Results](RESULTS.md) · [中文](TESTING_CN.md)

This page says how each number in the README was measured, what the offline tests check, what changed in the scripts since they ran, and what was not tested.

## The checks

| Check | Command | What it shows |
|---|---|---|
| Offline tests | `python -m unittest discover -s tests` | every summary is recomputed from the raw files, the evidence files match the hashes recorded on the VMs or in `PROJECTION.json`, the templates are complete, the English and Chinese pages match in structure, and no private value is in the repository |
| Storage summary | `python tools/analyze_storage.py --check` | [`data/storage/summary.json`](../data/storage/summary.json) is what the analyzer computes from [`data/storage/`](../data/storage/) |
| Guest RDMA summary | `python tools/analyze_rdma.py --check` | [`data/rdma/summary.json`](../data/rdma/summary.json) is what the analyzer computes from [`data/rdma/rdma2/`](../data/rdma/rdma2/) |
| Time and cost | `python tools/time_and_cost.py --check` | [`data/time_and_cost.json`](../data/time_and_cost.json) is what the stage times in the logs and the saved list prices give |
| Figures | `python tools/make_figures.py` | the charts in [`images/`](../images/) are drawn from the summaries; [`images/SOURCES.json`](../images/SOURCES.json) records their SHA-256 |

## Offline tests

[`tests/test_offline.py`](../tests/test_offline.py) uses the Python standard library only.

| Test class | What it checks |
|---|---|
| `AnalyzerTests` | the three analyzers reproduce their published JSON byte for byte |
| `ReaderLayoutTests` | the analyzers read a run in the layout that README steps 8 and 9 collect from the VMs: the storage results with `diag/` and a one-line Defender for Endpoint file give the published summary, a run without Defender for Endpoint counts as "before", and an RDMA run without failed attempts gives the same figures |
| `RunningExampleTests` | two values followed from the raw output to the page: the first RDMA write run, 36.88 Gb/s in `rdmaw1_r1.client.out`, whose three runs give the median 36.83; and the first BlobFuse2 big-file run, 256 × 2³⁰ bytes in its reader output, 6.485 GB/s |
| `EvidenceTests` | the 189 files listed in `data/rdma/rdma2/manifest.sha256`, written on the VM, have those hashes; every file listed in [`data/storage/PROJECTION.json`](../data/storage/PROJECTION.json) has its published hash; the icons match their ledger and the figures `images/SOURCES.json`; the storage run has 61 records and no failed run |
| `TemplateTests` | every parameter the templates use is declared; both NICs use API 2026-07-01 with `enableGuestRdma` and Accelerated Networking; the VM sizes and the image; `infra/cloud-init.yaml` is the VM's `customData`; AMLFS is Premium-500 with 12 TiB |
| `PageTests` | the English and Chinese pages have the same heading levels, both READMEs have six results, and every relative link and image resolves |
| `PrivacyTests` | no public IPv4 address, no concrete storage account name, no subscription path and no SSH public key in any file |

## How the storage numbers were measured

[`vm/bench.py`](../vm/bench.py) runs every storage test and writes one JSON line per run to `results.jsonl`. For each run it:

1. drops the page cache (`echo 3 > /proc/sys/vm/drop_caches`) and clears the Lustre lock cache, so every byte comes from storage;
2. samples `/proc/stat` for 3 seconds to get the idle load of the VM;
3. runs the test command and records its wall time and the busy CPU time of the whole VM (user, nice, system, irq, softirq and steal);
4. writes GB/s (10⁹ bytes per second) and the net core-seconds per GiB: busy time minus the idle load over the same time, divided by the GiB moved.

| Test | Command | GB/s from |
|---|---|---|
| T1 big files | [`vm/reader.py`](../vm/reader.py) `--threads 64` over 256 files of 1 GiB | the reader's own byte count and time |
| T2 small files | `reader.py --threads 64 --shuffle-seed <run>` over 50,000 files of 1 MiB | the reader's own byte count and time |
| T1 and T2 with azcopy | `azcopy copy <container>/big` or `/small` to local NVMe, then deleted | 256 GiB or 48.8 GiB over the wall time |
| T3 checkpoint save | `fio --rw=write --bs=16M --size=20G --numjobs=8 --ioengine=psync --end_fsync=1` | 160 GiB over the wall time |
| T3 upload | `azcopy copy` of the saved checkpoint from local NVMe to the `ckpt` container | 160 GiB over the wall time |
| T4 checkpoint restore | the same `fio` with `--rw=read` | 160 GiB over the wall time |
| T4 download | `azcopy copy` of the uploaded checkpoint to local NVMe | 160 GiB over the wall time |
| T5 C++ SDK | [`vm/blobbench/blobbench.cpp`](../vm/blobbench/blobbench.cpp) `--mode download` with 8 MiB chunks | the program's own byte count and time; it also reports its process CPU |

BlobFuse2 mounts with [`vm/bf2.yaml.tpl`](../vm/bf2.yaml.tpl) (block cache) or [`vm/bf2_fc.yaml.tpl`](../vm/bf2_fc.yaml.tpl) (file cache), and is unmounted after each run so that no cache survives. azcopy and BlobFuse2 sign in with the VM's managed identity. AMLFS is mounted with `noatime,flock`; its default layout puts the first 1 GiB of a file on one OST and the rest across all OSTs in 1 MiB stripes ([`data/storage/env/amlfs_layout.txt`](../data/storage/env/amlfs_layout.txt)).

A run counts as "before Defender for Endpoint" when it ended before `ActiveEnterTimestamp` of the `mdatp` service, as "after" when it started after it, and as "during" otherwise. The analyzer reads that time from [`data/storage/env/defender_mde_check.txt`](../data/storage/env/defender_mde_check.txt).

The CPU breakdown of result 5 comes from [`vm/diag.sh`](../vm/diag.sh): it runs `mpstat 1` and `pidstat -u 1` while each client reads, and the analyzer averages the seconds in which the VM was less than 90% idle. The first start of `diag.sh` was stopped after a few seconds, because the stopped file-cache test had left its mount and reader processes behind; its output was discarded and `diag.sh` was started again once no BlobFuse2 mount, reader or `mpstat` process was left.

## Guest RDMA tests

[`rdma/rdma_bench.sh`](../rdma/rdma_bench.sh) runs on vm-brdma and drives vm-brdma2 over SSH. For each test it starts the server side on vm-brdma2, starts `mpstat 1` on both VMs, runs the client on vm-brdma, then copies the server output and the `mpstat` file back. Busy cores are the `mpstat` average: vCPUs × (100 − idle − iowait) / 100.

- **Connection setup.** Every perftest command uses `-R`, which connects the queue pairs through `rdma_cm`. A first smoke test in which perftest exchanged the connection data over TCP instead of `rdma_cm` (`-x 1`) did not connect; its output was not kept. With `-R` the first smoke test worked.
- **Polling, not events.** The first script asked for `--use_event`, which this perftest build does not know; the second used `-e`, which perftest refuses for RDMA write (`Events feature not available on WRITE verb`) and, with a fixed duration, for send (`Duration mode doesn't work with events.`). Both sets of output are kept under `data/rdma/rdma2/raw/failed_first_try/` and `failed_events_mode/`. The bandwidth results come from the third script, in perftest's default polling mode, which keeps about one core busy on each side whatever the rate.
- **NFS.** vm-brdma exports a directory on its local NVMe with 8 files of 8 GiB, starts the NFS server's RDMA listener on port 20049, and vm-brdma2 mounts it once with `proto=rdma` and once with `proto=tcp,nconnect=16`; `fio` reads 1 MiB blocks with 8 jobs at queue depth 16 for 20 seconds. The RDMA mount failed in both attempts; the second attempt first installed `linux-modules-extra` on vm-brdma2 so that the `rpcrdma` module loads, and the kernel then logged `rpcrdma: 'frwr' mode is not supported by device roceP30832p0s0`.

## Changes from the scripts that ran

The scripts that ran are kept in the repository, either as published or with the change listed here. [`data/storage/PROJECTION.json`](../data/storage/PROJECTION.json) lists each published file with the SHA-256 of the file that ran and of the published file, and what was replaced.

| File | Change | Why |
|---|---|---|
| `vm/stage.sh`, `vm/post_reboot.sh`, `vm/diag.sh`, `vm/t2_filecache.py` | the storage account name, written in during the run, is an argument | the name belongs to the test subscription |
| `vm/stage.sh` | also writes `bf2_data_fc.yaml`, which was written by the same `sed` command typed before the file-cache test | one step fewer in the README |
| `infra/main.json`, `infra/vm2.json` | parameters in place of the region, the SSH address range, the SSH keys, the storage account name and the tags; the NSG rule is named `Allow-SSH-33901` | the templates were generated with these values; with the run's values put back, both give the templates that ran, apart from the tags and the rule name |
| `infra/cloud-init.yaml` | decoded from the template's `customData` | it is exactly what the VM received |
| `rdma/rdma_bench.sh` | joins the three scripts that ran (`data/rdma/rdma2/rdma2_bench.sh`, `_v2.sh`, `_v3.sh`): the socket and latency tests of the first, the RDMA bandwidth tests of the third without event mode, the NFS part of the second; it takes the second VM's IP as an argument and installs `qperf`, `iperf3` and `nfs-kernel-server` on vm-brdma, which were installed by hand before the first script | one script instead of three attempts. The joined script has not run as one piece |
| data files | the storage account name and the object ID of the Defender for Cloud service principal are replaced by `<storage-account>` and `<defender-for-cloud-service-principal>` | both identify the test subscription |

The README steps also differ from the run in two places: the private endpoint is created before the test data is generated, while in the run it was added after the first upload was refused (`vm/upload.sh` then repeated the upload through it), and the file-cache test runs 3 times, while in the run it ran once.

## What is where

| Path | Content |
|---|---|
| [`data/storage/results.jsonl`](../data/storage/results.jsonl) | one line per storage run: command, seconds, GB/s, CPU, tool output |
| [`data/storage/runs/`](../data/storage/runs/) | the full output of every storage run, one file per test, target and run |
| [`data/storage/cpu/`](../data/storage/cpu/) | `mpstat`, `pidstat` and the output of the CPU breakdown |
| [`data/storage/env/`](../data/storage/env/) | kernel, devices, Guest RDMA device, AMLFS layout, client versions, Defender for Endpoint status |
| [`data/storage/logs/`](../data/storage/logs/) | the logs of every setup and test script on the VM, and of the deployment |
| [`data/rdma/rdma2/`](../data/rdma/rdma2/) | the Guest RDMA run as the VM wrote it: `bench.log`, every client and server output, `mpstat` of both VMs, the three scripts, the device capabilities and `manifest.sha256` |
| [`data/prices/`](../data/prices/) | the list prices read from the Azure Retail Prices API |
| [`data/public_statements.json`](../data/public_statements.json) | Microsoft's statements quoted in result 1 and under Guest RDMA and Blob over RDMA in the README, with the date each page was read, and the searches behind result 1 |

## Observations that differ from the documentation or have no known cause

- **Defender for Endpoint arrived during the test.** Defender for Cloud installed the MDE.Linux extension without a request from the test, and Defender for Endpoint was active 24.1 minutes after the deployment started; the Blob paths then needed about three times the CPU per GiB. The test did not remove it again, so the cause is shown by time and by CPU, not by a controlled comparison.
- **NFS over RDMA did not mount**, although the Guest RDMA announcement names NFS as a supported kernel-mode use. The kernel log names the memory registration mode `frwr` as unsupported by the device.
- **BlobFuse2 read faster than the VM's network limit.** This agrees with the documentation: the limit applies to outbound traffic only.

## What has not been tested

- Blob over RDMA itself, for lack of access and of a client (result 1).
- GPU VMs; every figure comes from CPU VMs of the Dv6 and Ev6 series.
- Defender for Endpoint removed again after it was installed, or the Blob paths with Defender for Endpoint from the start of a run.
- A service endpoint instead of the private endpoint; Blob Storage tiers other than Hot, including the Turbo tier in preview.
- Several VMs reading AMLFS or Blob at the same time; AMLFS tiers other than Premium-500.
- BlobFuse2 settings other than the two configurations here; azcopy with a concurrency other than its default.
- RDMA read, VMs with a network limit above 41 Gb/s, and other kernels for NFS over RDMA.
- The README steps as a whole, in their order, and `rdma/rdma_bench.sh` as one script.
