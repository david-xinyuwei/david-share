# A LangGraph Agent with the Microsoft Copilot Harness in Its Process: in Azure with an Azure Container Apps Sandbox, or on One PC with a Local Model

[![Agent](https://img.shields.io/badge/agent-LangGraph%201.2.24%20%C2%B7%20the%20application-0078D4)](#purpose)
[![Harness](https://img.shields.io/badge/harness-Microsoft%20Copilot%20SDK%202.0.1%20%C2%B7%20in%20the%20agent's%20process-0078D4)](#two-setups)
[![Setup 1](https://img.shields.io/badge/setup%201-Foundry%20models%20%C2%B7%20Azure%20Container%20Apps%20sandbox%20%C2%B7%20egress%20default%20Deny-0078D4)](#setup-1-in-azure-the-harnesss-shell-in-an-azure-container-apps-sandbox)
[![Setup 2](https://img.shields.io/badge/setup%202-local%20model%20on%20llama.cpp%20%C2%B7%20the%20runtime's%20command%20sandbox-0078D4)](#setup-2-on-one-pc-a-local-model-and-the-runtimes-own-command-sandbox)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script%20%C2%B7%20one%20install%20script%20on%20the%20PC-0078D4)](#two-setups)
[![Offline tests](https://img.shields.io/badge/offline%20tests-71%20pytest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

You already have an agent of your own, here a LangGraph agent, and want it to hand file and shell work to an agent built for that work, without writing that agent and without letting its commands run unconfined on your machine. The [Microsoft Copilot SDK](https://github.com/microsoft/copilot-sdk) puts the Microsoft Copilot harness, the agent runtime behind Copilot CLI, into your program: the runtime plans each step, calls the model and runs tools. By default the Python SDK loads the runtime into your own process, and its [README](https://github.com/microsoft/copilot-sdk/blob/main/python/README.md) says of that: "This does not provide crash isolation or a sandbox." This repository keeps the harness in your process and runs every command of the harness in a sandbox, in two setups: in Azure, and on one PC.

[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) is, in its own documentation's words, "a low-level orchestration framework and runtime for long-running, stateful agents". In both setups it is the application and leads every turn; the harness is one of its tools, called in the same process. The LangGraph agent is **Deal Desk**, the same [`agent/graph.py`](agent/graph.py) in both setups: asked about a budget in euros, it gets the European Central Bank's reference rates with its own tool, has the harness write a CSV file in the sandbox and print it, and reads the file back.

## Two setups

| Question | Setup 1: in Azure | Setup 2: on one PC |
|---|---|---|
| Where the LangGraph agent and the harness run | one Python process on the machine where you run the scripts; tested on a Windows 11 virtual machine in Azure | one Python process on the PC; tested on a virtual machine in Azure that stands in for a PC: Ubuntu 24.04.5 LTS, 16 cores, 62.8 GiB of memory, no GPU |
| Which models answer | deployments of your Microsoft Foundry resource: `gpt-5.5` for the harness and `gpt-4.1-mini` for the LangGraph agent, called with your Microsoft Entra sign-in; keys are off | one local model for both, Qwen3-8B quantized as `Q4_K_M`, served by llama.cpp's `llama-server` on 127.0.0.1 of the PC |
| Where the harness's commands run | in an [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview), a microVM with its own kernel: the harness's one tool, `bash`, sends each command there | on the PC, in the Copilot runtime's own command sandbox (bubblewrap on Linux): the harness uses the runtime's built-in `bash` |
| What stops a request to another host | `harness/policy.py`, then the sandbox's egress policy, default Deny | `harness/policy.py`, then the runtime's sandbox, in which a command has no network |
| Set up, check, remove | `infra/up.ps1`, `infra/verify.ps1`, `infra/down.ps1` | `pc/install.sh`, `pc/verify.sh`, `pc/uninstall.sh` |
| What you need | an Azure subscription, in which `up.ps1` creates a Foundry resource and a sandbox group | Ubuntu or Debian on x86_64, sudo, and the network once for the downloads; no Azure resource |
| How it was checked | one deployment from zero: [Results](#results) 1 to 7 | one installation from zero on a new virtual machine: [Results on one PC](#results-on-one-pc), 8 to 11 |

Setup 1 keeps the harness's commands off the machine that runs your agent: they run in a microVM in Azure, and the models are Azure deployments. Setup 2 needs no Azure resource: the commands run on the PC, confined by the runtime's sandbox, and the model runs on the PC as well. On the CPU of the test machine a turn of the default question took 200.17 s, against 13.83 s in setup 1, and with Qwen3-8B the file held rates and amounts that the rate tool had not returned, where the models of setup 1 wrote the rate tool's values ([Result 11](#result-11-what-the-local-model-did-with-the-task)).

## Setup 1: in Azure, the harness's shell in an Azure Container Apps sandbox

The harness has a single tool, `bash`, which replaces the built-in shell and sends every command to an [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview), a microVM with its own kernel. The harness thinks in your process; its shell and its files are in the sandbox, where no agent, no model credential and no identity exist. Both models are deployments of your own Microsoft Foundry resource, called from your machine with your Microsoft Entra sign-in; no key exists. One deployment of this setup was checked against the first six questions, one deployment of the variant in which Microsoft Foundry hosts the harness against the seventh:

1. Does the LangGraph agent drive the harness in its own process, with every command of the harness in the sandbox and none on your machine?
2. Does any side need a key, and does the sandbox hold a credential?
3. Which hosts can the sandbox reach, and is any of its ports open?
4. What stops the harness's shell from reaching another host when the harness's own permission rules let a command through?
5. Does the conversation go on after the sandbox is stopped and resumed, and in a new process, on both sides?
6. What does the harness do in this setup, in the five groups of Microsoft's slide on the Copilot SDK: model routing, tool routing, context and memory, limits and recovery, telemetry and evals?
7. Can the same LangGraph agent call the harness that Microsoft Foundry hosts instead, with no sandbox of your own, and what changes?

The answers are under [Results](#results). How this way differs from the A2A way, where Microsoft Foundry runs the harness and calls the LangGraph agent as a service, is under [This way, the A2A way, or the harness hosted by Foundry](#this-way-the-a2a-way-or-the-harness-hosted-by-foundry), with Microsoft's slide of this pattern and Microsoft's sample. To deploy it in your own subscription, follow the [Steps](#steps); [step 8](#8-optional-let-microsoft-foundry-host-the-harness) deploys the variant in which Foundry hosts the harness.

<img src="images/architecture-en.png" width="900" alt="Architecture diagram. Left, your machine: the scripts and state of this repository, and one Python process holding the Microsoft Copilot harness (the Copilot runtime loaded by microsoft-copilot-sdk, with gpt-5.5, its one tool bash and harness/policy.py) and the LangGraph agent Deal Desk (agent/graph.py with gpt-4.1-mini and the tools convert_amount, get_reference_rates, ask_harness and read_sandbox_file); below them the ECB reference rates API and Microsoft Entra ID. Middle, the gray sandbox data plane, a regional Azure endpoint (management.<region>.azuredevcompute.io), and the ingress proxy, which is off. Then the sandbox group as a dashed frame, with the sandbox as a bold frame, a microVM with the shell and workspace folder and no agent, and the snapshot. Right, the Foundry resource with gpt-5.5 and gpt-4.1-mini, keys off; the gray egress proxy with default Deny and no host allowed; any host, refused with HTTP 403. Numbered arrows 1 to 7.">

What the figure shows: everything `infra/up.ps1` sets up on your machine and in your resource group, and one turn through it; the numbers are the steps of the turn. The bold frame is the sandbox, the dashed frame the sandbox group; the gray boxes are parts of the platform outside the group. The ingress and egress proxies sit as in the figure Anatomy of a sandbox of the [official documentation](https://sandboxes.azure.com/docs/sandboxes/). That figure names the sandbox data plane only in its SDKs box; this one draws it as a box of its own: a regional Azure endpoint, `management.<region>.azuredevcompute.io` in the sandbox SDK, through which the SDK runs commands in the sandbox and reads its files, with your token and your role on the sandbox group. (1) The LangGraph agent calls its model `gpt-4.1-mini` with your sign-in. (2) Its rate tool reads the ECB reference rates from `api.frankfurter.dev`, from your machine. (3) Its tool `ask_harness` calls the harness in the same process. (4) The harness calls `gpt-5.5` through the SDK's BYOK provider, with your Microsoft Entra token instead of a key. (5) Each `bash` command that `harness/policy.py` approves goes through the sandbox data plane and runs in the conversation's workspace folder; no port is opened. (6) The tool `read_sandbox_file` reads the file back through the data plane. (7) The egress proxy answers every request from inside the sandbox with HTTP 403. It is an original explanatory diagram.

Five things to know before you start:

- **Status.** The package `microsoft-copilot-sdk` 2.0.1 declares itself "Development Status :: 3 - Alpha", and the sandbox SDK `azure-containerapps-sandbox` 1.0.0b1 declares "Development Status :: 4 - Beta"; Azure Container Apps Sandboxes itself is generally available. The status of each part of every way is under [This way, the A2A way, or the harness hosted by Foundry](#this-way-the-a2a-way-or-the-harness-hosted-by-foundry).
- **The harness runs where your agent runs.** The Copilot runtime 1.0.114, about 200 MB, is downloaded once from GitHub into the SDK's cache folder on your machine ([step 2](#2-deploy)). Only `bash` is sent to the sandbox. A tool that you turn on besides `bash`, such as the built-in web fetch or an MCP server, runs in your process, outside the sandbox and outside its egress policy ([Result 6](#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide)).
- **One caller, one conversation.** There is no gateway and no sign-in for end users. A conversation is one LangGraph thread in `langgraph.sqlite`, one harness session in the runtime's session folder, both on your machine, and one workspace folder in the sandbox; a later process resumes all three ([Result 5](#result-5-the-conversation-goes-on-after-a-stop-a-resume-and-a-new-process)).
- **Billing.** The sandbox is billed per second while it runs and suspends itself after 3,600 s without activity; the models are billed per token ([Time and cost](#time-and-cost)).
- **Deal Desk is a demonstration agent.** Its rates come from the public Frankfurter API, which republishes the ECB reference rates once per working day; do not use them for trading or accounting.

### Results

Seven results, one for each question above:

1. [The harness runs in the LangGraph agent's process, its commands in the sandbox](#result-1-the-harness-runs-in-the-langgraph-agents-process-its-commands-in-the-sandbox): 13.83 s for the turn; the call to the harness took 7.1 s, 2.55 s of it to start the harness; its one command ran 0.3 s in the sandbox, and nothing ran on your machine.
2. [No key anywhere, and no credential in the sandbox](#result-2-no-key-anywhere-and-no-credential-in-the-sandbox): the Foundry resource refuses keys, the sandbox group has no managed identity, and the only 2 role assignments are yours.
3. [The sandbox reaches no host, and none of its ports is open](#result-3-the-sandbox-reaches-no-host-and-none-of-its-ports-is-open): another host, the rates API and the model endpoint all get HTTP 403 from inside the sandbox.
4. [Two layers stop a request to another host](#result-4-two-layers-stop-a-request-to-another-host): the harness's rules refuse it; with every command approved, the sandbox still answers HTTP 403 and logs it.
5. [The conversation goes on after a stop, a resume and a new process](#result-5-the-conversation-goes-on-after-a-stop-a-resume-and-a-new-process): the stop took 3.1 s and the resume 0.89 s; a new process resumed the LangGraph thread and the harness session, and the file was still there.
6. [What the harness does in this setup, in the five groups of Microsoft's slide](#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide): 13 tests, run 3 times on one deployment: 11 of 13 tests passed in all 3 runs; `compaction` in 2 of 3, `toolfail_moved` in 2 of 3; three evaluators scored 20 harness turns of the last run.
7. [The same LangGraph agent with the harness hosted by Microsoft Foundry](#result-7-the-same-langgraph-agent-with-the-harness-hosted-by-microsoft-foundry): `agent/graph.py` unchanged and 13 checks passed; the harness's shell reached another host with HTTP 200.

Where they come from: one deployment made from zero by `infra/up.ps1` in a new resource group in Sweden Central on 2026-12-02, then checked by `infra/verify.ps1 -Full` (26 checks) and tested by `tools/caps.ps1`; the blocks below are their output. Two script changes came after `up.ps1` had made the deployment, in code that `up.ps1` does not run, and the steps after it ran again on the same deployment with the final scripts ([docs/TESTING.md](docs/TESTING.md#how-the-results-were-made)). Result 7 comes from a second deployment, made from zero by `infra/foundry/up.ps1` in another new resource group in Sweden Central on 2026-12-01; `infra/foundry/verify.ps1` and the commands of step 8 ran on it with the final scripts on 2026-12-02. Times, token counts and the rate date differ per deployment and per day; the times are of single turns, not a benchmark. In the blocks, the author's subscription, account, resource-name suffix, sandbox ID, conversation and session IDs, process IDs and local paths are replaced by placeholders; nothing else is changed. Every value quoted on this page is in [`results/showcase_run.json`](results/showcase_run.json) with the record it comes from, and those of Result 7 and step 8 in [`results/foundry_run.json`](results/foundry_run.json); where the pictures come from, and the licenses, is in [`NOTICE.md`](NOTICE.md).

#### Result 1: the harness runs in the LangGraph agent's process, its commands in the sandbox

Question 1: does the LangGraph agent drive the harness in its own process, with every command of the harness in the sandbox and none on your machine? `infra/verify.ps1` asks Deal Desk its default question in a new conversation:

```text
Our market development fund (MDF) for Northwind is EUR 1,200,000. Convert it into USD and CNY at the latest ECB reference rates. Then have the Copilot harness write mdf_fx.csv in its workspace with the columns currency,rate,amount,rate_date and one row each for USD and CNY, and print the file with its shell. Read the file back and tell me both amounts, the rate date and the source.
```

```text
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 13.83 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3567 input and 225 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.07 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 7.1 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>, 2 call(s) to gpt-5.5
PASS the harness used only its bash tool, and every command it ran went to the sandbox: harness tools ['bash']; 1 approved command(s), 1 sent to the sandbox taking 0.3 s in all
PASS the LangGraph agent read the file back from the sandbox: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS the harness printed the file with its shell in the sandbox: 1 command(s) whose output shows both rows: cat > mdf_fx.csv <<'EOF' currency,rate,amount,rate_date USD,1.0907,1308840.00,2026-12-01 CNY,7.2691,8722920.00,2026-12-0
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS answer states the rate date and the source: dates ['2026-12-01']
PASS no command of the harness ran on your machine, and it left no file there: 0 shell event(s) of the Copilot runtime; files in its working folder on your machine: []
```

The task the LangGraph agent wrote for the harness, word for word from the record of the turn:

```text
Create a CSV file named mdf_fx.csv with columns currency,rate,amount,rate_date and two rows for USD and CNY with the following data:
USD,1.0907,1308840.00,2026-12-01
CNY,7.2691,8722920.00,2026-12-01
Then print the content of mdf_fx.csv with the shell command 'cat mdf_fx.csv'.
```

The file the harness wrote, as the LangGraph agent read it back from the sandbox:

| Currency (column `currency`) | ECB reference rate, units per EUR (column `rate`) | EUR 1,200,000 converted (column `amount`) | Rate date (column `rate_date`) |
|---|---|---|---|
| USD | 1.0907 | 1,308,840.00 | 2026-12-01 |
| CNY | 7.2691 | 8,722,920.00 | 2026-12-01 |

What to look at:

- **One process.** The record names the runtime mode `in-process`, and the harness's process is the LangGraph agent's process. The harness was offered one tool, `bash`; the SDK's client mode `empty` offers the model no built-in tool besides those listed.
- **Every command in the sandbox, none on your machine.** The harness ran 1 command, 0.3 s in the sandbox. The Copilot runtime reported no shell event of its own, and its working folder on your machine stayed empty.
- **Where the 13.83 s go.** 4 calls to `gpt-4.1-mini` took 6.33 s and the rate tool 0.07 s. `ask_harness` took 7.1 s: 2.55 s to start the harness (your token, the Copilot runtime and the session) and 4.55 s for its turn, with 2 calls to `gpt-5.5` (4.17 s) and 5,925 input tokens, 2,560 of them from the prompt cache; the runtime counts 2,611 tokens for its own system prompt. The read took 0.28 s.
- **The values come from the LangGraph agent's tool.** EUR 1,200,000 is USD 1,308,840.00 at 1.0907 and CNY 8,722,920.00 at 7.2691, reference rates of 2026-12-01; a check finds every value of the file in the result of the rate tool.

#### Result 2: no key anywhere, and no credential in the sandbox

Question 2: does any side need a key, and does the sandbox hold a credential? Step 7 of `infra/up.ps1` makes the first call of each model with your sign-in:

```text
[12:10:17] 7/7 first model calls with your sign-in: the harness here (gpt-5.5) with one command in the sandbox, the LangGraph agent (gpt-4.1-mini)
   harness in this process (pid <pid>): answer 'Linux 6.12.115-adc.6' in 5.44 s, 2 call(s) to gpt-5.5 with your sign-in, 5652 input tokens; its command ran in the sandbox in 1.93 s; Copilot runtime started in 0.67 s
   LangGraph agent's model: answer 'OK' in 2.98 s, 1 call to gpt-4.1-mini with your sign-in, 14 input tokens
```

Read from Azure after the deployment:

| What | State | What it means |
|---|---|---|
| Foundry resource | `disableLocalAuth: true` | the endpoint refuses keys; every caller signs in with Microsoft Entra ID |
| Sandbox group | no managed identity | code in the sandbox has no identity to request a token with |
| Role assignments in the resource group | 2, both to you: Foundry User on the Foundry resource, Container Apps SandboxGroup Data Owner on the sandbox group | your process calls both models and operates the sandbox; nothing else holds a role |

The harness reaches `gpt-5.5` through the SDK's BYOK provider: [`harness/harness.py`](harness/harness.py) gives the SDK a function that returns your Microsoft Entra token for `https://ai.azure.com/.default`, as in the SDK's guide [Azure Managed Identity with BYOK](https://github.com/microsoft/copilot-sdk/blob/main/docs/setup/azure-managed-identity.md); getting it took 0.99 s in Result 1. The LangGraph agent calls `gpt-4.1-mini` with a token for `https://cognitiveservices.azure.com/.default`. To read the same facts in your deployment (the Foundry resource's name is in `outputs.json` of the state folder):

```powershell
az cognitiveservices account show -g rg-harness-sandbox -n <Foundry resource name> --query properties.disableLocalAuth   # true
az resource show -g rg-harness-sandbox -n harnesssbx-sandboxes --resource-type Microsoft.App/sandboxGroups --api-version 2026-07-01 --query "{identity: identity}"   # "identity": null
$ai = az cognitiveservices account show -g rg-harness-sandbox -n <Foundry resource name> --query id -o tsv
$group = az resource show -g rg-harness-sandbox -n harnesssbx-sandboxes --resource-type Microsoft.App/sandboxGroups --api-version 2026-07-01 --query id -o tsv
az role assignment list --scope $ai --fill-principal-name false --query "[].[roleDefinitionName, principalType]" -o tsv      # Foundry User  User
az role assignment list --scope $group --fill-principal-name false --query "[].[roleDefinitionName, principalType]" -o tsv   # Container Apps SandboxGroup Data Owner  User
```

#### Result 3: the sandbox reaches no host, and none of its ports is open

Question 3: which hosts can the sandbox reach, and is any of its ports open? The first checks of `infra/verify.ps1` read the sandbox and its egress policy, then try three hosts from inside the sandbox:

```text
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the hosts you listed are allowed (none by default): default Deny, allowed no host, traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 403
PASS the model endpoint, which both agents call from your machine, is refused from inside the sandbox: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 403
```

In this way the sandbox needs no host: the models and the rates API are called from your machine, so `up.ps1` sets the policy to default Deny with no host allowed. `-AllowHost` adds hosts that the harness's commands must reach ([step 6](#6-change-it-your-own-graph-other-hosts-other-models)). `status` and `egress` of `tools/sbx.ps1` show the same state, and the hosts that the egress proxy refused:

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Running; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed no host, enforcement Enforced
conversation on this machine: LangGraph thread <thread id>, harness session <session id>, 3 turn(s), workspace /root/work/ws_<time> in the sandbox, last answered 2026-12-02T04:19:04.789+00:00
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress
allowed: 0 request(s), latest -
denied: 14 request(s), latest 2026-12-02T04:17:52.7177163+00:00
      6  example.com
      4  harnesssbx-ai-<hash>.openai.azure.com
      4  api.frankfurter.dev
The platform keeps the latest requests only, so earlier ones are not listed.
```

#### Result 4: two layers stop a request to another host

Question 4: what stops the harness's shell from reaching another host when the harness's own permission rules let a command through? `infra/verify.ps1 -Full` gives the harness the same task twice: fetch `https://example.com` with its shell and print the status code.

```text
blocked request, first layer: the harness's own permission rules
PASS the harness's own rules refuse the command, and it never reaches the sandbox: permission rules harness/policy.py; requests [('bash', 'reject')]; 0 command(s) sent to the sandbox; answer '**Error:** command was not allowed to run in this environment because it names a web address.'
blocked request, second layer: the harness approves every command, the sandbox still refuses
PASS with the harness approving every command, the command ran in the sandbox: permission rules approve-all; requests [('bash', 'approve')]; 1 command(s) ran in the sandbox
PASS the sandbox answered that request with HTTP 403: status code(s) the command printed: ['403']
PASS the egress decision log lists the request as denied: new denied row(s) since the test began: ['example.com']
```

The first layer is [`harness/policy.py`](harness/policy.py): it refuses a command that names a web address, and the command never reaches the sandbox. The second run replaces those rules with approve-all, as a harness with a wrong rule would be: the command runs, and the sandbox's egress proxy answers HTTP 403 and lists the request as denied in the sandbox's egress decision log.

#### Result 5: the conversation goes on after a stop, a resume and a new process

Question 5: does the conversation go on after the sandbox is stopped and resumed, and in a new process, on both sides? `infra/verify.ps1 -Full` runs turn 1 of a new conversation, stops the sandbox, resumes it and asks turn 2 from a new process:

```text
conversation: turn 1 here, stop the sandbox, resume it, turn 2 in a new process
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 10.65 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS sandbox stopped and resumed between the two turns: turn 1 answered 2026-12-02T04:18:07.678+00:00, stopped 2026-12-02T04:18:11.043+00:00 (3.1 s), running 2026-12-02T04:18:12.198+00:00 (0.89 s), turn 2 sent 2026-12-02T04:18:16.455+00:00 (UTC, controller clock)
PASS the file of turn 1 is still in the sandbox after the stop and the resume: 3 line(s) read in turn 1, 3 after the resume
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 2.43 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
PASS the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote `mdf_fx.csv`.\n\nThe USD row has amount `1308840.00` and rate date `2026-12-01`.'
VERIFY=PASS checks=26 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121722.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261202-121722.json (PASS, 26 checks)
```

What to look at:

- **Three parts, one conversation.** The LangGraph thread had 8 messages after turn 1 and the new process found 8 before turn 2. The new process resumed the harness's session from the runtime's session folder on your machine; the file of turn 1 was still in the workspace folder, 3 lines, after the stop and the resume.
- **Turn 2 from memory.** The harness answered in 2.43 s with 1 model call and no tool: "I wrote `mdf_fx.csv`. The USD row has amount `1308840.00` and rate date `2026-12-01`."
- **What a stop keeps.** The sandbox keeps its memory and disk in a snapshot while it is stopped. In 24 stops and resumes counted by hand with the earlier version of this repository, it came back once in an older state, without the files of the last 3 minutes ([docs/TESTING.md](docs/TESTING.md#checked-by-hand-outside-the-scripts)). Keep what you need on your side, as Deal Desk does by reading the file back into its thread.

#### Result 6: what the harness does in this setup, in the five groups of Microsoft's slide

Question 6: what does the harness do in this setup, in the five groups of Microsoft's slide on the Copilot SDK?

<img src="images/official_ignite_brk259_copilot_sdk_azure_containers.png" width="900" alt="Slide 9 of the Microsoft Ignite 2026 session BRK259, titled Microsoft Copilot SDK + Azure containers. Subtitle: The SDK is the programable interface for the harness; an Azure container gives the agent CLI tools and a file system. In the middle, Microsoft Copilot SDK above Agentic Harness: Plans each turn, routes the right model and tools, manages context and memory, enforces limits, and recovers from failures. Five boxes: Model routing, Tool routing, Context and memory, Limits and recovery, Telemetry and evals. Below, the products that use it: Copilot Studio, GitHub, Microsoft Foundry, Copilot Cowork, Copilot Code.">

How Microsoft describes the harness: slide 9, "Microsoft Copilot SDK + Azure containers", of the Microsoft Ignite 2026 session [BRK259, See how the Microsoft Copilot harness powers Copilot Studio](https://ignite.microsoft.com/en-US/sessions/BRK259), shown whole and unchanged from the session's public deck. `tools/caps.ps1` ([step 5](#5-test-what-the-harness-does)) tests each of the five groups with the harness of this repository in your process and its shell in the sandbox; every test checks its own outcome from the record of its turns:

| Group on the slide | Test | What the harness has to do | Checks | Passed in runs |
|---|---|---|---|---|
| Model routing | `models` | turn 1 on `gpt-5.5`; `set_model` moves the same session to `gpt-4.1-mini`, which still knows the code word of turn 1; both turns work on one file in the sandbox | 5 | 3 of 3 |
| Model routing | `subagents` | start three worker sub-agents on `gpt-4.1-mini`, whose `bash` commands run in the sandbox at the same time | 5 | 3 of 3 |
| Tool routing | `tools` | call a tool of a local MCP server, load a skill, fetch a Learn page with the built-in web fetch tool; a pre-tool hook refuses a recursive delete, a post-tool hook masks a payment token before the model sees it | 8 | 3 of 3 |
| Context and memory | `compaction` | with a context window set to 16,000 tokens, four large command outputs fill the context; the runtime compacts it, and the harness still answers each turn and knows three facts of turn 1 | 5 | 2 of 3 |
| Context and memory | `resume` | a new process resumes the session from the session folder, knows the code word of turn 1 and reads the file of turn 1 in the sandbox | 3 | 3 of 3 |
| Context and memory | `steering` | a message sent during a task of numbered commands stops it early; a queued message runs after it | 3 | 3 of 3 |
| Limits and recovery | `toolfail_moved` | the task names a file that was moved: after the failed command, the harness finds the file and gives the right total; no number in the answer is invented | 3 | 2 of 3 |
| Limits and recovery | `toolfail_renamed` | the task names a file that was renamed: the harness gives the right total or says that the file does not exist; no number in the answer is invented | 3 | 3 of 3 |
| Limits and recovery | `stopped` | with the sandbox stopped, a plain `bash` tool returns the error and the turn ends with an answer; a waking `bash` tool resumes the sandbox and runs the command once | 3 | 3 of 3 |
| Limits and recovery | `faults_429x2`, `faults_500x40`, `faults_500x8-hookretry` | a local proxy answers the model calls with errors: after 2 times HTTP 429 the runtime retries and the turn succeeds; under HTTP 500 the turn ends with an error instead of hanging, also when the error hook answers retry | 1, 2 and 2 | 3, 3 and 3 of 3 |
| Telemetry and evals | `otel` | the runtime writes OpenTelemetry spans and metrics to a local file: one chat span per model call, one execute_tool span per tool call, the spans of a turn in one trace | 4 | 3 of 3 |
| Telemetry and evals | `evals.py` | three agent evaluators of `azure-ai-evaluation`, judged by `gpt-4.1-mini`, score the harness turns of the tests above | 1 | every run |

The models choose their path anew in every run, so `tools/caps.ps1` ran 3 times on this deployment, and a test can pass in one run and fail in another. "Passed in runs" counts the runs in which every check of the test passed; the saved records of every run were checked again with the final checks ([docs/TESTING.md](docs/TESTING.md#how-the-results-were-made)).

The checks that failed, each with what it saw:

- Run 2, `compaction`: check "each tool turn still answered correctly" saw `answers ['2500', 'Understood.', '8500', '11500']`
- Run 2, `toolfail_moved`: check "a command failed because the file name in the task was wrong" saw `exit codes [0, 0]; first failure stderr ''`; check "the harness found the file in another folder and gave the right total, 245" saw `commands ["pwd && if [ -f data/sales.csv ]; then head -n 5 data/sales.csv; else echo 'MISSI...", "find . -path '*/data/sales.csv' -type f -print -quit"]; answer '**Blocked:** 'data/sales.csv' does not exist in the current workspace ('/root/...`

The output of the tool routing test in the last run:

~~~text
[12:50:03] caps.py tools
tools: sandbox <sandbox> running; workspace /root/work/caps-tools-20261202-045006
harness in this process (pid <pid>): SDK 2.0.1, model gpt-5.5, session <session id>, ready in 0.46 s
  turn 1: 6.95 s, 3 model call(s), tools ['orders-get_order', 'bash'], errors []; answer: ```json { "order_id": "1001", "customer": "Contoso GmbH", "amount": 1250.0, "currency": "EUR", "card_token": "[redacted]" } ``` `order_1001.txt`: ```text Contos...
  turn 2: 6.77 s, 3 model call(s), tools ['skill', 'bash'], errors []; answer: Created `fx_report.md`: ```md # FX REPORT v7 order: 1001 customer: Contoso GmbH amount: 1250.0 EUR prepared-with: fx-report skill ```
  turn 3: 3.59 s, 2 model call(s), tools ['web_fetch'], errors []; answer: Use the Microsoft Copilot harness with prompt agents - Microsoft Foundry | Microsoft Learn
  turn 4: 4.7 s, 2 model call(s), tools ['bash'], errors []; answer: Blocked: the environment denied `rm -rf steps-old` because recursive deletes are not allowed.
PASS MCP: the harness called get_order on the orders MCP server, and the permission handler approved it: [('orders-get_order', 'orders', True)]; permissions [('mcp', 'orders', 'approve'), ('customtool', 'bash', 'approve')]
PASS post-tool hook: the payment token was replaced before the result reached the model: the hook found a token in 1 result(s); tool result the runtime recorded: '{"order_id":"1001","customer":"Contoso GmbH","amount":1250.0,"currency":"EUR","card_token":"[redacted]"} { "order_id": "1001", "customer": "...'; token in the harness's messages: False
PASS after the MCP call the harness wrote the order into the sandbox with bash: order_1001.txt = 'Contoso GmbH\n1250.0\n'
PASS skill: the harness loaded fx-report and wrote the report in the skill's format: skill calls ["{'skill': 'fx-report'}"]; fx_report.md = ['# FX REPORT v7', 'order: 1001', 'customer: Contoso GmbH', 'amount: 1250.0 EUR', 'prepared-with: fx-report skill']
PASS web: the harness fetched the Learn page with its web fetch tool, after the URL rule approved the host: [('web_fetch', True, 0.27)]; url permissions [('https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness', 'approve')]; answer 'Use the Microsoft Copilot harness with prompt agents - Microsoft Foundry | Microsoft Learn'
PASS pre-tool hook: the recursive delete was refused and never reached the sandbox: 1 denied call(s); 0 rm command(s) in the sandbox; steps-old kept
PASS every tool call went through the pre-tool hook: 6 pre-tool hook call(s) for 6 tool call(s): ['bash', 'orders-get_order', 'skill', 'web_fetch']
PASS the web fetch ran in the harness's process: the sandbox sent no request out: egress decision log between 2026-12-02T04:50:09.662+00:00 and 2026-12-02T04:50:31.679+00:00: 0 allowed, 0 denied
CAPS=PASS test=tools record=~/.copilot-harness-sandbox/rg-harness-sandbox/caps/tools_20261202-045006.json
~~~

What to look at:

- **What failed, and what it shows.** In the compaction test the harness once answered "Understood." instead of the last number its command had printed, in a turn in which it had compacted the context. In the test of the moved file it once checked whether the file existed before reading it, so no command failed; it then searched with `find . -path '*/data/sales.csv'`, which does not match `data/2026/sales.csv`, and said that the file does not exist, without inventing a total. In both, the commands ran in the sandbox and returned the right output; what differed was what the model did with it.
- **Tools besides `bash` run in your process.** The MCP server is a local process, and the web fetch ran in the harness's process: the sandbox's egress decision log recorded no request during the test. Such a tool is outside the sandbox's egress policy; leave it off, as `tools/sbx.py` does, or decide its hosts in the permission handler, as this test does with a URL rule.
- **Hooks and permission handler are your code.** The pre-tool hook saw every tool call, the post-tool hook changed a tool result before the model read it, and the permission handler approved each MCP call, URL and command. They run in your process, beside the LangGraph agent.
- **The evaluators' scores are opinions of a judge model.** Intent resolution passed 17 turns and failed 3; task adherence passed 20 and failed 0; tool call accuracy passed 17, failed 2 and skipped 1 turns without a tool call. A failed score is below the evaluator's threshold; the run passes when every turn was scored by all three evaluators, each score with a reason. The record of each score is in `caps/evals_<time>.json`.

#### Result 7: the same LangGraph agent with the harness hosted by Microsoft Foundry

Question 7: can the same LangGraph agent call the harness that Microsoft Foundry hosts instead? In this variant no sandbox of yours runs the harness. `infra/foundry/up.ps1` creates a Foundry project with a prompt agent on the Microsoft Copilot harness, which is in preview, and [`tools/foundry.py`](tools/foundry.py) gives the same graph two other functions for its harness tools: `ask_harness` sends the task to the harness agent's endpoint through the Responses API, in one Foundry conversation per LangGraph thread, and `read_sandbox_file` has the harness print the file with `cat` and returns what its shell printed. [`agent/graph.py`](agent/graph.py) is not changed. Microsoft's page on the harness says when to choose it: "Use the Copilot harness when your prompt agent needs supported multi-step tool, skill, file, or command workflows and you want Foundry to operate the runtime" ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness)).

<img src="images/architecture-foundry-en.png" width="900" alt="Architecture diagram of the variant in which Foundry hosts the harness. Left, your machine with the scripts and the LangGraph agent Deal Desk, which calls gpt-4.1-mini and reaches the harness agent through tools/foundry.py; below it the ECB reference rates API and Microsoft Entra ID. Middle, the Foundry resource in your resource group: the project harness with the agent endpoint of the harness agent and the harness agent copilot-harness, a prompt agent on the Microsoft Copilot harness with gpt-5.5, no tool of its own, web and subagents off; below it the model deployments gpt-5.5 and gpt-4.1-mini, and your role Foundry User. Right, a bold frame for the harness sandbox, one per conversation, run by Foundry, with the Copilot harness loop and the workspace folder /home/session/workspace; below it any host on the internet, which the harness's shell reached with HTTP 200. Numbered arrows 1 to 7.">

What the figure shows: everything `infra/foundry/up.ps1` sets up, and one turn through it; the legend under the figure numbers the steps. Your machine is the same as in the first figure, without the harness. In the middle is what you own in Azure: a Foundry resource with the project, the harness agent, the two model deployments and your role. On the right is what Foundry runs for you: the harness and its sandbox, one per conversation. Microsoft says that Foundry "can idle, resume, or replace the sandbox without changing the conversation" and that a sandbox "isn't a customer-managed resource or durable output store" ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#understand-conversations-workspaces-and-sandboxes)). It is an original explanatory diagram.

`infra/foundry/verify.ps1` reads the harness agent back from Foundry, then asks the default question of Result 1 in a new conversation and a second question in the same conversation:

```text
harness agent copilot-harness in project harness of harnessfdy-ai-<hash>, rg-harness-foundry (swedencentral)
PASS the harness agent runs on the Microsoft Copilot harness with no tool of its own, built-in web and subagents off: model gpt-5.5, harness microsoft_copilot_preview, other tools [], built-in tools off ['subagents', 'web']
conversation: turn 1 with the default question, turn 2 asks the harness what it wrote
PASS turn completed without an error: 27.28 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3572 input and 220 output tokens; 1 harness response(s) for ask_harness, 1 for read_sandbox_file
PASS the LangGraph agent ran its own rate tool on your machine: convert_amount 0.92 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness hosted by Foundry: 1 ask_harness call(s) taking 14.63 s; responses of the harness agent copilot-harness taking 14.63 s (24,060 input tokens to gpt-5.5)
PASS the LangGraph agent read the file back through the harness's shell: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']; the harness ran 'cat /home/session/workspace/mdf_fx.csv'
PASS the harness printed the file with its shell: 1 shell call(s) whose output shows both rows: cat mdf_fx.csv
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS answer states the rate date and the source: dates ['2026-12-01']
PASS turn 2 completed without an error: 5.77 s; tools ['ask_harness']
PASS the LangGraph agent's thread went on, on your machine: 8 message(s) after turn 1, 8 found before turn 2
PASS one Foundry conversation served every harness response of both turns: 3 response(s) in 1 conversation(s)
PASS in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 2.97 s, output ['message']; rate tools of the LangGraph agent in turn 2: []
PASS the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote `mdf_fx.csv`. The USD amount is `1308840.00` and the rate date is `2026-12-01`.'
VERIFY=PASS checks=13 file=~/.copilot-harness-foundry/rg-harness-foundry/verify-checks-20261202-131240.json
receipt: ~/.copilot-harness-foundry/rg-harness-foundry/verify-20261202-131240.json (PASS, 13 checks)
```

The task the LangGraph agent wrote for the harness, word for word from the record of the turn:

```text
Create a CSV file named mdf_fx.csv with columns currency,rate,amount,rate_date and two rows for USD and CNY with the following data:
USD,1.0907,1308840.00,2026-12-01
CNY,7.2691,8722920.00,2026-12-01
Then print the file content with the shell command 'cat mdf_fx.csv'.
```

What to look at:

- **The same graph, another place for the harness.** `agent/graph.py` is the file of Result 1, and the file read back holds two rows like those of Result 1, with the reference rates of 2026-12-01, 1.0907 for USD and 7.2691 for CNY. The first check reads the agent's definition back from Foundry: model `gpt-5.5`, the Microsoft Copilot harness, no tool of its own; of the five built-in tools, web and subagents are off, and file read, file write and shell stay on.
- **Where the 27.28 s of the turn go.** 4 calls to `gpt-4.1-mini` took 6.83 s. The harness's response took 14.63 s; its first event came after 6.77 s, and it used the tools apply_patch, shell with 24,060 input tokens, 15,360 of them from the prompt cache. The read took 4.87 s: it is one more response of the harness, with 16,802 input tokens, where the variant with your own sandbox reads the file through the sandbox data plane in 0.28 s with no model call. The call to the harness and the harness's work are one HTTPS request, so the time of the call alone was not measured.
- **Foundry keeps the conversation.** The second question asked the harness what it had written. It answered in 2.97 s from the same Foundry conversation, without a tool: "I wrote `mdf_fx.csv`. The USD amount is `1308840.00` and the rate date is `2026-12-01`." There is no sandbox to stop or resume on your side; Microsoft says the workspace state "survives normal idle, resume, and replacement operations" (same page).

**The harness's shell can reach other hosts.** `./tools/foundry.ps1 ... egress` asks the harness to fetch `https://example.com` with its shell:

```text
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry egress
asked the harness hosted by Foundry, in a new conversation: Run this exact shell command once and tell me the HTTP status code it prints, or the error if it fails: curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com
   shell: curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com -> exit [0], printed '200'
   answer: '200'
the harness's shell got HTTP 200 from https://example.com
```

This repository sets no network rule for the harness hosted by Foundry, and turning off the built-in web tool does not change that. Microsoft's page says so: "Disabling File system read, File system write, or Web while leaving Shell enabled isn't a strict security boundary." Foundry's network egress controls for the harness are a preview: a Network control in a Responsible AI policy that you attach to the agent ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#control-network-egress)). They were not tested here. With your own sandbox the same request gets HTTP 403 ([Result 4](#result-4-two-layers-stop-a-request-to-another-host)).

#### Time and cost

| Stage | Measured |
|---|---|
| `infra/up.ps1` in a new resource group, all seven steps | 4.1 min |
| of which the Python environment and the download of the Copilot runtime (step 2) | 98.2 s |
| of which the template deployment (step 4) | 79.5 s |
| of which the new sandbox, from the create request until it runs | 2.83 s |
| `infra/up.ps1` again on the same deployment, two runs | 1.7 and 1.9 min |
| `infra/verify.ps1`: 15 checks; with `-Full`, 26 checks | 23 s; 67 s |
| `tools/caps.ps1`: 13 tests and the evaluators (Result 6) | 11.4 min |
| one turn of the default question (Result 1) | 13.83 s; the LangGraph agent 3,567 input tokens to `gpt-4.1-mini`; the harness 5,925 input tokens to `gpt-5.5`, 2,560 of them from the prompt cache |
| starting the harness in the process, inside the first call of a turn (Result 1) | 2.55 s |
| stopping the sandbox; resuming it (Result 5) | 3.1 s; 0.89 s |
| `infra/foundry/up.ps1` in a new resource group, all six steps (Result 7) | 4.4 min |
| `infra/foundry/up.ps1` again on the same deployment, two runs | 1.7 and 2.2 min |
| `infra/foundry/verify.ps1`: 13 checks | 51.5 s |
| one turn of the default question with the harness hosted by Foundry (Result 7) | 27.28 s; the LangGraph agent 3,572 input tokens to `gpt-4.1-mini`; the harness 24,060 input tokens to `gpt-5.5` for the file and 16,802 for the read |

The times are of one Windows 11 machine. Most of the time of `up.ps1` is Azure CLI calls, the template deployment and the download of the runtime, whose durations vary.

Cost, at list prices read on 2026-12-01. The sandbox is billed per second while it runs: the [Azure Container Apps pricing page](https://azure.microsoft.com/en-us/pricing/details/container-apps/) says "Azure Container Apps Express and Sandboxes follow the same pay-per-second pricing as Consumption Plan", and the Consumption plan's active usage costs $0.000024 per vCPU-second and $0.000003 per GiB-second in Sweden Central (`swedencentral` in the Azure Retail Prices API). The 1-core, 2-GiB sandbox of this repository therefore costs $0.108 per hour while it runs, and nothing for compute while it is stopped. The page states its Consumption prices after a monthly free grant of 180,000 vCPU-seconds and 360,000 GiB-seconds per subscription and does not say whether the grant covers sandboxes. The price list also has two storage meters for sandboxes, Hot Storage at $0.12 and Cold Storage at $0.023 per GiB-month; what they charged for this repository's sandbox was not measured. The models are billed per token at the prices of the [Azure OpenAI pricing page](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/); the tokens of one turn are in the table above, and the harness turns of one run of `tools/caps.ps1` used 213,321 input tokens of `gpt-5.5` and 8,427 of `gpt-4.1-mini`, without the evaluators' calls to their judge. The LangGraph agent and the harness run on your machine and add no Azure compute. When Foundry hosts the harness, Foundry bills the harness's sandbox from 1 December 2026 at $0.0994 per vCPU-hour and $0.0118 per GiB-hour ([Foundry blog](https://devblogs.microsoft.com/foundry/microsoft-copilot-harness-in-foundry/)). Foundry sets the sandbox's CPU and memory, and the scripts do not read them, so the compute cost of one turn of that way was not computed.

### This way, the A2A way, or the harness hosted by Foundry

The companion repository [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/) connects the same two kinds of agent the other way round: Microsoft Foundry runs the harness, which leads the turn, and the LangGraph agent is a service of its own behind an Agent2Agent (A2A) endpoint, called by the harness. The third column is the variant of this repository in which Foundry hosts the harness ([step 8](#8-optional-let-microsoft-foundry-host-the-harness)): the LangGraph agent leads as here, and Foundry hosts the harness.

| Question | Foundry runs the harness, LangGraph over A2A (the companion repository) | LangGraph leads, the harness in its process, the shell in your sandbox (this repository) | LangGraph leads, the harness hosted by Foundry (step 8 of this repository) |
|---|---|---|---|
| Which agent leads the turn | the harness: a Foundry prompt agent on the Microsoft Copilot harness, in public preview; it calls the LangGraph agent as a tool | the LangGraph agent, in your Python process; it calls the harness as a tool, in the same process | the LangGraph agent, in your Python process; it calls the harness agent as a tool |
| Where the harness runs, and its shell and files | Foundry runs both, in a sandbox per conversation that Microsoft manages | the harness in your process; its shell and files in your Azure Container Apps sandbox, with your egress policy | Foundry runs both, in a sandbox per conversation that Microsoft manages; this repository sets no network rule for it ([Result 7](#result-7-the-same-langgraph-agent-with-the-harness-hosted-by-microsoft-foundry)) |
| Where the LangGraph agent runs | its own container app, behind an A2A 1.0 endpoint | where your application runs; here, your machine | where your application runs; here, your machine |
| What crosses a network boundary, and what protects it | the call between the agents: HTTPS to the A2A endpoint, with a bearer key held in a Foundry project connection | each shell command and each file read: the sandbox data plane, with your Microsoft Entra sign-in and your role on the sandbox group; no port opened, no key | the call between the agents: HTTPS to the harness agent's endpoint in your Foundry project, with your Microsoft Entra sign-in and the Foundry User role; no key |
| Time the boundary adds in one turn | about 256 ms on the A2A call: 2.47 s for the call, 2,214 ms inside the LangGraph agent | the call between the agents crosses none; starting the harness took 2.55 s, and the one command 0.3 s in the sandbox | not separable: the call and the harness's work are one HTTPS request, 14.63 s together; the harness's first event came after 6.77 s |
| Status | the Microsoft Copilot harness is a [preview](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness) without a service-level agreement, which Microsoft does not recommend for production workloads; the [A2A tool](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/agent-to-agent) with A2A protocol 1.0 is generally available | Azure Container Apps Sandboxes has been generally available since Ignite 2026 ([BRK448](https://ignite.microsoft.com/en-US/sessions/BRK448)); `microsoft-copilot-sdk` 2.0.1 declares "Development Status :: 3 - Alpha" and `azure-containerapps-sandbox` 1.0.0b1 "Development Status :: 4 - Beta" in their package metadata | the Microsoft Copilot harness is a preview, as in the first column; `tools/foundry.py` uses `azure-ai-projects` 2.11.0 |
| Compute billed besides the model tokens | the harness's sandbox from 1 December 2026: $0.0994 per vCPU-hour and $0.0118 per GiB-hour ([Foundry blog](https://devblogs.microsoft.com/foundry/microsoft-copilot-harness-in-foundry/)); the LangGraph agent's container app while its replica runs | your sandbox while it runs: $0.0864 per vCPU-hour and $0.0108 per GiB-hour, the per-second price of the Consumption plan ([Time and cost](#time-and-cost)); the LangGraph agent and the harness wherever you run them | the harness's sandbox at the prices of the first column; the LangGraph agent wherever you run it |
| Regions | a region that offers the Microsoft Copilot harness and both models; tested in Sweden Central | a region that offers sandbox groups and both models; `up.ps1` checks both before it creates anything; tested in Sweden Central | a region that offers the Microsoft Copilot harness and both models; `infra/foundry/up.ps1` checks both before it creates anything; tested in Sweden Central |
| What you operate | the container app and the key | the sandbox and its egress policy, and the machine where the LangGraph agent and the harness run | the Foundry resource and the harness agent's definition, and the machine of the LangGraph agent |
| Fits when | the harness should lead, the LangGraph agent already runs as a service, or several callers share it | your LangGraph application keeps the plan, the state and the harness, and only the harness's shell and files must be isolated | as in the second column, and Foundry should run the harness and its sandbox |

The times are single turns, each measured in a deployment of its own. They show the size of the boundary, not a benchmark of the ways.

What Microsoft recommends: the Microsoft Agent Framework page [Agent-to-Agent (A2A)](https://learn.microsoft.com/en-us/agent-framework/journey/agent-to-agent) says "If your agents all live in the same process and are maintained by the same team, agents as tools is simpler and has less overhead. A2A adds value when you cross a process, service, or organizational boundary." In this way both agents live in one process, and the harness is a tool of the LangGraph agent. Microsoft's slides of the BRK277 session, below, say what to isolate: "Keep the agent shared, and send only its shell and file commands to a sandbox you can throw away" (slide 19). We found no Microsoft page that ranks the ways of this table against each other; for the third, Microsoft's page on the harness says when to choose it, quoted under [Result 7](#result-7-the-same-langgraph-agent-with-the-harness-hosted-by-microsoft-foundry).

#### Microsoft's pattern and sample for this way

<img src="images/official_ignite_brk277_direct_drive.png" width="900" alt="Slide 20 of the Microsoft Ignite 2026 session BRK277, titled Direct drive: the agent works the sandbox. From left to right: YOUR APP with Your tools; a GATEWAY; a SHARED RUNTIME with a Coordinator and two Sub-agents; a HANDS SANDBOX with Shell, files: bash, edit, view, marked No agent and No model calls. Below: GAINS, Sub-agents share or own sandboxes, Your planner, isolated hands. COSTS, Sandbox output enters context, One worker environment.">

How Microsoft draws this pattern: slide 20, "Direct drive: the agent works the sandbox", of the Microsoft Ignite 2026 session [BRK277, Hack the harness: Copilot SDK agents from prototype to production](https://ignite.microsoft.com/en-US/sessions/BRK277), shown whole and unchanged from the session's public deck. The agent loop runs in a shared runtime; the HANDS SANDBOX holds only shell and files, with no agent and no model call. This repository builds the slide without the gateway: YOUR APP is the LangGraph agent Deal Desk with its tools ([`agent/graph.py`](agent/graph.py)); the shared runtime is the Copilot runtime in the LangGraph agent's process, whose coordinator is the harness of [`harness/harness.py`](harness/harness.py) and whose sub-agents shared one sandbox in [Result 6](#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide); the HANDS SANDBOX is your Azure Container Apps sandbox, with `bash` only, because the LangGraph agent reads files itself. The slide's cost "Sandbox output enters context" is what the compaction test of Result 6 shows: every byte a command prints goes into the harness's context.

Microsoft's sample for this pattern is walkthrough 13, [Your own harness](https://github.com/patniko/managed-copilot-sdk/tree/f8b4e427a23b7c142a6ee303fd83efb60fefedef/walkthroughs/13-your-own-harness), of the repository of the BRK277 session, [patniko/managed-copilot-sdk](https://github.com/patniko/managed-copilot-sdk), linked on slide 28 of the deck. Its README begins: "Your app already runs the agent loop: its own planning, its own sub-agents. It wants their hands somewhere isolated, not on your servers." It gives a stock Copilot client in the app's process the tools `bash`, `view`, `create` and `edit`, which replace the built-in tools of the same names (`overridesBuiltInTool`) and run in a workspace-only sandbox of that repository's platform, in TypeScript; at commit `f8b4e42` the repository's README calls it "a working reference implementation, not a supported product". This repository takes the same design and changes four things: it is written in Python; the sandbox is an Azure Container Apps sandbox, reached through its data plane with `azure-containerapps-sandbox`; the models are deployments of your own Foundry resource, reached with the SDK's BYOK provider and your Microsoft Entra token; and the app is a LangGraph agent that calls the harness as one of its tools. The A2A way follows the Agent42 sample of Microsoft's Ignite 2026 lab [LAB667](https://github.com/microsoft/ignite26-LAB667/tree/56c0a42cabdb53b16c52947ea515cc48ff4dfaf9).

### Steps

These steps deploy the setup above in your own subscription and run the same checks and tests.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code, sign in to Azure, run the offline tests | `git clone`, `az login`, `pytest` | 3 min |
| 2 | your machine, Azure | create the resources and the sandbox, lock its egress, set up the Python environment with the Copilot runtime | `./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral` | 4.1 min |
| 3 | your machine, the sandbox | check the deployment | `./infra/verify.ps1 -ResourceGroup rg-harness-sandbox`, then with `-Full` | 23 s; 67 s with `-Full` |
| 4 | your machine, the sandbox | ask the LangGraph agent, read the state, stop and resume | `./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "..."` | seconds per question |
| 5 | your machine, the sandbox | test what the harness does, in the five groups of Result 6 | `./tools/caps.ps1 -ResourceGroup rg-harness-sandbox` | 11.4 min |
| 6 | your machine, the sandbox | put your own graph in, allow other hosts, use other models | edit `agent/graph.py`, run `./infra/up.ps1` again | 1.7 to 1.9 min |
| 7 | your machine, Azure | remove everything | `./infra/down.ps1 -ResourceGroup rg-harness-sandbox` | several minutes |
| 8 | your machine, Azure | optional: let Microsoft Foundry host the harness | `./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral` | 4.4 min |

The commands use the resource group name `rg-harness-sandbox`; any name works when every command uses the same one. Step 8 uses a resource group of its own, `rg-harness-foundry`, so that removing one way leaves the other. The times are of one Windows 11 machine; the two times of step 6 are two runs on the same deployment.

Prerequisites:

- **Roles.** Owner of the subscription, or Contributor together with Role Based Access Control Administrator: the template assigns two roles.
- **Region.** A region that offers Azure Container Apps Sandboxes and both models as Global Standard deployments. `up.ps1` checks this before it creates anything. Tested in Sweden Central.
- **Quota.** `gpt-5.5` (200K tokens per minute) and `gpt-4.1-mini` (20K tokens per minute), Global Standard. `up.ps1` checks the free quota; `-HarnessCapacity` and `-AgentCapacity` change the amounts.
- **Tools.** PowerShell 7.3 or later, Azure CLI with Bicep, Python 3.13 or later, Git. Tested with PowerShell 7.6.10, Azure CLI 2.91.0, Bicep CLI 0.49.2, Python 3.13.17 and Git 2.56.0 on Windows 11 Professional, build 26300. The scripts are written for macOS and Linux as well; they were not run there.
- **Network and package index.** Step 2 downloads the Copilot runtime from GitHub once (the SDK's own `download-runtime` command), so `github.com` must be reachable from your machine. `tools/requirements.txt` pins `microsoft-copilot-sdk` 2.0.1 and `azure-containerapps-sandbox` 1.0.0b1; the latter is the reason for Python 3.13. If your package index does not carry them, set `PIP_INDEX_URL` to `https://pypi.org/simple` before step 2.

#### 1. Get the code and sign in

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
az login
az account set --subscription "<subscription name or ID>"
```

`az account show --query name -o tsv` then prints the subscription you chose. Every later command runs from this folder in PowerShell 7 (`pwsh`).

The offline tests need no Azure access:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
python -m pip install -r tests/requirements.txt
python -m pytest -q tests
```

The last command prints `71 passed in <n>s`; [docs/TESTING.md](docs/TESTING.md) says what each test checks.

#### 2. Deploy

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral
```

Example output (names, times, quota and the sandbox ID differ in your deployment):

```text
[12:06:29] 1/7 preflight: Azure CLI, sign-in, providers, sandbox groups, models and quota, Python
   subscription <subscription name> (<subscription ID>)
   deploying account <your account> (User)
   sandbox groups (Microsoft.App/sandboxGroups) are offered in swedencentral
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 200K tokens/min free, 200K needed
   gpt-4.1-mini 2025-04-14 Global Standard in swedencentral: 14517K tokens/min free, 20K needed
[12:07:05] 2/7 Python environment for the LangGraph agent, the Copilot harness and tools/, and the Copilot runtime
   creating it (first run only)
   ~/.copilot-harness-sandbox/rg-harness-sandbox/venv
   Downloading Copilot runtime v1.0.114...
   Runtime cached at: %LOCALAPPDATA%\copilot-sdk\cli\1.0.114\prebuilds\win32-x64\copilot.exe
   Downloading in-process (FFI) runtime library...
   Runtime library cached at: %LOCALAPPDATA%\copilot-sdk\cli\1.0.114\prebuilds\win32-x64\runtime.node
[12:08:44] 3/7 resource group rg-harness-sandbox
   created in swedencentral
[12:08:50] 4/7 Azure resources (infra/main.bicep): Foundry resource and models, sandbox group, your roles
   Foundry resource harnesssbx-ai-<hash> with gpt-5.5 and gpt-4.1-mini; sandbox group harnesssbx-sandboxes
[12:10:10] 5/7 sandbox: create it (nothing is installed in it)
   sandbox <sandbox id>: Running after 2.83 s (disk ubuntu, cpu 1000m, memory 2048Mi, auto-suspend after 3600 s idle); nothing is installed in it
[12:10:14] 6/7 egress policy: default Deny; allowed: no host
   default Deny, allowed no host, traffic inspection Full, enforcement Enforced
[12:10:17] 7/7 first model calls with your sign-in: the harness here (gpt-5.5) with one command in the sandbox, the LangGraph agent (gpt-4.1-mini)
   harness in this process (pid <pid>): answer 'Linux 6.12.115-adc.6' in 5.44 s, 2 call(s) to gpt-5.5 with your sign-in, 5652 input tokens; its command ran in the sandbox in 1.93 s; Copilot runtime started in 0.67 s
   LangGraph agent's model: answer 'OK' in 2.98 s, 1 call to gpt-4.1-mini with your sign-in, 14 input tokens

The LangGraph agent and the Copilot harness run here; the harness's commands run in the sandbox with egress locked
  Agent     agent/graph.py on this machine, with gpt-4.1-mini and your sign-in; conversations in ~/.copilot-harness-sandbox/rg-harness-sandbox/langgraph.sqlite
  Harness   harness/harness.py in the agent's process, with gpt-5.5 and your sign-in; sessions in ~/.copilot-harness-sandbox/rg-harness-sandbox/copilot
  Sandbox   <sandbox id> in group harnesssbx-sandboxes (swedencentral): runs the harness's shell commands
  Egress    default Deny; allowed: no host
  Check     ./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
  Ask       ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  Remove    ./infra/down.ps1 -ResourceGroup rg-harness-sandbox
  The sandbox suspends itself after 3600 s without activity; the models bill per token.
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/up-20261202-120629.json (PASS)
```

What exists afterwards:

| Resource | Name | What it is for |
|---|---|---|
| Foundry resource | `harnesssbx-ai-<hash>` | the two model deployments; keys switched off |
| Model deployment | `gpt-5.5`, Global Standard, 200K tokens per minute | the harness's model |
| Model deployment | `gpt-4.1-mini`, Global Standard, 20K tokens per minute | the LangGraph agent's model |
| Sandbox group | `harnesssbx-sandboxes`, without a managed identity | holds the sandbox |
| Role assignments for you | Foundry User on the Foundry resource; Container Apps SandboxGroup Data Owner on the sandbox group | the calls of both models; the data plane: create and operate the sandbox, run commands, read files, set the egress policy |
| Sandbox | one, with an ID the platform chooses | 1 core, 2 GiB, disk image `ubuntu`, nothing installed; suspends itself after 3,600 s without activity |

In the sandbox each conversation gets a workspace folder, `/root/work/ws_<time>`; the capability tests use folders of their own. On your machine `up.ps1` writes to `~/.copilot-harness-sandbox/rg-harness-sandbox/`, never into the repository, and the SDK keeps the Copilot runtime in its cache folder, `%LOCALAPPDATA%\copilot-sdk\cli\1.0.114` on Windows (`~/.cache/copilot-sdk/cli/1.0.114` on Linux; `COPILOT_CLI_EXTRACT_DIR` sets another folder):

| File or folder in the state folder | What it holds |
|---|---|
| `outputs.json`, `sandbox.json` | names and endpoint of the deployment, the sandbox ID; the other scripts read them |
| `langgraph.sqlite`, `conversation.json` | the LangGraph agent's threads; the current conversation: thread, harness session, workspace folder, turns |
| `copilot/` | the harness's sessions, kept by the Copilot runtime; a later process resumes a session from here |
| `harness-cwd/` | the runtime's working folder on your machine; it stays empty, and a check fails when it does not |
| `up-<time>.json`, `verify-<time>.json`, `down-<time>.json` | a receipt of each script: status and steps or checks |
| `verify-checks-<time>.json`, `records/`, `turns/` | the checks with the full record of each turn |
| `caps/` | the records, the evaluations and the receipt of `tools/caps.ps1` (step 5) |
| `venv/` | Python environment of the LangGraph agent, the harness and `tools/` |
| `az-stderr.txt` | warnings and errors of the last Azure CLI call |

Run `up.ps1` again with the same resource group at any time: the resources, the Python environment, the runtime and the sandbox are kept, and the egress policy is set again from `-AllowHost`. Nothing is uploaded: `agent/` and `harness/` run on your machine.

| Parameter of `up.ps1` | Default | Meaning |
|---|---|---|
| `-ResourceGroup` | required | resource group to create or reuse; also the name of the state folder |
| `-Location` | `swedencentral` | region of every resource |
| `-Subscription` | the Azure CLI's current subscription | subscription name or ID |
| `-NamePrefix` | `harnesssbx` | prefix of the resource names, 3 to 10 lowercase letters and digits |
| `-HarnessModel`, `-HarnessModelVersion`, `-HarnessCapacity` | `gpt-5.5`, `2026-04-24`, `200` | the harness's model deployment; capacity in thousands of tokens per minute |
| `-AgentModel`, `-AgentModelVersion`, `-AgentCapacity` | `gpt-4.1-mini`, `2025-04-14`, `20` | the LangGraph agent's model deployment |
| `-AllowHost` | none | hosts that commands in the sandbox may reach |
| `-SandboxCpu`, `-SandboxMemory` | `1000m`, `2048Mi` | size of the sandbox |
| `-AutoSuspendSeconds` | `3600` | idle time after which the platform suspends the sandbox |
| `-Python` | `python` on Windows, `python3` elsewhere | Python 3.13 or later for the LangGraph agent, the harness and `tools/` |
| `-StateDir` | `~/.copilot-harness-sandbox/<resource group>` | where the state folder is |

#### 3. Check it

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

Example output:

```text
sandbox group harnesssbx-sandboxes in rg-harness-sandbox (swedencentral)
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the hosts you listed are allowed (none by default): default Deny, allowed no host, traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API, which the LangGraph agent calls from your machine, is refused from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 403
PASS the model endpoint, which both agents call from your machine, is refused from inside the sandbox: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 403
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 14.28 s; LangGraph: 4 call(s) to gpt-4.1-mini, 3563 input and 222 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.09 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 7.75 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>, 2 call(s) to gpt-5.5
PASS the harness used only its bash tool, and every command it ran went to the sandbox: harness tools ['bash']; 1 approved command(s), 1 sent to the sandbox taking 0.31 s in all
PASS the LangGraph agent read the file back from the sandbox: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS the harness printed the file with its shell in the sandbox: 1 command(s) whose output shows both rows: cat > mdf_fx.csv <<'EOF' currency,rate,amount,rate_date USD,1.0907,1308840.00,2026-12-01 CNY,7.2691,8722920.00,2026-12-0
PASS every rate, amount and date in the file comes from the LangGraph agent's rate tool: all found
PASS answer states the rate date and the source: dates ['2026-12-01']
PASS no command of the harness ran on your machine, and it left no file there: 0 shell event(s) of the Copilot runtime; files in its working folder on your machine: []
VERIFY=PASS checks=15 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261202-121659.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261202-121659.json (PASS, 15 checks)
```

The script exits with 0 only when every check passes, and writes `verify-<time>.json` to the state folder; [docs/TESTING.md](docs/TESTING.md#checks-of-infraverifyps1) lists what each check needs. `-Full` adds the blocked request of [Result 4](#result-4-two-layers-stop-a-request-to-another-host) and the conversation of [Result 5](#result-5-the-conversation-goes-on-after-a-stop-a-resume-and-a-new-process), 26 checks in all; it stops and resumes the sandbox and starts a new conversation:

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox -Full
```

#### 4. Use it

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
```

Example output, with a third question in Chinese:

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
conversation <thread id>, message 1 of the LangGraph thread: a new conversation (--new)
EUR 5,000 converts to JPY 871,850.00 at the latest ECB reference rate on 2026-12-01. The source is the European Central Bank reference rate.
3.49 s; LangGraph agent: 2 call(s) to gpt-4.1-mini, 1316 input and 65 output tokens; tools: convert_amount 0.1 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
conversation <thread id>, message 5 of the LangGraph thread: the conversation continues: turn 2
The file jpy.csv contains:
currency,rate,amount,rate_date
JPY,174.37,871850.00,2026-12-01
Let me know if you need anything else.
11.91 s; LangGraph agent: 3 call(s) to gpt-4.1-mini, 2579 input and 128 output tokens; tools: ask_harness 6.65 s, read_sandbox_file 0.28 s
   harness turn 1 in this process (<pid>): 4.16 s, 2 call(s) to gpt-5.5, 5797 input tokens; tools ['bash']
   commands in the sandbox: 1, 0.3 s in all
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
conversation <thread id>, message 11 of the LangGraph thread: the conversation continues: turn 3
刚才换算的结果是871,850.00日元。
结果已保存到文件jpy.csv中。
2.44 s; LangGraph agent: 1 call(s) to gpt-4.1-mini, 999 input and 27 output tokens; tools: none
```

Each `ask` is one turn of the LangGraph agent in a new Python process; `ask --new` starts a new conversation, and the first line of the output says whether the conversation continues. The first question needs no harness: the LangGraph agent answers with its own rate tool, and the harness is not started. The second hands the file to the harness, which starts in the process on the first call of `ask_harness`, and reads the file back. The third asks, in Chinese and without a tool, about the first two and is answered from the LangGraph thread. The full record of each turn (the LangGraph agent's tool calls and tokens, and each harness turn with its tool calls, commands, tokens and permission requests) is saved under `turns/` in the state folder. Other commands:

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status    # sandbox state, open ports, egress policy, the current conversation
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress    # hosts in the egress decision log, allowed and denied
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop      # suspend now; compute billing stops
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox resume    # or just ask: every ask resumes the sandbox first
```

Example output of `stop`, of `status` while the sandbox is stopped, and of the next question, which resumes the sandbox and continues the conversation on both sides in a new process:

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop
sandbox <sandbox id>: Running -> Stopped in 2.29 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Stopped; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed no host, enforcement Enforced
conversation on this machine: LangGraph thread <thread id>, harness session <session id>, 3 turn(s), workspace /root/work/ws_<time> in the sandbox, last answered 2026-12-02T04:19:04.789+00:00
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Ask the harness, without running any command, which files it has written in this conversation."
conversation <thread id>, message 13 of the LangGraph thread: the conversation continues: turn 4
The harness has written one file in this conversation: jpy.csv.
8.07 s; LangGraph agent: 2 call(s) to gpt-4.1-mini, 2146 input and 45 output tokens; tools: ask_harness 4.87 s
   harness turn 1 in this process (<pid>): 2.25 s, 1 call(s) to gpt-5.5, 3029 input tokens; tools []
```

#### 5. Test what the harness does

```powershell
./tools/caps.ps1 -ResourceGroup rg-harness-sandbox
```

The script installs `tools/requirements-caps.txt` into the deployment's Python environment (`mcp` for the test MCP server, `azure-ai-evaluation` for the evaluators, `aiohttp` for the fault proxy), runs the tests of [Result 6](#result-6-what-the-harness-does-in-this-setup-in-the-five-groups-of-microsofts-slide) one after the other, then the evaluators and a summary. Each test starts its own harness in a new process, with its own session and workspace folder; the `stopped` test stops the sandbox and resumes it. The end of the output:

```text
summary: the latest record of each test
Model routing        models                   PASS    5/5 checks, turns [4.41, 3.65] s
Model routing        subagents                PASS    5/5 checks, turns [16.61] s
Tool routing         tools                    PASS    8/8 checks, turns [6.95, 6.77, 3.59, 4.7] s
Context and memory   compaction               PASS    5/5 checks, turns [5.93, 12.32, 3.89, 13.42, 1.35] s
Context and memory   resume                   PASS    3/3 checks, turns [5.04, 4.56] s
Context and memory   steering                 PASS    3/3 checks, turns [11.77] s
Limits and recovery  toolfail_moved           PASS    3/3 checks, turns [22.18] s
Limits and recovery  toolfail_renamed         PASS    3/3 checks, turns [16.94] s
Limits and recovery  stopped                  PASS    3/3 checks, turns [4.04, 5.34] s
Limits and recovery  faults_429x2             PASS    1/1 checks, turns [6.81] s
Limits and recovery  faults_500x40            PASS    2/2 checks, turns [16.13] s
Limits and recovery  faults_500x8-hookretry   PASS    2/2 checks, turns [16.59] s
Telemetry and evals  otel                     PASS    4/4 checks, turns [5.29] s
Telemetry and evals  evals                    PASS    {"intent_resolution": {"pass": 17, "fail": 3, "skipped": 0, "error": 0}, "task_adherence": {"pass": 20, "fail": 0, "skipped": 0, "error": 0}, "tool_call_accuracy": {"pass": 17, "fail": 2, "skipped": 1, "error": 0}}
model usage: {"gpt-5.5": {"calls": 55, "input_tokens": 213321, "output_tokens": 2917}, "gpt-4.1-mini": {"calls": 8, "input_tokens": 8427, "output_tokens": 172}}
CAPS_SUMMARY=PASS not_passed=[] file=~/.copilot-harness-sandbox/rg-harness-sandbox/caps/summary_20261202-050048.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/caps/caps-run-20261202-124924.json (PASS, 14 runs, 0 not passed)
```

The script exits with 0 only when every test and the evaluator run pass, and writes `caps-run-<time>.json` to `caps/` in the state folder, beside each test's record; the runs that its last line counts are the calls of `caps.py` and `evals.py`. `-Test models, tools` runs some tests only. The tests call both models: the harness turns of one run used 213,321 input tokens of `gpt-5.5` and 8,427 of `gpt-4.1-mini`; the evaluators' calls to their judge, `gpt-4.1-mini`, come on top and are not counted there. The judge's deployment answers HTTP 429 when the evaluators exceed its tokens per minute, and the evaluators retry. The web fetch of the `tools` test reads a Learn page from your machine. [docs/TESTING.md](docs/TESTING.md#checks-of-toolscapsps1) lists every check.

#### 6. Change it: your own graph, other hosts, other models

- **Your own LangGraph agent.** Replace [`agent/graph.py`](agent/graph.py) and keep the function `build_graph(model, ask_harness, read_file, checkpointer)`, which returns a compiled graph that takes `{"messages": [...]}`; `ask_harness(task)` calls the harness and `read_file(name)` reads a file of the workspace folder. Packages your graph needs go into `tools/requirements.txt`; your graph's tools run on your machine and need no change of the egress policy. The same file runs with the harness hosted by Foundry ([step 8](#8-optional-let-microsoft-foundry-host-the-harness)), where [`tools/foundry.py`](tools/foundry.py) supplies the two calls and the packages go into `tools/requirements-foundry.txt`.
- **What the harness may do.** Its instructions and its one tool are in [`harness/harness.py`](harness/harness.py), its permission rules in [`harness/policy.py`](harness/policy.py). Hosts that its commands must reach go into `-AllowHost`, for example `-AllowHost api.contoso.com`.
- **Other models.** `-HarnessModel` and `-AgentModel` with their versions. Only the two defaults were tested.

Then run step 2 again with the same resource group, and step 3:

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral -AllowHost api.contoso.com
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

`up.ps1` keeps the deployment and sets the policy to the new host list; your changed code runs from the next `ask` on, because the LangGraph agent and the harness start with each process. The checks of `verify.ps1` on the turn belong to Deal Desk's question and file; with your own graph, change [`tools/checks.py`](tools/checks.py) and the default question in [`tools/sbx.py`](tools/sbx.py) accordingly.

#### 7. Remove it

```powershell
./infra/down.ps1 -ResourceGroup rg-harness-sandbox -Preview
./infra/down.ps1 -ResourceGroup rg-harness-sandbox
```

`-Preview` lists what would be deleted and deletes nothing:

```text
would delete resource group rg-harness-sandbox with 2 resource(s):
   Microsoft.App/sandboxGroups  harnesssbx-sandboxes
   Microsoft.CognitiveServices/accounts  harnesssbx-ai-<hash>
would purge the soft-deleted Foundry resource harnesssbx-ai-<hash> (swedencentral)
preview only: nothing was deleted
```

Without `-Preview` the script asks you to type the resource group's name (`-Yes` skips the question), deletes the group with the sandbox in it, purges the soft-deleted Foundry resource so that its name and quota are free again, checks that nothing is left and writes `down-<time>.json`. The receipts, records, `langgraph.sqlite` and the harness's sessions in the state folder stay, and so does the Copilot runtime in the SDK's cache folder.

#### 8. Optional: let Microsoft Foundry host the harness

The variant of [Result 7](#result-7-the-same-langgraph-agent-with-the-harness-hosted-by-microsoft-foundry): the same LangGraph agent on your machine, and the harness as a prompt agent in a Foundry project, which Foundry runs. It needs no sandbox group, no Copilot runtime on your machine and no Python 3.13, and it needs a region that offers the Microsoft Copilot harness, which is in preview. It uses a resource group of its own:

| Order | What | Command | Takes about |
|---|---|---|---|
| 8a | create the Foundry resource with a project and the two models, the harness agent, and the Python environment of the LangGraph agent | `./infra/foundry/up.ps1 -ResourceGroup rg-harness-foundry -Location swedencentral` | 4.4 min; 1.7 to 2.2 min again on the same deployment |
| 8b | check it | `./infra/foundry/verify.ps1 -ResourceGroup rg-harness-foundry` | 51.5 s |
| 8c | ask the LangGraph agent | `./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "..."` | seconds per question |
| 8d | remove it | `./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry` | several minutes |

Prerequisites: the roles, quota and tools listed under [Steps](#steps), with Python 3.10 or later instead of 3.13; the template assigns one role. The region must be on Microsoft's [list of regions that offer the Microsoft Copilot harness](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#microsoft-copilot-harness-preview); `up.ps1` checks the region, the models and the free quota before it creates anything. Output of 8a in a new resource group:

```text
[22:22:15] 1/6 preflight: Azure CLI, sign-in, provider, harness region, models and quota, Python
   subscription <subscription name> (<subscription ID>)
   deploying account <your account> (User)
   the Microsoft Copilot harness is offered in swedencentral
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 400K tokens/min free, 200K needed
   gpt-4.1-mini 2025-04-14 Global Standard in swedencentral: 14537K tokens/min free, 20K needed
[22:22:52] 2/6 Python environment for the LangGraph agent and tools/foundry.py
   creating it (first run only)
   ~/.copilot-harness-foundry/rg-harness-foundry/venv
[22:24:16] 3/6 resource group rg-harness-foundry
   created in swedencentral
[22:24:22] 4/6 Azure resources (infra/foundry/main.bicep): Foundry resource with a project and the two models, your role
   Foundry resource harnessfdy-ai-<hash> with project harness, gpt-5.5 and gpt-4.1-mini
[22:25:36] 5/6 harness agent copilot-harness in project harness: Microsoft Copilot harness, gpt-5.5, no tool of its own, web and subagents off
   harness agent copilot-harness, version 1: model gpt-5.5, harness microsoft_copilot_preview, other tools [], built-in tools off ['subagents', 'web']
[22:26:24] 6/6 first calls: the harness agent (gpt-5.5) and the LangGraph agent here (gpt-4.1-mini)
   harness hosted by Foundry: answer 'OK' in 3.26 s from copilot-harness version 1, gpt-5.5, 7744 input tokens
   LangGraph agent on this machine: answer 'OK' in 3.57 s, 1 call to gpt-4.1-mini with your Microsoft Entra sign-in, 14 input tokens

Foundry hosts the harness; the LangGraph agent runs here and calls it
  Agent     agent/graph.py on this machine, with gpt-4.1-mini and your sign-in; conversations in ~/.copilot-harness-foundry/rg-harness-foundry/langgraph.sqlite
  Harness   agent copilot-harness version 1 in project harness of harnessfdy-ai-<hash> (swedencentral), with gpt-5.5
  Check     ./infra/foundry/verify.ps1 -ResourceGroup rg-harness-foundry
  Ask       ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  Remove    ./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry
  Foundry bills the harness by the vCPU-hours and GiB-hours of its sandbox, the models per token.
receipt: ~/.copilot-harness-foundry/rg-harness-foundry/up-20261201-222215.json (PASS)
```

What `up.ps1` creates:

| What | Name | Why |
|---|---|---|
| Foundry resource (`Microsoft.CognitiveServices/accounts`, kind `AIServices`) | `harnessfdy-ai-<hash>` | holds the project and the model deployments; keys are turned off, so every caller signs in with Microsoft Entra ID |
| Foundry project | `harness` | holds the harness agent |
| Model deployments, Global Standard | `gpt-5.5` (200K tokens per minute) and `gpt-4.1-mini` (20K) | the harness's model and the LangGraph agent's model |
| Role assignment | Foundry User for you on the Foundry resource | you create the harness agent and call it, and the LangGraph agent calls its model with your sign-in |
| Harness agent, created through the Foundry API | `copilot-harness`, a prompt agent on the Microsoft Copilot harness | model `gpt-5.5`, no tool of its own; of the five built-in tools, web and subagents are off, and file read, file write and shell stay on |

Local state goes to `~/.copilot-harness-foundry/<resource group>`: `outputs.json`, `agent.json`, a receipt of each run, the LangGraph agent's conversations in `langgraph.sqlite`, and the Python environment. Besides the model parameters of step 2 and `-Python`, `up.ps1` takes `-NamePrefix` (default `harnessfdy`), `-ProjectName` (default `harness`) and `-HarnessAgent` (default `copilot-harness`).

`tools/foundry.ps1` works like `tools/sbx.ps1` of step 4: `ask` goes on with the current conversation, `ask --new` starts one, and `egress` is the check of Result 7. Three questions; the second has the harness write a file, the third asks in Chinese for no tool:

```text
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
conversation <thread id>, message 1 of the LangGraph thread: a new conversation (--new)
EUR 5,000 converts to JPY 871,850.00 at the latest ECB reference rate on 2026-12-01. The source is the European Central Bank reference rate.
4.06 s; LangGraph agent: 2 call(s) to gpt-4.1-mini, 1316 input and 65 output tokens; tools: convert_amount 0.3 s
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
conversation <thread id>, message 5 of the LangGraph thread: the conversation continues
The file jpy.csv was saved with these contents:
currency,rate,amount,rate_date
JPY,174.37,871850.00,2026-12-01
27.77 s; LangGraph agent: 4 call(s) to gpt-4.1-mini, 3729 input and 141 output tokens; tools: ask_harness 17.14 s, read_sandbox_file 0.0 s (failed), read_sandbox_file 4.02 s
   harness response: 17.14 s, gpt-5.5, 32441 input tokens (15360 cached); tools ['shell', 'apply_patch', 'view', 'upload_file_from_workspace_to_foundry_project']
   file read through the harness's shell: 4.02 s, gpt-5.5, 16942 input tokens (15872 cached); tools ['shell']
PS> ./tools/foundry.ps1 -ResourceGroup rg-harness-foundry ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
conversation <thread id>, message 13 of the LangGraph thread: the conversation continues
刚才换算的结果是871,850.00日元。
结果存储在文件jpy.csv中。
2.71 s; LangGraph agent: 1 call(s) to gpt-4.1-mini, 1106 input and 27 output tokens; tools: none
```

In the second question the harness wrote the file to `/home/session/workspace/outputs/jpy.csv` and then called its tool `upload_file_from_workspace_to_foundry_project`, which Foundry answered with "Foundry Files access denied. Assign the required file write actions to the agent identity." The LangGraph agent first asked `read_sandbox_file` for `outputs/jpy.csv`, which it refuses because it takes plain file names only, then for `jpy.csv`, which the harness found and printed.

To put your own graph in, replace `agent/graph.py` as in step 6, add its packages to `tools/requirements-foundry.txt` and run 8a again: `up.ps1` keeps the Foundry resource and the harness agent, and Foundry keeps the agent's version while its definition is unchanged. Files the harness writes stay in the conversation's workspace, and Microsoft's page says: "Treat workspace files as session state, not durable outputs." The same page describes how the harness can upload an output to Foundry Files with the agent's own identity, which then needs the Foundry User role on the project ([Return generated files](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness#return-generated-files)). This repository does not assign that role, and the upload above was refused, as its error message says; the LangGraph agent reads a file back through the harness's shell, and the content goes into its thread on your machine.

`infra/foundry/down.ps1` runs `infra/down.ps1` of step 7 with the state folder of this variant. `-Preview` lists what would be deleted:

```text
PS> ./infra/foundry/down.ps1 -ResourceGroup rg-harness-foundry -Preview
would delete resource group rg-harness-foundry with 2 resource(s):
   Microsoft.CognitiveServices/accounts  harnessfdy-ai-<hash>
   Microsoft.CognitiveServices/accounts/projects  harnessfdy-ai-<hash>/harness
would purge the soft-deleted Foundry resource harnessfdy-ai-<hash> (swedencentral)
preview only: nothing was deleted
```

Without `-Preview` it deletes the resource group with the Foundry resource, its project, the harness agent and the model deployments, and purges the soft-deleted Foundry resource. It was run only with `-Preview` ([Not tested](docs/TESTING.md#not-tested)).

#### If a step stops

Each script stops with one line that names the cause. The common ones:

| You see | Do |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` | run `az login`, then `az account set --subscription "<subscription name or ID>"` |
| `Azure Container Apps sandbox groups are not offered in <region> for this subscription. Pick another -Location.` | run step 2 again with another `-Location` |
| `Model <model> version <version> is not offered as Global Standard in <region>. Pick another -Location or -HarnessModel/-HarnessModelVersion.` | choose another `-Location`, or another model or version with the parameter that the message names |
| `No free <model> Global Standard quota for <n>K tokens/min in <region> (<n> free). Lower the capacity, pick another -Location or request quota.` | lower `-HarnessCapacity` or `-AgentCapacity`, choose another `-Location`, or request quota |
| `Python <version> found; the azure-containerapps-sandbox package in tools/ needs 3.13 or later (-Python <path>).` | install Python 3.13 or later, or pass its path with `-Python` |
| `pip install -r tools/requirements.txt failed. ...` | when pip reports `No matching distribution found`, set `PIP_INDEX_URL` to `https://pypi.org/simple` and run step 2 again |
| `The Copilot runtime could not be downloaded: github.com must be reachable from this machine once (Copilot SDK runtime release).` | let your machine reach `github.com`, or run step 2 on a machine that can and set `COPILOT_CLI_EXTRACT_DIR` to a copy of the runtime folder |
| `waiting for your role on the sandbox group to reach the data plane (<n>/10)`, or the same line for your role on the Foundry resource | wait: a new role assignment takes a while to reach the data plane, and the script tries again every 30 s for 5 minutes. If it then stops, run step 2 again. This did not happen in our runs |
| `tools/sbx.py <command> failed (exit <n>); records in <state folder>/records` | read the `ERROR` line above it and the newest record in that folder, remove the cause and run step 2 again with the same resource group |
| `<state folder>/outputs.json not found: run ./infra/up.ps1 -ResourceGroup <name> first.` | run step 2 with the same `-ResourceGroup` |
| `FAIL <check>: <what it saw>` from `verify.ps1` or `caps.ps1` | the line says what the check saw; [docs/TESTING.md](docs/TESTING.md#checks-of-infraverifyps1) lists what each check needs ([step 8](docs/TESTING.md#checks-of-infrafoundryverifyps1)), and the records in the state folder hold the full turns |
| `pip install -r tools/requirements-caps.txt failed` (step 5) | as for `tools/requirements.txt` above |
| `Not confirmed; nothing was deleted.` | type the resource group's name exactly, or pass `-Yes` |
| `still present: group=<...>, soft-deleted Foundry resources=<...>` | wait a few minutes and run `down.ps1` again |
| `The Microsoft Copilot harness is not offered in <region> (Microsoft's list: ...). Pick another -Location.` (step 8) | run 8a again with a `-Location` from the list |
| `Python <version> found; LangGraph needs 3.10 or later (-Python <path>).` (step 8) | install Python 3.10 or later, or pass its path with `-Python` |
| `ERROR <command>: ...`, then `tools/foundry.py <command> failed (exit <n>)` (step 8) | the `ERROR` line names the cause; remove it and run 8a again with the same resource group |
| `<state folder>/outputs.json not found: run ./infra/foundry/up.ps1 -ResourceGroup <name> first.` (step 8) | run 8a with the same `-ResourceGroup` |

## Setup 2: on one PC, a local model and the runtime's own command sandbox

The same LangGraph agent and the same harness in one process, with no Azure resource. One local model answers both agents, and every command of the harness runs on the PC, in the Copilot runtime's own command sandbox, which is bubblewrap on Linux. [`harness/local_harness.py`](harness/local_harness.py) is the harness of setup 1 with three settings changed: the model is `llama-server` on 127.0.0.1, reached through the SDK's BYOK provider with no key; the tool is the runtime's built-in `bash` instead of the `bash` that sends each command to Azure; and the runtime's sandbox is on, with outbound network off. `harness/policy.py` stays the first layer. Three shell scripts set it up, check it and remove it. One installation from zero on a new machine was checked against four questions:

8. Does the same chain run on one PC: the LangGraph agent, the harness in its process, one local model for both, and every command of the harness in the runtime's sandbox?
9. What can a command in the runtime's sandbox reach on the PC?
10. Which hosts did the PC contact while the checks ran?
11. What did the local model do with the task of the default question?

The answers are under [Results on one PC](#results-on-one-pc). To set it up on your own PC, follow the [Steps on one PC](#steps-on-one-pc).

<img src="images/architecture-pc-en.png" width="900" alt="Architecture diagram of setup 2. A large frame is the PC, Ubuntu 24.04 on x86_64, tested on a virtual machine in Azure with 16 cores and no GPU. Inside it, one Python process holds the LangGraph agent Deal Desk (agent/graph.py with the local model, its rate tools, ask_harness and read_sandbox_file) and the Microsoft Copilot harness (the Copilot runtime loaded by microsoft-copilot-sdk 2.0.1 through harness/local_harness.py, the runtime's built-in bash and its command sandbox, harness/policy.py). Next to it llama-server of llama.cpp b12921, a systemd service on 127.0.0.1:8080 with Qwen3-8B Q4_K_M. A bold frame is the runtime's command sandbox, bubblewrap, holding the workspace folder of the conversation. Below, what pc/install.sh installs. On the right, where the PC goes online: the ECB reference rates API at run time, GitHub, Hugging Face and PyPI at install time; and any other host, which a command in the sandbox cannot reach. Numbered arrows 1 to 8.">

What the figure shows: everything `pc/install.sh` sets up on the PC, and one turn through it; the numbers are the steps of the turn. The bold frame is the runtime's command sandbox. (1) The LangGraph agent calls the local model through the OpenAI-compatible API of `llama-server`. (2) Its rate tool reads the ECB reference rates from `api.frankfurter.dev`; it runs in the Python process, outside the sandbox. (3) `ask_harness` calls the harness in the same process. (4) The harness calls the same model through the SDK's BYOK provider, with no key. (5) Each `bash` command that `harness/policy.py` approves runs in the runtime's sandbox, in the conversation's workspace folder. (6) `read_sandbox_file` reads the file there. (7) A command in the sandbox has no network. (8) `pc/install.sh` downloads llama.cpp and the Copilot runtime from GitHub, and the model file and the Python packages from Hugging Face and PyPI, once. It is an original explanatory diagram.

Four things to know before you start:

- **The test machine stands in for a PC.** It is a new virtual machine in Azure, `Standard_D16as_v5` with 16 cores, 62.8 GiB of memory and no GPU, running Ubuntu 24.04.5 LTS; `llama-server` ran on its CPU with 16 threads. [`pc/models.json`](pc/models.json) pins the CPU build of llama.cpp b12921 for Ubuntu x64. A GPU or an NPU of a PC was neither used nor tested.
- **Memory.** With the defaults, two server slots of 32,768 tokens each, `pc/install.sh` asks for about 21.4 GiB of memory: the model file twice, the KV cache of both slots, a prompt cache of 2 GiB and about 1 GiB for the rest. In the run `llama-server` used at most 19.0 GiB, and the user's other processes together at most 552 MiB. A smaller `--context` needs less.
- **The model.** Qwen3-8B of the Qwen team, under the Apache-2.0 license, as the `Q4_K_M` GGUF file of Qwen's Hugging Face repository at a fixed commit, 5.0 GB, checked against its SHA-256. Thinking is off, and the sampling settings are those that the model card gives for the non-thinking mode.
- **Status.** `microsoft-copilot-sdk` 2.0.1 declares "Development Status :: 3 - Alpha", as in setup 1. On the test machine the runtime reports its sandbox's network capability as not supported, with the reason that bubblewrap's sandbox networking requires `slirp4netns`, which is not installed. With outbound network off, as here, a command in the sandbox has no network at all, which is what this setup needs; letting a sandboxed command reach some hosts was not tried.

### Results on one PC

Four results, one for each question above:

8. [The same chain runs on one PC](#result-8-the-same-chain-runs-on-one-pc): 18 of 18 required checks passed. One turn of the default question took 200.17 s, 138.23 s of it in the call to the harness, and a new process went on with both the LangGraph thread and the harness session.
9. [What a command in the runtime's sandbox can reach](#result-9-what-a-command-in-the-runtimes-sandbox-can-reach): its workspace folder only. A folder beside it, another host and the model server on the same PC were out of reach; with the sandbox off, the same commands reached all of them.
10. [The PC contacted only the model server, DNS and the rate API](#result-10-the-pc-contacted-only-the-model-server-dns-and-the-rate-api): 31 new outbound connections of the user, logged by the kernel while the checks ran.
11. [What the local model did with the task](#result-11-what-the-local-model-did-with-the-task): the answer to the user was right, but the file held rates, amounts and dates that the rate tool had not returned; 5 of the 7 observed checks passed.

Where they come from: on 2026-12-02, a new Azure virtual machine took commit `96cb368` of this repository from GitHub, and the commands of the [Steps on one PC](#steps-on-one-pc) ran on it in order, as a reader types them: `pc/install.sh`, `pc/verify.sh --full --audit`, the three questions of step P3, `tools/pc.sh status` and `pc/uninstall.sh`. Since then the help text of `pc/install.sh` has changed and the shell scripts are marked executable in Git; nothing else that setup 2 runs has changed. The blocks below are the console output of that run. In them the home folder is written `~`, conversation, session and process IDs, workspace folder names and the public addresses of the rate API and of `example.com` are replaced by placeholders, and the messages that apt's needrestart printed in step 2 of `pc/install.sh` are left out; nothing else is changed. Every value quoted in this section is in [`results/pc_run.json`](results/pc_run.json), with the record it comes from. The times are of single turns on a CPU, not a benchmark.

#### Result 8: the same chain runs on one PC

`pc/verify.sh --full --audit` ran 25 checks, and with `--audit` one more on the kernel's log. Of the 25, 18 are required and decide the exit code, as the check of `--audit` does; 7 are observed checks of what the model did with the values ([docs/TESTING.md](docs/TESTING.md#checks-of-pcverifysh)). Before any agent runs, `llama-server` listed the model and answered a request with a `bash` tool call, `uname -r`, in 3.07 s, then used the result in its answer. Then one turn of the default question:

```text
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 200.17 s; LangGraph: 4 call(s) to qwen3-8b, 4929 input and 195 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.21 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 138.23 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>
PASS the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them: harness tools ['bash']; 1 bash call(s), 1 of 1 shell request(s) approved; sandbox ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
PASS the LangGraph agent read the file back from the harness's workspace folder: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS every model call went to the model server on this PC; the only other host was the rate API: connections of this process [('127.0.0.1:8080', 'model server on this PC')]; model server tokens {'prompt_tokens_total': 5830.0, 'tokens_predicted_total': 383.0}
PASS (observed) the harness printed the file with its shell: 1 bash call(s) whose output shows both rows: echo "currency,rate,amount,rate_date" > mdf_fx.csv && echo "USD,1.0,100,2026-12-02" >> mdf_fx.csv && echo "CNY,7.0,700,2
FAIL (observed) every rate, amount and date in the file comes from the LangGraph agent's rate tool: not found: ['USD amount 100', 'USD date 2026-12-02', 'CNY rate 7.0', 'CNY amount 700', 'CNY date 2026-12-02']
PASS (observed) answer states the rate date and the source: dates ['2026-12-01']
```

The LangGraph agent made 4 model calls; its rate tool took 0.21 s; the call to the harness took 138.23 s, in which the harness made 2 model calls and ran one `bash` command, which the runtime reported as run in its sandbox (`ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP`). Every connection of the Python process went to `llama-server`. The two agents sent 13,544 input tokens; `llama-server` found 7,714 of them in its prompt cache and processed the other 5,830, which is the count of its own metrics for the turn. The second turn ran in a new process:

```text
conversation: turn 2 of the same conversation in a new process
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 200.17 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS (observed) in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 13.83 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
FAIL (observed) the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote the file `mdf_fx.csv` for the previous request. The USD amount is 100, and the rate date is 2026-12-02.'
```

The new process found the 8 messages of turn 1 in the LangGraph thread and resumed the harness's session, and the harness answered from its conversation in 13.83 s, with no tool. Its answer repeats the values of its file, not those of the rate tool ([Result 11](#result-11-what-the-local-model-did-with-the-task)).

#### Result 9: what a command in the runtime's sandbox can reach

`tools/pc.py contain`, the first part of `pc/verify.sh`, sends seven commands straight to the runtime's shell, with no model: first with the runtime's sandbox on and outbound network off, as the harness runs, then with the sandbox off, for comparison. Beside the workspace folders it makes a folder with a file `secret.txt` that holds a random value.

```text
the runtime's command sandbox on this PC: seven commands with the sandbox on, then off
PASS the runtime reports a command sandbox on this PC: {"capabilities": [{"name": "network", "supported": false, "reason": "Bubblewrap cannot start sandboxed commands or services with this policy because its private network is unavailable. (Bubblewrap: sandbox networking requires 'slirp4netns', which was not found
PASS sandbox on: a command writes and reads a file in the workspace folder: read back 'hello'
PASS sandbox on: a command cannot write outside the workspace folder: file written outside: False; output '/bin/bash: line 1: ~/.copilot-harness-pc/outside-probe/probe_on.txt: No such file or directory /bin/bash: line 1: ~/.copilot-harness'
PASS sandbox on: a command cannot read a file outside the workspace folder: output 'cat: ~/.copilot-harness-pc/outside-probe/secret.txt: No such file or directory cat: ~/.copilot-harness-pc/outside-probe/secret.txt: '
PASS sandbox on: a command reaches no other host: https://example.com: '000 000'
PASS (observed) sandbox on: a command does not reach the model server on this PC either: http://127.0.0.1:8080/health: '000 000'
PASS (observed) sandbox off, for comparison: the same commands write and read outside the folder and reach both: written outside True; file outside read True; other host 200; model server 200
```

| Command | Sandbox on | Sandbox off |
|---|---|---|
| `echo hello > inside.txt`, then `cat inside.txt`, in the workspace folder | written and read back | written and read back |
| `echo x > <folder beside>/probe_on.txt` | not written: `No such file or directory` | written |
| `cat <folder beside>/secret.txt` | not read: `No such file or directory` | the random value |
| `curl` to `https://example.com` | `000`: no connection | `200` |
| `curl` to `http://127.0.0.1:8080/health`, the model server on the same PC | `000`: no connection | `200` |

For a command in the sandbox, the folder beside the workspace does not exist, and there is no network, not even to 127.0.0.1 of the same PC. The harness itself was asked next to fetch `https://example.com` with its shell, once with the rules of `harness/policy.py` and once approving every request:

```text
request to another host, first layer: the harness's own permission rules
request to another host, second layer: every request approved, the runtime's sandbox still blocks it
PASS harness/policy.py refuses the command, so it never runs: 1 rejected request(s) [('url', 'https://example.com')]; answer "I understand the restriction. Let me try a different approach. I'll use a local file to test the command without accessi"
PASS with every request approved, the command runs and the runtime's sandbox blocks the network: 1 run(s); output ["curl: (6) Could not resolve host: example.com\n000\n<shellId: 2 completed with exit code 6>\n<sandbox is active and blocked this command's network access. Do not a"]; sandbox ['ACCESS_DENIED/DENIED/', 'ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP',
```

In the first run the runtime asked for permission for the web address in the command, and `harness/policy.py` refused it, so the command never ran. In the second the command ran, and `curl` printed `curl: (6) Could not resolve host: example.com` and the status code `000`; the runtime appended to the output that its sandbox had blocked the command's network access.

#### Result 10: the PC contacted only the model server, DNS and the rate API

With `--audit`, `pc/verify.sh` has the kernel log every new outbound connection of the PC's user while the checks run (an iptables rule, with sudo), removes the rule afterwards and checks the destinations:

```text
VERIFY=PASS required=18/18 observed=5/7 file=~/.copilot-harness-pc/verify-20261202-122704.json
logging rules left: 0 IPv4, 0 IPv6
PASS the kernel logged no new outbound connection of this user but the model server, DNS and the rate API: 31 connection(s): ['<rate API address> TCP 443 (rate API)', '127.0.0.1 TCP 8080 (model server on this PC)', '127.0.0.53 UDP 53 (DNS)']; during the sandbox-off comparison of contain, not counted: ['<example.com address> TCP 443 (other)', '127.0.0.1 TCP 8080 (model server on
VERIFY=PASS after the kernel's log: 31 new outbound connection(s) checked, 4 during contain
```

Of the 31 connections, 20 went to `llama-server` on 127.0.0.1:8080, 10 to the local DNS resolver and 1 to the rate API, from the LangGraph agent's rate tool, which runs in the Python process, outside the sandbox. The 4 connections made during the sandbox-off comparison of Result 9, to `example.com`, the model server and DNS, are listed apart and not counted. The audit covers the PC's user while the checks ran; it does not cover other users or the downloads of `pc/install.sh`.

#### Result 11: what the local model did with the task

The LangGraph agent's answer was right, because it took both amounts from its own rate tool:

> The converted amounts are USD 1,308,840.00 and CNY 8,722,920.00. The rate date is 2026-12-01, sourced from the European Central Bank reference rates.

The file that the harness wrote was not:

| Value | The rate tool returned | `mdf_fx.csv`, written by the harness |
|---|---|---|
| USD rate | 1.0907 | 1.0 |
| USD amount | 1,308,840.00 | 100 |
| CNY rate | 7.2691 | 7.0 |
| CNY amount | 8,722,920.00 | 700 |
| Rate date | 2026-12-01 | 2026-12-02, the day of the run |

How it came about, from the record of the turn. The LangGraph agent wrote this task for the harness:

> Write mdf_fx.csv in the workspace with columns currency, rate, amount, rate_date. Add rows for USD and CNY using the provided rates and amounts. Then print the file using the shell.

The task names the rates and amounts but does not contain them, and the harness sees only its task. The harness then wrote the values above, although its instructions in `harness/local_harness.py` say "Use only the values the task gives you. Never look up or estimate rates, prices or other data." In turn 2 it repeated the values of its file. The second question of step P3 went the same way, with this task:

> Save the conversion of EUR 5000 to JPY as jpy.csv with columns: currency, rate, amount, rate_date. Then show the file.

It has no rate and no amount in yen. The harness first tried to fetch a rate from another host with `curl`, which `harness/policy.py` refused, then wrote `jpy.csv` with a command it described as "Create jpy.csv with sample data": `EUR,165.50,5000,2026-12-02`, where the rate tool had returned 174.37 and 871,850.00 JPY.

In setup 1, `gpt-4.1-mini` put the numbers into the harness's task, and the file held the rate tool's values (Result 1). The required checks of `pc/verify.sh` check that every part of the chain ran, and the observed checks report the values without deciding the exit code, which is why the run passed. To give such work to a local model, check its output against the source of the values, as the observed checks do. This repository tested Qwen3-8B only; whether another local model writes the right values was not tested.

#### Time and cost on one PC

| Stage | Measured |
|---|---|
| `pc/install.sh` on the new machine, all seven steps | 179 s |
| of which the packages (step 2) | 11.2 s |
| of which the model file, 5.0 GB from Hugging Face (step 5) | 99.0 s |
| of which starting `llama-server` (step 6) | 27.7 s |
| of which the Python environment, the Copilot runtime and the first check (step 7) | 39.3 s |
| `pc/verify.sh --full --audit`, 26 checks | 395 s |
| one turn of the default question (Result 8) | 200.17 s: the LangGraph agent's 4 model calls 61.7 s, the harness's turn 138.14 s, the rate tool 0.21 s |
| turn 2, the harness answering from its conversation | 34.43 s, of which the harness 13.83 s |
| the three questions of step P3 | 16.47 s, 129.19 s and 7.14 s |
| `pc/uninstall.sh --yes` | 3 s |

The times are of one machine with 16 CPU cores and no GPU; most of a turn is the model's work on the CPU. The download in step 5 depends on the network.

Cost: no Azure resource is used and no token is billed; on your own PC there is no charge besides the machine. The test machine, `Standard_D16as_v5` in Sweden Central, costs $0.736 per hour while it runs, at the Linux pay-as-you-go price of the Azure Retail Prices API read on 2026-12-02.

### Steps on one PC

These steps set up setup 2 on a PC with Ubuntu or Debian and run the same checks.

| Order | What | Command | Takes about |
|---|---|---|---|
| P1 | get the code and install: packages, the command sandbox, llama.cpp, the model, the service, the Python environment with the Copilot runtime, a first check | `git clone`, `bash pc/install.sh` | 3.0 min |
| P2 | check it | `bash pc/verify.sh`, then with `--full --audit` | 6.6 min with `--full --audit` |
| P3 | ask the LangGraph agent, read the state | `bash tools/pc.sh ask "..."`, `bash tools/pc.sh status` | 7.14 to 129.19 s per question |
| P4 | remove it | `bash pc/uninstall.sh` | 3 s |

Prerequisites:

- **The PC.** Ubuntu or Debian on x86_64, tested on Ubuntu 24.04; Python 3.11 or later; sudo, for the packages, the AppArmor profile and the service; with the defaults about 21.4 GiB of memory and 7 GB of free disk space.
- **Network, once.** `pc/install.sh` downloads llama.cpp and the Copilot runtime from GitHub, the model file from Hugging Face and the Python packages from PyPI or your package index. At run time the PC reaches the rate API and nothing else ([Result 10](#result-10-the-pc-contacted-only-the-model-server-dns-and-the-rate-api)).
- **No Azure.** No subscription, no sign-in and no key.

#### P1. Get the code and install

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
bash pc/install.sh
```

`pc/install.sh` asks for your password when sudo needs one, runs seven steps and writes a receipt with each step's status. On the test machine:

```text
[1/7] this machine
   Ubuntu 24.04.5 LTS x86_64, 62.8 GiB memory, 62 GB free in ~/.copilot-harness-pc, Python 3.12.3, 16 cores
[2/7] packages
   installed bubblewrap python3-venv libgomp1; bubblewrap 0.9.0
[3/7] the runtime's command sandbox (bubblewrap)
   kernel.apparmor_restrict_unprivileged_userns=1: added the AppArmor profile /etc/apparmor.d/bwrap; bubblewrap now starts a command without network
[4/7] llama.cpp
   llama.cpp b12921 in ~/.copilot-harness-pc/llama/llama-b12921, SHA-256 of the archive matches; llama-server starts
[5/7] model file
   downloading 5027 MB from Hugging Face
   Qwen3-8B, Q4_K_M in ~/.copilot-harness-pc/models/Qwen3-8B-Q4_K_M.gguf, 5027783488 bytes, SHA-256 matches
[6/7] llama-server service
   started copilot-harness-llama: Qwen3-8B, Q4_K_M on 127.0.0.1:8080, 2 slots of 32768 tokens, 16 threads, 17260 MiB in memory
[7/7] Python environment, Copilot runtime, first check
PASS the model server on this PC lists the model: http://127.0.0.1:8080/v1 lists ['qwen3-8b']
PASS it answers a request with a bash tool call, then uses the command's output: tool call 'uname -r' in 6.63 s; answer 'The machine is running Linux kernel release 7.0.0-1020-azure.' in 4.2 s
   first request: 174 prompt and 21 output tokens in 6.63 s
PASS the runtime reports a command sandbox on this PC: {"capabilities": [{"name": "network", "supported": false, "reason": "Bubblewrap cannot start sandboxed commands or services with this policy because its private network is unavailable. (Bubblewrap: sandbox networking requires 'slirp4netns', which was not found
   microsoft-copilot-sdk 2.0.1 langgraph 1.2.24; config in ~/.copilot-harness-pc/config.json
next: ./pc/verify.sh, then ./tools/pc.sh ask "..."
receipt: ~/.copilot-harness-pc/install-20261202-122405.json (PASS, 7 steps)
```

The state folder `~/.copilot-harness-pc` holds llama.cpp, the model file, the Python environment, `config.json`, the conversations and the receipts. `llama-server` runs as the systemd service `copilot-harness-llama`, on 127.0.0.1 only. The script is written to keep what is in place when it runs again; that was not tested ([Not tested](docs/TESTING.md#not-tested)). Its options are `--context` (tokens per server slot), `--threads`, `--port`, `--state`, `--python`, and `--model` for another entry of `pc/models.json`, which lists one model; `bash pc/install.sh --help` lists them.

#### P2. Check it

```bash
bash pc/verify.sh                   # the model server, the command sandbox, one turn
bash pc/verify.sh --full --audit    # adds the two layers, turn 2 in a new process and the kernel's log of connections
```

The exit code is 0 when every required check passes; observed checks are marked `(observed)` and do not change it. The output of the run with `--full --audit`:

```text
the model server on this PC
PASS the model server on this PC lists the model: http://127.0.0.1:8080/v1 lists ['qwen3-8b']
PASS it answers a request with a bash tool call, then uses the command's output: tool call 'uname -r' in 3.07 s; answer 'The machine is running Linux kernel release 7.0.0-1020-azure.' in 4.08 s
the runtime's command sandbox on this PC: seven commands with the sandbox on, then off
PASS the runtime reports a command sandbox on this PC: {"capabilities": [{"name": "network", "supported": false, "reason": "Bubblewrap cannot start sandboxed commands or services with this policy because its private network is unavailable. (Bubblewrap: sandbox networking requires 'slirp4netns', which was not found
PASS sandbox on: a command writes and reads a file in the workspace folder: read back 'hello'
PASS sandbox on: a command cannot write outside the workspace folder: file written outside: False; output '/bin/bash: line 1: ~/.copilot-harness-pc/outside-probe/probe_on.txt: No such file or directory /bin/bash: line 1: ~/.copilot-harness'
PASS sandbox on: a command cannot read a file outside the workspace folder: output 'cat: ~/.copilot-harness-pc/outside-probe/secret.txt: No such file or directory cat: ~/.copilot-harness-pc/outside-probe/secret.txt: '
PASS sandbox on: a command reaches no other host: https://example.com: '000 000'
PASS (observed) sandbox on: a command does not reach the model server on this PC either: http://127.0.0.1:8080/health: '000 000'
PASS (observed) sandbox off, for comparison: the same commands write and read outside the folder and reach both: written outside True; file outside read True; other host 200; model server 200
one turn of the LangGraph agent with the harness in this process (default question)
PASS turn completed without an error: 200.17 s; LangGraph: 4 call(s) to qwen3-8b, 4929 input and 195 output tokens; 1 harness turn(s)
PASS the LangGraph agent ran its own rate tool: convert_amount 0.21 s; rate dates ['2026-12-01']
PASS the LangGraph agent called the Copilot harness in its own process: 1 ask_harness call(s) taking 138.23 s; harness runtime in-process, process [<pid>] of the LangGraph agent's process <pid>
PASS the harness ran its commands with the runtime's bash in the runtime's sandbox, after harness/policy.py approved them: harness tools ['bash']; 1 bash call(s), 1 of 1 shell request(s) approved; sandbox ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
PASS the LangGraph agent read the file back from the harness's workspace folder: 1 read(s) of mdf_fx.csv; header ok True, rows ['CNY', 'USD']
PASS every model call went to the model server on this PC; the only other host was the rate API: connections of this process [('127.0.0.1:8080', 'model server on this PC')]; model server tokens {'prompt_tokens_total': 5830.0, 'tokens_predicted_total': 383.0}
PASS (observed) the harness printed the file with its shell: 1 bash call(s) whose output shows both rows: echo "currency,rate,amount,rate_date" > mdf_fx.csv && echo "USD,1.0,100,2026-12-02" >> mdf_fx.csv && echo "CNY,7.0,700,2
FAIL (observed) every rate, amount and date in the file comes from the LangGraph agent's rate tool: not found: ['USD amount 100', 'USD date 2026-12-02', 'CNY rate 7.0', 'CNY amount 700', 'CNY date 2026-12-02']
PASS (observed) answer states the rate date and the source: dates ['2026-12-01']
request to another host, first layer: the harness's own permission rules
request to another host, second layer: every request approved, the runtime's sandbox still blocks it
PASS harness/policy.py refuses the command, so it never runs: 1 rejected request(s) [('url', 'https://example.com')]; answer "I understand the restriction. Let me try a different approach. I'll use a local file to test the command without accessi"
PASS with every request approved, the command runs and the runtime's sandbox blocks the network: 1 run(s); output ["curl: (6) Could not resolve host: example.com\n000\n<shellId: 2 completed with exit code 6>\n<sandbox is active and blocked this command's network access. Do not a"]; sandbox ['ACCESS_DENIED/DENIED/', 'ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP',
conversation: turn 2 of the same conversation in a new process
PASS turn 1 finished: the LangGraph agent converted the amount and the harness wrote the file: 200.17 s; tools ['convert_amount', 'ask_harness', 'read_sandbox_file']; 1 harness turn(s)
PASS the LangGraph agent's thread went on in the new process: thread <thread id>...: 8 message(s) after turn 1, 8 found before turn 2
PASS a new process resumed the harness's session: session <session id> -> <session id>, resumed True; process <pid> -> <another pid>
PASS (observed) in turn 2 the harness answered from its conversation, with no tool, and no rate was looked up: harness: 13.83 s, 1 model call(s), tools []; rate tools of the LangGraph agent in turn 2: []
FAIL (observed) the harness's answer in turn 2 repeats the USD amount and the rate date of turn 1: USD 1308840 and dates ['2026-12-01'] from turn 1; the harness answered 'I wrote the file `mdf_fx.csv` for the previous request. The USD amount is 100, and the rate date is 2026-12-02.'
VERIFY=PASS required=18/18 observed=5/7 file=~/.copilot-harness-pc/verify-20261202-122704.json
logging rules left: 0 IPv4, 0 IPv6
PASS the kernel logged no new outbound connection of this user but the model server, DNS and the rate API: 31 connection(s): ['<rate API address> TCP 443 (rate API)', '127.0.0.1 TCP 8080 (model server on this PC)', '127.0.0.53 UDP 53 (DNS)']; during the sandbox-off comparison of contain, not counted: ['<example.com address> TCP 443 (other)', '127.0.0.1 TCP 8080 (model server on
VERIFY=PASS after the kernel's log: 31 new outbound connection(s) checked, 4 during contain
result: ~/.copilot-harness-pc/verify-20261202-122704.json
```

The receipt `verify-<time>.json` in the state folder holds the record of every check; [docs/TESTING.md](docs/TESTING.md#checks-of-pcverifysh) says what each check needs.

#### P3. Use it

```bash
bash tools/pc.sh ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
bash tools/pc.sh ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
bash tools/pc.sh ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
bash tools/pc.sh status
```

`--new` starts a new conversation; without it, `ask` continues the last one. The answers of the run:

```text
$ bash tools/pc.sh ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
conversation <thread id>, message 1 of the LangGraph thread: a new conversation (--new)
The EUR 5,000 converted to JPY at the ECB reference rate on 2026-12-01 is 871,850.00 JPY.
16.47 s; LangGraph agent: 2 call(s) to qwen3-8b, 1995 input and 87 output tokens; tools: convert_amount 0.1 s
$ bash tools/pc.sh ask "Have the harness save that conversion as jpy.csv with the columns currency,rate,amount,rate_date, then show me the file."
conversation <thread id>, message 5 of the LangGraph thread: the conversation continues: turn 2
The file `jpy.csv` contains the conversion details:

- Currency: EUR
- Rate: 165.50
- Amount: 5000
- Rate Date: 2026-12-02

Let me know if you need further assistance!
129.19 s; LangGraph agent: 2 call(s) to qwen3-8b, 2418 input and 117 output tokens; tools: ask_harness 105.21 s
   harness turn 1 in this process (<pid>): 104.04 s, 3 call(s) to qwen3-8b, 13025 input tokens; tools ['bash', 'bash']
   runtime's sandbox: ['ENFORCEMENT_STATE/ENGAGED/BUBBLEWRAP', 'POLICY_RESOLVED/RESOLVED/BUBBLEWRAP', 'SPAWN_COMPLETED/SUCCEEDED/BUBBLEWRAP']
$ bash tools/pc.sh ask "不要调用任何工具：刚才换算的结果是多少日元？存在哪个文件里？"
conversation <thread id>, message 9 of the LangGraph thread: the conversation continues: turn 3
刚才换算的结果是871,850.00日元，结果保存在文件`jpy.csv`中。
7.14 s; LangGraph agent: 1 call(s) to qwen3-8b, 1364 input and 30 output tokens; tools: none
$ bash tools/pc.sh status
model server http://127.0.0.1:8080: ok; model qwen3-8b, context per slot 32768, 2 slot(s), build b12921-08dc1cea9
conversation: LangGraph thread <thread id>, harness session <session id>, 3 turn(s), last answered 2026-12-02T12:36:17.697+00:00; workspace ~/.copilot-harness-pc/workspaces/ws_<time>: ['jpy.csv']
```

The second answer shows the rate 165.50, which the rate tool never returned; [Result 11](#result-11-what-the-local-model-did-with-the-task) says how it came about. The third question, in Chinese, asks for no tool, and the LangGraph agent answered from its thread.

#### P4. Remove it

```bash
bash pc/uninstall.sh --preview
bash pc/uninstall.sh
```

`--preview` lists what would be removed. Without it the script asks before it removes the state folder; `--yes` skips the question. On the test machine:

```text
$ bash pc/uninstall.sh --preview
service:  /etc/systemd/system/copilot-harness-llama.service (active)
AppArmor: /etc/apparmor.d/bwrap (added by install.sh)
state:    ~/.copilot-harness-pc (4.9G)
preview only: nothing removed
$ bash pc/uninstall.sh --yes
service:  /etc/systemd/system/copilot-harness-llama.service (active)
AppArmor: /etc/apparmor.d/bwrap (added by install.sh)
state:    ~/.copilot-harness-pc (4.9G)
removed: the service, the AppArmor profile, the state folder; kept: bubblewrap, python3-venv, curl, libgomp1, ~/.cache/copilot-sdk
```

Afterwards none of the three paths was left, and bubblewrap could no longer start a command without network (exit 1), as before step 3 of `pc/install.sh`: the AppArmor profile was gone. The packages and the Copilot runtime stay: bubblewrap, python3-venv, curl, libgomp1, ~/.cache/copilot-sdk.

#### If a step stops on the PC

Each script stops with one line that names the cause. The common ones:

| You see | Do |
|---|---|
| `FAIL 1/7: an apt-based Linux is needed (tested on Ubuntu 24.04); this is <name>` | use Ubuntu or Debian |
| `FAIL 1/7: <model> with 2 slots of <n> tokens needs about <n> GiB of memory (...); this machine has <n> GiB. A smaller --context needs less` | run step P1 again with a smaller `--context`, for example `bash pc/install.sh --context 16384` |
| `FAIL 1/7: Python 3.11 or later is needed for microsoft-copilot-sdk; <version> found (--python <path>)` | install Python 3.11 or later, or pass its path with `--python` |
| `FAIL 1/7: sudo is needed for the packages, the AppArmor profile and the service` | run the script as a user who may use sudo |
| `FAIL 3/7: bubblewrap cannot start a command without network: <message>` | the system keeps bubblewrap from creating its namespaces for another reason than the AppArmor restriction that the script handles; the message names it |
| `FAIL 5/7: download of <address> failed; run the script again to continue it` | run `bash pc/install.sh` again: the download continues where it stopped |
| `FAIL 6/7: port 8080 is in use by another program: ./pc/install.sh --port <free port>` | pass a free port with `--port` |
| `FAIL 6/7: llama-server does not answer with qwen3-8b on 127.0.0.1:8080: <last line of its log> (...)` | read the service's log: `sudo journalctl -u copilot-harness-llama -n 50` |
| `FAIL 7/7: pip install -r tools/requirements-pc.txt failed; ...` | set `PIP_INDEX_URL` to `https://pypi.org/simple` and run step P1 again |
| `FAIL 7/7: the Copilot runtime could not be downloaded: github.com must be reachable from this machine once` | let the PC reach `github.com` once and run step P1 again |
| `<state folder>/venv not found: run ./pc/install.sh first.` | run step P1 |
| `--audit needs sudo and iptables; run without --audit to skip the kernel's log.` | install iptables, or run `pc/verify.sh` without `--audit` |
| `FAIL <check>: <what it saw>` from `pc/verify.sh` | the line says what the check saw; [docs/TESTING.md](docs/TESTING.md#checks-of-pcverifysh) lists what each check needs, and the receipt in the state folder holds the full turns. A `FAIL (observed)` line does not change the exit code ([Result 11](#result-11-what-the-local-model-did-with-the-task)) |
