# Foundry Copilot Harness Calls a LangGraph Agent over A2A: Deploy, Connect, Check

[![Harness](https://img.shields.io/badge/Foundry-Microsoft%20Copilot%20harness%20%28preview%29%20%C2%B7%20gpt--5.5-0078D4)](#purpose)
[![A2A](https://img.shields.io/badge/A2A-1.0%20JSON--RPC%20%C2%B7%20bearer%20key-0078D4)](#how-a-call-moves)
[![Agent](https://img.shields.io/badge/agent-LangGraph%201.2%20on%20Azure%20Container%20Apps-0078D4)](#purpose)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-16%20unittest%20%C2%B7%2014%20pytest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

Many teams already run agents written with open-source frameworks such as LangGraph. Microsoft Foundry's prompt agents can now run on the Microsoft Copilot harness, in public preview and presented at Ignite 2026: Microsoft runs the agent loop, and the agent gets a shell, files and skills in a sandbox that Microsoft manages. A team that wants this harness for its main agent asks five questions:

1. Can a Copilot harness agent call an external LangGraph agent without moving it into Foundry, and how is the A2A connection attached and protected?
2. When a turn needs both exchange rates and workspace files, does the harness get the rates from FX Desk and use its own file and shell tools for the rest?
3. How much of a turn's time does the A2A call take compared with the harness's own model calls and FX Desk's graph run?
4. What message does the harness actually send to the external agent over A2A?
5. How can you verify from both sides that the harness really called FX Desk and used what it returned?

It can, through the Agent2Agent (A2A) protocol. The LangGraph agent keeps its code and gets an A2A 1.0 endpoint; the Foundry project gets a RemoteA2A connection that holds the endpoint's address and key; the harness agent gets the A2A tool. Here the LangGraph agent is **FX Desk**, a small currency agent that converts amounts at the European Central Bank's daily reference rates. Asked about a budget in euros, the harness agent gets the rates from FX Desk, then writes a CSV file and prints it with its own tools. [Results](#results) shows such a turn in the Foundry portal; [Steps](#steps) deploys and checks the whole setup in your subscription, one script per step.

<img src="images/official_techcommunity_a2a_architecture2.png" width="900" alt="Microsoft Foundry Blog diagram, Architecture 2: a calling agent in Microsoft Foundry uses the A2A Tool, which goes through a RemoteA2A project connection to an A2A endpoint. The target is either another Foundry agent (Option A) or an external agent (Option B).">

What the figure shows: how a Foundry agent calls another agent through the A2A Tool, read from left to right along the blue request arrows. The user asks the Foundry calling agent, which calls the A2A Tool; the tool invokes a remote A2A endpoint, and the endpoint routes the request to the target agent: another Foundry agent (Option A) or an external agent (Option B), each with its own tools, data sources and model deployments. The green arrows carry the answer back the same way. The RemoteA2A project connection at the top stores the endpoint and its authentication; the dashed line marks it as configuration that the A2A Tool reads, not a step of the call. It is Microsoft's figure, from the Microsoft Foundry Blog post [A2A Endpoints and A2A Tool in Microsoft Foundry agents](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/a2a-endpoints-and-a2a-tool-in-microsoft-foundry-agents/4557115).

How Microsoft draws this pattern: Architecture 2, "Foundry agent calls another agent using the A2A Tool", of the Microsoft Foundry Blog post [A2A Endpoints and A2A Tool in Microsoft Foundry agents](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/a2a-endpoints-and-a2a-tool-in-microsoft-foundry-agents/4557115), shown whole and unchanged. This repository builds Option B, an agent that runs outside Foundry:

| Box in Microsoft's figure | In this repository | Set up as |
|---|---|---|
| Foundry calling agent | prompt agent `fx-harness` on the Microsoft Copilot harness | model `gpt-5.5`, Global Standard; instructions in [`tools/harness.py`](tools/harness.py) |
| A2A Tool | the A2A tool in the agent's definition | A2A version 1.0, project connection `fxdesk-a2a` |
| RemoteA2A project connection | connection `fxdesk-a2a` of the Foundry project | target: the container app's HTTPS address; key-based authentication, header `Authorization: Bearer <key>` |
| A2A endpoint | [`agent/server.py`](agent/server.py) in the container app `harnessa2a-fxdesk` | a2a-sdk 1.3.1, JSON-RPC, A2A 1.0; the agent card is public, every other path needs the key |
| Target agent, Option B: external agent | [`agent/graph.py`](agent/graph.py), LangGraph FX Desk | langgraph 1.2.24, a `StateGraph` with two tools; model `gpt-4.1-mini`, reached with the container app's managed identity |

The server follows the Agent42 sample of Microsoft's Ignite 2026 lab [LAB667](https://github.com/microsoft/ignite26-LAB667/tree/56c0a42cabdb53b16c52947ea515cc48ff4dfaf9): the a2a-sdk route factories, a public agent card, a bearer key on every other path, Azure Container Apps. FX Desk replaces Agent42's Microsoft Agent Framework code with a LangGraph graph. The connection is the key-based kind in Learn's [Connect to an A2A agent endpoint](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/agent-to-agent), declared in `infra/main.bicep`.

| Deliverable | Where | Use it to |
|---|---|---|
| Deployment automation | `infra/`: `main.bicep`, `up.ps1`, `verify.ps1`, `down.ps1` | create every Azure resource, build and run FX Desk, create the harness agent with the A2A tool; check the whole path from your machine; remove everything |
| LangGraph agent with an A2A endpoint | `agent/`: `graph.py`, `server.py`, `Dockerfile` | FX Desk itself; replace `graph.py` with your own graph to put your agent behind the same endpoint ([step 6](#6-optional-put-your-own-langgraph-agent-behind-the-endpoint)) |
| Harness agent tool | `tools/harness.py` | create the harness agent, ask it a question through the agent endpoint, check its answer against the A2A call and the container's log |
| Tests | `tests/` | check the A2A server and the answer checks offline; [docs/TESTING.md](docs/TESTING.md) says what each test checks |

Four things to know before you start:

- Recorded on 2026-11-30 in Sweden Central (Azure CLI 2.93.0, PowerShell 7.7.0, Python 3.13, a2a-sdk 1.3.1, langgraph 1.2.24): as of that date, the Microsoft Copilot harness and the `RemoteA2A` connection API (`2025-04-01-preview`) are preview features. The container app bills while its 1 replica runs; model tokens and the harness sandbox bill as used.
- FX Desk is a demonstration agent. Its rates come from the public Frankfurter API, which republishes the ECB reference rates once per working day; do not use them for trading or accounting.
- The A2A endpoint is protected by one static key, stored in the Foundry connection and in the container app's secrets. There is no per-user identity: whoever holds the key can call FX Desk.
- It is not a performance test. The times under Results are of single turns; they show where the time of a turn goes, not what to expect under load.

| Responsibility | Microsoft Foundry | This repository | You |
|---|---|---|---|
| Harness agent | runs the harness loop, the sandbox, the built-in tools and gpt-5.5; calls the A2A tool | the agent's definition (`tools/harness.py`) | quota for gpt-5.5; the tokens are billed |
| A2A call | fetches the agent card, sends the message with the key from the connection | the connection (`infra/main.bicep`) and the key (`infra/up.ps1`) | keep the key secret |
| LangGraph agent | — | the code, the image, the container app and its managed identity | what the agent does and returns; the container app is billed while it runs |

### How a call moves

1. You ask the harness agent a question: in the Playground of the Foundry portal, or through the agent endpoint with a conversation, which Learn requires for harness agents (`tools/harness.py ask` does this).
2. gpt-5.5, in the harness, decides to use the A2A tool and writes a message for FX Desk. It does not pass your question on as it is ([Result 4](#result-4-the-harness-writes-its-own-message-for-fx-desk)).
3. Foundry fetches FX Desk's agent card from `/.well-known/agent-card.json`, which needs no key, then sends the message as a JSON-RPC `SendMessage` request with the header `A2A-Version: 1.0` and the connection's key in `Authorization: Bearer <key>`.
4. `agent/server.py` checks the key (HTTP 401 without it), runs the LangGraph graph once with the A2A `contextId` as the graph's `thread_id`, and writes an `a2a_call` record to the container's log.
5. The graph calls gpt-4.1-mini with the container app's managed identity. The model calls the tool `get_reference_rates` or `convert_amount`, which reads the ECB reference rates from the Frankfurter API.
6. FX Desk's answer goes back as an A2A message. The harness receives it as the A2A tool's output and goes on with its own tools: `apply_patch` writes `mdf_fx.csv`, the shell prints it, and the model writes the answer.

The key is the only secret. `up.ps1` generates it and stores it as a container app secret, in the connection's credentials and in your state directory; every model call, by FX Desk and by `tools/harness.py`, signs in with Microsoft Entra ID.

### Terms used on this page

| Term | Meaning here |
|---|---|
| A2A (Agent2Agent) | an open protocol for one agent to call another: an agent card describes the agent, and messages travel over JSON-RPC. This repository uses version 1.0 |
| Agent card | the JSON document at `/.well-known/agent-card.json`: name, description, skills, address and protocol version of the agent |
| Microsoft Copilot harness | an optional runtime for Foundry prompt agents, in public preview: Microsoft runs the agent loop and a sandbox per conversation with five built-in tools: read files, write files, shell, web fetch and subagents ([Learn](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-tools-skills-copilot-harness)) |
| A2A tool | a tool type of Foundry agents that calls an A2A endpoint through a project connection |
| RemoteA2A connection | a connection of a Foundry project in the category `RemoteA2A`: the endpoint's address and how to authenticate to it |
| LangGraph | an open-source library for agents built as graphs; FX Desk is a `StateGraph` with a model node and a tool node |
| `contextId`, `thread_id` | A2A's identifier of a conversation; LangGraph's key for the state of one conversation. FX Desk uses the first as the second |
| Managed identity | an identity Azure gives the container app; it obtains Microsoft Entra tokens for gpt-4.1-mini, so FX Desk stores no model key |
| Bicep | Azure's language for declaring resources; `infra/main.bicep` lists every resource |

## Results

Once [steps 2 and 3](#steps) have run, the harness agent in your Foundry project has the A2A tool, its answers carry FX Desk's rates, and its trace shows the A2A call as one step. The pictures are of the Microsoft Foundry portal during one Playground turn of `fx-harness`. The question was asked in Chinese; it is the default question of `verify.ps1`:

> Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and the source.

Five results:

1. [The harness agent lists the A2A connection among its tools](#result-1-the-harness-agent-lists-the-a2a-connection-among-its-tools): version 1 with 1 A2A tool (`fxdesk-a2a`, A2A 1.0).
2. [The answer is built on FX Desk's rates; the file and the shell are the harness's own tools](#result-2-the-answer-is-built-on-fx-desks-rates-the-file-and-the-shell-are-the-harnesss-own-tools): USD 1.0957 and 1,314,840.00, CNY 7.2912 and 8,749,440.00, rate date 2026-11-27.
3. [The A2A call is one step of the turn](#result-3-the-a2a-call-is-one-step-of-the-turn): 2.47 s of 17.84 s, of which FX Desk itself took 2,214 ms.
4. [The harness writes its own message for FX Desk](#result-4-the-harness-writes-its-own-message-for-fx-desk) instead of passing the question on (1 rates-only `SendMessage` call; the harness keeps the file and shell steps).
5. [Both sides record the same call](#result-5-both-sides-record-the-same-call): one `contextId` in Foundry's trace and in FX Desk's log (2,214 ms in the portal turn; 2,762 ms in the `verify.ps1` turn).

Where they come from: the screenshots and trace numbers come from one Playground turn of `fx-harness` in the Microsoft Foundry portal on 2026-11-30 (Sweden Central, captured between 15:23 and 15:50 UTC+8); the JSON `mcp_call` item, token usage (60,355 input, 54,272 cached, 675 output) and check output come from a fresh `infra/verify.ps1` run on 2026-11-30 at 19:18 UTC+8 against a new deployment of `infra/up.ps1`. Every quoted value and its source is recorded in [`results/showcase_run.json`](results/showcase_run.json); image provenance and crop boxes are in [`images/SOURCES.json`](images/SOURCES.json); code attribution and licenses are in [`NOTICE.md`](NOTICE.md); script and offline test coverage is in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: the harness agent lists the A2A connection among its tools

<img src="images/ui_harness_agent_tools.png" width="640" alt="Foundry portal, agent fx-harness, version 1, Tools section. Two rows are boxed in red: the harness's built-in tool, and fxdesk-a2a of the type Agent2agent (A2A).">

Foundry portal, **Build > Agents > fx-harness**, version 1, the **Tools** section. The upper red box is the harness's built-in tools, on by default; the lower one is the A2A tool, listed with the name of its connection, `fxdesk-a2a`, and the type **Agent2agent (A2A)**. Nothing else is configured on the harness side. Step 7 of `up.ps1` creates the agent with [`tools/harness.py`](tools/harness.py) `create`:

```python
conn = project.connections.get(a.connection)
tool = A2ATool(a2a_version=A2AProtocolVersion.V1_0, project_connection_id=conn.id)
definition = PromptAgentDefinition(model=a.model, instructions=INSTRUCTIONS, tools=[tool], harness=MicrosoftCopilotHarness())
agent = project.agents.create_version(agent_name=a.agent, definition=definition)
```

### Result 2: the answer is built on FX Desk's rates; the file and the shell are the harness's own tools

<img src="images/ui_playground_answer.png" width="900" alt="Foundry portal, Playground of fx-harness. The answer, in Chinese, says that /home/session/workspace/outputs/mdf_fx.csv was created and printed, shows the CSV with the header currency,rate,amount,rate_date and the rows USD,1.0957,1314840.00,2026-11-27 and CNY,7.2912,8749440.00,2026-11-27, and gives the rate date 2026-11-27 and the source European Central Bank. Boxed in red under the answer: gpt-5.5, 14s, 48240t, managed_tools, apply_patch, shell_call.">

The Playground's answer, in Chinese: the file `/home/session/workspace/outputs/mdf_fx.csv` was created and printed, then the file itself, the rate date and the source, the European Central Bank. Under the answer the portal lists, boxed in red, the model (gpt-5.5), 14s, 48240t and the steps of the turn: `managed_tools`, `apply_patch` and `shell_call`.

The rows of `mdf_fx.csv` in that answer:

| Currency (column `currency`) | ECB reference rate, units per EUR (column `rate`) | EUR 1,200,000 converted (column `amount`) | Rate date (column `rate_date`) |
|---|---|---|---|
| USD | 1.0957 | 1,314,840.00 | 2026-11-27 |
| CNY | 7.2912 | 8,749,440.00 | 2026-11-27 |

What to look at:

- **The numbers come from FX Desk.** The same rates, amounts and date are in FX Desk's A2A answer and in its log ([Result 5](#result-5-both-sides-record-the-same-call)); 1,200,000 × 1.0957 = 1,314,840.00 and 1,200,000 × 7.2912 = 8,749,440.00. For every turn it sends, `verify.ps1` checks that each rate, amount and date in the printed file appears in FX Desk's answer.
- **`managed_tools` is the A2A call.** The portal lists the A2A tool under that label, the same `server_label` the agent endpoint gives the call ([Result 4](#result-4-the-harness-writes-its-own-message-for-fx-desk)). `apply_patch` and `shell_call` are the harness's built-in file and shell tools, which run in the conversation's sandbox.

### Result 3: the A2A call is one step of the turn

<img src="images/ui_trace_spans.png" width="900" alt="Foundry portal, the trace of the same turn in the Trajectories view: a list of spans with their durations. The span execute_tool managed_tools-fxdesk-a2a___SendMessage, 2.47 s, is boxed in red; above it the first chat call to gpt-5.5, below it apply_patch and bash between further chat calls.">

The **Traces** button under the answer opens the turn's trace. In the Trajectories view the A2A call is the span `execute_tool managed_tools-fxdesk-a2a___SendMessage` (red box), after the first gpt-5.5 call. The trace has 16 spans, among them 4 model calls and 4 tool calls:

| Span of the turn, in order | What it is | Duration |
|---|---|---|
| `session.provisioning` | the conversation's sandbox | 140 ms |
| chat gpt-5.5 | model call 1: decides to ask FX Desk | 5.46 s |
| `execute_tool managed_tools-fxdesk-a2a___SendMessage` | the A2A call to FX Desk | 2.47 s |
| chat gpt-5.5 | model call 2 | 3.17 s |
| `apply_patch` | writes `mdf_fx.csv` | 13 ms |
| chat gpt-5.5 | model call 3 | 1.93 s |
| `bash` | prints the file | 50 ms |
| chat gpt-5.5 | model call 4: writes the answer | 2.62 s |
| `task_complete` | ends the turn | 7 ms |
| root span | the whole turn | 17.84 s |

What to look at:

- **The model takes most of the turn**: the four gpt-5.5 calls add up to 13.18 s of the 17.84 s.
- **The A2A hop itself adds little.** FX Desk's log gives 2,214 ms for its graph run on the same call, which includes its own gpt-4.1-mini calls and the rates API. Foundry's span lasts 2.47 s, so about 256 ms went to the network, the A2A server and Foundry's side of the call; the trace does not break it down further.
- **The two time labels are different measurements.** The Playground shows 14s under the answer, the trace's root span 17.84 s; the portal does not say what its 14s covers. The token label under the answer, 48240t, is the trace's 48.2K tokens.
- **Tokens per turn.** A `verify.ps1` turn of the same question in English used 60,355 input tokens, 54,272 of them from the prompt cache, and 675 output tokens, as the response's `usage` reports them ([step 3](#3-check-it)).

### Result 4: the harness writes its own message for FX Desk

<img src="images/ui_trace_a2a_input.png" width="640" alt="Foundry portal, the A2A span opened in the trace: at the top its name execute_tool managed_tools-fxdesk-a2a___SendMessage and 2.47 s, boxed in red; below, its Input, the message the harness sent to FX Desk in Chinese, boxed in red.">

The A2A span opened: its name and duration at the top, and its **Input**, the message the harness sent to FX Desk, in Chinese. In English: "Use the latest ECB daily reference rates to convert EUR 1,200,000 into USD and CNY. Return each currency's rate, converted amount, rate date and source." The question also asked for a file and the shell; the harness kept that work and sent FX Desk only the rates question. An agent behind the A2A tool receives what the harness model writes, which can differ from the user's words.

The agent endpoint returns the same call as one item of the response's `output`. From a turn sent by `verify.ps1` with the default question in English, IDs left out:

```json
{
  "type": "mcp_call",
  "server_label": "managed_tools",
  "name": "fxdesk-a2a___SendMessage",
  "status": "completed",
  "arguments": "{\"message\":{\"parts\":[{\"kind\":\"text\",\"text\":\"Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates and convert the amount into USD and CNY. Please return the EUR/USD and EUR/CNY reference rates, converted USD and CNY amounts, the rate date, and the source.\"}]}}",
  "output": "[{\"text\":\"The latest ECB reference rates on 2026-11-27 are EUR/USD 1.0957 and EUR/CNY 7.2912.  \\nConverted amounts for EUR 1,200,000 are USD 1,314,840.00 and CNY 8,749,440.00.  \\nSource: European Central Bank reference rates.\",\"type\":\"text\"}]"
}
```

`tools/harness.py` finds the call by its name, `<connection>___SendMessage`, reads the message from `arguments` and FX Desk's answer from `output`, and checks the printed file against that answer.

### Result 5: both sides record the same call

The A2A span's **Output** in the trace is FX Desk's A2A message with the `contextId` `a32fb044-…` (identifiers are shortened on this page). The container's log holds the record `server.py` wrote for the same call, shortened:

```text
2026-11-30 07:30:40,430 INFO fxdesk a2a_call {"method": "POST", "path": "/", "user_agent": "", "a2a_version": "1.0",
  "traceparent": "00-<trace id>-<span id>-01", "context_id": "a32fb044-…",
  "query": "请使用最新的欧洲央行每日参考汇率，将 EUR 1,200,000 换算成 USD 和 CNY。请返回每个币种的汇率、换算金额、汇率日期和来源。",
  "tool_calls": [{"name": "get_reference_rates", "args": {"base": "EUR", "quotes": ["USD", "CNY"]}},
                 {"name": "convert_amount", "args": {"amount": 1200000, "base": "EUR", "quotes": ["USD", "CNY"]}}],
  "answer": "根据2026-11-27的欧洲央行每日参考汇率（来源：European Central Bank）：\nEUR兑USD汇率为1.0957，1200000 EUR可兑换1314840.00 USD；\nEUR兑CNY汇率为7.2912，1200000 EUR可兑换8749440.00 CNY。",
  "elapsed_ms": 2214}
```

What to look at:

- **The `contextId` joins the two sides.** Foundry's trace and FX Desk's log carry the same value, and FX Desk uses it as LangGraph's `thread_id`.
- **What Foundry sends.** The request carries `A2A-Version: 1.0`, a W3C `traceparent` and an empty User-Agent. In the same turn Foundry fetched the agent card three times before the message.
- **FX Desk used both of its tools**, `get_reference_rates` and then `convert_amount`, and its answer gives each rate and amount, the rate date and the source, as the harness asked.
- `verify.ps1` makes this check by script: it looks for the log record whose question and answer equal the A2A call's in the harness response.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests, step 1: `python -m unittest discover -s tests`, 16 tests | your machine, no Azure access; measured on Windows with Python 3.13.17 | under 1 second: 0.36 to 0.40 s per run, 3 runs on 8 December 2026 | no Azure charge |
| Deployment, step 2: `infra/up.ps1` in a new resource group | your machine → Azure, Sweden Central: a Foundry resource with gpt-5.5 and gpt-4.1-mini (Global Standard), a Basic container registry, a container app with 0.5 vCPU and 1 GiB | 13 minutes in one run (Steps table): the Azure resources about 6 (`up.ps1` steps 3 to 5), the harness agent with the Python environment of `tools/` about 5 (step 7) | no list price recorded; no VM. The container app bills from `up.ps1` step 5 on, while its replica runs |
| Check, step 3: `infra/verify.ps1` | your machine → the container app and the Foundry agent endpoint, Sweden Central | 1 minute (Steps table). In the run of 30 November 2026, 19:18 UTC+8: the direct call to FX Desk 6.9 s, the harness turn 15.9 s with 60,355 input and 675 output tokens | no list price recorded; the tokens of gpt-5.5 and gpt-4.1-mini bill per token |
| One harness turn in the Playground, the turn of Results 1 to 5, 30 November 2026 | Foundry portal, project in Sweden Central: the harness agent on gpt-5.5, FX Desk in the container app | 17.84 s for the whole turn (48.2K tokens), of which the A2A call 2.47 s and FX Desk's graph 2,214 ms | no list price recorded; the tokens and the harness sandbox bill as used |
| Removal, step 5: `infra/down.ps1` | your machine → Azure | not recorded: `down.ps1` was not run against a deployment | not recorded |

Where these come from: the offline tests were timed for this section on 8 December 2026. The deployment time and the 1 minute of the check are those of the [Steps](#steps) table, measured in one run in a new resource group in Sweden Central; its receipts stay in the state directory, outside the repository. The check's 6.9 s, 15.9 s and token counts are `verify_turn` in [`results/showcase_run.json`](results/showcase_run.json); the Playground turn's times are `portal_turn` in the same file and the trace in [`images/ui_trace_spans.png`](images/ui_trace_spans.png). [docs/TESTING.md](docs/TESTING.md#not-tested) lists `down.ps1` against a deployment as not tested. No cost is computed: the setup runs on no virtual machine, so the Linux pay-as-you-go VM prices of the Azure Retail Prices API (read 8 December 2026) do not apply, and this repository records no price for Azure Container Apps, Azure Container Registry, Log Analytics or the model tokens. The table leaves out the charges for storage, network, idle time, the container app's running time and the tokens.

## Steps

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Your machine | Get the code, run the offline tests, sign in to Azure | `git clone ...`, `python -m unittest discover -s tests -v`, `az login` | — |
| 2 | Your machine → Azure | Create every resource, build and run FX Desk, create the harness agent | `./infra/up.ps1 -ResourceGroup <name> -Location <region>` | 13 min |
| 3 | Your machine | Check the A2A endpoint and one harness turn | `./infra/verify.ps1 -ResourceGroup <name>` | 1 min |
| 4 | Foundry portal, or your machine | Ask the harness agent your own questions | Playground, or `tools/harness.py ask` | — |
| 5 | Your machine | Remove everything | `./infra/down.ps1 -ResourceGroup <name>` | — |
| 6 | Your machine, optional | Put your own LangGraph agent behind the endpoint | edit `agent/`, run `up.ps1` again | — |

The times are from one run in a new resource group in Sweden Central. Of the 13 minutes of step 2, the Azure resources took about 6 (`up.ps1` steps 3 to 5) and its step 7 about 5, most of it installing the Python packages of `tools/` through a slow package mirror; later runs reuse that environment.

**Prerequisites.**

- An Azure subscription in which you can create resource groups and assign roles: Owner, or Contributor plus Role Based Access Control Administrator. The template gives the container app's identity two roles and your own account the **Azure AI User** role on the Foundry resource.
- A region that offers the Microsoft Copilot harness and both models as Global Standard; the default is Sweden Central. Quota there: gpt-5.5 200K tokens per minute and gpt-4.1-mini 20K tokens per minute (`-HarnessCapacity`, `-AgentCapacity`). `up.ps1` checks that both models are offered and, where the subscription lists the quota, that enough is free, before it creates anything.
- The Azure CLI (tested with 2.93.0; Bicep is installed on first use), PowerShell 7.3 or later (tested with 7.7.0) and Python 3.10 or later for `tools/` (tested with 3.13). Docker is not needed: the image is built in Azure Container Registry. Tested on Windows 11; the scripts use no Windows-only command, but macOS and Linux were not tested.

### 1. Get the code and sign in

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Copilot-Harness-LangGraph-A2A
cd Agents/Foundry-Copilot-Harness-LangGraph-A2A
python -m unittest discover -s tests -v
az login
az account set --subscription <subscription name or id>
```

Expected: the offline test command needs no Azure access or extra packages and ends with:

```text
Ran 16 tests in <n>s

OK
```

For the full `pytest` suite (including the Starlette, a2a-sdk and LangGraph wiring tests in `tests/test_server.py`), see [`docs/TESTING.md`](docs/TESTING.md). After signing in, `az account show -o table` shows the subscription you want to deploy into.

### 2. Deploy

```powershell
./infra/up.ps1 -ResourceGroup rg-harness-a2a -Location swedencentral
```

Example output (names, times and the image tag differ in your deployment; the subscription line is left out):

```text
[19:05:11] 1/7 preflight: Azure CLI, sign-in, providers, models and quota, Python
   deploying account <you>@<tenant> (User)
   gpt-5.5 2026-04-24 Global Standard in swedencentral: 1600K tokens/min free, 200K needed
   gpt-4.1-mini Global Standard in swedencentral: quota not listed for this subscription; the deployment will tell
[19:06:39] 2/7 resource group rg-harness-a2a
   created in swedencentral
[19:06:53] 3/7 Azure resources (infra/main.bicep, pass 1): identity, registry, Foundry project and models, roles, Container Apps environment
   Foundry resource harnessa2a-ai-<hash>, project harness-a2a; registry harnessa2aacr<hash>
[19:09:48] 4/7 image of the LangGraph agent (az acr build of agent/)
   building fxdesk:<tag> in harnessa2aacr<hash> (about a minute; log in ~/.foundry-harness-a2a/rg-harness-a2a/)
[19:11:20] 5/7 container app and RemoteA2A connection (infra/main.bicep, pass 2)
   container app harnessa2a-fxdesk at https://harnessa2a-fxdesk.<env>.swedencentral.azurecontainerapps.io; connection fxdesk-a2a
[19:12:43] 6/7 A2A endpoint: agent card without a key, HTTP 401 for a message without the key
   agent card: LangGraph FX Desk, A2A 1.0 JSONRPC
   message without the key: HTTP 401
[19:12:46] 7/7 harness agent fx-harness (Microsoft Copilot harness, gpt-5.5, A2A tool fxdesk-a2a)
   Python environment for tools/ (first run only: a few minutes)
   agent fx-harness version 1

The LangGraph agent is running and the harness agent can call it
  A2A endpoint   https://harnessa2a-fxdesk.<env>.swedencentral.azurecontainerapps.io
  Foundry        project harness-a2a in harnessa2a-ai-<hash>, agent fx-harness
  Check          ./infra/verify.ps1 -ResourceGroup rg-harness-a2a
  Remove         ./infra/down.ps1 -ResourceGroup rg-harness-a2a
  The container app bills while it runs (one replica); the models bill per token.
receipt: ~/.foundry-harness-a2a/rg-harness-a2a/up-20261130-190511.json (PASS)
```

What it creates, all in the one resource group:

| Resource | Name | Why |
|---|---|---|
| Foundry resource (Azure AI Services) with a project and two model deployments | `harnessa2a-ai-<hash>`, project `harness-a2a`; `gpt-5.5` (version 2026-04-24, Global Standard), `gpt-4.1-mini` (2025-04-14, Global Standard) | the harness agent's model and FX Desk's model; Microsoft Entra sign-in only, local keys are disabled |
| RemoteA2A connection of the project | `fxdesk-a2a` | the A2A tool's target: the container app's address and the key |
| Harness agent | `fx-harness`, a new version on every run of `up.ps1` | the prompt agent on the Microsoft Copilot harness with the A2A tool |
| User-assigned managed identity and its roles | `harnessa2a-id`: **AcrPull** on the registry, **Cognitive Services OpenAI User** on the Foundry resource | lets the container app pull its image and call gpt-4.1-mini without a key |
| Your role | **Azure AI User** on the Foundry resource | lets `tools/harness.py` create and call the harness agent |
| Container registry | `harnessa2aacr<hash>`, Basic | holds FX Desk's image, built in Azure |
| Container Apps environment and Log Analytics workspace | `harnessa2a-env`, `harnessa2a-logs-<hash>` | run the container app and keep its logs |
| Container app | `harnessa2a-fxdesk`: 0.5 vCPU, 1 GiB, one replica, HTTPS ingress from the internet to port 8080 | FX Desk and its A2A endpoint |

`up.ps1` keeps its state in `~/.foundry-harness-a2a/<resource group>/`, outside the repository: `outputs.json` (addresses and names), `a2a-key.txt` (the A2A key), a Python environment for `tools/`, the image build log and a receipt of each run. Run it again with the same resource group to deploy a changed `agent/`; the key is kept. A failed step stops with its reason; fix it and run the same command again.

| Parameter | Default | Use it to |
|---|---|---|
| `-Location` | `swedencentral` | choose the region of every resource |
| `-HarnessModel`, `-HarnessModelVersion`, `-HarnessCapacity` | `gpt-5.5`, `2026-04-24`, `200` | set the harness agent's model and its capacity in thousands of tokens per minute |
| `-AgentModel`, `-AgentModelVersion`, `-AgentCapacity` | `gpt-4.1-mini`, `2025-04-14`, `20` | set FX Desk's model; it must support tool calling. Only gpt-4.1-mini was tested, and the model catalog lists this version as Legacy |
| `-AgentName` | `fx-harness` | name the harness agent |
| `-NamePrefix` | `harnessa2a` | change the prefix of the resource names |
| `-Subscription` | the current one | deploy into another subscription |
| `-Python` | `python` (`python3` on macOS and Linux) | choose the Python that builds the environment for `tools/` |

### 3. Check it

```powershell
./infra/verify.ps1 -ResourceGroup rg-harness-a2a
```

Example output (times, token counts and the day's rates differ; the streamed events of the harness turn are shortened to `...`):

~~~text
A2A endpoint https://harnessa2a-fxdesk.<env>.swedencentral.azurecontainerapps.io
PASS  agent card without a key: HTTP 200, A2A 1.0 JSONRPC
PASS  message without the key rejected: HTTP 401
PASS  message with the key answered: HTTP 200 in 6.9 s: EUR 1,200,000 converts to USD 1,314,840.00 and CNY 8,749,440.00 at the latest ECB reference rate. The rate date is 2026-11-27. Source: European Central Bank reference rate.
Harness agent fx-harness in project harness-a2a
conversation conv_<id>
question: Our market development fund (MDF) for Northwind is EUR 1,200,000. Get the latest ECB reference rates from FX Desk and convert the amount into USD and CNY. Then write mdf_fx.csv in the workspace with the columns currency,rate,amount,rate_date, print the file with the shell, and tell me the rate date and the source.
[   3.44 s] response.created
   ...
[   8.33 s] response.output_item.added  mcp_call fxdesk-a2a___SendMessage in_progress
   ...
[   8.33 s] response.output_item.done  mcp_call fxdesk-a2a___SendMessage completed
   ...
[  10.71 s] response.output_item.done  shell_call_output  completed
   ...
[  12.31 s] response.output_item.done  function_call apply_patch completed
   ...
[  13.58 s] response.output_item.done  shell_call_output  completed
   ...
[  15.90 s] response.completed
answer:
Created `/home/session/workspace/outputs/mdf_fx.csv` and printed it with the shell.

Rate date: **2026-11-27**
Source: **European Central Bank reference rates**

```csv
currency,rate,amount,rate_date
USD,1.0957,1314840.00,2026-11-27
CNY,7.2912,8749440.00,2026-11-27
```
{"status": "completed", "total_s": 15.9, "a2aCalls": 1, "usage": {"input_tokens": 60355, "input_tokens_details": {"cache_write_tokens": null, "cached_tokens": 54272, "cache_write_tokens_details": null}, "output_tokens": 675, "output_tokens_details": {"reasoning_tokens": 239}, "total_tokens": 61030}, "out": "~/.foundry-harness-a2a/rg-harness-a2a/harness-20261130-191804.json"}
PASS  harness agent answered through the Foundry agent endpoint: status completed in 15.9 s, 1 A2A call(s), 60355 input and 675 output tokens
PASS  harness response completed: status 'completed'
PASS  harness called FX Desk through the A2A tool: 1 of 1 call(s) completed: fxdesk-a2a___SendMessage
PASS  FX Desk answered with a rate date: dates in the A2A answer: ['2026-11-27']
PASS  file printed with USD and CNY rows: rows: ['CNY', 'USD']
PASS  every rate, amount and date in the file comes from the A2A answer: all found
PASS  the container logged the same A2A call: 2 a2a_call record(s) in the log, 1 with the same question and answer; context id <context id>, 2762 ms in LangGraph
receipt: ~/.foundry-harness-a2a/rg-harness-a2a/verify-20261130-191804.json (PASS)
~~~

The first three checks go to the container app's public address: the agent card without a key, a message without the key, and one message with the key straight to FX Desk. Then `tools/harness.py ask` sends the default question through the Foundry agent endpoint, and `tools/harness.py check` checks the saved response: the A2A call completed, FX Desk's answer has a rate date, the printed file has USD and CNY rows, each rate, amount and date in the file appears in FX Desk's answer, and FX Desk's log holds a record with the same question and answer. The A2A call's item arrives in the stream already completed, so the event times do not show how long the call took; the trace in the portal does ([Result 3](#result-3-the-a2a-call-is-one-step-of-the-turn)). The receipt `verify-<time>.json` goes next to the other state files, with the saved response and the container log beside it; the exit code is 0 when every check passes. Each run sends one harness turn and one direct FX Desk call, whose tokens are billed.

### 4. Use it

1. In the [Foundry portal](https://ai.azure.com), open the project `harness-a2a`, then **Build > Agents > fx-harness > Playground**, and ask a question that needs exchange rates. The **Traces** button under an answer opens its trace, as in [Result 3](#result-3-the-a2a-call-is-one-step-of-the-turn).
2. Or ask from a script, through the agent endpoint:

   ```powershell
   $o = Get-Content ~/.foundry-harness-a2a/rg-harness-a2a/outputs.json | ConvertFrom-Json
   & $o.python tools/harness.py ask --endpoint $o.projectEndpoint --agent $o.agentName --out answer.json `
     --question "What is GBP 75,000 in EUR and JPY at the latest ECB reference rate?"
   ```

3. FX Desk's side of every call is in its log: `az containerapp logs show -n harnessa2a-fxdesk -g rg-harness-a2a --type console --tail 50` lists one `a2a_call` record per A2A call.

The container app keeps one replica running and is billed while it runs. The model tokens and the harness's sandbox are billed by Microsoft Foundry as they are used.

### 5. Remove it

```powershell
./infra/down.ps1 -ResourceGroup rg-harness-a2a
```

It asks you to type the resource group's name (`-Yes` skips the question), deletes the group, purges the soft-deleted Foundry resource so that its name and its model quota are free again, checks that nothing is left and deletes the key file from the state directory; the receipts stay. The harness agent and the connection live in the Foundry project and go with it.

### 6. Optional: put your own LangGraph agent behind the endpoint

1. Replace `build_graph()` in [`agent/graph.py`](agent/graph.py) with your graph. `server.py` calls it with `{"messages": [HumanMessage(...)]}` and the A2A `contextId` as `thread_id`, and sends back the content of the last `AIMessage`; compile the graph with a checkpointer so that one `contextId` keeps one conversation.
2. Describe your agent in `build_agent_card()` in [`agent/server.py`](agent/server.py): name, description, skills and examples.
3. Add its packages to `agent/requirements.txt` and its settings to the container's `env` list in `infra/main.bicep`.
4. Tell the harness when to call it: `INSTRUCTIONS` in `tools/harness.py`. `verify.ps1` asks FX Desk's question; change `QUESTION` and `check_response()` in the same file to fit your agent.
5. Run `./infra/up.ps1` again with the same resource group. It builds an image with a new tag from the files of `agent/`, updates the container app and creates a new version of the harness agent.

### If a step stops

Each script stops with one message stating the cause and writes a receipt in `~/.foundry-harness-a2a/<resource group>/`. Common failures from `infra/up.ps1`, `infra/verify.ps1`, `infra/down.ps1` and `tools/harness.py`:

| You see | Do |
|---|---|
| `Azure CLI not found` | install Azure CLI, open a new terminal and run the same command again |
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.` | run `az login` and `az account set --subscription <subscription name or id>`, then run `up.ps1` again |
| `Model <name> version <version> is not offered as Global Standard in <location>` | choose a `-Location` that offers both models and the Microsoft Copilot harness, or pass `-HarnessModel`/`-HarnessModelVersion` or `-AgentModel`/`-AgentModelVersion` |
| `No free <name> Global Standard quota for <n>K tokens/min in <location>` | lower `-HarnessCapacity` or `-AgentCapacity`, pick another `-Location`, or request quota in the subscription |
| `Python not found as 'python'` or `Python <ver> found; tools/ needs 3.10 or later` | install Python 3.10 or later, or pass `-Python <path>` |
| `/.well-known/agent-card.json did not answer within 5 minutes` | inspect container startup logs with `az containerapp logs show -n harnessa2a-fxdesk -g <resource group> --type console --tail 50`, fix the issue, and run `up.ps1` again with the same `-ResourceGroup` |
| `tools/harness.py create still got 403 after 5 minutes` | the **Azure AI User** role assigned in step 3 has not reached the Foundry data plane yet, or your account lacks role assignment rights; wait a few minutes and run `up.ps1` again with the same `-ResourceGroup`, or verify **Azure AI User** on the Foundry resource |
| `outputs.json not found: run ./infra/up.ps1 -ResourceGroup <name> first.` | run `./infra/up.ps1` to completion with the same `-ResourceGroup` (and the same `-StateDir` if customized) before running `verify.ps1` |
| `FAIL  the container logged the same A2A call` or `az containerapp logs show failed` | verify Azure CLI sign-in and wait 30 seconds for container console logs to flush, then run `./infra/verify.ps1` again or inspect `a2a_call` records with `az containerapp logs show` |
| `Not confirmed; nothing was deleted.` or `still present: group=..., soft-deleted Foundry resources=...` | type the exact resource group name when prompted (or pass `-Yes`); if soft-deleted Foundry resources remain, wait a few minutes and run `./infra/down.ps1 -ResourceGroup <name>` again |
