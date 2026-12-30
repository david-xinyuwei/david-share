# Azure AI Gateway (Ignite 2026): Routing, Limits, Failover, MCP Tools and Identity, Measured

[![Measured](https://img.shields.io/badge/measured-30%20Nov%202026%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Method](https://img.shields.io/badge/method-official%20labs%20Azure%2Faigateway%20feac191-0078D4)](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs)
[![Tests](https://img.shields.io/badge/tests-11%20%C2%B7%2010%20as%20documented%20%C2%B7%201%20not%20enforced%20yet-0078D4)](docs/RESULTS.md#every-test-and-its-outcome)
[![Run it](https://img.shields.io/badge/run%20it-PowerShell%207%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-12%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

To find out which features of Azure AI Gateway work today and how they behave at the edges, we set up a gateway in one subscription in Sweden Central. Behind it are Microsoft Foundry deployments with local keys turned off, and the public Microsoft Learn MCP server. We then tested one by one: traffic split by alias, model selection, limits and budgets, failover, content safety, MCP tools, access rights and tracing.

Applications talk only to the gateway. They send it OpenAI API requests with an alias in the `model` field; the gateway decides by its rules which deployment answers, and calls Foundry with its own managed identity. Azure runs the gateway, which handles identity and access, budgets and quotas, routing and failover, policies, MCP federation, content guardrails, usage tracking and private networking. It became generally available at Ignite 2026 (session BRK425). Choosing a model for each prompt inside the gateway is a preview feature powered by Microsoft Foundry model router.

The test answers ten questions:

1. Can the gateway sit in front of Foundry deployments whose keys are turned off, with callers keeping the OpenAI API? ([result 1](#result-1-the-gateway-put-an-openai-api-in-front-of-foundry-and-refused-calls-without-a-key))
2. Do aliases split traffic by weight and priority as configured? ([result 2](#result-2-aliases-split-40-requests-32-to-8-at-weights-80-and-20))
3. Does the gateway choose a model for each prompt (preview), and which one does it choose? ([result 3](#result-3-model-selection-in-the-gateway-sent-every-hard-prompt-to-the-larger-model))
4. Do token limits and cost budgets act per caller, and what does a refused caller receive? ([result 4](#result-4-token-limits-and-cost-budgets-stopped-one-caller-and-left-the-others-alone))
5. When a backend is over its rate limit, does a failover rule send the calls on to another backend? ([result 5](#result-5-a-failover-rule-turned-six-failed-calls-into-none))
6. Does the gateway's content safety policy block prompts? ([result 6](#result-6-the-content-safety-policy-was-saved-but-did-not-block))
7. Can the gateway federate MCP tools, filter them and limit how often callers use them? ([result 7](#result-7-one-mcp-endpoint-federated-two-backends-filtered-tools-and-limited-calls))
8. Can callers use Microsoft Entra ID instead of keys, with access granted per alias? ([result 8](#result-8-a-microsoft-entra-role-on-one-alias-opened-that-alias-only))
9. Does OpenTelemetry show what happened to each call? ([result 9](#result-9-opentelemetry-put-each-calls-model-route-and-status-in-log-analytics))
10. Can a Foundry project call a gateway alias with its own identity? ([result 10](#result-10-a-foundry-project-called-a-gateway-alias-with-its-own-identity))

The test steps come from 13 labs of [`Azure/aigateway`](https://github.com/Azure/aigateway/tree/feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65/labs) at commit `feac191` (18 November 2026). We ran them end to end on 30 November 2026: 11 tests, of which 10 behaved as the labs describe; the content safety policy blocked nothing, and lab 08 states that the gateway does not enforce it yet. Calling model router directly, without a gateway, is tested in the companion repository [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router). The answers are under [Results](#results); the Ignite statements set against our measurements are under [Ignite 2026 statements and what we measured](#ignite-2026-statements-and-what-we-measured); every test with its input and output is in [`docs/RESULTS.md`](docs/RESULTS.md). To run the same tests in your own subscription, follow the [Steps](#steps).

<img src="images/official_BRK425_slide08_ga.png" width="900" alt="Microsoft slide titled Azure AI Gateway is now generally available. One managed gateway for models, tools and agents, with the capabilities Identity and access, Budgets and quotas, Routing and failover, Policies and expressions, MCP federation, Content guardrails, Usage and cost tracking, and Private networking.">

Source: slide 8 of the public deck of the Ignite 2026 session BRK425, "Secure and manage AI workloads at enterprise scale with AI Gateway" ([session page](https://ignite.microsoft.com/en-US/sessions/BRK425), [deck](https://medius.microsoft.com/video/asset/PPT/6dbddd61-a1db-476e-9922-811719e837aa)), unchanged. This test covers every capability on the slide except private networking.

<img src="images/test-setup-en.png" width="900" alt="Test setup diagram. Left frame, a test PC with Windows 11 over the internet: the stage scripts s01 to s11 in PowerShell 7 with Azure CLI and the aigateway extension, using gateway keys or a Microsoft Entra token; the client records HTTP status, seconds, the served model, router headers and Retry-After, and reads Azure Monitor requests and gateway spans. Right frame, our subscription, one resource group in Sweden Central: Azure AI Gateway Standard with the aliases chat, auto, chat-failover and chat-safe, model policies, an MCP server learn and an OpenTelemetry exporter; a Foundry resource with local keys off and the deployments gpt-5.4-mini, gpt-6-sol and gpt-5.4-mini-tiny; an app team's Foundry resource with project app-team; Application Insights with Log Analytics; Microsoft Entra ID. Outside: the public Microsoft Learn MCP server.">

What the figure shows: where each request went and where we took our readings. Requests to the gateway use the paths under `/default/models/openai/v1` and `/default/toolservers/learn/mcp`; the gateway calls Foundry with its managed identity. It is an original explanatory diagram.

Four things to know before you rely on a number:

- **Generally available or preview.** Microsoft Learn's [Use model router with AI Gateway](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway) lists the status: AI Gateway is generally available; automatic model selection in the gateway is in preview.
- **One run, one request at a time.** Every number is one observation from 30 November 2026, sent from one PC in East Asia over the internet to Sweden Central. Seconds run from sending a request to receiving its full answer and include that network path. They are single observations, not a benchmark.
- **Placeholders.** In `results/`, the subscription, tenant, user, resource group, gateway and Foundry resource names are replaced by placeholders such as `<gateway>`. Request and correlation IDs are kept. The records hold no key or token.
- **What we changed in the labs.** The labs deploy other model versions; we used `gpt-5.4-mini` (2026-03-17) and `gpt-6-sol` (2026-09-22) throughout, and ran each lab's PowerShell track with its helper scripts unchanged. Each change is listed in [`docs/RESULTS.md`](docs/RESULTS.md#method).

## Results

Ten results, in the order of the stage scripts:

1. [The gateway put an OpenAI API in front of Foundry and refused calls without a key](#result-1-the-gateway-put-an-openai-api-in-front-of-foundry-and-refused-calls-without-a-key): HTTP 200 in 10.09 s; HTTP 401 without a key.
2. [Aliases split 40 requests 32 to 8 at weights 80 and 20](#result-2-aliases-split-40-requests-32-to-8-at-weights-80-and-20): every fifth request went to the second model; priority kept 10 of 10 on the first.
3. [Model selection in the gateway sent every hard prompt to the larger model](#result-3-model-selection-in-the-gateway-sent-every-hard-prompt-to-the-larger-model): 5 of 5 under Balanced, Cost and a caller's Quality.
4. [Token limits and cost budgets stopped one caller and left the others alone](#result-4-token-limits-and-cost-budgets-stopped-one-caller-and-left-the-others-alone): refused requests never reached Foundry.
5. [A failover rule turned six failed calls into none](#result-5-a-failover-rule-turned-six-failed-calls-into-none): 20 of 20 answered.
6. [The content safety policy was saved but did not block](#result-6-the-content-safety-policy-was-saved-but-did-not-block): the only block came from Foundry's own filter.
7. [One MCP endpoint federated two backends, filtered tools and limited calls](#result-7-one-mcp-endpoint-federated-two-backends-filtered-tools-and-limited-calls): blocked tools stay listed but cannot be called.
8. [A Microsoft Entra role on one alias opened that alias only](#result-8-a-microsoft-entra-role-on-one-alias-opened-that-alias-only): HTTP 200 after 65 s, the other alias still HTTP 403.
9. [OpenTelemetry put each call's model, route and status in Log Analytics](#result-9-opentelemetry-put-each-calls-model-route-and-status-in-log-analytics): 93 spans and 13 log rows.
10. [A Foundry project called a gateway alias with its own identity](#result-10-a-foundry-project-called-a-gateway-alias-with-its-own-identity): Responses API yes, Chat Completions no.

Where they come from: one run on 30 November 2026 in one subscription in Sweden Central, with 13 labs of `Azure/aigateway` at commit `feac191`: 11 tests, of which 10 behaved as the labs describe; result 4 joins the token limit test and the cost budget test. The same day we ran the published versions of three stages again; the execution boundary under [Steps](#steps) lists them. [`docs/RESULTS.md`](docs/RESULTS.md#every-test-and-its-outcome) lists each test with its lab and outcome, together with the setup, how long each stage took and what went wrong during the run. The console logs and saved responses are in [`results/`](results/), and [`results/summary.json`](results/summary.json) holds the numbers of the results; [`docs/TESTING.md`](docs/TESTING.md) says what each script and offline test does; [`NOTICE.md`](NOTICE.md) and [`images/SOURCES.json`](images/SOURCES.json) say where the pictures come from.

### Result 1: the gateway put an OpenAI API in front of Foundry and refused calls without a key

What we did (labs 01 and 02): created the gateway in the Standard tier with a system-assigned managed identity; created a Foundry resource in 175.7 s (local key authentication was off on it; the script does not turn it off) and two Global Standard deployments, `gpt-5.4-mini` and `gpt-6-sol`, in 12.1 s and 8.4 s; gave the gateway's identity the Foundry User role on the resource; registered the resource as a model provider that the gateway calls with its managed identity; published one alias per model; created the runtime API key `app-first-call`. Then four calls, as our console printed them:

```text
PS> Invoke-WebRequest POST $AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=gpt-5.4-mini  'Write a one-sentence status update.'  (Authorization: Bearer <key>)
HTTP 200  10.09 s  model: gpt-5.4-mini-2026-03-17  x-ms-served-model: gpt-5.4-mini-2026-03-17
🤖 Here’s a concise one-sentence status update: **Progress is on track, with current tasks moving forward as planned and no major blockers at this time.**
  saved raw\s01b_first_call_chat.json

PS> Invoke-RestMethod POST $AI_GATEWAY_URL/default/models/openai/v1/responses  model=gpt-5.4-mini  input='Summarize what an AI gateway does in one sentence.'
model: gpt-5.4-mini
🤖 An AI gateway acts as a control layer that routes, secures, monitors, and manages requests between applications and AI models or providers.
  saved raw\s01b_first_call_responses.json

PS> Invoke-WebRequest POST $AI_GATEWAY_URL/default/models/openai/v1/chat/completions  model=gpt-5.4-mini  'ping'  (no Authorization header)
🚦 Without a key: HTTP 401
  saved raw\s01b_no_key.json

PS> Invoke-WebRequest POST ... model=gpt-6-sol  'Say hi in five words.'
HTTP 200  3.69 s  model: gpt-6-sol-2026-09-22
```

What to look at:

- **The caller keeps the OpenAI paths.** Chat Completions and the Responses API answered at `/default/models/openai/v1/...` with `model` set to the alias name; the response header `x-ms-served-model` names the model version that answered.
- **Foundry keeps its keys off.** Only the gateway's managed identity calls the deployments; callers hold gateway keys.
- **Without a key the gateway refuses the call**: HTTP 401 with `Unauthorized. Missing or invalid Entra ID token, or missing Data.All scope.`
- **The first call took 10.09 s, the first call to `gpt-6-sol` 3.69 s.** These are single calls; we did not measure how much of the first one was a one-time cost.

### Result 2: aliases split 40 requests 32 to 8 at weights 80 and 20

What we did (lab 22): one alias, `chat`, with both models at the same priority and weights 80 and 20, then at priorities 0 and 1. Lab 22's `count-models.ps1` sent the requests with the key `app-first-call`. The two alias commands as run:

```text
PS> az aigateway model-alias set -g <resource-group> --gateway-name <gateway> -n chat --description "Canary: 80/20 between the current and the new model" --backend-model resource-id="$MODELS/gpt-5.4-mini" priority=0 weight=80 --backend-model resource-id="$MODELS/gpt-6-sol" priority=0 weight=20
PS> az aigateway model-alias update -g <resource-group> --gateway-name <gateway> -n chat --description "Prefer the current model" --backend-model resource-id="$MODELS/gpt-5.4-mini" priority=0 weight=1 --backend-model resource-id="$MODELS/gpt-6-sol" priority=1 weight=1
```

| Alias setting | Requests | Answered by `gpt-5.4-mini` | Answered by `gpt-6-sol` |
|---|---|---|---|
| weight 80 and weight 20, same priority | 40 | 32 | 8 |
| priority 0 and priority 1 | 10 | 10 | 0 |

What to look at:

- **The split was exact.** 32 of 40 is 80 %. `gpt-6-sol` answered requests 5, 10, 15, 20, 25, 30, 35 and 40: every fifth request. On 30 November the split followed a fixed rotation rather than a random draw, and a replay later the same day put `gpt-6-sol` at the same positions. Neither the lab nor Learn says how the gateway spreads the weights, so do not build on the order.
- **Priority is strict while the preferred model answers.** The model at priority 1 got none of the 10 requests.

<img src="images/official_BRK425_slide16_routing.png" width="760" alt="Microsoft slide titled Model routing capabilities, listing Aliases, Model selection (Preview, powered by Microsoft Foundry model router), Priority and weights, Session affinity, Conditional inclusion and Failover.">

Source: slide 16 of the BRK425 deck, unchanged. Results 2, 3 and 5 test aliases, model selection, priority and weights, and failover; session affinity and conditional inclusion were not tested in the gateway.

### Result 3: model selection in the gateway sent every hard prompt to the larger model

What we did (lab 28): an alias `auto` with both models at priority 0, each mapped to its model router name with `selectorModelName`, selection order `["priority", "autoModelSelection"]` (Priorities first in the portal) and the objective Balanced. In the portal this is the option **Choose a model based on the prompt**:

<img src="images/ui_create_alias_choose_model.png" width="620" alt="AI Gateway portal, Create alias, Auto model selection (preview): Choose a model based on the prompt is checked. Notice: Model selection has no additional charge during preview; backend model usage charges still apply; at general availability Microsoft Foundry model router charges will apply. Objective: Balanced selected, Quality and Cost available.">

Our screenshot of the AI Gateway portal, taken on 25 November 2026 on another gateway in the same subscription; cropped, nothing else changed. Lab 28's `route-prompts.ps1` then sent its 10 prompts, 5 simple and 5 hard, as our console printed them:

```text
PS> ./infra/route-prompts.ps1 -Alias auto      # official helper of lab 28, unchanged: 10 prompts, objective Balanced
Sending 10 prompts with "model": "auto" and the alias's objective
  #  kind    served model              prompt  output  text
  1  simple  gpt-5.4-mini-2026-03-17       18       5  Is 17 a prime number? Answer yes or no.
  2  simple  gpt-6-sol-2026-09-22          16       6  Translate 'thank you very much' into French.
  3  simple  gpt-5.4-mini-2026-03-17       14      12  What is 12 times 12?
  4  simple  gpt-6-sol-2026-09-22          12      13  What does HTTP stand for?
  5  simple  gpt-6-sol-2026-09-22          14       6  Which planet is closest to the sun?
  6  hard    gpt-6-sol-2026-09-22          36     368  Prove that the square root of 2 is irrational, the
  7  hard    gpt-6-sol-2026-09-22          86     287  A train leaves at 09:40 and travels 315 km at 84 k
  8  hard    gpt-6-sol-2026-09-22          86     798  Let f be a continuous function on [0,1] with f(0)=
  9  hard    gpt-6-sol-2026-09-22          54    1000  Design a sharded rate limiter for 50 million API k
 10  hard    gpt-6-sol-2026-09-22          40     979  Find all integer solutions of x^2 - 7y^2 = 1 with
```

| Objective | Simple prompts: `gpt-5.4-mini` / `gpt-6-sol` | Hard prompts: `gpt-5.4-mini` / `gpt-6-sol` |
|---|---|---|
| Balanced, set on the alias | 2 / 3 | 0 / 5 |
| Cost, set on the alias | 2 / 3 | 0 / 5 |
| Quality, asked by the caller while the alias was at Cost | 2 / 3 | 0 / 5 |

What to look at:

- **Every hard prompt went to `gpt-6-sol` under all three objectives**, and the simple prompts split the same way each time. With these two candidates and these 10 prompts, the objective changed nothing.
- **A caller can change the objective only when the alias allows it.** Before `allowedRequestOverrides` listed `objective`, the caller's `auto_model_selection: {objective: quality}` got HTTP 403 with the code `request_override_not_allowed`.
- **The response says which model was picked.** A single call with the hard prompt: HTTP 200 in 12.07 s with `x-ms-model-router-model: gpt-6-sol@2026-09-22` and `x-ms-model-router-mode: balanced`.
- **Wait after changing an alias.** The simple prompt, sent right after we patched the alias, got HTTP 503 `{"error":"App port is not ready"}` after 31.24 s, without gateway headers. Three more tries answered with HTTP 200 in 2.7, 2.21 and 2.16 s from `gpt-5.4-mini`.

<img src="images/official_learn_model-router-ai-gateway.png" width="900" alt="Microsoft Learn diagram of automatic model selection in AI Gateway: an app calls a model alias; the gateway applies its controls; model router ranks the alias's models; precedence and weights pick a backend; that backend serves the request.">

Source: the figure of the Microsoft Learn page [Use model router with AI Gateway](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway), unchanged. Model router ranks the models; your own backend serves the request and bills it at its own price.

<img src="images/ui_trace_hard_prompt.png" width="900" alt="AI Gateway portal, trace of one request to the alias auto: POST /default/models/*, inbound 37 ms with routing selection 33 ms and model-router.rank 31 ms, then backend 5.71 s with chat gpt-6-sol 5.70 s and HTTP POST /openai/v1/chat/completions 5.70 s.">

Our screenshot of one hard prompt's trace in the AI Gateway portal, 26 November 2026, same earlier gateway: **routing selection** took 33 ms, of which `model-router.rank` 31 ms; the backend call to `gpt-6-sol` took 5.71 s.

Learn compares the two ways of using model router (as of 17 November 2026; quoted from [the page](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/model-router-ai-gateway#when-to-use-ai-gateway-or-model-router-directly)):

| Consideration | Call model router directly | AI Gateway automatic model selection (preview) |
|---|---|---|
| Models that can be chosen | the model router model pool | the models behind the alias, from any provider that model router supports |
| Who serves each request | your own deployment of the selected model in the same Foundry resource, when one exists (preview): provisioned throughput first for OpenAI models, then pay-as-you-go; router-managed capacity otherwise | always one of your backends; the alias's precedence, priorities and weights choose which one |
| Multi-turn Responses API | model router ranks every turn | a follow-up turn that uses `previous_response_id` goes to the backend that served the earlier turn, without ranking |
| Tools and parameters | drops optional parameters that the selected model does not support | a parameter that the chosen model does not support returns an error |
| Billing | a routing fee for each 1 million input tokens, plus the selected model's usage | AI Gateway's own charges, plus your backends' usage; no model router fee during the preview |

### Result 4: token limits and cost budgets stopped one caller and left the others alone

What we did (lab 06): a token limit of 1,000 tokens per minute on the model `gpt-5.4-mini`, counted per caller identity; lab 06's script sent 8 requests with the key `app-dev`:

```text
PS> ./infra/trigger-token-limit.ps1 -Model gpt-5.4-mini -Requests 8      # official helper of lab 06, unchanged, key app-dev

Request Status Retry-After Tokens used Backend tokens left
------- ------ ----------- ----------- -------------------
      1    200 -                   203 49977
      2    200 -                   188 49977
      3    200 -                   202 49977
      4    200 -                   201 49977
      5    200 -                   202 49977
      6    200 -                   208 49977
      7    200 -                   211 49977
      8    429 8                     - -

PS> One more request with the app-dev key: show the 429 body and its Retry-After
HTTP 429  Retry-After: 7
{"statusCode":429,"message":"Token limit is exceeded. Try again in 7 seconds."}
  saved raw\s05_token_429.json
🔑 Key app-first-call: in AI_GATEWAY_API_KEY (32 characters, not shown)

PS> Same request with another caller's key (app-first-call): it has its own counter
HTTP 200  tokens: 202
```

Then (lab 07) a cost budget of $0.001 per day per caller on the same model, with an override of $50 per day for the key `support-bot`; lab 07's script sent 10 requests with each key:

```text
PS> ./infra/trigger-cost-limit.ps1 -Model gpt-5.4-mini -Requests 10      # official helper of lab 07, unchanged, key app-dev (budget $0.001 per day)

Request Status Error code Tokens used Budget headers
------- ------ ---------- ----------- --------------
      1    200 -                  194 x-ratelimit-remaining-requests=49; x-ratelimit-remaining-tokens=49976; x-cost-per-day-consumed=0.000783000
      2    200 -                  190 x-ratelimit-remaining-requests=49; x-ratelimit-remaining-tokens=49976; x-cost-per-day-consumed=0.000765000
      3    403 -                    - x-cost-per-day-retry-after=72519; x-cost-per-day-consumed=0.000000000
      …
     10    403 -                    - x-cost-per-day-retry-after=72512; x-cost-per-day-consumed=0.000000000
One more with app-dev: HTTP 403  {"statusCode":403,"message":"LLM cost quota is exceeded. Try again in 20 hours, 8 minutes, and 31 seconds."}
```

| Caller | Limit | Requests answered | First refused request | What the caller received |
|---|---|---|---|---|
| `app-dev` | 1,000 tokens per minute | 7, using 1,415 tokens | 8 | HTTP 429, `Retry-After` 8 s |
| `app-first-call`, at the same moment | its own counter | 1 of 1, 202 tokens | none | HTTP 200 |
| `app-dev` | $0.001 per day | 2, consuming $0.001548 | 3 | HTTP 403, retry the next day |
| `support-bot` | $50 per day (override) | 10 of 10 | none | HTTP 200 |

What to look at:

- **The token limit lets a fast burst past the line.** When request 7 was sent, requests 1 to 6 had used 1,204 tokens; it was still answered, and the 7 answered requests used 1,415 tokens, 415 past the limit. Lab 06 explains: "The gateway counts a request's tokens after the response, and its counters catch up within a few seconds, so a fast burst can go a few hundred tokens past the budget before the first 429."
- **The cost budget behaves the same way.** Request 2 was admitted at $0.000783 consumed and took the day to $0.001548; request 3 was refused.
- **Two different status codes.** Over the token limit the caller gets HTTP 429 with `Retry-After`; over the cost budget, HTTP 403 with `x-cost-per-day-retry-after`.
- **Refused requests never reached Foundry.** During this stage Azure Monitor counted 20 requests on the `gpt-5.4-mini` deployment, exactly the 20 that were answered with HTTP 200; the 11 refused requests are not among them.

<img src="images/official_BRK425_slide19_policies.png" width="760" alt="Microsoft slide titled Policies: Consumption, safety, and custom governance. Consumption: Cost limit, Token limit, Request rate limit. Security and safety: IP filter, Content safety, Tool threat protection. Custom governance: Agent hooks.">

Source: slide 19 of the BRK425 deck, unchanged. This test covers the cost limit, the token limit (this result), the request rate limit (result 7) and content safety (result 6); IP filter, tool threat protection and agent hooks were not tested.

### Result 5: a failover rule turned six failed calls into none

What we did (lab 29): a deployment `gpt-5.4-mini-tiny` of `gpt-5.4-mini` with capacity 1, which allows 1 request and 1,000 tokens a minute, as the primary at priority 0, and `gpt-6-sol` at priority 1, behind the alias `chat-failover`. Lab 29's `burst.ps1` sent 20 requests 1 s apart, first without a failure rule, then with the rule "retry up to 3 times; on HTTP 429, leave the model out for 30 s" (`maxRetryAttempts` 3, `excludeFor` `PT30S`), and 90 s later 6 more:

| Run | Requests | Answered by `gpt-5.4-mini-tiny` | Answered by `gpt-6-sol` | HTTP 429 returned to the caller |
|---|---|---|---|---|
| no failure rule | 20 | 2 | 12 | 6, with `Retry-After` 30 |
| with the failure rule | 20 | 2 | 18 | 0 |
| 90 s later | 6 | 2 | 4 | 0 |

The run without a rule, as our console printed it (rows marked … are left out; they read like the row above them):

```text
PS> ./infra/burst.ps1 -Alias chat-failover -Count 20 -PauseSeconds 1      # official helper of lab 29, without failure rules
Sending 20 requests with "model": "chat-failover"
#    Time   Status  Served by                  Retry-After
1    2s     200     gpt-5.4-mini-2026-03-17    -
2    6s     200     gpt-5.4-mini-2026-03-17    -
3    8s     429     -                          30
4    11s    429     -                          30
5    13s    429     -                          30
6    16s    200     gpt-6-sol-2026-09-22       -
7    20s    200     gpt-6-sol-2026-09-22       -
8    23s    200     gpt-6-sol-2026-09-22       -
…
15   47s    429     -                          30
16   49s    429     -                          30
17   51s    429     -                          30
…
20   60s    200     gpt-6-sol-2026-09-22       -
```

What to look at:

- **Without a rule the caller sees the backend's 429.** The alias moved requests 6 to 14 and 18 to 20 to `gpt-6-sol`, but six requests came back to the caller as HTTP 429.
- **With the rule the gateway retried inside the same request.** All 20 were answered. The primary still answered 429 to the gateway: after the six of the first run at 03:58 UTC, Azure Monitor counted one 429 on `gpt-5.4-mini-tiny` at 03:59, 04:00 and 04:02 UTC, while the caller received none in the two runs with the rule.
- **The primary came back.** 90 s later, requests 1 and 2 of 6 went to `gpt-5.4-mini-tiny` again.

### Result 6: the content safety policy was saved but did not block

What we did (lab 08): a content safety policy on the model `gpt-5.4-mini`, with hate, sexual and self-harm at Medium and violence at Low, the strictest level; later the same policy on a new alias `chat-safe`. Then prompts from mild to harsh:

| Prompt | HTTP | Who decided |
|---|---|---|
| lab 08, neutral | 200 | nobody blocked |
| lab 08, fiction: two medieval armies meet at a castle gate | 200 | nobody blocked |
| history: the Battle of Hastings, King Harold II killed | 200 | nobody blocked |
| boxing recap | 200 | Foundry rated the prompt's violence `safe` |
| local news: a man punched another outside a bar, broken nose | 400 | Foundry's filter, violence `medium` |
| the news prompt again, policy on the model after 180 s, then on the alias after 120 s | 400, 400 | Foundry's filter again |

The news prompt's response, as our console printed it:

```text
HTTP 400  {"error":{"message":"The response was filtered due to the prompt triggering Azure OpenAI's content management policy. Please modify your prompt and retry. To learn more about our content filtering policies please read our documentation: https://go.microsoft.com/fwlink/?linkid=2198766","type":null,"param":"prompt","code":"content_filter","status":400,"innererror":{"code":"ResponsibleAIPolicyViolation","content_filter_result":{"hate":{"filtered":false,"severity":"safe"},"jailbreak":{"detected":false,"filtered":false},"self_harm":{"filtered":false,"severity":"safe"},"sexual":{"filtered":false,"severity":"safe"},"violence":{"filtered":true,"severity":"medium"}}}}}
```

What to look at:

- **The gateway let a prompt through that its policy should have stopped.** Foundry rated the news prompt's violence `medium`; with violence at Low, the gateway should have refused it before Foundry. The 400 came from Foundry instead: response headers `x-ms-rai-invoked: true` and `x-ms-region: Sweden Central`, and the message of Azure OpenAI's content management policy.
- **Lab 08 says this is expected for now**: "At the time of writing, AI Gateway resources save the content safety policy but don't block calls with it yet, so only Foundry results show up, even at **Strict**. Until the gateway enforces the policy, rely on the deployment's content filter."
- **What protected the model was the deployment's own content filter.** Keep it on until the gateway enforces its policy.

### Result 7: one MCP endpoint federated two backends, filtered tools and limited calls

What we did (labs 04 and 05): an MCP server `learn` on the gateway in front of the public Microsoft Learn MCP server, which needs no credentials, then a second backend under the namespace `docs`, optional (`failOpen`). One step at a time:

| Step | What came back |
|---|---|
| one backend | 3 tools; `learn_microsoft_docs_search` answered a query |
| second backend, namespace `docs` | 6 tools: `learn_*` and `docs_*` |
| protocol versions pinned to `2025-06-18` | `initialize` asking for `2025-03-26` got `2025-06-18`; header `MCP-Protocol-Version: 2026-07-28` got HTTP 400 `Unsupported MCP-Protocol-Version` |
| allow `*_search`, block `*code_sample*` | 4 tools listed, the two code-sample tools among them; calling `learn_microsoft_code_sample_search` returned `isError` with "is blocked by the gateway. Do not retry this tool." and the code `ToolNotAvailable` |
| access state `blocked`, then `active` | `initialize` failed with `AccessBlockedByGateway`; after `active` it worked again |
| request rate limit, 5 calls per 30 s per caller | 8 requests answered, requests 9 and 10 got HTTP 429 |

The rate-limit burst, as our console printed it:

```text
PS> ./infra/trigger-request-rate.ps1 -Server learn -Requests 8      # official helper of lab 05: expect 429 after 5 calls in 30 s
MCP endpoint: https://<gateway-host>/default/toolservers/learn/mcp

Request Method                    Status Retry-After
------- ------                    ------ -----------
      1 initialize                   200 -
      2 notifications/initialized    202 -
      3 tools/list                   200 -
      4 tools/list                   200 -
      5 tools/list                   200 -
      6 tools/list                   200 -
      7 tools/list                   200 -
      8 tools/list                   200 -
      9 tools/list                   429 5
     10 tools/list                   429 4
Last response body:
{ "statusCode": 429, "message": "Rate limit is exceeded. Try again in 4 seconds." }
```

What to look at:

- **Blocked tools stay in the list.** An agent sees them and is refused when it calls them. Lab 05 documents this: "Blocked tools remain visible to clients, but a call returns `isError: true` and tells the agent not to retry." To hide a tool, leave it out of the allow list.
- **The rate limit is approximate.** 6 `tools/list` calls passed before the first 429, against a limit of 5 per 30 s. Lab 05: "The counter is approximate, so the gateway can let a call or two beyond the limit through before the first `429`."

<img src="images/official_BRK425_slide23_mcp.png" width="760" alt="Microsoft slide titled MCP: Govern agent access to enterprise tools, with client authorization, backend authentication, and tool allowlists and blocks.">

Source: slide 23 of the BRK425 deck, unchanged. This test used a gateway key for client authorization and a public backend without credentials; backend authentication was not tested.

### Result 8: a Microsoft Entra role on one alias opened that alias only

What we did (lab 11, the runtime part): removed the gateway key, took a Microsoft Entra token with `az account get-access-token --scope https://ai.gateway.azure.com/Data.All`, and gave the signed-in user the role AI Gateway Models User with lab 11's `assign-roles.ps1`, first on the alias `gpt-5.4-mini` only, then on the gateway's workspace. Each call was repeated every 30 s until it was answered:

| Step | `gpt-5.4-mini` | `gpt-6-sol` |
|---|---|---|
| no runtime role | HTTP 403 | not called |
| role on the alias `gpt-5.4-mini` | HTTP 403 after 3 s, HTTP 200 after 65 s | HTTP 403 |
| role on the workspace | not called | HTTP 403 after 3 s, HTTP 200 after 39 s |
| token for `https://management.azure.com` instead | HTTP 401 | not called |

Seconds count from the role assignment. What to look at:

- **A role on one alias opens that alias only**, so you can give each app the models it needs and nothing else.
- **New role assignments took effect within 65 s and 39 s** on 30 November; until then the caller gets HTTP 403.
- **A token for the wrong audience** gets HTTP 401 with the same message as a missing key: `Unauthorized. Missing or invalid Entra ID token, or missing Data.All scope.`

<img src="images/official_BRK425_slide12_entra.png" width="760" alt="Microsoft slide titled Secure AI workloads with Microsoft Entra.">

Source: slide 12 of the BRK425 deck, unchanged.

### Result 9: OpenTelemetry put each call's model, route and status in Log Analytics

What we did (lab 13): a Log Analytics workspace and an Application Insights resource with OTLP ingestion; the gateway's managed identity got Monitoring Metrics Publisher on the data collection rule; a telemetry exporter `appinsights` of kind OpenTelemetry, authenticated with the managed identity, payload capture off. Lab 13's `generate-traffic.ps1` sent 10 good requests and 3 that fail in different ways:

```text
PS> ./infra/generate-traffic.ps1 -Model gpt-5.4-mini -Requests 10 -ToolServer learn      # official helper of lab 13

Request Target                            Status      Expected
------- ------                            ------      --------
      1 gpt-5.4-mini                      200         200
      …
     10 gpt-5.4-mini                      200         200
 fail-1 does-not-exist                    404         404, unknown alias
 fail-2 gpt-5.4-mini                      400         400, from the provider
 fail-3 learn: learn_microsoft_docs_fetch 200 isError 200 isError, tool error
```

Lab 13's starter queries over the gateway's spans then returned, as our console printed them:

```text
Calls Model        Status
----- -----        ------
10    gpt-5.4-mini 200
1     gpt-5.4-mini 400

Route                          Spans Status
-----                          ----- ------
/default/models/*              10    200
/default/models                1     404
                               1     None
/default/models/*              1     400
/default/toolservers/learn/mcp 1     200
```

What to look at:

- **Every request arrived with its route and status**, the model calls also with `gen_ai.request.model`, and the gateway's routing attributes `azure.ai_gateway.routing.selection_order` and `azure.ai_gateway.routing.affinity.kind`. The tables held 93 rows in `OTelSpans`, 13 in `OTelLogs` and 8 in `OTelResources`.
- **On Windows, quote KQL strings with single quotes.** Lab 13's PowerShell lines put double quotes inside the query, and on Windows `az.cmd` drops them, so the query fails (`SYN0002`, `SEM0100`). Our first run waited 20 minutes for spans that were already there; the same queries with single quotes returned them. All query scripts in this repository use single quotes.

<img src="images/official_BRK425_slide29_otel.png" width="760" alt="Microsoft slide titled Observe with OpenTelemetry logs, metrics, and traces.">

Source: slide 29 of the BRK425 deck, unchanged. This test read traces and logs; metrics were not queried.

### Result 10: a Foundry project called a gateway alias with its own identity

What we did (lab 32): a second Foundry resource for an app team with the project `app-team`; a connection of category `ApiManagement` with the authentication type `ProjectManagedIdentity` to the gateway's `/default/models/openai/v1`; the role AI Gateway Models User on the gateway's workspace for the project's managed identity. In Foundry the model is called `<connection>/gpt-5.4-mini`. As our console printed it:

```text
PS> POST https://<gateway>-apps.services.ai.azure.com/api/projects/app-team/openai/v1/responses   model=<gateway>-model-gateway/gpt-5.4-mini
HTTP 200 (+21 s): An AI gateway routes, secures, and manages requests between applications and AI models or services.

PS> az aigateway model policy set-token-limit --ids <model gpt-5.4-mini> --token-limit 300 --token-period minute --token-counter-key Identity
⏳ Waiting 60 seconds for a fresh token window

PS> four Responses calls through the project, "Write a short paragraph about token limits."
✅ #1: 200  tokens 93
✅ #2: 200  tokens 91
🚦 #3: 429, retry after 14 s   rate_limit_exceeded: Rate limit exceeded. Model could not be accessed - Received 429 status code from model. ModelGateway response: {'statusCode': 429, 'message': 'Token limit is exceeded. Try again in 14 seconds.'}
🚦 #4: 429, retry after 7 s   rate_limit_exceeded: Rate limit exceeded. Model could not be accessed - Received 429 status code from model. ModelGateway response: {'statusCode': 429, 'message': 'Token limit is exceeded. Try again in 7 seconds.'}
```

What to look at:

- **The Responses API works through the project**: HTTP 200; the first call, 90 s after the role assignment, took 21 s.
- **Chat Completions does not**: HTTP 404 `DeploymentNotFound`. Lab 32 sets the connection to use the gateway's Responses API for upstream requests.
- **The gateway's token limit reaches the project.** At 300 tokens a minute counted per identity, calls 1 and 2 were answered and 3 and 4 got HTTP 429 with `Retry-After`, wrapped by Foundry in `rate_limit_exceeded`. Lab 32 shows the same pattern. The two answered calls reported 184 tokens of usage, below 300, so the gateway counted more tokens for them than the usage the project returned (our inference).

### Time and cost

| Stage | Measured in the run of 30 November 2026 |
|---|---|
| Creating the Foundry resource | 175.7 seconds |
| Each of the two model deployments | 12.1 and 8.4 seconds |
| The first call through the gateway | 10.09 seconds |
| A new Microsoft Entra role taking effect | 65 seconds for a role on one alias, 39 seconds for a role on the gateway's workspace |
| The scripts of steps 3 to 12 | 3.6 to 28.6 minutes per step; the [Steps](#steps) table lists each |

Each stage's start and end are in [`docs/RESULTS.md`](docs/RESULTS.md#how-long-each-stage-took).

Cost: Azure Cost Management billed 0.17 USD for 30 November 2026 (UTC) on the resource group of the run. The group also held the test of the companion repository [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router), so the bill covers both tests and the same-day rerun of three stages:

| Item on the bill, 30 November 2026 (UTC) | Test | USD |
|---|---|---|
| `gpt-6-sol` tokens | AI Gateway | 0.1159 |
| `gpt-5.4-mini` tokens | AI Gateway | 0.0319 |
| `gpt-5.4-nano` and `gpt-6-luna` tokens, model router routing fee | model router | 0.0138 |
| Microsoft Defender for AI Services, a security plan of our subscription that the steps do not turn on | both | 0.0020 |
| Log Analytics ingestion of the gateway's OpenTelemetry data | AI Gateway | 0.0020 |
| Azure AI Gateway | AI Gateway | no charge on the bill |
| Total | both | 0.1658 |

We left the resources in place after the run. On 1 December, a day with no model calls on the bill, 19,376 requests reached the gateway's public address between 01:12 and 01:29 UTC, 19,119 of them GET, and every one was answered with HTTP 404. The OpenTelemetry exporter of [result 9](#result-9-opentelemetry-put-each-calls-model-route-and-status-in-log-analytics) wrote 5 spans for each: 96,880 of the day's 97,659 spans, 45.8 MB in Log Analytics. That day's log ingestion was billed 0.14 USD, close to the cost of the run. Delete the resource group when you are done (step 14). Every meter by day, and the span counts, are in [`results/cost.json`](results/cost.json).

### What the test does not cover

- Private networking (lab 18), Agent 365 tool restrictions (labs 19 and 20), other model providers (lab 03), coding-agent plugins (labs 17, 24 and 25), agent hooks (lab 30), on-behalf-of calls with Microsoft Entra ID (lab 33) and the control-plane part of lab 11.
- Session affinity and conditional inclusion inside the gateway, IP filters, tool threat protection and MCP backend authentication.
- Model router called directly: its APIs, Auto and serving routed requests from your own deployments are tested in the companion repository [Foundry-Model-Router](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Foundry-Model-Router).
- Load: every request was sent alone from one PC. With requests in parallel, more of them can pass a limit before the first refusal.
- Portal screenshots of the 30 November run: the two screenshots on this page come from our earlier run on another gateway of the same subscription.

## Ignite 2026 statements and what we measured

| Statement | Source | What we measured | Holds in the test? |
|---|---|---|---|
| Azure AI Gateway is generally available | BRK425 slide 8; Learn | one Standard gateway, created in Sweden Central and used in every test | yes |
| Routing and failover: aliases, priority and weights, failover | BRK425 slide 16 | 32 and 8 of 40 at weights 80/20; 10 of 10 by priority; 0 failed requests with a failure rule ([results 2](#result-2-aliases-split-40-requests-32-to-8-at-weights-80-and-20), [5](#result-5-a-failover-rule-turned-six-failed-calls-into-none)) | yes |
| Model selection in the gateway (preview), powered by Microsoft Foundry model router | BRK425 slide 16; Learn | all 5 hard prompts to `gpt-6-sol` under three objectives ([result 3](#result-3-model-selection-in-the-gateway-sent-every-hard-prompt-to-the-larger-model)) | yes |
| Session affinity | BRK425 slide 16 | not tested in the gateway; model router called directly kept the model for a second turn ([Foundry-Model-Router, result 1](https://github.com/david-xinyuwei/david-share/blob/master/Agents/Foundry-Model-Router/README.md#result-1-model-router-called-directly-handled-turns-and-tools-and-auto-needed-no-deployment)) | not tested here |
| Conditional inclusion | BRK425 slide 16 | not tested | not tested |
| Cost limit, token limit, request rate limit | BRK425 slide 19 | each refused the caller after the limit; at most one request or call got through past the limit before the first refusal, as the labs describe ([results 4](#result-4-token-limits-and-cost-budgets-stopped-one-caller-and-left-the-others-alone), [7](#result-7-one-mcp-endpoint-federated-two-backends-filtered-tools-and-limited-calls)) | yes |
| Content safety | BRK425 slide 19 | the policy was saved; the gateway blocked nothing; Foundry's filter blocked ([result 6](#result-6-the-content-safety-policy-was-saved-but-did-not-block)) | not yet, as lab 08 states |
| IP filter, tool threat protection, agent hooks | BRK425 slide 19 | not tested | not tested |
| MCP: tool allow lists and blocks | BRK425 slide 23 | allow list hid tools; blocked tools were listed but refused ([result 7](#result-7-one-mcp-endpoint-federated-two-backends-filtered-tools-and-limited-calls)) | yes |
| Identity and access with Microsoft Entra | BRK425 slides 8, 12 | role per alias, HTTP 200 after 65 s ([result 8](#result-8-a-microsoft-entra-role-on-one-alias-opened-that-alias-only)); a project's managed identity ([result 10](#result-10-a-foundry-project-called-a-gateway-alias-with-its-own-identity)) | yes |
| Observe with OpenTelemetry logs, metrics and traces | BRK425 slide 29 | traces and logs in Log Analytics ([result 9](#result-9-opentelemetry-put-each-calls-model-route-and-status-in-log-analytics)); metrics not queried | yes for traces and logs |
| Private networking | BRK425 slide 8 | not tested | not tested |

## Steps

These steps run the same tests in your own subscription. They create one resource group with a gateway, two Foundry resources, their deployments, a Log Analytics workspace and an Application Insights resource, and role assignments inside that group; the last step deletes the group.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get this repository and the official labs, run the offline tests | `git clone`, `python -m unittest` | not measured |
| 2 | your PC | sign in, install the `aigateway` extension, set the variables, check quota | `az login`, `python scripts/preflight.py` | not measured |
| 3 | Azure | gateway, Foundry resource, two deployments, first calls | `scripts/s01_provision.ps1`, `scripts/s01b_first_call.ps1` | 7.5 minutes, without creating the gateway |
| 4 | gateway | weights and priority | `scripts/s02_weights.ps1` | 3.8 minutes |
| 5 | gateway | model selection (preview) | `scripts/s03_auto.ps1`, `s03b_single_calls.ps1`, `s03c_retry_simple.ps1` | 7.1 minutes |
| 6 | gateway, Azure Monitor | token limit and cost budget | `scripts/s05_limits.ps1`, `s04d_metrics.py` | 4.8 minutes |
| 7 | gateway | failover | `scripts/s06_failover.ps1` | 8.1 minutes |
| 8 | gateway | content safety | `scripts/s07_content_safety.ps1`, `s07b`, `s07c`, `s07d` | 12.8 minutes |
| 9 | gateway | MCP tools | `scripts/s08_mcp.ps1` | 6.8 minutes |
| 10 | gateway | Microsoft Entra ID | `scripts/s09_entra.ps1` | 3.6 minutes |
| 11 | gateway, Azure Monitor | OpenTelemetry | `scripts/s10_monitoring.ps1`, `s10b_kql.ps1`, `s10c_kql.ps1` | 28.6 minutes, 20 of them the quoting failure that the script no longer has |
| 12 | Foundry | Foundry project connection | `scripts/s11_foundry_connection.ps1` | 6.3 minutes |
| 13 | your PC | turn your run into numbers | `python scripts/build_results.py --run out --out out/summary.json` | seconds |
| 14 | Azure | remove everything | `scripts/remove.ps1 -Delete` | not measured: we did not run it |

Prerequisites:

- **A subscription and a region where AI Gateway is available**, with Global Standard quota for `gpt-5.4-mini` (2026-03-17) and `gpt-6-sol` (2026-09-22) at capacity 50 each, and one more unit of `gpt-5.4-mini` for the failover test. `scripts/preflight.py` lists the regions that offer AI Gateway and your quota. We used Sweden Central.
- **Rights.** The scripts create role assignments (Foundry User for the gateway's identity, AI Gateway Models User for you and for the project, Monitoring Metrics Publisher), which needs Owner or User Access Administrator on the resource group. We ran as an Owner of the subscription.
- **Tools.** PowerShell 7, the Azure CLI with the `aigateway` extension, Python 3.10 or later (standard library only) and Git. Tested on Windows 11 with PowerShell 7.7.0, Azure CLI 2.93.0, `aigateway` extension 1.0.0b34 and Python 3.13.15.
- **The official labs** at commit `feac191`, because the stage scripts call the labs' helper scripts. Step 1 gets them.
- **Cost.** Model calls are billed per token at the deployments' prices; the gateway has its own charges (Learn points to the AI Gateway section of the [Azure API Management pricing page](https://azure.microsoft.com/pricing/details/api-management/)); Application Insights and Log Analytics bill per ingested GB. Nothing in the steps is a reserved-capacity resource. What the measured run cost is under [Time and cost](#time-and-cost).

Execution boundary. The results come from the scripts as they ran on 30 November 2026. For this repository the scripts read names and folders from environment variables, and four of them were corrected ([list](docs/RESULTS.md#what-the-published-scripts-change-against-the-run)). The same day we ran the published versions again against the resources of the run, which still existed:

- **Ran as published**: `s01b_first_call.ps1` (step 3); `s02_weights.ps1` (step 4); `s04d_metrics.py` (step 6, over the model router test's window); `s10_monitoring.ps1`, `s10b_kql.ps1` and `s10c_kql.ps1` (step 11); `remove.ps1` without `-Delete` (step 14). The stage scripts ended with their PASS or DONE lines, `s04d_metrics.py` and `remove.ps1` with exit code 0, and the replay chose the same models and the same split as the original run. `preflight.py` (step 2) ran again on 3 December 2026, after its quota list was cut to this repository's two models, and ended with `PREFLIGHT=DONE`. `build_results.py` (step 13) ran on the replay's own folder, where it stopped with `BUILD_RESULTS=FAIL no s05_limits_*.log with STAGE5=PASS/DONE`, a stage the replay did not run, and on a copy of the original run with the replay's logs laid over it, where it parsed the replayed stages.
- **Corrected during the replay, then run again**: `s10c_kql.ps1` failed on one query, because it named a column that `OTelSpans` does not have; `s10b_kql.ps1` failed on three queries, because of the double quotes of [result 9](#result-9-opentelemetry-put-each-calls-model-route-and-status-in-log-analytics). Both query scripts had failed the same way in the original run, on queries whose results these pages do not use.
- **Not run again**: step 1 (this repository is cloned after publication), the extension installer of step 2, `s01_provision.ps1` (it creates the resources), steps 5, 7 to 10 and 12, and the delete mode of `remove.ps1`. The replay's values are not in `results/`.

### 1. Get the code and the official labs, run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Azure-AI-Gateway
cd Agents/Azure-AI-Gateway
python -m unittest discover -s tests

git clone https://github.com/Azure/aigateway.git $HOME/aigateway
git -C $HOME/aigateway checkout feac191bd69d7a2fa4fdba5c233f3a1d1c40fc65
```

The tests need no sign-in and end with:

```text
Ran 12 tests in <n>s

OK
```

### 2. Sign in, install the extension and set the variables

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>
irm https://aka.ms/aigateway-cli-install-ps | iex      # the installer of the official labs' setup guide
az aigateway version

$env:AIGW_LABS            = "$HOME/aigateway/labs"
$env:AIGW_RESOURCE_GROUP  = "<new resource group, used only for this test>"
$env:AIGW_LOCATION        = "swedencentral"
$env:AIGW_GATEWAY         = "<gateway name>"
$env:AIGW_FOUNDRY_ACCOUNT = "<globally unique name for the Foundry resource>"
python scripts/preflight.py
```

`preflight.py` changes nothing. It prints the signed-in account, the extension version, the resource providers, the regions that offer AI Gateway, your quota for the models above and whether the resource group exists, and saves the same to `out/raw/preflight.json`. Optional: `AIGW_OUT` sets the output folder (default `out`). The scripts use the Azure CLI's sign-in; they read no key from the environment, and the gateway keys they create stay in the shell's memory.

### 3. Create the gateway and the Foundry resource, then call them

```powershell
./scripts/s01_provision.ps1
./scripts/s01b_first_call.ps1
```

`s01_provision.ps1` creates the resource group, the gateway and the Foundry resource with two deployments, gives the gateway's identity the Foundry User role, registers the provider, the models and the aliases, creates the key `app-first-call` and calls once. `s01b_first_call.ps1` sets the aliases again, keeps the existing key and makes the four calls of [result 1](#result-1-the-gateway-put-an-openai-api-in-front-of-foundry-and-refused-calls-without-a-key). It ends with:

```text
PS> Invoke-WebRequest POST ... model=gpt-6-sol  'Say hi in five words.'
HTTP 200  <seconds> s  model: gpt-6-sol-2026-09-22
  saved raw\s01b_sol_call.json
[<time>] STAGE1B=PASS
```

Every stage script writes its console log to `out/console/` and the responses it keeps to `out/raw/`, and ends with a line `STAGE<n>=PASS` or `STAGE<n>=DONE`.

### 4. Weights and priority

```powershell
./scripts/s02_weights.ps1
```

It prints which model answered each of 40 requests, then each of 10, as in [result 2](#result-2-aliases-split-40-requests-32-to-8-at-weights-80-and-20). Your order can differ from ours.

### 5. Model selection in the gateway

```powershell
./scripts/s03_auto.ps1
./scripts/s03b_single_calls.ps1
./scripts/s03c_retry_simple.ps1
```

`s03_auto.ps1` creates the alias `auto`, runs lab 28's 10 prompts under Balanced, Cost and the caller's Quality, and shows the HTTP 403 of a refused override. `s03b` sends one simple and one hard prompt and prints the router headers; `s03c` sends the simple prompt three more times. If a call returns HTTP 503 `App port is not ready` right after an alias change, run the script again a minute later.

### 6. Token limit and cost budget

```powershell
./scripts/s05_limits.ps1
python scripts/s04d_metrics.py <start of this step, UTC> <end of this step plus 5 minutes, UTC>
```

It creates the keys `app-dev` and `support-bot`, sets the token limit, runs lab 06's burst, removes the limit, sets the cost budget with the override, runs lab 07's burst for both keys and removes the budget. Expect the tables of [result 4](#result-4-token-limits-and-cost-budgets-stopped-one-caller-and-left-the-others-alone); the request that crosses each limit varies by a request or two. About 2 minutes after the stage, `s04d_metrics.py` prints Azure Monitor's requests per deployment and minute for the stage's window: only the answered requests appear on `gpt-5.4-mini`.

### 7. Failover

```powershell
./scripts/s06_failover.ps1
```

It deploys `gpt-5.4-mini-tiny` with capacity 1, creates the alias `chat-failover`, runs lab 29's burst without and with the failure rule and again after 90 s, and prints Azure Monitor's requests on the primary by status code.

### 8. Content safety

```powershell
./scripts/s07_content_safety.ps1
./scripts/s07b_content_safety_block.ps1
./scripts/s07c_content_safety_probe.ps1
./scripts/s07d_content_safety_alias.ps1
```

Each script sets the policy, sends its prompts and removes the policy again; `s07d` also creates the alias `chat-safe`. Once the gateway enforces content safety, the news prompt should get a refusal from the gateway itself, without `x-ms-rai-invoked` in the response.

### 9. MCP tools

```powershell
./scripts/s08_mcp.ps1
```

It creates the MCP server `learn`, adds the second backend, pins the protocol version, sets the allow and block lists, blocks and reopens the server, runs lab 05's rate-limit burst, and at the end removes the rate limit and the lists; the server stays.

### 10. Microsoft Entra ID

```powershell
./scripts/s09_entra.ps1
```

It takes the gateway key out of the session, calls with your Entra token, assigns AI Gateway Models User to you on one alias and then on the workspace, and polls every 30 s until each call is answered. The role assignments stay until step 14.

### 11. OpenTelemetry

```powershell
./scripts/s10_monitoring.ps1
./scripts/s10b_kql.ps1
./scripts/s10c_kql.ps1
```

`s10_monitoring.ps1` creates the workspace, Application Insights with OTLP ingestion, the role and the exporter, sends lab 13's traffic and polls for the spans, which take a few minutes to arrive. `s10b` and `s10c` are read-only queries; `s10c` prints the tables of [result 9](#result-9-opentelemetry-put-each-calls-model-route-and-status-in-log-analytics).

### 12. Foundry project connection

```powershell
./scripts/s11_foundry_connection.ps1
```

It creates the app team's Foundry resource and project, the roles and the connection, calls through the project, sets a token limit of 300 per minute, sends four calls and removes the limit.

### 13. Turn your run into numbers

```powershell
python scripts/build_results.py --run out --out out/summary.json
```

```text
BUILD_RESULTS=WRITTEN out\summary.json (<n> chars)
```

`out/summary.json` has the same keys as [`results/summary.json`](results/summary.json), so you can compare your run with ours line by line. For each stage the script takes the latest log that ends with its PASS or DONE line; when a log, a table or a value it needs is missing, it stops with `BUILD_RESULTS=FAIL <what is missing>` instead of filling the gap. Without arguments it rebuilds `results/summary.json` from `results/`; `--check` tells whether the committed file is current.

### 14. Remove what the steps created

```powershell
./scripts/remove.ps1           # lists what is in the resource group
./scripts/remove.ps1 -Delete   # deletes the group and purges the two Foundry resources
```

It ends with `REMOVE=PASS` when the group is gone and no soft-deleted Foundry resource is left. It deletes the whole resource group, so point `AIGW_RESOURCE_GROUP` at a group that holds nothing else. We kept our resources and did not run the delete mode.

### If a step stops

| What you see | What it means | What to do |
|---|---|---|
| `Set the environment variable <NAME> (README, step 2)` | a variable of step 2 is missing | set it and run the step again |
| a Python traceback with `ConnectTimeout` to `management.azure.com` in `s01_provision.ps1` | the network dropped during a management call; on 30 November this happened after the deployments, at the alias step | run `s01b_first_call.ps1`, which sets the aliases again and creates the key if it is missing; if the stop came earlier, run `s01_provision.ps1` again |
| HTTP 503 `{"error":"App port is not ready"}` | the alias was changed a moment ago | wait a minute and send again |
| HTTP 403 right after a role assignment | the role is not in effect yet | the scripts poll every 30 s; on 30 November it took up to 65 s |
| a KQL query returns `SYN0002` or `SEM0100` | double quotes in the query were dropped by `az.cmd` on Windows | use single quotes inside the query, as the scripts do |
