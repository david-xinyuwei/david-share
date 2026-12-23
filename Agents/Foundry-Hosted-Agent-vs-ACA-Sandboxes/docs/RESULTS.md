# Results: Hosted Agents and ACA Sandboxes in Sweden Central, 22 and 23 December 2026

[Project README](../README.md) · [Testing](TESTING.md) · [中文](RESULTS_CN.md)

This page holds the test set-up, every measured value of both runs, the list of operations that were called and the behaviour to know. The answers in short are in the [README](../README.md#results).

- [Test setup](#test-setup)
- [How each clock is timed](#how-each-clock-is-timed)
- [Every timed action](#every-timed-action)
- [Many new instances at once](#many-new-instances-at-once)
- [Inside one instance](#inside-one-instance)
- [Idle time and the status that follows](#idle-time-and-the-status-that-follows)
- [A job and its interruptions](#a-job-and-its-interruptions)
- [Every way in and its operations](#every-way-in-and-its-operations)
- [Behaviour to know](#behaviour-to-know)
- [Cost](#cost)

## Test setup

| Part | Value |
|---|---|
| Region | Sweden Central, for both services, the registry and the client |
| Runs | First run: 2026-12-22, 12:48 to 18:24 UTC, its speed measurements from 15:53. Second run: 2026-12-22, 23:12 to 23:51 UTC, with the scripts of this repository in a new resource group. Check of the steps: 2026-12-23, 00:00 to 00:09 UTC, steps 1 to 3 in an empty folder, a new virtual environment and a third resource group. China time, which the other dates on these pages use, is 8 hours ahead |
| Program | [`worker/main.py`](../worker/main.py): a web server on port 8088 (requests) and 3000 (status page), `python:3.12-slim`, `azure-ai-agentserver-core` 2.3.0, `azure-ai-agentserver-invocations` 1.3.0 |
| Size | 1 vCPU, 2 GiB on both sides; ACA tier M with a 20 GiB disk |
| Hosted agents | three agents from the registry image: the plain one, one with `enable_memory_snapshot`, one with [`worker_job`](../worker_job/main.py); the first run had two more with idle times of 120 and 300 s; protocol `invocations` 2.0.0, `exec` and `ports` switched on |
| ACA | the same registry image imported as a disk image; port 8088 with activation `OnDemand`; auto-suspend after 900 s in Memory mode |
| Client for speed | an ACA sandbox with 2 vCPU and 4 GiB in its own right, image `python-3.12`, Python standard library only, one kept-open HTTPS connection per host, tokens from the managed identity |
| Client for jobs and operations | a Windows PC in the author's network, Python 3.13.17 |
| Versions | `azure-ai-projects` 2.12.1, `azure-containerapps-sandbox` 1.0.0b3, `azure-mgmt-appcontainers` 5.1.0, `azd` 1.41.0 with `azure.ai.agents` 1.4.0, `aca` 1.0.0-preview.5, Foundry REST `api-version=v1`, ACA data plane `2026-09-01-preview` |

The client sandbox runs on the same service as one of the two sides. It is a separate sandbox, and both sides are called over their public HTTPS addresses; whether the two paths have the same length inside the region was not measured.

## How each clock is timed

Every clock is `time.perf_counter()` in the client process.

| Measurement | Clock starts | Clock stops |
|---|---|---|
| New instance, hosted agent | just before `POST .../protocols/invocations?agent_session_id=<new id>`; this request creates the session | the whole answer of the program has arrived |
| New instance, ACA | just before `POST sandboxes`; the port is part of this call (from a snapshot, a second call opens it) | the whole answer of the program to the first request has arrived; a request that is too early is repeated every 20 ms |
| Stop, delete | just before the call | the call returns |
| A request wakes it | just before the request to the stopped instance | the whole answer has arrived |
| Start through the API | just before `:start` (hosted) or `/resume` (ACA) | the whole answer to the request after it has arrived |
| Command, request, state, list, files | just before the call | the whole answer has arrived |
| Many at once | just before the first thread starts | the last instance has answered |

One round before the 20 only warms up both sides and is left out. Both connections and tokens exist before a clock starts.

## Every timed action

Milliseconds: the median, and below it the minimum and maximum. "First" is the run of the evening of 22 December, "second" the run of the morning of 23 December, China time. The last column counts the rounds in which ACA was faster.

| Action | Hosted agent, first run | Hosted agent, second run | ACA sandbox, first run | ACA sandbox, second run | Times per side in each run | Rounds in which ACA was faster: first run; second run |
|---|---|---|---|---|---|---|
| New instance until the first answer | 1,964<br>(1,830–2,596) | 1,949<br>(1,858–3,265) | 1,737<br>(1,525–1,958) | 1,720<br>(1,515–1,805) | 20 | 20 of 20; 20 of 20 |
| New from a memory snapshot until the first answer | 730<br>(633–1,292) | 723<br>(649–2,056) | 454<br>(417–699) | 464<br>(435–1,934) | 20 | 19 of 20; 18 of 20 |
| Stop | 1,297<br>(1,033–3,212) | 1,164<br>(1,038–1,751) | 3,131<br>(2,697–6,091) | 2,931<br>(2,558–4,008) | 20 | 1 of 20; 0 of 20 |
| Stopped, a request wakes it | 1,988<br>(1,873–2,250) | 1,989<br>(1,881–2,634) | 405<br>(351–5,493) | 428<br>(362–5,520) | 20 | 19 of 20; 19 of 20 |
| Stopped, start through the API, then a request | 2,110<br>(2,020–2,278) | 2,078<br>(1,924–2,404) | 337<br>(303–2,893) | 420<br>(306–5,018) | 20 | 19 of 20; 19 of 20 |
| Delete | 1,298<br>(942–3,503) | 1,184<br>(816–2,045) | 1,346<br>(1,114–3,204) | 1,283<br>(1,008–3,329) | 40 | 17 of 40; 11 of 40 |
| Run a command (`echo`) | 309<br>(268–397) | 300<br>(258–365) | 39<br>(34–99) | 38<br>(33–61) | 50 | 50 of 50; 50 of 50 |
| Request to the program, the sandbox checks the caller's address | 123.2<br>(99.3–173.0) | not measured | 7.9<br>(7.0–23.0) | not measured | 50 | 50 of 50; not measured |
| Request to the program, Entra ID token checked | 112.0<br>(89.8–193.1) | 116.7<br>(90.1–167.0) | 9.0<br>(8.4–15.2) | 6.8<br>(6.0–20.4) | 50 | 50 of 50; 50 of 50 |
| Read the state | 68<br>(58–113) | 61<br>(48–92) | 12<br>(10–26) | 12<br>(10–21) | 25 | 25 of 25; 25 of 25 |
| List instances | 60<br>(51–113) | 56<br>(44–129) | 19<br>(17–22) | 15<br>(13–26) | 25 | 25 of 25; 25 of 25 |
| Upload 1 MB | 268<br>(223–302) | 274<br>(233–361) | 33<br>(29–103) | 26<br>(25–63) | 6 | 6 of 6; 6 of 6 |
| Download 1 MB | 318<br>(260–409) | 315<br>(270–347) | 50<br>(40–54) | 40<br>(35–49) | 6 | 6 of 6; 6 of 6 |
| Upload 10 MB | 437<br>(408–448) | 406<br>(365–576) | 215<br>(194–324) | 188<br>(176–278) | 6 | 6 of 6; 6 of 6 |
| Download 10 MB | 712<br>(608–762) | 690<br>(617–748) | 272<br>(258–286) | 270<br>(239–276) | 6 | 6 of 6; 6 of 6 |
| Upload 45 MB | 1,131<br>(982–1,311) | 1,015<br>(929–1,165) | 781<br>(710–967) | 818<br>(703–918) | 6 | 6 of 6; 6 of 6 |
| Download 45 MB | 2,139<br>(1,793–2,388) | 2,602<br>(2,124–3,083) | 654<br>(503–1,157) | 963<br>(514–1,261) | 6 | 6 of 6; 6 of 6 |

No timed action failed in either run. The first request test in the table lets the sandbox port check only the caller's address, while the hosted agent always checks an Entra ID token; the second lets both check a token and is the one the README quotes.

The hosted agent reports where the time of a request goes, in the response headers `x-ms-debug-latency-*` that it sends when the request carries `x-ms-debug-latency-enabled: true`. In the 50 requests of the first run the platform needed 85 ms (70–129) before the container saw the request, and the container 10 ms (7–85).

After the stop, the program said the same in all rounds of both runs: on the hosted agent the memory counter had started again and the file had kept its lines, on ACA both had gone on.

## Many new instances at once

Seconds until all have answered, one value per round.

| New instances at the same moment | Run | Hosted agent: seconds per round | Hosted agent: requests first refused with HTTP 429, per round | ACA sandbox: seconds per round | ACA sandbox: requests refused |
|---|---|---|---|---|---|
| 10 | first | 2.46, 2.62, 2.47 | 0, 0, 0 | 2.47, 2.14, 3.50 | 0 |
| 10 | second | 2.60, 3.05, 2.39 | 0, 0, 0 | 3.42, 2.20, 2.52 | 0 |
| 10 | second, short form | 2.65 | 0 | 10.32 | 0 |
| 50 | first | 5.26, 5.09, 6.10 | 18, 17, 17 | 4.50, 6.03, 4.80, 4.22, 4.25, 4.22 | 0 |
| 50 | second | 5.74, 5.51, 7.48 | 19, 11, 19 | 6.70, 5.05, 11.85 | 0 |
| 50, no second attempt | first | all 3 rounds failed | at least 1 in each round | not needed | 0 |

<img src="../images/burst-en.png" width="900" alt="Dot chart, 50 new instances at the same moment, one line per round, one dot per instance, time in seconds. Six rounds of the hosted agent in purple: a first group of dots between about 2.5 and 4 s and, after a gap, a second group between about 4 and 5 s, slowest dots at 4.64, 4.73, 5.41, 5.47, 4.79 and 6.84. Nine rounds of the ACA sandbox in blue: one group between about 2.5 and 4.5 s and a few late dots, slowest at 4.26, 5.58, 4.73, 4.07, 4.00, 3.95, 6.45, 4.46 and 11.66.">

The rounds of 50 in the order of the table, the second run last. The time of a dot starts with its own request and that of a round before the first of the 50 threads, so a round in the table is 0.1 to 0.8 s longer than its slowest dot.

One round ends with its slowest instance. In the rounds of 50, half of the instances had answered after 3.52 to 3.91 s on the hosted agent and after 3.36 to 4.25 s on ACA. Of all instances started together, the short form included, 10 of 370 sessions and 7 of 520 sandboxes needed more than 5 s. The slowest sandbox took 11.66 s; in the short form, one of 10 sandboxes took 10.29 s while the other nine had answered within 3.3 s. The cause of these late sandboxes was not found.

The raw rows with the time of every single instance are in [`speed.jsonl`](../results/raw/speed.jsonl), [`burst50.jsonl`](../results/raw/burst50.jsonl) and [`second_run_speed.jsonl`](../results/raw/second_run_speed.jsonl).

## Inside one instance

Three new instances per side, the same script three times in each, first run only. The table shows medians, by processor, because the platform had assigned two types to the sandboxes.

| Measurement inside the instance | Hosted agent, 3 sessions, processor 8573C | ACA sandbox, 1 with processor 8573C | ACA sandbox, 2 with processor 8370C |
|---|---|---|---|
| Python loop, million rounds per second | 14.0 | 11.2 | 11.4 |
| SHA-256, MB per second | 1,467.9 | 1,452.9 | 1,314.3 |
| zlib compression, MB per second | 44.4 | 43.8 | 43.4 |
| Memory copy, GB per second | 2.0 | 1.9 | 2.2 |
| Write to `$HOME`, MB per second | 1,225.6 | 658.6 | 652.8 |
| Read from `$HOME`, MB per second | 5,381.2 | 4,074.6 | 4,522.8 |

With the same processor, SHA-256, compression and memory are about equal. The Python loop and the disk are faster in the session; one sandbox is too few to call that a property of the service, and the cause was not examined. Both processor names are Intel Xeon Platinum; three instances do not show how often each type is assigned. Records: [`inside.jsonl`](../results/raw/inside.jsonl).

## Idle time and the status that follows

A loop inside the instance writes the time every second. Its last line before the pause is the moment the instance really stopped. The state was read from the API every 15 s.

| Side | Run | Idle time set, seconds | Really stopped after, seconds | API said so after, seconds | Delay of the status, seconds |
|---|---|---|---|---|---|
| Hosted agent | first | 120 | 134 | not read | not read |
| Hosted agent | first | 120 | 128 | not read | not read |
| Hosted agent | first | 120 | 143 | 348 | 205 |
| Hosted agent | first | 120 | 134 | 345 | 211 |
| Hosted agent | second | 120 | 132 | 337 | 205 |
| Hosted agent | second | 120 | 150 | 337 | 187 |
| ACA sandbox | first | 120 | 144 | not read | not read |
| ACA sandbox | first | 120 | 120 | not read | not read |
| ACA sandbox | first | 120 | 144 | 167 | 23 |
| ACA sandbox | first | 120 | 139 | 163 | 24 |
| ACA sandbox | second | 120 | 127 | 137 | 10 |
| ACA sandbox | second | 120 | 121 | 137 | 16 |

A session with 300 s stopped after 309 s, a sandbox with 300 s after 316 s, and a session whose idle time was changed from 900 to 120 s while it ran stopped after 135 s. Records: [`idle.json`](../results/raw/idle.json) and [`second_run_lifecycle.json`](../results/raw/second_run_lifecycle.json).

## A job and its interruptions

The job takes one step per second. All tests of both runs:

| What happens | Run | Hosted agent | ACA sandbox |
|---|---|---|---|
| The program is killed, nobody calls | first | new process after 68 s, goes on from step 14 | no answer while it was watched for 180 s; the state stays Running |
| The same | first | new process after 55 s, goes on from step 9 | no answer after the kill, none after a stop and start |
| The same | second | new process after 54 s, goes on from step 9 | no answer after 80 s, none after a stop and start; the state stays Running |
| The same | second | new process after 58 s, goes on from step 9 | not counted: the program had not started when it was killed |
| The program is killed; restart policy and health check set over REST | first; second | not needed | new process after 11 s; 11 s; memory and step file start again |
| The program is frozen (`kill -STOP`); the same settings | first; second | not tested | new process after 64 s; 63 s |
| Stopped after about 10 steps, started 45 s later | first; second | a new process goes on from step 10; 10 | the same process goes on; pause between two steps 56 s; 51 s |
| Nobody calls; idle time 120 s, job of 240 steps | first; second | 240 steps done; 240 steps done | suspended after step 138, goes on with 139; suspended after step 144, goes on with 145 |
| Agent without a job: first request right after the kill | first; second | HTTP 424 after 61.3 s, the next one answered after 4.3 s; HTTP 424 after 60.5 s, the next one after 3.1 s | see the first rows |
| Agent without a job: first request 90 s after the kill | first | answered after 3.9 s | see the first rows |

The first crash test, from the job's own record in the state store:

```text
17:17:03 UTC  process 1 starts, the job begins at step 0
17:17:30      step 14; then kill -9 of the process
              no request is sent; the reported state stays "running"
17:18:38      process 2 starts, the job is entered as "recovered" at step 14
17:18:47      step 22
```

A program that ends on a hosted agent is noticed by its next caller. In both runs the first request after the kill waited about 61 s and got HTTP 424 `session_not_ready`; the next one, 10 s later, was answered after 4.3 and 3.1 s. When the caller stayed away for 90 s, the first request was answered at once, after 3.9 s: the platform had replaced the process on its own.

On ACA the restart policy with the health check replaced a killed program after 11 s and a frozen one after 64 and 63 s. The container's own files are reset by that restart, so the step file was empty. A stop and start of such a sandbox still keeps the memory. Records: [`job.json`](../results/raw/job.json) and [`second_run_lifecycle.json`](../results/raw/second_run_lifecycle.json).

## Every way in and its operations

What counts as "offered": in the portals, the operations on instances and their settings; in the SDKs, all public methods of the agents client of `azure-ai-projects` and of the two sandbox clients of `azure-containerapps-sandbox`; in the command lines, the commands their own help lists, without those of the separate product Express; for REST, the operations without a method in the SDK. The numbers are in [`coverage.json`](../results/raw/coverage.json), and each of the 559 calls with its case and outcome is a line in [`operations.jsonl`](../results/raw/operations.jsonl).

| Way in | Worked/offered | Called without success | Not called, and why |
|---|---|---|---|
| Portal, hosted agent | 14/15 | outbound decisions: not visible in Traces, found in Application Insights | |
| Portal, ACA | 22/23 | end a process, see [below](#behaviour-to-know) | |
| Python SDK, hosted agent | 24/41 | `get_authorization` (refused, no such connection), `create_version_from_manifest` (needs a manifest in a registry) | 9 methods for optimization jobs (need evaluation data and a paid model), 3 for Microsoft 365 (would publish the agent), 2 for user authorization, `create_from_prompt` (creates a different kind of agent) |
| Python SDK, ACA | 70/70 | | |
| Command line `azd ai agent` | 39/46 | | 5 `optimize` commands, `pack`, `publish`, for the same reasons |
| Command line `aca` | 84/90 | | `auth login` (an existing sign-in was used), 2 `browse` commands (only open a browser), 2 `connector` commands (third-party authorization), `environment link` (cannot be undone) |
| REST without SDK method, hosted agent | 16/16 | | |
| REST without SDK method, ACA | 13/19 | a named outbound policy, see [below](#behaviour-to-know) | 5 connection operations (third-party authorization) |

The management SDK `azure-mgmt-appcontainers`, which creates and deletes sandbox groups, was called with all 6 of its methods for sandbox groups; all worked.

## Behaviour to know

Observed on 22 and 23 December 2026 with the versions above. Each line says what to do about it.

**Hosted agent**

1. **The status lags after an idle suspension.** API and portal said "running" for 205 and 211 s after the session had stopped, in the second run for 187 and 205 s. If you monitor sessions, wait about 4 minutes before you trust the state, or keep your own time of the last request.
2. **Stopping a stopped session returns HTTP 409** `session_already_stopped`; the [documentation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-sessions#stop-a-session) says it succeeds without error. Treat 409 with this code as success.
3. **`azd ai agent files mkdir a/b` fails with HTTP 404** if `a` does not exist, although its help says that parent directories are created. Create one level at a time.
4. **Terminal, commands and ports need `compute_primitives` in the agent version.** Without it the portal's terminal answers HTTP 400. Set it when you create the version.
5. **An idle session can wake on a newer version.** This is [documented](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-sessions): after a suspension the session resumes on the version that the endpoint points to at that moment. Pin the endpoint to one version if sessions must not change.

**ACA Sandboxes**

6. **A sandbox says "Running" although its program has ended.** The state describes the sandbox, not the program. Ask the program itself, or set a restart policy with a health check over REST.
7. **The portal's button that ends a process has no effect on Debian-based images.** It sends `kill -SIGTERM <pid>`, and `dash`, their `/bin/sh`, answers `Illegal option -S`. Run `kill -TERM <pid>` in the terminal.
8. **`add_port(email=...)` in the SDK and `aca sandbox port add --email` are refused**: the service asks for a tenant ID that neither lets you enter. Open the port in the portal, or over REST with `entraId.tenantIds` and `objectIds` as [`perf.py`](../scripts/perf.py) does.
9. **`update_ports` in the SDK accepts only an empty list.** With ports in it the service misses a field `url`. Use `add_port` and `remove_port`.
10. **A named outbound policy was not applied.** `PUT egressPolicies/{id}` worked, but a new sandbox that referred to it still reached a host the policy denies. Set the rules on the sandbox itself, which works at once.
11. **The import of a private image with the group's managed identity failed once.** On 22 December at 13:23 UTC it was refused, five hours later the same call worked in 11 s, and in the second run it worked at the first try. The cause was not found; [`setup.py`](../scripts/setup.py) repeats the call when the answer is about permission.

## Cost

| What | Price | Source, read on 2026-12-23 |
|---|---|---|
| Hosted agent session, 1 vCPU and 2 GiB, while it runs | 0.1353 USD per hour (0.10934 per vCPU, 0.01298 per GiB) | Azure Retail Prices API, product Foundry Agents, Sweden Central |
| ACA sandbox, 1 core and 2 GiB, while it runs | 0.108 USD per hour (0.000024 per core and second, 0.000003 per GiB and second) | [Container Apps pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/) |
| ACA storage of snapshots and images | 0.12 USD per GiB and month hot, 0.023 cold | Azure Retail Prices API, Sweden Central |
| Container registry, Basic | 0.1666 USD per day | Azure Retail Prices API, Sweden Central |

Azure Cost Management shows 2.20 USD for the resource group of the first run on 22 December (UTC), read on 23 December. It covers everything done there that day, including all function checks. Model and tool usage would come on top for a real agent.
