# Azure OpenAI Model Migration Benchmark and PTU Traffic Management: gpt-4o-mini to gpt-5.4-nano, WebIQ, gpt-5.6-luna and Priority Processing

[![Models](https://img.shields.io/badge/models-gpt--4o--mini%20%E2%86%92%20gpt--5.4--nano%20%C2%B7%20gpt--5.6--luna-0078D4)](#purpose)
[![Grounding](https://img.shields.io/badge/grounding-web__search__preview%20%2B%20WebIQ-0078D4)](#result-2-webiq-explicit-retrieval-cuts-search-grounded-ttft-by-36-to-60)
[![Traffic](https://img.shields.io/badge/traffic-PTU%20%2B%20APIM%20proactive%20routing-0078D4)](#result-4-azure-monitor-and-apim-proactive-routing-eliminate-429-retry-latency)
[![Measured](https://img.shields.io/badge/measured-Jan%E2%80%93Sep%202026-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Migrating a low-latency Azure OpenAI assistant off retiring `gpt-4o-mini` involves four separate bottlenecks: model inference and reasoning overhead, web-grounding search latency, peak-load pool stalls and retries, and reactive Provisioned Throughput Unit (PTU) spillover on HTTP 429. Between January and September 2026, six benchmark and validation studies were run across Azure OpenAI East US 2 and Sweden Central to answer six questions:

1. Which successor model matches `gpt-4o-mini` latency on the Responses API with built-in Bing search (`web_search_preview` and Foundry Agent V2 + `BingGroundingAgentTool`), and how does prompt caching affect TTFT and monthly TCO?
2. How much user-visible latency is saved by moving web retrieval out of the model tool loop with Microsoft WebIQ (`web.search()`) compared with built-in `web_search_preview`?
3. Why can a tool-free `gpt-5.6-luna` request loop show a ~2 s median with 15 to 60 s tails, and how do `gpt-5.6-luna`, `gpt-5.4-nano` and `gpt-4o-mini` compare across an aligned 21-cell effort matrix on GlobalStandard and DataZoneStandard?
4. How can Azure Monitor alerting, Azure API Management (APIM) proactive routing (`apim-policy-ptu-routing.xml`), and the Node.js monitoring proxy eliminate the 1 to 10 s HTTP 429 retry penalty of reactive PTU spillover?
5. When does Azure OpenAI Priority Processing (preview, 1.75 to 2x PAYGO pricing) deliver measurable throughput and latency gains over Standard PAYGO on `gpt-5.4` ([`AOAI-Priority-Processing-Benchmark/`](AOAI-Priority-Processing-Benchmark/))?
6. What did the earlier 22 January 2026 prompt-cached comparison between `gpt-4o` and `gpt-5.1` measure across 7 streaming scenarios ([`gpt4o-to-gpt51-migration/`](gpt4o-to-gpt51-migration/))?

The headline answers are under [Results](#results), and the reproduction commands are under [Steps](#steps). The full 130 KB benchmark write-up, methodology, 58 tables and appendices live in [`docs/RESULTS.md`](docs/RESULTS.md); offline test coverage is in [`docs/TESTING.md`](docs/TESTING.md); the Bicep and KQL PTU starter kit is documented in [`ptu-monitoring/README.md`](ptu-monitoring/README.md). On 7 December 2026 two earlier projects were merged into this folder as chapters while keeping their own files intact: [`AOAI-Priority-Processing-Benchmark/`](AOAI-Priority-Processing-Benchmark/README.md) and [`gpt4o-to-gpt51-migration/`](gpt4o-to-gpt51-migration/README.md). The Lenovo Qira Chicago model-performance and Model Router studies live separately in [`Model-And-Router-Benchmark`](../Model-And-Router-Benchmark/README.md).

<img src="images/ttft_by_scenario.png" width="900" alt="Grouped bar chart comparing TTFT P50 in seconds for five Azure OpenAI models (gpt-4o-mini, gpt-5.4-nano, gpt-5.4-mini, gpt-5-nano, gpt-5-mini) across five scenarios: S1 Direct AOAI, S2 Foundry without Bing, S3 Foundry plus Bing, S4 web_search_preview, and S5 WebIQ E2E. gpt-4o-mini, gpt-5.4-nano, and gpt-5.4-mini stay near 0.57 to 0.62 s direct, 1.75 to 2.45 s on built-in search, and 0.84 to 1.10 s with WebIQ E2E, while gpt-5-nano and gpt-5-mini reach 3.56 to 4.70 s on built-in search.">

What the figure shows: TTFT P50 across all five tested architectures (S1 Direct AOAI, S2 Foundry without Bing, S3 Foundry + Bing from the March 2026 5-run merge; S4 `web_search_preview` and S5 WebIQ E2E from the 17 June 2026 7-iteration comparison). The `gpt-5.4` family with `reasoning.effort="none"` stays in the same latency tier as `gpt-4o-mini`, while moving search out of the model tool loop with WebIQ cuts TTFT to 0.84 to 1.10 s. Author's chart built from the recorded benchmark runs.

5 things to know before you start:

- **Dates and network path.** The runs span 22 January 2026 (`gpt-4o` vs `gpt-5.1`), 24 to 30 March 2026 (`gpt-4o-mini` migration and PTU monitoring in East US 2), 5 April 2026 (Priority Processing in Sweden Central), 16 to 17 June 2026 (WebIQ in East US 2), and 2 to 3 September 2026 (`gpt-5.6-luna` / `sol` / `terra` in Sweden Central). Every client ran from East Asia, so cross-region RTT (~100 to 200 ms to East US 2) is inside every absolute latency number.
- **Retirement and preview status as of the recorded dates.** [Azure OpenAI Model Retirements](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirements) listed `gpt-4o-mini` (`2024-07-18`) Global/PTU retirement as `2026-10-01`; by 2 September 2026 GlobalStandard rejected new `gpt-4o-mini` deployments (`ServiceModelDeprecating`) while DataZoneStandard still accepted them. `web_search_preview` and [Priority Processing](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/priority-processing) were preview features, and [Microsoft WebIQ](https://www.microsoft.com/en-us/webiq) was waitlist-gated with no public price table as of 17 June 2026.
- **GUARDRAILS prompt token count correction (September 2026).** The 12-section `GUARDRAILS` prompt labelled `~1066 tokens` in March 2026 is reported as `536` input tokens (including a 15-token question) by the Responses API `usage` block on `gpt-5.4`, `gpt-5.4-nano`, and `gpt-5.6-luna`, and `596` tokens in Section 4.3 — below the 1,024-token [prompt caching](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/prompt-caching) threshold. Caching engages once the stable prefix crosses 1,024 tokens, verified on 2 September 2026 with `guardrails-long` (1,202 input tokens).
- **Raw data and Git LFS.** Raw per-request JSON files from the root runs are intentionally kept in the private source repo ([`data/README.md`](data/README.md)); local runs write new JSON files to git-ignored `outputs/`. Chapter JSON datasets and `ptu-monitor-server/package*.json` are stored with Git LFS and appear as pointer files unless `git lfs pull` is run.
- **Scope.** These measurements cover latency (TTFT, derived TPOT, E2E), token throughput (TPS), rate-limit headers, and billing TCO; answer sanity checks verify non-empty grounded or structured outputs and are not a human answer-quality evaluation.

## Results

6 results, in the order of the work:

1. [gpt-5.4-nano matches built-in Bing latency and lowers short-output TCO](#result-1-gpt-54-nano-matches-built-in-bing-latency-and-lowers-short-output-tco): `0.59 s` Direct P50 TTFT vs `0.57 s` (`gpt-4o-mini`), `2.08 s` `web_search_preview` vs `1.57 s`, `1.85 s` Foundry+Bing vs `1.99 s`, and `$2,533` vs `$4,912` monthly cached short-output cost (-48%).
2. [WebIQ explicit retrieval cuts search-grounded TTFT by 36 to 60%](#result-2-webiq-explicit-retrieval-cuts-search-grounded-ttft-by-36-to-60): `183 ms` search-only P50 (`194 ms` P95, 24/24 sanity checks), lowering E2E TTFT to `0.84 s` on `gpt-5.4-mini` (-52.3%), `0.99 s` on `gpt-5.4-nano` (-59.8%), and `1.10 s` on `gpt-4o-mini` (-40.0%).
3. [gpt-5.6-luna decodes fastest; 15 to 62 s tails come from pool holds and retries](#result-3-gpt-56-luna-decodes-fastest-15-to-62-s-tails-come-from-pool-holds-and-retries): `175 tok/s` P50 streaming decode (`3.89 s` max E2E over 25 calls at `max_retries=0`); never-cached DataZone `gpt-5.6-luna` (`none`) finishes in `2.354 s` vs `3.741 s` (`gpt-4o-mini`), while zero-retry holds hit `62.16 s` median on `gpt-5.6-terra` (21/75 calls) and `29.48 s` TTFT once in 1,422 Luna calls.
4. [Azure Monitor and APIM proactive routing eliminate 429 retry latency](#result-4-azure-monitor-and-apim-proactive-routing-eliminate-429-retry-latency): `300`-request stress test at `50` concurrency achieved `100%` rate-limit header availability (`5.7 req/s`, 0 HTTP 429), Azure Monitor verified 8 metrics (`64,425` peak 5-min tokens, `6.78%` of 950K TPM), and the proxy passed `6/6` routing checks.
5. [Priority Processing raises gpt-5.4 speed when output reaches 50 tokens](#result-5-priority-processing-raises-gpt-54-speed-when-output-reaches-50-tokens): across `216` IQR-denoised records, Priority cuts TTFT from `1296 ms` to `1221 ms` (-5.8%), lifts long-input 500-token TPS from `38.2` to `63.6` (+67%, E2E `14.4 s` to `9.1 s`), and cuts 10-concurrent TTFT P95 from `3296 ms` to `1590 ms` (-52%).
6. [Earlier GPT-4o vs GPT-5.1 comparison shows lower latency for gpt-4o and lower cost for gpt-5.1](#result-6-earlier-gpt-4o-vs-gpt-51-comparison-shows-lower-latency-for-gpt-4o-and-lower-cost-for-gpt-51): over `35` prompt-cached streaming requests per model, both scored `35/35`, `gpt-4o` averaged `0.54 s` TTFT / `1.45 s` E2E vs `0.97 s` / `1.72 s` for `gpt-5.1`, and `gpt-5.1` lowered 35-request cost from `$0.0603` to `$0.0258`.

Where they come from: results 1 to 4 are summarized from the full report in [`docs/RESULTS.md`](docs/RESULTS.md) (24 to 30 March 2026 East US 2 migration and PTU runs; 16 to 17 June 2026 East US 2 WebIQ runs; 2 to 3 September 2026 Sweden Central `gpt-5.6` runs across 15 files and 2,976 records), alongside [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml), [`ptu-monitoring/README.md`](ptu-monitoring/README.md), [`ptu-monitoring/infra/ptu-monitoring.bicep`](ptu-monitoring/infra/ptu-monitoring.bicep), [`ptu-monitoring/kql-queries.kql`](ptu-monitoring/kql-queries.kql), [`ptu-monitor-server/src/index.js`](ptu-monitor-server/src/index.js), and [`data/README.md`](data/README.md). Result 5 comes from the 5 April 2026 Sweden Central chapter [`AOAI-Priority-Processing-Benchmark/README.md`](AOAI-Priority-Processing-Benchmark/README.md). Result 6 comes from the 22 January 2026 chapter [`gpt4o-to-gpt51-migration/README.md`](gpt4o-to-gpt51-migration/README.md). Offline validation coverage and what is not tested offline are in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: gpt-5.4-nano matches built-in Bing latency and lowers short-output TCO

Measured on 24 to 28 March 2026 (the first [data file](docs/RESULTS.md#c-data-files) is from 24 March; the original report is dated 28 March in commit `0f9ffd4b`; East Asia to East US 2, Responses API + `stream=True`, 5 independent runs merged = 120 effective samples per model per scenario; `reasoning.effort="none"` on `gpt-5.4`, `"minimal"` direct / `"low"` web search on `gpt-5`). Responses API ran ~2x faster in Direct TTFT than Chat Completions (`0.56–0.58 s` vs `1.20–1.53 s` on `gpt-5.4-nano`).

| Model (East US 2, Responses API streaming) | Direct AOAI P50 TTFT (S1, N=120) | `web_search_preview` P50 TTFT (S4, N=119–120) | Foundry + Bing P50 TTFT (S3, N=120) | Monthly TCO: 100M cached in + 20M out | Short-output monthly: 100M cached req (~4–7 out tok) |
|---|---:|---:|---:|---:|---:|
| `gpt-4o-mini` (baseline, N/A effort) | 0.57 s | 1.57 s | 1.99 s | $19,500 | $4,912 |
| `gpt-5.4-nano` (`effort=none`) | 0.59 s | 2.08 s | 1.85 s | $27,000 (+38%) | $2,533 (-48%) |
| `gpt-5.4-mini` (`effort=none`) | 0.62 s | 1.90 s | 1.95 s | $98,000 (+403%) | not tested |
| `gpt-5-nano` (`effort=minimal/low`) | 1.01 s | 8.93 s | 3.56 s | not modelled | not tested |
| `gpt-5-mini` (`effort=minimal/low`) | 1.09 s | 6.75 s | 3.80 s | not modelled | not tested |

Limits and key findings (full tables in [`docs/RESULTS.md`](docs/RESULTS.md)):

- `gpt-5-mini` and `gpt-5-nano` reject `reasoning_effort="minimal"` with `web_search_preview` (HTTP 400) and must use `"low"`, producing 6.75 to 8.93 s TTFT; `gpt-5-mini` also showed `σ=6.27 s` in Foundry+Bing due to occasional multi-step searches.
- Setting `tool_choice="required"` with `web_search_preview` causes context-window overflow on `gpt-4o-mini` (128K context); keep `tool_choice="auto"` with a single-search system instruction (100% search trigger verified across 120 samples/model).
- Prompt caching changed S3 TTFT by `-0.01 s` on `gpt-5.4-nano` (`1.84 s` cached vs `1.85 s` uncached) — within noise. Caching is a billing lever: `gpt-5.4-nano` cached input is `$0.020/1M` vs `$0.075/1M` on `gpt-4o-mini`, breaking even around `~50` output tokens per request.

### Result 2: WebIQ explicit retrieval cuts search-grounded TTFT by 36 to 60%

Measured on 16 to 17 June 2026 in East US 2 (`outputs/benchmark_websearch_guardrails_20260617_103004.json`, 7 iterations, 2 warmup discarded -> 15 effective samples/model for S1/S5; S4 computed from search-verified success records, N=15 on `gpt-4o-mini`/`gpt-5.4`, N=13 on `gpt-5-nano`, N=10 on `gpt-5-mini`). Separate WebIQ search-only tests measured **183 ms P50 / 194 ms P95** with **24/24** sanity checks passing.

<img src="images/webiq_s1_s4_s5.png" width="900" alt="Grouped bar chart comparing S1 Direct AOAI, S4 built-in web_search_preview, and S5 WebIQ E2E TTFT P50 across five models from the 17 June 2026 7-iteration run. WebIQ E2E is 40% faster on gpt-4o-mini (1.10 s vs 1.83 s), 52% faster on gpt-5.4-mini (0.84 s vs 1.75 s), 60% faster on gpt-5.4-nano (0.99 s vs 2.45 s), 57% faster on gpt-5-nano (2.02 s vs 4.70 s), and 36% faster on gpt-5-mini (3.02 s vs 4.70 s), with WebIQ search accounting for 184 to 195 ms.">

| Model (17 June 2026, 7-iter run) | S1 Direct P50 TTFT | S4 `web_search_preview` P50 TTFT | S5 WebIQ E2E P50 TTFT (vs S4) | WebIQ Search P50 |
|---|---:|---:|---:|---:|
| `gpt-4o-mini` | 0.66 s | 1.83 s | 1.10 s (-40.0%) | 195 ms |
| `gpt-5.4-mini` | 0.68 s | 1.75 s | 0.84 s (-52.3%) | 184 ms |
| `gpt-5.4-nano` | 0.75 s | 2.45 s | 0.99 s (-59.8%) | 186 ms |
| `gpt-5-nano` | 0.69 s | 4.70 s | 2.02 s (-57.0%) | 184 ms |
| `gpt-5-mini` | 0.81 s | 4.70 s | 3.02 s (-35.8%) | 188 ms |

Scope note: S5 requires application-level retrieval code (`WebIQClient.web.search(max_results=5)`) and injecting passages after the static system prefix, whereas S4 keeps orchestration inside the Responses API. Using `ContentFormat.passage` reduced estimated context tokens by 1% (pricing), 23% (news), and 28% (weather) versus `html`. Public WebIQ pages did not list pricing as of 17 June 2026; full 6-API smoke tests and caveats are in [`docs/RESULTS.md`](docs/RESULTS.md).

### Result 3: gpt-5.6-luna decodes fastest; 15 to 62 s tails come from pool holds and retries

Measured on 2 to 3 September 2026 in Sweden Central (Responses API v1, knowledge-only prompts, no tools, `max_retries=0`, 15 JSON files, 2,976 records). At default effort over 25 streaming requests (`seven_wonders`), `gpt-5.6-luna` completed 25/25 with `2.04 s` TTFT P50, `3.14 s` E2E P50, `3.89 s` max E2E, and `175 tok/s` P50 decode; pinning `reasoning.effort="none"` cut Luna TTFT from `2.04 s` to `0.92 s` P50 (`2.24 s` E2E P50).

During the same 2 September 2026 window, `gpt-5.6-sol` hit a live pool saturation event (34/54 requests failed between 04:04 and 04:20 UTC while other models on the same resource served 100%):

```text
429 too_many_requests, code: no_capacity
"The system is currently experiencing high demand and cannot process your request.
 Your request exceeds the maximum usage size allowed during peak load.
 For improved capacity reliability, consider switching to Provisioned Throughput."
```

Enabling SDK default `max_retries=2` turned 4 of 10 Sol calls into HTTP 200 "successes" taking `15.2 s`, `16.7 s` (0 retries, server hold), `20.8 s`, and `25.7 s`. Independent zero-retry server-side holds also appeared: `21/75` requests (28%) on `gpt-5.6-terra` returned headers within 5 s and first token at `62.16 s` median (`0.96 s` SD), `gpt-5.6-sol` hit a `62.5 s` first-token hold, and `1/1,422` Luna requests hit a `29.48 s` TTFT / `29.91 s` E2E zero-retry hold. Interleaved 1,200-token `guardrails-long` tests hit cache on `58/59` requests with no TTFT improvement (`p = 0.06–0.85`).

Aligned never-cached 21-cell matrix (3 September 2026, balanced seed `20260903`, 420 effective streaming requests, 0 failures, `0/20` cache hits in every row; full cached and never-cached tables in [`docs/RESULTS.md`](docs/RESULTS.md)):

| SKU and model (never-cached, N=20/row) | Configured effort | Avg non-visible reasoning tokens | Avg visible output tokens | Cache hits | TTFT P50 / Derived TPOT P50 | E2E P50 |
|---|---:|---:|---:|---:|---:|---:|
| DataZone `gpt-4o-mini` | N/A | 0.0 | 191.9 | 0/20 | 0.808 s / 16.52 ms | 3.741 s |
| DataZone `gpt-5.6-luna` | `none` | 0.0 | 117.6 | 0/20 | 0.908 s / 12.34 ms | 2.354 s |
| DataZone `gpt-5.6-luna` | `medium` | 67.6 | 145.6 | 0/20 | 1.960 s / 8.50 ms | 3.248 s |
| DataZone `gpt-5.6-luna` | `max` | 231.8 | 140.6 | 0/20 | 3.963 s / 8.21 ms | 5.319 s |
| Global `gpt-5.4-nano` | `none` | 0.0 | 121.5 | 0/20 | 0.998 s / 11.11 ms | 2.316 s |
| Global `gpt-5.6-luna` | `none` | 0.0 | 124.7 | 0/20 | 1.061 s / 8.06 ms | 2.236 s |
| Global `gpt-5.4-nano` | `medium` | 0.0 | 122.7 | 0/20 | 1.033 s / 10.34 ms | 2.264 s |
| Global `gpt-5.6-luna` | `medium` | 60.4 | 148.8 | 0/20 | 1.785 s / 7.12 ms | 2.816 s |

Replicated across both cached and never-cached balanced matrices: on DataZone, `gpt-5.6-luna` (`none`) finishes the natural answer sooner (`2.354 s` vs `3.741 s` E2E P50; `gpt-4o-mini` TTFT is 0.05 to 0.10 s sooner, not robust under the two-test gate); on GlobalStandard, `gpt-5.4-nano` reaches first token sooner at `low`/`medium`/`high` while `gpt-5.6-luna` has lower derived TPOT at every effort label; same-model DataZone vs GlobalStandard comparisons show no systematic SKU penalty (`p >= 0.36` at default effort, flipping direction by effort tier in the balanced runs).

### Result 4: Azure Monitor and APIM proactive routing eliminate 429 retry latency

Built-in PTU spillover triggers only after an HTTP 429 failure and adds `retry-after-ms` (typically 1 to 10 s). The three-layer starter kit combines Azure Monitor alerting (`80%` warning / `95%` critical / HTTP 429), APIM proactive routing via [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml) (reads `x-ratelimit-remaining-tokens`, caches `ptu-utilization` for 60 s, routes at `>= 95%` to `paygo-backend`, retries once on 429 with `buffer-response="false"` to preserve streaming TTFT), and built-in spillover as the safety net.

<img src="images/azure_monitor_full_dashboard.png" width="900" alt="Eight-panel Azure Monitor dashboard chart titled Sample Azure Monitor Data: Total Requests, Token Transaction, Average Latency, TPM Utilization and four more panels, with sample values (Total Requests peaking at 60, Token Transaction at about 51,000 tokens in 5 minutes, TPM Utilization at about 5.4% of 950K).">

What the figure shows: the eight panels the monitoring starter kit charts. Its numbers are sample data, as the chart's subtitle says (Sample Azure Monitor Data), not the 30 March 2026 measurements; the measured values are in the table below.

| Validation layer (30 March 2026, East US 2 `gpt-5.4-nano`) | Test input and scope | Observed result | Artifact |
|---|---|---|---|
| Rate-limit header stress test | `300` streaming requests, `50` concurrent | `100%` HTTP 200 (0 HTTP 429), `100%` header availability, `5.7 req/s` | `scripts/stress_test_tpm_utilization.py` |
| Azure Monitor platform metrics | `az monitor metrics list` on PAYGO deployment | 8 metrics checked: `85` requests, `64,425` peak 5-min tokens (`6.78%` of 950K TPM), `300–380 ms` latency | [`ptu-monitoring/infra/ptu-monitoring.bicep`](ptu-monitoring/infra/ptu-monitoring.bicep) |
| Log Analytics KQL + Live Metrics | Diagnostic settings (`AllMetrics` + `allLogs`) + OpenTelemetry proxy | `74` requests (`avg=307 ms`, `P95=476 ms`) at 06:05 UTC; Live Metrics `< 1 s` latency (peak ~20/s incoming, 0/s failures) | [`ptu-monitoring/kql-queries.kql`](ptu-monitoring/kql-queries.kql) |
| Routing logic E2E proxy | 6 endpoint tests on `ptu-monitor-server` | `6/6` passed: `0%` -> `ptu` (`TTFT=1226 ms`), simulated `96%` -> `paygo`, `50%` -> `ptu`, `POST /api/stress` 10/10 | [`ptu-monitor-server/src/index.js`](ptu-monitor-server/src/index.js) |

Verified Log Analytics output recorded on 30 March 2026:

```text
KQL: AzureDiagnostics | where Category == 'RequestResponse'
     | summarize reqs=count(), avg_ms=avg(DurationMs), p95_ms=percentile(DurationMs,95) by bin(TimeGenerated,5m)

Results:
  2026-03-30T06:05:00  74 requests  avg=307ms  P95=476ms
  2026-03-30T06:10:00  16 requests  avg=418ms  P95=1413ms
```

Limit: `AzureOpenAIProvisionedManagedUtilizationV2` returns no data on PAYGO by design; run `scripts/stress_test_tpm_utilization.py` against a live PTU deployment to verify PTU rate-limit headers before applying [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml).

### Result 5: Priority Processing raises gpt-5.4 speed when output reaches 50 tokens

Measured on 5 April 2026 in Sweden Central on `gpt-5.4` (`2026-03-05`, GlobalStandard, `reasoning_effort=none`, `stream=True`, interleaved Standard vs Priority, `216` records IQR-denoised). Full tables, SLA checks, and cost-benefit analysis live in [`AOAI-Priority-Processing-Benchmark/README.md`](AOAI-Priority-Processing-Benchmark/README.md).

<img src="AOAI-Priority-Processing-Benchmark/images/priority_processing_benchmark.png" width="900" alt="Benchmark chart from 5 April 2026 comparing Azure OpenAI Standard PAYGO and Priority Processing on gpt-5.4 across output lengths, showing Priority keeping TPS at 49.8 tokens per second or more and reducing E2E latency.">

| Input and output length (`gpt-5.4`, 5 April 2026) | Standard TPS | Priority TPS (delta) | Standard E2E | Priority E2E (delta) | Concurrent TTFT P95 (10 concurrent, 200 tokens) |
|---|---:|---:|---:|---:|---:|
| Short input, 50 tokens | 34.9 | 48.4 (+39%) | 2.6 s | 2.2 s (-18%) | — |
| Short input, 200 tokens | 42.7 | 58.4 (+37%) | 5.8 s | 4.6 s (-21%) | 3296 ms -> 1590 ms (-52%) |
| Short input, 500 tokens | 45.1 | 60.9 (+35%) | 11.9 s | 9.4 s (-21%) | — |
| Short input, 1000 tokens | 43.1 | 59.7 (+39%) | 24.5 s | 17.9 s (-27%) | — |
| Long input, 200 tokens | 40.1 | 59.8 (+49%) | 6.1 s | 4.6 s (-25%) | — |
| Long input, 500 tokens | 38.2 | 63.6 (+67%) | 14.4 s | 9.1 s (-37%) | — |

Key limits: across all lengths (N=99/tier, IQR-denoised), Priority lowers TTFT P50 from `1296 ms` to `1221 ms` (-5.8%) and tightens dispersion (`±81 ms` to `±34 ms`). For outputs `<= 30` tokens, generation time is `~97 ms` (7% of E2E), yielding no measurable TPS gain (`±2%`). Standard failed the 50 TPS bar in 5 of 6 scenarios (`38.2–45.7` TPS), while Priority stayed at `49.8–63.1` TPS. Priority costs 1.75 to 2x Standard (2x for GPT-5.4), is limited on `gpt-5.4` to 3 regions as of April 2026, and downgrades prompts >128K tokens or >50% TPM ramps under 15 minutes.

### Result 6: Earlier GPT-4o vs GPT-5.1 comparison shows lower latency for gpt-4o and lower cost for gpt-5.1

Recorded on 22 January 2026 in [`gpt4o-to-gpt51-migration/README.md`](gpt4o-to-gpt51-migration/README.md) across 7 streaming scenarios × 5 runs = `35` requests per model (~1,030 tokens of fixed cache-key padding). The generating script is not included in the folder; raw output is stored via Git LFS in `gpt4o-to-gpt51-migration/benchmark_results.json`.

| Metric (35 streaming requests per model, 22 January 2026) | `gpt-4o` | `gpt-5.1` |
|---|---:|---:|
| Correct answers | 35 / 35 | 35 / 35 |
| Average end-to-end latency | 1.45 s | 1.72 s |
| Average time to first token (TTFT) | 0.54 s | 0.97 s |
| Input tokens served from prompt cache | 95.9% | 74.3% |
| Total cost of the 35 requests (USD) | $0.0603 | $0.0258 |

`gpt-4o` had lower average latency in 6 of the 7 scenarios; `gpt-5.1` was faster on the long English product description (`2.01 s` vs `2.67 s`).

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Latency runs of result 1, March 2026: 5 runs of S1 to S3 (2,250 API calls), 5 runs of S4 and 2 prompt-cached runs | Client: Windows VM in East Asia; Azure OpenAI GlobalStandard (PAYGO) deployments in East US 2, called directly and through a Foundry Agent V2 project with Bing grounding | not recorded | Client VM size not recorded; Azure OpenAI tokens and Bing grounding: totals not recorded |
| Intent-classification run of result 1: 10 queries × 10 iterations per model | Azure OpenAI; region not recorded | not recorded | Azure OpenAI tokens: 0.092 USD (`gpt-4o-mini`) and 0.127 USD (`gpt-5.4-nano`) per 1,000 requests without caching; run totals not recorded |
| WebIQ runs of result 2, 16 and 17 June 2026: a search-only test, and S1, S4 and S5 in 7 iterations including 2 warmups | Client in East Asia; the WebIQ API; Azure OpenAI GlobalStandard (PAYGO) in East US 2 | not recorded | Azure OpenAI tokens: totals not recorded; WebIQ had no public price on 17 June 2026 |
| Other `gpt-5.6` runs of result 3, 2 and 3 September 2026: default settings, SDK retries, effort ladder, capability spread, same-venue `gpt-4o-mini` baseline and the cached 21-cell matrix | Client: Windows workstation in East Asia; Azure OpenAI GlobalStandard and DataZoneStandard deployments in Sweden Central | not recorded | Azure OpenAI tokens: totals not recorded |
| 1,200-token system-prompt run of result 3, three conditions one after another (3 × 68 records), 2 September 2026 | Same client; `gpt-5.6-luna`, `gpt-5.6-sol`, `gpt-5.6-terra` and `gpt-5.4-nano` on GlobalStandard | 13 minutes, 06:20 to 06:33 UTC | Azure OpenAI tokens: totals not recorded |
| 1,200-token system-prompt run of result 3, conditions interleaved (204 records), 2 September 2026 | Same client and deployments | 15 minutes, 07:30 to 07:45 UTC | Azure OpenAI tokens: totals not recorded |
| Cache-miss check of result 3: four cells, cached and never cached (176 records, 160 counted), 3 September 2026 | Same client; `gpt-4o-mini` and `gpt-5.6-luna` on DataZoneStandard, `gpt-5.4-nano` and `gpt-5.6-luna` on GlobalStandard | 11 minutes, 12:57 to 13:08 UTC | Azure OpenAI tokens: totals not recorded |
| Never-cached 21-cell matrix of result 3 (462 records, 420 counted), 3 September 2026 | Same client and four deployments | 29 minutes, 13:34 to 14:03 UTC | Azure OpenAI tokens: totals not recorded |
| PTU monitoring validation of result 4, 30 March 2026: stress test of 300 requests at 50 concurrency, Azure Monitor metrics, Log Analytics KQL, Live Metrics and 6 routing checks | Azure OpenAI `gpt-5.4-nano` PAYGO in East US 2 with Azure Monitor, Log Analytics and Application Insights; the routing proxy `ptu-monitor-server` on an Azure VM | not recorded | VM size not recorded; Azure OpenAI tokens and the monitoring services: charges not recorded |
| Priority Processing run of result 5, 5 April 2026: Standard and Priority interleaved, 216 records | Client: Windows VM in East Asia; Azure OpenAI `gpt-5.4` GlobalStandard in Sweden Central | not recorded | Client VM size not recorded; Azure OpenAI tokens: totals not recorded; Priority is billed at 2x Standard for `gpt-5.4` |
| Comparison of result 6, 22 January 2026: 35 streaming requests per model | Azure OpenAI; region and client not recorded | not recorded | Cost of the 35 requests as recorded in the file: 0.0603 USD for `gpt-4o`, 0.0258 USD for `gpt-5.1` |
| Offline tests of step 1 | Your machine; measured on Windows with Python 3.13.17 on 8 December 2026 | Under 1 second: 0.27 to 0.34 s in 3 runs, `Ran 14 tests`, `OK` | No Azure charge |

Where these come from: the four measured times are the UTC windows that [`docs/RESULTS.md`](docs/RESULTS.md) records for those runs, in section 3.5.6 (the interleaved run and its first pass, which ran one condition after another) and section 3.5.8 (the cache-miss check and the never-cached matrix); no other run in this folder records how long it took. Dates, record counts and where each run ran come from the WebIQ addendum, sections 2, 3.4, 3.5, 4.1, 4.3, 7.6 and 7.7 and appendix C of the same file, from section 8 (Methodology) of [`AOAI-Priority-Processing-Benchmark/README.md`](AOAI-Priority-Processing-Benchmark/README.md) and from [`gpt4o-to-gpt51-migration/README.md`](gpt4o-to-gpt51-migration/README.md), which also records the cost of the requests of result 6. No stage records an Azure VM size, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026) applies. Azure OpenAI bills per token: the prices per million tokens behind the TCO of result 1 are in section 4.2 of `docs/RESULTS.md` and the cost per 1,000 intent-classification requests in section 4.3, but the runs did not record their token totals; only result 6 records the total cost of its requests. Not included: the client machines, Bing grounding, WebIQ, Azure Monitor, Log Analytics, Application Insights, storage, network and idle time. The offline-test time is the wall-clock time of `python -m unittest discover -s tests`, run 3 times in this folder on 8 December 2026.

## Steps

Follow these steps to verify the repository offline and reproduce any benchmark or PTU monitoring path in your own subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-clone the project, install Python dependencies, and run the offline tests | `git sparse-checkout set Agents/AOAI-Model-Migration-Benchmark`, `python -m unittest discover -s tests -v` | seconds (offline tests) |
| 2 | your machine | run S1 Direct, S4 `web_search_preview`, and optional S5 WebIQ benchmarks | `python scripts/benchmark_websearch_guardrails.py --endpoint ... --api-key ... [--webiq-key ...]` | not recorded |
| 3 | your machine | run the `gpt-5.6` knowledge-only direct latency benchmark and verify saved tables | `python scripts/benchmark_luna_knowledge_qa.py --endpoint ... --models ... --max-retries 0` | 11 min (160-req cache run); 29 min (420-req matrix); other modes not recorded |
| 4 | Azure + your machine | deploy Azure Monitor + APIM Bicep starter kit, apply `apim-policy-ptu-routing.xml`, and stress-test rate-limit headers | `./deploy.sh ...`, `python scripts/stress_test_tpm_utilization.py ...` | ~5 min for Log Analytics KQL data to appear; deploy/stress runtimes not recorded |
| 5 | your machine | reproduce the Priority Processing benchmark against `gpt-5.4` | `python AOAI-Priority-Processing-Benchmark/scripts/benchmark_priority_processing.py --endpoint ... --api-key ... --deployment ...` | not recorded |

Prerequisites:

- **Python and packages.** Python 3.10+ with `requirements.txt` (`openai==2.14.0`, `httpx==0.28.1`, `numpy==2.2.1`, `requests==2.32.3`, `azure-ai-projects==2.0.0b2`, `azure-identity==1.19.0`, `webiq==0.1.0`). The offline test suite uses the standard library only.
- **Azure OpenAI deployments and auth.** An Azure OpenAI resource with API key (or `az login` Microsoft Entra ID for `scripts/benchmark_luna_knowledge_qa.py`) and Responses API (`2025-04-01-preview` or `/openai/v1/responses`) access. Foundry Agent scripts (`benchmark_3s_detective.py`, `benchmark_3s_cached.py`) also require `AZURE_AI_PROJECT_ENDPOINT` and `BING_CONNECTION_NAME`.
- **Optional WebIQ access.** A `WEBIQ_API_KEY` (or `--webiq-key`) from the gated WebIQ portal for S5 explicit retrieval and `benchmark_webiq_personal_search.py`.
- **Optional PTU monitoring and proxy.** Azure CLI (`az`) with deployment permissions on the target resource group for `ptu-monitoring/deploy.sh`, plus Node.js 18+ and an Application Insights connection string if you run `ptu-monitor-server/`.
- **Git LFS.** Run `git lfs pull` if you need the raw JSON files inside `AOAI-Priority-Processing-Benchmark/data/`, `gpt4o-to-gpt51-migration/benchmark_results.json`, or `ptu-monitor-server/package.json`.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/AOAI-Model-Migration-Benchmark
cd Agents/AOAI-Model-Migration-Benchmark
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The last command needs no Azure credentials or third-party packages and ends with:

```text
Ran 14 tests in <n>s

OK
```

### 2. Run the web_search_preview and WebIQ grounding benchmarks

```bash
python scripts/benchmark_websearch_guardrails.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --api-key YOUR_API_KEY \
  --webiq-key YOUR_WEBIQ_API_KEY \
  --iterations 7 --warmup 2

export WEBIQ_API_KEY="YOUR_WEBIQ_API_KEY"
python scripts/benchmark_webiq_personal_search.py \
  --mode search --iterations 5 --warmup 1
```

`benchmark_websearch_guardrails.py` prints a per-model summary and writes JSON to `outputs/benchmark_websearch_guardrails_<timestamp>.json`:

```text
======================================================================
  GRAND SUMMARY — S1 vs S4 (web_search_preview) vs S5 (WebIQ)
======================================================================
  Model            |   S1 P50 |   S4 P50 |   S5 P50 |    WS OH | WebIQ OH |  S5 faster
  ------------------------------------------------------------------------------------------
  gpt-5.4-nano     |    0.75s |    2.45s |    0.99s |   +1.71s |   +0.24s |      59.8%

Saved: outputs/benchmark_websearch_guardrails_<timestamp>.json
DONE.
```

### 3. Run the gpt-5.6 knowledge-only direct latency benchmark

```bash
python scripts/benchmark_luna_knowledge_qa.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --models gpt-5.6-luna,gpt-5.6-sol,gpt-5.6-terra,gpt-5.4,gpt-5.4-nano \
  --queries seven_wonders --mode both --iterations 27 --warmup 2 --max-retries 0

python scripts/benchmark_luna_knowledge_qa.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --models gpt-5.6-luna,gpt-5.6-terra,gpt-5.4-nano,gpt-5.6-sol \
  --conditions guardrails-long,guardrails-long+bust,none --iterations 17 --warmup 2

python scripts/benchmark_luna_knowledge_qa.py --report-from outputs/benchmark_luna_knowledge_qa_<timestamp>.json
python scripts/verify_luna_readme_numbers.py outputs/ docs/RESULTS.md docs/RESULTS_CN.md
```

Each saved JSON record logs HTTP status, `x-request-id` / `apim-request-id`, `retries_taken`, `auth_seconds`, `cached_tokens`, TTFT, derived TPOT, and E2E; `verify_luna_readme_numbers.py` recomputes the Section 3.5 tables from local `outputs/` traces and exits 0 only when `README_NUMBER_CHECK=PASS`.

### 4. Deploy PTU monitoring, apply the APIM policy, and run the TPM stress test

```bash
cd ptu-monitoring
chmod +x deploy.sh
./deploy.sh \
  --resource-group rg-<your-resource-group> \
  --aoai-name your-aoai-resource \
  --ptu-endpoint https://<your-resource>.openai.azure.com \
  --paygo-endpoint https://<your-resource>.openai.azure.com \
  --email ops-team@company.com

cd ..
python scripts/stress_test_tpm_utilization.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --api-key YOUR_API_KEY \
  --deployment gpt-5.4-nano \
  --concurrency 50 --total 300 \
  --output results.json
```

After `./deploy.sh` finishes, paste [`apim-policy-ptu-routing.xml`](apim-policy-ptu-routing.xml) into your APIM API operation policy editor and confirm that the upstream URL contains only one `/openai/deployments/...` segment. `stress_test_tpm_utilization.py` prints per-request headers and ends with:

```text
============================================================
SUMMARY:
  Total time:    <n>s
  Success (200): 300
  HTTP 429:      0
  Other errors:  0
  Throughput:    5.7 req/s
  429 Rate:      0.0%
```

### 5. Run the Priority Processing chapter benchmark

```bash
python AOAI-Priority-Processing-Benchmark/scripts/benchmark_priority_processing.py \
  --endpoint https://<your-resource>.openai.azure.com \
  --api-key YOUR_API_KEY \
  --deployment YOUR_DEPLOYMENT_NAME \
  --iterations 8 --warmup 2
```

See [`AOAI-Priority-Processing-Benchmark/README.md`](AOAI-Priority-Processing-Benchmark/README.md) for supported models, regions, and IQR denoising details.

### If a step stops

| You see | Do |
|---|---|
| `Missing required environment variables: ...` | Export `AZURE_OPENAI_ENDPOINT` and `AZURE_OPENAI_API_KEY` (plus `AZURE_AI_PROJECT_ENDPOINT` and `BING_CONNECTION_NAME` for `benchmark_3s_*.py`). |
| `Set WEBIQ_API_KEY or pass --webiq-key. Do not hardcode keys.` or `E2E mode requires AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY.` | Set `WEBIQ_API_KEY` (and the AOAI variables for `--mode e2e`) in the shell before running `benchmark_webiq_personal_search.py`. |
| `benchmark_websearch_guardrails.py is required because this benchmark reuses its GUARDRAILS prompt and model metadata.` | Run the personal-search scripts from the project root and keep all scripts inside `scripts/`. |
| `--endpoint or AZURE_OPENAI_ENDPOINT is required`, `Unknown query id '...'`, or `'none+bust' is meaningless` | Pass a valid `--endpoint`, select `--queries` from `seven_wonders`, `tcp_udp`, `palindrome_py`, `speed_math`, `json_capitals`, or `all`, and pair `+bust` only with a non-empty system prompt preset. |
| HTTP 400 with `gpt-5-mini` / `gpt-5-nano` and `web_search_preview` | `gpt-5` models reject `reasoning_effort="minimal"` with `web_search_preview`; use `effort="low"` minimum, or switch to `gpt-5.4-nano` (`none`) or WebIQ explicit retrieval. |
| `Your input exceeds the context window` on `gpt-4o-mini` with `web_search_preview` | Remove `tool_choice="required"`, leave `tool_choice` at default (`auto`), and instruct a single search in the system prompt. |
| `429 too_many_requests, code: no_capacity` or a 15 to 62 s HTTP 200 stall | Re-run with `--max-retries 0`, capture `x-request-id` / `apim-request-id` to escalate the pool event, and route latency-critical traffic through PTU with APIM proactive routing. |
| `ServiceModelDeprecating` when deploying `gpt-4o-mini` on GlobalStandard | Deploy `gpt-4o-mini` on `DataZoneStandard` for baseline comparison only, or deploy `gpt-5.4-nano`. |
| `cached_tokens` stays `0` with the 12-section `GUARDRAILS` prompt | That prompt is `536` tokens on `gpt-5.4` / `gpt-5.6-luna` (below the 1,024-token threshold); check `usage.input_tokens_details.cached_tokens` and test with `--conditions guardrails-long,guardrails-long+bust,none`. |
| `Unknown: <arg>` in `ptu-monitoring/deploy.sh` or upstream path `/openai/openai/...` | Pass only `--resource-group`, `--aoai-name`, `--ptu-endpoint`, `--paygo-endpoint`, `--email`, and `--location`, and align APIM backend URLs with your operation path. |
| `version https://git-lfs.github.com/spec/v1` in a chapter JSON file or `ptu-monitor-server/package.json` | Run `git lfs pull` before running `npm install` or loading chapter raw JSON files. |
