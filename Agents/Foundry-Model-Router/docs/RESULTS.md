# Results: setup, method and every test

[README](../README.md) · [Testing](TESTING.md) · [中文](RESULTS_CN.md)

This page holds what the README summarizes: every test and its outcome, where the test ran, what we changed against Microsoft Learn's examples, how long each stage took, what went wrong during the run, and the parts of each test that the README leaves out. Every number comes from [`results/summary.json`](../results/summary.json), which [`scripts/build_results.py`](../scripts/build_results.py) builds from the console logs in [`results/console/`](../results/console/) and the saved responses in [`results/raw/`](../results/raw/).

## Every test and its outcome

Every test, numbered in the order of the stage scripts, with the number of the README result that reports it:

| Test | Source | What we checked | Outcome | README result |
|---|---|---|---|---|
| 1 | Learn, model router | model router called directly: Responses API, turns, tools, Chat Completions | as documented | 1 |
| 2 | Learn, model router | Auto (preview) | as documented: a model we had not deployed answered | 1 |
| 3 | Learn, model router | your own deployments first (preview) | as documented on 30 November: 0 of 10 requests on router capacity after 11.1 minutes; not reproduced on 3 December | 2 |
| 4 | Learn, model router | Messages API with Claude (preview) | as documented, on a second subscription | 3 |

README result 4, model router through AI Gateway, is a test of the companion repository: [Azure-AI-Gateway, result 3](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Azure-AI-Gateway/README.md#result-3-model-selection-in-the-gateway-sent-every-hard-prompt-to-the-larger-model).

## Test setup

| Part | What we used |
|---|---|
| Date and time zone | 30 November 2026; console stamps in UTC+8, Azure Monitor and the tables below in UTC |
| Client | one PC with Windows 11 in East Asia, over the internet; PowerShell 7.7.0, Azure CLI 2.93.0, Python 3.13.15 |
| Region | Sweden Central, one resource group |
| Foundry resource | kind AIServices, S0, local key authentication off |
| Deployments | `router-practice`, model `model-router` 2025-11-18, capacity 10, Balanced, routing subset `gpt-5.4-mini`, `gpt-6-sol`, `gpt-5.4-nano`; `gpt-5.4-mini` 2026-03-17 and `gpt-6-sol` 2026-09-22, Global Standard capacity 50 each, from the start; `gpt-5.4-nano` 2026-03-17, Global Standard capacity 50, deployed for test 3. The same resource also served the AI Gateway test of the companion repository |
| Messages API test | an existing Foundry resource in a second subscription, East US 2, with 13 Claude deployments; nothing created there |
| Method | Microsoft Learn's model router pages; the 10 prompts of lab 28 of [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) at commit `feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65` |

<img src="../images/test-setup-en.png" width="900" alt="Test setup diagram: on the left the test PC with the stage scripts, PowerShell 7 and the Azure CLI; on the right one resource group in Sweden Central with the Foundry resource, its model router deployment and model deployments, Azure Monitor and Microsoft Entra ID; below, model router operated by Microsoft and the second subscription with the Claude deployments.">

The setup figure of the README, an original explanatory diagram: the parts above and the paths the requests took.

## Method

What each stage script ran and what we changed against Microsoft Learn's examples.

| Test | Stage script | Source | What we changed |
|---|---|---|---|
| all | `s00_foundry.ps1` | Learn: create a Foundry resource and deploy models | new in this repository: in our run, the AI Gateway test's first stage created the resource and the two deployments with the same commands |
| 1, 2 | `s04_router_setup.ps1`, `s04_router_calls.ps1` | Learn: deploy model router, call it with Responses, Chat Completions or Messages, routing details | deployment by REST API with a routing subset; Entra token instead of a key |
| 3 | `s04c_reuse.ps1`, `s04e_reuse_window_c.ps1`, `s04d_metrics.py` | Learn: serving routed requests from your own deployments | three windows of the same prompts; Azure Monitor `ModelRequests` per deployment |
| 4 | `s04f_messages.ps1` | Learn: Messages API | a second subscription, because the test subscription could not deploy Claude |

## How long each stage took

From the first and the last stamp of each console log, in UTC.

| Stage | Start | Minutes |
|---|---|---|
| `s04_router_setup` | 03:39:34 | 0.5 |
| `s04_router_calls` | 03:41:24 | 1.2 |
| `s04c_reuse` | 03:43:15 | 3.2 |
| `s04e_reuse_window_c` | 03:54:19 | 0.8 |
| `s04f_messages` | 05:29:13 | 0.5 |

## What went wrong during the run

Kept here so that a reader who repeats the steps knows what to expect. Each item has its log in `results/console/`.

| When (UTC) | Stage | What happened | What we did |
|---|---|---|---|
| 03:38 | `s04_router_setup` (first log) | the Claude deployments needed organization, industry and country, and the router deployment refused Claude models without deployments | ran the stage without `-Claude` |
| 03:40 | `s04_router_calls` (first log) | listing the Foundry keys failed: `disableLocalAuth is set to be true` | the script now calls with a Microsoft Entra token |
| 05:17 | `s04_router_setup` (third log) | deploying Claude with organization details failed: the Marketplace does not sell to this internal subscription | test 4 ran on a second subscription |

## More detail per test

### Test 3: the three windows

| Window | Requests | Seconds per request | Models that answered |
|---|---|---|---|
| A, `s04_router_calls` | 16 to `router-practice`, 2 to `auto` | 1.43 to 7.16 for the 10 lab prompts | `gpt-5.4-nano` for every `router-practice` request |
| B, `s04c_reuse` | 10 Balanced, 2 asking for Quality | 1.54 to 7.80 | `gpt-5.4-nano-2026-03-17` for all 12, mode `quality` for the last 2 |
| C, `s04e_reuse_window_c` | 10 Balanced | 1.52 to 7.67 | `gpt-5.4-nano-2026-03-17` for all 10, session affinity `initialize` |

Azure Monitor `ModelRequests` per minute, split by deployment, as saved in `results/raw/s04d_metrics_*.json`:

| Minute (UTC) | `router-practice` | `gpt-5.4-nano` | `auto` |
|---|---|---|---|
| 03:42 | 8 | 0 | 2 |
| 03:43 | 9 | 0 | 0 |
| 03:46 | 7 | 2 | 0 |
| 03:47 | 2 | 4 | 0 |
| 03:55 | 0 | 18 | 0 |
| 03:56 | 0 | 2 | 0 |

Split by model name instead, `model-router` and `gpt-6-luna` each show 1 request at 03:42: the two `auto` calls.

## The replay of 3 December

On 3 December 2026 we ran the published scripts of steps 2 to 5 from scratch, in a new resource group of the same subscription in Sweden Central, with the same waits; step 6 was left out. The logs and raw files are in [`results/replay/`](../results/replay/), and [`results/replay/summary.json`](../results/replay/summary.json) is what `build_results.py --run results/replay` gives for them. Windows D and E, sent afterwards with `s04e_reuse_window_c.ps1` and counted with `s04d_metrics.py`, are in `results/replay/window_d/` and `results/replay/window_e/`.

| Result | In the replay |
|---|---|
| 1, model router called directly | reproduced: every call of window A was answered by the same model as in the run, the second turn kept its model (`retain`), the tool call came back as `get_weather`, and Auto answered the hard prompt with `gpt-6-luna`; ranking took 23 to 37 ms per call |
| 2, your own deployments first | not reproduced: Azure Monitor counted every routed request on `router-practice`, on the replay's resource and on the resource of the run ([README, result 2](../README.md#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december)) |

Azure Monitor `ModelRequests` per minute on the replay's resource, split by deployment, as saved in `results/replay/raw/` and `results/replay/window_d/raw/`:

| Minute (UTC) | `router-practice` | `gpt-5.4-nano` | `auto` |
|---|---|---|---|
| 07:22 | 7 | 0 | 2 |
| 07:23 | 10 | 0 | 0 |
| 07:25 | 4 | 0 | 0 |
| 07:26 | 8 | 0 | 0 |
| 07:34 | 6 | 0 | 0 |
| 07:35 | 4 | 0 | 0 |
| 07:41 | 10 | 0 | 0 |

Split by model name instead, `model-router` and `gpt-6-luna` each show 1 request at 07:22: the two `auto` calls, as in the run. Window E, on the resource of the run: 10 requests on `router-practice` and 0 on `gpt-5.4-nano` at 07:42.

## What the published scripts change against the run

The scripts under `scripts/` are the ones that ran, with these differences, made by an export script and checked by the offline tests:

- Names, region, the labs folder and the output folder come from environment variables (README, step 2) instead of values written into `common.ps1`; temporary files go to the run's `tmp` folder.
- `common.ps1` keeps the settings and helpers that the model router stages use. The run's copy also held the gateway's settings and helpers for the AI Gateway test of the companion repository; `s04_router_setup.ps1` used one of them, `GatewayContext`, only to read the Foundry resource ID, and calls `FoundryContext` instead.
- `s04f_messages.ps1` reads the Claude resource from environment variables; in the run its name and resource group were written into the script.
- A comment in `s04_router_calls.ps1` names `s04d_metrics.py` instead of a script that does not exist.
- `preflight.py` lists the resource providers and the quota rows of the four models that the steps deploy, including `OpenAI.GlobalStandard.ModelRouter`; the run's copy also listed AI Gateway's provider, regions and gateways, and two models that the steps do not use.
- `s00_foundry.ps1` is new: in the run, the AI Gateway test's first stage created the Foundry resource and the two deployments with the same commands. It also gives you the Foundry User role on the resource; the run created no such assignment, and our calls were accepted without it.
- `remove.ps1` is new; its list mode ran in the replay, its delete mode did not run.
- `build_results.py` leaves out step 6 when the run has no log of it, and `messages_api_claude` is then `null`. The run's copy stopped instead; the replay, which skipped step 6, found this.
- Left out: our own scripts that searched our subscriptions for a Claude deployment.

Which published scripts ran again, and how, is in the README's [execution boundary](../README.md#steps); what the offline tests check is in [`docs/TESTING.md`](TESTING.md).

## What was not tested

Provisioned throughput (PTU) deployments serving routed requests, per-request controls other than asking for Quality, session affinity over more than one second turn, Claude models inside a routing subset, the Monitor tab and evaluation of model router in the Foundry portal, model router with agents and coding tools, parallel requests, and portal screenshots of this run. Model router through AI Gateway is tested in the companion repository [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway).
