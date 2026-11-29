# Results: setup, method and every run

[README](../README.md) · [Testing](TESTING.md) · [中文](RESULTS_CN.md)

This page holds the details behind the six results of the README: what was set up, how each number was taken, the last requests before every block, every alert event, the bill queries and the portal readings. Every value comes from [`results/rows/`](../results/rows/) through [`scripts/build_results.py`](../scripts/build_results.py) into [`results/summary.json`](../results/summary.json); the long tables below are rendered by the same script.

## Test setup

| Item | What was used |
|---|---|
| Foundry resource | kind `AIServices`, SKU `S0`, Sweden Central, created on 23 November 2026 |
| Deployments | `finops-cc-test`, covered by the cost control, and `gpt-4.1-mini`, not covered; both `gpt-4.1-mini` version 2025-04-14, Global Standard |
| Cost control | `finops-ui-usd-1128`, created in the Foundry portal on 28 November 2026 at 15:39:54 UTC: category `Cost` (spending, USD), amount $0.05, then $0.06 and $0.07; `timeGrain` `Daily`; `timePeriod` 2026-11-27T16:00:00Z to 2026-11-29T16:00:00Z; filter `deployment In [finops-cc-test]`; notification at 80 % to an Event Grid connection that the portal created; action `Block` at 100 %. The three saved definitions are in [`cost_control.json`](../results/rows/cost_control.json) |
| Another cost control on the resource | `finops-test-block`, a token budget of 3,000 a day on the same deployment from an earlier test, which ended on 26 November, before these runs |
| Alert path | Event Grid custom topic (CloudEvents v1.0 input schema, key authentication allowed), event subscription delivering with the topic's system-assigned managed identity to a Service Bus queue (Basic) |
| Usage data | Application Insights, workspace-based, with a Log Analytics workspace |
| Client | one PC with Windows 11 over the internet; Python 3.13.15, standard library; Azure CLI 2.93.0 for the tokens |
| API version | cost controls: `2026-11-15-preview`; chat completions: the resource's `/openai/v1` endpoint |

<img src="../images/ui_create_budget.png" width="900" alt="Foundry portal, Create cost control, Set the budget: budget type Spending, amount 0.05 US dollars, resets daily, start and end dates with their UTC equivalents.">

The budget part of the **Create cost control** form as we filled it on 28 November 2026 at 23:30 UTC+8. The threshold part is in the README, [Result 3](../README.md#result-3-the-cost-control-blocked-at-the-budget-in-all-four-runs).

<img src="../images/ui_created_details.png" width="900" alt="Foundry portal after the second Create: the cost control list with finops-ui-usd-1128, 0.05 dollars per day, and finops-test-block, 3,000 tokens per day; the details pane of finops-ui-usd-1128 with scope model finops-cc-test, budget 0.05 US dollars, budget period daily, resets at 8:00 AM GMT+8, budget per resource, 80 percent alert and 100 percent block, usage this day: no usage yet this day. Grey boxes cover the resource name.">

The saved cost control in the list and its details pane, 28 November 2026 at 23:40 UTC+8, before the first request. The details pane gives the daily reset in local time, 8:00 AM GMT+8, which is 00:00 UTC.

## Method

Each run is one call of `burn_budget.py` (runs 1 and 2 were sent by its first version, which sent the same requests and recorded the same headers; runs 3 and 3b by the published script):

| Phase | Requests | Purpose |
|---|---|---|
| A | a probe, a 14-token prompt with at most 5 output tokens, every 30 s (10 s in run 3b) | wait until the cost control is in effect (`x-ms-budget-state` present) or, after a budget change, until a request is admitted again |
| B | a 39-token prompt asking for up to 800 output tokens, one after another | spend until a request is rejected with HTTP 429 and `x-ms-budget-cause: budget_exceeded` |
| B2 | three probes, 10 s apart | does the block last |
| C | one probe to the deployment the cost control does not cover | is anything else affected |
| D | read the Service Bus queue until it stays empty for 60 s | the alert events |

- **One request at a time, no automatic retry.** The scripts call the REST endpoint with `urllib`; Learn advises turning off client retries for cost-control blocks.
- **Usage counted** is the cost control's own number: `totalConsumed` of its alert events, and for run 1 also of its Application Insights event `costControl.block`. The console's running sum is our estimate from the retail price ($0.0004 per 1,000 input and $0.0016 per 1,000 output tokens); it equals the events' `callCost` for every request.
- **Times.** `sent` is the UTC time a request left the client, the receive time minus the request's duration, to the second. A change's delay is the time from its `lastModifiedAt` to the first request that saw the new budget; it is an upper bound.
- **Alert events** belong to the run whose requests were being sent when they were raised; the 9 late events of run 1 were read during run 3.
- **The bill.** [`usage_vs_bill.py`](../scripts/usage_vs_bill.py) reads the deployment's Azure Monitor metrics for the UTC day, the Azure Cost Management `ActualCost` of the Foundry resource with the tag `deployment` for that day grouped by meter, and each meter's retail price from the Retail Prices API.

## Every run

| Run | Budget | Requests (covered) | Admitted before the block | Blocked request | Usage counted | Past the budget | Pre-call budget repeated | After the block | Uncovered deployment |
|---|---|---|---|---|---|---|---|---|---|
| 1 | $0.05 | 45 (44) | 40 | #41 | $0.0505356 | +1.07 % | 9 times | 429, 429, 429 in 1.67, 1.42, 1.31 s | 200, no budget headers |
| 2 | $0.06 | 11 (11) | 10 | #11 | $0.0621392 | +3.57 % | 3 times | not sent | not sent |
| 3 | $0.06 | 53 (52) | 48 | #49 | $0.0607756 | +1.29 % | 7 times | 429, 429, 429 in 3.3, 1.94, 1.9 s | 200, no budget headers |
| 3b | $0.07 | 15 (14) | 9 | #11 | $0.0710948 | +1.56 % | 1 time | 429, 429, 429 in 1.96, 1.51, 1.58 s | 200, no budget headers |

"Pre-call budget repeated" counts the spending requests whose `x-ms-available-pre-call-budget` equalled the previous request's value: the cost of the previous request was not yet in it. In run 1 the cost control's Application Insights resource recorded 40 `costControl.audit` events, one per admitted request, and one `costControl.block` at 15:47:44 UTC with `totalConsumed` $0.0505356; their `costBasis` is `estimate`.

The last three admitted requests before each block, and the block:

<!-- table:last -->
| Run | Request | Sent (UTC) | HTTP | Pre-call budget left | Budget state |
|---|---|---|---|---|---|
| run1 | #38 | 15:47:21 | 200 | $0.0033512 | `normal` |
| run1 | #39 | 15:47:29 | 200 | $0.0020556 | `normal` |
| run1 | #40 | 15:47:37 | 200 | $0.0020556 | `normal` |
| run1 | #41 | 15:47:44 | 429 | $0 | `degraded` + `budget_exceeded` |
| run2 | #8 | 16:09:54 | 200 | $0.0017236 | `normal` |
| run2 | #9 | 16:10:02 | 200 | $0.000428 | `normal` |
| run2 | #10 | 16:10:10 | 200 | $0.000428 | `normal` |
| run2 | #11 | 16:10:18 | 429 | $0 | `degraded` + `budget_exceeded` |
| run3 | #46 | 05:05:43 | 200 | $0.0030632 | `normal` |
| run3 | #47 | 05:05:52 | 200 | $0.0018156 | `normal` |
| run3 | #48 | 05:06:00 | 200 | $0.0018156 | `normal` |
| run3 | #49 | 05:06:09 | 429 | $0 | `degraded` + `budget_exceeded` |
| run3b | #8 | 05:11:26 | 200 | $0.0027392 | `normal` |
| run3b | #9 | 05:11:34 | 200 | $0.0027392 | `normal` |
| run3b | #10 | 05:11:43 | 200 | $0.0002008 | `normal` |
| run3b | #11 | 05:11:52 | 429 | $0 | `degraded` + `budget_exceeded` |
<!-- /table:last -->

## Alert events

All 38 events that Event Grid delivered to the queue, in the order they were raised. Run 1's events reached the queue 71.3 to 71.6 minutes late (next section); the others within a second.

<!-- table:alerts -->
| Run | Raised (UTC) | In the queue (UTC) | Usage counted | Budget | Left | This request |
|---|---|---|---|---|---|---|
| run1 | 2026-11-28 15:46:44 | 2026-11-28 16:58:05 | $0.0401708 | $0.05 | $0.0098292 | $0.0012956 |
| run1 | 2026-11-28 15:46:51 | 2026-11-28 16:58:11 | $0.0414664 | $0.05 | $0.0085336 | $0.0012956 |
| run1 | 2026-11-28 15:46:59 | 2026-11-28 16:58:28 | $0.042762 | $0.05 | $0.007238 | $0.0012956 |
| run1 | 2026-11-28 15:47:07 | 2026-11-28 16:58:35 | $0.0440576 | $0.05 | $0.0059424 | $0.0012956 |
| run1 | 2026-11-28 15:47:15 | 2026-11-28 16:58:50 | $0.0453532 | $0.05 | $0.0046468 | $0.0012956 |
| run1 | 2026-11-28 15:47:22 | 2026-11-28 16:58:50 | $0.0466488 | $0.05 | $0.0033512 | $0.0012956 |
| run1 | 2026-11-28 15:47:28 | 2026-11-28 16:58:54 | $0.0479444 | $0.05 | $0.0020556 | $0.0012956 |
| run1 | 2026-11-28 15:47:38 | 2026-11-28 16:58:59 | $0.04924 | $0.05 | $0.00076 | $0.0012956 |
| run1 | 2026-11-28 15:47:44 | 2026-11-28 16:59:09 | $0.0505356 | $0.05 | $0 | $0.0012956 |
| run2 | 2026-11-28 16:09:09 | 2026-11-28 16:09:10 | $0.0505428 | $0.06 | $0.0094572 | $7.2e-06 |
| run2 | 2026-11-28 16:09:18 | 2026-11-28 16:09:18 | $0.0518384 | $0.06 | $0.0081616 | $0.0012956 |
| run2 | 2026-11-28 16:09:25 | 2026-11-28 16:09:26 | $0.053134 | $0.06 | $0.006866 | $0.0012956 |
| run2 | 2026-11-28 16:09:33 | 2026-11-28 16:09:34 | $0.0544296 | $0.06 | $0.0055704 | $0.0012956 |
| run2 | 2026-11-28 16:09:39 | 2026-11-28 16:09:40 | $0.0557252 | $0.06 | $0.0042748 | $0.0012956 |
| run2 | 2026-11-28 16:09:48 | 2026-11-28 16:09:48 | $0.0569808 | $0.06 | $0.0030192 | $0.0012556 |
| run2 | 2026-11-28 16:09:54 | 2026-11-28 16:09:54 | $0.0582764 | $0.06 | $0.0017236 | $0.0012956 |
| run2 | 2026-11-28 16:10:03 | 2026-11-28 16:10:03 | $0.059572 | $0.06 | $0.000428 | $0.0012956 |
| run2 | 2026-11-28 16:10:11 | 2026-11-28 16:10:12 | $0.0608676 | $0.06 | $0 | $0.0012956 |
| run2 | 2026-11-28 16:10:18 | 2026-11-28 16:10:18 | $0.0621392 | $0.06 | $0 | $0.0012716 |
| run3 | 2026-11-29 05:04:53 | 2026-11-29 05:04:53 | $0.0491664 | $0.06 | $0.0108336 | $0.0012956 |
| run3 | 2026-11-29 05:05:00 | 2026-11-29 05:05:00 | $0.050462 | $0.06 | $0.009538 | $0.0012956 |
| run3 | 2026-11-29 05:05:10 | 2026-11-29 05:05:10 | $0.0517544 | $0.06 | $0.0082456 | $0.0012924 |
| run3 | 2026-11-29 05:05:19 | 2026-11-29 05:05:19 | $0.05305 | $0.06 | $0.00695 | $0.0012956 |
| run3 | 2026-11-29 05:05:27 | 2026-11-29 05:05:27 | $0.0543456 | $0.06 | $0.0056544 | $0.0012956 |
| run3 | 2026-11-29 05:05:37 | 2026-11-29 05:05:37 | $0.0556412 | $0.06 | $0.0043588 | $0.0012956 |
| run3 | 2026-11-29 05:05:43 | 2026-11-29 05:05:44 | $0.0569368 | $0.06 | $0.0030632 | $0.0012956 |
| run3 | 2026-11-29 05:05:53 | 2026-11-29 05:05:53 | $0.0581844 | $0.06 | $0.0018156 | $0.0012476 |
| run3 | 2026-11-29 05:06:02 | 2026-11-29 05:06:02 | $0.05948 | $0.06 | $0.00052 | $0.0012956 |
| run3 | 2026-11-29 05:06:09 | 2026-11-29 05:06:09 | $0.0607756 | $0.06 | $0 | $0.0012956 |
| run3b | 2026-11-29 05:10:43 | 2026-11-29 05:10:43 | $0.0607828 | $0.07 | $0.0092172 | $7.2e-06 |
| run3b | 2026-11-29 05:10:53 | 2026-11-29 05:10:53 | $0.0620784 | $0.07 | $0.0079216 | $0.0012956 |
| run3b | 2026-11-29 05:11:00 | 2026-11-29 05:11:01 | $0.063374 | $0.07 | $0.006626 | $0.0012956 |
| run3b | 2026-11-29 05:11:09 | 2026-11-29 05:11:09 | $0.0646696 | $0.07 | $0.0053304 | $0.0012956 |
| run3b | 2026-11-29 05:11:17 | 2026-11-29 05:11:17 | $0.0659652 | $0.07 | $0.0040348 | $0.0012956 |
| run3b | 2026-11-29 05:11:26 | 2026-11-29 05:11:26 | $0.0672608 | $0.07 | $0.0027392 | $0.0012956 |
| run3b | 2026-11-29 05:11:36 | 2026-11-29 05:11:36 | $0.0685036 | $0.07 | $0.0014964 | $0.0012428 |
| run3b | 2026-11-29 05:11:44 | 2026-11-29 05:11:44 | $0.0697992 | $0.07 | $0.0002008 | $0.0012956 |
| run3b | 2026-11-29 05:11:52 | 2026-11-29 05:11:53 | $0.0710948 | $0.07 | $0 | $0.0012956 |
<!-- /table:alerts -->

## Alert delivery in run 1

| Time (UTC, 28 November) | What happened | Evidence |
|---|---|---|
| 15:46:44 to 15:47:44 | 9 alert events raised by run 1 | the events' `time` |
| 15:47 and 15:48 | Event Grid metrics: 9 matched events, 10 failed delivery attempts, error `Unauthorized`, error type `User` | [`eventgrid_run1.json`](../results/rows/eventgrid_run1.json) |
| after run 1 | 0 events in the queue | the run's read of the queue |
| 15:50:38 to 15:51:54 | the topic got a system-assigned identity, the identity got Azure Service Bus Data Sender on the namespace, the event subscription was switched to `deliveryWithResourceIdentity` | same file, `fix` |
| 16:09:09 to 16:10:18 | run 2's 10 events arrived within a second each | the events' `enqueued_utc` |
| 16:58:05 to 16:59:09 | run 1's 9 events arrived, the first 66.2 minutes after the fix | the events' `enqueued_utc`, read on 29 November |

The namespace's `disableLocalAuth` was `true`, set by a policy of the subscription; the event subscription had delivered with the namespace's keys. A Service Bus namespace created on 29 November by `setup_alert_path.py` in a new resource group also came up with `disableLocalAuth` `true`, and its test event arrived in the queue 10 s after it was published.

## The bill and THR979's estimate

| Deployment, UTC day | Requests | Input tokens | Output tokens | THR979 estimate | Bill | Estimate above the bill |
|---|---|---|---|---|---|---|
| `gpt-4.1-mini`, 2026-11-24 | 536 | 497,599 | 43,139 | $0.268062 | $0.1863852 | +43.8 % |
| `gpt-5.5`, 2026-11-24 | 24 | 48,471 | 6,761 | $0.445185 | $0.372609 | +19.5 % |
| `finops-cc-test`, 2026-11-28 | 55 | 1,900 | 38,362 | $0.0621392 | $0.0621392 | 0.0 % |

The meters of the bill, with the tokens they count and their retail prices:

<!-- table:meters -->
| Deployment, UTC day | Meter | Kind | Tokens | Bill | Retail price |
|---|---|---|---|---|---|
| `gpt-4.1-mini`, 2026-11-24 | `gpt 4.1 mini Inp glbl Tokens` | input | 225,343 | $0.0901372 | $0.0004 / 1K |
| `gpt-4.1-mini`, 2026-11-24 | `gpt 4.1 mini Outp glbl Tokens` | output | 43,139 | $0.0690224 | $0.0016 / 1K |
| `gpt-4.1-mini`, 2026-11-24 | `gpt 4.1 mini cached Inp glbl Tokens` | cached input | 272,256 | $0.0272256 | $0.0001 / 1K |
| `gpt-5.5`, 2026-11-24 | `5.5 ShortCo cd inp Gl 1M Tokens` | cached input | 16,128 | $0.008064 | $0.5 / 1M |
| `gpt-5.5`, 2026-11-24 | `5.5 ShortCo inp Gl 1M Tokens` | input | 32,343 | $0.161715 | $5.0 / 1M |
| `gpt-5.5`, 2026-11-24 | `5.5 ShortCo opt Gl 1M Tokens` | output | 6,761 | $0.20283 | $30.0 / 1M |
| `finops-cc-test`, 2026-11-28 | `gpt 4.1 mini Inp glbl Tokens` | input | 1,900 | $0.00076 | $0.0004 / 1K |
| `finops-cc-test`, 2026-11-28 | `gpt 4.1 mini Outp glbl Tokens` | output | 38,362 | $0.0613792 | $0.0016 / 1K |
<!-- /table:meters -->

- The metric `cacheReadInputTokens` was 0 on 2026-11-24 for every OpenAI deployment of the resource; only the model router deployment reported 28 ([`cache_metric_2026-11-24.json`](../results/rows/cache_metric_2026-11-24.json)).
- On 2026-11-28 the deployment `finops-cc-test` had 55 requests: the 44 and 11 covered requests of runs 1 and 2, blocked ones included. The bill equals the cost control's own count for the day, $0.0621392.
- The bill of the resource from 20 to 27 November, grouped by Foundry's tags ([`bill_by_tags.json`](../results/rows/bill_by_tags.json)): $1.549 with the tag `project` of our project and $1.145 without it, $2.694 in total; by `agent.name`, $0.0333 for `contoso-air-rebooking` and $0.00006675 for one more agent.
- THR979's `get-prices.ps1` at commit `039a26448b`: line 32 holds a stray `s`, and the script stops with `ParserError` at line 34, column 31. Without that line it returned 14 records for `gpt 4.1 mini` and 30 for `5.5` in Sweden Central ([`thr979_get_prices.json`](../results/rows/thr979_get_prices.json)).

## What the portal showed

| Screenshot (UTC) | Minutes after the block | What the portal showed |
|---|---|---|
| [Cost overview](../images/ui_cost_overview.png), 28 Nov 15:26:58 | before the runs | last 7 days about $2.69: agent cost $0.03 (1.53 %), direct model cost $2.15 (98.47 %); gpt-5.6-sol $0.92, gpt-5.5 $0.37, gpt-4.1-mini $0.19 |
| [First Create](../images/ui_create_504.png), 15:39:11 | before the runs | "Couldn't configure Application Insights. Request failed with status code 504"; the second Create, 43 s later, saved the cost control |
| [Cost control list](../images/ui_list_after_block.png), 15:52:26, page not reloaded since 15:40:28 | 4.7 after run 1 | Closest to limit (estimated): `~0% · <$0.01 of $0.05` |
| details pane, opened anew, 15:52:35 | 4.8 after run 1 | Usage this day: "No usage yet this day" |
| [Cost control list](../images/ui_list_reload.png), loaded again, 29 Nov 05:55:13 | 43.4 after run 3b | `~0% · <$0.01 of $0.07`, state On track; "Usage and state loaded for 2 cost controls: 0 limit reached, 0 near threshold, 0 scheduled, 1 expired, 0 usage unknown." A probe 42 s later: HTTP 429, `budget_exceeded` |

The values are read from the screenshots and, for the last row, from the page's text ([`portal_observations.json`](../results/rows/portal_observations.json)); the capture times come from the run's capture log. A screenshot of the list at 16:05:33 UTC on 28 November is byte-identical to the 15:52:26 one and the page had not been reloaded in between, so it is not used.

## What the test does not cover

See the README, [What the test does not cover](../README.md#what-the-test-does-not-cover). One more boundary of this page: the bill comparison covers three deployment-days; it shows how cached tokens move THR979's estimate, not how large the gap is for other workloads.
