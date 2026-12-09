# Azure Container Apps Sandboxes: Boot, Resume, Fork, Burst and Wake, Measured from the Caller's Side

[![Service](https://img.shields.io/badge/Azure%20Container%20Apps-Sandboxes-0078D4)](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)
[![Measured](https://img.shields.io/badge/measured-28%20Nov%202026%20%C2%B7%20East%20Asia-0078D4)](docs/RESULTS.md#test-setup)
[![Burst](https://img.shields.io/badge/burst-1%2C000%20sandboxes%20in%20one%20group-0078D4)](#result-4-1000-sandboxes-in-one-group-in-2968-s-set-by-the-request-pace)
[![Run it](https://img.shields.io/badge/run%20it-Python%203.13%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-22%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

An agent platform that gives every task its own sandbox makes its users wait in five places: for a new sandbox, for a stopped one to come back, for clones of a prepared one, for many sandboxes at once, and for an idle sandbox to answer a request. At Microsoft Ignite 2026, Microsoft said that Azure Container Apps Sandboxes boot in under a second, resume with their memory in under a second, fork a primed sandbox, burst to thousands per group and wake on network traffic.

<img src="images/official_docs_anatomy.png" width="900" alt="Official figure Anatomy of a sandbox. Portal, ACA CLI and SDKs reach a sandbox group through the control plane and the data plane. The group holds sandboxes that are Running or Stopped, for example a web app with an ingress port, an agent workspace with memory persisted, a multi-agent fan-out and a tool server forked from a snapshot, and thousands more per group. Shared resources: disk images, sandbox snapshots with memory and disk, data volumes, secrets, identity. An ingress proxy routes a port to one sandbox and wakes it on request; an egress proxy applies per-sandbox policies.">

What the figure shows: the parts of a sandbox group. At the top, the Portal, the `aca` CLI and the SDKs (control plane through ARM, and data plane) act on the group. The group holds the sandboxes, each Running or Stopped, and the examples carry their tier: a per-user web app preview on port 8080 behind the ingress (M, Running), a multi-agent fan-out (L, 2 cores, 4 GiB, Running), an agent workspace on port 8080 with its memory persisted (M, Stopped) and a tool server forked from a snapshot (S, Stopped), with the note "and thousands more per group". The group also holds the shared resources: disk images, sandbox snapshots of memory and disk, data volumes, secrets and a managed identity. On the left, the ingress proxy, off by default and opened per sandbox and per port with optional Entra ID authentication, takes traffic from the internet or a VNet to a sandbox and wakes a stopped sandbox on request. On the right, the egress proxy, on by default, applies per-sandbox policies such as a host allowlist, deny policies and credential injection to outbound traffic. It is Microsoft's figure "Anatomy of a sandbox" from the [Azure Container Apps Sandboxes documentation](https://sandboxes.azure.com/docs/sandboxes/).

What a sandbox group is: the "Anatomy of a sandbox" figure of the [official documentation](https://sandboxes.azure.com/docs/sandboxes/), shown whole and unchanged. A sandbox group is a regional Azure resource that holds the sandboxes; each sandbox is Running or Stopped; a snapshot keeps memory and disk; the ingress proxy routes one port of one sandbox to a public hostname and can wake that sandbox on request. This test used one group for the sandboxes under test and drove them through the SDK.

This test measured those five operations on 28 November 2026 in the East Asia region with the official Python SDK, from two places: a laptop in Beijing and a sandbox inside the region. It answers five questions:

1. How long from the create call until a new sandbox runs a command?
2. After a stop, does a sandbox come back with its running processes, and how fast?
3. How fast do sandboxes start from a memory snapshot, and do they carry the snapshot's processes?
4. How many sandboxes can one group start at once, and what sets the time that takes?
5. Does an HTTP request wake a stopped sandbox, and how long until it answers?

The answers are under [Results](#results), and each statement of Ignite 2026 stands next to its measurement in [Ignite 2026 Statements and What We Measured](#ignite-2026-statements-and-what-we-measured). Every measurement with its minimum, maximum and method is in [`docs/RESULTS.md`](docs/RESULTS.md). To measure your own subscription, follow the [Steps](#steps).

What this repository gives you, and who provides what:

| Part | Provided by | What it is |
|---|---|---|
| The sandbox service | Microsoft | Sandbox groups, sandboxes, snapshots, ports and the data-plane API with its limits. Generally available since Ignite 2026; the Python SDK `azure-containerapps-sandbox` 1.0.0b1 is still a preview |
| The measurement | This repository | [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) runs the five tests and writes one JSON line per step; [`scripts/inregion.py`](scripts/inregion.py) runs them from a sandbox in the region; [`scripts/build_results.py`](scripts/build_results.py) turns the records into numbers, tables and charts. Also the records of 28 November 2026 and 22 offline tests |
| A run in your subscription | You | A subscription and region, a resource group with two sandbox groups, the role `Container Apps SandboxGroup Data Owner`, core quota for the burst, and deleting what the run leaves |

Three things to know before you use a number:

- **The caller's clock includes the network.** One list call took 11 ms from inside the region and 136 ms from Beijing. The in-region numbers are what an agent platform running in the same Azure region would see.
- **One region, one subscription, one evening:** East Asia, 28 November 2026, 22:34 to 23:19 China time, public image `ubuntu`, tiers M (1 core, 2 GiB) and XS (0.25 core, 0.5 GiB). Ten runs per measurement and client, 25 clones for the second fork step, 1,000 sandboxes for the largest burst. Another region, image or hour can give other numbers.
- **The SDK is a preview:** `azure-containerapps-sandbox` 1.0.0b1 calls data-plane API version 2026-09-01-preview. The whole run cost about $1.7 at list price, an estimate that [`docs/RESULTS.md`](docs/RESULTS.md#cost) explains.

## Results

Five results, medians from the client in East Asia unless a result says otherwise:

1. [A new sandbox is already Running when the create call returns, after 0.82 s](#result-1-a-new-sandbox-is-running-when-the-create-call-returns-082-s). Its first command finished 0.92 s after the call started; 7 of 10 create calls returned within 1 s. From Beijing: 0.88 s, 1.23 s and 8 of 10.
2. [A stop in Memory mode keeps the processes, and resume takes 0.39 s](#result-2-memory-mode-keeps-the-processes-resume-in-039-s). Same boot ID and same running process after 10 of 10 resumes from each client, all under 1 s. Disk mode resumes in 0.76 s but restarts the guest: files stay, processes do not.
3. [25 sandboxes from one memory snapshot take 0.52 s per create call](#result-3-25-clones-of-a-memory-snapshot-052-s-each-with-the-source-process-running), and every clone runs the source's process. On 28 November the first fan-out from Beijing took 3.58 s per clone and the in-region run did not show this delay; when the steps were run again on 29 November, the first fan-out after a new snapshot was much slower than the second from both clients.
4. [1,000 sandboxes in one group are all Running 29.68 s after the first request](#result-4-1000-sandboxes-in-one-group-in-2968-s-set-by-the-request-pace), with 0 failures and 0 HTTP 429. Each create call took 0.76 s; the total is set by the pace of 35 requests per second that this test chose under the limit of 3,000 per minute.
5. [An HTTP request to a stopped sandbox is answered after 0.81 s](#result-5-an-http-request-wakes-a-stopped-sandbox-in-081-s) from Beijing, 10 of 10 with HTTP status 200, by the same server process that ran before the stop.

Where they come from: the 28 November 2026 run in East Asia, recorded in [`results/raw/`](results/raw/) and summarized in [`results/summary.json`](results/summary.json) and [`results/tables_en.md`](results/tables_en.md); Microsoft's claims, limits and prices are kept in [`results/official_facts.json`](results/official_facts.json), and every picture's source and SHA-256 are in [`images/SOURCES.json`](images/SOURCES.json). Every measurement with its minimum, maximum, P90, P99, run parameters and cost estimate is in [`docs/RESULTS.md`](docs/RESULTS.md); running the offline tests and rebuilding the tables and charts are in [`docs/TESTING.md`](docs/TESTING.md); for a comparison of Azure's five ways to host an agent sandbox, measured in East US 2, see [`Agents/Azure-Agent-Sandbox-Hosting`](../Azure-Agent-Sandbox-Hosting/).

<img src="images/test-topology-en.png" width="900" alt="Test setup. Client 1, a laptop in Beijing with Python 3.13 and SDK 1.0.0b1 signed in with Azure CLI, one list call 136 ms, sends SDK calls over HTTPS to the ACA Sandboxes data plane in East Asia, management.eastasia.azuredevcompute.io, API version 2026-09-01-preview. Client 2, an orchestrator sandbox in its own sandbox group with image python-3.14, 1 core and 2 GiB, uses its system-assigned managed identity, which holds SandboxGroup Data Owner on the test group; one list call 11 ms. The data plane creates, stops and resumes sandboxes in the sandbox group under test: tier M sandboxes from the public image ubuntu for new sandbox, stop and resume, fork and wake; tier XS sandboxes for the burst of 10, 100 and 1,000, paced at 35 create requests per second. The wake test goes from the laptop over HTTPS to the ingress proxy, port 8080, activation OnDemand. Clock: time.perf_counter in the client process, from just before the call to the call's return, the first get that reports Running, the first exec or the HTTP response headers.">

How the test ran: the same script, [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py), ran on the laptop and inside an orchestrator sandbox in the same region (the "sandbox inception" pattern of [Azure-Samples/azure-container-apps-sandboxes](https://github.com/Azure-Samples/azure-container-apps-sandboxes/tree/main/python/samples/04-swarms)). Both called the same sandbox group through the same data-plane endpoint; only the network distance differs. The burst ran only from inside the region, the wake test only from the laptop. An original explanatory diagram, not an official Microsoft figure.

How each clock is timed: every clock is `time.perf_counter()` in the client process, and `get()` was polled every 0.1 s, so a state change is known to within one poll.

| Measurement | Clock starts | Clock stops | Code in [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) |
|---|---|---|---|
| New sandbox: create call | just before `create_sandbox()` | the call returns | `t_boot` |
| New sandbox: first command | just before `create_sandbox()` | the first `exec()` returns | `t_boot` |
| Stop | just before `stop()` | the first `get()` that reports Stopped | `t_suspend` |
| Resume | just before `resume()` | the first `get()` that reports Running, or the first `exec()` returns | `t_suspend` |
| Fork and burst: create call per sandbox | just before that sandbox's `create_sandbox()` | that call returns | `_create_many` |
| Fork: all clones ran a command; burst: all Running | just before the first create request | the last `exec()` returns; the last create call returns | `_fork`, `_burst` |
| Wake | just before the HTTP GET | the response headers arrive | `http_get` in `t_wake` |

<img src="images/time-to-ready-en.png" width="900" alt="Dot chart, seconds from 0 to 4, one row per measurement, orange dots for the client in Beijing and blue dots for the client in East Asia, a black bar at each median and a dashed line at 1 second. Medians: new sandbox create call 0.88 and 0.82; create to first command 1.23 and 0.92; Memory-mode resume to Running 0.58 and 0.39; Memory-mode resume to first command 0.76 and 0.44; Disk-mode resume to Running 0.97 and 0.76; fork 10 clones 3.58 from Beijing and 0.62 in East Asia; fork 25 clones 0.54 and 0.52; burst of 1,000, create call each, 0.76 in East Asia; wake on HTTP 0.81 from Beijing.">

Each dot is one measurement, the black bar is the median and the dashed line marks 1 second. The same values as a table (median, minimum to maximum in brackets):

| Measurement (median, min–max in brackets) | Client in Beijing (laptop) | Client in East Asia (a sandbox) | Runs (laptop + East Asia) |
|---|---|---|---|
| New: create call returns (sandbox already Running) | 0.88 s (0.81–1.16) | 0.82 s (0.72–1.47) | 10 + 10 |
| New: create → first command done | 1.23 s (1.13–1.50) | 0.92 s (0.81–1.56) | 10 + 10 |
| Resume, Memory mode → Running | 0.58 s (0.54–0.87) | 0.39 s (0.33–0.46) | 10 + 10 |
| Resume, Memory mode → first command | 0.76 s (0.72–1.06) | 0.44 s (0.38–0.54) | 10 + 10 |
| Stop, Memory mode (memory + disk snapshot) | 1.75 s (1.62–3.22) | 1.44 s (1.38–2.46) | 10 + 10 |
| Resume, Disk mode → Running (guest reboots) | 0.97 s (0.91–0.99) | 0.76 s (0.71–0.83) | 10 + 10 |
| Fork 10 from one snapshot (first restore after the snapshot): create call each | 3.58 s (3.43–3.76) | 0.62 s (0.38–1.45) | 10 + 10 |
| Fork 25 from the same snapshot: create call each | 0.54 s (0.41–1.54) | 0.52 s (0.31–1.67) | 25 + 25 |
| HTTP request to a stopped sandbox → response | 0.81 s (0.66–1.33) | not measured | 10 + 0 |

### Result 1: A new sandbox is Running when the create call returns, 0.82 s

**Question.** How long from the create call until a new sandbox runs a command?

**Input.** Ten times per client, one after the other, 2 s apart: create a sandbox from the public image `ubuntu` in tier M, poll `get()` every 0.1 s until it reports Running, run one shell command, then delete it ([`t_boot`](scripts/aca_sbx_perf.py)):

```python
sb = c.create_sandbox(disk="ubuntu", cpu="1000m", memory="2048Mi", auto_suspend_seconds=60, labels=...)
# then sb.get() every 0.1 s until state == "Running", then:
sb.exec("u=$(cut -d' ' -f1 /proc/uptime); b=$(cat /proc/sys/kernel/random/boot_id); ...")
```

**Result.**

| New sandbox, tier M | Client in Beijing (laptop) | Client in East Asia (a sandbox) |
|---|---|---|
| Create call returned (median) | 0.88 s | 0.82 s |
| Create calls that returned within 1 s | 8/10 | 7/10 |
| First `get()` after the call already said Running | 10 of 10 | 10 of 10 |
| First command finished, counted from the create call (median) | 1.23 s | 0.92 s |
| One more `exec` on the running sandbox (median of 30) | 163.6 ms | 39.4 ms |
| `/proc/uptime` in the guest at the first command (median) | 0.83 s | 0.64 s |
| Different boot IDs among the 10 sandboxes | 10 | 10 |

**What it means.** The create call returns once the sandbox runs: no client needs a polling loop to wait for it. From inside the region a sandbox runs its first command 0.92 s after the request; most of the difference to the laptop is the network, since one `exec` round trip costs 163.6 ms from Beijing and 39.4 ms in the region. Every sandbox had its own boot ID, and its kernel had been up for 0.64 s when the first command ran: each create call booted a new guest. Microsoft's "under a second" holds for the median of the create call from both places; 3 of 10 in-region calls took longer, the slowest 1.47 s.

**Records.** [`results/raw/boot_laptop.jsonl`](results/raw/boot_laptop.jsonl) and [`boot_inregion.jsonl`](results/raw/boot_inregion.jsonl), one `sample` line per sandbox; every value with its range in [`docs/RESULTS.md`](docs/RESULTS.md#result-1-new-sandbox).

### Result 2: Memory mode keeps the processes, resume in 0.39 s

<img src="images/official_docs_lifecycle.png" width="900" alt="Official figure Lifecycle at a glance. Create leads to Running. Idle timeout or stop command takes Running to Stopped, marked stopping and snapshotting. Network traffic or start command takes Stopped back to Running, marked resuming. An auto-delete policy takes Stopped to Delete. Running and Stopped sit inside a ring labelled Lifecycle policy.">

How the documentation describes stop and resume: "Lifecycle at a glance" from the [official lifecycle page](https://sandboxes.azure.com/docs/sandboxes/sandbox/lifecycle), shown whole and unchanged. The page says that a stopping sandbox "snapshots disk and memory (optional)" and that "While resuming it returns to running state under a second". The SDK names the two choices `Memory`, which keeps memory and disk, and `Disk`, which keeps only the disk.

<img src="images/official_BRK448_counter_demo.png" width="900" alt="Frame of the BRK448 demo at 00:24:30: a web page titled The Matrix with 25 tiles, each showing the running count of one sandbox. In the demo the presenter stops the sandboxes and starts them again.">

Microsoft's own demonstration: in the Ignite 2026 session BRK448 ([session page](https://ignite.microsoft.com/en-US/sessions/BRK448), recording at 00:24:30), 25 sandboxes each run a counter; after stop and start "they will automatically pick up where you left it off". This test repeated that idea with a counter that keeps its value only in RAM.

**Question.** After a stop, does the sandbox come back with its running processes, and how fast?

**Input.** For each mode, one tier M sandbox from `ubuntu` with `auto_suspend_mode` set to `Memory` or `Disk`. A counter process adds 1 to a number in `/dev/shm` (RAM) 10 times per second, and a marker file is written to the home directory on disk. Then 10 cycles: read the guest state, `stop()`, wait until Stopped, wait 2 s, `resume()`, wait until Running, read the guest state again ([`t_suspend`](scripts/aca_sbx_perf.py)).

**Result.**

| 10 cycles per client | Memory mode, Beijing | Memory mode, East Asia | Disk mode, Beijing | Disk mode, East Asia |
|---|---|---|---|---|
| Resume → Running (median) | 0.58 s | 0.39 s | 0.97 s | 0.76 s |
| Resume → first command done (median) | 0.76 s | 0.44 s | 1.16 s | 0.82 s |
| Resumes that reached Running within 1 s | 10/10 | 10/10 | 10/10 | 10/10 |
| Stop → Stopped (median) | 1.75 s | 1.44 s | 0.94 s | 0.78 s |
| Same boot ID after resume | 10/10 | 10/10 | 0/10 | 0/10 |
| Counter process still running | 10/10 | 10/10 | 0/10 | 0/10 |
| Marker file on disk kept | 10/10 | 10/10 | 10/10 | 10/10 |
| Counter gain from before the stop to after the resume | 5 to 6 | 2 to 3 | process gone | process gone |

**What it means.** Memory mode freezes the whole guest and resumes it: the same kernel (boot ID), the same process ID, the counter where it stopped. A cycle took 3.95 s of wall time in the region (4.55 s from Beijing, medians), yet the counter, which adds 10 per second while it runs, gained only 2 to 6, and the guest's own clock moved 0.27 s (0.58 s): the process did not run while the sandbox was stopped. Resume took 0.39 s from inside the region, under Microsoft's "under a second" in all 20 resumes. The stop takes longer in Memory mode, 1.44 s against 0.78 s, because it writes the memory snapshot. Disk mode also resumes within 1 s, but the guest boots again (`/proc/uptime` 0.55 s after resume): an agent keeps its files but must restart its processes.

**Records.** [`results/raw/suspend_laptop.jsonl`](results/raw/suspend_laptop.jsonl) and [`suspend_inregion.jsonl`](results/raw/suspend_inregion.jsonl), one `cycle` line per stop and resume; [`docs/RESULTS.md`](docs/RESULTS.md#result-2-stop-and-resume).

### Result 3: 25 clones of a memory snapshot, 0.52 s each, with the source process running

**Question.** How fast do sandboxes start from a memory snapshot, and do they carry the snapshot's processes?

**Input.** One tier M source sandbox runs the RAM counter; `create_snapshot()` takes a 56 MB snapshot while the source keeps running. Then 10 clones at once, deleted, then 25 clones at once from the same snapshot, created with the asynchronous client at 35 requests per second ([`_fork`](scripts/aca_sbx_perf.py)):

```python
snap = src.create_snapshot(name="<run>-fork")
await ac.create_sandbox(snapshot_id=snap_id, disk=None, auto_suspend_seconds=120)   # once per clone, concurrently
```

**Result.**

| Clones from one snapshot | Fork 10, Beijing | Fork 10, East Asia | Fork 25, Beijing | Fork 25, East Asia |
|---|---|---|---|---|
| Create call per clone (median) | 3.58 s | 0.62 s | 0.54 s | 0.52 s |
| Create calls that returned within 1 s | 0/10 | 6/10 | 23/25 | 18/25 |
| All clones had run a command after | 4.32 s | 1.56 s | 2.72 s | 2.09 s |
| Same boot ID as the source | 10/10 | 10/10 | 25/25 | 25/25 |
| Source's counter process running in the clone | 10/10 | 10/10 | 25/25 | 25/25 |

**What it means.** Every clone is a copy of the running source: the same boot ID, the counter process alive and counting on from the value it had in the source. The source counter read 39 (Beijing run) and 36 (East Asia run) just before the snapshot; the clones read 39 to 63 when first checked, not a count restarted from 1. Twenty-five clones came up with a median create call of 0.52 s, all of them running a command 2.09 s after the first request. The first fan-out from the laptop, started 0.98 s after the snapshot step, took 3.43 to 3.76 s per clone; the 25 clones from the same snapshot, started 6.4 s after it, took 0.54 s. The in-region fan-out started even sooner after its own snapshot, 0.23 s, and took 0.62 s, so starting right after a snapshot does not by itself cause the delay. The documentation notes that "A restore needs a short warm-up"; on 28 November the delay happened once, and the 28 November 2026 run cannot say where it came from. When the steps were replayed on 29 November, the first fan-out after the new snapshot was again much slower than the second, this time from both clients, so plan for a slow first restore after a new snapshot; the replay's records are not part of this repository.

**Records.** [`results/raw/fork_laptop.jsonl`](results/raw/fork_laptop.jsonl) and [`fork_inregion.jsonl`](results/raw/fork_inregion.jsonl), one row per clone in the lines `fork10_result` and `fork25_result`; [`docs/RESULTS.md`](docs/RESULTS.md#result-3-fork-from-a-memory-snapshot).

### Result 4: 1,000 sandboxes in one group in 29.68 s, set by the request pace

**Question.** How many sandboxes can one group start at once, and what sets the time that takes?

**Input.** From the orchestrator sandbox in the region: 10, then 100, then 1,000 tier XS sandboxes (0.25 core, 0.5 GiB) from `ubuntu` in the same group, created with the asynchronous client at 35 create requests per second and at most 64 open requests; a list call checks that all are Running, 10 randomly chosen sandboxes run a command, then all are deleted ([`_burst`](scripts/aca_sbx_perf.py)). The documented limit is 3,000 requests per minute per region and subscription, that is 50 per second; 35 per second left room for the list and exec calls.

<img src="images/burst-1000-en.png" width="900" alt="Left: two step lines over the seconds since the first create request. Grey: create requests sent, rising evenly at 35 per second to 1,000 at about 28.5 s. Blue: sandboxes Running, that is create calls returned, following the grey line about 0.8 s behind, all 1,000 Running at 29.7 s. Right: histogram of the create call time per sandbox, most between 0.65 and 1.0 s, median 0.76 s, a tail to 1.8 s.">

Left: requests sent (grey) and sandboxes Running (blue) over time; the blue line follows the grey one by about 0.8 s from the first to the last sandbox. Right: how long each of the 1,000 create calls took.

| Burst (client in East Asia, tier XS) | Burst size: 10 | Burst size: 100 | Burst size: 1,000 |
|---|---|---|---|
| All Running after | 1.05 s | 4.02 s | 29.68 s |
| Create call per sandbox (median) | 0.79 s | 0.77 s | 0.76 s |
| Returned within 1 s | 10/10 | 92/100 | 889/1000 |
| All create requests sent within | 0.3 s | 2.8 s | 28.5 s |
| Failed / HTTP 429 retries | 0 / 0 | 0 / 0 | 0 / 0 |
| Delete all took | 2.0 s | 3.3 s | 29.0 s |

<img src="images/portal_burst_metrics.png" width="900" alt="Azure Container Apps Sandboxes portal, overview of the sandbox group sbg-perf-1128 in eastasia. Counters read 500 total sandboxes, 500 running, 0 not running. Runtime metrics from Azure Monitor for the last hour: Running Cores, maximum per interval 250 cores, a step up at about 23:13; Running Memory, maximum per interval 500 GiB, the same step.">

The product's view of the same burst: the group's overview page in the [Azure Container Apps Sandboxes portal](https://sandboxes.azure.com/), with runtime metrics from Azure Monitor. The peak of 250 running cores and 500 GiB is 1,000 sandboxes × 0.25 core and × 0.5 GiB. The counters at the top read 500 because the page was loaded at about 23:16 ([`images/SOURCES.json`](images/SOURCES.json)), while the 1,000 sandboxes were being deleted; the 28 November 2026 run did not establish why the page showed 500 rather than the live count. The picture is cropped to the page; the browser's address bar, which holds the subscription ID, is cut off.

**What it means.** The group took 1,000 sandboxes without a failure or a throttled request, and the per-sandbox create call stayed at 0.76 s from the first to the last: the median of the first 100 calls was 774.9 ms, of the last 100 749.2 ms. The 29.68 s total is the time it took to send 1,000 requests at 35 per second, 28.5 s, plus one create call; the service did not slow down as the group filled. A faster pace is bounded by the API limit of 50 requests per second, which this test did not try to reach. The burst needed 250 cores; the default quota is 300 cores per region and subscription, so a larger burst of XS sandboxes, or 1,000 of a bigger tier, needs a quota increase first (this subscription had 2,000).

**Records.** [`results/raw/burst1000_inregion_per_sandbox.json`](results/raw/burst1000_inregion_per_sandbox.json), one entry per sandbox with its request and return time, and [`burst_inregion.jsonl`](results/raw/burst_inregion.jsonl); [`docs/RESULTS.md`](docs/RESULTS.md#result-4-burst-in-one-group).

### Result 5: An HTTP request wakes a stopped sandbox in 0.81 s

**Question.** Does an HTTP request wake a stopped sandbox, and how long until it answers?

**Input.** One tier M sandbox from `ubuntu` runs a small Python HTTP server on port 8080 that returns its process ID, boot ID and the RAM counter. The port is published with activation mode `OnDemand` and anonymous access. Ten cycles from the laptop: `stop()`, wait until Stopped, wait 3 s, check that the state is still Stopped, then one HTTP GET to the port's public address ([`t_wake`](scripts/aca_sbx_perf.py)):

```python
port = AddPortRequest(port=8080, auth=PortAuthConfig(anonymous=True), activation_mode="OnDemand")
sb = c.create_sandbox(disk="ubuntu", cpu="1000m", memory="2048Mi", auto_suspend_seconds=3600, ports=[port], labels=...)
# https://<sandbox-id>--8080.eastasia.adcproxy.io
```

**Result.**

| Wake on HTTP, client in Beijing | Value |
|---|---|
| State just before the request | Stopped in 10/10 |
| Request → response headers (median, min–max) | 0.81 s (0.66–1.33) |
| HTTP status 200 | 10/10 |
| Same server process and same boot ID as before the stop | 10/10 and 10/10 |
| The same request while the sandbox was Running (median of 3) | 425.9 ms |

**What it means.** A stopped sandbox needs no start call: the first HTTP request wakes it, and the server process that ran before the stop answers after 0.81 s, against 425.9 ms for the same request to the running sandbox from the same laptop. The port was public without authentication for the 10 cycles of the test; the server returned only the counter, process ID, boot ID and uptime, and the sandbox was deleted afterwards. For a real service, use the port's Microsoft Entra ID authentication described in the [ports documentation](https://sandboxes.azure.com/docs/sandboxes/sandbox/ports).

**Records.** [`results/raw/wake_laptop.jsonl`](results/raw/wake_laptop.jsonl), one `cycle` line per stop and HTTP request; [`docs/RESULTS.md`](docs/RESULTS.md#result-5-wake-on-an-http-request).

### What the test does not cover

- **Work inside the sandbox:** CPU, disk and network throughput, larger tiers, custom disk images and volumes.
- **Other paths and places:** the portal and `aca` CLI as callers, other regions, a VNet-joined group, private endpoints, egress policies.
- **Time:** one evening; no load held for hours. The burst ran once per size. The replay of the steps on 29 November checked the path and is not a second measurement; apart from the observation under Result 3 and the step times under Steps, its numbers are not published.
- **Cost:** the $1.7 is an estimate from list prices; Cost Management had not reported the run when this was written.
- **An observation the 28 November 2026 run did not investigate:** clones made from a snapshot reported an auto-suspend time of 300 s although 120 s was requested ([`docs/RESULTS.md`](docs/RESULTS.md#other-observations)).

### Files in this repository

| Path | What it holds |
|---|---|
| [`scripts/aca_sbx_perf.py`](scripts/aca_sbx_perf.py) | The measurement: `images`, `boot`, `suspend`, `fork`, `burst`, `wake`, `cleanup`; one JSON line per step |
| [`scripts/inregion.py`](scripts/inregion.py) | Runs the same measurement inside an orchestrator sandbox in the region and copies the records back |
| [`scripts/build_results.py`](scripts/build_results.py) | Builds `results/summary.json`, the tables and the charts from the published records; checks a new run's records and builds that run's own report |
| [`results/raw/`](results/raw/) | The records of the 28 November 2026 run, sandbox and boot IDs shortened to 8 hex digits |
| [`results/summary.json`](results/summary.json), [`results/tables_en.md`](results/tables_en.md) | Every number on this page |
| [`results/official_facts.json`](results/official_facts.json) | Microsoft's claims, limits and prices that this page quotes, with links |
| [`tests/test_offline.py`](tests/test_offline.py) | Offline tests: parsing, statistics, records and pages agree; a new run gets its own report and records of two runs are refused |
| [`requirements.txt`](requirements.txt) | The Python packages and their pinned versions: the SDK, Azure Identity and aiohttp for the measurement, matplotlib and NumPy for the charts |
| [`NOTICE.md`](NOTICE.md) | Where the data, the four Microsoft pictures, the portal capture and the quotations come from, and on what terms they are shown |

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| New sandbox (`boot`): 10 sandboxes one after the other, per client | Clients: the laptop in Beijing (Windows 11 on Arm) and the orchestrator sandbox in East Asia; sandboxes: tier M (1 core, 2 GiB, 20 GiB disk) in East Asia | 44.9 s from the laptop, 34.1 s in the region | Tier M: 0.00003 USD per sandbox-second, that is 0.108 USD per sandbox-hour |
| Stop and resume (`suspend`): 10 cycles in Memory mode and 10 in Disk mode, per client | Both clients; one tier M sandbox per mode | 155.1 s from the laptop, 136.1 s in the region | Tier M, as above |
| Fork (`fork`): 10 and then 25 clones of one memory snapshot, per client | Both clients; a tier M source and its clones | 19.2 s from the laptop, 13.7 s in the region | Tier M, as above, for the source and for each clone |
| Wake on HTTP (`wake`): 10 cycles | The laptop; one tier M sandbox | 95.3 s | Tier M, as above |
| Burst (`burst`): 10, then 100, then 1,000 sandboxes | The orchestrator sandbox; tier XS (0.25 core, 0.5 GiB, 5 GiB disk) | 255.2 s, including the 180 s for which the 1,000 sandboxes were kept for the portal | About 1.58 USD for the burst of 1,000; tier XS: 0.0000075 USD per sandbox-second, that is 0.027 USD per sandbox-hour |
| Orchestrator sandbox, client 2 | Its own sandbox group; image `python-3.14`, 1 core and 2 GiB, Intel Xeon Platinum 8370C | 5.64 s to create; how long it ran was not recorded | 1 core and 2 GiB, the same rate as tier M: 0.108 USD per hour |
| Whole run, all stages above | East Asia, both clients | 22:34 to 23:19 China time, 45 minutes | About 1.7 USD: 1.58 USD for the burst of 1,000 and about 0.12 USD for the other tests and the orchestrator |
| Offline tests of step 1 | Your PC; measured on Windows with Python 3.13.17 on 8 December 2026 | Under 3 seconds: `Ran 22 tests`, `OK (skipped=1)` | No Azure charge |

Where these come from: each stage time is the difference between the timestamps of the first and the last line of the test's record in [`results/raw/`](results/raw/): [`boot_laptop.jsonl`](results/raw/boot_laptop.jsonl), [`suspend_laptop.jsonl`](results/raw/suspend_laptop.jsonl), [`fork_laptop.jsonl`](results/raw/fork_laptop.jsonl) and [`wake_laptop.jsonl`](results/raw/wake_laptop.jsonl) for the laptop, [`boot_inregion.jsonl`](results/raw/boot_inregion.jsonl), [`suspend_inregion.jsonl`](results/raw/suspend_inregion.jsonl), [`fork_inregion.jsonl`](results/raw/fork_inregion.jsonl) and [`burst_inregion.jsonl`](results/raw/burst_inregion.jsonl) for the region; the token fetch before the first line and the gaps between the tests are not in them. The orchestrator's create time is under [Other observations](docs/RESULTS.md#other-observations) and the run's window under [Test setup](docs/RESULTS.md#test-setup) in `docs/RESULTS.md`. The prices are the pay-per-second list prices that [`results/official_facts.json`](results/official_facts.json) records from the [Container Apps pricing page](https://azure.microsoft.com/en-us/pricing/details/container-apps/) on 28 November 2026: 0.000024 USD per vCPU-second and 0.000003 USD per GiB-second. The 1.58, 0.12 and 1.7 USD are the estimates that [`docs/RESULTS.md`](docs/RESULTS.md#cost) explains, not amounts from Cost Management, which had not reported the run. Not included: snapshot storage, to be charged at Premium Blob ZRS rates; network traffic; the replay of 29 November; and what the records do not cover, such as setting up the orchestrator. Run as the [Steps](#steps) describe, without the 180 s for the portal, the same estimate gives about 0.35 USD.

## Ignite 2026 Statements and What We Measured

<img src="images/official_BRK448_ga_slide.png" width="900" alt="Microsoft slide from the Ignite 2026 session BRK448, titled Azure Container Apps Sandboxes, Generally Available. Three columns: Secure microVMs, hardware-isolated, networking, identity; Short-lived and long running agentic workloads with context preserved; Run ultrafast bursty executions with no idle compute cost.">

What Microsoft announced: slide 8 of the public deck of the Ignite 2026 session BRK448, "Run secure agent loops in production with isolated sandboxes at scale", as it appears at 00:03:42 of the recording, shown whole and unchanged ([session page](https://ignite.microsoft.com/en-US/sessions/BRK448) with the recording and the slides; [recording](https://medius.microsoft.com/Embed/video-nc/d8734a1a-bcf5-4871-ab79-ddfed898b641)). The two claims this test checks are on it: workloads "with context preserved" (results 2 and 3) and "ultrafast bursty executions with no idle compute cost" (results 1, 4 and 5). The table puts each written statement next to what the 28 November 2026 run measured.

| Statement (source) | Measured on 28 November 2026 | Holds here? |
|---|---|---|
| "Sandboxes boot from cached images in under a second" ([Learn: sandboxes overview](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)) | The create call returned with the sandbox Running after 0.82 s in the region and 0.88 s from Beijing (medians); 7/10 and 8/10 calls within 1 s, the slowest 1.47 s ([Result 1](#result-1-a-new-sandbox-is-running-when-the-create-call-returns-082-s)) | Yes for the median, not for every call |
| "and resume from snapshots even faster" (same page) | Resume in Memory mode reached Running after 0.39 s in the region, against 0.82 s for a new sandbox ([Result 2](#result-2-memory-mode-keeps-the-processes-resume-in-039-s)) | Yes |
| "suspended with its full memory and disk state snapshotted, and resumes in under a second" ([Tech Community, 17 November 2026](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/what-s-new-in-azure-container-apps-at-ignite-26/ba-p/4573042)) | Memory mode: 10/10 resumes within 1 s from each client, with the same boot ID and the same process in 10/10 ([Result 2](#result-2-memory-mode-keeps-the-processes-resume-in-039-s)) | Yes in Memory mode; Disk mode keeps the files but restarts the guest |
| "Fork a primed sandbox into many replicas, restoring full memory and disk in under a second" ([Sandboxes documentation](https://sandboxes.azure.com/docs/sandboxes)) | 25 clones at 0.52 s per create call (median), 18/25 within 1 s; the source's process ran in 25/25 ([Result 3](#result-3-25-clones-of-a-memory-snapshot-052-s-each-with-the-source-process-running)) | Yes for the median; the first fan-out from Beijing took 3.58 s per clone. The [snapshots page](https://sandboxes.azure.com/docs/sandboxes/snapshots) notes "A restore needs a short warm-up"; the 28 November 2026 run cannot say whether that was the cause |
| "a single sandbox group can burst to thousands of concurrent sandboxes" ([Tech Community, 17 November 2026](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/what-s-new-in-azure-container-apps-at-ignite-26/ba-p/4573042)) | 1,000 sandboxes all Running after 29.68 s, 0 failed, 0 HTTP 429 ([Result 4](#result-4-1000-sandboxes-in-one-group-in-2968-s-set-by-the-request-pace)) | Yes for 1,000; more was not tried |
| "It can resume on a start command or automatically on arriving network traffic" ([GA announcement](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/azure-container-apps-sandboxes-now-generally-available/ba-p/4559125)) | 10/10 HTTP requests to a stopped sandbox were answered, after 0.81 s (median), by the server process that ran before the stop ([Result 5](#result-5-an-http-request-wakes-a-stopped-sandbox-in-081-s)) | Yes |
| "Stopped sandboxes incur no compute charges" ([Learn: sandboxes overview](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)) | Not measured: Cost Management had not reported the run when this was written | Not tested |

The statements, their sources and the day they were read are kept in [`results/official_facts.json`](results/official_facts.json).

## Steps

Measure your own subscription. Each step names where it runs and what you should see.

**Execution boundary:** on 29 November 2026 the steps were run again with the run tag `replay1129`, from a Windows 11 laptop in Beijing, against the resource group and sandbox groups of 28 November. What ran as written and ended as its Expected line says: `python -m venv`, `Activate.ps1` and the two checks of step 1, `az account set` and the quota query of step 2, all of step 3, the `inregion.py` commands of step 4, step 5 and both cleanups of step 6. Three differences: `pip install -r requirements.txt` stopped at the company's package mirror, which lacks `azure-containerapps-sandbox` 1.0.0b1, and `pip` on that laptop could not download from PyPI either, so the wheel was installed from a local folder as described under [If a step stops](#if-a-step-stops); the burst ran with `--extra "--sizes 10 100"`, so it stopped at 100 sandboxes; the code was a copy of this folder, and the `git clone` and `sparse-checkout` of step 1 were run from GitHub separately. Not run again: the installation of the Azure CLI and the `aca` CLI (both were already installed), `az login` (an existing sign-in was used), `az group create`, the `aca sandboxgroup` commands of steps 2 and 4 (the groups and the role existed) and `az group delete` (the resource group is kept). The replay checked that the path works and gave the times in the table below; its measurements are not published.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Your PC | Get the code, Python 3.13 or later, the SDK, the `aca` CLI, and run the offline tests | `git sparse-checkout`, `pip install -r requirements.txt`, `python -m unittest discover -s tests -v` | About a minute, plus the `pip` download |
| 2 | Your PC | Sign in, create a resource group and a sandbox group | `az login`, `az group create`, `aca sandboxgroup create` | Under half a minute after sign-in |
| 3 | Your PC | Measure from your PC: new sandbox, stop and resume, fork, wake | `python scripts/aca_sbx_perf.py boot` and the others | 6 to 7 minutes |
| 4 | Your PC and the region | Optional: measure from inside the region, including the burst | `aca sandboxgroup identity assign`, `aca sandboxgroup role create`, `python scripts/inregion.py` | About 7 minutes |
| 5 | Your PC | Build your run's own tables and charts | `python scripts/build_results.py import`, then `build --records ... --out ...` | Under 3 seconds |
| 6 | Your PC | Delete what the test created | `python scripts/aca_sbx_perf.py cleanup`, `az group delete` | About 3 minutes, plus `az group delete` |

Times come from the replay of 29 November; step 2, the `aca` commands of step 4 and the burst of 1,000 from the run of 28 November, the burst without the 180 s it was kept for the portal. Sign-in, a `pip` download from PyPI and `az group delete` were not timed. Step 5 was timed on 9 December 2026, on copies of the published records ([`docs/TESTING.md`](docs/TESTING.md#check-a-fresh-run)); no file in this repository records the other step times, so read them as estimates for a first run, not as measurements. The commands are for PowerShell 7 on Windows, the only shell they were run in; bash and other systems need their own syntax for the variables, arrays, loops, the virtual environment and the paths.

**Prerequisites.** Git 2.25 or later (for `sparse-checkout`), Python 3.13 or later, the [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) and the `aca` CLI from the [CLI quickstart](https://sandboxes.azure.com/docs/sandboxes/quickstart/setup-cli). Check them with `git --version`, `python --version`, `az version` and `aca --version`; both runs used `aca` 1.0.0-preview.5, and the replay of 29 November used Git 2.56.1, Python 3.13.15 and Azure CLI 2.93.0. An Azure subscription in which you may create a resource group and sandbox groups and assign roles on them: Owner, or Contributor together with User Access Administrator or Role Based Access Control Administrator. `aca sandboxgroup create` gives the signed-in user `Container Apps SandboxGroup Data Owner` on the new group, and `role create` in step 4 gives it to the orchestrator's managed identity; both are role assignments. The default quota of 300 sandbox cores per region and subscription covers every step; the burst of 1,000 XS sandboxes uses 250 of them. Your PC reaches the data plane `management.<region>.azuredevcompute.io` and, for the wake test, `<sandbox-id>--8080.<region>.adcproxy.io` over HTTPS. The 28 November 2026 run cost about $1.7 at list price, $1.58 of it for the burst of 1,000, whose sandboxes were kept 180 s longer for a portal screenshot. The steps below do not keep them; by the same estimate the burst then costs about $0.23 and all steps about $0.35 ([cost](docs/RESULTS.md#cost)).

### 1. Get the code, install and run the offline tests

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

Install the `aca` CLI as the [CLI quickstart](https://sandboxes.azure.com/docs/sandboxes/quickstart/setup-cli) shows, and the [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli). Expected: `python -c "import azure.containerapps.sandbox"` prints nothing, `aca --version` prints a version, and `python -m unittest discover -s tests -v` ends with `Ran 22 tests` and `OK` (`OK (skipped=1)` without the Azure SDK; see [`docs/TESTING.md`](docs/TESTING.md)). A package mirror without `azure-containerapps-sandbox` 1.0.0b1 stops `pip` with `No matching distribution found`; see [If a step stops](#if-a-step-stops).

### 2. Sign in and create the groups

```powershell
$S = "<subscription-id>"; $G = "rg-aca-sbx-perf"; $R = "eastasia"; $GROUP = "sbg-perf"
az login
az account set --subscription $S
az group create --name $G --location $R
aca sandboxgroup create --name $GROUP --location $R -s $S -g $G
```

Expected: `Created sandbox group: sbg-perf` and a line that grants you `Container Apps SandboxGroup Data Owner` on it. Before the burst, check your core quota: `az rest --method get --url "https://management.azure.com/subscriptions/$S/providers/Microsoft.App/locations/$R/usages?api-version=2024-03-01"` lists `SandboxCores` with its limit; 1,000 XS sandboxes need 250 cores.

### 3. Measure from your PC

```powershell
$A = @("--subscription", $S, "--resource-group", $G, "--group", $GROUP, "--region", $R, "--run-tag", "perf1", "--out", "runs\perf1\raw")
python scripts/aca_sbx_perf.py boot -n 10 @A
python scripts/aca_sbx_perf.py suspend -n 10 --modes Memory Disk @A
python scripts/aca_sbx_perf.py fork --ks 10 25 --poll-list 0.5 @A
python scripts/aca_sbx_perf.py wake -n 10 --gap 3 @A
```

Each test prints one line per step and ends with `summary -> runs\perf1\raw\<test>_laptop_summary.json`. Together they take 6 to 7 minutes and delete every sandbox and snapshot they create. The `wake` test publishes port 8080 of its sandbox without authentication while it runs; the server there returns only the counter, process ID, boot ID and uptime.

### 4. Optional: measure from inside the region

The orchestrator sandbox gets its own group, whose managed identity may manage the test group, so no credential is copied into it:

```powershell
aca sandboxgroup create --name "$GROUP-orch" --location $R -s $S -g $G
aca sandboxgroup identity assign --group "$GROUP-orch" --system-assigned -s $S -g $G --region $R
$P = "<principal-id>"  # Principal ID printed by the previous command
aca sandboxgroup role create --group $GROUP --role "Container Apps SandboxGroup Data Owner" --principal-id $P -s $S -g $G --region $R
$B = @("--subscription", $S, "--resource-group", $G, "--group", $GROUP, "--orch-group", "$GROUP-orch", "--region", $R, "--run-tag", "perf1")
python scripts/inregion.py start @B
foreach ($ph in "boot", "suspend", "fork", "burst") {
  python scripts/inregion.py launch --phase $ph @B
  python scripts/inregion.py watch --phase $ph --every 10 --max-seconds 900 @B
}
python scripts/inregion.py pull --dest runs\perf1\raw_inregion @B
```

Expected: `identity assign` prints `Principal ID: <id>`, which goes into `$P`, and `role create` prints `Assigned role: Container Apps SandboxGroup Data Owner`; `start` prints the orchestrator's ID, `pip install ... exit=0` and `IDENTITY_ENDPOINT`; each `watch` ends with `PHASE_DONE <phase> exit=0`; `pull` lists every file with its SHA-256. The burst creates 10, 100 and 1,000 XS sandboxes and deletes them again.

### 5. Build the tables and charts of your run

```powershell
python scripts/build_results.py import --raw runs\perf1
python scripts/build_results.py build --records runs\perf1\records --out runs\perf1\report
```

Expected: `imported <n> files of run perf1 into runs\perf1\records`, then `summary.json, tables_en.md, tables_zh.md, time-to-ready-en.png, ... -> runs\perf1\report`. The report holds your numbers in the layout of this page: compare `runs\perf1\report\tables_en.md` with [`results/tables_en.md`](results/tables_en.md). The repository's own records and results stay as they are. Import refuses a folder that does not hold exactly one finished run, such as a file with two warm-up lines after a test was run twice into the same `--out`, two run tags, or a test without its summary file; give every run its own `--run-tag` and `--out`. Without the in-region records, the in-region column reads "not measured" and the burst chart is left out.

### 6. Clean up

```powershell
python scripts/aca_sbx_perf.py cleanup --all-in-group @A
python scripts/aca_sbx_perf.py cleanup --all-in-group --subscription $S --resource-group $G --group "$GROUP-orch" --region $R --run-tag perf1 --out runs\perf1\raw
az group delete --name $G
```

Expected: each cleanup ends with a `cleanup/done` line that counts the sandboxes and snapshots it deleted, 0 and 0 when the tests already removed theirs. Stopped sandboxes and empty groups cost no compute; deleting the resource group removes the groups.

### If a step stops

- **`ModuleNotFoundError: azure.containerapps.sandbox` or `No matching distribution found for azure-containerapps-sandbox==1.0.0b1`:** the SDK needs Python 3.13 or later, and `1.0.0b1` must come from PyPI; an older internal mirror may only have `0.1.0b4`. Where only the mirror is reachable, fetch the wheel on a machine that reaches PyPI with `pip download azure-containerapps-sandbox==1.0.0b1 --no-deps --index-url https://pypi.org/simple -d wheels`, copy the `wheels` folder over and run `pip install --find-links wheels -r requirements.txt`.
- **`records rejected: ...` from `build_results.py import`:** the folder holds more than one run or an unfinished test, and the message names the file. Move the records of each run into their own folder, or run the test again with a new `--run-tag` and `--out`.
- **`AuthorizationFailed` or 403 from the data plane:** the signed-in user, or the orchestrator's managed identity, needs `Container Apps SandboxGroup Data Owner` on the test group. Role assignments can take a minute to apply.
- **HTTP 429 in the burst:** the scripts retry with a back-off and count the retries; lower `--rate` if other work shares the subscription's 3,000 requests per minute.
- **The orchestrator stops in the middle of a phase:** a sandbox counts only incoming calls as activity; `inregion.py watch` sends an `exec` every few seconds to keep it running. Run `watch` until `PHASE_DONE`.
