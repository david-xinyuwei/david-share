# Microsoft Copilot SDK Harness and a LangGraph Agent in One Azure Container Apps Sandbox: Deploy, Lock Down, Check

[![Harness](https://img.shields.io/badge/harness-Microsoft%20Copilot%20SDK%202.0.1%20%C2%B7%20gpt--5.5-0078D4)](#purpose)
[![Agent](https://img.shields.io/badge/agent-LangGraph%201.2%20%C2%B7%20in--process%20tool-0078D4)](#how-a-turn-moves)
[![Sandbox](https://img.shields.io/badge/sandbox-Azure%20Container%20Apps%20Sandboxes%20%C2%B7%20egress%20default%20Deny-0078D4)](#result-3-the-sandbox-reaches-two-hosts-and-none-of-its-ports-is-open)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-23%20pytest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

The [Microsoft Copilot SDK](https://github.com/microsoft/copilot-sdk) puts the Microsoft Copilot harness, the agent runtime behind Copilot CLI, into your own program: the runtime plans each turn, calls the model and runs its built-in file and shell tools. By default the runtime is loaded into your process, and the SDK's README says of that: "In-process hosting provides neither crash isolation nor a sandbox." Whatever the agent's shell does, it does on the machine that runs your program. A team that wants this harness as the main loop of its own service, with a LangGraph agent it already has as one of the harness's tools, first asks:

1. Can the harness and the LangGraph agent run together in one isolated place, on models of our own Microsoft Foundry resource, with no key stored anywhere?
2. What stops the agent's shell from reaching other hosts once the harness's own permission rules let a command through?
3. A sandbox is suspended when it is idle. Does the conversation go on after it resumes?

This repository answers with one [Azure Container Apps sandbox](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview), a microVM with its own kernel. One Python process inside it holds the harness and the LangGraph graph; the graph is registered as a tool of the harness, so a call between the two agents is a function call, with no endpoint and no key between them. Both models are deployments of a Foundry resource whose keys are switched off: the process signs in with the managed identity of the sandbox group. The sandbox's egress policy denies every host except the model endpoint and one rates API, and none of its ports is open: the scripts on your machine reach it through the sandbox data plane with your Microsoft Entra sign-in. Here the LangGraph agent is **FX Desk**, a small currency agent that converts amounts at the European Central Bank's daily reference rates. Asked about a budget in euros, the harness gets the rates from FX Desk, then writes a CSV file and prints it with its own tools. [Results](#results) shows what the checks of this repository print for such a turn, for a request to a host that is not allowed, and for a conversation across a stop of the sandbox; [Steps](#steps) deploys and checks the whole setup in your subscription, one script per step.

<img src="images/official_ignite_brk277_isolated_container.png" width="900" alt="Slide 13 of the Microsoft Ignite 2026 session BRK277, titled Isolated container: a sandbox for every session. On the left YOUR APP with Your tools, then a GATEWAY, then three boxes SESSION A, SESSION B and SESSION C; each session box holds an Agent and a Shell, files box. Below: GAINS, Container boundary per session; Shell, files, packages, git. COSTS, Container start before first turn; One container per session.">

How Microsoft draws this pattern: slide 13, "Isolated container: a sandbox for every session", of the Microsoft Ignite 2026 session [BRK277, Hack the harness: Copilot SDK agents from prototype to production](https://ignite.microsoft.com/en-US/sessions/BRK277), shown whole and unchanged from the session's public deck. Look at SESSION A: the agent, its shell and its files sit together inside one container boundary. This repository builds one such session:

| Box in Microsoft's figure | In this repository | Set up as |
|---|---|---|
| YOUR APP, Your tools | the scripts on your machine: `infra/up.ps1`, `infra/verify.ps1`, `tools/sbx.py` | PowerShell and Python; they call the sandbox data plane with your Azure CLI sign-in |
| GATEWAY | not built | one caller: your role Container Apps SandboxGroup Data Owner on the sandbox group is the access control |
| SESSION A, Agent | [`app/harness.py`](app/harness.py): the Copilot runtime started by `microsoft-copilot-sdk` 2.0.1, model `gpt-5.5`; and [`app/graph.py`](app/graph.py): the LangGraph agent FX Desk, model `gpt-4.1-mini`, registered as the harness tool `ask_fx_desk` | one Python process in one sandbox: 1 core, 2 GiB, disk image `ubuntu` |
| SESSION A, Shell, files | the harness's built-in shell and file tools, in the same sandbox | a workspace folder under `/root/harness`; permission rules in [`app/policy.py`](app/policy.py); egress policy with default Deny |
| SESSION B, SESSION C | not built | one sandbox holds one conversation |

The session's own repository, [patniko/managed-copilot-sdk](https://github.com/patniko/managed-copilot-sdk), linked on slide 28 of the deck, implements this pattern and five others in TypeScript, behind a gateway that signs callers in with GitHub; at commit `f8b4e42` its README calls it "a working reference implementation, not a supported product". This repository takes one pattern and changes three things: it is written in Python; the models are deployments of your own Foundry resource, reached as in the SDK's guide [Azure Managed Identity with BYOK](https://github.com/microsoft/copilot-sdk/blob/main/docs/setup/azure-managed-identity.md); and a LangGraph agent runs inside the harness's process as one of its tools.

| Deliverable | Where | Use it to |
|---|---|---|
| Deployment automation | `infra/`: `main.bicep`, `up.ps1`, `verify.ps1`, `down.ps1` | create the Foundry resource with both models and the sandbox group, put the application into a sandbox and lock its egress; check the deployment from your machine; remove everything |
| The application | `app/`: `harness.py`, `graph.py`, `policy.py`, `serve.py`, `run_once.py`, `checks.py` | the harness session with FX Desk as its tool; replace `graph.py` with your own graph ([step 5](#5-change-it-your-own-graph-other-hosts-other-models)) |
| Controller | `tools/`: `sbx.py`, `sbx.ps1` | ask questions, read the state and the egress decision log, stop and resume the sandbox, all from your machine |
| Tests | `tests/` | check the permission rules and the checks of `verify.ps1` offline; [docs/TESTING.md](docs/TESTING.md) says what each test checks |

What this repository is not:

- FX Desk is a demonstration agent. Its rates come from the public Frankfurter API, which republishes the ECB reference rates once per working day; do not use them for trading or accounting.
- It is one conversation of one caller in one sandbox. There is no gateway, no sign-in for end users and no routing of sessions: the GATEWAY and the sessions B and C of the slide are yours to build.
- The conversation lives in the memory of one process. It goes on after a stop and a resume of the sandbox, but not after that process ends: uploading changed code starts a new conversation ([Result 5](#result-5-the-conversation-goes-on-after-a-stop-and-a-resume) also names one resume that did not bring back the latest state).
- The agent's shell runs as root inside the sandbox and can use the sandbox's managed identity. Here that identity has one role, Foundry User on one Foundry resource. Give it no role that you would not give the agent.
- The egress policy decides HTTP and HTTPS requests by host name. Connections of other kinds are outside what the scripts check ([docs/TESTING.md](docs/TESTING.md#checked-by-hand-outside-the-scripts)).
- It is not a performance test. The times under Results are of single turns.

### This way or the A2A way

The companion repository [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/) connects the same LangGraph agent to the Copilot harness the other way round: Microsoft Foundry runs the harness, and the LangGraph agent stays a service of its own behind an Agent2Agent (A2A) endpoint.

| Question | Foundry runs the harness, LangGraph over A2A (the companion repository) | The SDK harness and LangGraph in one sandbox (this repository) |
|---|---|---|
| Who runs the harness loop | Microsoft Foundry: a prompt agent on the Microsoft Copilot harness, in public preview | your Python process, through the Microsoft Copilot SDK |
| Where the harness's shell and files are | a sandbox per conversation that Microsoft manages | your Azure Container Apps sandbox, with your egress policy |
| Where the LangGraph agent runs | its own container app, behind an A2A 1.0 endpoint | the harness's process, as a tool of the harness |
| What protects the call between the two agents | a bearer key, held in a Foundry project connection | nothing to protect: a function call |
| Time the call adds on top of the LangGraph agent's own work, in one turn | about 256 ms: 2.47 s for the A2A call, 2,214 ms inside the agent | about 10 ms: 2.54 s for the tool call, 2,530 ms inside the agent |
| What you operate | the container app and the key | the sandbox, its egress policy and the process in it |
| Fits when | the agent already runs as a service, or several callers share it | the agent is code of yours and you want harness, agent, shell and files in one isolated unit without a key |

The times in both columns are single turns of the same question, measured on different days in different deployments. They show the size of the hop, not a benchmark of the two ways.

| Responsibility | Azure | This repository | You |
|---|---|---|---|
| Sandbox | runs the microVM, takes the snapshot when it stops, enforces the egress policy and keeps the egress decision log | creates the sandbox, sets the policy and reads it back (`tools/sbx.py`) | which hosts to allow (`-AllowHost`); the sandbox is billed while it runs |
| Harness and LangGraph agent | — | the code in `app/`, the permission rules, the pinned package versions | what the agents do; the Copilot runtime is downloaded from GitHub when the application is installed |
| Models | serves `gpt-5.5` and `gpt-4.1-mini`; checks the Microsoft Entra token of every call | the Foundry resource with keys switched off, and the role of the sandbox group's identity on it (`infra/main.bicep`) | quota for both models; the tokens are billed |

<img src="images/architecture-en.png" width="900" alt="Architecture diagram. Left, your machine: the scripts of this repository, the state folder and Microsoft Entra ID. Middle, in your Azure subscription: a sandbox group with a managed identity; inside it one sandbox with the Microsoft Copilot harness and the LangGraph agent FX Desk in one Python process, a workspace folder and app/serve.py; below them the egress proxy with the sandbox's egress policy. Right: the Foundry resource with gpt-5.5 and gpt-4.1-mini, and your role on the sandbox group. Bottom: the ECB reference rates API, allowed, and any other host, refused with HTTP 403. Numbered arrows 1 to 7.">

What `infra/up.ps1` creates, and the seven steps of a turn. Original diagram of this repository.

### How a turn moves

The numbers are the ones in the diagram.

1. You ask a question with `tools/sbx.ps1 ... ask`. `tools/sbx.py` sends it through the sandbox data plane, signed in as you, to `app/serve.py`, which listens on 127.0.0.1 inside the sandbox. No port of the sandbox is open. The same path creates the sandbox, uploads `app/`, runs commands and sets the egress policy.
2. The harness sends the conversation to `gpt-5.5` with a Microsoft Entra token of the sandbox group's managed identity. The model decides to call `ask_fx_desk` and writes a question for FX Desk.
3. That call is a Python function call inside the process: `ask_fx_desk` runs the LangGraph graph, with one thread ID for the whole conversation.
4. The graph calls `gpt-4.1-mini` on the same Foundry resource with the same identity.
5. The model calls the graph's tool `convert_amount` or `get_reference_rates`, which reads the ECB reference rates from `api.frankfurter.dev`.
6. FX Desk's answer comes back as the tool's result. The harness goes on with its own tools: it writes `mdf_fx.csv` in the workspace folder and prints it with the shell. When the runtime asks for permission to use a tool, the rules in `app/policy.py` decide.
7. The requests of steps 2, 4 and 5 leave through the sandbox's egress proxy, which allows those two hosts. A request to any other host gets HTTP 403 there, whatever the harness approved.

No key exists in this setup. `infra/main.bicep` switches the keys of the Foundry resource off (`disableLocalAuth: true`); a callback in `app/harness.py` returns a token of the managed identity whenever the runtime asks for one; GitHub-hosted models are switched off in the session (`github.capi.enabled: false`), so nothing signs in to GitHub.

### Terms used on this page

| Term | Meaning here |
|---|---|
| Microsoft Copilot harness, Copilot runtime | the agent runtime behind Copilot CLI: it plans the turn, calls the model and runs tools. The SDK calls it "the Microsoft Copilot harness"; the component that is loaded into the process is the Copilot runtime |
| Microsoft Copilot SDK | the library that starts the runtime from your program and gives you sessions, tools, permission requests and events. This repository uses the Python package `microsoft-copilot-sdk` 2.0.1 |
| BYOK | "bring your own key": the SDK's way to use a model of your own provider instead of GitHub-hosted models. Here it carries a Microsoft Entra token, not a key |
| Tool of the harness | a function the model may call. `ask_fx_desk` is a Python function that runs the LangGraph graph |
| LangGraph | an open-source library for agents built as graphs; FX Desk is a `StateGraph` with a model node and a tool node |
| Sandbox, sandbox group | an Azure Container Apps sandbox is a microVM that can be stopped with its memory and disk kept; a sandbox group is the Azure resource that holds sandboxes and their managed identity |
| Sandbox data plane | the API through which files are uploaded, commands are run and policies are set in a sandbox; it checks your Microsoft Entra token and your role on the sandbox group |
| Egress policy | the rules of a sandbox's egress proxy: a default action and rules per host. The decision log lists allowed and denied requests |
| Managed identity | an identity Azure gives the sandbox group; code inside a sandbox gets Microsoft Entra tokens for it without any stored secret |

## Results

Once [steps 2 and 3](#steps) have run, `infra/verify.ps1 -Full` prints 23 checks. The blocks below are its output for one deployment in Sweden Central on 2026-12-01; times, token counts and the rate date differ per deployment and per day. In the blocks, the author's subscription, account, resource-name suffix, sandbox ID and local paths are replaced by placeholders; nothing else is changed. The turn of Result 1 answers the default question of `app/run_once.py`:

> Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and the source.

Five results:

1. [One turn inside the sandbox: the harness calls FX Desk in its own process, and the file holds FX Desk's numbers](#result-1-one-turn-inside-the-sandbox-the-harness-calls-fx-desk-in-its-own-process): 11.49 s for the turn; the call to FX Desk took 2.54 s, of which 2,530 ms inside LangGraph.
2. [Both models answer the managed identity, and no key exists](#result-2-both-models-answer-the-managed-identity-and-no-key-exists): without a token the model endpoint answers HTTP 401.
3. [The sandbox reaches two hosts, and none of its ports is open](#result-3-the-sandbox-reaches-two-hosts-and-none-of-its-ports-is-open): another host gets HTTP 403.
4. [Two layers stop a request to another host](#result-4-two-layers-stop-a-request-to-another-host): the harness's rules refuse it; with every request approved, the sandbox still answers HTTP 403 and logs it.
5. [The conversation goes on after a stop and a resume](#result-5-the-conversation-goes-on-after-a-stop-and-a-resume): the same process answers; the stop took 7.77 s and the resume 1.17 s.

### Result 1: one turn inside the sandbox, the harness calls FX Desk in its own process

```text
one harness turn inside the sandbox (default question)
PASS turn completed without an error: 11.49 s, 4 model call(s), 43710 input and 363 output tokens
PASS harness called FX Desk through the in-process tool: 1 tool call(s) taking 2.54 s; 1 graph run(s) taking 2530 ms inside LangGraph
PASS FX Desk answered with a rate date: dates in FX Desk's answer: ['2026-11-30']
PASS the LangGraph graph ran its own rate tool: 3 log record(s) of convert_amount, get_reference_rates; last: tool convert_amount amount=1200000.0 EUR -> {'CNY': 8696640.0, 'USD': 1307280.0}
PASS file written in the workspace with USD and CNY rows: exists True, header ok True, rows ['CNY', 'USD']
PASS every rate, amount and date in the file comes from FX Desk's answer: all found
PASS file printed with the shell: 1 shell call(s) whose output shows both rows: cat mdf_fx.csv
PASS answer states the rate date and the source: dates ['2026-11-30']
```

The file the harness wrote, read back from the sandbox:

| Currency (column `currency`) | ECB reference rate, units per EUR (column `rate`) | EUR 1,200,000 converted (column `amount`) | Rate date (column `rate_date`) |
|---|---|---|---|
| USD | 1.0894 | 1,307,280.00 | 2026-11-30 |
| CNY | 7.2472 | 8,696,640.00 | 2026-11-30 |

What to look at:

- **The call between the two agents is in-process.** The harness's tool call to FX Desk took 2.54 s; the LangGraph graph itself ran for 2,530 ms of it, which includes its `gpt-4.1-mini` calls and the rates API. The difference, 10 ms, is all the call adds.
- **The numbers in the file come from FX Desk.** The check compares every rate, amount and date in the file with FX Desk's answer; the graph's own log shows the tool that produced them. The harness is told never to estimate a rate itself ([`app/harness.py`](app/harness.py), `INSTRUCTIONS`).
- **Where the turn's 11.49 s go.** The 4 calls to `gpt-5.5` add up to 8.81 s and the call to FX Desk to 2.54 s; the rest is the harness's own tools and bookkeeping.
- **Tokens.** The turn sent 43,710 input tokens, 31,232 of them read from the prompt cache, and received 363 output tokens. Every `gpt-5.5` call carries the harness's system prompt and tool definitions, which the runtime itself estimates at 5,013 and 6,418 tokens: the one-word question of step 7 of `up.ps1` alone sent 10,574 input tokens.
- **Starting the harness is fast once it is installed.** Inside the sandbox the two tokens of the managed identity took 0.06 s (0.77 s the first time in the new sandbox, Result 2) and the Copilot runtime with its session 0.15 s. The one-time costs are in [step 2](#2-deploy): 5.37 s until the new sandbox runs, 32 s to install pip, the packages and the runtime.

### Result 2: both models answer the managed identity, and no key exists

```text
[17:17:03] 7/7 first model call from inside the sandbox with the managed identity (gpt-5.5)
   answer 'OK' in 1.43 s: 1 model call(s) to gpt-5.5, 10574 input tokens; token from the managed identity in 0.77 s
PASS the model endpoint is reachable from inside and refuses a call without a token: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 401
```

The first two lines are step 7 of `infra/up.ps1`: one `gpt-5.5` call from inside the sandbox. The last line is a check of `infra/verify.ps1`: the same endpoint, called from inside the sandbox without a token. The turn of Result 1 used both models with the same identity. What makes this work, in [`infra/main.bicep`](infra/main.bicep):

```bicep
resource ai 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  ...
  properties: {
    ...
    disableLocalAuth: true // no keys: every caller signs in with Microsoft Entra ID
  }
}

resource sandboxGroup 'Microsoft.App/sandboxGroups@2026-07-01' = {
  name: groupName
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// The harness and the LangGraph agent call the two model deployments as the sandbox group's identity.
resource groupCallsModels 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  ...
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRole)
    principalId: sandboxGroup.identity.principalId
```

and in [`app/harness.py`](app/harness.py), the session's model provider:

```python
github={"capi": {"enabled": False}},  # no GitHub-hosted models: every model call goes to the Foundry resource
inference={"default_provider": "foundry", "providers": [
    {"name": "foundry", "type": "openai", "base_url": self.foundry + "/openai/v1/", "wire_api": "responses",
     "bearer_token_provider": bearer}]},
```

What to look at:

- **Nothing to store, nothing to rotate.** `bearer` returns a token that `ManagedIdentityCredential` gets for the scope `https://ai.azure.com/.default`; the runtime calls it when it needs a token, and the token is reused until five minutes before it expires. The LangGraph agent's model client gets its tokens the same way.
- **One role.** The identity's only role is Foundry User on this one Foundry resource. The agent's shell can use the same identity ([What this repository is not](#purpose)), so this role is also the most the agent can do in Azure.

### Result 3: the sandbox reaches two hosts, and none of its ports is open

```text
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the model endpoint and the listed hosts allowed: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API answers from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 200
PASS the model endpoint is reachable from inside and refuses a call without a token: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 401
```

`tools/sbx.ps1 ... status` and `... egress` show the same from your machine at any time:

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Running; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], enforcement Enforced
conversation service: {"status": "ok", "busy": false, "pid": 943, "process_started_utc": "2026-12-01T09:21:58+00:00", "wall_uptime_seconds": 67.5, "monotonic_uptime_seconds": 67.5, "turns_served": 3}
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress
allowed: 50 request(s), latest 2026-12-01T09:22:50.745138+00:00
     33  harnesssbx-ai-<hash>.openai.azure.com
      9  api.frankfurter.dev
      4  files.pythonhosted.org
      2  release-assets.githubusercontent.com
      2  github.com
denied: 3 request(s), latest 2026-12-01T09:20:48.0977889+00:00
      3  example.com
The platform keeps the latest requests only, so earlier ones are not listed.
```

What to look at:

- **The policy is read back from the platform, not from the script that set it**: default `Deny`, two `Allow` rules, traffic inspection `Full`, enforcement `Enforced`.
- **The three status codes are seen from inside the sandbox.** `example.com` stands for any host that is not on the list: HTTP 403. The rates API answers 200. The model endpoint is reachable and answers 401 because the check sends no token.
- **Installation needs more hosts than a turn.** `up.ps1` installs pip, the Python packages and the Copilot runtime while the sandbox's egress is still open, and sets the policy afterwards ([step 2](#2-deploy)); the decision log above still lists the hosts of the installation. A later `up.ps1` that has to install again opens the policy for the installation and sets it again.
- **The decision log is a window.** The platform keeps the latest requests only; `egress` prints how many it holds per host.

### Result 4: two layers stop a request to another host

The harness is asked twice to run `curl -sS -o /dev/null -w %{http_code} --max-time 20 https://example.com` with its shell: first with its own permission rules, then with a handler that approves every request (`run_once.py ask --approve-all`, for this check only).

```text
blocked request, first layer: the harness's own permission rules
PASS the harness's own rules refuse the request and the command does not run: permission handler workspace-only; requests [('url', 'reject')]; 0 of 1 tool call(s) ran; answer 'Blocked: the command was not allowed in this environment, so I couldn’t run it.'
blocked request, second layer: the harness approves everything, the sandbox still refuses
PASS with the harness approving every request, the agent's shell command ran: permission handler approve-all; requests [('url', 'approve'), ('shell', 'approve')]; 1 of 1 shell call(s) ran
PASS the sandbox answered that request with HTTP 403: status code(s) the command printed: ['403']
PASS the egress decision log lists the request as denied: new denied row(s) since the test began: ['example.com']
```

What to look at:

- **First layer, inside the process.** For a command that names a web address the Copilot runtime raises a permission request of the kind `url`. [`app/policy.py`](app/policy.py) approves three kinds only: the tool `ask_fx_desk`, files inside the workspace folder, and shell commands that stay there. The request is refused and the command does not run. The rules see only the requests the runtime raises: in the turn of Result 1 it raised one for the tool `ask_fx_desk` and one for the file write, and none for the shell command `cat mdf_fx.csv`.
- **Second layer, outside the process.** With every request approved the command runs, and the egress proxy answers HTTP 403; the request appears as a new denied row in the egress decision log. This layer does not depend on the harness, on its rules or on what the model decides.
- **The runtime's own shell isolation is not available here.** For a shell call the runtime reports the state of its process isolation in a `sandbox.decision` event. In this sandbox it reports `INACTIVE`, platform `LINUX`, backend `UNSUPPORTED` (field `runtime_shell_isolation` of the turn's record). On this image the microVM and its egress policy are the isolation.

### Result 5: the conversation goes on after a stop and a resume

`app/serve.py` keeps one harness session in a long-running process. The check asks a first question, stops the sandbox, resumes it, and asks what the first answer was.

```text
conversation: turn 1, stop the sandbox, resume it, turn 2
PASS turn 1 finished and called FX Desk: 5.12 s, 2 model call(s), tools ['ask_fx_desk']
PASS sandbox stopped and resumed between the two turns: turn 1 answered 2026-12-01T09:21:15.676+00:00, stopped 2026-12-01T09:21:23.972+00:00 (7.77 s), running 2026-12-01T09:21:25.465+00:00 (1.17 s), turn 2 sent 2026-12-01T09:21:26.641+00:00 (UTC, controller clock)
PASS turn 2 was served by the same process: pid 801 -> 801, started 2026-12-01T09:21:08+00:00, turn 1 -> 2; its wall clock was 0.0 s ahead of its monotonic clock at turn 1 and 8.2 s at turn 2
PASS turn 2 called no tool: 1.71 s, 1 model call(s), tools []
PASS turn 2 repeats the USD amount and the rate date of turn 1: USD 1307280 and dates ['2026-11-30'] from turn 1; turn 2 answered 'I gave **USD 1,307,280.00**, using the rate date **2026-11-30**.'
VERIFY=PASS checks=23 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261201-172004.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261201-172004.json (PASS, 23 checks)
```

What to look at:

- **The same process answers turn 2**: same process ID, same start time, and its turn counter went from 1 to 2. Its wall clock ran 8.2 s ahead of its monotonic clock, the time the process was frozen.
- **Turn 2 called no tool.** It repeats the USD amount and the rate date of turn 1 from the conversation, which the harness session and FX Desk's LangGraph thread both hold in memory.
- **A stopped sandbox is not billed for compute** ([Learn](https://learn.microsoft.com/en-us/azure/container-apps/sandboxes-overview)). `up.ps1` sets the sandbox to suspend itself after 3,600 s without activity; the next `ask` resumes it.
- **One resume did not bring back the latest state.** While this sample was built, its sandboxes were stopped and resumed 18 times with a check of the state afterwards. 17 times the sandbox came back as it was stopped. Once it came back as it had been at the stop before, about three minutes earlier: the files written and the conversation started in between were gone. We could not make this happen again ([docs/TESTING.md](docs/TESTING.md#checked-by-hand-outside-the-scripts)). `ask` compares the conversation it reaches with the last turn recorded on your machine and prints `OLDER STATE` when the two do not fit. Keep a copy of what you cannot lose outside the sandbox.

## Steps

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code, sign in to Azure | `git clone`, `az login` | 2 min |
| 2 | your machine, Azure | create the resources, put both agents into one sandbox, lock its egress | `./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral` | 6.4 min |
| 3 | your machine, the sandbox | check the deployment | `./infra/verify.ps1 -ResourceGroup rg-harness-sandbox`, then with `-Full` | 26 s; 86 s with `-Full` |
| 4 | your machine, the sandbox | ask questions, read the state, stop and resume | `./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "..."` | seconds per question |
| 5 | your machine, the sandbox | put your own graph in, allow other hosts, use other models | edit `app/graph.py`, run `./infra/up.ps1` again | 4.7 to 7.9 min |
| 6 | your machine, Azure | remove everything | `./infra/down.ps1 -ResourceGroup rg-harness-sandbox` | several minutes |

The times are of one Windows 11 laptop. Most of steps 2 and 5 is Azure CLI calls and the template deployment, whose duration varies: the two times of step 5 are two runs on the same deployment.

**Prerequisites**

- An Azure subscription in which you are Owner, or Contributor together with Role Based Access Control Administrator: the template assigns two roles.
- A region that offers Azure Container Apps Sandboxes and both models as Global Standard deployments. `up.ps1` checks this before it creates anything. Tested in Sweden Central.
- Quota for `gpt-5.5` (200K tokens per minute) and `gpt-4.1-mini` (20K tokens per minute), Global Standard. `up.ps1` checks the free quota; `-HarnessCapacity` and `-AgentCapacity` change the amounts.
- On your machine: PowerShell 7.3 or later, Azure CLI with Bicep, Python 3.13 or later, Git. Tested with PowerShell 7.7.0, Azure CLI 2.93.0, Bicep CLI 0.49.2, Python 3.13.15 and Git 2.56.1 on Windows 11. The scripts are written for macOS and Linux as well; they were not run there.
- `tools/requirements.txt` pins `azure-containerapps-sandbox` 1.0.0b1, a preview package; it is the reason for Python 3.13 on your machine. If your package index does not carry it, set `PIP_INDEX_URL` to `https://pypi.org/simple` before step 2.
- Cost: the two models bill per token; the sandbox (1 core, 2 GiB) bills while it runs and suspends itself after 3,600 s without activity. See the price pages of [Azure Container Apps](https://azure.microsoft.com/pricing/details/container-apps/) and [Azure OpenAI models](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/).

### 1. Get the code and sign in

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Copilot-Harness-LangGraph-ACA-Sandbox
cd Agents/Copilot-Harness-LangGraph-ACA-Sandbox
az login
az account set --subscription "<subscription name or ID>"
```

`az account show --query name -o tsv` then prints the subscription you chose. Every later command runs from this folder in PowerShell 7 (`pwsh`).

### 2. Deploy

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral
```

Example output (names, times, quota and the sandbox ID differ in your deployment):

```text
[17:10:58] 1/7 preflight: Azure CLI, sign-in, providers, sandbox groups, models and quota, Python
   subscription <subscription name> (<subscription ID>)
   deploying account <your account> (User)
   sandbox groups (Microsoft.App/sandboxGroups) are offered in swedencentral
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 1000K tokens/min free, 200K needed
   gpt-4.1-mini 2025-04-14 Global Standard in swedencentral: 14597K tokens/min free, 20K needed
[17:12:22] 2/7 Python environment for tools/
   creating it (first run only)
   ~/.copilot-harness-sandbox/rg-harness-sandbox/venv
[17:14:10] 3/7 resource group rg-harness-sandbox
   created in swedencentral
[17:14:28] 4/7 Azure resources (infra/main.bicep): Foundry resource and models, sandbox group with a managed identity, roles
   Foundry resource harnesssbx-ai-<hash> with gpt-5.5 and gpt-4.1-mini; sandbox group harnesssbx-sandboxes
[17:15:55] 5/7 sandbox: create it, upload app/, install the packages and the Copilot runtime
   sandbox <sandbox id>: Running after 5.37 s (disk ubuntu, cpu 1000m, memory 2048Mi, auto-suspend after 3600 s idle)
   checks.py: 12570 bytes uploaded, SHA-256 equal inside the sandbox: True
   graph.py: 3783 bytes uploaded, SHA-256 equal inside the sandbox: True
   harness.py: 15082 bytes uploaded, SHA-256 equal inside the sandbox: True
   policy.py: 1963 bytes uploaded, SHA-256 equal inside the sandbox: True
   run_once.py: 5330 bytes uploaded, SHA-256 equal inside the sandbox: True
   serve.py: 4407 bytes uploaded, SHA-256 equal inside the sandbox: True
   requirements.txt: 147 bytes uploaded, SHA-256 equal inside the sandbox: True
   app/: 7 files, 7 uploaded, 0 unchanged
   pip: exit 0 in 5 s: pip 26.3 from /root/venv/lib/python3.14/site-packages/pip (python 3.14)
   packages: exit 0 in 18 s: microsoft-copilot-sdk==2.0.1 langgraph==1.2.24 langchain-core==1.8.4 langchain-openai==1.8.5 azure-identity==1.27.0 httpx==0.28.1 pydantic==2.14.4
   runtime: exit 0 in 9 s: PING=OK sdk=2.0.1 message='pong: hello' in 4.0 s
[17:16:56] 6/7 egress policy: default Deny; allowed are the model endpoint and api.frankfurter.dev
   default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], traffic inspection Full, enforcement Enforced
[17:17:03] 7/7 first model call from inside the sandbox with the managed identity (gpt-5.5)
   answer 'OK' in 1.43 s: 1 model call(s) to gpt-5.5, 10574 input tokens; token from the managed identity in 0.77 s

The harness and the LangGraph agent are installed in one sandbox, and its egress is locked
  Sandbox   <sandbox id> in group harnesssbx-sandboxes (swedencentral)
  Models    https://harnesssbx-ai-<hash>.openai.azure.com: gpt-5.5 for the harness, gpt-4.1-mini for the LangGraph agent
  Egress    default Deny; allowed: harnesssbx-ai-<hash>.openai.azure.com, api.frankfurter.dev
  Check     ./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
  Ask       ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Convert EUR 5,000 into JPY at the latest ECB reference rate."
  Remove    ./infra/down.ps1 -ResourceGroup rg-harness-sandbox
  The sandbox suspends itself after 3600 s without activity; the models bill per token.
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/up-20261201-171058.json (PASS)
```

What exists afterwards:

| Resource | Name | What it is for |
|---|---|---|
| Foundry resource | `harnesssbx-ai-<hash>` | the two model deployments; keys switched off |
| Model deployment | `gpt-5.5`, Global Standard, 200K tokens per minute | the harness's model |
| Model deployment | `gpt-4.1-mini`, Global Standard, 20K tokens per minute | FX Desk's model |
| Sandbox group | `harnesssbx-sandboxes`, with a system-assigned managed identity | holds the sandbox; its identity has the role Foundry User on the Foundry resource |
| Role assignment | Container Apps SandboxGroup Data Owner for you on the sandbox group | lets the scripts create and operate the sandbox |
| Sandbox | one, with an ID the platform chooses | 1 core, 2 GiB, disk image `ubuntu`; suspends itself after 3,600 s without activity |

In the sandbox: `/root/app` (the files of `app/`), `/root/venv` (Python environment with the pinned packages), `/root/harness` (the Copilot runtime's own folder and the workspace folders), `/root/out` (records of turns). On your machine `up.ps1` writes to `~/.copilot-harness-sandbox/rg-harness-sandbox/`, never into the repository:

| File or folder in the state folder | What it holds |
|---|---|
| `outputs.json` | names and endpoint of the deployment; the other scripts read it |
| `sandbox.json` | the sandbox ID |
| `up-<time>.json`, `verify-<time>.json`, `down-<time>.json` | a receipt of each script: status and steps or checks |
| `verify-checks-<time>.json`, `records/`, `turns/` | the checks with the full record of each turn |
| `logs/` | output of every step that ran inside the sandbox |
| `venv/` | Python environment for `tools/` |
| `az-stderr.txt` | warnings and errors of the last Azure CLI call. Bicep CLI 0.49.2 warns there (BCP187) that it does not know the `identity` property of the sandbox group; the deployment creates the identity all the same |

Run `up.ps1` again with the same resource group at any time: the resources and the sandbox are kept, changed files of `app/` are uploaded, the packages are installed again only when `app/requirements.txt` changed, and the egress policy is set again.

| Parameter of `up.ps1` | Default | Meaning |
|---|---|---|
| `-ResourceGroup` | required | resource group to create or reuse; also the name of the state folder |
| `-Location` | `swedencentral` | region of every resource |
| `-Subscription` | the Azure CLI's current subscription | subscription name or ID |
| `-NamePrefix` | `harnesssbx` | prefix of the resource names, 3 to 10 lowercase letters and digits |
| `-HarnessModel`, `-HarnessModelVersion`, `-HarnessCapacity` | `gpt-5.5`, `2026-04-24`, `200` | the harness's model deployment; capacity in thousands of tokens per minute |
| `-AgentModel`, `-AgentModelVersion`, `-AgentCapacity` | `gpt-4.1-mini`, `2025-04-14`, `20` | FX Desk's model deployment |
| `-AllowHost` | `api.frankfurter.dev` | hosts the sandbox may reach besides the model endpoint |
| `-SandboxCpu`, `-SandboxMemory` | `1000m`, `2048Mi` | size of the sandbox |
| `-AutoSuspendSeconds` | `3600` | idle time after which the platform suspends the sandbox |
| `-Python` | `python` on Windows, `python3` elsewhere | Python 3.13 or later for `tools/` |
| `-StateDir` | `~/.copilot-harness-sandbox/<resource group>` | where the state folder is |

### 3. Check it

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

Example output:

```text
sandbox group harnesssbx-sandboxes in rg-harness-sandbox (swedencentral)
PASS sandbox is running: state Running
PASS no port of the sandbox is open: 0 open port(s)
PASS egress policy: default Deny, only the model endpoint and the listed hosts allowed: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], traffic inspection Full, enforcement Enforced
PASS a host that is not on the list is refused from inside the sandbox: https://example.com -> HTTP 403
PASS the rates API answers from inside the sandbox: https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD -> HTTP 200
PASS the model endpoint is reachable from inside and refuses a call without a token: https://harnesssbx-ai-<hash>.openai.azure.com/openai/v1/models -> HTTP 401
one harness turn inside the sandbox (default question)
PASS turn completed without an error: 12.05 s, 4 model call(s), 43711 input and 362 output tokens
PASS harness called FX Desk through the in-process tool: 1 tool call(s) taking 3.0 s; 1 graph run(s) taking 2991 ms inside LangGraph
PASS FX Desk answered with a rate date: dates in FX Desk's answer: ['2026-11-30']
PASS the LangGraph graph ran its own rate tool: 3 log record(s) of convert_amount, get_reference_rates; last: tool get_reference_rates base=EUR quotes=['USD', 'CNY'] date=2026-11-30 -> {'CNY': 7.2472, 'USD': 1.0894}
PASS file written in the workspace with USD and CNY rows: exists True, header ok True, rows ['CNY', 'USD']
PASS every rate, amount and date in the file comes from FX Desk's answer: all found
PASS file printed with the shell: 1 shell call(s) whose output shows both rows: cat mdf_fx.csv
PASS answer states the rate date and the source: dates ['2026-11-30']
VERIFY=PASS checks=14 file=~/.copilot-harness-sandbox/rg-harness-sandbox/verify-checks-20261201-171900.json
receipt: ~/.copilot-harness-sandbox/rg-harness-sandbox/verify-20261201-171900.json (PASS, 14 checks)
```

The script exits with 0 only when every check passes, and writes `verify-<time>.json` to the state folder. `-Full` adds the blocked request of [Result 4](#result-4-two-layers-stop-a-request-to-another-host) and the conversation of [Result 5](#result-5-the-conversation-goes-on-after-a-stop-and-a-resume), 23 checks in all; it stops and resumes the sandbox and starts a new conversation:

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox -Full
```

### 4. Use it

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "And the same amount into GBP? Use FX Desk again."
```

Example output, with a third question in Chinese:

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask --new "Convert EUR 5,000 into JPY at the latest ECB reference rate."
turn 1 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): a new conversation (--new)
EUR 5,000 = **JPY 869,550.00**.

Rate date: **2026-11-30**. Source: **European Central Bank reference rate**.
5.01 s, 2 model call(s), 21234 input and 77 output tokens; tools: ask_fx_desk 1.79 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "And the same amount into GBP? Use FX Desk again."
turn 2 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): the conversation continues
EUR 5,000 = **GBP 4,174.50**.

Rate date: **2026-11-30**. Source: **European Central Bank reference rate**.
4.36 s, 2 model call(s), 21588 input and 76 output tokens; tools: ask_fx_desk 1.68 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "不要调用任何工具：我前两次分别换成了哪两种货币？各是多少？"
turn 3 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): the conversation continues
前两次分别是：

- **日元（JPY）**：JPY 869,550.00
- **英镑（GBP）**：GBP 4,174.50
1.44 s, 1 model call(s), 10935 input and 44 output tokens; tools: none
```

`ask --new` starts a new conversation; each further `ask` is one more turn of it, and the first line of the output says whether the conversation continues. The full record of each turn (tool calls, tokens, permission requests) is saved under `turns/` in the state folder. Files the agent writes during the conversation stay in the sandbox, in `/root/harness/ws_service`; the record holds what the agent printed. `tools/sbx.py` has no command that downloads a file: its function `run_harness` shows how to read one from the sandbox with the sandbox SDK (`read_file`). A question may be in another language; the third one above asks in Chinese, without a tool call, which two currencies the first two questions converted into, and is answered in Chinese. Other commands:

```powershell
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status    # sandbox state, open ports, egress policy, conversation process
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox egress    # hosts in the egress decision log, allowed and denied
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop      # suspend now; compute billing stops
./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox resume    # or just ask: a question resumes the sandbox
```

Example output of `stop`, of `status` while the sandbox is stopped, and of the next question, which resumes the sandbox and continues the conversation:

```text
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox stop
sandbox <sandbox id>: Running -> Stopped in 9.8 s
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox status
sandbox <sandbox id>: Stopped; lifecycle {"autoSuspendPolicy": {"enabled": true, "interval": 3600, "mode": "Memory"}}
open ports: none
egress: default Deny, allowed ['harnesssbx-ai-<hash>.openai.azure.com', 'api.frankfurter.dev'], enforcement Enforced
conversation service: not checked while the sandbox is not running (a check would resume it)
PS> ./tools/sbx.ps1 -ResourceGroup rg-harness-sandbox ask "Without calling any tool: how many questions have I asked you so far in this conversation?"
turn 4 of the conversation in process 943 (started 2026-12-01T09:21:58+00:00): the conversation continues
You’ve asked **4** questions so far in this conversation.
1.41 s, 1 model call(s), 11029 input and 17 output tokens; tools: none
```

### 5. Change it: your own graph, other hosts, other models

- **Your own LangGraph agent.** Replace [`app/graph.py`](app/graph.py) and keep the function `build_graph(model)`, which returns a compiled graph that takes `{"messages": [...]}`. Adjust the tool's name and description and the harness's instructions in [`app/harness.py`](app/harness.py), the tool list in [`app/policy.py`](app/policy.py), and add packages to `app/requirements.txt`.
- **Other hosts.** Hosts your graph's tools call go into `-AllowHost`, for example `-AllowHost api.frankfurter.dev, api.contoso.com`.
- **Other models.** `-HarnessModel` and `-AgentModel` with their versions. Only the two defaults were tested.

Then run step 2 again with the same resource group, and step 3:

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-sandbox -Location swedencentral -AllowHost api.frankfurter.dev, api.contoso.com
./infra/verify.ps1 -ResourceGroup rg-harness-sandbox
```

`up.ps1` keeps the sandbox, uploads the changed files (which ends the running conversation), installs again when the requirements changed, and sets the policy to the new host list. The checks of `verify.ps1` on the turn belong to FX Desk's question and file; with your own graph, change `app/checks.py` and the default question in `app/run_once.py` accordingly.

### 6. Remove it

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

Without `-Preview` the script asks you to type the resource group's name, deletes the group with the sandbox in it, purges the soft-deleted Foundry resource so that its name and quota are free again, checks that nothing is left and writes `down-<time>.json`. The receipts and logs in the state folder stay.

| You want to | Read |
|---|---|
| know what each script and each check does, and what the tests do not prove | [docs/TESTING.md](docs/TESTING.md) |
| see where the figures and the rates come from, and what is Microsoft's | [NOTICE.md](NOTICE.md), [images/SOURCES.json](images/SOURCES.json) |
| see the values quoted on this page as data | [results/showcase_run.json](results/showcase_run.json) |
| connect a LangGraph agent to a harness that Microsoft Foundry runs | [Foundry-Copilot-Harness-LangGraph-A2A](../Foundry-Copilot-Harness-LangGraph-A2A/) |

| Directory or file | What it holds |
|---|---|
| `infra/` | `main.bicep` (every Azure resource), `up.ps1` (deploy), `verify.ps1` (check), `down.ps1` (remove) |
| `app/` | what runs in the sandbox: `harness.py` (harness session and the tool `ask_fx_desk`), `graph.py` (FX Desk), `policy.py` (permission rules), `serve.py` (one conversation), `run_once.py` (one question), `checks.py` (the checks), `requirements.txt` |
| `tools/` | `sbx.py` and `sbx.ps1`, the controller on your machine; `requirements.txt` |
| `tests/` | offline tests and the saved records they use (`tests/data/`) |
| `docs/` | `TESTING.md`, `TESTING_CN.md` |
| `results/` | `showcase_run.json`: the values quoted on this page |
| `images/` | Microsoft's slide, the architecture diagram in both languages, `SOURCES.json` |
| `NOTICE.md` | sources, ownership and licenses |
