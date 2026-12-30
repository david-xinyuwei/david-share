# Microsoft Foundry Cost Management: the Cost Page, the Bill and Cost Controls (Preview), Measured

[![Measured](https://img.shields.io/badge/measured-28%E2%80%9329%20Nov%202026%20%C2%B7%20Sweden%20Central-0078D4)](docs/RESULTS.md#test-setup)
[![Blocked at the budget](https://img.shields.io/badge/cost%20control-blocked%20at%20the%20budget%20in%204%20of%204%20runs-0078D4)](#result-3-the-cost-control-blocked-at-the-budget-in-all-four-runs)
[![Recorded](https://img.shields.io/badge/recorded-124%20requests%20%C2%B7%2038%20alert%20events-0078D4)](results/summary.json)
[![Run it](https://img.shields.io/badge/run%20it-Python%20%2B%20Azure%20CLI-0078D4)](#steps)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

To find out what happens when a budget runs out, we set a cost control (public preview) on one Microsoft Foundry resource in Sweden Central, let it cover one `gpt-4.1-mini` deployment, and sent requests until the budget was used up. The daily budget was $0.05, then $0.06 and $0.07. The four runs gave 124 recorded requests and 38 alert events. The next day we read the bill of the same deployment, and we checked the Cost page of the Foundry portal against Azure Cost Management.

A [cost control](https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls) is a spending or token budget on a Foundry resource or a project. At one threshold it sends an alert; at another it blocks requests, and the caller receives HTTP 429. Cost management in Foundry has three parts: see the spend, fix it, and keep it in bounds with budgets that alert or block before the invoice does. This test covers the first and the third.

<img src="images/official_BRK247_slide48.png" width="900" alt="Microsoft slide titled See it. Fix it. Keep it in bounds. Three columns. See it: cost by agent, project and run. Fix it: Model, Traffic, Offer shape, Scale. Keep it in bounds: budgets that alert or block before the invoice does.">

Source: slide 48 of the Ignite 2026 session BRK247, "Token economics: Get more from your production AI budget" ([session page](https://ignite.microsoft.com/en-US/sessions/BRK247), [recording](https://medius.microsoft.com/Embed/video-nc/67297ad2-a05f-44b5-96dd-3c742107e1e0) at 45:35), the slide area of one frame, with a thin gray frame added. This test covers "See it" (the Cost page and the bill) and "Keep it in bounds" (cost controls); "Fix it" is out of scope.

The test ran on 28 and 29 November 2026, with the same cost control in all four runs. The six questions and answers are in the table that opens [Results](#results). The setup, the method, every run and what was not tested are in [`docs/RESULTS.md`](docs/RESULTS.md). To repeat the test in your own subscription, follow the [Steps](#steps).

Four things to know before you rely on a number:

1. **Cost controls are in public preview.** Microsoft Learn's [Create and manage cost controls](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls) carries the preview notice; behaviour can change.
2. **One resource, one model, one request at a time.** Every request went to one Global Standard deployment of `gpt-4.1-mini` in Sweden Central, and the next one left only after the previous answer arrived. A spending budget on the Foundry resource with a deployment filter was tested; token budgets, project-level cost controls, budgets per agent, agents, streaming and parallel requests were not. With requests in parallel, more of them can pass the line before the block; how many was not measured.
3. **Times are upper bounds.** "Within 48 s" means the first request after a change already saw the new budget, 48 s after the change was saved; the change may have applied earlier.
4. **Retail prices.** The subscription pays retail prices. Cost controls price usage with a snapshot of the subscription's negotiated prices (Learn); with a negotiated discount, the cost control's dollars and the bill can differ. The model usage of all four runs, as the cost control counted it, was $0.0621392 on 28 November and $0.0710948 on 29 November.

<img src="images/test-topology-en.png" width="900" alt="Test setup diagram. Left frame, test PC with Windows 11 over the internet: Python scripts with Azure CLI tokens; the client records the HTTP status, tokens and the cost control's response headers of each request, then the alert events in the queue; the next day the bill and token metrics; evidence goes from results/rows through build_results.py to results/summary.json. Right frame, our Azure subscription in Sweden Central: a Foundry resource with a cost control checked before each request (Spending, 0.05 dollars a day, later 0.06 and 0.07, filter deployment finops-cc-test, alert at 80 percent, block at 100 percent), the covered deployment finops-cc-test and the uncovered deployment gpt-4.1-mini, and two connections the portal created; an Event Grid topic with the CloudEvents schema that delivers costControl.alert events with its managed identity to a Service Bus queue whose local authentication a policy turned off; Application Insights for usage data; Cost Management and Azure Monitor metrics read the next day.">

What the figure shows: where each request and each alert went and where we took our readings. The cost control sits on the Foundry resource and applies to one deployment, `finops-cc-test`; requests to the second deployment, `gpt-4.1-mini`, are the control group. It is an original explanatory diagram.

## Results

Six questions and answers:

| No. | Question | Answer | Test dates and full data |
|---|---|---|---|
| 1 | Does the Cost page of the Foundry portal show the spend per project, agent and model, and is its total the bill? | [Yes, and its total is the bill](#result-1-the-cost-page-shows-spend-by-project-agent-and-model-and-its-total-is-the-bill): about $2.69 for the last 7 days on the page, $2.694 in Azure Cost Management | 28 November 2026: [the bill and THR979's estimate](docs/RESULTS.md#the-bill-and-thr979s-estimate) |
| 2 | Does the estimate of the Ignite session THR979, token metrics times the retail price, give the bill? | [Yes without cached prompts; with them it is too high](#result-2-usage-times-retail-price-overshoots-the-bill-when-prompts-hit-the-cache): 43.8 % and 19.5 % above the bill for two deployments, equal to it for the one without cached prompts | 29 November, for the usage of the 24th and the 28th: [the bill and THR979's estimate](docs/RESULTS.md#the-bill-and-thr979s-estimate) |
| 3 | Does a cost control block the requests it covers once the budget is used up, how far past the budget does usage go, and what does the caller receive? | [It blocked in all four runs](#result-3-the-cost-control-blocked-at-the-budget-in-all-four-runs): usage ended 1.07 % to 3.57 % past the budget; the caller receives HTTP 429 with `x-ms-budget-cause: budget_exceeded` | 28 and 29 November: [every run](docs/RESULTS.md#every-run) |
| 4 | Do the alerts arrive, how many, and what do they contain? | [They arrive, 38 in all](#result-4-alerts-arrive-for-every-request-past-the-threshold-failed-ones-came-71-minutes-later): one per admitted request at or past 80 %, with the amount used, the budget, what remains, the model and the deployment; delivery needed the topic's managed identity, and run 1's failed ones came 71 minutes later | the same: [alert events](docs/RESULTS.md#alert-events) |
| 5 | How fast do a new cost control, a raised budget and the daily reset take effect? | [A raised budget in under a minute](#result-5-budget-changes-took-effect-in-under-a-minute-and-the-budget-restarts-at-0000-utc): 48 s after a portal edit, 28 s after a REST API edit; the first request 2 min 45 s after creation was already covered; the daily budget restarts at 00:00 UTC | the same: [every run](docs/RESULTS.md#every-run) |
| 6 | Does the Foundry portal's cost control list reflect the spend and blocked state once the budget is used up? | [It did not](#result-6-the-portal-showed-the-cost-control-on-track-while-it-was-blocking): loaded again 43.4 minutes after the block, the list still said On track, with about 0 % used | the same: [what the portal showed](docs/RESULTS.md#what-the-portal-showed) |

Where they come from: measurements made on 28 and 29 November 2026 on one Foundry resource in Sweden Central, built from the raw rows in [`results/rows/`](results/rows/) into [`results/summary.json`](results/summary.json) by the standard-library scripts under `scripts/`. Setup, method, every run, every alert event and the bill queries are in [`docs/RESULTS.md`](docs/RESULTS.md); what each script does and what the offline tests under `tests/` check are in [`docs/TESTING.md`](docs/TESTING.md); picture provenance and licences for `images/` are in [`images/SOURCES.json`](images/SOURCES.json) and [`NOTICE.md`](NOTICE.md).

### Result 1: the Cost page shows spend by project, agent and model, and its total is the bill

<img src="images/ui_cost_overview.png" width="900" alt="Foundry portal, Manage, Cost, Overview, last 7 days from 2026/11/21 to 2026/11/28. Estimated cost, last 7 days: about 2.69 dollars. Spend breakdown: agent cost 0.03 dollars, 1.53 percent; direct model cost 2.15 dollars, 98.47 percent. Cost controls: 1 expired control. Spend over time chart. Highest spend assets: gpt-5.6-sol 0.92 dollars, gpt-5.5 0.37 dollars, gpt-4.1-mini 0.19 dollars. Grey boxes cover the resource name.">

Measured on 28 November 2026 at 23:26 UTC+8: **Manage › Cost › Overview** in the Foundry portal, last 7 days. Grey boxes cover the resource name. The page states that its data comes from Azure Cost Management and may be up to 24 hours behind.

| Spend | Foundry portal, Cost page | Azure Cost Management, same resource, 20 to 27 November (UTC) |
|---|---|---|
| Total | about $2.69 | $2.694: $1.549 with the tag `project` = our project, $1.145 without a project tag |
| Agents | $0.03 (1.53 %) | $0.0333 with the tag `agent.name` = `contoso-air-rebooking`; one more agent below $0.0001 |
| By model | gpt-5.6-sol $0.92, gpt-5.5 $0.37, gpt-4.1-mini $0.19 | (not queried per model) |

What to look at:

- **The page and the bill split the spend the same way, by Foundry's tags.** Foundry tags model charges with the project, the agent and the deployment ([Plan and manage costs](https://learn.microsoft.com/en-us/azure/foundry/concepts/manage-costs)); our bill query grouped by the same tags. The resource was created on 23 November, so both windows hold the same days of use.
- **Agent cost plus direct model cost ($2.18) is $0.51 less than the total.** The page does not say what the rest is.

<img src="images/official_learn_cost-finops-overview.png" width="760" alt="Microsoft Learn figure: cost management in Foundry. For engineering, the Foundry portal with Cost, Fleet, Operations and Cost control. For finance, Azure Cost Management with Cost analysis, Chargeback, Budgets and Exports. A FinOps cycle of Plan, Track, Control, Optimize. Foundry tags model charges with project, name and deployment.">

Source: the figure of the Microsoft Learn page [Plan and manage costs for Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/manage-costs), unchanged. The Cost page and cost controls are the engineering side; budgets in Azure Cost Management alert but do not block.

### Result 2: usage times retail price overshoots the bill when prompts hit the cache

<img src="images/official_THR979_page21.png" width="760" alt="Page 21 of the THR979 deck, The Token Cost Formula: input tokens minus cached tokens, plus cached tokens, plus output tokens, plus tool usage, each times its price per million tokens, gives the token cost.">

Source: page 21 of the deck of the Ignite 2026 session THR979, "Follow the Tokens: Finding the Real Cost of Your Foundry AI Models", from its [public repository](https://github.com/microsoft/ignite26-THR979-follow-the-tokens-finding-the-real-cost-of-your-foundry-ai-models) at commit `039a26448b` (CC BY-SA 4.0), unchanged.

The formula prices cached tokens separately. The session's sample code (`src/dotnet/Program.cs`) reads only the metrics `InputTokens` and `OutputTokens` from Azure Monitor, and on 24 November the metric `cacheReadInputTokens` was 0 for every OpenAI deployment of our resource, so the estimate prices every input token at the uncached price.

| Deployment, UTC day | Requests | Input tokens (metrics) | Of which cached (bill) | Output tokens | THR979 estimate | Bill | Estimate above the bill |
|---|---|---|---|---|---|---|---|
| `gpt-4.1-mini`, 24 November | 536 | 497,599 | 272,256 (54.7 %) | 43,139 | $0.268062 | $0.1863852 | +43.8 % |
| `gpt-5.5`, 24 November | 24 | 48,471 | 16,128 (33.3 %) | 6,761 | $0.445185 | $0.372609 | +19.5 % |
| `finops-cc-test` (gpt-4.1-mini), 28 November | 55 | 1,900 | 0 | 38,362 | $0.0621392 | $0.0621392 | 0.0 % |

What to look at:

- **The token counts agree; the prices do not.** The bill's uncached and cached input meters add up to the metric (225,343 + 272,256 = 497,599 for `gpt-4.1-mini`), and its output meter equals the metric. A cached input token costs a quarter of an input token for gpt-4.1-mini ($0.0001 against $0.0004 per 1,000 tokens) and a tenth for gpt-5.5 ($0.5 against $5 per million), so the more of the prompt is cached, the further the estimate is above the bill.
- **Without cached prompts the estimate is the bill.** On 28 November the cost-control test deployment had no cached tokens; estimate, bill and the cost control's own count for the day all came to $0.0621392.
- **THR979's price script, as published, does not run.** `src/powershell/get-prices.ps1` stops with `ParserError` at line 34 because line 32 holds a stray `s`. With that line removed it returned 14 price records for `gpt 4.1 mini` and 30 for `5.5` in Sweden Central. Our [`scripts/usage_vs_bill.py`](scripts/usage_vs_bill.py) reads the same Retail Prices API directly and takes each meter's price from the bill's meter names.

### Result 3: the cost control blocked at the budget in all four runs

<img src="images/official_learn_cost-control-request-flow.png" width="760" alt="Microsoft Learn figure: how cost controls work. A request arrives; Foundry finds the cost controls that match it and checks each budget; if any is at its block threshold the request is rejected with 429 and budget_exceeded; otherwise it runs, its usage counts toward every matching cost control, and an alert is sent to Event Grid when an alert threshold is reached.">

Source: the figure of the Microsoft Learn page [Cost controls in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls), unchanged. Each request is checked against the budget before it runs.

<img src="images/ui_create_thresholds.png" width="900" alt="Foundry portal, Create cost control, Threshold actions: Send alert at 80 percent of budget to the Azure Event Grid topic egt-finops-1128-swc, with the note that only topics with the CloudEvents v1.0 input schema are supported and that saving creates a shared connection; Block usage at 100 percent of budget. Usage data: Application Insights resource appi-finops-1128-swc.">

Our cost control in the portal's **Create cost control** form: send an alert at 80 % to an Event Grid topic, block usage at 100 %, record usage data in Application Insights. Above these fields it applies to one deployment with a spending budget of $0.05, reset daily ([form](images/ui_create_budget.png)).

<img src="images/console_run1_block.png" width="900" alt="Console of the run-1 script: requests 1 to 40 answered with HTTP 200, each with budget-state normal and the pre-call budget left falling from 0.05 to 0.0021 dollars; request 41 answered HTTP 429 BLOCKED with x-ms-budget-cause budget_exceeded, type Cost, reset 2026-11-29T00:00:00Z, Retry-After 30; under the heading Three more requests after the block, 10 s apart, request 42 is also blocked, and the capture ends there.">

Run 1 as our script printed it: one line per request with the cost control's own count, `x-ms-available-pre-call-budget`, falling by $0.0013 a request until request #41 was blocked.

| Run, start (UTC) | Daily budget | Requests admitted before the block | Blocked request | Usage counted at the block | Past the budget |
|---|---|---|---|---|---|
| 1, 28 Nov 15:42 | $0.05 | 40 | #41 | $0.0505356 | +1.07 % |
| 2, 28 Nov 16:09, after a portal edit | $0.06 | 10 | #11 | $0.0621392 | +3.57 % |
| 3, 29 Nov 04:59, the next day | $0.06 | 48 | #49 | $0.0607756 | +1.29 % |
| 3b, 29 Nov 05:10, after a REST API edit | $0.07 | 9 | #11 | $0.0710948 | +1.56 % |

Every spending request asked for up to 800 output tokens for a 39-token prompt, $0.0012956 at the retail price; the probes before and after them ask for at most 5 output tokens. Usage counted at the block is the cost control's own number: its last alert event, and for run 1 also its Application Insights event `costControl.block`. Runs 2 and 3b started on a budget that earlier runs of the same day had partly used.

What the caller received, run 1, request #41 (headers and body as recorded):

```text
HTTP 429
x-ms-budget-cause: budget_exceeded
x-ms-budget-state: degraded
x-ms-available-pre-call-budget: 0
x-ms-allotted-budget: 0.05
x-ms-cost-control-type: Cost
x-ms-budget-window-reset: 2026-11-29T00:00:00.0000000+00:00
retry-after: 30

{"error": {"message": "Budget exceeded for cost control.", "type": "too_many_requests", "param": null, "code": "budget_exceeded"}}
```

What to look at:

- **A request is admitted while the pre-call budget is above zero, and it then runs to the end.** The last two admitted requests of each run showed the same pre-call budget (run 1: $0.0020556 both times; run 2: $0.000428; run 3: $0.0018156): the header did not yet include the previous request, which happened 9, 3, 7 and 1 times in runs 1, 2, 3 and 3b. So up to two requests of about $0.0013 ran past the line, and usage ended up to 3.57 % over the budget. Learn says the same in general terms: the request that crosses the threshold completes.
- **The block is immediate and lasts until the reset.** In runs 1, 3 and 3b, the three requests sent 10 s apart after the block were also rejected, in 1.31 s to 3.3 s; run 2 sent no request after its block and read the alert queue instead. `retry-after: 30` does not mean the budget is back after 30 s; `x-ms-budget-window-reset` gives the next reset at 00:00 UTC.
- **Only the covered deployment is blocked.** In runs 1, 3 and 3b, the request to `gpt-4.1-mini`, sent right after those three, was answered with HTTP 200 and carried no budget headers.
- **`x-ms-budget-state` stayed `normal` up to the block**, also for requests past the 80 % alert threshold, and was `degraded` on the blocked request.

### Result 4: alerts arrive for every request past the threshold; failed ones came 71 minutes later

<img src="images/console_run2_alerts.png" width="900" alt="Console of the run-2 script: after the budget was raised to 0.06 dollars, ten requests answered 200 and request 11 was blocked; then ten alert events read from the Service Bus queue, each costControl.alert with the subject Cost control warning, threshold 80.0 percent, consumed from 0.0505428 to 0.0621392 dollars, limit 0.06, remaining down to 0, callCost per request, deployment finops-cc-test.">

Run 2 as our script printed it: after the block it read the queue and found ten `costControl.alert` events, one for each admitted request.

| Run | Alert threshold | Alert events | Admitted requests at or past the threshold | First alert at | From raised to in the queue |
|---|---|---|---|---|---|
| 1 | $0.04 | 9 | 9 | 80.3 % | 71.3 to 71.6 minutes (delivery failed first, see below) |
| 2 | $0.048 | 10 | 10 | 84.2 % | at most 0.8 s |
| 3 | $0.048 | 10 | 10 | 81.9 % | at most 0.1 s |
| 3b | $0.056 | 9 | 9 | 86.8 % | at most 0.1 s |

One event of run 2 as Event Grid delivered it (the `source`, `id` and `traceparent` fields are left out):

```json
{"type": "costControl.alert", "subject": "Cost control warning", "time": "2026-11-28T16:09:09.8767594+00:00",
 "data": {"unit": "usd", "threshold": "80.0%", "action": "alert", "severity": "warning",
          "windowEnd": "2026-11-29T00:00:00.0000000+00:00", "costBasis": "estimate",
          "inputTokens": 14, "outputTokens": 1, "cachedTokens": 0, "reasoningTokens": 0,
          "model": "gpt-4.1-mini", "deploymentName": "finops-cc-test", "deploymentType": "GlobalStandard",
          "region": "swedencentral", "startDate": "2026-11-27T16:00:00.0000000+00:00",
          "endDate": "2026-11-29T16:00:00.0000000+00:00", "callCost": 7.2e-06,
          "totalConsumed": 0.0505428, "limit": 0.06, "remaining": 0.0094572}}
```

What to look at:

- **One event per request, not one per threshold.** Every admitted request whose usage reached the threshold sent its own event, as Learn says; a notification flow has to keep only the first event per threshold and period. The event does not name the cost control.
- **Run 1's alerts failed, then arrived 71 minutes later.** After run 1 the queue was empty; the topic's metrics showed 9 matched events and 10 failed deliveries, error `Unauthorized`: a subscription policy had turned off local (key) authentication on the Service Bus namespace, and the event subscription delivered with keys. At 15:51:54 UTC we switched it to the topic's system-assigned managed identity, which holds the role Azure Service Bus Data Sender on the namespace. Run 2's events arrived within a second. Run 1's 9 events were in the queue at 16:58:05 to 16:59:09 UTC, the first 66.2 minutes after the fix, each 71.3 to 71.6 minutes after it was raised: Event Grid had kept retrying them.
- **[`scripts/setup_alert_path.py`](scripts/setup_alert_path.py) builds the identity delivery from the start.** Run in a new resource group on 29 November, it created the topic, the queue and the role assignments; the new namespace again came up with local authentication off, and its test event was in the queue 10 s after it was published.

### Result 5: budget changes took effect in under a minute, and the budget restarts at 00:00 UTC

| Change | Saved (UTC) | Request still on the old setting | First request on the new setting |
|---|---|---|---|
| New cost control, $0.05 a day, in the portal | 28 Nov 15:39:54 | none sent | 2 min 45 s later, already carried the budget headers |
| Budget $0.05 → $0.06, in the portal | 28 Nov 16:08:18 | none sent | 48 s later, admitted with $0.0094644 left |
| Budget $0.06 → $0.07, REST API `PATCH` | 29 Nov 05:10:10 | 17 s later, still blocked | 28 s later, admitted with $0.0092244 left |
| Daily reset | 29 Nov 00:00 | — | the first request of run 3 saw the full $0.06 |

<img src="images/ui_after_portal_edit.png" width="900" alt="Foundry portal after the edit: the list shows finops-ui-usd-1128 with 0.06 dollars per day and finops-test-block with 3,000 tokens per day; the details pane of finops-ui-usd-1128 shows the model deployment finops-cc-test, budget 0.06 dollars, daily, resets at 8:00 AM GMT+8, budget per resource, 80 percent alert and 100 percent block, and no usage yet this day. Grey boxes cover the resource names.">

The portal after the edit to $0.06, 29 November 2026 00:08 UTC+8 (Learn: changes take effect within 15 minutes). The details pane gives the reset in local time, 8:00 AM GMT+8, which is 00:00 UTC.

What to look at:

- **All changes took effect well inside the documented 15 minutes**, in the portal and through the REST API ([`scripts/cost_control.py`](scripts/cost_control.py) `set-amount`).
- **The reset header does not show the end date.** On 29 November the block carried `x-ms-budget-window-reset: 2026-11-30T00:00:00Z`, the next daily reset, although the cost control ends at 2026-11-29T16:00:00Z. Learn describes the header as the reset time, or the end of the cost control if that comes first. What happens at the end date was not tested.

### Result 6: the portal showed the cost control On track while it was blocking

<img src="images/ui_list_reload.png" width="900" alt="Foundry portal, cost control list loaded on 29 November 43 minutes after the block: finops-ui-usd-1128, 0.07 dollars per day, closest to limit (estimated) about 0 percent, less than 0.01 dollars of 0.07 dollars, state On track; finops-test-block, 3,000 tokens per day, not tracking. Grey boxes cover the resource name.">

The cost control list, loaded again on 29 November at 05:55:13 UTC, 43.4 minutes after run 3b was blocked: **Closest to limit (estimated)** `~0% · <$0.01 of $0.07`, state **On track**, and the page's summary line "Usage and state loaded for 2 cost controls: 0 limit reached, 0 near threshold, 0 scheduled, 1 expired, 0 usage unknown." A request to the covered deployment 42 s later was rejected with HTTP 429 and `budget_exceeded`.

On 28 November the list showed `~0% · <$0.01 of $0.05` 4.7 minutes after run 1's block, on a page not reloaded since 15:40:28 UTC, and the details pane, opened anew at 4.8 minutes, said "No usage yet this day" ([screenshot](images/ui_list_after_block.png)). Learn says usage in the details pane can take about 15 minutes to reflect the latest requests; here it had not appeared after 43.4 minutes.

The block does not depend on this figure: watch the response headers or the alert events, which had the usage at once.

One more portal detail: the first **Create** failed with "Couldn't configure Application Insights. Request failed with status code 504" ([screenshot](images/ui_create_504.png)); the Application Insights connection had been created anyway, and the second **Create**, 43 s later, saved the cost control.

### What the test does not cover

- Token budgets, project-level cost controls, budgets per agent, project or session, and Agent Service, Responses API or streaming requests. Learn lists known gaps of the preview: a project's cost controls count chat completions requests but do not block them, and only GPT and OpenAI o-series deployments are supported.
- Parallel requests. All requests were sent one at a time; with several in flight, more requests can pass the line before the block.
- Negotiated prices. The subscription pays retail prices; with a discount the cost control's estimate and the bill can differ (Learn).
- What happens when the cost control reaches its end date, and alerts at more than one threshold.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your PC; measured on Windows 11 with Python 3.13.17 on 8 December 2026 | under 2 seconds: 14 tests in 1.33 to 1.41 s, 3 runs | no Azure charge |
| Alert path and usage store created, then a test event sent (step 3), 29 November | Azure, Sweden Central, a new resource group | 2 min 36 s, from 05:14:56 UTC, the start time the script recorded, to the test event read from the queue at 05:17:32 UTC | not recorded; the topic and the namespace bill per operation, the workspace per ingested GB |
| Cost control created in the portal (step 4), 28 November | Foundry portal | not recorded; the second **Create** saved it at 15:39:54 UTC, 43 s after the first failed with status code 504 | not recorded |
| Run 1 (step 5), 28 November, budget $0.05 | test PC (Windows 11) calling the Foundry resource in Sweden Central: 44 requests to `finops-cc-test`, 1 to `gpt-4.1-mini` | 5 min 43 s, 15:42:39 to 15:48:22 UTC; blocked after 5 min 5 s | $0.05 |
| Run 2, 28 November, after the portal edit to $0.06 | same; 11 requests to `finops-cc-test` | 1 min 13 s, 16:09:06 to 16:10:19 UTC; blocked after 1 min 12 s | $0.01 |
| Run 3 (step 5 again the next day), 29 November, $0.06 | same; 52 requests to `finops-cc-test`, 1 to `gpt-4.1-mini` | 7 min 32 s, 04:59:26 to 05:06:58 UTC; blocked after 6 min 43 s | $0.06 |
| Run 3b (step 6), 29 November, after the REST API edit to $0.07 | same; 14 requests to `finops-cc-test`, 1 to `gpt-4.1-mini` | 2 min 3 s, 05:10:28 to 05:12:31 UTC; blocked after 1 min 24 s | $0.01 |
| THR979's estimate against the bill (step 7), run on 29 November for 24 and 28 November | test PC calling Azure Monitor, Azure Cost Management and the Retail Prices API | not recorded | no model usage |
| Rows into numbers (step 8) | test PC; no Azure call | not recorded | no Azure charge |
| Remove what the steps created (step 9) | Azure Resource Manager | list mode: not recorded; delete mode not run | no model usage |

Where these come from:

- **Times of the runs.** A run's time goes from its first request's send time to its last answer, and "blocked after" to the blocked request's send time, in [`results/rows/requests.jsonl`](results/rows/requests.jsonl). Phase A's probes are included; phase D, the read of the queue, is not: it follows the last answer and ends once the queue has stayed empty for 60 s.
- **Times of the other steps.** The setup time is from [`results/rows/setup_check.json`](results/rows/setup_check.json), the portal times from [`results/rows/cost_control.json`](results/rows/cost_control.json) and [`results/rows/portal_observations.json`](results/rows/portal_observations.json), and the offline-test time from three runs of `python -m unittest discover -s tests` on 8 December 2026.
- **Cost.** A run's cost is its `est_model_spend_usd` in [`results/summary.json`](results/summary.json) ($0.050558, $0.011607, $0.060797 and $0.010329), rounded to cents in the table; it adds up each request's input and output tokens times the retail price of `gpt-4.1-mini` Global Standard in Sweden Central, $0.0004 per 1,000 input and $0.0016 per 1,000 output tokens ([`results/rows/usage_vs_bill.json`](results/rows/usage_vs_bill.json)), the price this subscription pays. The four runs come to $0.13.
- **Against the bill.** The bill of the covered deployment for 28 November, the day of runs 1 and 2, was $0.0621392 ([Result 2](#result-2-usage-times-retail-price-overshoots-the-bill-when-prompts-hit-the-cache)).
- **Not included.** What the alert path and the usage store cost (Event Grid and Service Bus operations, Log Analytics ingestion) was not read from the bill; the time between the steps is left out as well.

## Steps

These steps repeat the test in your own subscription. They create an Event Grid topic, a Service Bus namespace, Application Insights with a Log Analytics workspace, two role assignments and one cost control, and the last step removes them. Your Foundry resource and its deployments are not changed.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your PC | get the code, run the offline tests | `git clone`, `python -m unittest` | 2 minutes |
| 2 | your PC | sign in, set the variables | `az login` | 2 minutes |
| 3 | Azure | create the alert path and the usage store, send a test event through it | `python scripts/setup_alert_path.py --check` | 3 minutes |
| 4 | Foundry portal | create the cost control | portal | 5 minutes |
| 5 | Foundry | spend until blocked, then read the alerts | `python scripts/burn_budget.py --label run1` | 10 minutes, about $0.05 |
| 6 | Foundry | raise the budget with the REST API and spend again | `python scripts/cost_control.py set-amount`, `burn_budget.py` | 5 minutes, about $0.01 |
| 7 | your PC, the next day | compare THR979's estimate with the bill | `python scripts/usage_vs_bill.py` | 1 minute |
| 8 | your PC | turn your rows into numbers | `python scripts/build_results.py --rows out` | seconds |
| 9 | Azure | remove what the steps created | `python scripts/remove_test_resources.py --delete` | 3 minutes |

### Prerequisites

- **A Foundry resource with a deployment that cost controls support.** Learn's [What's supported in this preview](https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls) lists GPT and OpenAI o-series deployments. This test used `gpt-4.1-mini` (2025-04-14), Global Standard, in Sweden Central. A second deployment is optional; step 5 then sends it one request as the control.
- **Rights.** Creating a cost control on the resource needs Foundry Account Owner or Foundry Owner (Owner and Contributor also work), and connecting it to the topic needs EventGrid Contributor on the topic ([Prerequisites](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls#prerequisites)). Step 3 creates two role assignments, which needs Owner or User Access Administrator on its resource group. This test ran as an Owner of the subscription.
- **Tools.** Python 3.10 or later, the Azure CLI and Git; no Python package to install. Tested on Windows 11 with Python 3.13.15 and Azure CLI 2.93.0; Git 2.56.0 on the VM that ran the offline tests on 2026-12-09 ([docs/TESTING.md](docs/TESTING.md#offline-tests)).
- **Cost.** Model usage is billed per token: about $0.05 for a $0.05 budget in step 5 plus up to two requests past it, at the retail price of `gpt-4.1-mini`. The topic and the namespace bill per operation, the workspace per ingested GB; nothing bills by the hour.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Cost-Management-and-Cost-Controls
cd Agents/Foundry-Cost-Management-and-Cost-Controls
python -m unittest discover -s tests
```

The tests need no sign-in. They end with:

```text
Ran 14 tests in <n>s

OK
```

### 2. Sign in and set the variables

```powershell
az login --tenant <your tenant ID>
az account set --subscription <your subscription ID>

$env:AZURE_SUBSCRIPTION_ID = "<your subscription ID>"
$env:AZURE_RESOURCE_GROUP  = "<resource group of the Foundry resource>"
$env:FOUNDRY_RESOURCE      = "<name of the Foundry resource>"
$env:COVERED_DEPLOYMENT    = "<deployment the cost control will cover>"
$env:UNCOVERED_DEPLOYMENT  = "<another deployment, optional>"
$env:COST_CONTROL          = "<name you will give the cost control in step 4>"
$env:EVENTGRID_TOPIC       = "<name of a new Event Grid topic>"
$env:SERVICEBUS_NAMESPACE  = "<globally unique name of a new Service Bus namespace>"
$env:APPINSIGHTS           = "<name of a new Application Insights resource>"
$env:LOG_ANALYTICS         = "<name of a new Log Analytics workspace>"
```

Optional: `ALERT_RESOURCE_GROUP` puts the alert path in another resource group (default: the Foundry resource's), `ALERT_LOCATION` in another region (default: the Foundry resource's), `SERVICEBUS_QUEUE` (default `costcontrol-alerts`), `EVENT_SUBSCRIPTION` (default `costcontrol-to-queue`) and `OUT_DIR` (default `out`). On Linux or macOS use `export NAME=value`. The scripts take their tokens from the Azure CLI; they read no key from the environment.

### 3. Create the alert path and the usage store

```powershell
python scripts/setup_alert_path.py --check
```

```text
Log Analytics workspace: Succeeded
Application Insights: Succeeded
Event Grid topic: Succeeded
Service Bus namespace: Succeeded
Service Bus queue: ready
role Azure Service Bus Data Sender for the topic's identity: created; waiting 60 s
event subscription (identity delivery): Succeeded
role Azure Service Bus Data Receiver for you: created

In the Foundry portal, when you create the cost control:
  Send alert -> Azure Event Grid topic: <EVENTGRID_TOPIC>
  Usage data -> Application Insights: <APPINSIGHTS>

check: test event published to the topic: HTTP 200
SETUP_CHECK=PASS (published <time>, read <time>)
```

The topic uses the CloudEvents v1.0 schema and allows key authentication, which Learn requires for cost-control alerts. The event subscription delivers `costControl.alert` events to the queue with the topic's managed identity, so it also works when a policy turns off key authentication on the namespace. Running the script again keeps what exists.

### 4. Create the cost control in the portal

1. Sign in to [Microsoft Foundry](https://ai.azure.com) with the **New Foundry** toggle on, select **Manage**, then **Cost** and the **Cost Control** tab, and select **Create**.
2. **Cost control name**: the value of `COST_CONTROL`. **Resource**: your Foundry resource.
3. **Add filter** › **Deployment**: the value of `COVERED_DEPLOYMENT`. **How should the budget be shared**: **One budget for everything**.
4. **Set the budget**: **Spending**, **Amount (USD)** `0.05`, **Resets** **Daily**, a start date of today and an end date at least two days later.
5. **Threshold actions**: **Send alert** at **80%** to the topic of step 3; **Block usage** at **100%**.
6. **Usage data**: the Application Insights resource of step 3. Select **Create**. If the portal reports "Couldn't configure Application Insights" with status code 504, as it did for us, select **Create** again.

Create it in the portal, not with the REST API: alerts need the Event Grid connection that the portal creates when you save a **Send alert** action (Learn, [Troubleshoot cost controls](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls#troubleshoot-cost-controls)). Then read it back:

```powershell
python scripts/cost_control.py show
```

```text
<COST_CONTROL>: Cost 0.05 per daily period, <start> to <end>; applies to deployment In ['<COVERED_DEPLOYMENT>']; alert 80% (Event Grid connection <connection>), block 100%; created <time>, last modified <time>
```

### 5. Spend until blocked, then read the alerts

```powershell
python scripts/burn_budget.py --label run1
```

The script probes every 30 s until the responses carry the cost control's headers, then sends requests until one is blocked, three more after the block and one to `UNCOVERED_DEPLOYMENT`, and finally reads the queue. Excerpt of run 3 on 29 November 2026 (times and amounts vary):

```text
A. Probe every 30 s until responses carry the budget headers
[04:59:29Z] #01 finops-cc-test   HTTP 200    2.5 s  in  14 out   1  ~$0.0000 (sum ~$0.0000)  | budget-state=normal  pre-call budget left=$0.0600

B. Spend until the cost control blocks (800 output tokens per request)
[04:59:37Z] #02 finops-cc-test   HTTP 200    7.8 s  in  39 out 800  ~$0.0013 (sum ~$0.0013)  | budget-state=normal  pre-call budget left=$0.0600
...
[05:06:09Z] #48 finops-cc-test   HTTP 200    8.1 s  in  39 out 800  ~$0.0013 (sum ~$0.0608)  | budget-state=normal  pre-call budget left=$0.0018
[05:06:16Z] #49 finops-cc-test   HTTP 429    6.6 s  BLOCKED  x-ms-budget-cause=budget_exceeded  type=Cost  reset=2026-11-30T00:00:00.0000000+00:00  Retry-After=30

C. Deployment gpt-4.1-mini, which the cost control does not cover
[05:06:58Z] #53 gpt-4.1-mini     HTTP 200    2.0 s  in  14 out   1  ~$0.0000 (sum ~$0.0608)  | no budget headers

D. Alert events that Event Grid delivered to the Service Bus queue
  2026-11-29T05:04:53Z  costControl.alert  Cost control warning  threshold=80.0%  consumed=$0.0491664  limit=$0.06  remaining=$0.0108336  callCost=$0.0012956  deployment=finops-cc-test
  ...
```

Every request is appended to `out/run1_requests.jsonl` and every alert to `out/run1_alerts.jsonl`. The script sends one request at a time and does not retry automatically, as Learn advises for blocked requests; it stops spending once its own estimate passes `--max-usd` (default $0.15). Exit code 0 means blocked as expected.

### 6. Raise the budget with the REST API and spend again

```powershell
python scripts/cost_control.py set-amount 0.07
python scripts/burn_budget.py --label run2 --wait-until admitted --probe-every 10
```

```text
PATCH amount=0.07: HTTP 200
<COST_CONTROL>: Cost 0.07 per daily period, ...; last modified <time>
...
A. Probe every 10 s until requests are admitted again
[05:10:30Z] #01 finops-cc-test   HTTP 429    1.7 s  BLOCKED  x-ms-budget-cause=budget_exceeded  ...
[05:10:42Z] #02 finops-cc-test   HTTP 200    2.6 s  in  14 out   1  ~$0.0000 (sum ~$0.0000)  | budget-state=normal  pre-call budget left=$0.0092
```

Compare the time of the first admitted request with `last modified` to get how long the change took.

### 7. The next day: compare THR979's estimate with the bill

```powershell
python scripts/usage_vs_bill.py --day <UTC day of step 5, for example 2026-11-28>
```

```text
finops-cc-test (gpt-4.1-mini 2025-04-14, GlobalStandard, swedencentral), UTC day 2026-11-28
  metrics: 55 requests, 1,900 input tokens, 38,362 output tokens
  bill: gpt 4.1 mini Inp glbl Tokens             input               1,900 tokens  $0.000760   retail 0.0004 per 1K
  bill: gpt 4.1 mini Outp glbl Tokens            output             38,362 tokens  $0.061379   retail 0.0016 per 1K
  THR979 estimate $0.062139   bill $0.062139   estimate - bill: +0.0%
```

`--deployment <name>` compares another deployment, for example one whose prompts hit the cache. Azure Cost Management data arrives 8 to 24 hours after use; until then the script prints that there are no charges yet.

### 8. Turn your rows into numbers

```powershell
python scripts/build_results.py --rows out --out out/summary.json
```

Output for our runs 3 and 3b, whose files were labelled `run3` and `run3b`; yours show your labels:

```text
run3: budget $0.06, admitted 48, blocked at request #49, usage $0.0607756 (+1.29%), alerts 10
run3b: budget $0.07, admitted 9, blocked at request #11, usage $0.0710948 (+1.56%), alerts 9
BUILD_RESULTS=WRITTEN out\summary.json (<n> chars)
```

`out/summary.json` has the same keys under `runs` as [`results/summary.json`](results/summary.json), so your runs can be compared line by line with ours. Without arguments the script rebuilds `results/summary.json` from `results/rows/`; `--check` tells whether the committed file is current.

### 9. Remove what the steps created

```powershell
python scripts/remove_test_resources.py            # lists what exists
python scripts/remove_test_resources.py --delete   # deletes it
```

The delete mode removes the cost control, the event subscription, the topic, the two role assignments, the namespace, Application Insights and the workspace; `--connections` also removes the two connections that the portal created on the Foundry resource, which other cost controls on the resource share. The list mode was run after this test and found the items; the delete mode was not run, because the resources of the published test were kept.

### If a step stops

| What you see | What it means | What to do |
|---|---|---|
| `Set the environment variable <NAME>` | a variable of step 2 is missing | set it and run the step again |
| step 5 ends with `The condition did not hold in time` | the cost control is not in effect for the deployment | wait up to 15 minutes after creating it, and check the deployment name in its filter with `cost_control.py show` |
| HTTP 429 without `x-ms-budget-cause` | a quota or rate limit, not the cost control | the script waits for `Retry-After` and continues |
| `Service Bus read: HTTP 401` | the Data Receiver role is not yet in effect | the script retries; a new role assignment can take a few minutes |
| no alert events after the block | delivery to the queue fails | check the topic's metric `DeliveryAttemptFailCount`; run step 3 again to restore identity delivery |
| `no charges yet for this deployment and day` | Cost Management has not received the day yet | run step 7 again the next day |
