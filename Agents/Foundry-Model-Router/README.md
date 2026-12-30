# Microsoft Foundry Model Router (Ignite 2026): Responses API, Auto, Your Own Deployments and the Messages API, Measured

[![Measured](https://img.shields.io/badge/measured-30%20Nov%202026%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Method](https://img.shields.io/badge/method-Microsoft%20Learn%20model%20router%20pages-0078D4)](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-router)
[![Tests](https://img.shields.io/badge/tests-4%20%C2%B7%204%20as%20documented%20%C2%B7%201%20not%20reproduced%20on%203%20Dec-0078D4)](docs/RESULTS.md#every-test-and-its-outcome)
[![Run it](https://img.shields.io/badge/run%20it-PowerShell%207%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-15%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

To find out what happens when an application calls model router, we called it directly, without a gateway, and tested four things: requests with several turns and tools through the Responses API and Chat Completions; Auto with nothing deployed; whether routed requests go to a deployment of our own first; and Claude models routed through the Messages API.

The application sends its request as usual. Model router chooses a model for the prompt from a pool of models and returns the answer of the model it chose. At Ignite 2026 it gained new ways to be called (Microsoft Learn, [What's new in model router](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/whats-new-model-router)): native support for the Responses API and, in preview, Auto (`"model": "auto"`, nothing to deploy), the Messages API for Claude models, per-request routing controls, session affinity for the Responses API, serving routed requests from your own deployments first, and automatic model selection in Azure AI Gateway.

The test answers four questions:

1. Does model router handle the Responses API with several turns and tools, as well as Chat Completions, and what does Auto do when nothing is deployed? ([result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment))
2. When your resource has its own deployment of the model that the router chooses, does that deployment serve the routed requests? ([result 2](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december))
3. Can the Messages API route Claude models? ([result 3](#result-3-the-messages-api-routed-claude-models))
4. What changes when model router is used through Azure AI Gateway instead of being called directly? ([result 4](#result-4-through-ai-gateway-model-router-only-ranks-and-our-deployment-answers))

The tests follow the model router pages of Microsoft Learn, with the 10 prompts of lab 28 of [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) at commit `feac191`. On 30 November 2026 we ran 4 tests of model router called directly in one subscription in Sweden Central, except that the one with the Messages API used a second subscription, which has Claude deployments. All of them behaved as Learn describes. On 3 December a replay of the published scripts reproduced tests 1 and 2 but not test 3: Azure Monitor counted the routed requests on `router-practice`, not on our deployment. The gateway way is measured in the companion repository [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway); [result 4](#result-4-through-ai-gateway-model-router-only-ranks-and-our-deployment-answers) summarizes its result 3. The answers are under [Results](#results); the Ignite statements set against our measurements are under [Ignite 2026 statements and what we measured](#ignite-2026-statements-and-what-we-measured); every test with its input and output is in [`docs/RESULTS.md`](docs/RESULTS.md). To run the same tests in your own subscription, follow the [Steps](#steps).

<img src="images/official_blog_model-router-whats-new.png" width="900" alt="Microsoft figure titled What's new in model router, in three rows. Start and build: Auto (Preview), set model to auto, nothing to deploy; Responses and Messages APIs (Preview), the Responses API and the Messages API for Claude models; Agents and coding tools. Route and steer: new models from OpenAI, Anthropic, Microsoft AI, xAI, DeepSeek and more; Per-request controls (Preview); Session affinity (Preview). Evaluate and extend: Your deployments first (Preview), PTU first then pay-as-you-go; Evaluate and monitor; AI Gateway (Preview), automatic model selection for your gateway model aliases.">

Source: the first figure of the Microsoft Foundry Blog post "Model router in Foundry Models" (18 November 2026, [post](https://techcommunity.microsoft.com/t5/microsoft-foundry-blog/model-router-in-foundry-models-start-in-one-line-route/ba-p/4573543)), unchanged. This test covers Auto, the Responses and Messages APIs, a per-request control, session affinity, your deployments first and, through the companion repository, AI Gateway; it does not cover agents and coding tools, the new models one by one, or evaluation and monitoring.

<img src="images/test-setup-en.png" width="900" alt="Test setup diagram. Left frame, a test PC with Windows 11 over the internet: the stage scripts in PowerShell 7 with Azure CLI; each request carries a Microsoft Entra token and the Foundry-Features header; the client records HTTP status, seconds, the model that answered and the routing details, and reads Azure Monitor requests per deployment. Right frame, our subscription, one resource group in Sweden Central: a Foundry resource with local keys off, holding the model router deployment router-practice (model-router 2025-11-18, Balanced, routing subset gpt-5.4-mini, gpt-6-sol and gpt-5.4-nano, capacity 10) and the deployments gpt-5.4-mini, gpt-6-sol and gpt-5.4-nano; Azure Monitor; Microsoft Entra ID. Below: model router operated by Microsoft, which ranks the models and serves from router-managed capacity when the resource has no deployment of the chosen model; and a second subscription in East US 2 with 13 Claude deployments, used only for the Messages API test.">

What the figure shows: where each request went and where we took our readings. The scripts call the Foundry resource's own endpoint, `https://<foundry-account>.services.ai.azure.com/openai/v1/...`, with a Microsoft Entra token, because the resource has local keys off; no gateway is involved. It is an original explanatory diagram.

Four things to know before you rely on a number:

- **Generally available or preview.** Model router version `2025-11-18` is generally available. Microsoft Learn's [What's new in model router](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/whats-new-model-router) marks Auto, the Messages API, per-request controls, session affinity for the Responses API, serving routed requests from your own deployments and automatic model selection in AI Gateway as preview, and lists native Responses API support without a preview label; the blog figure above puts one Preview badge on the Responses and Messages APIs together.
- **One run, one request at a time.** Every number is one observation from 30 November 2026, sent from one PC in East Asia over the internet to Sweden Central. Seconds run from sending a request to receiving its full answer and include that network path. They are single observations, not a benchmark.
- **Placeholders.** In `results/`, the subscription, tenant, user, resource group and Foundry resource names are replaced by placeholders such as `<foundry-account>`. Request IDs are kept. The records hold no key or token.
- **The prompts.** Most requests use the 10 prompts of lab 28 of Microsoft's AI Gateway labs, 5 simple and 5 hard; the two-turn conversation and the tool call are ours. What we changed against Learn's examples is listed in [`docs/RESULTS.md`](docs/RESULTS.md#method).

## Results

Four results, in the order of the stage scripts:

1. [Model router called directly handled turns and tools, and Auto needed no deployment](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment): ranking took 23 to 34 ms per call.
2. [Routed requests moved onto our own deployment on 30 November, not on 3 December](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december): on 30 November 20 of 20 counted requests on our deployment, 0 on router capacity; on 3 December every request was counted on `router-practice`, on a new resource and on the resource of 30 November.
3. [The Messages API routed Claude models](#result-3-the-messages-api-routed-claude-models): Auto picked `claude-opus-5-5` for both prompts.
4. [Through AI Gateway, model router only ranks and our deployment answers](#result-4-through-ai-gateway-model-router-only-ranks-and-our-deployment-answers): every hard prompt went to `gpt-6-sol`; ranking took 31 ms in the portal's trace.

Where they come from: results 1 to 3 come from four tests of model router called directly, run on 30 November 2026 in one subscription in Sweden Central with the 10 prompts of lab 28: tests 1 and 2 make result 1, and test 4, the Messages API, ran on a second subscription that had Claude deployments. Result 4 summarizes a test of the companion repository, [Azure-AI-Gateway, result 3](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Azure-AI-Gateway/README.md#result-3-model-selection-in-the-gateway-sent-every-hard-prompt-to-the-larger-model), which holds its scripts and raw responses. On 3 December a replay of the published scripts reproduced result 1 but not result 2; [`docs/RESULTS.md`](docs/RESULTS.md#the-replay-of-3-december) shows it window by window, and its logs and raw files are in [`results/replay/`](results/replay/). [`docs/RESULTS.md`](docs/RESULTS.md#every-test-and-its-outcome) also lists each test with its outcome, the setup, how long each stage took and what went wrong during the run. The console logs and saved responses of the run of 30 November are in [`results/`](results/), and [`results/summary.json`](results/summary.json) holds the numbers of the results; [`docs/TESTING.md`](docs/TESTING.md) says what each script and offline test does; [`NOTICE.md`](NOTICE.md) and [`images/SOURCES.json`](images/SOURCES.json) say where the pictures come from.

### Result 1: model router called directly handled turns and tools, and Auto needed no deployment

What we did (Learn's model router pages): deployed `router-practice`, model `model-router` version `2025-11-18`, routing mode Balanced, routing subset `gpt-5.4-mini`, `gpt-6-sol` and `gpt-5.4-nano`, capacity 10, with the REST API. We called it on the Foundry resource with a Microsoft Entra token, because the resource has local keys off, and sent `Foundry-Features: ModelRouterControls=V1Preview` to get the routing details in each response. Then `model=auto`, which needs no deployment. As our console printed it:

```text
PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  input='Is 17 a prime number? Answer yes or no.'  (Foundry-Features: ModelRouterControls=V1Preview)
HTTP 200  2.75 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  input='Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.'  (Foundry-Features: ModelRouterControls=V1Preview)
HTTP 200  6.03 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  input='Suggest a name for a hiking app.'
HTTP 200  1.73 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  previous_response_id=<turn 1 id>  input='Now write a one-line tagline for it.'
HTTP 200  1.86 s  model: gpt-5.4-nano
🤖 **“Find your next path, one step at a time.”**

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=router-practice  tools=[get_weather]  input='What is the weather in Stockholm right now?'
HTTP 200  1.88 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions  model=router-practice  'What is 12 times 12?'
HTTP 200  1.86 s  model: gpt-5.4-nano-2026-03-17

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=auto  input='Is 17 a prime number? Answer yes or no.'
HTTP 200  3.22 s  model: gpt-5.4-nano

PS> POST https://<foundry-account>.services.ai.azure.com/openai/v1/responses  model=auto  input='Prove that the square root of 2 is irrational, then generalize the proof to show that the square root of any prime number is irrational.'
HTTP 200  6.72 s  model: gpt-6-luna
```

| Call | Model that answered | Ranking time (ms) | Session affinity |
|---|---|---|---|
| `router-practice`, simple prompt | `gpt-5.4-nano` | 25 | initialize |
| `router-practice`, hard prompt | `gpt-5.4-nano` | 29 | initialize |
| `router-practice`, turn 1 | `gpt-5.4-nano` | 34 | initialize |
| `router-practice`, turn 2 with `previous_response_id` | `gpt-5.4-nano` | 29 | retain |
| `router-practice`, tool `get_weather` | `gpt-5.4-nano` | 25 | initialize |
| `router-practice`, Chat Completions | `gpt-5.4-nano` | 27 | initialize |
| `auto`, simple prompt | `gpt-5.4-nano` | 26 | initialize |
| `auto`, hard prompt | `gpt-6-luna` | 26 | initialize |

Ranking time and session affinity are the `model_selection_details` of each response. The 10 prompts of lab 28, sent to `router-practice` with Chat Completions, were all answered by `gpt-5.4-nano` in 1.43 to 7.16 s.

What to look at:

- **Turns and tools work.** The second turn, chained with `previous_response_id`, kept the same model (session affinity `retain`). The tool call came back as a function call `get_weather` with `{"city":"Stockholm"}`.
- **In Balanced mode this subset always got the smallest model.** `router-practice` chose `gpt-5.4-nano` for every prompt, including the hard prompts that the gateway's model selection sent to `gpt-6-sol` in [result 4](#result-4-through-ai-gateway-model-router-only-ranks-and-our-deployment-answers). The candidates differ (`gpt-5.4-nano` was not behind the gateway alias), so the two results do not compare the two ways of routing.
- **Auto chooses from the router's own pool.** For the hard prompt it answered with `gpt-6-luna`, which our resource had not deployed. Learn puts the pool at 45 models as of 18 November 2026.
- **Ranking took 23 to 34 ms per call** across all 18 calls of this test.

### Result 2: routed requests moved onto our own deployment on 30 November, not on 3 December

What we did (Learn, serving routed requests from your own deployments, preview): `router-practice` had picked `gpt-5.4-nano` in [result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment) while our resource had no such deployment, so router-managed capacity served those requests. At 03:43:15 UTC we deployed `gpt-5.4-nano` 2026-03-17, waited 120 s, and sent lab 28's prompts to `router-practice` again: 10 in Balanced mode and 2 asking for Quality (window B), and the 10 prompts once more later (window C). No request named the `gpt-5.4-nano` deployment. Azure Monitor's `ModelRequests` per deployment and minute:

| Window (UTC, 30 November) | When | Requests sent to `router-practice` | Counted on `router-practice` | Counted on our `gpt-5.4-nano` |
|---|---|---|---|---|
| A, 03:41–03:42 | before the deployment | 16 | 17 | 0 |
| B, 03:45–03:46 | 2.2 minutes after the deployment command | 12 | 9 | 6 |
| C, 03:54–03:55 | 11.1 minutes after the deployment command | 10 | 0 | 20 |

What to look at:

- **By window C every routed request ran on our deployment.** Nothing was counted on `router-practice`, so none used router-managed capacity. Learn bills a request that your deployment serves at that deployment's usage, plus model router's routing fee.
- **It took effect gradually.** 2.2 minutes after the deployment command, 3 of 12 requests used it, if a request served by our deployment is counted twice (next point).
- **Counted twice (our inference).** The 10 requests of window C appear as 20 on our deployment, and window B fits 9 requests on router capacity, counted once each under `router-practice`, plus 3 on our deployment, counted twice each. So a request that our deployment served seems to be counted twice, both times under our deployment's name. Window A counted 17 for 16 requests; we have no explanation for the extra one.
- **The count per request may depend on the API (also our inference).** Windows B and C sent Chat Completions requests only. Later the same day we sent window A's calls again, Responses API requests among them, with our deployment in place: our deployment counted fewer than twice the 16 requests to `router-practice`, and `router-practice` again showed one count we cannot explain. Use the metric to see which deployment served the requests, not to count them.

**The replay of 3 December did not reproduce this.** We ran the published scripts again from scratch, in a new resource group of the same subscription and with the same waits ([`results/replay/`](results/replay/)), then sent the 10 prompts once more on that resource (window D) and on the resource of our 30 November run (window E), whose `gpt-5.4-nano` had counted all of window C on 30 November. Every response of windows B to E named `gpt-5.4-nano-2026-03-17`, as on 30 November, but Azure Monitor counted every routed request on `router-practice`:

| Window (UTC, 3 December) | When | Requests sent to `router-practice` | Counted on `router-practice` | Counted on our `gpt-5.4-nano` |
|---|---|---|---|---|
| A, 07:21–07:22 | before the deployment | 16 | 17 | 0 |
| B, 07:24–07:25 | 2.1 minutes after the deployment command | 12 | 12 | 0 |
| C, 07:33–07:34 | 11.0 minutes after the deployment command | 10 | 10 | 0 |
| D, 07:40 | after window C, on the same resource | 10 | 10 | 0 |
| E, 07:40–07:41 | on the resource of our 30 November run | 10 | 10 | 0 |

So on 3 December neither resource counted a routed request on our deployment. From the client we cannot tell whether model router no longer served the requests from our deployment or Azure Monitor no longer counted them under it: the responses name the same model either way. Learn's [Use your own deployments for routed requests](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-configure#use-your-own-deployments-for-routed-requests) says that there is nothing to turn on, gives no time for a new deployment to take effect, and notes that responses do not show whether your deployment or router-managed capacity served a request. Before you count on your deployment's capacity and price, check Azure Monitor's `ModelRequests` per deployment for your own resource, as step 5 does.

<img src="images/official_learn_model-router-request-flow.png" width="900" alt="Microsoft Learn diagram of how model router routes a request. A request names model-router. Step 1, find eligible models: the pool or subset, the region, and the tools, JSON schema or images the request needs. Step 2, rank them for the prompt in the routing mode Balanced, Quality or Cost. Step 3, choose capacity for the top model in this resource: your PTU deployment first, then on none or a retryable error your pay-as-you-go deployment, then router-managed capacity; if it still fails, the next-ranked model. The response names the model that answered.">

Source: the figure of the Microsoft Learn page [How model router works in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-router-how-it-works), unchanged. Step 3, Choose capacity, is what this result tests: our `gpt-5.4-nano` is a pay-as-you-go (Global Standard) deployment, so it comes second in that order, before router-managed capacity.

### Result 3: the Messages API routed Claude models

What we did (Learn's model router pages, Messages API, preview): our test subscription could not deploy Claude; the Marketplace refused with `This subscription is internal or sandbox. Only $0.00 products or test products can be purchased.` We therefore used an existing Foundry resource with 13 Claude deployments in a second subscription (East US 2), called directly at `/anthropic/v1/messages` with a Microsoft Entra token:

```text
PS> POST https://<claude-foundry-account>.services.ai.azure.com/anthropic/v1/messages  model=auto  max_tokens=1024  'Is 17 a prime number? Answer yes or no.…'
HTTP 200  4.22 s  model: claude-opus-5-5  usage in/out: 26/5
routing: mode balanced  attempts claude-opus-5-5=200  latency_ms 2
🤖 Yes

PS> POST https://<claude-foundry-account>.services.ai.azure.com/anthropic/v1/messages  model=auto  max_tokens=1024  'Prove that the square root of 2 is irrational, then generali…'
HTTP 200  9.56 s  model: claude-opus-5-5  usage in/out: 47/1024
routing: mode balanced  attempts claude-opus-5-5=200  latency_ms 2
🤖 # Part 1: √2 is irrational **Claim.** There are no integers $a, b$ with $b \neq 0$ such that $\left(\tfrac{a}{b}\right)^2 = 2$. **Lemma.** If $a^2$ is even, then $a$ is even. *Proof.* We prove the contrapositive. If $a$

PS> POST https://<claude-foundry-account>.services.ai.azure.com/anthropic/v1/messages  model=claude-opus-5-5-fast  max_tokens=1024  'Is 17 a prime number? Answer yes or no.…'
HTTP 200  1.14 s  model: claude-opus-5-5  usage in/out: 26/5
```

What to look at:

- **Auto picked `claude-opus-5-5` for both prompts** in Balanced mode; ranking took 2 ms each time.
- **The hard answer stopped at the limit we set**: 1,024 output tokens, `max_tokens` 1,024.
- **The direct call to the deployment `claude-opus-5-5-fast` answered in 1.14 s**, and the response body names the model `claude-opus-5-5`.
- Learn notes for the gateway: Claude models cannot share an alias with OpenAI models, because the models behind an alias must share an API format.

### Result 4: through AI Gateway, model router only ranks and our deployment answers

What we did (lab 28 of Microsoft's AI Gateway labs, measured and documented in the companion repository as [Azure-AI-Gateway, result 3](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Azure-AI-Gateway/README.md#result-3-model-selection-in-the-gateway-sent-every-hard-prompt-to-the-larger-model); scripts and raw responses are there): a gateway alias `auto` over our two deployments `gpt-5.4-mini` and `gpt-6-sol`, both at priority 0, with automatic model selection (preview). In the portal this is the option **Choose a model based on the prompt**:

<img src="images/ui_create_alias_choose_model.png" width="620" alt="AI Gateway portal, Create alias, Auto model selection (preview): Choose a model based on the prompt is checked. Notice: Model selection has no additional charge during preview; backend model usage charges still apply; at general availability Microsoft Foundry model router charges will apply. Objective: Balanced selected, Quality and Cost available.">

Our screenshot of the AI Gateway portal, taken on 25 November 2026 on a gateway in the same subscription; cropped, nothing else changed. Lab 28's 10 prompts, 5 simple and 5 hard, sent through the alias of the companion repository's run under three objectives:

| Objective | Simple prompts: `gpt-5.4-mini` / `gpt-6-sol` | Hard prompts: `gpt-5.4-mini` / `gpt-6-sol` |
|---|---|---|
| Balanced, set on the alias | 2 / 3 | 0 / 5 |
| Cost, set on the alias | 2 / 3 | 0 / 5 |
| Quality, asked by the caller while the alias was at Cost | 2 / 3 | 0 / 5 |

What to look at:

- **Every hard prompt went to `gpt-6-sol` under all three objectives**, and the simple prompts split the same way each time. With these two candidates and these 10 prompts, the objective changed nothing.
- **The gateway borrows only the ranking.** No model router deployment was involved: the gateway sent the prompt and the alias's models to model router, model router ranked them, and our own deployment answered and billed at its own price.
- **The candidates are yours.** Called directly in [result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment), `router-practice` chose `gpt-5.4-nano` for the same hard prompts; that subset held `gpt-5.4-nano`, the gateway alias did not, so the two results do not compare the two ways of routing.

<img src="images/official_learn_model-router-ai-gateway.png" width="900" alt="Microsoft Learn diagram of automatic model selection in AI Gateway: an app calls a model alias; the gateway applies its controls; model router ranks the alias's models; precedence and weights pick a backend; that backend serves the request.">

Source: the figure of the Microsoft Learn page [Use model router with AI Gateway](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway), unchanged. Model router ranks the models; your own backend serves the request and bills it at its own price.

<img src="images/ui_trace_hard_prompt.png" width="900" alt="AI Gateway portal, trace of one request to the alias auto: POST /default/models/*, inbound 37 ms with routing selection 33 ms and model-router.rank 31 ms, then backend 5.71 s with chat gpt-6-sol 5.70 s and HTTP POST /openai/v1/chat/completions 5.70 s.">

Our screenshot of one hard prompt's trace in the AI Gateway portal, 26 November 2026, same gateway: **routing selection** took 33 ms, of which `model-router.rank` 31 ms; the backend call to `gpt-6-sol` took 5.71 s.

Learn compares the two ways of using model router (as of 17 November 2026; quoted from [the page](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway#when-to-use-ai-gateway-or-model-router-directly)):

| Consideration | Call model router directly | AI Gateway automatic model selection (preview) |
|---|---|---|
| Models that can be chosen | the model router model pool | the models behind the alias, from any provider that model router supports |
| Who serves each request | your own deployment of the selected model in the same Foundry resource, when one exists (preview): provisioned throughput first for OpenAI models, then pay-as-you-go; router-managed capacity otherwise | always one of your backends; the alias's precedence, priorities and weights choose which one |
| Multi-turn Responses API | model router ranks every turn | a follow-up turn that uses `previous_response_id` goes to the backend that served the earlier turn, without ranking |
| Tools and parameters | drops optional parameters that the selected model does not support | a parameter that the chosen model does not support returns an error |
| Billing | a routing fee for each 1 million input tokens, plus the selected model's usage | AI Gateway's own charges, plus your backends' usage; no model router fee during the preview |

### Time and cost

| Stage | Measured in the run of 30 November 2026 |
|---|---|
| The model router deployment and the calls of window A (step 4) | 1.7 minutes |
| Your own deployments first (step 5) | 4.0 minutes of scripts over 11.8 minutes, because window C is sent about 10 minutes after the deployment |
| Your deployment taking over the routed requests | on 30 November, window C, 11.1 minutes after the deployment command, was counted on it in full, and window B, after 2.2 minutes, in part ([result 2](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december)); on 3 December, no window was |
| Ranking, per call | 23 to 34 ms |
| The Messages API calls (step 6) | 0.5 minutes |

Each stage's start and end are in [`docs/RESULTS.md`](docs/RESULTS.md#how-long-each-stage-took).

Cost: Azure Cost Management billed 0.17 USD for 30 November 2026 (UTC) on the resource group of the run. The group also held the test of the companion repository [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway); the row of this test is 0.0138 USD:

| Item on the bill, 30 November 2026 (UTC) | Test | USD |
|---|---|---|
| `gpt-6-sol` tokens | AI Gateway | 0.1159 |
| `gpt-5.4-mini` tokens | AI Gateway | 0.0319 |
| `gpt-5.4-nano` and `gpt-6-luna` tokens, model router routing fee | model router | 0.0138 |
| Microsoft Defender for AI Services, a security plan of our subscription that the steps do not turn on | both | 0.0020 |
| Log Analytics ingestion of the gateway's OpenTelemetry data | AI Gateway | 0.0020 |
| Azure AI Gateway | AI Gateway | no charge on the bill |
| Total | both | 0.1658 |

Not on this bill: the Messages API calls of [result 3](#result-3-the-messages-api-routed-claude-models), billed on the second subscription, and the replay of 3 December, which had no rows in Cost Management when we read it on 3 December. Every meter by day is in [`results/cost.json`](results/cost.json).

### What the test does not cover

- Provisioned throughput (PTU) deployments serving routed requests, per-request controls other than asking for Quality, session affinity over more than one second turn, and Claude models inside a routing subset: the test subscription could not deploy Claude.
- The new models one by one, the Monitor tab and evaluation of model router in the Foundry portal, and model router with agents and coding tools.
- Load: every request was sent alone from one PC.
- Portal screenshots of the 30 November run: the two screenshots on this page come from our earlier run on a gateway of the same subscription.

## Ignite 2026 statements and what we measured

| Statement | Source | What we measured | Holds in the test? |
|---|---|---|---|
| Auto (preview): set `"model": "auto"`, nothing to deploy | Foundry Blog figure; Learn | `auto` answered on our resource without any deployment for it; for the hard prompt with `gpt-6-luna`, which we had not deployed ([result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment)) | yes |
| Native Responses API support, with multi-turn and tools | Learn | a second turn with `previous_response_id` and a function call through `router-practice` ([result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment)) | yes |
| Messages API for Claude models (preview) | Foundry Blog figure; Learn | Auto picked `claude-opus-5-5` for both prompts ([result 3](#result-3-the-messages-api-routed-claude-models)) | yes |
| Per-request controls (preview) | Foundry Blog figure; Learn | two requests asked for Quality with `routing_config` and reported the mode `quality` ([result 2](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december)) | yes, for the mode |
| Session affinity (preview), now also for the Responses API | Foundry Blog figure; Learn | the second turn kept the model, decision `retain` ([result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment)) | yes, for one second turn |
| Your deployments first (preview): PTU first, then pay-as-you-go | Foundry Blog figure; Learn | after we deployed `gpt-5.4-nano` as Global Standard, 0 of 10 routed requests used router capacity ([result 2](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december)); PTU not tested | yes on 30 November, for pay-as-you-go; not reproduced on 3 December |
| AI Gateway (preview): automatic model selection for gateway model aliases | Foundry Blog figure; Learn | every hard prompt to `gpt-6-sol` under three objectives ([result 4](#result-4-through-ai-gateway-model-router-only-ranks-and-our-deployment-answers)) | yes |
| New models, agents and coding tools, evaluation and monitoring | Foundry Blog figure; Learn | not tested | not tested |

## Steps

These steps run the same tests in your own subscription. They create one resource group with a Foundry resource, its deployments and a role assignment for you; the last step deletes the group. Step 6 calls a Foundry resource that you already have. To use model router through AI Gateway, follow steps 1 to 5 of [Azure-AI-Gateway](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-AI-Gateway).

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get this repository and the prompts of the official labs, run the offline tests | `git clone`, `python -m unittest` | not measured |
| 2 | your PC | sign in, set the variables, check quota | `az login`, `python scripts/preflight.py` | not measured |
| 3 | Azure | Foundry resource, two deployments, Foundry User role for you | `scripts/s00_foundry.ps1` | not measured: on 30 November the AI Gateway test's first stage created them |
| 4 | Foundry | model router deployment; Responses API, turns, a tool, Chat Completions, Auto | `scripts/s04_router_setup.ps1`, `s04_router_calls.ps1` | 1.7 minutes |
| 5 | Foundry, Azure Monitor | your own deployments first | `scripts/s04c_reuse.ps1`, `s04e_reuse_window_c.ps1`, `s04d_metrics.py` | 4.0 minutes of scripts over 11.8 minutes |
| 6 | Foundry, optional | Messages API with Claude | `scripts/s04f_messages.ps1` | 0.5 minutes |
| 7 | your PC | turn your run into numbers | `python scripts/build_results.py --run out --out out/summary.json` | seconds |
| 8 | Azure | remove everything | `scripts/remove.ps1 -Delete` | not measured: we did not run it |

Prerequisites:

- **A subscription and a region where model router is available**, with Global Standard quota for `gpt-5.4-mini` (2026-03-17), `gpt-6-sol` (2026-09-22) and `gpt-5.4-nano` (2026-03-17) at capacity 50 each and `model-router` (2025-11-18) at capacity 10. `scripts/preflight.py` lists your quota. We used Sweden Central.
- **Rights.** `s00_foundry.ps1` gives you the Foundry User role on the new resource, which needs Owner or User Access Administrator on the resource group; the stages call the resource with your Microsoft Entra token. We ran as an Owner of the subscription.
- **Tools.** PowerShell 7, the Azure CLI, Python 3.10 or later (standard library only) and Git. Tested on Windows 11 with PowerShell 7.7.0, Azure CLI 2.93.0 and Python 3.13.15; the replay below used PowerShell 7.6.10, Azure CLI 2.91.0 and Python 3.12.10.
- **The prompts of the official AI Gateway labs** at commit `feac191`: the scripts read lab 28's `prompts.json` from your clone. Step 1 gets it.
- **Step 6 only**: a Foundry resource with Claude deployments, in a subscription that can buy Marketplace offers, and a role that lets you call it with Microsoft Entra ID.
- **Cost.** Model calls are billed per token at the deployments' prices, and model router adds a routing fee for each 1 million input tokens (Learn's table in [result 4](#result-4-through-ai-gateway-model-router-only-ranks-and-our-deployment-answers)). Nothing in the steps is a provisioned deployment. What the measured run cost is under [Time and cost](#time-and-cost).

Execution boundary. The results come from the scripts as they ran on 30 November 2026. For this repository the scripts read names and folders from environment variables, `common.ps1` keeps only what the model router stages use, and `s00_foundry.ps1` and `remove.ps1` are new ([list](docs/RESULTS.md#what-the-published-scripts-change-against-the-run)). On 3 December 2026 we ran the published scripts from scratch in a new resource group of the same subscription:

- **Ran as published**: `preflight.py` (step 2); `s00_foundry.ps1` (step 3); `s04_router_setup.ps1` and `s04_router_calls.ps1` (step 4); `s04c_reuse.ps1`, `s04e_reuse_window_c.ps1` and `s04d_metrics.py` (step 5); `remove.ps1` without `-Delete` (step 8). Each ended with its PASS or DONE line or with exit code 0. The replay reproduced result 1 and did not reproduce result 2 ([its windows](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december)); its logs, raw files and summary are in [`results/replay/`](results/replay/).
- **Corrected after the replay**: `build_results.py` (step 7) stopped on the replay's folder with `BUILD_RESULTS=FAIL no s04f_messages_*.log with STAGE4F=PASS/DONE`, because step 6, which is optional, was not part of the replay. It now leaves step 6 out; it built `results/replay/summary.json`, and the offline tests check both cases.
- **Not run again**: step 1 (this repository is cloned after publication), `s04f_messages.ps1` (step 6, which needs a second subscription with Claude deployments), and the delete mode of `remove.ps1`.

### 1. Get the code and the prompts, run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Model-Router
cd Agents/Foundry-Model-Router
python -m unittest discover -s tests

git clone https://github.com/Azure/aigateway.git $HOME/aigateway
git -C $HOME/aigateway checkout feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65
```

The tests need no sign-in and end with:

```text
Ran 15 tests in <n>s

OK
```

### 2. Sign in and set the variables

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:ROUTER_LABS            = "$HOME/aigateway/labs"
$env:ROUTER_RESOURCE_GROUP  = "<new resource group, used only for this test>"
$env:ROUTER_LOCATION        = "swedencentral"
$env:ROUTER_FOUNDRY_ACCOUNT = "<globally unique name for the Foundry resource>"
python scripts/preflight.py
```

`preflight.py` changes nothing. It prints the signed-in account, the resource providers, your quota for the four models above (model router's row is named `OpenAI.GlobalStandard.ModelRouter`), the versions the region offers and whether the resource group exists, and saves the same to `out/raw/preflight.json`. Optional: `ROUTER_OUT` sets the output folder (default `out`). The scripts use the Azure CLI's sign-in and read no key.

### 3. Create the Foundry resource

```powershell
./scripts/s00_foundry.ps1
```

It creates the resource group and the Foundry resource with the deployments `gpt-5.4-mini` and `gpt-6-sol`, and gives you the Foundry User role on the resource. It ends with:

```text
🔐 You have the Foundry User role on <foundry-account>; it can take a few minutes to apply
[<time>] STAGE0=PASS
```

Every stage script writes its console log to `out/console/` and the responses it keeps to `out/raw/`, and ends with a line `STAGE<n>=PASS` or `STAGE<n>=DONE`. The stage numbers follow the run of 30 November, in which stage 4 was the model router part.

### 4. Deploy model router and call it

```powershell
./scripts/s04_router_setup.ps1          # model router deployment router-practice
./scripts/s04_router_calls.ps1          # window A: Responses, turns, a tool, Chat Completions, Auto
```

`s04_router_setup.ps1` deploys `router-practice` through the REST API and lists the resource's deployments. `s04_router_calls.ps1` makes the calls of [result 1](#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment) and sends lab 28's 10 prompts; while the role of step 3 is not in effect yet it retries every 20 s on HTTP 401 or 403. It ends with its window, for example `STAGE4B=DONE window 2026-11-30T03:41:24Z .. 2026-11-30T03:42:35Z`. `s04_router_setup.ps1 -Claude -Org <organization> -Industry <industry> -Country <country>` also deploys two Claude models into the routing subset, if your subscription can buy them.

### 5. Your own deployments first

```powershell
./scripts/s04c_reuse.ps1                # deploys gpt-5.4-nano, waits 120 s, window B
./scripts/s04e_reuse_window_c.ps1       # run it about 10 minutes later: window C
python scripts/s04d_metrics.py <start of window A, UTC> <end of window C plus 5 minutes, UTC>
```

Azure Monitor shows the requests about 2 minutes later; `s04d_metrics.py` prints them per minute and deployment and saves them to `out/raw/`. Expect the pattern of [result 2](#result-2-routed-requests-moved-onto-our-own-deployment-on-30-november-not-on-3-december): requests counted on `router-practice` before the deployment of `gpt-5.4-nano`, and on `gpt-5.4-nano` once it serves the routed requests.

### 6. Optional: the Messages API with Claude

```powershell
az account set --subscription <subscription of the Foundry resource with Claude deployments>
$env:ROUTER_CLAUDE_ACCOUNT        = "<that Foundry resource>"
$env:ROUTER_CLAUDE_RESOURCE_GROUP = "<its resource group>"
$env:ROUTER_CLAUDE_DIRECT_DEPLOYMENT = "<a Claude deployment to call directly, default claude-opus-5-5-fast>"
./scripts/s04f_messages.ps1
az account set --subscription <your test subscription>
```

It lists the resource's Claude deployments and makes the three calls of [result 3](#result-3-the-messages-api-routed-claude-models).

### 7. Turn your run into numbers

```powershell
python scripts/build_results.py --run out --out out/summary.json
```

```text
BUILD_RESULTS=WRITTEN out\summary.json (<n> chars)
```

`out/summary.json` has the same keys as [`results/summary.json`](results/summary.json), so you can compare your run with ours line by line. For each stage the script takes the latest log that ends with its PASS or DONE line; when a log, a table or a value it needs is missing, it stops with `BUILD_RESULTS=FAIL <what is missing>` instead of filling the gap. Only step 6, which is optional, may be missing; `messages_api_claude` is then `null`. Without arguments it rebuilds `results/summary.json` from `results/`; `--check` tells whether the committed file is current.

### 8. Remove what the steps created

```powershell
./scripts/remove.ps1           # lists what is in the resource group
./scripts/remove.ps1 -Delete   # deletes the group and purges the Foundry resource
```

It ends with `REMOVE=PASS` when the group is gone and no soft-deleted Foundry resource is left. It deletes the whole resource group, so point `ROUTER_RESOURCE_GROUP` at a group that holds nothing else. We kept our resources and did not run the delete mode.

### If a step stops

| What you see | What it means | What to do |
|---|---|---|
| `Set the environment variable <NAME> (README, step 2)` | a variable of step 2 is missing | set it and run the step again |
| HTTP 401 or 403 from the Foundry resource right after step 3 | your Foundry User role is not in effect yet | `s04_router_calls.ps1` retries every 20 s; if it gives up, wait a few minutes and run it again |
| `Failed to list key. disableLocalAuth is set to be true` | the Foundry resource has local keys off | expected: the scripts call it with an Entra token |
| `s04_router_setup.ps1 -Claude` stops: the Claude deployments need organization, industry and country, or the router deployment refuses Claude models that have no deployment | on 30 November the Claude deployments failed first | deploy the Claude models successfully before adding them to the subset, or run without `-Claude` |
| Marketplace error `This subscription is internal or sandbox` when deploying Claude | the subscription cannot buy Marketplace offers | skip `-Claude` and step 6, or use another subscription |
