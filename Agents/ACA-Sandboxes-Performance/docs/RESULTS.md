# Results: Every Measurement of the ACA Sandboxes Run

[中文](RESULTS_CN.md) · [README](../README.md) · [Testing](TESTING.md)

This page holds every number of the run with its minimum, maximum and, for 100 or more values, P90 and P99, plus the parameters, the cost estimate and what the run observed without measuring it. The README states the five results; this page lets you check them. All values come from [`results/summary.json`](../results/summary.json), which [`scripts/build_results.py`](../scripts/build_results.py) builds from the records in [`results/raw/`](../results/raw/).

## Test setup

| Item | Value |
|---|---|
| Date and time | 28 November 2026, 22:34 to 23:19 China time (14:34 to 15:19 UTC) |
| Region and resources | East Asia (`eastasia`), one subscription, one resource group with two sandbox groups: the group under test and the orchestrator's group |
| Data plane | `https://management.eastasia.azuredevcompute.io`, API version 2026-09-01-preview |
| Python packages | `azure-containerapps-sandbox` 1.0.0b1, `azure-identity` 1.27.0, `aiohttp` 3.14.5 |
| Groups, identity, role | `aca` CLI 1.0.0-preview.5: `sandboxgroup create`, `sandboxgroup identity assign --system-assigned`, `sandboxgroup role create` |
| Client 1 | Laptop in Beijing, Windows 11 on Arm, Python 3.13.15, signed in with Azure CLI, network through Microsoft Global Secure Access |
| Client 2 | Orchestrator sandbox in its own group, image `python-3.14` (Python 3.14.10), 1 core and 2 GiB, Intel Xeon Platinum 8370C, system-assigned managed identity with `Container Apps SandboxGroup Data Owner` on the group under test |
| Sandboxes under test | Public image `ubuntu`: Ubuntu 26.04.1 LTS, kernel 6.12.115-adc.6, `/dev/shm` on tmpfs, user `root`. Tier M (1 core, 2 GiB, 20 GiB disk) for new sandbox, stop and resume, fork and wake; tier XS (0.25 core, 0.5 GiB, 5 GiB disk) for the burst |
| Network distance | One list call: 135.8 ms from Beijing, 11.0 ms in the region (median of 5). One `exec` of `true` on a running sandbox: 163.6 ms and 39.4 ms (median of 30) |
| Clock | `time.perf_counter()` in the client process. Start: just before the SDK call or HTTP request. End: the call returns, the first `get()` that reports the target state, the first `exec` returns, or the HTTP response headers arrive. `get()` was polled every 0.1 s; a state change is known to within one poll |
| Warm-up | Before each test, one list call outside the timing fetches the token and opens the connection |

The setup figure of the README, [`images/test-topology-en.png`](../images/test-topology-en.png), shows the same arrangement.

## What the script calls

Each test of [`scripts/aca_sbx_perf.py`](../scripts/aca_sbx_perf.py) opens one `SandboxGroupClient` of `azure-containerapps-sandbox` 1.0.0b1 for the data-plane endpoint of the region; fork and burst add the asynchronous client of the same package. Before the timing starts, one `list_sandboxes()` call fetches the token and five more measure the network distance. The calls, in order:

| Test | SDK calls, in order |
|---|---|
| `boot` | Per sandbox: `create_sandbox(disk, cpu, memory, auto_suspend_seconds=60, labels)`; `get()` every 0.1 s until Running; `exec()` of the guest-state command; `exec("true")` three times; on the first sandbox one more `exec()` that reads the OS, kernel and CPU; `get()` and `get_stats()`; `delete()`; 2 s pause |
| `suspend` | Per mode: `create_sandbox(..., auto_suspend_mode="Memory" or "Disk")`; two `exec()` calls start the RAM counter and write the disk marker. Per cycle: `exec()` of the guest-state command; `stop()`; `get()` until Stopped; 2 s pause; `resume()`; `get()` until Running; `exec()` of the guest-state command |
| `fork` | `create_sandbox()` for the source; counter as above; `create_snapshot(name)`; `get()`. Per fan-out of 10 and of 25: `create_sandbox(snapshot_id, disk=None, auto_suspend_seconds=120)` once per clone at 35 requests per second; `list_sandboxes(states=["Running"])` every 0.5 s until every clone is listed; `exec()` on every clone; `delete_sandbox()` per clone. Last: `delete()` of the source and `delete_snapshot()` |
| `burst` | Per size: `create_sandbox(disk, cpu="250m", memory="512Mi", auto_suspend_seconds=60, labels)` once per sandbox at 35 requests per second, a response of HTTP 429 waited out and retried up to 8 times; `list_sandboxes(labels, states=["Running"])` every 1 s until every sandbox is listed; `exec()` on 10 random sandboxes; in this run the 1,000 were kept 180 s for the portal (`--hold 180 --hold-min 1000`); `delete_sandbox()` per sandbox at the same pace; `list_sandboxes(labels)` every 5 s until none is left |
| `wake` | `create_sandbox(..., ports=[AddPortRequest(port=8080, auth=PortAuthConfig(anonymous=True), activation_mode="OnDemand")])`; counter; `exec()` starts the HTTP server; `get()` reads the port's address; three HTTP GETs while Running. Per cycle: one HTTP GET; `stop()`; `get()` until Stopped; 3 s pause; `get()`; the timed HTTP GET; `get()` until Running |
| `cleanup` | `list_sandboxes()` and `delete_sandbox()` per sandbox; `list_snapshots()` and `delete_snapshot()` per snapshot |

[`scripts/inregion.py`](../scripts/inregion.py) runs the same script inside the orchestrator sandbox: `start` creates the sandbox with `create_sandbox()`, uploads the script with `write_file()` and installs the packages with `exec("pip install ...")`; `launch` starts one phase in the background with `exec()`; `watch` reads the phase log with `exec()` every 10 s; `pull` copies every file back with `read_file()` and compares its SHA-256 with the one computed in the sandbox.

## Result 1: New sandbox

Ten sandboxes per client, created one after the other, 2 s apart, each deleted after its measurement.

| New sandbox, tier M, `ubuntu` | Client in Beijing: median (min–max) | Client in East Asia: median (min–max) |
|---|---|---|
| Create call returned | 877.8 ms (806.6–1163.7) | 820.7 ms (720.3–1466.9) |
| First `get()` reported Running | 1017.0 ms (942.9–1313.0) | 835.7 ms (742.3–1482.2) |
| First command done, from the start of the create call | 1227.8 ms (1125.4–1504.1) | 920.6 ms (807.3–1557.2) |
| Create calls within 1 s | 8/10 | 7/10 |
| First `get()` after the call already reported Running | 10 of 10 | 10 of 10 |
| Attempts needed for the first command (largest) | 1 | 1 |
| `/proc/uptime` in the guest at the first command | 0.83 s (0.76–1.09) | 0.64 s (0.55–1.05) |
| Different boot IDs among the 10 sandboxes | 10 | 10 |
| `exec` of `true` on the running sandbox, 30 calls | 163.6 ms (149.6–196.1) | 39.4 ms (31.8–81.0) |

The "First `get()` reported Running" row is later than the create call by one `get()` round trip; the create call itself only returns once the sandbox is Running.

## Result 2: Stop and resume

One sandbox per mode and client, 10 cycles each: read the guest state, `stop()`, poll until Stopped, wait 2 s, `resume()`, poll until Running, read the guest state again. The guest state is one shell line that prints the kernel uptime, the boot ID, the value of a counter kept in `/dev/shm`, whether the counter's process still exists, and a marker file in the home directory.

| 10 cycles per mode and client | Memory, Beijing | Memory, East Asia | Disk, Beijing | Disk, East Asia |
|---|---|---|---|---|
| Stop → Stopped, ms | 1747.9 (1621.1–3215.7) | 1444.5 (1384.9–2463.3) | 939.8 (921.8–1116.2) | 782.4 (683.0–1140.7) |
| Resume call returned, ms | 433.0 (399.3–740.4) | 352.2 (311.6–446.1) | 811.2 (763.4–847.7) | 742.7 (698.3–818.3) |
| Resume → Running, ms | 580.8 (539.7–873.5) | 387.1 (325.9–460.1) | 965.6 (912.3–993.8) | 758.5 (712.2–833.4) |
| Resume → first command done, ms | 756.6 (721.2–1059.2) | 437.0 (375.2–538.3) | 1162.0 (1092.7–1188.6) | 823.2 (772.0–898.2) |
| Resumes within 1 s | 10/10 | 10/10 | 10/10 | 10/10 |
| Same boot ID | 10/10 | 10/10 | 0/10 | 0/10 |
| Same counter process alive | 10/10 | 10/10 | 0/10 | 0/10 |
| Marker file kept | 10/10 | 10/10 | 10/10 | 10/10 |
| Counter gain across one cycle | 5 to 6 | 2 to 3 | no process | no process |
| `/proc/uptime` after the resume, s | 18.55 (6.07–30.99) | 15.43 (4.73–25.84) | 0.8 (0.76–0.84) | 0.55 (0.51–0.56) |
| Wall time from the stop call to the first command after the resume, s | 4.55 (4.35–5.94) | 3.95 (3.78–4.92) | 4.11 (4.02–4.27) | 3.62 (3.46–4.0) |
| `/proc/uptime` gain between the two reads, s | 0.58 (0.56–0.93) | 0.27 (0.22–0.37) | guest rebooted | guest rebooted |

Values are median (min–max). In Memory mode the uptime keeps growing from cycle to cycle because the guest runs on after each resume, but within one cycle it moves only as far as the guest ran before the stop froze it and after the resume: 0.27 s in a 3.95 s cycle from the region. The counter gain agrees with it, at 10 per second. In Disk mode the uptime starts again below 1 s after every resume, because the guest boots, so its gain across a cycle has no meaning.

## Result 3: Fork from a memory snapshot

One source sandbox per client runs the counter; after 3 s, `create_snapshot()` takes a snapshot while the source keeps running. Then 10 clones at once, deleted, then 25 clones at once from the same snapshot. Clones are created by the asynchronous client at 35 requests per second with at most 64 open requests; a list call every 0.5 s checks which are Running; then every clone runs the guest-state command.

| Snapshot | Client in Beijing | Client in East Asia |
|---|---|---|
| `create_snapshot()` call | 1110.4 ms | 1463.7 ms |
| Snapshot size | 56 MB | 56 MB |
| Source state after the snapshot | Running | Running |
| Source counter just before the snapshot | 39 | 36 |

| Clones | Fork 10, Beijing | Fork 10, East Asia | Fork 25, Beijing | Fork 25, East Asia |
|---|---|---|---|---|
| Fan-out started after the snapshot step, s | 0.98 | 0.23 | 6.4 | 2.68 |
| Create call per clone, ms: median (min–max) | 3579.3 (3432.6–3762.7) | 619.1 (375.8–1452.0) | 542.6 (406.6–1540.1) | 522.1 (310.1–1673.2) |
| Create calls within 1 s | 0/10 | 6/10 | 23/25 | 18/25 |
| All clones had run a command after, s | 4.32 | 1.56 | 2.72 | 2.09 |
| Same boot ID as the source | 10/10 | 10/10 | 25/25 | 25/25 |
| Counter process alive in the clone | 10/10 | 10/10 | 25/25 | 25/25 |
| Counter value at the first check | 46 to 48 | 43 to 48 | 50 to 63 | 39 to 54 |

A restore from a snapshot takes no labels (SDK 1.0.0b1 rejects them), so the script tracks clones by their IDs. Each clone's counter continues from the value in the snapshot and keeps counting until the check; clones checked later read higher values.

## Result 4: Burst in one group

From the orchestrator sandbox: 10, then 100, then 1,000 tier XS sandboxes from `ubuntu`, created at 35 requests per second with at most 64 open requests, each with `auto_suspend_seconds=60`. A create call that receives HTTP 429 waits and retries; none did. After all are Running, 10 randomly chosen sandboxes run the guest-state command; then all are deleted at the same pace. The 1,000 sandboxes were kept for 180 s before the deletion so that the portal could show them.

| Burst, tier XS | Burst size: 10 | Burst size: 100 | Burst size: 1,000 |
|---|---|---|---|
| Running (create call returned) | 10 | 100 | 1000 |
| Failed / HTTP 429 retries | 0 / 0 | 0 / 0 | 0 / 0 |
| All create requests sent within, s | 0.3 | 2.8 | 28.5 |
| Last create call returned, s | 1.05 | 4.02 | 29.68 |
| A list call showed all Running, s | 1.08 | 4.17 | 31.07 |
| Create call per sandbox, ms: median (min–max) | 789.5 (714.2–971.8) | 768.0 (681.4–1688.1) | 763.5 (631.3–1790.0) |
| Create call per sandbox, ms: P90 / P99 | too few values | 954.1 / 1590.9 | 1018.8 / 1543.2 |
| Create calls within 1 s | 10/10 | 92/100 | 889/1000 |
| Median of the first 100 / last 100 create calls, ms | 789.5 / 789.5 | 768.0 / 768.0 | 774.9 / 749.2 |
| Sampled sandboxes that ran a command | 10/10 | 10/10 | 10/10 |
| Delete all took, s | 2.0 | 3.3 | 29.0 |

P90 and P99 are nearest-rank percentiles. The documented limits are 3,000 API requests per minute per region and subscription, 300 active cores per region and subscription by default, and 100,000 sandboxes per group ([limits](https://sandboxes.azure.com/docs/sandboxes/limits)); this subscription had a limit of 2,000 sandbox cores in East Asia. The burst of 1,000 XS sandboxes used 250 cores, which the portal's Running Cores chart shows as its peak.

## Result 5: Wake on an HTTP request

From the laptop only. One tier M sandbox with port 8080 published, activation mode `OnDemand`, anonymous access; a Python HTTP server in the sandbox returns the counter, its own process ID, the boot ID and the uptime. Ten cycles: `stop()`, poll until Stopped, wait 3 s, check the state, one HTTP GET with `Cache-Control: no-cache`.

| Wake on HTTP, 10 cycles | Value |
|---|---|
| State just before the request | Stopped in 10/10 |
| Request → response headers, ms: median (min–max) | 809.0 (661.8–1334.9) |
| HTTP status 200 | 10/10 |
| Same server process / same boot ID as before the stop | 10/10 / 10/10 |
| Request to the running sandbox, before the cycles, ms: median of 3 (min–max) | 425.9 (387.4–731.0) |

The port's address has the form `https://<sandbox-id>--8080.eastasia.adcproxy.io`; the records keep it with the sandbox ID shortened. The sandbox and its address no longer exist.

## Cost

About $1.7 for the whole run, estimated at list price; the run was not yet visible in Cost Management. The [pricing page](https://azure.microsoft.com/en-us/pricing/details/container-apps/) says that "Azure Container Apps Express and Sandboxes follow the same pay-per-second pricing as Consumption Plan": $0.000024 per vCPU-second and $0.000003 per GiB-second. One XS sandbox therefore costs $0.0000075 per second. The 1,000 burst sandboxes ran for about 210 s each on average (half of the 30 s over which they were created, 180 s kept for the portal, half of the 29 s over which they were deleted), about $1.58; the tier M sandboxes of the other tests and the orchestrator ran for minutes and add cents. The README's steps do not keep the 1,000 sandboxes for the portal: by the same estimate each then lives about 30 s on average, the burst costs about $0.23 and all steps about $0.35. Snapshot storage is to be charged at Premium Blob ZRS rates, marked "coming soon" in the GA announcement. Stopped sandboxes and empty groups incur no compute charge.

## Other observations

- **Auto-suspend of clones.** The script asked for `auto_suspend_seconds=120` when it created clones from the snapshot; the clones reported 300 s. Recorded in the `fork10_clone_doc` and `fork25_clone_doc` lines of [`results/raw/fork_laptop.jsonl`](../results/raw/fork_laptop.jsonl). One run, not investigated further.
- **The first sandbox of a new group.** The orchestrator, the first sandbox in its new group and from the `python-3.14` image, took 5.64 s to create. One observation; the `ubuntu` sandboxes of the tests took 0.6 to 1.8 s.

## The records

| File in `results/raw/` | What one line or entry holds |
|---|---|
| `boot_<client>.jsonl` | One `sample` per sandbox: create call, Running, first command, guest state, warm `exec` times |
| `suspend_<client>.jsonl` | One `cycle` per stop and resume: times, guest state before and after, counter gain |
| `fork_<client>.jsonl` | Snapshot, then one `fork<k>_result` with one row per clone |
| `burst_inregion.jsonl`, `burst<n>_inregion_per_sandbox.json` | Steps of the burst; one entry per sandbox with request and return time |
| `wake_laptop.jsonl` | One `cycle` per stop and HTTP request |
| `<test>_<client>_summary.json` | The script's own summary of each test |
| `public_disk_images.json` | The public disk images that the service listed on the test day |

`<client>` is `laptop` or `inregion`. Sandbox, snapshot and boot IDs are shortened to their first 8 hex digits; the records hold no subscription, tenant or principal ID.
