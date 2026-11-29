# Results: setup, method and every run

[README](../README.md) · [Testing](TESTING.md) · [中文](RESULTS_CN.md)

This page holds what the [README](../README.md) leaves out: where and how the test ran, how each number was computed, every run in order, and what the test does not cover. All numbers come from [`results/summary.json`](../results/summary.json), which [`scripts/analyze.py`](../scripts/analyze.py) computes from the rows in [`results/rows/`](../results/rows/).

## Test setup

| Item | Value |
|---|---|
| Date | 28 November 2026, 13:56 to 15:25 UTC, and the connection probe at 15:50 to 15:56 UTC |
| Foundry project | one project in Sweden Central, system-assigned managed identity, model deployment `gpt-5.5` (Global Standard) |
| Client | Windows 11 PC in China, over the public internet; Python 3.13.15, azure-ai-projects 2.11.0, azure-identity 1.27.0 |
| Hosted agents | 5 versions, each 1 vCPU, 2 GiB, idle timeout 120 s, code deployment with remote build, Python 3.13, Responses protocol 2.0.0, azure-ai-agentserver-core 2.3.0 and azure-ai-agentserver-responses 2.4.0 |
| Probe agent | [`agents/echo_state/main.py`](../agents/echo_state/main.py): answers each request with one JSON object (startup value, process start time, process uptime, home directory, a file token and a memory token); no model call |
| Deal Economics agent | `src/deal-economics` of the BRK240 repository at commit `6e62b97`, Microsoft Agent Framework with `gpt-5.5`, plus two package lines ([`scripts/get_brk240.ps1`](../scripts/get_brk240.ps1)) |
| Copilot harness agent | `deal-desk-harness`: prompt agent with the Microsoft Copilot harness, `gpt-5.5`, instructions adapted from BRK240's `src/deal-desk/instructions.md`, skills `pricing-policy` and `counterproposal`, the OpenAPI tool `deal_economics` pointing at `deal-economics-on`, harness tools shell and file read/write on, web and subagents off |
| Requests recorded | 463: 315 to hosted agents, 34 harness turns, 106 reads of stored latency values, 8 session status reads; plus 3 runs in the Foundry portal Playground, and the connection probe's 24 GETs of the agent list and 5 bare sockets ([The client's connection](#the-clients-connection)) |

Sweden Central was chosen because both hosted agents and the Copilot harness preview were available there in this subscription. Each script sent its requests one at a time, but runs were interleaved; [Runs that overlapped](#runs-that-overlapped) lists the two times that requests of two runs were in flight together, and the runs that went into another run's idle wait.

## Method

**Cold start of a new hosted session.** Each round sent, to each agent in turn (the order alternated between rounds), one request without `agent_session_id`, which opens a new session in a new sandbox, then two requests in that session. Cold start of the session = time to the first server-sent event of the first request minus the mean of the two warm requests' times to their first event. The client measured from sending the request; the token was fetched before the timed part. All requests of one script run went over one HTTPS connection; requests that had to open a new one are left out of the statistics ([The client's connection](#the-clients-connection)). The first event is the response's `created` event, sent before the agent's handler calls a model, so model time is not in it; for Deal Economics the time to the last event is reported separately. Probe agent: 20 rounds, prompt `ping`. Deal Economics: 8 rounds, prompt `Model Northwind's ask.`. Medians and P90 are taken over sessions. P90 is interpolated linearly between the ranked values, so with 7 or 8 sessions it lies between the two slowest; the nearest-rank method would give the slowest.

**The service's split.** A second set of rounds (probe agent 10, Deal Economics 5, two resumes per probe version) sent `x-ms-debug-latency-enabled: true` with every request and recorded the `x-ms-debug-latency-*` response headers documented in [Debug a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/debug-hosted-agent#diagnose-invocation-latency). Afterwards each response was fetched again with a GET by its ID; the stored headers were compared with the original ones.

**Which process served a request.** The probe agent sets `startup_nonce` (a random value) and `startup_wall` (the time) before it starts serving, so a process restored from a memory snapshot reports the values of the process that was captured. Every reply also carries `pid`, `/proc/uptime`, the home directory and the number of after-restore hook runs.

**Resume after idle, hosted.** Per probe version, 4 sessions: `write:<token>` (stores the token in `$HOME/state.txt` and in a variable), `read`, then a wait of 300 s plus the time to serve the other sessions (326 s and 328 s median from the end of the last request), a GET of the session, `read` (the resume) and `read` again.

**Restore failure.** `ha-echo-badhook` is the probe agent with `FAIL_AFTER_RESTORE=1`: its after-restore hook raises an exception. One request opened a new session.

**Copilot harness.** Every turn went to `/agents/deal-desk-harness/endpoint/protocols/openai/responses` with a conversation created by `/openai/conversations`, with `stream: true`, and recorded its event timeline, tool calls and token usage. The runs:

| Run | Conversations | Turns | What it shows |
|---|---|---|---|
| `coldwarm` | 5 | 2 each, "Reply with the single word READY." | first turn against a later turn |
| `scenario` | 1 | 4: policy question, Northwind question (calls the hosted agent), write `notes/northwind.md`, read `/proc/uptime` | skills, the OpenAPI tool, the workspace |
| `resume1`, `resume2` | the scenario conversation | after 20 and then 25 more minutes idle | file kept, uptime |
| `persist` | 3 new | write a token file and read uptime and the clock; after 10 minutes idle read it back; once more | file kept, uptime, the sandbox's age |
| `procs`, `procs_check` | 2 new | start a background `sleep`; after 7 minutes idle check it; after 4 more minutes check it through `/proc` | process kept |
| `isolate` | 1 new | look for `notes/northwind.md` | isolation between conversations |

The first check of `procs` used `ps`, which the sandbox does not have; its answers are kept in the rows and marked `check_failed` in the summary, and the process was checked again through `/proc` by `procs_check`.

**Portal.** In the Foundry portal Playground the author sent `ping` to `ha-echo-on` and `ha-echo-off` and the Northwind question to `deal-desk-harness`; [`results/portal_runs.json`](../results/portal_runs.json) holds what the portal showed. The screenshots are in [`images/`](../images/).

## Every run

| Time (UTC) | Run | Requests | Result |
|---|---|---|---|
| 13:56:50 to 13:59:26 | deploy the 5 hosted agent versions | 5 creates | all `active` after 81.2 s to 115.9 s |
| 14:00:03 to 14:00:56 | one new session on each probe version, then on each Deal Economics version | 5 and 4 | `ha-echo-badhook` answered `400` `session_restore_failed`, as intended; all others completed |
| 14:01:18 to 14:09:11 | cold start: probe agent, then Deal Economics | 120 and 48 | no failed request |
| 14:02:30 to 14:03:58 | harness agent: skills, project connection, role assignment, agent | setup calls | first create refused (`managed_identity` auth), second `active` after 28.9 s |
| 14:04:30 to 14:11:03 | harness `coldwarm` and `scenario` | 14 | all completed |
| 14:09:11 to 14:15:14 | hosted resume after idle | 32, plus 8 session reads | file and memory results in the README, result 4 |
| 14:21:09 to 14:35:01 | the service's split, and the stored values read back | 106 and 106 | stored values equal to the original headers for 106 of 106 |
| 14:31:03 to 14:56:44 | harness resume after 20 and 25 minutes, `isolate` | 3 | file kept, uptime not reset, new conversation isolated |
| 14:59:38 to 15:10:52 | harness `persist` | 9 | token file kept 3 of 3 |
| 15:12:15 to 15:24:25 | harness `procs`, `procs_check` | 8 | background process alive 2 of 2 |
| 15:10 to 15:15 | portal Playground runs and screenshots | 3 | the screenshots in the README |
| 15:50 to 15:56 | connection probe from the same PC | 24 GETs, 5 sockets | all GETs `200`; [The client's connection](#the-clients-connection) |

## Runs that overlapped

Each script sent its requests one at a time, but runs were interleaved: a run was often started while another run waited for its sessions to go idle. Twice, requests of two runs were in flight at the same time:

| Time (UTC) | Harness step | Hosted run going on at the same time | Results that contain the overlapped requests |
|---|---|---|---|
| 14:02:30 to 14:03:58 | setup: two skills, the project connection, the role assignment and the agent (management calls, not in `results/rows/`) | probe agent cold start (20 rounds): rounds 8 to 18 without a snapshot, 9 to 18 with one | result 1, probe agent |
| 14:04:31 to 14:05:00 | `coldwarm`: 5 new conversations, 2 turns each | Deal Economics cold start: round 1 of both versions, and the first request of round 2 with a snapshot | result 1, Deal Economics; result 5, first turns and follow-up turns |

What the published values show:

- **Deal Economics without a snapshot.** The overlapped session, round 1 (5.72 s), was the first of its run and also opened the client's connection, so it is already left out of the statistics.
- **Deal Economics with a snapshot.** Rounds 1 and 2 measured 0.74 s and 0.76 s, inside the range of the other six (0.44 s to 1.44 s). The eight values form two groups, and the median of 1.08 s is the mean of the fourth (0.84 s) and the fifth (1.32 s), so single sessions move it: without rounds 1 and 2 it would be the mean of 1.32 s and 1.34 s.
- **Harness follow-up turns.** All five `coldwarm` second turns overlapped (median 0.62 s); the three follow-up turns of the scenario conversation, which did not, took 0.60 s, 0.63 s and 0.64 s.
- **Harness first turns.** The five `coldwarm` first turns overlapped (median 2.49 s); the median of all twelve first turns is 2.69 s.
- **Probe agent.** The setup window holds 11 of the 19 sessions without a snapshot and 10 of the 20 with one. Without a snapshot the seven slowest sessions (2.52 s to 2.93 s) are all among them; with a snapshot the two that set the P90 (1.48 s and 1.49 s) are, and the slowest (2.36 s) is not. Both P90 values of the probe agent, including the 1.48 s compared with Microsoft's 1.3 s, therefore rest on sessions measured during the setup. The setup calls are not in the rows, so whether they slowed these sessions cannot be shown; the sessions are counted like all others.

The other interleaved runs sent their requests while another run waited for idle, to other agents or other conversations; the waiting sessions themselves received no request:

| Idle wait (UTC) | Waiting run | Requests sent during the wait |
|---|---|---|
| 14:09:42 to 14:14:45 | hosted resume after idle (result 4) | harness `scenario`: 4 turns, one of which called `deal-economics-on` |
| 14:11:02 to 14:31:08 | harness scenario conversation, before `resume1` (result 5) | the end of the hosted resume run; the service's split runs |
| 14:26:53 to 14:31:53 | hosted resume with latency headers (result 2) | harness `resume1`: 1 turn |
| 14:31:17 to 14:56:24 | harness scenario conversation, before `resume2` (result 5) | the end of the service's split runs; the stored values read back |
| 15:00:17 to 15:10:17 | harness `persist` (result 5) | the portal run on `ha-echo-on` |
| 15:12:38 to 15:19:38 | harness `procs` (result 5) | the portal run on `deal-desk-harness`, in a new conversation |

The portal run on `ha-echo-off` (15:11) went between the `persist` and `procs` runs; the times of the portal runs are those of their screenshots. Whether this activity elsewhere in the project changed the resume times cannot be told from these rows.

## Cold start of every session

Seconds, client clock, sorted. Each value is one session.

| Agent, memory snapshot | Cold start of each session (s) |
|---|---|
| Probe agent, off | 2.218, 2.232, 2.282, 2.283, 2.316, 2.331, 2.343, 2.344, 2.382, 2.386, 2.416, 2.487, 2.517, 2.521, 2.522, 2.566, 2.624, 2.647, 2.931; not in the statistics: 5.142, the first session of the run, on a new connection |
| Probe agent, on | 0.673, 0.679, 0.69, 0.72, 0.731, 0.756, 0.757, 0.761, 0.761, 0.828, 0.845, 0.846, 0.86, 0.911, 0.98, 1.217, 1.334, 1.484, 1.489, 2.357 |
| Deal Economics, off | 3.608, 3.635, 3.774, 3.882, 4.064, 4.2, 5.064; not in the statistics: 5.716, the first session of the run, on a new connection |
| Deal Economics, on | 0.444, 0.743, 0.761, 0.838, 1.319, 1.336, 1.337, 1.436 |

The same requests, timed to the first and the last event (medians, seconds, without the two first sessions on a new connection):

| Agent, memory snapshot | First request: first event | First request: last event | Warm request: first event | Warm request: last event |
|---|---|---|---|---|
| Probe agent, off | 2.95 | 2.96 | 0.54 | 0.54 |
| Probe agent, on | 1.36 | 1.37 | 0.54 | 0.54 |
| Deal Economics, off | 4.49 | 8.81 | 0.53 | 4.54 |
| Deal Economics, on | 1.61 | 6.22 | 0.57 | 4.70 |

The warm request's first event, 0.54 s, is mostly the network between the PC in China and Sweden Central plus the service's own handling (220 ms by the service's count, result 2).

## Copilot harness: every turn after idle

| Turn | After | Idle (s) | Uptime before (s) | Uptime after (s) | Uptime moved (s) | First event (s) | Kept |
|---|---|---|---|---|---|---|---|
| `persist1_resume` | `persist1_write` | 626.2 | 16.17 | 166.5 | 150.33 | 6.7534, new connection | token file |
| `persist2_resume` | `persist2_write` | 629.5 | 17.17 | 176.21 | 159.04 | 2.0035 | token file |
| `persist3_resume` | `persist3_write` | 626.1 | 17.13 | 148.51 | 131.38 | 1.9012 | token file |
| `procs1_resume` | `procs1_start` | 431.8 | 15.43 | 150.12 | 134.69 | 8.0287, new connection | not checked (no `ps`) |
| `procs2_resume` | `procs2_start` | 436.7 | 15.33 | 157.33 | 142.0 | 1.9036 | not checked (no `ps`) |
| `procs1_check` | `procs1_warm` | 258.2 | 154.01 | 348.57 | 194.56 | 4.5398, new connection | background process |
| `procs2_check` | `procs2_warm` | 257.2 | 161.13 | 306.92 | 145.79 | 1.7817 | background process |
| `resume1_after_20min` | `scenario_probe` | 1205.6 | 56.99 | 199.18 | 142.19 | 4.6994, new connection | `notes/northwind.md` |
| `resume2_after_25min` | `resume1_after_20min` | 1506.9 | 199.18 | 326.96 | 127.78 | 4.8781, new connection | `notes/northwind.md` |

Idle = from the end of the previous turn to the start of this one. "New connection": the turn was the client's first request of its run or after its own pause, so it also opened a new connection. The service reported the session start type `resume` for the 7 of these turns that asked for the latency headers. Its split for the 4 on an open connection (means): platform preprocessing 281 ms, infrastructure setup 873 ms, container readiness 144 ms, container response 281 ms, together 1,579 ms. For the first turn of a new conversation (`cold`, n=5): 141 ms, 1,686 ms, 143 ms and 910 ms.

## Copilot harness: a new conversation's sandbox

| Conversation | First event (s) | Infrastructure setup (ms) | Container readiness (ms) | Uptime at first command (s) | Seconds since the conversation was created | `data`, `outputs` folders dated |
|---|---|---|---|---|---|---|
| `persist1` | 2.4629 | 1014 | 131 | 16.17 | 10.3 | 14:03:46 UTC |
| `persist2` | 2.5968 | 845 | 129 | 17.17 | 8.8 | 14:03:46 UTC |
| `persist3` | 3.7798 | 2407 | 177 | 17.13 | 10.1 | 14:03:46 UTC |

The agent version was created between 14:03:29 and 14:03:58 UTC. The sandbox's clock was read with `date -u` in the same command; it agreed with the client's clock to within the few seconds that the turn took.

## Copilot harness: the scenario conversation

| Turn | First event (s) | Total (s) | Tool calls | Input tokens | Output tokens |
|---|---|---|---|---|---|
| Policy question (skill `pricing-policy`) | 2.694 | 7.6627 | 3 | 30222 | 279 |
| Northwind question (calls `deal-economics-on`) | 0.6318 | 28.8684 | 11 | 144442 | 1340 |
| Write `notes/northwind.md` | 0.5957 | 10.6479 | 3 | 126140 | 740 |
| Read `/proc/uptime` | 0.6397 | 3.3083 | 1 | 63948 | 52 |

The Northwind turn called `askDealEconomics` with `background: true` and then `getDealEconomicsResult` three times, with a `sleep 2` in the shell between two polls; the hosted agent's answer gave the ask 26.4% gross margin, 5.6 points below the 32% floor, and the counter 33.1%. A conversation's input tokens grow with every turn because the harness sends the conversation so far; most of them were served from the prompt cache.

## The client's connection

The run scripts send all requests of one run through one `requests.Session`, which keeps the HTTPS connection to the project open between requests. The scripts did not record which connection each request used, so [`analyze.py`](../scripts/analyze.py) marks a request as sent on a new connection by rule: the first timed request of each script run, and the first after the run had sent nothing for more than 120 s (the probe below found the connection still open after 120 s and replaced after 180 s). A harness turn that opens a new conversation is not marked, because the untimed call that created the conversation was sent just before it. In the files the statistics use, 13 requests were marked: 10 first requests of a run and 3 after a pause of 300 s to 600 s. They are left out of every latency statistic on the README and on this page, and listed in `new_connection` of [`results/summary.json`](../results/summary.json).

| Time (UTC) | Run | Request | Agent | Pause before it (s) | First event (s) | Client time to headers minus the service's count (s) | Platform preprocessing (ms) |
|---|---|---|---|---|---|---|---|
| 14:00:03 | first sessions after deployment | `cold` | `ha-echo-off` | first of its run | 6.29 | no headers | no headers |
| 14:01:22 | cold start, probe agent | `cold` | `ha-echo-off` | first of its run | 5.69 | no headers | no headers |
| 14:04:22 | cold start, Deal Economics | `cold` | `deal-economics-off` | first of its run | 6.27 | no headers | no headers |
| 14:09:15 | hosted resume after idle | `write` | `ha-echo-off` | first of its run | 6.36 | no headers | no headers |
| 14:21:46 | service split, probe agent | `cold` | `ha-echo-off` | first of its run | 5.78 | 2.70 | 97 |
| 14:23:23 | service split, Deal Economics | `cold` | `deal-economics-off` | first of its run | 7.73 | 2.49 | 743 |
| 14:26:38 | service split, resume | `write` | `ha-echo-off` | first of its run | 7.99 | 2.85 | 1,378 |
| 14:31:53 | service split, resume | `resume` | `ha-echo-off` | 300 | 5.98 | 1.82 | 997 |
| 14:31:08 | Copilot harness | `resume1_after_20min` | `deal-desk-harness` | first of its run | 4.70 | no headers | no headers |
| 14:56:24 | Copilot harness | `resume2_after_25min` | `deal-desk-harness` | first of its run | 4.88 | no headers | no headers |
| 15:10:17 | Copilot harness | `persist1_resume` | `deal-desk-harness` | 600 | 6.75 | 3.66 | 2,061 |
| 15:19:38 | Copilot harness | `procs1_resume` | `deal-desk-harness` | 420 | 8.03 | 4.46 | 1,227 |
| 15:24:13 | Copilot harness | `procs1_check` | `deal-desk-harness` | first of its run | 4.54 | 1.92 | 1,452 |

The requests that carried the latency headers show where the extra time went. "Client time to headers minus the service's count" is the client's time to the response headers minus `x-ms-debug-latency-response-begin-ms`, the service's own count from accepting the request to sending the headers; it holds the network and anything before the service starts counting.

| Requests with latency headers | Requests | Client time to headers minus the service's count: median | Same: range | Platform preprocessing: median |
|---|---|---|---|---|
| marked as sent on a new connection | 7 | 2.70 s | 1.82 s to 4.46 s | 1,227 ms |
| all others | 112 | 0.32 s | 0.30 s to 1.09 s | 105 ms |

A separate probe, [`scripts/connection_probe.py`](../scripts/connection_probe.py), ran from the same PC at 15:50 to 15:56 UTC. It opened 5 bare sockets to the project's host, and sent read-only GETs of the project's agent list (24, all `200`): 5 pairs of a GET that opened a new connection and a GET right after it on that connection, and 7 sessions that sent a GET, paused, and sent another.

| Fresh socket to the project's host (5 times, medians) | DNS lookup | TCP connect | TLS 1.3 handshake |
|---|---|---|---|
| Time | 16.6 ms | 282.5 ms | 654.5 ms |

| GET of the agent list (5 pairs) | Median | Range |
|---|---|---|
| on a new connection | 2.30 s | 1.98 s to 2.59 s |
| right after it, on the same connection | 0.40 s | 0.39 s to 0.50 s |

| Client pause before the next GET | 60 s | 120 s | 180 s | 230 s | 250 s | 300 s | 330 s |
|---|---|---|---|---|---|---|---|
| Connection the GET used | the open one | the open one | new | new | new | new | new |
| GET time | 0.40 s | 0.90 s | 2.41 s | 2.48 s | 2.47 s | 1.96 s | 2.49 s |

What this shows:

- **From this PC a request on a new connection is slower**: 2.30 s against 0.40 s for the same GET (medians). The TCP connect and TLS handshake of a fresh socket took 935 ms together (median); the rest of the difference was not broken down. Requests to the agents on a new connection also had more platform preprocessing inside the service's own count (median 1,227 ms against 105 ms); why is not documented.
- **The open connection was gone after a pause of 180 s and still there after 120 s.** Which side closed it was not determined.
- **For a caller**: one that calls an agent less often than that pays the new-connection time on each call, in addition to the session's start; from a client closer to Sweden Central the handshakes take less. This reading is ours; only this PC was measured.

## What the test does not cover

- **Load and concurrency.** Each script sent one request at a time; the overlaps between runs are listed in [Runs that overlapped](#runs-that-overlapped). Cold start under many simultaneous new sessions was not measured.
- **Other regions, sizes and images.** Only Sweden Central, 1 vCPU and 2 GiB, and two small Python agents. An agent with a larger startup (big models in memory, many packages) may gain more or less.
- **Microsoft's benchmark method.** BRK240 states its P90 but not how it was measured; ours is a client-side difference over 20 sessions (probe agent) and 8 sessions (Deal Economics) with a snapshot.
- **Idle timeouts other than 120 s**, and sessions idle longer than about 6 minutes for hosted agents. The harness was checked after up to 25 minutes idle.
- **How the harness suspends a sandbox.** The numbers show a pause that keeps memory and files; Learn does not describe the mechanism, and this test did not see it. Learn says Foundry can also replace the sandbox and promises only the workspace; no replacement happened in the 9 idle periods measured.
- **Cost.** Neither the model tokens nor the hosted sessions' compute of this run were added up.
- **The connection of each request.** Not recorded; the 13 requests left out were marked by rule, and the cost of a new connection was measured only from this PC.
- **Microsoft's Deal System toolbox.** Not deployed; the harness agent was told so and skipped its steps.
