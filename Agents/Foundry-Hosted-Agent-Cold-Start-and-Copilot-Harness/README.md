# Foundry Hosted Agents and the Copilot Harness: Cold Start, Memory Snapshots and Resume, Measured

[![Measured](https://img.shields.io/badge/measured-28%20Nov%202026%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Cold start](https://img.shields.io/badge/cold%20start%20median-2.39%20s%20%E2%86%92%200.84%20s%20with%20a%20memory%20snapshot-0078D4)](#result-1-a-memory-snapshot-cuts-the-cold-start-of-a-new-session-to-about-one-second)
[![Recorded requests](https://img.shields.io/badge/recorded%20requests-463-0078D4)](results/summary.json)
[![Run it](https://img.shields.io/badge/run%20it-Python%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

At Ignite 2026 Microsoft announced two things for agents that run in Microsoft Foundry: memory snapshots, which let a hosted agent start a new session from a prepared copy of its running process, and the Microsoft Copilot harness, which runs a prompt agent with skills, a shell and files in a sandbox that Microsoft manages. A team that chooses between bringing its own agent code (a hosted agent) and configuring a managed one (a Copilot harness agent) needs numbers it can check:

1. How long does a new hosted-agent session take to start, with and without a memory snapshot, and does it match the "P90 1.3 seconds" that Microsoft quoted?
2. Where does that time go?
3. When is the memory snapshot taken, and do sessions share the same prepared process?
4. What does a hosted-agent session keep when it comes back after sitting idle: its files, its process memory?
5. How does a Copilot harness conversation behave on its first turn, on later turns and after sitting idle?
6. Can a Copilot harness agent call a hosted agent, and does Microsoft's BRK240 sample work as written?

This test answers them with measurements made on 28 November 2026 in one Foundry project in Sweden Central: five hosted agents (a small probe agent and the Deal Economics agent of Microsoft's BRK240 sample, each with and without a memory snapshot, and one probe agent whose restore hook fails on purpose) and one Copilot harness agent built from the same sample. The answers are under [Results](#results). The setup, the method, every run and what was not tested are in [`docs/RESULTS.md`](docs/RESULTS.md). To repeat the test in your own project, follow the [Steps](#steps).

<img src="images/official_BRK243_slide8.png" width="900" alt="Microsoft slide titled Prompt agents or hosted agents. Left: Prompt agents, define the agent; Microsoft maintains the orchestration. Right: Hosted agents, bring your own code and harness. Three rows with columns What you supply, Orchestration, Best fit. Row 1, Responses API-based, generally available: instructions and tools plus knowledge sources; Microsoft-managed loop on Foundry-managed infrastructure; fastest path when prompts, tools and knowledge meet the need. Row 2, Copilot harness, public preview: skills and agent files plus instructions and tools, scripts packaged as skills; managed harness, Microsoft maintains it, you don't modify it; long-running work, skills, sandbox or source-controlled agents. Row 3, Hosted agents, generally available: agent code and harness plus dependencies in your framework; you maintain orchestration, Foundry runs the infrastructure; custom orchestration, framework choice or harness control.">

How Microsoft presents the agent types: slide 8 of the Ignite 2026 session BRK243, "How much should you own? Choosing the right agent architecture" ([session page](https://ignite.microsoft.com/en-US/sessions/BRK243), [slides](https://medius.microsoft.com/video/asset/PPT/8ed62341-3a6a-4d9d-af8d-ffecad34b07f)), shown whole and unchanged. In the recording the speaker calls the Copilot harness "managed": "we manage the harness for you is why I tend to call this side managed. On the right, you see hosted. That is where we host the harness that you provide to us" (4:58 to 5:11, [captions of the recording](https://medius.microsoft.com/video/asset/Caption/8ed62341-3a6a-4d9d-af8d-ffecad34b07f)). This test covers the Copilot harness row and the hosted agents row.

<img src="images/official_BRK240_recording_23m44s.png" width="900" alt="Frame of the BRK240 recording: a slide titled Hosted agents announcements with four items. Generally available: more concurrent sessions with shared subnet IPs. Public preview: faster cold starts with memory snapshots. Public preview soon: deploy hosted agents to your own AKS. Public preview: publish autonomous agents with Microsoft 365 accounts.">

What Microsoft announced: a frame of the public recording of the Ignite 2026 session BRK240, "Build and scale the next generation of AI agents in Microsoft Foundry" ([session page](https://ignite.microsoft.com/en-US/sessions/BRK240), [recording](https://medius.microsoft.com/Embed/video-nc/350e7c06-2901-4dbc-9559-2dd70e8999c1)), at 23:44, unchanged. The speaker says: "Next, we're announcing faster cold start time with memory snapshots, now in public preview. Based on our benchmark, our cold start time with memory snapshots for P90 is 1.3 seconds." (23:35 to 23:50, [captions of the recording](https://medius.microsoft.com/video/asset/Caption/350e7c06-2901-4dbc-9559-2dd70e8999c1)). The session's [repository](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry) holds the Deal Economics agent and the Deal Desk harness agent that this test reuses.

<img src="images/test-topology-en.png" width="900" alt="Test setup diagram. Left frame, test PC (Windows) in China over the internet: Python scripts with azure-ai-projects 2.11.0; a dashed box Client clock, from sending the request to the first server-sent event and to the last one; evidence rows to analyze.py to summary.json. Right frame, Microsoft Foundry project in Sweden Central: project endpoint with the Responses protocol of each agent; hosted agents, five versions of our own code (probe agent snapshot off, on, on with a failing after-restore hook; BRK240 Deal Economics agent snapshot off, on), each session in its own micro-VM, snapshot taken once per version while it is prepared; Copilot harness agent (gpt-5.5, skills pricing-policy and counterproposal, shell and file tools, one workspace per conversation) calling the hosted agent through a project connection with the project's managed identity; model deployment gpt-5.5; a dashed box Service clock, the platform's own split from the x-ms-debug-latency headers.">

What the figure shows: where each request went and where times were taken. The client clock gives the times a caller sees; the service clock, the `x-ms-debug-latency-*` headers that Microsoft documents in [Debug a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/debug-hosted-agent#diagnose-invocation-latency), splits each start into platform work, micro-VM setup, container readiness and the agent's own response. It is an original explanatory diagram.

Four things to know before you rely on a number:

- **One project, one region, one day, one client.** Every hosted agent had 1 vCPU, 2 GiB and an idle timeout of 120 s. Each script sent its requests one at a time, but runs were interleaved, and twice requests of two runs were in flight together ([Runs that overlapped](docs/RESULTS.md#runs-that-overlapped)). Cold start is computed as a difference within each session, so the network between the PC and Sweden Central cancels out on an open connection, but load, other regions and larger images were not tested.
- **A request that opened a new connection is left out.** The scripts send the requests of a run over one HTTPS connection. The first request of each run, and the first after the client had paused for 300 s or more, also had to open a new connection: the client's time to the response headers exceeded the service's own count by 1.8 s to 4.5 s, against 0.32 s (median) for the other requests. These 13 requests are kept out of the latency statistics on this page and listed in [The client's connection](docs/RESULTS.md#the-clients-connection). Measured separately from the same PC, a GET on a new connection took 2.30 s against 0.40 s on an open one, and the open connection was gone after a pause of 180 s (still there after 120 s). A caller that calls an agent less often than that would pay this on every call, on top of the start times below; this reading is ours, from this PC only.
- **Both features are in public preview** (the BRK240 slide above and the BRK243 slide). Microsoft Learn's page [Enable memory snapshots for hosted agents](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-hosted-agent-memory-snapshots) carries the preview notice, and the Copilot harness is a preview option of prompt agents.
- **This is a timing and behaviour test, not a cost test.** The 28 November 2026 run made 463 recorded requests (315 to hosted agents, 34 harness turns, 106 reads of stored latency values, 8 session status reads) and three portal runs; model tokens and active sessions are billed, and what the 28 November 2026 run cost was not measured.

## Results

Six results:

1. [A memory snapshot cuts the cold start of a new session to about one second](#result-1-a-memory-snapshot-cuts-the-cold-start-of-a-new-session-to-about-one-second): median 2.39 s without and 0.84 s with a snapshot for the probe agent, 3.88 s and 1.08 s for Microsoft's Deal Economics agent; P90 with a snapshot 1.48 s and 1.37 s, against Microsoft's 1.3 s.
2. [The time saved is the container's own start](#result-2-the-time-saved-is-the-containers-own-start): container readiness drops from 1,114 ms to 85 ms (probe) and from 2,704 ms to 70 ms (Deal Economics), as the service reports it.
3. [The snapshot is taken once, while the version is deployed](#result-3-the-snapshot-is-taken-once-while-the-version-is-deployed): all 62 requests to the snapshot version ran in one process that started 87.5 s before the first request, inside the deployment.
4. [After idle, a hosted session restarts; with a snapshot it also loses its files](#result-4-after-idle-a-hosted-session-restarts-with-a-snapshot-it-also-loses-its-files): without a snapshot a file in `$HOME` survived 4 of 4 times, with a snapshot 0 of 4; process memory 0 of 4 either way. A failing restore hook returns `session_restore_failed`.
5. [A Copilot harness conversation is paused when idle and resumes where it left off](#result-5-a-copilot-harness-conversation-is-paused-when-idle-and-resumes-where-it-left-off): 9 of 9 resumes kept the sandbox running from where it stopped (files 5 of 5, a background process 2 of 2); on an open connection the first event after idle took 1.90 s (median of 4 turns).
6. [The harness agent calls the hosted agent, after one change to Microsoft's sample](#result-6-the-harness-agent-calls-the-hosted-agent-after-one-change-to-microsofts-sample): the OpenAPI tool needs a project connection; the sample's inline managed-identity auth is rejected.

Where they come from: measurements recorded on 28 November 2026 in one Microsoft Foundry project in Sweden Central (463 API requests and 3 portal runs). See [`docs/RESULTS.md`](docs/RESULTS.md) for the setup, method and every run, [`docs/TESTING.md`](docs/TESTING.md) for the scripts and offline checks, and [`results/summary.json`](results/summary.json), [`results/rows/`](results/rows/) and [`results/portal_runs.json`](results/portal_runs.json) for the raw data.

### Result 1: a memory snapshot cuts the cold start of a new session to about one second

<img src="images/cold-start-en.png" width="900" alt="Dot chart of cold start per session in seconds, 0 to 6. Probe agent snapshot off: 19 sessions, median 2.39 s, P90 2.63 s, plus one hollow dot at 5.14 s for the first session of its run, which also opened the client's connection. Probe agent snapshot on: 20 sessions, median 0.84 s, P90 1.48 s. Deal Economics snapshot off: 7 sessions, median 3.88 s, P90 4.55 s, plus one hollow dot at 5.72 s. Deal Economics snapshot on: 8 sessions, median 1.08 s, P90 1.37 s. A dashed red line at 1.3 s marks BRK240's P90 with memory snapshots.">

One dot per session. Cold start of one session = the time to the first server-sent event of its first request, minus the mean of the same session's two warm requests. The first event is sent before the agent calls a model, so model time is not in it. The hollow dots are the first session of each run, whose request also opened the client's connection; they are not in the table (see [The client's connection](docs/RESULTS.md#the-clients-connection)).

| Agent, memory snapshot | Sessions in the statistics | Cold start, median | Cold start, P90 | Cold start, slowest | Sessions over 2 s |
|---|---|---|---|---|---|
| Probe agent, off | 19 of 20 | 2.39 s | 2.63 s | 2.93 s | 19 |
| Probe agent, on | 20 of 20 | 0.84 s | 1.48 s | 2.36 s | 1 |
| Deal Economics (BRK240), off | 7 of 8 | 3.88 s | 4.55 s | 5.06 s | 7 |
| Deal Economics (BRK240), on | 8 of 8 | 1.08 s | 1.37 s | 1.44 s | 0 |

What to look at:

- **The larger the agent's startup, the more a snapshot saves.** The probe agent imports two packages; Deal Economics also loads the Agent Framework, its pricing engine and a deal register, and its cold start without a snapshot is longer (3.88 s against 2.39 s). With a snapshot both are close to 1 s.
- **Microsoft's P90 of 1.3 s and ours are close but not the same measurement.** BRK240 gives no method. Ours is a client-side difference that excludes the network; the service's own count for the same kind of start, from the request's arrival to its response headers, is in result 2. Our P90 is interpolated linearly between the ranked sessions; with 7 or 8 sessions (Deal Economics) it lies between the two slowest, and the nearest-rank method would report the slowest instead: 1.44 s with a snapshot, 5.06 s without. The probe agent's 1.48 s rests on two sessions measured while the harness agent was being set up in the same project ([Runs that overlapped](docs/RESULTS.md#runs-that-overlapped)).
- **What a caller waits for in total.** A new Deal Economics session answered "Model Northwind's ask." in 8.81 s without and 6.22 s with a snapshot (medians, first request of a session, model call included); later requests in the same session took 4.54 s and 4.70 s. The snapshot shortens the start, not the model call.
- **The first session after a deployment** took 2.18 s with a snapshot (probe agent, one session). The version without a snapshot was the first request of its run, on a new connection, so its 5.77 s is not comparable.
- **Deployment itself** (create call to `active`) took 81.2 s to 115.9 s for the five versions; the snapshot versions were not slower (81.2 s and 105.5 s, against 115.9 s and 94.2 s without), one deployment each.

### Result 2: the time saved is the container's own start

<img src="images/latency-breakdown-en.png" width="900" alt="Stacked bars in milliseconds, mean over n requests, from the x-ms-debug-latency headers. Probe agent snapshot off, new session, n=9: preprocessing 104, infrastructure setup 1,352, container readiness 1,114, container response 280, total 2,849 ms. Probe agent snapshot on, n=10: 110, 585, 85, 424, total 1,203 ms. Deal Economics snapshot off, n=4: 106, 1,111, 2,704, 266, total 4,186 ms. Deal Economics snapshot on, n=5: 256, 618, 70, 394, total 1,338 ms. Probe snapshot off resumed after idle, n=1: total 2,465 ms. Probe snapshot on resumed after idle, n=2: total 1,313 ms. Warm request in a running session, n=20: total 220 ms.">

Each request in this set carried `x-ms-debug-latency-enabled: true`, and the service answered with its own split, in milliseconds. The four parts add up to `x-ms-debug-latency-response-begin-ms`, the time from the service accepting the request to sending the response headers, so the bars show means. Reading the same responses back later with a GET returned the same values for 106 of 106 responses. The requests that also opened the client's connection are left out: one in each snapshot-off set and one resume.

| Session start, as the service reports it | Requests | Platform preprocessing | Infrastructure setup (micro-VM) | Container readiness | Container response | Total until response headers |
|---|---|---|---|---|---|---|
| Probe agent, snapshot off: new session (`cold`) | 9 | 104 ms | 1,352 ms | 1,114 ms | 280 ms | 2,849 ms |
| Probe agent, snapshot on: new session (`cold`) | 10 | 110 ms | 585 ms | 85 ms | 424 ms | 1,203 ms |
| Deal Economics, snapshot off: new session (`cold`) | 4 | 106 ms | 1,111 ms | 2,704 ms | 266 ms | 4,186 ms |
| Deal Economics, snapshot on: new session (`cold`) | 5 | 256 ms | 618 ms | 70 ms | 394 ms | 1,338 ms |
| Probe agent, snapshot off: after idle (`resume`) | 1 | 101 ms | 901 ms | 1,096 ms | 367 ms | 2,465 ms |
| Probe agent, snapshot on: after idle (`resume`) | 2 | 127 ms | 596 ms | 51 ms | 540 ms | 1,313 ms |
| Probe agent: request in a running session (`warm`) | 20 | 103 ms | none | none | 117 ms | 220 ms |

What to look at:

- **Container readiness is what the snapshot removes**: the time from the micro-VM's creation until the container reports ready. Without a snapshot that is the Python process starting and importing; with a snapshot it is a restore of 51 to 85 ms on average.
- **The micro-VM was also set up faster for snapshot versions** (585 ms against 1,352 ms, 618 ms against 1,111 ms). Why is not documented; the numbers are what the service reported.
- **A resumed session costs about as much as a new one**, because the process starts again (result 4).

### Result 3: the snapshot is taken once, while the version is deployed

The probe agent sets a random value, `startup_nonce`, and records its process start time before it starts serving. Learn says: "Memory snapshots move reusable initialization into agent-version preparation. Foundry captures the initialized process as a shared startup baseline, then restores that baseline for new session sandboxes."

| Probe agent version | Requests | Different process start times seen | Process start | Deployment window (create call to `active`) |
|---|---|---|---|---|
| Snapshot on | 62 | 1 | 13:58:42 UTC, 87.5 s before the first request | 13:57:25 to 13:58:46 UTC |
| Snapshot off | 62 | 21 | a new one in every session, after its first request arrived | 13:56:50 to 13:58:46 UTC |

<img src="images/ui_hosted_snapshot_on_playground.png" width="900" alt="Foundry portal, agent ha-echo-on, Playground. The message ping is answered with JSON: echo ping, file_token null, memory_token null, memory_writes 0, restored_at a timestamp, restores 1, startup_nonce 243b91cfdb0ed559, startup_wall a timestamp, proc_uptime_s 3, pid 36, host adc-sandbox, home /root. On the right a Logs panel with a Log stream for the session, whose ID is covered.">

The same check in the Foundry portal, about an hour after the API runs: a new Playground session of the snapshot version answers with the same `startup_nonce`, 243b91cfdb0ed559, that all 62 API requests reported, and `restores: 1`, set by the after-restore hook. The session ID is covered.

<img src="images/ui_hosted_snapshot_off_playground.png" width="900" alt="Foundry portal, agent ha-echo-off, Playground. The message ping is answered with JSON: restored_at null, restores 0, startup_nonce d9121cccf26900d1, proc_uptime_s 2.62, home /home/session.">

The version without a snapshot in the same Playground: a value of `startup_nonce` that no other session had, `restores: 0`, and a process that has been up 2.62 s, because it started for this session. Its home directory is `/home/session`, the session's persistent filesystem; the snapshot version runs as `/root`.

### Result 4: after idle, a hosted session restarts; with a snapshot it also loses its files

Each session wrote a random token to `$HOME/state.txt` and to process memory, sat idle (medians 326 s and 328 s; the idle timeout was 120 s), and was then called again with the same `agent_session_id`. Learn warns: "A memory snapshot is a prepared starting point, not a checkpoint of an ongoing session." and "Snapshot-enabled sessions don't preserve changes to process memory or local files, including `$HOME`, across this idle-and-resume cycle."

| Probe agent, memory snapshot | Sessions | First event after idle, median | Next request | File in `$HOME` kept | Value in process memory kept | Process after resume |
|---|---|---|---|---|---|---|
| Off | 4 | 3.03 s | 0.55 s | 4 of 4 | 0 of 4 | new process, up 1.84 s (median) |
| On | 4 | 1.95 s | 0.63 s | 0 of 4 | 0 of 4 | the version's snapshot again: same startup value 4 of 4 |

What to look at:

- **Neither kind keeps the process.** Without a snapshot the session keeps its files and starts a new process; with a snapshot it starts again from the version's snapshot, so files written during the session are gone too. State that must survive idle belongs outside the sandbox, as Learn says.
- **The session API kept saying `active`.** A GET of each session after the idle wait still returned `active` for 8 of 8 sessions, although the next request started a new process.
- **A failing restore hook stops the session.** The version whose after-restore hook raises an error answered its first request with HTTP 400 after 3.84 s: `session_restore_failed`, "The agent's after-restore hook failed, so the restored session cannot serve requests. The hook returned HTTP status 500." This is step 6 of Learn's check list under [Check latency and restore behavior](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-hosted-agent-memory-snapshots#check-latency-and-restore-behavior).

### Result 5: a Copilot harness conversation is paused when idle and resumes where it left off

<img src="images/harness-idle-en.png" width="900" alt="Dot chart. x axis: idle time of the conversation, 0 to 26 minutes. y axis: how far the sandbox's /proc/uptime moved, 0 to 1,600 s. A dashed line shows where the dots would lie had the sandbox kept running. The nine dots lie between 128 and 195 s at idle times of about 4, 7, 10, 20 and 25 minutes. Legend: scenario conversation idle 20 and 25 min, file kept; 3 new conversations idle 10 min, token file kept; 2 new conversations idle 7 and 4 min, background process still running.">

Every turn of the harness agent went to its agent endpoint with a conversation, as Learn requires for harness agents. In the turns after idle the agent ran `cat /proc/uptime` in its sandbox and read a file, or checked a background process, that an earlier turn of the same conversation had created.

| Copilot harness turn | Turns | First event, median | Service's session start type |
|---|---|---|---|
| First turn of a new conversation | 12 | 2.69 s | `cold` |
| Later turn, conversation active | 5 | 0.62 s | |
| Turn after the conversation sat idle 4 to 10.5 minutes, client connection open | 4 | 1.90 s (fastest 1.78 s, slowest 2.00 s) | `resume` |
| Turn after the conversation sat idle 4 to 25 minutes, client's first request after its own pause (new connection) | 5 | 4.88 s (fastest 4.54 s, slowest 8.03 s) | `resume` |
| Turn right after such a resume | 5 | 0.94 s | `warm` |

What to look at:

- **The sandbox is paused, not restarted.** Over 9 idle periods of 257 s to 1,507 s, the sandbox's uptime moved only 128 to 195 s (median 142 s) and was never reset. The sandbox keeps running for about two to three minutes after a turn, then stops counting until the next turn; this reading of the numbers is ours. Learn says Foundry can idle and resume the sandbox but gives no timing.
- **What survived, and what Learn promises.** The file written before idle was read back 5 of 5 times, and a `sleep` process started before idle was still running with the same process ID 2 of 2 times. Learn promises only the workspace: "Foundry can idle, resume, or replace the sandbox without changing the conversation. Workspace state survives normal idle, resume, and replacement operations." ([Use the Microsoft Copilot harness with prompt agents](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#understand-conversations-workspaces-and-sandboxes)). A replaced sandbox would not keep a process, and Learn advises keeping important outputs in Foundry Files or another durable service. A hosted agent with a snapshot does not even keep the files (result 4).
- **Waking a paused conversation takes about 2 s.** On an open connection the turn after idle answered in 1.78 s to 2.00 s, against 0.62 s for a turn in an active conversation. The 5 slower turns were the client's first request after its own pause of 4 to 25 minutes and also opened a new connection. For the 3 of them that carried the latency headers the service counted 2,621 ms to 3,573 ms, against 1,467 ms to 1,683 ms on an open connection, mostly more platform preprocessing (1,227 ms to 2,061 ms); the rest of their time passed outside the service's count.
- **A new conversation does not start from scratch either.** At its first shell command the sandbox had been up 6 to 8 s longer than the conversation existed, the service reported container readiness of 143 ms on average (n=5), and the sandbox's `data` and `outputs` folders dated from 14:03:46 UTC, while the agent version was being created. Learn does not say how the harness prepares sandboxes; a snapshot restore and a pool of prepared sandboxes both fit these observations.
- **Conversations are isolated.** A new conversation looked for the file of the scenario conversation and did not find it.
- **No container to build.** The harness agent was `active` 28.9 s after the create call; a hosted agent version took 81.2 s to 115.9 s.

### Result 6: the harness agent calls the hosted agent, after one change to Microsoft's sample

<img src="images/ui_harness_tools_skills.png" width="900" alt="Foundry portal, agent deal-desk-harness: Tools section with deal_economics, OpenAPI tool, and Harness tools, built-in tool; below it the skills counterproposal and pricing-policy.">

The harness agent of this test, in the Foundry portal: the OpenAPI tool `deal_economics`, which calls the hosted agent `deal-economics-on`, the built-in harness tools (shell and file read/write on; web and subagents off, as in BRK240) and the two skills from the BRK240 repository.

<img src="images/ui_harness_playground_reply.png" width="900" alt="Foundry portal Playground of deal-desk-harness. The answer: Decision, counter or escalate for human approval; the Deal System toolbox is not connected in this environment. Ask: 18% rebate, Net-90, 24-month price protection, $1.2M MDF gives GM 26.4%, 5.6 pts below the 32.0% floor; required approver Morgan, CFO. Recommended counter: 12% rebate plus 2% growth kicker, Net-60, 12-month price protection with CPI cap, $900K MDF gives GM 33.1% and 85.1% of asked customer value retained; required approver Dana, VP Finance. Under the answer: gpt-5.5, 25s, 95565t, and the steps skill, function, message, openapi_call, openapi_call_output, view.">

<img src="images/ui_harness_trace.png" width="900" alt="Foundry portal trace of the same run: status Completed, duration 25 s, and the list of steps in order: skill, function, message, skill, function, openapi_call, openapi_call_output, view and more, with the input and output of the run.">

The same question asked in the portal Playground, and the portal's trace of that run: the harness loaded the skills, called the hosted agent through the OpenAPI tool and polled for its result; the answer took 25 s and 95,565 tokens. Asked through the API, the same question took 28.9 s, 11 tool calls and 144,442 input tokens, 119,808 of them served from the prompt cache. Both runs gave the ask's gross margin as 26.4% against the 32% floor and recommended a counter at 33.1%. Conversation and response IDs are covered.

What to look at:

- **The one change.** BRK240 gives the OpenAPI tool `managed_identity` auth. For a harness agent the service refused it: "OpenAPI tools on an agent with kind 'prompt' and a managed Copilot harness do not support 'managed_identity' auth. Use 'project_connection' auth with a project managed identity connection instead." The fix: an OpenAPI project connection with auth type `ProjectManagedIdentity` and audience `https://ai.azure.com`, the role Foundry Agent Consumer for the project's managed identity on the project, and `project_connection` auth in the tool ([`scripts/harness_connection.py`](scripts/harness_connection.py), [`scripts/harness_setup.py`](scripts/harness_setup.py)).
- **What was left out.** The sample's Deal System toolbox runs on the presenter's PC behind a dev tunnel; it was not deployed, the instructions tell the agent so, and the answers say "The Deal System toolbox is not connected in this environment". The harness model was gpt-5.5 instead of the sample's gpt-6.1-sol.

| You want | Read |
|---|---|
| the test setup, the method, every run, and what was not tested | [`docs/RESULTS.md`](docs/RESULTS.md) |
| what each script does, what the offline tests check and what they do not prove | [`docs/TESTING.md`](docs/TESTING.md) |
| every number on this page as data | [`results/summary.json`](results/summary.json), one row per request in [`results/rows/`](results/rows/), the portal runs in [`results/portal_runs.json`](results/portal_runs.json) |
| the hosted agents' settings | [`config/hosted_agents.json`](config/hosted_agents.json); the probe agent in [`agents/echo_state/`](agents/echo_state/) |
| where the pictures come from | [`images/SOURCES.json`](images/SOURCES.json), [`NOTICE.md`](NOTICE.md) |

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | Your PC; measured on Windows 11 with Python 3.13.17 on 8 December 2026 | Under 1 second: `Ran 20 tests`, `OK (skipped=2)`; the two `CodePackage` tests need azure-ai-projects, which was not installed | No Azure charge |
| Fetch Microsoft's BRK240 sample (step 3) | Your PC, from GitHub | Not recorded | No Azure charge |
| Deploy the five hosted agent versions (step 4) | Foundry project in Sweden Central; remote build, each version 1 vCPU and 2 GiB | 2.6 minutes for all five, 13:56:50 to 13:59:26 UTC; 81.2 s to 115.9 s per version from the create call to `active` | No VM size or price recorded |
| New sessions right after deployment, then cold start (step 5) | The same project, called from the Windows 11 PC in China; the probe agent and Deal Economics, each session 1 vCPU and 2 GiB; Deal Economics calls `gpt-5.5` (Global Standard) | Under 1 minute for the 9 requests after deployment; 8 minutes for the 168 cold-start requests | No VM size recorded; active sessions and `gpt-5.5` tokens are billed, no price recorded |
| Hosted resume after idle (step 5) | The same project and PC; the probe agent | 6 minutes for 32 requests and 8 session status reads, including a wait of 300 s for the sessions to go idle | No VM size recorded; active sessions are billed, no price recorded |
| The service's split, and the stored values read back (step 5) | The same project and PC; the probe agent and Deal Economics | 14 minutes for 106 requests and 106 reads, including the 300 s wait of the resume part | No VM size recorded; active sessions and `gpt-5.5` tokens are billed, no price recorded |
| Connection probe (step 5) | The same PC; read-only GETs of the project's agent list | 6 minutes, 15:50 to 15:56 UTC, most of it the client pauses under test | No price recorded |
| Harness setup: skills, project connection, role assignment, agent (step 6) | The same project | 1.5 minutes, 14:02:30 to 14:03:58 UTC; the agent was `active` 28.9 s after its create call | No price recorded |
| Harness turns (step 6) | The same project and PC; the harness sandbox (size not recorded) with `gpt-5.5` | 34 turns, most of the time idle waits: `coldwarm` and `scenario` 7 minutes, the scenario's two resumes and `isolate` 26 minutes, `persist` 11 minutes, `procs` and `procs_check` 12 minutes | No VM size recorded; `gpt-5.5` tokens are billed (the Northwind turn alone took 144,442 input tokens), no price recorded |
| Portal Playground runs | Foundry portal, the same project | 3 runs between 15:10 and 15:15 UTC; the harness run took 25 s and 95,565 tokens | No price recorded |
| Turn the rows into numbers (step 7) | Your PC | Not recorded; the offline tests run `analyze.py` on the published rows, and the whole suite took under 1 second | No Azure charge |
| Remove what the steps created (step 8) | Your PC, against the Foundry project | Not recorded; the list mode was run after the test, the delete mode was not run | No price recorded |
| Whole test, steps 4 to 6 | Sweden Central, called from one Windows 11 PC in China | 88 minutes, 13:56:50 to 15:24:25 UTC, with the runs of steps 5 and 6 interleaved; the connection probe followed at 15:50 | Not measured |

Where these come from: the deployment times are the create and `active` times in [`results/rows/deploy.json`](results/rows/deploy.json), and the harness agent's 28.9 s is in [`results/rows/harness_agent.json`](results/rows/harness_agent.json). Every other time runs from the start of a run's first request to the end of its last one in that run's rows, rounded to the minute: [`canary_echo.jsonl`](results/rows/canary_echo.jsonl) and [`canary_deal.jsonl`](results/rows/canary_deal.jsonl); [`cold_echo.jsonl`](results/rows/cold_echo.jsonl) and [`cold_deal.jsonl`](results/rows/cold_deal.jsonl); [`resume_echo.jsonl`](results/rows/resume_echo.jsonl); [`lat_canary.jsonl`](results/rows/lat_canary.jsonl), [`lat_echo.jsonl`](results/rows/lat_echo.jsonl), [`lat_deal.jsonl`](results/rows/lat_deal.jsonl) and [`lat_resume.jsonl`](results/rows/lat_resume.jsonl), with their reads in [`lat_canary_stored.jsonl`](results/rows/lat_canary_stored.jsonl), [`lat_echo_stored.jsonl`](results/rows/lat_echo_stored.jsonl), [`lat_deal_stored.jsonl`](results/rows/lat_deal_stored.jsonl) and [`lat_resume_stored.jsonl`](results/rows/lat_resume_stored.jsonl); [`connection_probe.jsonl`](results/rows/connection_probe.jsonl); [`harness_turns.jsonl`](results/rows/harness_turns.jsonl). The harness setup has no rows: its window and the clock times of every run are in [Every run](docs/RESULTS.md#every-run). The portal runs are timed by their screenshots in [`images/SOURCES.json`](images/SOURCES.json), and their figures are in [`results/portal_runs.json`](results/portal_runs.json). The offline-test time is from three runs of `python -m unittest discover -s tests` on 8 December 2026; unittest reported 0.078 s to 0.088 s per run. No stage records an Azure VM size, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026) applies. Hosted agent sessions and `gpt-5.5` tokens are billed; no file in this folder records their price, and what the 28 November 2026 run cost was not added up ([What the test does not cover](docs/RESULTS.md#what-the-test-does-not-cover)). The times include the idle waits of steps 5 and 6, and leave out the seconds before a run's first request and the gaps between runs. The cost column leaves out storage, network, the `gpt-5.5` tokens and the active sessions.

## Steps

These steps repeat the test in your own Foundry project. They create five hosted agents, one harness agent, two skills, one project connection and one role assignment, and the last step removes them.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get the code, run the offline tests | `git clone`, `python -m unittest` | 2 minutes |
| 2 | your PC | sign in, set four variables | `az login` | 2 minutes |
| 3 | your PC | fetch Microsoft's BRK240 sample at the tested commit | `pwsh -File scripts/get_brk240.ps1` | 1 minute |
| 4 | Foundry | deploy the five hosted agents and check their settings | `python scripts/deploy_agents.py`, `python scripts/show_versions.py` | 3 minutes |
| 5 | Foundry | time new sessions, the service's split, resume after idle, and the client's connection | `python scripts/measure_cold.py`, `measure_latency_headers.py`, `resume_test.py`, `connection_probe.py` | 35 minutes |
| 6 | Foundry | create the harness agent and run its turns | `python scripts/harness_connection.py`, `harness_setup.py`, `harness_measure.py` | 60 minutes, mostly waiting |
| 7 | your PC | turn the rows into numbers | `python scripts/analyze.py` | seconds |
| 8 | Foundry | remove what the steps created | `python scripts/remove_test_resources.py --delete` | 1 minute |

The times are estimates for a first run; the waits for idle sessions make up most of steps 5 and 6.

Prerequisites:

- **A Foundry project in a region that offers both hosted agents and the Copilot harness preview.** This test used Sweden Central; check the region lists on Microsoft Learn ([hosted agents](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions), [Copilot harness](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview)). The project needs a system-assigned managed identity and a model deployment; this test used `gpt-5.5`, Global Standard.
- **Rights.** This test ran as an Owner of the subscription. Creating agents needs a Foundry role on the project that allows it ([Deploy a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent) lists the roles); step 6 also creates a project connection and a role assignment on the project, which needs Owner or User Access Administrator there.
- **Tools.** Windows or Linux with Python 3.13, the Azure CLI, Git and PowerShell 7 (`pwsh`, for step 3). Tested on Windows 11 with Python 3.13.15, azure-ai-projects 2.11.0 and azure-identity 1.27.0.
- **Cost.** Steps 4 to 6 call the model deployment (the Deal Economics agent and the harness agent call `gpt-5.5`) and keep sessions active for short periods; both are billed. Nothing keeps running after the steps: sessions are suspended after their idle timeout.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness
cd Agents/Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness

python -m venv .venv
.venv\Scripts\activate          # Linux: source .venv/bin/activate
python -m pip install azure-ai-projects==2.11.0 azure-identity==1.27.0 requests
python -m unittest discover -s tests
```

The tests need no sign-in. They end with:

```text
Ran 20 tests in <n>s

OK
```

### 2. Sign in and set the variables

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:FOUNDRY_PROJECT_ENDPOINT = "https://<account>.services.ai.azure.com/api/projects/<project>"
$env:AZURE_RESOURCE_GROUP     = "<resource group of the Foundry account>"
$env:MODEL_DEPLOYMENT         = "gpt-5.5"     # the deployment name in your project
$env:HARNESS_MODEL            = "gpt-5.5"
```

The project endpoint is on the project's overview page in the Foundry portal. The scripts take their token from the Azure CLI; they read no key.

### 3. Fetch Microsoft's BRK240 sample

```powershell
pwsh -File scripts/get_brk240.ps1
```

```text
BRK240 commit 6e62b97599969a24d566557f6ffac467250e6076 -> <repo>\agents\deal_economics (24 files)
```

The script checks out `src/deal-economics` and `src/deal-desk` of the session repository at the commit this test used, copies the Deal Economics agent, the 24 files of [`src/deal-economics`](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry/tree/6e62b97599969a24d566557f6ffac467250e6076/src/deal-economics) at that commit, to `agents/deal_economics/` and adds two lines to its `requirements.txt`: `azure-ai-agentserver-core==2.3.0` and `azure-ai-agentserver-responses==2.4.0`, the snapshot-capable packages that Learn lists. That is the only change to Microsoft's code.

### 4. Deploy the hosted agents

```powershell
python scripts/deploy_agents.py config/hosted_agents.json out/deploy
python scripts/show_versions.py
```

`deploy_agents.py` packs each agent folder, creates a version from code (remote build, Python 3.13, 1 vCPU, 2 GiB, idle timeout 120 s, `enable_memory_snapshot` true or false) and waits until each version is `active`:

```text
<time> STATUS agent=ha-echo-on version=1 status=active t+81s
<time> DONE {"ha-echo-off": ["active", 115.9], "ha-echo-on": ["active", 81.2], ...}
```

The Foundry portal does not show the memory snapshot setting of a version; `show_versions.py` reads it from the service:

```text
{"agent": "ha-echo-on", "version": "1", "status": "active", "kind": "hosted", "enable_memory_snapshot": true, "cpu": "1", "memory": "2Gi", "idle_timeout_seconds": 120, "runtime": "python_3_13"}
```

### 5. Time new sessions and resumes

```powershell
python scripts/measure_cold.py out/rows canary_echo 1 1 scripts/prompt_echo.txt ha-echo-off ha-echo-on ha-echo-badhook
python scripts/measure_cold.py out/rows cold_echo 20 2 scripts/prompt_echo.txt ha-echo-off ha-echo-on
python scripts/measure_cold.py out/rows cold_deal 8 2 scripts/prompt_deal.txt deal-economics-off deal-economics-on
python scripts/measure_latency_headers.py cold out/rows lat_echo 10 2 scripts/prompt_echo.txt ha-echo-off ha-echo-on
python scripts/measure_latency_headers.py cold out/rows lat_deal 5 2 scripts/prompt_deal.txt deal-economics-off deal-economics-on
python scripts/measure_latency_headers.py resume out/rows lat_resume 2 300 ha-echo-off ha-echo-on
python scripts/resume_test.py out/rows resume_echo 4 300 ha-echo-off ha-echo-on
foreach ($l in 'lat_echo', 'lat_deal', 'lat_resume') { python scripts/measure_latency_headers.py stored out/rows $l }
python scripts/connection_probe.py out/rows
```

Each request prints one line, for example:

```text
<time> r9 ha-echo-on cold 200 first_event=1.2079s total=1.2083s | pre=105 start=cold begin=882 resp=193 infra=511 ready=73
```

The first command opens one session on each probe version right after deployment; `ha-echo-badhook` is expected to answer `400` with `session_restore_failed`. Every request is appended to a `.jsonl` file in `out/rows`; a run that stops can be continued with a new label and the rows merged.

### 6. Create the harness agent and run its turns

```powershell
python scripts/harness_connection.py out/harness
$env:HARNESS_CONNECTION_ID = "<the CONNECTION_ID line printed by the previous command>"
python scripts/harness_setup.py .brk240 out/harness
python scripts/harness_measure.py coldwarm out/rows 5
python scripts/harness_measure.py scenario out/rows
python scripts/harness_measure.py persist out/rows 3 600
python scripts/harness_measure.py procs out/rows 2 420
python scripts/harness_measure.py procs_check out/rows       # run it again after 5 idle minutes
python scripts/harness_measure.py isolate out/rows
```

`harness_connection.py` creates the project connection and the role assignment of result 6; `harness_setup.py` uploads the two skills, creates the agent and writes `out/harness/harness_agent.json`, its settings without IDs. The `scenario` turns ask the policy question, the Northwind question, write `notes/northwind.md` and read the sandbox's uptime; `resume` (`python scripts/harness_measure.py resume out/rows out/rows/scenario_state.json resume1`) asks the same conversation again after you have waited.

Lines like these mean the step worked (from this test, with the time and IDs replaced):

```text
CONNECTION_ID=/subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.CognitiveServices/accounts/<account>/projects/<project>/connections/deal-economics-mi
<time> AGENT deal-desk-harness version=1 status=active after 28.91s
<time> coldwarm1_turn1 200 response.completed first_event=2.8294s first_text=4.1216s total=4.2861s tools=[]
<time> scenario_hosted 200 response.completed first_event=0.6318s first_text=5.4408s total=28.8684s tools=['function_call:skill', ..., 'openapi_call:deal_economics', ...]
```

The `scenario_hosted` line must list `openapi_call:deal_economics`: the harness agent called the hosted agent.

### 7. Turn the rows into numbers

```powershell
python scripts/record_environment.py out/rows <region> "<where your PC is>"
Copy-Item out/deploy/deploy.json out/rows/
Copy-Item out/harness/harness_agent.json out/rows/
python scripts/analyze.py out/rows out/summary.json
python scripts/publish_rows.py out/rows out/public_rows     # a copy without session, conversation and request IDs
```

`out/summary.json` has the same keys as [`results/summary.json`](results/summary.json), so your numbers can be compared line by line. `analyze.py` stops with the name of any rows file that is missing.

### 8. Remove what the steps created

```powershell
python scripts/remove_test_resources.py            # lists what exists
python scripts/remove_test_resources.py --delete   # deletes it
```

The list mode checks ten items: six agents, two skills, the connection and the role assignment ([`scripts/remove_test_resources.py`](scripts/remove_test_resources.py)). It was run after this test; its output was not recorded. The delete mode was not run: the published test's resources were kept.

### If a step stops

| You see | Do |
|---|---|
| `KeyError: 'FOUNDRY_PROJECT_ENDPOINT'` (or `AZURE_RESOURCE_GROUP`, `HARNESS_CONNECTION_ID`) | set the variables of step 2, and `HARNESS_CONNECTION_ID` of step 6, in the terminal that runs the script |
| `deal-economics-off: environment variable not set for ['AZURE_AI_MODEL_DEPLOYMENT_NAME']` | set `MODEL_DEPLOYMENT` (step 2) |
| `deal-economics-off: source folder ...agents\deal_economics not found` | run step 3 first |
| `400` with `session_restore_failed` for `ha-echo-badhook` | expected: that version's after-restore hook fails on purpose (result 4) |
| the first request of each run is seconds slower than the rest | expected: it also opens the HTTPS connection, and `analyze.py` leaves it out of the statistics |
| `OpenAPI tools on an agent with kind 'prompt' and a managed Copilot harness do not support 'managed_identity' auth` | the agent was created with the BRK240 sample's own tool definition; create it with `harness_connection.py` and `harness_setup.py` (step 6) |
| `project has no managed identity` | turn on the project's system-assigned managed identity (prerequisites), then run `harness_connection.py` again |
| `"role_assignment_put": 409` with `RoleAssignmentExists` | the role was assigned by an earlier run; use the `CONNECTION_ID` line printed below it |
| `missing in out\rows: ['deploy.json']` | copy `out/deploy/deploy.json` into `out/rows` (step 7), or run the step that writes the file named in the list |
