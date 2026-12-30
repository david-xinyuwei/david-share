# Foundry Hosted Agents vs Azure Container Apps Sandboxes: One Container on Both, Measured for Speed, Recovery and Daily Operation

[![Services](https://img.shields.io/badge/services-Foundry%20hosted%20agents%20%C2%B7%20ACA%20Sandboxes-0078D4)](#purpose)
[![Measured](https://img.shields.io/badge/measured-22%E2%80%9323%20Dec%202026%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Operated from](https://img.shields.io/badge/operated%20from-portal%20%C2%B7%20Python%20SDK%20%C2%B7%20CLI%20%C2%B7%20REST-0078D4)](#result-5-a-sandbox-is-run-from-the-portal-the-sdk-or-the-command-line-on-a-session-start-ports-and-idle-time-are-rest-only)
[![Run it](https://img.shields.io/badge/run%20it-Python%203.13%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-27%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

To give every user an isolated copy of an agent, a team has two ways: let Foundry run it as a [hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#hosted-agents), or run it in [Azure Container Apps (ACA) Sandboxes](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview) that the team manages itself. We ran one small containerized program unchanged on both sides, on 22 and 23 December 2026 in Sweden Central, and compared three things: how fast each service starts and answers, what survives a stop or a crash, and what the team can operate itself.

The sandbox underneath is [the same](#side-by-side); the difference is who manages what. With a hosted agent, you own the code inside the sandbox, and the platform owns [the endpoint, identity, scaling and session state](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#how-it-works) around it. ACA Sandboxes have suspend and resume built in, and you create, stop, resume and delete them yourself. The program counts every step twice, in memory and in a file in `$HOME`, so after each stop, crash or copy its answer shows what was kept.

<img src="images/official-learn-hosted-agent-architecture.png" width="700" alt="Diagram of Microsoft Learn: the architecture of a hosted agent. Clients call a dedicated agent endpoint over the Responses, Invocations, Invocations (WebSocket) or Activity protocol, authenticated with Microsoft Entra ID. Agent Service holds the container image, agent versions, agent identity and conversations, and starts a per-session VM-isolated sandbox that moves between active, idle and resumed states. The sandbox calls models, a Toolbox MCP endpoint and your own Azure services.">

Source: the architecture figure of the Microsoft Learn page [Hosted agents in Foundry Agent Service](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#how-it-works), as rendered on 23 December 2026, with a thin gray frame added. Every request passes the agent endpoint, which checks the Entra ID token, and every session gets its own VM-isolated sandbox. The versions, the agent identity and the session states around the sandbox belong to the platform.

<img src="images/official-aca-docs-anatomy.png" width="900" alt="Figure Anatomy of a sandbox of the Azure Container Apps Sandboxes documentation. Portal, ACA CLI and SDKs reach a sandbox group through the control plane and the data plane. The group holds sandboxes that are Running or Stopped, for example a web app with an ingress port and an agent workspace with its memory persisted. Shared resources: disk images, sandbox snapshots with memory and disk, data volumes, secrets, identity. An ingress proxy routes a port to one sandbox and wakes it on request; an egress proxy applies per-sandbox policies.">

Source: the figure "Anatomy of a sandbox" of the [Azure Container Apps Sandboxes documentation](https://sandboxes.azure.com/docs/sandboxes/), as rendered on 23 December 2026, with a thin gray frame added. You reach each sandbox of a group through the portal, the `aca` command line or an SDK. The proxy on the left opens a port of one sandbox and can wake it, the proxy on the right applies outbound rules per sandbox, and snapshots keep memory and disk. Microsoft Learn explains the same parts in the [overview of ACA Sandboxes](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview).

The speed and interruption tests ran twice on both sides: 20 rounds of start, stop and wake per side, 50 commands and requests, up to 50 instances started at once, and a running job that was killed, stopped or left alone. Every operation on a single instance was also called from the portal, the SDK, the command line and REST.

The five questions and answers are in the table that opens [Results](#results). The two services side by side, which one fits which case, and the limits, prices and regions are under [Choice, Limits and Prices](#choice-limits-and-prices). To repeat the test in your own subscription, follow the [Steps](#steps).

Four things to know before you start:

1. ACA Sandboxes is generally available, but its Python SDK 1.0.0b3 and data-plane API version 2026-09-01-preview are still previews.
2. On hosted agents, running a command, opening a port and starting a stopped session are [preview operations](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-agent-compute) that need a request header.
3. The program calls no model, so model time is in none of the numbers.
4. Each number comes from one region, one size and two days.

<img src="images/test-setup-en.png" width="900" alt="Test set-up in Azure region Sweden Central. Left, who calls and times: a client sandbox in the same region runs perf.py, with the clock from just before the call until the whole answer has arrived; your PC runs lifecycle.py and operations.py, which kill the application, stop, start, wait and read. Top lane, Microsoft Foundry, hosted agent: the agent endpoint checks the Entra token, picks the version and finds the session; one sandbox per session, 1 vCPU and 2 GiB, provider aca_sandboxes; the platform keeps files in HOME, job progress in the state store and a trace of every call. Bottom lane, Azure Container Apps Sandboxes: port 8088 checks the Entra token or the caller's address and wakes a stopped sandbox; one sandbox in a sandbox group, same size, created, stopped and deleted by you; the platform keeps memory and disk, snapshots, and allowed and denied hosts. Between the lanes, the same container image counts each step twice, in memory and in a file in HOME.">

What the figure shows: the same container image runs in one session of a hosted agent and in one ACA sandbox, both with 1 vCPU and 2 GiB in Sweden Central. All times of results 1 to 3 are taken by a client sandbox in the same region, so they hold the service and the network inside the region, not a long line from your desk. The kills, stops and waits of result 4 and the operations of result 5 are sent from a PC. It is an original explanatory diagram.

## Results

Five questions and answers, in the order of the work:

| No. | Question | Answer | Test dates and full data |
|---|---|---|---|
| 1 | How long does a new instance take to give its first answer, how fast does a stopped one come back, and what does it still know? | [A stopped sandbox answers after 0.40 s and still has its memory; a stopped session needs 1.99 s and starts from its files](#result-1-a-stopped-sandbox-answers-after-040-s-with-its-memory-a-stopped-session-after-199-s-without-it). New instances are close: 1.74 s and 1.96 s, or 0.45 s and 0.73 s from a memory snapshot | 2026-12-22 and 2026-12-23: [every timed action](docs/RESULTS.md#every-timed-action) |
| 2 | How long do a command, a request and a file transfer take on a running instance? | [A command takes 39 ms on a sandbox and 309 ms on a session](#result-2-a-command-takes-39-ms-on-a-sandbox-and-309-ms-on-a-session). A request to the program takes 9 ms and 112 ms, a download of 45 MB 654 ms and 2,139 ms | the same: [every timed action](docs/RESULTS.md#every-timed-action) |
| 3 | What happens when 50 instances are started at the same moment? | [Of 50 sessions, 11 to 19 are first refused](#result-3-of-50-sessions-requested-at-once-11-to-19-are-first-refused-neither-side-is-faster-overall), because a Foundry project takes 30 such requests per second; with a second attempt all 50 answered after 5.1 to 7.5 s. ACA refused none, but its rounds took 4.2 to 11.9 s, because single sandboxes were late | the same: [many new instances at once](docs/RESULTS.md#many-new-instances-at-once) |
| 4 | What happens to a running job when the application dies, the instance is stopped, or nobody calls for longer than the idle time? | [A hosted agent finishes it](#result-4-a-hosted-agent-finishes-a-job-that-was-killed-stopped-or-left-alone), if the job is written as a resilient task. A sandbox keeps a stopped job exactly as it was, but does not restart a dead application by itself | the same: [a job and its interruptions](docs/RESULTS.md#a-job-and-its-interruptions) |
| 5 | Which everyday operations can you do on one instance, and from where: portal, Python SDK, command line or only REST? | [A sandbox is run from the portal, the SDK or the command line; on a session, start, ports and idle time are REST only](#result-5-a-sandbox-is-run-from-the-portal-the-sdk-or-the-command-line-on-a-session-start-ports-and-idle-time-are-rest-only). The hosted agent gives you versions and traces instead | the same: [every way in and its operations](docs/RESULTS.md#every-way-in-and-its-operations) |

Where they come from: the first run on 22 and 23 December 2026 in Sweden Central, recorded in [`results/raw/`](results/raw/) and summarized in [`results/summary.json`](results/summary.json), and a second run on 23 December with the scripts of this repository in a new resource group. Unless a sentence names the second run, a number is from the first. Dates are China time (UTC+8); the records carry UTC.

Every measured value with its minimum and maximum, the list of all operations that were called and the behaviour that differs from the documentation are in [`docs/RESULTS.md`](docs/RESULTS.md); the offline tests and how to rebuild the numbers are in [`docs/TESTING.md`](docs/TESTING.md). Microsoft's limits, prices and quotations are kept in [`results/official_facts.json`](results/official_facts.json), and the source of every picture is in [`images/SOURCES.json`](images/SOURCES.json) and [`NOTICE.md`](NOTICE.md). Two sibling projects measured each service on its own, in other settings: [ACA Sandboxes in East Asia](../ACA-Sandboxes-Performance/) and [the cold start of hosted agents](../Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness/).

### Result 1: a stopped sandbox answers after 0.40 s with its memory, a stopped session after 1.99 s without it

<img src="images/speed-en.png" width="900" alt="Two bar charts, hosted agent in purple and ACA sandbox in blue, median with minimum and maximum in brackets. Left, seconds: new until the first answer 1.96 and 1.74; new from a memory snapshot 0.73 and 0.45; stopped, a request wakes it 1.99 and 0.40; stop 1.30 and 3.13; delete 1.30 and 1.35. Right, milliseconds: run a command 309 and 39; request with Entra token checked 112 and 9; upload 45 MB 1,131 and 781; download 45 MB 2,139 and 654.">

Medians of the first run, with the minimum and maximum in brackets. Left, results in seconds for this section; right, results in milliseconds for [result 2](#result-2-a-command-takes-39-ms-on-a-sandbox-and-309-ms-on-a-session). An original chart, drawn from [`results/raw/speed.jsonl`](results/raw/speed.jsonl).

**Input.** 20 rounds per side, one instance at a time; the two sides take turns, and the one that goes first alternates. A round sends a request to an instance that does not exist yet, stops it, sends a request to the stopped instance, stops it again, starts it through the API, sends a request and deletes it ([`life_hosted` and `life_aca`](scripts/perf.py)). The request is `POST /invocations` with the body `{"note": "perf"}`, and the program answers with its two counters.

**Result.**

| Seconds, median (minimum–maximum) of 20 rounds | Hosted agent | ACA sandbox | Rounds in which ACA was faster |
|---|---|---|---|
| New instance until the first answer | 1.96 (1.83–2.60) | 1.74 (1.52–1.96) | 20 of 20 |
| New instance from a memory snapshot until the first answer | 0.73 (0.63–1.29) | 0.45 (0.42–0.70) | 19 of 20 |
| Stopped: a request wakes the instance and is answered | 1.99 (1.87–2.25) | 0.40 (0.35–5.49) | 19 of 20 |
| Stopped: start through the API, then a request | 2.11 (2.02–2.28) | 0.34 (0.30–2.89) | 19 of 20 |
| Stop | 1.30 (1.03–3.21) | 3.13 (2.70–6.09) | 1 of 20 |

The first answer after the wake shows what was kept, the same in all 20 rounds:

```text
hosted agent   {"steps_in_memory": 1, "steps_on_disk": 2}     a new process: memory starts again, the file goes on
ACA sandbox    {"steps_in_memory": 2, "steps_on_disk": 2}     the same process goes on
```

**What it means.** Stopping a hosted agent session ends the program. The next request starts it again with the files in `$HOME`, so an agent has to read its state from a file or from the state store. A session that is suspended because nobody calls behaves the same way, and a sandbox that is suspended keeps its memory (checked once per side). An ACA sandbox takes a [snapshot of memory and disk](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview#lifecycle-states) when it stops in its default mode; that makes the stop slower, 3.13 s against 1.30 s, and the return faster.

The "memory snapshot" of a hosted agent is something else: a setting of the agent version that restores the program's state right after start-up, which brings a new session down to 0.73 s but [does not keep what a session did](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-agent-compute#interpret-compute-state-and-capabilities).

**Limits.** An ACA wake is not always fast: 14 of 20 were answered within 0.5 s, 5 took 0.6 to 1.6 s, and one took 5.49 s. The second run gave the same order: 1.72 s against 1.95 s for a new instance and 0.43 s against 1.99 s for a wake, and again one of 20 ACA wakes took 5.52 s. The program is small; an agent that loads a large framework starts more slowly on both sides, and only the ACA wake skips that start.

### Result 2: a command takes 39 ms on a sandbox and 309 ms on a session

**Input.** One running instance per side. The command is `echo ok`, sent 50 times to each side in turns. The request is the one of result 1, sent 50 times; both sides check a Microsoft Entra ID token on every request, the hosted agent at its endpoint and the sandbox at a port that lets in one identity. Files of 1, 10 and 45 MB of random bytes go up and come back 6 times each ([`running`](scripts/perf.py)).

**Result.**

| Milliseconds, median (minimum–maximum) | Hosted agent | ACA sandbox | Times per side |
|---|---|---|---|
| Run a command (`echo ok`) | 309 (268–397) | 39 (34–99) | 50 |
| Request to the program, Entra ID token checked | 112 (90–193) | 9 (8–15) | 50 |
| Read the state of the instance | 68 (58–113) | 12 (10–26) | 25 |
| List instances | 60 (51–113) | 19 (17–22) | 25 |
| Upload 1 MB | 268 (223–302) | 33 (29–103) | 6 |
| Upload 45 MB | 1,131 (982–1,311) | 781 (710–967) | 6 |
| Download 1 MB | 318 (260–409) | 50 (40–54) | 6 |
| Download 45 MB | 2,139 (1,793–2,388) | 654 (503–1,157) | 6 |

**What it means.** ACA was faster in every single pair of the first run. The hosted agent reports where its time goes: in the 50 requests the platform needed 85 ms before the container saw the request, and the container 10 ms (medians of the response headers `x-ms-debug-latency-*`). This matters most for agents that run many short commands, such as coding agents: 100 commands one after the other add up to 31 s on a session and 4 s on a sandbox, calculated from the medians. For a chat agent that waits seconds for a model, 0.1 s more per request is hardly visible.

**Limits.** Inside the instance the hosted agent was the faster one: a Python loop did 14.0 million rounds per second there and 11.2 million in a sandbox with the same processor, a Xeon Platinum 8573C. That comparison rests on three sessions and one sandbox; two more sandboxes had an older processor. The table is in [`docs/RESULTS.md`](docs/RESULTS.md#inside-one-instance).

In the second run ACA was again faster in every pair: 38 ms against 300 ms for a command, 7 ms against 117 ms for a request, 0.96 s against 2.60 s for a download of 45 MB. Only the short form of the script, with 2 uploads of 45 MB per side, once showed the opposite: 1.62 s on ACA, 1.03 s on the hosted agent.

### Result 3: of 50 sessions requested at once, 11 to 19 are first refused; neither side is faster overall

**Input.** 10 or 50 threads each create one new instance and send it the request of result 1; the clock stops when the last one has answered ([`burst`](scripts/perf.py)). When a session is refused with HTTP 429, the client waits 1 s, as the answer asks, and tries again.

**Result.**

| New instances at the same moment | Run | Hosted agent: seconds until all answered, per round | Hosted agent: sessions first refused with HTTP 429, per round | ACA sandbox: seconds until all answered, per round |
|---|---|---|---|---|
| 10 | first | 2.46, 2.62, 2.47 | 0, 0, 0 | 2.47, 2.14, 3.50 |
| 10 | second | 2.60, 3.05, 2.39 | 0, 0, 0 | 3.42, 2.20, 2.52 |
| 50 | first | 5.26, 5.09, 6.10 | 18, 17, 17 | 4.50, 6.03, 4.80, 4.22, 4.25, 4.22 |
| 50 | second | 5.74, 5.51, 7.48 | 19, 11, 19 | 6.70, 5.05, 11.85 |

ACA refused no request in any round. In 3 more rounds of the first run the client gave up on HTTP 429, and none of the 3 got all 50 sessions. The refusal, shortened:

```text
HTTP 429
"code": "rate_limit_exceeded"
"message": "Request rate limit exceeded. Please retry after 1 seconds. ..."
"rate_limit_source": "agents_throttle"
```

**What it means.** A Foundry project accepts [30 session-creating requests per second](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#request-rate-limits) by default, over all its agents. A client that starts many sessions together must read `Retry-After` and try again; then all 50 answer. The ACA limit is [3,000 requests per minute](https://sandboxes.azure.com/docs/sandboxes/limits) per region and subscription, and 50 at once do not reach it. Both limits can be raised with a support request.

<img src="images/burst-en.png" width="900" alt="Dot chart, 50 new instances at the same moment, one line per round, one dot per instance, time in seconds. Six rounds of the hosted agent in purple: a first group of dots between about 2.5 and 4 s and, after a gap, a second group between about 4 and 5 s, slowest dots at 4.64, 4.73, 5.41, 5.47, 4.79 and 6.84. Nine rounds of the ACA sandbox in blue: one group between about 2.5 and 4.5 s and a few late dots, slowest at 4.26, 5.58, 4.73, 4.07, 4.00, 3.95, 6.45, 4.46 and 11.66.">

When each of the 50 instances answered: one line per round, hosted agent in purple, ACA sandbox in blue. Most purple lines have a gap and then a second group of dots; in 4 of the 6 rounds that group has exactly as many sessions as were first refused, which had to wait 1 s for their second attempt. A dot is timed from its own request, a round in the table from before the first of the 50 requests, so the table shows 0.1 to 0.8 s more than the slowest dot. An original chart, drawn from [`burst50.jsonl`](results/raw/burst50.jsonl) and [`second_run_speed.jsonl`](results/raw/second_run_speed.jsonl).

A round lasts as long as its slowest instance, the dot on the far right, and that is where the large differences between rounds come from. Half of the 50 had answered after 3.5 to 3.9 s on the hosted agent and after 3.4 to 4.3 s on ACA. Of all instances that were started together on both days, 10 of 370 sessions and 7 of 520 sandboxes needed more than 5 s; the slowest session took 6.8 s, the slowest sandbox 11.7 s. If your users wait for many instances at once, plan for a few late ones on both sides, for example with a small reserve that is already running.

**Limits.** 50 was the largest number on both sides. The sibling project started [1,000 ACA sandboxes in one group](../ACA-Sandboxes-Performance/#result-4-1000-sandboxes-in-one-group-in-2968-s-set-by-the-request-pace) in East Asia.

### Result 4: a hosted agent finishes a job that was killed, stopped or left alone

**Input.** A job takes one step per second. On the hosted agent it is a [resilient task](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/long-running-agent-resilience) of the agent server library that writes its progress to the Foundry state store after every step. The essential lines of [`worker_job/main.py`](worker_job/main.py):

```python
@task(name="count")
async def count(ctx: TaskContext[dict]) -> dict:
    store = await FoundryStateStore.get_or_create(STORE)
    item = await store.get_item(ctx.task_id)          # after a crash: the progress so far
    seen = item.value if item else {"done": 0, "lives": []}
```

In the ACA sandbox the job is an ordinary Python process that appends to a file. Three things are then done to each side by [`lifecycle.py`](scripts/lifecycle.py): `kill -9` of the application and 80 s of silence; a stop of the instance after about 10 steps and a start 45 s later; and a job of 240 steps with an idle time of 120 s while nobody calls.

**Result.**

| What happens during the job | Hosted agent | ACA sandbox |
|---|---|---|
| The application is killed | the platform starts a new process after 54, 55, 58 and 68 s, and the job goes on from the step it had reached, without any request | the application did not come back while it was watched for 180 s; the sandbox still says Running, and a stop and start does not help |
| The same, with a restart policy and a health check set over REST | not needed | a new process after 11 s; counter and file start from 0 |
| The instance is stopped for 45 s | a new process goes on from step 10 | the same process goes on with the next step |
| Nobody calls for longer than 120 s | all 240 steps are done; the running task keeps the session active | suspended after step 138; goes on with step 139 once it is woken |

The output of the published script on 23 December, the hosted agent and the sandbox after the same kill, shortened to the fields that matter here:

```text
   19 s  crash  hosted  application killed; nobody sends anything for 80 s
   99 s  crash  hosted  {'new_process_after_s': 54, 'continued_from_step': 9, 'step_when_asked': 33}
    5 s  crash  aca     application killed; nobody sends anything for 80 s
   89 s  crash  aca     {'answers_after_80_s': False, 'state': 'Running', 'answers_after_stop_and_start': False}
```

**What it means.** The hosted agent watches the program and the job; the sandbox watches neither unless you ask for it. Three conditions belong to that:

- **The job has to be a resilient task.** Microsoft's page about it was labelled preview in August 2026 and no longer is. An ordinary background process on a hosted agent does not count as activity: with an idle time of 120 s such sessions were suspended after 128 to 143 s, like the sandboxes after 120 to 144 s.
- **A caller sees the crash of a hosted agent.** Without a job, the first request after the kill waited 61 s and got HTTP 424; the next one, 10 s later, was answered.
- **On ACA you build the recovery.** Create the sandbox over REST with the two settings below (shortened; the full request is in [`lifecycle.py`](scripts/lifecycle.py)). Keep the progress outside the container, for example on a volume, and switch auto-suspend off while a job runs; these two were not tested together with a restart. The Python SDK 1.0.0b3, `aca` 1.0.0-preview.5 and the portal had no field for the two settings.

```json
{"sourcesRef": {"pod": {
  "restartPolicy": "Always",
  "containers": [{
    "name": "app",
    "diskImage": {"id": "<disk-image-id>"},
    "livenessProbe": {"httpGet": {"port": 3000, "path": "/"}, "periodSeconds": 5, "failureThreshold": 2}
  }]
}}}
```

With the health check, a program that was frozen and not dead was replaced too, after 64 s.

**Limits.** The longest job took 4 minutes. The restart policy was tested with two kills and two freezes. The second run confirmed every row: new processes after 54 and 58 s, all 240 steps on the hosted agent, and a sandbox suspended after step 144.

### Result 5: a sandbox is run from the portal, the SDK or the command line; on a session, start, ports and idle time are REST only

**Input.** Every operation that the two portals, the two Python SDKs, the two command lines and the REST APIs offer for an instance was called on objects made for this test, and the effect was read back: a stopped instance had to report that it is stopped, a denied host had to answer HTTP 403. [`operations.py`](scripts/operations.py) repeats the central ones.

**Result.** "CLI" is `azd ai agent` for hosted agents and `aca` for sandboxes. REST is named where it was called directly; the SDK methods and the commands use the same API.

| Operation on one instance | Hosted agent session | ACA sandbox |
|---|---|---|
| Create | portal, SDK, CLI, REST | portal, SDK, CLI, REST |
| Stop, delete | SDK, CLI, REST; the portal can delete or disable only the whole agent | portal, SDK, CLI, REST |
| Start a stopped one | REST (preview); any request also wakes it | portal, SDK, CLI, REST; a request wakes it if the port is set to `OnDemand` |
| Change the idle time while it runs | REST (preview), 120 to 14,400 s | portal, SDK, CLI, REST; can be switched off |
| Run a command, open a terminal | portal and REST (preview), only if the agent version was created with `exec` switched on | portal, SDK, CLI, REST |
| Upload and download files | portal, SDK, CLI, REST; up to 50 MB per file | SDK, CLI, REST, tested with 60 MB; the portal creates folders and deletes files |
| Read the program's log | portal, SDK, CLI, REST | portal, SDK |
| CPU and memory of this instance | not offered; the portal shows the total of the agent | portal, SDK, CLI |
| Open a port | REST (preview), up to 8 ports (a 9th was refused), closed again by a stop; a browser gets HTTP 401 | portal, SDK, CLI, REST; for everyone, for IP ranges or for Entra ID users; stays open after a stop |
| Change the outbound rules | portal (Guardrails) and REST; only new sessions use them | portal, SDK, CLI, REST; the running sandbox follows at once |
| See which hosts were allowed or denied | a query in Application Insights | portal, SDK, CLI |
| Snapshot, copy, save as an image | not offered for a session | portal, SDK, CLI, REST |

How complete the check was, as operations that worked out of the operations offered:

| Way in | Hosted agent: worked / offered | ACA sandbox: worked / offered |
|---|---|---|
| Portal, operations on instances | 14/15 | 22/23 |
| Python SDK, public methods | 24/41; all 10 for sessions and files worked | 70/70 |
| Command line | 39/46 | 84/90 |
| REST operations that the SDK does not have | 16/16 | 13/19 |

What did not work or was not called is listed by name in [`docs/RESULTS.md`](docs/RESULTS.md#every-way-in-and-its-operations). On the hosted side these are mainly optimization jobs, publishing to Microsoft 365 and user authorization; on ACA, connectors to third-party services.

<img src="images/portal-aca-sandbox-list.png" width="900" alt="Azure Container Apps Sandboxes portal, list of sandboxes. Each row has an ID, covered in gray, a state such as Running or Stopped with a stop or start button beside it, labels, source, resources and creation time.">

ACA Sandboxes portal, 22 December: one row per sandbox, and the start or stop button sits beside its state (red frame added). The IDs are covered in gray.

<img src="images/portal-aca-one-sandbox.png" width="900" alt="Azure Container Apps Sandboxes portal, page of one running sandbox. A Stop button at the top right; a terminal in which three steps of the test program are listed; an Egress tab with requests, 50 allowed and 1 denied, the denied one framed in red; at the bottom CPU, memory, storage and network use.">

The page of one sandbox, 22 December: the stop button, a terminal, the outbound requests with the one that was denied, and the CPU and memory of this sandbox. The red frames were added.

<img src="images/portal-foundry-session-view.png" width="900" alt="Microsoft Foundry portal, Traces, Session view of one agent: sessions with their status and version. The rows open a detail panel; there is no button to stop, start or delete a session. The session IDs are covered in gray.">

Microsoft Foundry portal, 23 December: the sessions of one agent with status and version. A row opens a panel with the session's log and files; it has no button to stop, start or delete the session.

<img src="images/portal-foundry-terminal-http-400.png" width="900" alt="Microsoft Foundry portal, terminal tab of a session: after Connect the page shows an error with HTTP 400, because the agent version was deployed without the exec option.">

The first try of a terminal in the Foundry portal, 22 December: HTTP 400, because the agent version had been created without `"compute_primitives": {"exec": true}`. The switch belongs to the version, so it needs a new version, and running sessions do not get it.

<img src="images/portal-foundry-traces.png" width="900" alt="Microsoft Foundry portal, Traces of one agent: each call with its status, duration, tokens and estimated cost.">

What only the hosted agent has, 22 December: a trace of every call with status, duration, tokens and cost, without any code in the program. The tokens are 0 because the program calls no model.

**What it means.** If your team or your own product has to manage single instances, ACA offers nearly everything in the portal, the SDK and the command line, and rules take effect on what is running. Three things are missing there: the portal has no upload, the command line has no program log, and a restart policy is set only over REST. On a hosted agent you manage the agent: versions, one active version, an off switch, traces. For single sessions, plan to call the preview REST operations yourself; `hosted()` in [`common.py`](scripts/common.py) shows the address, the preview header and the token they need.

**Limits.** Products change; the table is the state of 22 and 23 December 2026. The status a hosted agent reports lags: after an idle suspension the API and the portal still said "running" for 205 and 211 s, on ACA for 24 s at most, with a reading every 15 s. This and 10 more observations with a way around each are in [`docs/RESULTS.md`](docs/RESULTS.md#behaviour-to-know).

### What the test does not cover

- **Scale and time:** more than 50 instances at once, load that lasts for hours, jobs longer than 4 minutes.
- **Other settings:** other regions and sizes, large images, hosted agents in your own virtual network (documented, not tested), the JavaScript, TypeScript and .NET SDKs.
- **The agent's own work:** no model, no tool and no framework took part, so the numbers say nothing about the quality or the total time of an agent.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Set-up in a new resource group (step 2) | Azure, Sweden Central, started from a PC | 505 s in one pass; the two image builds took 236 s of it, and 146 s in the second run | registry 0.17 USD per day; the rest costs nothing while idle, except stored snapshots, images and logs |
| Every operation once (step 3) | PC; one instance per side | 62 s | below 0.01 USD |
| Speed, full settings (step 4) | Client sandbox (2 vCPU, 4 GiB) in Sweden Central | 12 minutes 0 seconds, 678 records | below 0.50 USD |
| Job and interruptions (step 5) | PC; up to 12 instances at the same time | 5 minutes 56 seconds | below 0.10 USD |
| Offline tests (step 1) | PC, Windows 11, Python 3.13.17 | 1.7 s for the tests, 105 s for the virtual environment and the packages | no Azure charge |

Where these come from: the times are from 23 December, from the start to the end of each script; the set-up and the tests were timed in the check of the steps, everything else in the second run ([`stages.json`](results/raw/stages.json)). A running instance with 1 vCPU and 2 GiB lists at 0.1353 USD per hour as a hosted agent session and at 0.108 USD per hour as an ACA sandbox ([Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) and [Container Apps pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/), read on 23 December); the costs of steps 3 to 5 are upper estimates from these prices.

For comparison, Azure Cost Management shows 2.20 USD for the resource group of the first run on 22 December (UTC): 1.07 USD for hosted agent compute, 0.97 USD for sandboxes, 0.08 USD for the registry with image builds and 0.08 USD for logs. That day also held all function checks of result 5.

## Choice, Limits and Prices

### Side by side

Both sides run the same kind of sandbox. What differs is which operations each service hands to you, and what it does for you.

<img src="images/official-ignite-brk448-s09.png" width="900" alt="Slide 9 of the public deck of Microsoft Ignite 2026 session BRK448, titled Azure Container Apps Sandboxes. Upper half: Trusted by, with the logos of six organizations. Lower half: Foundation Layer across, followed by five names: Microsoft Foundry Agent Service, Microsoft Copilot Studio, GitHub Copilot experiences, Azure SRE Agent, Azure Container Apps Express.">

Source: slide 9 of the public deck of the Microsoft Ignite 2026 session [BRK448](https://ignite.microsoft.com/en-US/sessions/BRK448), unchanged. See the lower half: Azure Container Apps (ACA) Sandboxes is the foundation layer across Microsoft Foundry Agent Service and four other products. The hosted agent API says so too: reading a session's compute returned `"provider": "aca_sandboxes"` on 23 December 2026. (The organizations in the upper half are Microsoft's references and had no part in this test.)

| What you compare | Foundry hosted agent | ACA sandbox | Which is better | Evidence |
|---|---|---|---|---|
| New instance until its first answer | 1.96 s | 1.74 s | ACA, by about 0.2 s | ACA faster in 20 of 20 rounds, in the second run in 20 of 20 |
| A request to a stopped instance until its answer | 1.99 s, memory lost, file kept | 0.40 s, memory and file kept | ACA | ACA faster in 19 of 20 rounds, in the second run in 19 of 20; in each run one ACA answer took about 5.5 s |
| A command on a running instance (`echo`) | 309 ms | 39 ms | ACA | ACA faster in 50 of 50 rounds, in the second run in 50 of 50 |
| A request to the running program, Entra ID token checked on both | 112 ms | 9 ms | ACA | ACA faster in 50 of 50 rounds, in the second run in 50 of 50 |
| 50 new instances at the same moment, until the last one answers | 5.09 to 7.48 s; 11 to 19 of the 50 were first refused with HTTP 429 | 4.22 to 11.85 s; none refused | no clear winner in time; ACA needs no second attempt | both runs: 6 rounds on the hosted agent, 9 on ACA; the refusals follow the documented limit |
| The application is killed during a job | the job goes on by itself in a new process after 54 to 68 s | the application stays down unless you set a restart policy, which only the REST API takes | hosted agent | the job came back after 4 of 4 kills on the hosted agent and after 0 of 3 on ACA |
| Nobody calls for longer than the idle time during a job | all 240 steps done | suspended in the middle; goes on after the next call | hosted agent | 2 of 2 jobs per side |
| Stop, start, run commands and open ports on one instance | partly SDK and command line, partly only preview REST | portal, SDK, command line and REST | ACA | every operation called |
| Versions, switching an agent off, a trace of every call | built in | not offered; one sandbox can be disabled over REST | hosted agent | every operation called |

### Which one fits which case

| Your case | Take | Why, from the results |
|---|---|---|
| A coding assistant or code execution with many short commands | ACA Sandboxes | 39 ms per command against 309 ms; memory survives a stop |
| Your own platform that starts, stops, limits and watches single instances | ACA Sandboxes | start, stop, idle time, ports and outbound rules in the portal, the SDK and the command line; rules act on running sandboxes |
| An agent for business users that needs versions, a way back and a record of each call | Hosted agent | versions, one active version, an off switch and traces are built in |
| Long background jobs without writing your own recovery | Hosted agent | the job went on by itself after a kill, a stop and an idle period |
| A deployment in Hong Kong (East Asia), Mexico Central, North Europe or West US 2 | ACA Sandboxes | hosted agents are not listed there |

Both can work together: Microsoft describes a pattern in which the agent runs in one place and [its commands run in ACA sandboxes](https://techcommunity.microsoft.com/t5/core-infrastructure-and-security/isolating-ai-agent-code-execution-with-azure-container-apps/ba-p/4580819), and [Copilot-Harness-LangGraph-ACA-Sandbox](../Copilot-Harness-LangGraph-ACA-Sandbox/) in this repository is a deployable example.

### Limits, prices and regions

<img src="images/official-ignite-brk448-s08.png" width="900" alt="Slide 8 of the public deck of Microsoft Ignite 2026 session BRK448, titled Azure Container Apps Sandboxes, Generally Available. Three columns: Secure microVMs, hardware-isolated, networking, identity; Short-lived and long running agentic workloads with context preserved; Run ultrafast bursty executions with no idle compute cost.">

Source: slide 8 of the same deck, unchanged. ACA Sandboxes is generally available, and the product group names three properties: hardware-isolated microVMs, context that is preserved, and no compute cost while idle. What "context preserved" means after a stop, a crash and an idle period, on this service and on hosted agents, is measured in [Result 1](#result-1-a-stopped-sandbox-answers-after-040-s-with-its-memory-a-stopped-session-after-199-s-without-it) and [Result 4](#result-4-a-hosted-agent-finishes-a-job-that-was-killed-stopped-or-left-alone).

| What Microsoft documents | Hosted agent | ACA Sandboxes |
|---|---|---|
| Status | [generally available](https://learn.microsoft.com/en-us/agent-framework/hosting/foundry-hosted-agent); commands, ports, start and idle time per session in preview | [generally available](https://techcommunity.microsoft.com/t5/apps-on-azure-blog/azure-container-apps-sandboxes-now-generally-available/ba-p/4559125); Python SDK 1.0.0b3 |
| Largest instance | [16 vCPU, 32 GiB](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#sandbox-sizes) | [16 cores, 32 GiB](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview#resource-tiers) |
| Running at the same time, default in Sweden Central | [2,000 sessions](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#default-service-limits) per subscription | [300 cores](https://sandboxes.azure.com/docs/sandboxes/limits) per subscription and region |
| Requests | [30 per second](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#request-rate-limits) and project for creating, starting and running commands | [3,000 per minute](https://sandboxes.azure.com/docs/sandboxes/limits) per subscription and region |
| Idle time | [2 to 240 minutes](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#scaling-and-right-sizing), default 15 | your choice per sandbox, or none |
| Storage you can attach | [none](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#use-your-own-storage); `$HOME` and a key-value [state store](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/agent-state-store) are kept | [Blob volumes](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview#volumes) shared by several sandboxes, data disks for one |
| Price of 1 vCPU and 2 GiB while running, Sweden Central | 0.1353 USD per hour | 0.108 USD per hour, plus storage of snapshots and images |
| Regions | [31](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#region-availability) | [25](https://sandboxes.azure.com/docs/sandboxes/regions), 21 of them also have hosted agents |

Read on 23 December 2026. Neither side charges compute for a stopped or suspended instance.

## Steps

Repeat the test in your own subscription. Each step says where it runs and what you will see.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Your PC | Get the code, install the packages, run the offline tests | `git sparse-checkout`, `pip install -r requirements.txt`, `python -m unittest discover -s tests` | 2 minutes, plus the download of the code |
| 2 | Your PC, then Azure | Create the resource group with everything the test needs | `python scripts/setup.py` | 6 to 9 minutes |
| 3 | Your PC | Do every everyday operation once on both sides | `python scripts/operations.py` | 1 minute |
| 4 | A client sandbox in the region, started from your PC | Measure the speed | `python scripts/run_in_region.py` | 4 minutes for the short form, 12 minutes for the full one |
| 5 | Your PC | Kill, stop and leave a running job alone | `python scripts/lifecycle.py` | 6 minutes |
| 6 | Your PC | Put your numbers beside the published ones | `python scripts/build_results.py --run runs/first` | a few seconds |
| 7 | Your PC, then Azure | Delete everything | `python scripts/remove.py --yes` | not timed |

**Prerequisites.** Git 2.25 or later, Python 3.13 or later and the [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli); tested with Git 2.56, Python 3.13.17 and Azure CLI 2.91.0 in PowerShell 7 on Windows 11. An Azure subscription in which you may create resources and assign roles: Owner, or Contributor together with User Access Administrator. A region that offers both services, such as Sweden Central. The default quotas are enough: the largest step uses 50 vCPU per side for some seconds.

**Execution boundary.** On 23 December 2026, steps 1 to 3 ran as written in an empty folder with a copy of this project, a new virtual environment and a new resource group, and steps 4 to 6 in the resource group of the second run. After publication, step 1 ran again from a fresh clone of this repository. Step 7 ran only without `--yes`, which lists what would be deleted; the deletion itself was not carried out, because the resource groups are kept.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Hosted-Agent-vs-ACA-Sandboxes
cd Agents/Foundry-Hosted-Agent-vs-ACA-Sandboxes
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover -s tests
```

Expected: the last lines are `Ran 27 tests` and `OK`. The tests need no Azure sign-in. They start the test program with a stand-in for the web server, count three steps, start it again and check that memory begins at 0 while the file still has 3.

### 2. Create the resources

```powershell
az login
az account set --subscription "<subscription-id>"
python scripts/setup.py --resource-group rg-hosted-vs-aca --location swedencentral
```

The script creates a container registry, builds the two images there, creates a Foundry account and project with three hosted agents and Application Insights, a sandbox group, the same image as a disk image of the group, a snapshot and a stopped client sandbox. It assigns 6 roles: yours, and those with which the two services pull the image and the client calls both. Expected, with your own times:

```text
   32 s  resource group and registry ready
  138 s  Foundry project ready, traces go to Application Insights
  ...
  505 s  DONE, settings are in settings.json
```

`settings.json` holds your resource names and IDs for the next steps; Git ignores it. Running the script again reuses what exists.

### 3. Do every operation once

```powershell
python scripts/operations.py
```

Expected: 35 lines and `35 operations, 0 refused`. The second column says whether the Python SDK has the operation or REST is needed. Four of the lines, from 23 December, shortened at the end:

```text
hosted start                                 REST  ok   2.24 s  running
hosted memory and file after stop and start  REST  ok   0.56 s  {"steps_in_memory": 0, "steps_on_disk": 3, ...}
aca    start                                 SDK   ok   0.76 s  Running
aca    memory and file after stop and start  SDK   ok   0.32 s  {"steps_in_memory": 3, "steps_on_disk": 3, ...}
```

`python scripts/operations.py --sdk-methods` lists the methods of the installed SDKs without calling Azure.

### 4. Measure the speed

```powershell
python scripts/run_in_region.py --tag first
```

The script starts the client sandbox, copies [`perf.py`](scripts/perf.py) into it, prints each measurement and copies the records to `runs/first/perf.jsonl`. Expected at the end: `EXIT 0`, a line such as `678 records, 0 failed`, and `client sandbox: Stopped`. For a first look, the short form takes 4 minutes: add `--rounds 5 --ops 10 --files 2 --burst 10 --bursts 1` and another `--tag`.

### 5. Interrupt a running job

```powershell
python scripts/lifecycle.py --tag first
```

Expected: one line per finding, like the four lines under [result 4](#result-4-a-hosted-agent-finishes-a-job-that-was-killed-stopped-or-left-alone), and at the end `12 results, 0 failed -> runs/first/lifecycle.json`. `--cases crash` runs only the kills and takes 2 minutes.

### 6. Compare

```powershell
python scripts/build_results.py --run runs/first
```

Expected: the path of `runs/first/report.md`. It holds your medians, minimums and maximums beside the published ones, and what happened to your jobs.

### 7. Remove everything

```powershell
python scripts/remove.py
python scripts/remove.py --yes
```

The first command only lists the resources and stops. The second deletes the resource group with everything in it and the soft-deleted Foundry account, and ends with `resource group exists: False`. Until then the registry costs 0.17 USD per day; stopped instances cost no compute.

### If a step stops

- **`register these resource providers first`** (step 2): the subscription has never used one of the services. Run the `az provider register` commands of the message, wait a minute and start the script again.
- **`permission is not active yet, next try in 20 s`** (step 2): a new role assignment needs time. The script waits up to 15 minutes; no action is needed. After `failed:` read the message behind it; most often you may not assign roles.
- **`settings.json is missing`** (steps 3 to 7): run step 2 first, in the same folder.
- **`runs/first/perf.jsonl exists`** (steps 4 and 5): every run needs its own `--tag`, so that no result is overwritten.
- **`"code": "session_not_ready"` with HTTP 424** from a hosted agent: the program inside the session is not running, for example after a crash. Wait 10 s and send the request again.
- **HTTP 429 `rate_limit_exceeded`** in step 4: the script waits 1 s, tries again and counts it. If it keeps coming, other clients use the same Foundry project.
