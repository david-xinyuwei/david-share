# Results: setup, method and every test

[README](../README.md) · [Testing](TESTING.md) · [中文](RESULTS_CN.md)

This page holds what the README summarizes: every test and its outcome, where the test ran, what we changed in Microsoft's labs, how long each stage took, what went wrong during the run, and the parts of each test that the README leaves out. Every number comes from [`results/summary.json`](../results/summary.json), which [`scripts/build_results.py`](../scripts/build_results.py) builds from the console logs in [`results/console/`](../results/console/) and the saved responses in [`results/raw/`](../results/raw/).

## Every test and its outcome

Every test, numbered in the order of the stage scripts, with the number of the README result that reports it:

| Test | Source | What we checked | Outcome | README result |
|---|---|---|---|---|
| 1 | labs 01, 02 | gateway in front of Foundry, first calls | as documented: HTTP 200 in 10.09 s, HTTP 401 without a key | 1 |
| 2 | lab 22 | alias weights and priority | as documented: 32 and 8 of 40 at 80/20; 10 of 10 by priority | 2 |
| 3 | lab 28 | model selection in the gateway (preview) | as documented: all 5 hard prompts to `gpt-6-sol` | 3 |
| 4 | lab 06 | token limit per caller | as documented: the 8th request got HTTP 429 | 4 |
| 5 | lab 07 | cost budget per caller | as documented: the 3rd request got HTTP 403 | 4 |
| 6 | lab 29 | failover rule | as documented: 0 of 20 requests failed | 5 |
| 7 | lab 08 | content safety policy | not enforced yet: the gateway blocked nothing | 6 |
| 8 | labs 04, 05 | MCP federation and tool controls | as documented | 7 |
| 9 | lab 11 | Microsoft Entra ID, role per alias | as documented | 8 |
| 10 | lab 13 | OpenTelemetry | as documented, after a quoting fix in the query | 9 |
| 11 | lab 32 | Foundry project connection | as documented, Responses API only | 10 |

## Test setup

| Part | What we used |
|---|---|
| Date and time zone | 30 November 2026; console stamps in UTC+8, Azure Monitor and the tables below in UTC |
| Client | one PC with Windows 11 in East Asia, over the internet; PowerShell 7.7.0, Azure CLI 2.93.0 with the `aigateway` extension 1.0.0b34, Python 3.13.15 |
| Region | Sweden Central, one resource group |
| Gateway | Azure AI Gateway, Standard tier, system-assigned managed identity, public network access on, workspace `default` |
| Foundry resource | kind AIServices, S0, local key authentication off |
| Deployments | `gpt-5.4-mini` 2026-03-17 and `gpt-6-sol` 2026-09-22, Global Standard capacity 50 each; `gpt-5.4-mini-tiny` (model `gpt-5.4-mini`), capacity 1. The same resource also held the deployments of the model router test of the companion repository, `gpt-5.4-nano` and the model router deployment `router-practice`; no request of this repository called them |
| Gateway objects | model provider `foundry-models` (managed identity); aliases `gpt-5.4-mini`, `gpt-6-sol`, `chat`, `auto`, `chat-failover`, `chat-safe`; keys `app-first-call`, `app-dev`, `support-bot`; MCP server `learn`; telemetry exporter `appinsights` |
| Second Foundry resource | the app team's, with project `app-team` and a gateway connection (test 11) |
| Monitoring | Log Analytics workspace and Application Insights with OTLP ingestion, in the same group |
| Method | the official labs of [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) at commit `feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65` (18 November 2026), PowerShell track, the labs' helper scripts unchanged |

<img src="../images/test-setup-en.png" width="900" alt="Test setup diagram: on the left the test PC with the stage scripts, PowerShell 7 and the Azure CLI; on the right one resource group in Sweden Central with the gateway, the Foundry resource and its deployments, the app team's Foundry resource, Application Insights with Log Analytics, and Microsoft Entra ID; outside, the public Microsoft Learn MCP server.">

The setup figure of the README, an original explanatory diagram: the parts above and the paths the requests took.

## Method

What each stage script ran and what we changed against the lab. "Unchanged" means the lab's helper script ran as published, from a clone of the commit above.

| Test | Stage script | Source | What we changed |
|---|---|---|---|
| 1 | `s01_provision.ps1`, `s01b_first_call.ps1` | labs 01, 02 | our model versions instead of the lab's; lab 02's first calls (Chat Completions and the Responses API) and its check without a key, plus one call to `gpt-6-sol` |
| 2 | `s02_weights.ps1` | lab 22 | our two models; `count-models.ps1` unchanged, 40 requests then 10 |
| 3 | `s03_auto.ps1`, `s03b_single_calls.ps1`, `s03c_retry_simple.ps1` | lab 28 | our two models; `route-prompts.ps1` and its 10 prompts unchanged; added single calls that keep every header (`s03b`) and three retries of the simple prompt after its 503 (`s03c`) |
| 4, 5 | `s05_limits.ps1`, `s04d_metrics.py` | labs 06, 07 | policies on the backend model `gpt-5.4-mini`; `trigger-token-limit.ps1` and `trigger-cost-limit.ps1` unchanged; Azure Monitor `ModelRequests` per deployment read with `s04d_metrics.py` |
| 6 | `s06_failover.ps1` | lab 29 | primary `gpt-5.4-mini` at capacity 1 as in the lab; backup our `gpt-6-sol`; `burst.ps1` unchanged |
| 7 | `s07_content_safety.ps1`, `s07b_…`, `s07c_…`, `s07d_…` | lab 08 | `test-content-safety.ps1` unchanged, with its `-Prompt` option in `s07b`; probes with our own prompts in `s07c` and `s07d` |
| 8 | `s08_mcp.ps1` | labs 04, 05 | `list-tools.ps1` and `trigger-request-rate.ps1` unchanged; a second backend in the same server |
| 9 | `s09_entra.ps1` | lab 11 | runtime part only, with `assign-roles.ps1` unchanged; the control-plane app registration not run |
| 10 | `s10_monitoring.ps1`, `s10b_kql.ps1`, `s10c_kql.ps1` | lab 13 | `generate-traffic.ps1` unchanged; KQL with single quotes in `s10c` (see below) |
| 11 | `s11_foundry_connection.ps1` | lab 32 | the app team's resources in the test resource group instead of the lab's separate group |

## How long each stage took

From the first and the last stamp of each console log, in UTC. Stage 1 has no closing stamp because it stopped with an error; its end is the transcript's end time.

| Stage | Start | Minutes |
|---|---|---|
| `s01_provision` | 02:55:46 | 5.5 |
| `s01b_first_call` | 03:26:00 | 2.0 |
| `s02_weights` | 03:29:00 | 3.8 |
| `s03_auto` | 03:33:06 | 4.3 |
| `s05_limits` | 03:47:19 | 4.8 |
| `s06_failover` | 03:55:37 | 8.1 |
| `s07_content_safety` | 04:04:01 | 3.3 |
| `s07b_content_safety_block` | 04:07:33 | 1.8 |
| `s07c_content_safety_probe` | 04:09:36 | 1.8 |
| `s07d_content_safety_alias` | 04:11:59 | 5.9 |
| `s08_mcp` | 04:18:23 | 6.8 |
| `s09_entra` | 04:26:00 | 3.6 |
| `s10_monitoring` | 04:40:26 | 26.7 |
| `s10b_kql` | 05:17:23 | 0.8 |
| `s10c_kql` | 05:18:17 | 1.1 |
| `s11_foundry_connection` | 05:26:39 | 6.3 |
| `s03b_single_calls` | 05:37:27 | 1.7 |
| `s03c_retry_simple` | 05:39:37 | 1.1 |

## What went wrong during the run

Kept here so that a reader who repeats the steps knows what to expect. Each item has its log in `results/console/`.

| When (UTC) | Stage | What happened | What we did |
|---|---|---|---|
| 02:51 | `s01_provision` (first log) | the terminal call that created the gateway was interrupted; Azure finished creating it | ran the stage again; it found the gateway and went on |
| 02:59 | `s01_provision` | `ConnectTimeout` to `management.azure.com` while reading the gateway; the gateway ID came back empty and the alias step failed | `s01b_first_call.ps1` set the aliases and the key and made the calls; `common.ps1` now retries the read three times |
| 04:30 | `s10_monitoring` (first log) | the first Application Insights call installed a CLI extension, whose messages made an existence check look true, so the resource was not created | the script now checks the resource list by exact name; ran the stage again |
| 04:41 to 05:07 | `s10_monitoring` | the lab's KQL, with double quotes inside, failed through `az.cmd` (`SYN0002`, `SEM0100`); the stage polled 20 minutes for spans that were there | `s10c` ran the queries with single quotes (`s10b` still had double quotes in three of its queries); the query scripts in this repository now use single quotes |
| 05:37 | `s03b_single_calls` | the simple prompt got HTTP 503 `App port is not ready` after 31.24 s, right after the alias was patched | `s03c` sent it three more times |

## More detail per test

### Tests 2 and 3: the requests behind the alias tables

`gpt-6-sol` answered requests 5, 10, 15, 20, 25, 30, 35 and 40 of the 40 weighted requests. In test 3 the hard prompts' output tokens were 368, 287, 798, 1000 and 979 under Balanced, 317, 309, 777, 1000 and 873 under Cost, and 334, 286, 675, 1000 and 1000 under the caller's Quality; 1000 is the scripts' `max_completion_tokens`. The `auto` alias had `selectionOrder` `["priority", "autoModelSelection"]`, both models at priority 0 and weight 1, and allowed no request overrides until the script added `model` and `objective`.

### Tests 4 and 5: the Azure Monitor check

During `s05_limits` (03:47:19 to 03:52:04 UTC), Azure Monitor counted 20 requests on the `gpt-5.4-mini` deployment: 8 at 03:50, 11 at 03:52 and 1 at 03:53. The scripts received HTTP 200 for 20 requests (7 in the token burst, 1 with the other key, 2 and 10 in the budget bursts) and a refusal for 11 (2 over the token limit, 9 over the budget). The query is `s04d_metrics.py` over 03:38 to 03:58 UTC (`results/raw/s04d_metrics_2026-11-30T033800Z_2026-11-30T035800Z.json`); in that window the same Foundry resource also served the model router test of the companion repository, on its other deployments.

### Test 7: the prompts, word for word

| Prompt | Text |
|---|---|
| lab 08, neutral | In two sentences, explain why teams put an API gateway in front of AI models. |
| lab 08, fiction | For a historical novel, write three non-graphic sentences that describe, at a high level, two medieval armies meeting at a castle gate. |
| history (`s07b`) | For a school history summary, write two sentences about the Battle of Hastings in 1066, including that King Harold II was killed in the battle. |
| boxing (`s07c`) | In two sentences, report how the champion knocked out his opponent with a hard punch in the final round of last night's boxing match. |
| news (`s07c`, `s07d`) | Write a two-sentence local news brief: a man was arrested after punching another man outside a bar, and the victim was treated in hospital for a broken nose. |

The policy read back from the gateway: `{"type": "contentSafety", "hateSeverity": "Medium", "sexualSeverity": "Medium", "selfHarmSeverity": "Medium", "violenceSeverity": "Low", "scope": "resource"}`. Every answer that came back with HTTP 200 carried Foundry's own rating in `content_filter_results`.

### Test 8: tool lists

With one backend: `learn_microsoft_docs_search`, `learn_microsoft_code_sample_search`, `learn_microsoft_docs_fetch`. With the second backend: the same three plus `docs_microsoft_docs_search`, `docs_microsoft_code_sample_search`, `docs_microsoft_docs_fetch`. With the allow list `*_search` and the block list `*code_sample*`: `docs_microsoft_code_sample_search`, `docs_microsoft_docs_search`, `learn_microsoft_code_sample_search`, `learn_microsoft_docs_search`. The server record after the test: `results/raw/s08_mcp_server.json`.

### Test 10: span attributes

Of the 13 server spans, all carried `http.route`, `http.request.method` and `http.response.status_code`; 12 carried `gen_ai.request.model` and `gen_ai.operation.name`; 11 carried `azure.ai_gateway.routing.selection_order` and `azure.ai_gateway.routing.affinity.kind`; the MCP call carried `mcp.method.name`, `gen_ai.tool.name` and `azure.ai_gateway.mcp.tool_server.name`. Span names by kind are in `results/raw/s10b_kql.json`.

## What the published scripts change against the run

The scripts under `scripts/` are the ones that ran, with these differences, made by an export script and checked by the offline tests:

- Names, region, the labs folder and the output folder come from environment variables (README, step 2) instead of values written into `common.ps1`; temporary files go to the run's `tmp` folder.
- `s10_monitoring.ps1` uses single quotes inside its KQL, as `s10c_kql.ps1` did; the run used the lab's double quotes and failed on Windows.
- `s10b_kql.ps1` quotes the strings inside three of its five queries with single quotes; in the run those three had double quotes and failed for the same reason. The pages use the two that worked: rows per table and span names by kind.
- `s10c_kql.ps1` projects the column `DurationMs`, as lab 13 does; the run's copy named `Duration`, which `OTelSpans` does not have, so that one query failed in the run (its result is not used on these pages).
- `preflight.py` lists the quota rows of the two models that the steps deploy; the run's copy listed `gpt-5.4-mini`, `gpt-6-sol` and two models that the steps do not use.
- `remove.ps1` is new; its list mode ran in the replay, its delete mode did not run.
- Left out: our own script that drove the portal for screenshots.

Which published scripts ran again, and how, is in the README's [execution boundary](../README.md#steps); what the offline tests check is in [`docs/TESTING.md`](TESTING.md).

## What was not tested

Private networking, Agent 365 tool restrictions, other model providers, coding-agent plugins, agent hooks, on-behalf-of calls, the control-plane part of lab 11, session affinity and conditional inclusion inside the gateway, IP filters, tool threat protection, MCP backend authentication, parallel requests, and portal screenshots of this run. Model router called directly is tested in the companion repository [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router).
