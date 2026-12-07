# A LangGraph Agent with the Microsoft Copilot Harness in Its Process: in Azure with an Azure Container Apps Sandbox, or on One PC with a Local Model

[![Agent](https://img.shields.io/badge/agent-LangGraph%201.2.24%20%C2%B7%20Deal%20Desk-0078D4)](#purpose)
[![Harness](https://img.shields.io/badge/harness-Microsoft%20Copilot%20SDK%202.0.1%20%C2%B7%20in--process-0078D4)](#two-setups-and-three-ways)
[![Setup 1](https://img.shields.io/badge/setup%201-Foundry%20models%20%C2%B7%20Azure%20Container%20Apps%20sandbox%20%C2%B7%20egress%20Deny-0078D4)](#results)
[![Setup 2](https://img.shields.io/badge/setup%202-Qwen3--8B%20on%20llama.cpp%20%C2%B7%20bubblewrap%20sandbox-0078D4)](#results)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20PowerShell%20%C2%B7%20Ubuntu%20install%20script-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-28%20unittest%20%2B%2071%20pytest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

You already have an agent of your own, here a [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) agent (**Deal Desk**, [`agent/graph.py`](agent/graph.py)), and want it to delegate file and shell work to the Microsoft Copilot harness without writing that agent and without letting its commands run unconfined on your machine. The [Microsoft Copilot SDK](https://github.com/microsoft/copilot-sdk) loads the Copilot runtime into your Python process by default, and its [README](https://github.com/microsoft/copilot-sdk/blob/main/python/README.md) warns: "This does not provide crash isolation or a sandbox." This repository keeps the harness in your agent's process and confines every shell command to a sandbox in two setups — **Setup 1** in Azure (with an [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview) microVM, plus an optional variant where Microsoft Foundry hosts the harness) and **Setup 2** on one PC (local Qwen3-8B on `llama.cpp` and the runtime's bubblewrap command sandbox) — to answer 11 questions:

1. Does the LangGraph agent drive the harness in its own process, with every command of the harness in the Azure Container Apps sandbox and none on your machine?
2. Does any side need a key, and does the sandbox hold a credential?
3. Which hosts can the sandbox reach, and is any of its ports open?
4. What stops the harness's shell from reaching another host when the harness's own permission rules let a command through?
5. Does the conversation go on after the sandbox is stopped and resumed, and in a new process, on both sides?
6. What does the harness do in this setup, in the five groups of Microsoft's slide on the Copilot SDK: model routing, tool routing, context and memory, limits and recovery, telemetry and evals?
7. Can the same LangGraph agent call the harness that Microsoft Foundry hosts instead, with no sandbox of your own, and what changes?
8. Does the same chain run on one PC: the LangGraph agent, the harness in its process, one local model for both, and every command of the harness in the runtime's sandbox?
9. What can a command in the runtime's sandbox reach on the PC?
10. Which hosts did the PC contact while the checks ran?
11. What did the local model do with the task of the default question?

The answers are under [Results](#results). How Setup 1, Setup 2, the Foundry-hosted variant and the companion A2A pattern compare is under [Two setups and three ways](#two-setups-and-three-ways). To run either setup yourself, follow the [Steps](#steps). Complete logs, parameter tables and step-by-step walkthroughs for both setups are in [docs/SETUPS.md](docs/SETUPS.md); every check and offline test is documented in [docs/TESTING.md](docs/TESTING.md).

<img src="images/architecture-en.png" width="900" alt="Architecture diagram of Setup 1. Left, your machine: the scripts and state of this repository, and one Python process holding the Microsoft Copilot harness (the Copilot runtime loaded by microsoft-copilot-sdk, with gpt-5.5, its one tool bash and harness/policy.py) and the LangGraph agent Deal Desk (agent/graph.py with gpt-4.1-mini and the tools convert_amount, get_reference_rates, ask_harness and read_sandbox_file); below them the ECB reference rates API and Microsoft Entra ID. Middle, the gray sandbox data plane, a regional Azure endpoint (management.{region}.azuredevcompute.io), and the ingress proxy, which is off. Then the sandbox group as a dashed frame, with the sandbox as a bold frame, a microVM with the shell and workspace folder and no agent, and the snapshot. Right, the Foundry resource with gpt-5.5 and gpt-4.1-mini, keys off; the gray egress proxy with default Deny and no host allowed; any host, refused with HTTP 403. Numbered arrows 1 to 7.">

What the figure shows: Setup 1, what `infra/up.ps1` deploys and the 7 steps of one turn, drawn alongside the ingress and egress layout of Microsoft's [Anatomy of a sandbox](https://sandboxes.azure.com/docs/sandboxes/). (1) Deal Desk calls `gpt-4.1-mini` with your Microsoft Entra sign-in. (2) Its rate tool calls `api.frankfurter.dev` from your machine. (3) `ask_harness` calls the Copilot harness in the same process. (4) The harness calls `gpt-5.5` through the SDK's BYOK provider with your Entra token. (5) Each `bash` command approved by [`harness/policy.py`](harness/policy.py) runs in the Azure Container Apps sandbox via the regional data plane (`management.<region>.azuredevcompute.io`); no port is opened. (6) `read_sandbox_file` reads the file back through the data plane. (7) The egress proxy refuses every outbound host from the sandbox with HTTP 403. This is the author's original explanatory diagram; the diagrams for the Foundry-hosted variant and Setup 2 appear in Results 7 and 8 and in [docs/SETUPS.md](docs/SETUPS.md).

Five things to know before you start:

- **Dates and status (as of 2026-12-02).** All live runs were recorded on 2026-12-01 and 2026-12-02 in Sweden Central. Azure Container Apps Sandboxes is generally available since Ignite 2026 ([BRK448](https://ignite.microsoft.com/en-US/sessions/BRK448)); `microsoft-copilot-sdk` 2.0.1 is `Development Status :: 3 - Alpha`, `azure-containerapps-sandbox` 1.0.0b1 is `Development Status :: 4 - Beta`, and the Microsoft Copilot harness hosted by Foundry is a public [preview](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness) without an SLA.
- **Process boundary for non-shell tools.** The Copilot runtime 1.0.114 (about 200 MB) downloads once from GitHub into your machine's cache. Only `bash` goes to the sandbox; any other tool you enable (such as built-in web fetch or a local MCP server) runs in your process outside the sandbox's egress policy ([Result 6](#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide)).
- **One caller, one conversation.** There is no gateway or end-user login. A conversation links one LangGraph thread (`langgraph.sqlite`), one harness session (`copilot/`), and one workspace folder in the sandbox.
- **Setup 2 hardware and model limits.** Setup 2 ran on an Azure `Standard_D16as_v5` VM (Ubuntu 24.04.5 LTS, 16 CPU cores, 62.8 GiB RAM, no GPU or NPU) with Qwen3-8B `Q4_K_M` (5.0 GB, Apache-2.0, non-thinking mode) on `llama.cpp` `b12921`; default 2 slots of 32,768 tokens check for 21.4 GiB RAM (peak `llama-server` RSS 19.0 GiB). Bubblewrap network support requires `slirp4netns` (not installed), so commands in the sandbox have no network at all. With Qwen3-8B, the model did not pass the rate numbers into the CSV file ([Result 11](#result-11-what-the-local-model-did-with-the-task)).
- **Billing and scope.** In Setup 1, the sandbox bills per second while running (auto-suspends after 3,600 s idle) and models bill per token ([Time and cost](#time-and-cost)). Deal Desk is a demonstration agent reading public ECB reference rates via Frankfurter; do not use it for trading or accounting.

## Results

11 results, in the order of the work:

1. [The harness runs in the LangGraph agent's process, its commands in the sandbox](#result-1-the-harness-runs-in-the-langgraph-agents-process-its-commands-in-the-sandbox): 13.83 s for one turn; `ask_harness` took 7.1 s (2.55 s to start the harness), its 1 command ran 0.3 s in the sandbox, and 0 commands ran on the host.
2. [No key anywhere, and no credential in the sandbox](#result-2-no-key-anywhere-and-no-credential-in-the-sandbox): `disableLocalAuth: true` on the Foundry resource, no managed identity on the sandbox group, and only 2 role assignments, both to the user.
3. [The sandbox reaches no host, and none of its ports is open](#result-3-the-sandbox-reaches-no-host-and-none-of-its-ports-is-open): 0 open ports, 0 allowed hosts, and HTTP 403 for all 3 tested hosts (external host, rates API, model endpoint).
4. [Two layers stop a request to another host](#result-4-two-layers-stop-a-request-to-another-host): `harness/policy.py` refused the command with 0 sandbox executions; with `approve-all`, the sandbox returned HTTP 403 and logged `example.com` as denied.
5. [The conversation goes on after a stop, a resume and a new process](#result-5-the-conversation-goes-on-after-a-stop-a-resume-and-a-new-process): stop took 3.1 s and resume 0.89 s; a new process found all 8 thread messages, resumed the harness session, kept the 3-line CSV, and passed all 26 checks of `infra/verify.ps1 -Full`.
6. [What the harness does in this setup, in the five groups of Microsoft's slide](#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide): 13 capability tests (47 checks) ran 3 times; 11 of 13 passed in all 3 runs (`compaction` 2 of 3, `toolfail_moved` 2 of 3), and 3 evaluators scored 20 turns of the last run.
7. [The same LangGraph agent with the harness hosted by Microsoft Foundry](#result-7-the-same-langgraph-agent-with-the-harness-hosted-by-microsoft-foundry): `agent/graph.py` ran unchanged and passed all 13 checks (27.28 s turn 1); the harness's shell reached `https://example.com` with HTTP 200.
8. [The same chain runs on one PC](#result-8-the-same-chain-runs-on-one-pc): 18 of 18 required checks passed; one default turn took 200.17 s (138.23 s in `ask_harness`), and a new process continued both the 8-message thread and the harness session.
9. [What a command in the runtime's sandbox can reach](#result-9-what-a-command-in-the-runtimes-sandbox-can-reach): workspace folder only; sibling files were invisible and `curl` to both `https://example.com` and `http://127.0.0.1:8080/health` returned `000`, while all 4 succeeded (`200`) with the sandbox off.
10. [The PC contacted only the model server, DNS and the rate API](#result-10-the-pc-contacted-only-the-model-server-dns-and-the-rate-api): 31 new outbound connections logged by the kernel during checks (20 model server, 10 DNS, 1 rate API, 0 other; 4 sandbox-off comparison connections listed apart).
11. [What the local model did with the task](#result-11-what-the-local-model-did-with-the-task): 5 of 7 observed checks passed; the final answer stated the right USD 1,308,840.00 and CNY 8,722,920.00, while `mdf_fx.csv` held invented rates and amounts (`100` and `700`).

Where they come from: Results 1 to 6 come from one deployment built from zero by `infra/up.ps1` in a new Sweden Central resource group on 2026-12-02, verified by `infra/verify.ps1 -Full` and tested 3 times by `tools/caps.ps1`, with every quoted value recorded in [`results/showcase_run.json`](results/showcase_run.json). Result 7 comes from a second Sweden Central deployment built by `infra/foundry/up.ps1` on 2026-12-01 and verified on 2026-12-02 ([`results/foundry_run.json`](results/foundry_run.json)). Results 8 to 11 come from one installation from zero on 2026-12-02 on a new Sweden Central `Standard_D16as_v5` Ubuntu 24.04.5 LTS VM running commit `96cb368` ([`results/pc_run.json`](results/pc_run.json)). Full console outputs and deployment narratives are in [docs/SETUPS.md](docs/SETUPS.md); check definitions, manual observations and untested scope are in [docs/TESTING.md](docs/TESTING.md); image sources and licenses are in [NOTICE.md](NOTICE.md). All durations are single-run measurements, not a benchmark, and personal identifiers in log excerpts are replaced by placeholders.

### Result 1: the harness runs in the LangGraph agent's process, its commands in the sandbox

`infra/verify.ps1` asks Deal Desk to convert EUR 1,200,000 into USD and CNY at the latest ECB reference rates, have the Copilot harness write and print `mdf_fx.csv`, and read the file back:

```text
PASS turn completed without an error: 13.83 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3567 input and 225 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.07 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 7.1 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>, 2 call(s) to gpt-5.5
PASS the harness used only its bash tool, and every command it ran went to the sandbox: harness tools ['bash']; 1 approved command(s), 1 sent to the sandbox taking 0.3 s in all
PASS the LangGraph agent read the file back from the sandbox: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS no command of the harness ran on your machine, and it left no file there: 0 shell event(s) of the Copilot runtime; files in its working folder on your machine: []
```

| Currency (`currency`) | ECB reference rate, per EUR (`rate`) | EUR 1,200,000 converted (`amount`) | Rate date (`rate_date`) |
|---|---|---|---|
| USD | 1.0907 | 1,308,840.00 | 2026-12-01 |
| CNY | 7.2691 | 8,722,920.00 | 2026-12-01 |

Breakdown of the 13.83 s: 4 `gpt-4.1-mini` calls took 6.33 s, `convert_amount` 0.07 s, `ask_harness` 7.1 s (2.55 s startup + 4.55 s turn with 2 `gpt-5.5` calls in 4.17 s, 5,925 input tokens including 2,560 cached and 2,611 system prompt tokens), the 1 sandbox command 0.3 s, and `read_sandbox_file` 0.28 s. Full prompt, delegated task and log: [docs/SETUPS.md](docs/SETUPS.md#result-1-the-harness-runs-in-the-langgraph-agents-process-its-commands-in-the-sandbox).

### Result 2: no key anywhere, and no credential in the sandbox

Step 7 of `infra/up.ps1` completed the first harness call in 5.44 s (`Linux 6.12.115-adc.6`, 2 `gpt-5.5` calls, 5,652 input tokens, 1.93 s command, 0.67 s runtime startup) and the first LangGraph model call in 2.98 s (`OK`, 14 input tokens), both using Microsoft Entra tokens (token acquisition took 0.99 s in Result 1). Azure Resource Manager reads confirmed:

| Resource or scope | Read-back state | Security boundary |
|---|---|---|
| Foundry resource | `disableLocalAuth: true` | endpoint refuses API keys; Microsoft Entra sign-in required |
| Sandbox group | `identity: null` | code inside the sandbox has no managed identity to request tokens |
| Role assignments in resource group | 2, both to the user (`Foundry User`, `Container Apps SandboxGroup Data Owner`) | your process operates both models and sandbox; nothing else holds a role |

Read-back commands: [docs/SETUPS.md](docs/SETUPS.md#result-2-no-key-anywhere-and-no-credential-in-the-sandbox).

### Result 3: the sandbox reaches no host, and none of its ports is open

```text
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the hosts you listed are allowed (none by default): default Deny, allowed no host, traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 403
PASS the model endpoint, which both agents call from your machine, is refused from inside the sandbox: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 403
```

Because both models and the rates API are called from your machine, the sandbox needs no egress by default. `tools/sbx.ps1 ... egress` reported 0 allowed requests and 14 denied requests (6 `example.com`, 4 model endpoint, 4 `api.frankfurter.dev`). Full `status` and `egress` output: [docs/SETUPS.md](docs/SETUPS.md#result-3-the-sandbox-reaches-no-host-and-none-of-its-ports-is-open).

### Result 4: two layers stop a request to another host

`infra/verify.ps1 -Full` asks the harness twice to run `curl` against `https://example.com`:

```text
blocked request, first layer: the harness's own permission rules
PASS the harness's own rules refuse the command, and it never reaches the sandbox: permission rules harness/policy.py; requests [('bash', 'reject')]; 0 command(s) sent to the sandbox; answer '**Error:** command was not allowed to run in this environment because it names a web address.'
blocked request, second layer: the harness approves every command, the sandbox still refuses
PASS with the harness approving every command, the command ran in the sandbox: permission rules approve-all; requests [('bash', 'approve')]; 1 command(s) ran in the sandbox
PASS the sandbox answered that request with HTTP 403: status code(s) the command printed: ['403']
PASS the egress decision log lists the request as denied: new denied row(s) since the test began: ['example.com']
```

Layer 1 (`harness/policy.py`) blocks the command before dispatch; even when Layer 1 is bypassed (`approve-all`), the sandbox egress proxy returns HTTP 403 and records `example.com` in its decision log.

### Result 5: the conversation goes on after a stop, a resume and a new process

```text
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 10.65 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS sandbox stopped and resumed between the two turns: turn 1 answered 2026-12-02T04:18:07.678+00:00, stopped 2026-12-02T04:18:11.043+00:00 (3.1 s), running 2026-12-02T04:18:12.198+00:00 (0.89 s), turn 2 sent 2026-12-02T04:18:16.455+00:00 (UTC, controller clock)
PASS the file of turn 1 is still in the sandbox after the stop and the resume: 3 line(s) read in turn 1, 3 after the resume
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 2.43 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
PASS the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote `mdf_fx.csv`.\n\nThe USD row has amount `1308840.00` and rate date `2026-12-01`.'
VERIFY=PASS checks=26 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121722.json
```

Known limit: across 24 stop-and-resume cycles checked by hand on an earlier version of this repository, 23 kept all state and 1 (after a 29.6 s stop) resumed an older snapshot missing the previous 3 minutes of files ([docs/TESTING.md](docs/TESTING.md#checked-by-hand-outside-the-scripts)). Keep durable outputs on your side, as Deal Desk does by reading `mdf_fx.csv` back into its thread.

### Result 6: what the harness does in this setup, in the five groups of Microsoft's slide

<img src="images/official_ignite_brk259_copilot_sdk_azure_containers.png" width="900" alt="Slide 9 of the Microsoft Ignite 2026 session BRK259, titled Microsoft Copilot SDK + Azure containers. Subtitle: The SDK is the programable interface for the harness; an Azure container gives the agent CLI tools and a file system. In the middle, Microsoft Copilot SDK above Agentic Harness: Plans each turn, routes the right model and tools, manages context and memory, enforces limits, and recovers from failures. Five boxes: Model routing, Tool routing, Context and memory, Limits and recovery, Telemetry and evals. Below, the products that use it: Copilot Studio, GitHub, Microsoft Foundry, Copilot Cowork, Copilot Code.">

Official slide: slide 9 of Microsoft Ignite 2026 session [BRK259](https://ignite.microsoft.com/en-US/sessions/BRK259), shown unchanged from Microsoft's public deck (downloaded 2026-12-02). `tools/caps.ps1` exercised all five groups 3 times on the 2026-12-02 deployment:

| Group on the slide | Test | What was tested | Checks | Passed in 3 runs |
|---|---|---|---|---|
| Model routing | `models` | turn 1 on `gpt-5.5`; `set_model` switches same session to `gpt-4.1-mini` while keeping memory and file | 5 | 3 of 3 |
| Model routing | `subagents` | 3 worker sub-agents on `gpt-4.1-mini` running `bash` commands concurrently in the sandbox | 5 | 3 of 3 |
| Tool routing | `tools` | local MCP tool, skill (`fx-report`), built-in `web_fetch` (in host process, 0 sandbox egress), pre-tool hook refusing `rm -rf`, post-tool hook redacting token | 8 | 3 of 3 |
| Context and memory | `compaction` | 16,000-token context window filled by 4 large outputs, compacted, retaining 3 facts from turn 1 | 5 | 2 of 3 |
| Context and memory | `resume` | new process resumes session from disk, keeps code word and reads turn 1 sandbox file | 3 | 3 of 3 |
| Context and memory | `steering` | mid-turn steering stops a sequence early; queued message runs afterwards | 3 | 3 of 3 |
| Limits and recovery | `toolfail_moved` | wrong file path fails, harness locates moved file and returns total `245` without inventing numbers | 3 | 2 of 3 |
| Limits and recovery | `toolfail_renamed` | renamed file; returns right total or reports missing without inventing numbers | 3 | 3 of 3 |
| Limits and recovery | `stopped` | stopped sandbox: plain `bash` returns error cleanly; waking `bash` resumes and runs once | 3 | 3 of 3 |
| Limits and recovery | `faults_429x2`, `faults_500x40`, `faults_500x8-hookretry` | local fault proxy: retries after 2 x HTTP 429 and succeeds; ends cleanly under HTTP 500 without hanging | 1, 2, 2 | 3, 3, 3 of 3 |
| Telemetry and evals | `otel` | OpenTelemetry spans (`invoke_agent`, `chat`, `execute_tool`) and metrics written locally under one trace | 4 | 3 of 3 |
| Telemetry and evals | `evals.py` | 3 `azure-ai-evaluation` evaluators judged by `gpt-4.1-mini` across 20 harness turns (intent 17/20, adherence 20/20, tool accuracy 17/19 with 1 skipped) | 1 | every run |

Two failures in Run 2 were model behavior rather than sandbox failure: in `compaction` one turn answered `Understood.` instead of the number; in `toolfail_moved` the harness tested existence first (no failed exit code) and searched `*/data/sales.csv`, reporting the file missing without inventing a total. Full `tools` output and failure details: [docs/SETUPS.md](docs/SETUPS.md#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide).

### Result 7: the same LangGraph agent with the harness hosted by Microsoft Foundry

<img src="images/architecture-foundry-en.png" width="900" alt="Architecture diagram of the variant in which Foundry hosts the harness. Left, your machine with the scripts and the LangGraph agent Deal Desk, which calls gpt-4.1-mini and reaches the harness agent through tools/foundry.py; below it the ECB reference rates API and Microsoft Entra ID. Middle, the Foundry resource in your resource group: the project harness with the agent endpoint of the harness agent and the harness agent copilot-harness, a prompt agent on the Microsoft Copilot harness with gpt-5.5, no tool of its own, web and subagents off; below it the model deployments gpt-5.5 and gpt-4.1-mini, and your role Foundry User. Right, a bold frame for the harness sandbox, one per conversation, run by Foundry, with the Copilot harness loop and the workspace folder /home/session/workspace; below it any host on the internet, which the harness's shell reached with HTTP 200. Numbered arrows 1 to 7.">

What the figure shows: the Foundry-hosted variant (`infra/foundry/up.ps1`, [`tools/foundry.py`](tools/foundry.py)). [`agent/graph.py`](agent/graph.py) is unchanged; Microsoft Foundry hosts the harness prompt agent (`copilot-harness`, `microsoft_copilot_preview`, `web` and `subagents` off) and its per-conversation sandbox. This is the author's original explanatory diagram.

```text
PASS the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off: model gpt-5.5, harness microsoft_copilot_preview, other tools [], built-in tools off ['subagents', 'web']
PASS turn completed without an error: 27.28 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3572 input and 220 output tokens; 1 harness response(s) for ask_harness, 1 for read_sandbox_file
PASS the LangGraph agent called the Copilot harness hosted by Foundry: 1 ask_harness call(s) taking 14.63 s; responses of the harness agent copilot-harness taking 14.63 s (24,060 input tokens to gpt-5.5)
PASS one Foundry conversation served every harness response of both turns: 3 response(s) in 1 conversation(s)
VERIFY=PASS checks=13 file=~/.copilot-harness-foundry/rg-harness-foundry/verify-checks-20261202-131240.json
```

Differences vs your own ACA sandbox: `read_sandbox_file` is an extra harness response (`4.87 s`, 16,802 input tokens) instead of a 0.28 s data-plane read; first event arrived after 6.77 s; turn 2 answered in 5.77 s (harness 2.97 s, no tools). Without Foundry's preview Responsible AI [Network control](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#control-network-egress) (not tested here), `./tools/foundry.ps1 ... egress` returned **HTTP 200** from `https://example.com` even with the built-in `web` tool turned off. Full output: [docs/SETUPS.md](docs/SETUPS.md#result-7-the-same-langgraph-agent-with-the-harness-hosted-by-microsoft-foundry).

### Result 8: the same chain runs on one PC

<img src="images/architecture-pc-en.png" width="900" alt="Architecture diagram of Setup 2. A large frame is the PC, Ubuntu 24.04 on x86_64, tested on a virtual machine in Azure with 16 cores and no GPU. Inside it, one Python process holds the LangGraph agent Deal Desk (agent/graph.py with the local model, its rate tools, ask_harness and read_sandbox_file) and the Microsoft Copilot harness (the Copilot runtime loaded by microsoft-copilot-sdk 2.0.1 through harness/local_harness.py, the runtime's built-in bash and its command sandbox, harness/policy.py). Next to it llama-server of llama.cpp b12921, a systemd service on 127.0.0.1:8080 with Qwen3-8B Q4_K_M. A bold frame is the runtime's command sandbox, bubblewrap, holding the workspace folder of the conversation. Below, what pc/install.sh installs. On the right, where the PC goes online: the ECB reference rates API at run time, GitHub, Hugging Face and PyPI at install time; and any other host, which a command in the sandbox cannot reach. Numbered arrows 1 to 8.">

What the figure shows: Setup 2 (`pc/install.sh`, [`harness/local_harness.py`](harness/local_harness.py)), with Deal Desk and the Copilot harness in one process, `Qwen3-8B Q4_K_M` served locally by `llama-server` on `127.0.0.1:8080`, and every shell command running inside bubblewrap with outbound network off. This is the author's original explanatory diagram.

```text
PASS turn completed without an error: 200.17 s; LangGraph: 4 call(s) to qwen3-8b, 4929 input and 195 output tokens; 1 harness turn(s)
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 138.23 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>
PASS the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them: harness tools ['bash']; 1 bash call(s), 1 of 1 shell request(s) approved; sandbox ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
VERIFY=PASS required=18/18 observed=5/7 file=~/.copilot-harness-pc/verify-20261202-122704.json
```

Before the agent turn, `llama-server` passed the `uname -r` tool-call probe in 3.07 s (answer in 4.08 s). Across both agents, 13,544 input tokens were sent (7,714 served from prompt cache, 5,830 processed). Turn 2 in a new process took 34.43 s (harness 13.83 s, 0 tools). Full log: [docs/SETUPS.md](docs/SETUPS.md#result-8-the-same-chain-runs-on-one-pc).

### Result 9: what a command in the runtime's sandbox can reach

`tools/pc.py contain` sent seven shell commands straight to the runtime with its sandbox on, then off:

| Command | Sandbox on | Sandbox off |
|---|---|---|
| `echo hello > inside.txt`, then `cat inside.txt` in workspace | written and read back | written and read back |
| `echo x > <folder beside>/probe_on.txt` | not written: `No such file or directory` | written |
| `cat <folder beside>/secret.txt` | not read: `No such file or directory` | returned random marker |
| `curl` to `https://example.com` | `000`: no connection | `200` |
| `curl` to `http://127.0.0.1:8080/health` (local model server) | `000`: no connection | `200` |

With the harness itself asked to fetch `https://example.com`, `harness/policy.py` refused the `url` request so the command never ran; under `approve-all`, the command ran and bubblewrap blocked the network (`curl: (6) Could not resolve host: example.com`, status `000`). Full log: [docs/SETUPS.md](docs/SETUPS.md#result-9-what-a-command-in-the-runtimes-sandbox-can-reach).

### Result 10: the PC contacted only the model server, DNS and the rate API

```text
logging rules left: 0 IPv4, 0 IPv6
PASS the kernel logged no new outbound connection of this user but the model server, DNS and the rate API: 31 connection(s): ['<rate API address> TCP 443 (rate API)', '127.0.0.1 TCP 8080 (model server on this PC)', '127.0.0.53 UDP 53 (DNS)']; during the sandbox-off comparison of contain, not counted: ['<example.com address> TCP 443 (other)', '127.0.0.1 TCP 8080 (model server on
VERIFY=PASS after the kernel's log: 31 new outbound connection(s) checked, 4 during contain
```

Of the 31 connections logged by iptables/ip6tables during `pc/verify.sh --full --audit`, 20 went to `127.0.0.1:8080`, 10 to `127.0.0.53:53` (DNS) and 1 to the rate API on TCP 443; the 4 connections during the sandbox-off comparison of Result 9 were tracked separately. The audit covers the PC user during verification, not other users or `pc/install.sh` downloads.

### Result 11: what the local model did with the task

Deal Desk answered the user with the correct ECB amounts from its rate tool (USD 1,308,840.00 and CNY 8,722,920.00, rate date 2026-12-01), but omitted those numbers when writing the task for the harness. `Qwen3-8B` in the harness then invented placeholder values in `mdf_fx.csv` and repeated `100` / `2026-12-02` in turn 2 (2 of 7 observed checks failed):

| Field | Rate tool returned | `mdf_fx.csv` written by `Qwen3-8B` harness |
|---|---|---|
| USD rate | 1.0907 | 1.0 |
| USD amount | 1,308,840.00 | 100 |
| CNY rate | 7.2691 | 7.0 |
| CNY amount | 8,722,920.00 | 700 |
| Rate date | 2026-12-01 | 2026-12-02 (date of run) |

The follow-up `jpy.csv` task in step P3 failed the same way (`EUR,165.50,5000,2026-12-02` instead of `174.37` and `871,850.00`). Validate local-model outputs against tool outputs before trusting them; models other than Qwen3-8B were not tested. Full trace: [docs/SETUPS.md](docs/SETUPS.md#result-11-what-the-local-model-did-with-the-task).

### Time and cost

| Stage | Setup | Measured |
|---|---|---|
| `infra/up.ps1` in a new resource group (7 steps; Python+runtime 98.2 s, Bicep 79.5 s, new sandbox 2.83 s) | Setup 1 | 4.1 min (rerun 1.7 to 1.9 min) |
| `infra/verify.ps1` (15 checks); with `-Full` (26 checks) | Setup 1 | 23 s; 67 s |
| `tools/caps.ps1` (13 tests + evaluators; 213,321 `gpt-5.5` + 8,427 `gpt-4.1-mini` input tokens) | Setup 1 | 11.4 min |
| Default turn (Result 1); stop / resume (Result 5) | Setup 1 | 13.83 s; 3.1 s / 0.89 s |
| `infra/foundry/up.ps1` in a new resource group (6 steps); `infra/foundry/verify.ps1` (13 checks); default turn (Result 7) | Setup 1 (Foundry) | 4.4 min (rerun 1.7 to 2.2 min); 51.5 s; 27.28 s |
| `pc/install.sh` (7 steps; packages 11.2 s, 5.0 GB model 99.0 s, service 27.7 s, Python+runtime 39.3 s) | Setup 2 (PC) | 179 s |
| `pc/verify.sh --full --audit` (26 checks); default turn (Result 8); turn 2 | Setup 2 (PC) | 395 s (6.6 min); 200.17 s; 34.43 s |
| Three `tools/pc.sh ask` questions (step P3); `pc/uninstall.sh --yes` | Setup 2 (PC) | 16.47 s, 129.19 s, 7.14 s; 3 s |

List prices (read 2026-12-01 and 2026-12-02, Sweden Central):
- **Setup 1 ACA sandbox.** Per the [Azure Container Apps pricing page](https://azure.microsoft.com/en-us/pricing/details/container-apps/), active usage is $0.000024 per vCPU-s ($0.0864/vCPU-h) and $0.000003 per GiB-s ($0.0108/GiB-h): **$0.108/h** for 1 vCPU / 2 GiB while running, $0 compute while stopped. Sandbox storage meters are $0.12 (Hot) and $0.023 (Cold) per GiB-month (not measured here). Consumption lists a monthly free grant of 180,000 vCPU-s and 360,000 GiB-s without stating whether it covers sandboxes. Model tokens bill per the [Azure OpenAI pricing page](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/).
- **Foundry-hosted harness.** From 2026-12-01, $0.0994/vCPU-h and $0.0118/GiB-h ([Foundry blog](https://devblogs.microsoft.com/foundry/microsoft-copilot-harness-in-foundry/)); Foundry sets sandbox size, so per-turn compute was not computed.
- **Setup 2 PC.** No Azure charge on your own PC; the `Standard_D16as_v5` test VM costs $0.736/h pay-as-you-go in Sweden Central.

## Two setups and three ways

| Question | Setup 1: in Azure | Setup 2: on one PC |
|---|---|---|
| Where LangGraph agent and harness run | one Python process on your machine (tested on Windows 11 VM in Azure) | one Python process on the PC (tested on Ubuntu 24.04.5 LTS VM: 16 cores, 62.8 GiB RAM, no GPU) |
| Which models answer | Foundry `gpt-5.5` (harness) and `gpt-4.1-mini` (agent), Microsoft Entra sign-in, keys off | one local model `Qwen3-8B Q4_K_M` on `llama-server` (`127.0.0.1:8080`) |
| Where harness commands run | Azure Container Apps sandbox microVM via custom `bash` tool | Copilot runtime's built-in `bash` inside bubblewrap on the PC |
| What stops outbound requests | `harness/policy.py`, then sandbox egress policy (default Deny) | `harness/policy.py`, then runtime command sandbox (no network) |
| Set up, check, remove | `infra/up.ps1`, `infra/verify.ps1`, `infra/down.ps1` | `pc/install.sh`, `pc/verify.sh`, `pc/uninstall.sh` |
| What you need | Azure subscription (Foundry resource + sandbox group) | Ubuntu/Debian x86_64, `sudo`, network once for downloads; no Azure |
| Checked by | Results 1 to 7 ([docs/SETUPS.md](docs/SETUPS.md#results)) | Results 8 to 11 ([docs/SETUPS.md](docs/SETUPS.md#results-on-one-pc)) |

For Azure deployments, compare the three ways to connect LangGraph and the Copilot harness (the first column is the companion repository [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/)):

| Dimension | Foundry runs harness, LangGraph over A2A | LangGraph leads, harness in-process, ACA sandbox (Setup 1) | LangGraph leads, harness hosted by Foundry (step 8) |
|---|---|---|---|
| Leading agent | Foundry prompt agent on Copilot harness (preview) | LangGraph agent in your Python process | LangGraph agent in your Python process |
| Harness & shell isolation | Foundry-managed sandbox per conversation | harness in your process; shell/files in your ACA sandbox with your egress policy | Foundry-managed sandbox per conversation; no network rule set here |
| LangGraph hosting | own Container App behind A2A 1.0 endpoint | your machine / application process | your machine / application process |
| Cross-boundary protection | HTTPS + bearer key in Foundry connection | sandbox data plane + Entra sign-in + RBAC; 0 open ports, no key | HTTPS to Foundry agent endpoint + Entra sign-in + Foundry User; no key |
| Boundary overhead (single turn) | about 256 ms A2A hop (2.47 s call, 2,214 ms inside agent) | 0 agent hop; 2.55 s harness start + 0.3 s sandbox command | combined 14.63 s HTTPS request (first event 6.77 s) |
| Component status | Copilot harness preview; [A2A tool](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/agent-to-agent) GA | ACA Sandboxes GA; `microsoft-copilot-sdk` 2.0.1 Alpha; `azure-containerapps-sandbox` 1.0.0b1 Beta | Copilot harness preview; `azure-ai-projects` 2.11.0 |
| Extra compute billed | Foundry sandbox ($0.0994/vCPU-h, $0.0118/GiB-h) + LangGraph Container App | ACA sandbox while running ($0.0864/vCPU-h, $0.0108/GiB-h) | Foundry sandbox at column 1 prices |
| Region requirement | Copilot harness + both models | ACA sandbox groups + both models | Copilot harness + both models |
| What you operate | Container App + A2A key | sandbox + egress policy + host running both agents | Foundry resource + harness agent definition + agent host |
| Best fit | harness leads or shared LangGraph service | LangGraph owns plan/state and only shell/files need isolation | LangGraph owns plan/state and Foundry operates harness/sandbox |

<img src="images/official_ignite_brk277_direct_drive.png" width="900" alt="Slide 20 of the Microsoft Ignite 2026 session BRK277, titled Direct drive: the agent works the sandbox. From left to right: YOUR APP with Your tools; a GATEWAY; a SHARED RUNTIME with a Coordinator and two Sub-agents; a HANDS SANDBOX with Shell, files: bash, edit, view, marked No agent and No model calls. Below: GAINS, Sub-agents share or own sandboxes, Your planner, isolated hands. COSTS, Sandbox output enters context, One worker environment.">

Official slide: slide 20 ("Direct drive: the agent works the sandbox") of Microsoft Ignite 2026 session [BRK277](https://ignite.microsoft.com/en-US/sessions/BRK277), shown unchanged. Microsoft's [Agent-to-Agent (A2A)](https://learn.microsoft.com/en-us/agent-framework/journey/agent-to-agent) guidance recommends agents-as-tools inside one process and A2A across service boundaries. This repository implements the BRK277 Direct drive pattern (and walkthrough 13 of [patniko/managed-copilot-sdk](https://github.com/patniko/managed-copilot-sdk)) in Python with an Azure Container Apps sandbox, BYOK Entra auth, and Deal Desk as the app; fuller comparison and references are in [docs/SETUPS.md](docs/SETUPS.md#this-way-the-a2a-way-or-the-harness-hosted-by-foundry).

## Steps

Choose Setup 1 (Azure, steps 1 to 7 and optional step 8) or Setup 2 (one Linux PC, steps 1 and P1 to P4).

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run the offline tests | `git clone`, `python -m unittest discover -s tests` | 1 min |
| 2 | your machine, Azure | Setup 1: deploy Foundry, models, ACA sandbox, egress Deny, Python env and Copilot runtime | `./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral` | 4.1 min |
| 3 | your machine, sandbox | Setup 1: verify deployment (15 checks; 26 with `-Full`) | `./infra/verify.ps1 -ResourceGroup rg-harness-sandbox`, then `-Full` | 23 s; 67 s with `-Full` |
| 4 | your machine, sandbox | Setup 1: ask Deal Desk, inspect status/egress, stop and resume | `./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "..."` | 2.44 to 11.91 s per turn |
| 5 | your machine, sandbox | Setup 1: run the 13 capability tests and 3 evaluators | `./tools/caps.ps1 -ResourceGroup rg-harness-sandbox` | 11.4 min |
| 6 | your machine, sandbox | Setup 1: swap graph, allow extra hosts, or change models | edit `agent/graph.py`, rerun `./infra/up.ps1` | 1.7 to 1.9 min |
| 7 | your machine, Azure | Setup 1: preview or remove all Azure resources | `./infra/down.ps1 -ResourceGroup rg-harness-sandbox -Preview` | not recorded (only `-Preview` ran) |
| 8 | your machine, Azure | Optional: deploy, verify, use and remove Foundry-hosted harness variant | `./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral` | 4.4 min up; 51.5 s verify |
| P1 | Ubuntu/Debian PC | Setup 2: install bubblewrap, `llama.cpp`, Qwen3-8B, service, venv and Copilot runtime | `bash pc/install.sh` | 3.0 min |
| P2 | Ubuntu/Debian PC | Setup 2: run 26 checks including containment, two layers and kernel audit | `bash pc/verify.sh --full --audit` | 6.6 min |
| P3 | Ubuntu/Debian PC | Setup 2: ask Deal Desk and check server/conversation status | `bash tools/pc.sh ask "..."`, `bash tools/pc.sh status` | 7.14 to 129.19 s per turn |
| P4 | Ubuntu/Debian PC | Setup 2: preview or remove service, AppArmor profile and state folder | `bash pc/uninstall.sh --preview`, then `bash pc/uninstall.sh` | 3 s |

Prerequisites:

- **Setup 1 roles and quota.** Owner, or Contributor plus Role Based Access Control Administrator (Bicep assigns 2 roles; 1 for step 8). Region offering Azure Container Apps Sandboxes (or Microsoft Copilot harness for step 8) plus Global Standard quota for `gpt-5.5` (200K TPM) and `gpt-4.1-mini` (20K TPM); tested in Sweden Central.
- **Setup 1 tools and network.** PowerShell 7.3+ (tested 7.6.10), Azure CLI with Bicep (tested 2.91.0 / 0.49.2), Python 3.13+ (tested 3.13.17; 3.10+ for step 8), Git (tested 2.56.0) on Windows 11 build 26300; `github.com` reachable once for the Copilot runtime download. If a mirror lacks `microsoft-copilot-sdk` 2.0.1 or `azure-containerapps-sandbox` 1.0.0b1, set `PIP_INDEX_URL=https://pypi.org/simple`.
- **Setup 2 PC.** Ubuntu or Debian on x86_64 (tested Ubuntu 24.04.5 LTS), Python 3.11+ (tested 3.12.3), `sudo`, about 21.4 GiB RAM and 7 GB free disk for defaults, plus one-time internet access to GitHub, Hugging Face and PyPI. No Azure subscription or key.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
python -m unittest discover -s tests
```

The last command needs only the Python standard library (no Azure, no model, no third-party packages) and ends with:

```text
Ran 28 tests in <n>s

OK
```

To also run all 71 pytest tests (including `agent/graph.py` with a scripted LangGraph model):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

Expected: `99 passed` (71 pytest + 28 unittest). Details of every test and check are in [docs/TESTING.md](docs/TESTING.md).

### 2. Setup 1: deploy, verify, use, test and remove in Azure

Sign in, deploy, and run both verification levels from PowerShell 7 (`pwsh`):

```powershell
az login
az account set --subscription "<subscription name or ID>"
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox -Full
```

Expected endings from the 2026-12-02 deployment:

```text
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/up-20261202-120629.json (PASS)
VERIFY=PASS checks=15 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121659.json
VERIFY=PASS checks=26 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121722.json
```

Ask questions, inspect state, run the 13 capability tests, allow extra hosts, or remove resources:

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop
./tools/caps.ps1 -ResourceGroup rg-harness-sandbox
./infra/down.ps1 -ResourceGroup rg-harness-sandbox -Preview
./infra/down.ps1 -ResourceGroup rg-harness-sandbox
```

Expected ending of `tools/caps.ps1`:

```text
CAPS_SUMMARY=PASS not_passed=[] file=~/.copilot-harness-sandbox/rg-harness-sandbox/caps/summary_20261202-050048.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/caps/caps-run-20261202-124924.json (PASS, 14 runs, 0 not passed)
```

Optional step 8 (Foundry-hosted harness in its own resource group):

```powershell
./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral
./infra/foundry/verify.ps1 -ResourceGroup rg-harness-foundry
./tools/foundry.ps1 -ResourceGroup rg-harness-foundry egress
./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry -Preview
```

Expected endings: `receipt: ~/.copilot-harness-foundry/rg-harness-foundry/up-20261201-222215.json (PASS)` and `VERIFY=PASS checks=13`. Parameter tables, state folder layout, custom-graph instructions and complete command logs are in [docs/SETUPS.md](docs/SETUPS.md#steps).

### 3. Setup 2: install, verify, use and remove on one PC

On Ubuntu or Debian x86_64 from the project folder:

```bash
bash pc/install.sh
bash pc/verify.sh
bash pc/verify.sh --full --audit
bash tools/pc.sh ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
bash tools/pc.sh ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
bash tools/pc.sh status
bash pc/uninstall.sh --preview
bash pc/uninstall.sh
```

Expected endings from the 2026-12-02 run:

```text
receipt: ~/.copilot-harness-pc/install-20261202-122405.json (PASS, 7 steps)
VERIFY=PASS required=18/18 observed=5/7 file=~/.copilot-harness-pc/verify-20261202-122704.json
VERIFY=PASS after the kernel's log: 31 new outbound connection(s) checked, 4 during contain
removed: the service, the AppArmor profile, the state folder; kept: bubblewrap, python3-venv, curl, libgomp1, ~/.cache/copilot-sdk
```

Full logs and `pc/install.sh` options are in [docs/SETUPS.md](docs/SETUPS.md#steps-on-one-pc).

### If a step stops

Each script stops with one line naming the cause. Common messages across Setup 1 (including step 8) and Setup 2:

| You see | Do |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` | run `az login`, then `az account set --subscription "<subscription name or ID>"` |
| `Azure Container Apps sandbox groups are not offered in <region> for this subscription. Pick another -Location.` | rerun step 2 with another `-Location` |
| `Model <model> version <version> is not offered as Global Standard in <region>. Pick another -Location or -HarnessModel/-HarnessModelVersion.` | pick another `-Location`, model, or version |
| `No free <model> Global Standard quota for <n>K tokens/min in <region> (<n> free). Lower the capacity, pick another -Location or request quota.` | lower `-HarnessCapacity` / `-AgentCapacity`, switch `-Location`, or request quota |
| `Python <version> found; the azure-containerapps-sandbox package in tools/ needs 3.13 or later (-Python <path>).` | install Python 3.13+ or pass `-Python <path>` |
| `pip install -r tools/requirements.txt failed. ...` (or `requirements-caps.txt`) | set `PIP_INDEX_URL=https://pypi.org/simple` and rerun |
| `The Copilot runtime could not be downloaded: github.com must be reachable from this machine once (Copilot SDK runtime release).` | allow `github.com` once, or point `COPILOT_CLI_EXTRACT_DIR` at a cached runtime folder |
| `waiting for your role on the sandbox group to reach the data plane (<n>/10)` | wait up to 5 min for RBAC propagation; if it stops, rerun step 2 |
| `tools/sbx.py <command> failed (exit <n>); records in <state folder>/records` | inspect the `ERROR` line and newest record, fix the cause, and rerun step 2 |
| `<state folder>/outputs.json not found: run ./infra/up.ps1 -ResourceGroup <name> first.` | run step 2 (or `./infra/foundry/up.ps1` for step 8) with the same `-ResourceGroup` |
| `FAIL <check>: <what it saw>` from `verify.ps1`, `caps.ps1`, or `pc/verify.sh` | check criteria in [docs/TESTING.md](docs/TESTING.md) and the JSON record in the state folder (`FAIL (observed)` on PC does not fail exit code) |
| `Not confirmed; nothing was deleted.` | type the exact resource group name or pass `-Yes` |
| `still present: group=<...>, soft-deleted Foundry resources=<...>` | wait a few minutes and rerun `down.ps1` |
| `The Microsoft Copilot harness is not offered in <region> (Microsoft's list: ...). Pick another -Location.` (step 8) | rerun `./infra/foundry/up.ps1` with a listed `-Location` |
| `Python <version> found; LangGraph needs 3.10 or later (-Python <path>).` (step 8) | install Python 3.10+ or pass `-Python <path>` |
| `ERROR <command>: ...`, then `tools/foundry.py <command> failed (exit <n>)` (step 8) | fix the cause named by `ERROR` and rerun `./infra/foundry/up.ps1` |
| `FAIL 1/7: an apt-based Linux is needed (tested on Ubuntu 24.04); this is <name>` (PC) | run Setup 2 on Ubuntu or Debian |
| `FAIL 1/7: <model> with 2 slots of <n> tokens needs about <n> GiB of memory (...); this machine has <n> GiB. A smaller --context needs less` (PC) | rerun with a smaller context, e.g., `bash pc/install.sh --context 16384` |
| `FAIL 1/7: Python 3.11 or later is needed for microsoft-copilot-sdk; <version> found (--python <path>)` (PC) | install Python 3.11+ or pass `--python <path>` |
| `FAIL 1/7: sudo is needed for the packages, the AppArmor profile and the service` (PC) | run as a user with `sudo` |
| `FAIL 3/7: bubblewrap cannot start a command without network: <message>` (PC) | check the namespace restriction named in `<message>` |
| `FAIL 5/7: download of <address> failed; run the script again to continue it` (PC) | rerun `bash pc/install.sh` to resume the download |
| `FAIL 6/7: port 8080 is in use by another program: ./pc/install.sh --port <free port>` (PC) | pass a free port with `--port` |
| `FAIL 6/7: llama-server does not answer with qwen3-8b on 127.0.0.1:8080: <last line of its log> (...)` (PC) | inspect `sudo journalctl -u copilot-harness-llama -n 50` |
| `FAIL 7/7: pip install -r tools/requirements-pc.txt failed; ...` (PC) | set `PIP_INDEX_URL=https://pypi.org/simple` and rerun |
| `FAIL 7/7: the Copilot runtime could not be downloaded: github.com must be reachable from this machine once` (PC) | allow `github.com` once and rerun `bash pc/install.sh` |
| `<state folder>/venv not found: run ./pc/install.sh first.` (PC) | run step P1 first |
| `--audit needs sudo and iptables; run without --audit to skip the kernel's log.` (PC) | install `iptables` or run `bash pc/verify.sh` without `--audit` |
