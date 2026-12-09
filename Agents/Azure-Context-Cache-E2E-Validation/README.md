# Azure Context Cache Customer Evaluation

[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/azure-context-cache-e2e-validation-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/azure-context-cache-e2e-validation-ci.yml)
[![CPython 3.11 AMD64](https://img.shields.io/badge/CPython-3.11%20AMD64-3776AB)](https://www.python.org/)
[![PowerShell 7+](https://img.shields.io/badge/PowerShell-7%2B-5391FE)](https://learn.microsoft.com/powershell/)
[![Upstream pin](https://img.shields.io/badge/AzureContextCache-7d1029a5-247A45)](https://github.com/Azure/AzureContextCache/commit/7d1029a5e8b59b1805e70992c85ffe6798d2f47a)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

[中文](README-CN.md) | [Source](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Azure-Context-Cache-E2E-Validation) | [Official source](https://github.com/Azure/AzureContextCache)

## Purpose

Azure OpenAI applications that repeatedly send the same long system instructions, tool definitions, examples, or reference material already get implicit model-default prompt caching. Azure Context Cache (Private Preview) adds a named, RBAC-scoped Azure resource with a customer-declared lifetime (`timeToLive`). **If you read one paragraph, read this one.** Context Cache is a **governance and ownership** feature, not a faster cache. It gives you a named Azure resource in your own subscription, region, and RBAC boundary, with a lifetime you declare. This repository verified all of that against a real Azure control plane, then tested cross-day reuse, deployment isolation, latency, and observability on `gpt-5.4` (`2026-03-05-contextcache`) in `centralus` between `2026-08-18` and `2026-08-24` to answer five questions:

1. Do the named `Microsoft.Storage/contextCaches` resource, the `contextCacheContainerId` deployment binding, and the pinned official Responses API Quickstart work end to end?
2. Beyond the documented 24-hour extended-retention ceiling of default prompt caching, does a bound Context Cache container yield a cross-day cache hit?
3. Do separate deployments in one Azure OpenAI account form a prefix cache isolation boundary?
4. Is a Context Cache-bound deployment faster than default prompt caching on cache hits?
5. Can an operator inspect the container resource, read container-level metrics in Azure Monitor, or list cached prefixes inside the container?

The measured answers are under [Results](#results). The decision summary, workload fit, business-value model, storage topology, RAG composition pattern, evidence boundaries, security rules, and references are under [Customer Architecture, Value, and Boundaries](#customer-architecture-value-and-boundaries). To run the offline checks or reproduce the live E2E and paired-prefix probe in your own subscription, follow [Steps](#steps). Detailed methodology and offline test coverage live in [`docs/METHOD.md`](docs/METHOD.md) and [`docs/TESTING.md`](docs/TESTING.md).

![Azure Context Cache customer application architecture](images/customer-architecture.svg)

What the figure shows: the customer application puts stable instructions, tool schemas, examples, and shared references in the stable prefix and appends changing task data as the dynamic suffix. The application still calls only the Azure OpenAI Responses API and never uploads the prompt to Blob Storage. The linked Azure OpenAI deployment consults `default-container` under `Microsoft.Storage/contextCaches` through `contextCacheContainerId`, populates on miss, reuses on hit, and returns `cached_tokens` telemetry. This is an original explanatory diagram created for this repository from the pinned official Quickstart contract.

Four things to know before you start: all live observations were captured between `2026-08-18` and `2026-08-24` in `centralus` against the **Private Preview** (`gpt-5.4` / `2026-03-05-contextcache`, `Azure/AzureContextCache` commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a`) and reflect service behavior as of those dates with no SLA or production-readiness guarantee; both default prompt caching and Context Cache were active during the single-run baseline, so single-run `cached_tokens` do not prove incremental Context Cache value; incremental retention from the linked Context Cache arm was **not observed in this environment**, and no incremental hit-rate, cost, or latency benefit is claimed; and live runs create billable Azure resources in a new resource group without automatic cleanup.

## Results

Five results, in the order of the work:

1. [Named cache resource and deployment binding verified on ARM](#result-1-named-cache-resource-and-deployment-binding-verified-on-arm): `Microsoft.Storage/contextCaches/<name-prefix>-cache` and `default-container` reported `Succeeded` (`timeToLive = 7` days), all three `contextCacheContainerId` values matched, and the `2026-08-18` baseline completed `6/6` Responses API calls (`5/5` warm hits at `2304` cached tokens).
2. [Cross-day incremental retention not observed beyond 24 hours](#result-2-cross-day-incremental-retention-not-observed-beyond-24-hours): the `2026-08-23` bound-first test returned `cached_tokens=0` after `43.83` idle hours, and the `2026-08-23/24` cache-key-isolated paired-prefix test returned `cached_tokens=0` on both arms (`input_tokens=2512`) after `26.012` idle hours.
3. [Prefix cache state crosses deployment boundaries in both directions](#result-3-prefix-cache-state-crosses-deployment-boundaries-in-both-directions): on `2026-08-23`, an unbound control deployment called `3.185` seconds after the bound arm's cold miss returned `2304` cached tokens (`1678 ms` versus `3182 ms`), matching an earlier reverse observation (`3.759` seconds).
4. [No latency advantage over default prompt caching](#result-4-no-latency-advantage-over-default-prompt-caching): hit-vs-hit latency (`n = 11` per arm) averaged `1877.8 ms` (sd `365.3 ms`) bound versus `2047.9 ms` (sd `766.8 ms`) unbound — a `170 ms` gap smaller than either standard deviation whose sign flipped across phases; hits beat misses overall (`1962.9 ms` versus `3368.5 ms`, latency cut by `41.7%`).
5. [ARM shows container metadata, metrics had a rollout gap, entries cannot be listed](#result-5-arm-shows-container-metadata-metrics-had-a-rollout-gap-entries-cannot-be-listed): ARM reads `provisioningState`, `modelName`, `timeToLive`, and binding; Azure Monitor documented `6` container metrics on `2026-08-21` ([metric reference](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-storage-contextcaches-contextcachecontainers-metrics)), but `centralus` returned `BadRequest` / `ResourceTypeNotSupported` on `2026-08-23`; no public API lists cached prefixes.

Where they come from: every number above comes from live runs in `centralus` between `2026-08-18` and `2026-08-24` using `gpt-5.4` (`2026-03-05-contextcache`) and the pinned official Quickstart (`7d1029a5e8b59b1805e70992c85ffe6798d2f47a`) on Windows (`LOCAL_WINDOWS`, CPython `3.11.9 AMD64`). Full experimental controls and predeclared verdict matrices are in [`docs/METHOD.md`](docs/METHOD.md), offline test definitions are in [`docs/TESTING.md`](docs/TESTING.md), and sanitized machine-readable records are in [`evidence/README.md`](evidence/README.md), [`evidence/verified-run-summary.json`](evidence/verified-run-summary.json), [`evidence/paired-prefix-follow-up.json`](evidence/paired-prefix-follow-up.json), and [`evidence/validation-history.json`](evidence/validation-history.json).

### Result 1: Named cache resource and deployment binding verified on ARM

#### Context Cache-Specific Validation

| Validation target | Method | Result | What it establishes |
|---|---|---|---|
| Named cache resource | Read back ARM resources | `Microsoft.Storage/contextCaches/<name-prefix>-cache` and `default-container` both reported `Succeeded`; TTL was 7 days | A manageable, auditable explicit-cache resource exists in the customer subscription |
| Deployment binding | Cross-check ARM output, deployment property, and container resource ID | All three `contextCacheContainerId` values matched exactly | The Azure OpenAI deployment is explicitly linked to the named container |
| Data-plane path | Call the Responses API while the binding remains present | `6/6` calls completed | The bound official product path operates end to end |
| Cross-day reuse beyond the default ceiling | Linked-first controlled call after a sealed `43.83` h idle window | **Not observed** — bound deployment returned `cached_tokens=0` | The container's 7-day TTL did not yield a cross-day data-plane hit in this environment |
| Isolated cross-day differential | Equal-token, distinct prefix family per arm; warm both, then wait at least `26` h | **Complete — incremental retention not observed** — both arms returned `cached_tokens=0` after `26.012` h | The stronger isolated comparison did not observe a post-24-hour retention advantage for the linked arm in this environment |
| Deployment cache isolation | Compare arms within one Azure OpenAI account | **Not present** — reuse observed in both directions | Separate deployments in one account are not a cache isolation boundary |
| Incremental hit rate / cost / latency benefit | Controlled comparison against model-default prompt caching | **Not established** | No supportable claim in either direction |

The `2026-08-18` E2E used an Azure subscription approved for the Private Preview and pinned the official Quickstart to commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a`. The single-run generic cache telemetry remains in the [public evidence notes](evidence/README.md) for audit only; it is not evidence of incremental Context Cache value.

#### Test Information, Procedure, and Evidence

| Item | Verified value |
|---|---|
| Observation date | `2026-08-18` |
| Execution plane | `LOCAL_WINDOWS` |
| Azure region | `centralus` |
| Official source | `Azure/AzureContextCache` at commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a` |
| Runtime | CPython `3.11.9 AMD64`; orchestration through PowerShell 7 and Azure CLI user authentication |
| Deployment | `gpt-5.4`, model version `2026-03-05-contextcache`, Responses API `preview` |
| Cache contract | Model-specific Context Cache container, 7-day TTL, explicit `contextCacheContainerId` binding |
| Request pattern | 1 warm-up request followed by 5 parallel requests |

This table describes the sanitized validation environment, not a supported-region or production-sizing recommendation.

#### Sanitized Test Log

The following human-readable excerpt is rendered from [`evidence/verified-run-summary.json`](evidence/verified-run-summary.json). It is **not** the private raw stdout/stderr; cloud identifiers, endpoints, identities, and deployment records remain excluded.

```text
[run] observed_at=2026-08-18 upstream_commit=7d1029a5e8b59b1805e70992c85ffe6798d2f47a
[environment] execution_plane=LOCAL_WINDOWS region=centralus python="3.11.9 AMD64"
[deployment] model=gpt-5.4 model_version=2026-03-05-contextcache api_version=preview cache_ttl_days=7
[call 1] latency_ms=5820 input_tokens=2607 cached_tokens=0    output_tokens=200
[call 2] latency_ms=3791 input_tokens=2571 cached_tokens=2304 output_tokens=126
[call 3] latency_ms=3751 input_tokens=2681 cached_tokens=2304 output_tokens=200
[call 4] latency_ms=3671 input_tokens=2675 cached_tokens=2304 output_tokens=200
[call 5] latency_ms=3215 input_tokens=2570 cached_tokens=2304 output_tokens=133
[call 6] latency_ms=3784 input_tokens=2540 cached_tokens=2304 output_tokens=200
[summary] successful_calls=6 warm_hits=5/5 warm_cached_tokens=2304 verdict=PASS
```

These latency values are retained for auditability only. One run cannot establish a latency distribution or a production performance claim.

#### Test Results

The checked-in [`validation-history.json`](evidence/validation-history.json) preserves both complete and rejected runs:

| Date | Execution path | Completed calls | Transport errors | Cache result | Verdict |
|---|---|---:|---:|---:|---|
| `2026-08-18` | `official-baseline` | 6 | 0 | 5/5 warm hits | **PASS** |
| `2026-08-19` | `public-wrapper-reference` | 6 | 0 | 4/5 warm hits | **PASS** |
| `2026-08-19` | `hardened-wrapper-probe-1` | 3 | 3 | Not scored | **REJECTED — INCOMPLETE** |
| `2026-08-19` | `hardened-wrapper-probe-2` | 2 | 4 | Not scored | **REJECTED — INCOMPLETE** |
| `2026-08-23` | `cross-day-attribution` | 2 | 0 | Bound arm `cached_tokens=0` after `43.83` h idle | **COMPLETE — HYPOTHESIS FALSIFIED** |
| `2026-08-23/24` | `paired-prefix-follow-up` | 6 | 0 | Warm: both `0 -> 2304`; Verify after `26.012` h: both `0` | **COMPLETE — INCREMENTAL RETENTION NOT OBSERVED** |

Rejected runs stay in the evidence set. They are neither deleted nor converted into passes. Transport errors occur before a call completes, so no cache score is derived from them.

The cross-day attribution row is a completed run whose result contradicted the hypothesis it was designed to test. It is reported as-is. The paired-prefix row is also complete: its verdict was selected from the matrix frozen before Verify, not chosen after seeing the result. A negative result is evidence and is not removed or converted into a pass.

### Result 2: Cross-day incremental retention not observed beyond 24 hours

This is the one question a customer cannot answer from documentation alone, so this repository tested it directly.

**Current evidence status (`2026-08-24`).** The `43.83`-hour linked-first run on `2026-08-23` is a completed historical observation and remains published unchanged. It is not the final matched two-arm comparison because both deployments used the same content-keyed prefix. The stronger `2026-08-23/24` follow-up assigns each arm an equal-length but distinct marker before the original stable prompt. Its warm phase passed on both arms (`linked: 0 -> 2304`, `control: 0 -> 2304`, `input_tokens=2513` throughout). After `26.012` idle hours, the one-call-per-arm verification returned `cached_tokens=0` on both arms with identical `input_tokens=2512`. The predeclared matrix maps that outcome to **incremental retention not observed**. See [`paired-prefix-follow-up.json`](evidence/paired-prefix-follow-up.json).

**Paired-prefix result (`2026-08-24`).**

| Arm | `cached_tokens` | Latency | `input_tokens` | Reading |
|---|---:|---:|---:|---|
| Linked Context Cache arm | `0` | `3235 ms` | `2512` | Miss after `26.012` idle hours |
| Unbound control arm | `0` | `1846 ms` | `2512` | Miss after the same idle window |

Both calls returned `HTTP 200`. Because the two arms used distinct leading markers, neither Verify call could warm the other arm's cache key. This removes the shared-prefix attribution ambiguity from the earlier observation.

**The hypothesis.** Model-default prompt caching is documented to clear within 5–10 minutes of inactivity, always within one hour for in-memory retention, and to top out at a **maximum of 24 hours** with extended retention. The Context Cache container declares `timeToLive = 7` days. If the container genuinely backs a longer reuse window, then after more than 24 idle hours a bound deployment should still hit while an unbound one cannot.

**Why it is hard to test honestly.** A cache test contaminates itself. Whichever arm is called first processes the prefix and can warm shared state for the second. An earlier phase called the unbound arm first, which removed one contamination but destroyed attribution: the unbound arm's own cold miss warmed the prefix, so a later hit on the bound arm proved nothing.

**The completed order-controlled design (`2026-08-23`).** Call the **bound** deployment first, as the very first request after a long idle window, and gate execution on machine-checked preconditions.

| Precondition | Verified value |
|---|---|
| No inference traffic on the account since the previous phase | Azure Monitor `AzureOpenAIRequests`, hourly buckets: exactly one non-zero bucket, and it is the previous phase |
| Idle duration exceeds the documented default-cache ceiling | `43.83` h idle versus a `24` h ceiling |
| Container lifetime still open | `124.17` h remaining of the 7-day TTL, `provisioningState=Succeeded` |
| Bound arm actually bound | `contextCacheContainerId` present |
| Control arm actually unbound | `contextCacheContainerId` is `null` |
| Arms otherwise identical | Both `gpt-5.4` / `2026-03-05-contextcache`, capacity `100`, byte-identical prefix |

The sealing script fails closed: if any precondition is unmet it refuses to run rather than produce a misleading pass.

**Limits of the cross-day findings.** Nothing is established about the service's internal storage mechanism, and nothing generalizes beyond this account, region, model, prefix, interval, and Preview build. The paired-prefix result strengthens the negative finding for this environment; it is not a product-wide guarantee or defect report. Full method, gates, integrity checks, and raw rows: [`docs/METHOD.md`](docs/METHOD.md#cross-day-attribution-test).

### Result 3: Prefix cache state crosses deployment boundaries in both directions

**The `2026-08-23` cross-day observation.**

| Order | Arm | `cached_tokens` | Latency | Reading |
|---:|---|---:|---:|---|
| 1st | **bound** to the container | **`0`** | `3182 ms` | Cold start. The 7-day container lifetime did not serve this request |
| 2nd, `+3.2` s | **unbound** control | **`2304`** | `1678 ms` | Hit, warmed by the bound arm's cold processing moments earlier |

Both calls returned `HTTP 200` with identical `input_tokens=2467` and the same prefix SHA-256; the measured gap between the two calls was `3.185` seconds (`+3.2` s rounded).

**What this establishes.** Two attributable findings:

1. **The declared 7-day container lifetime did not produce a cross-day cache hit in this environment.** The binding is a verified control-plane fact, but it did not translate into a data-plane cache read after `43.83` idle hours. This falsifies the reuse-window hypothesis for this environment; it is not a defect report, and a Private Preview may change.
2. **Prefix cache state crosses deployment boundaries within one account, in both directions.** The unbound deployment read `2304` cached tokens from a prefix that only the bound deployment had processed. Combined with an earlier phase where a brand-new unbound deployment hit `3.759` seconds after the bound deployment cold-started the same prefix and alternating phases showed symmetric hits, **separate deployments in one Azure OpenAI account must not be assumed to form a cache isolation boundary** — a security- and design-relevant fact that needs no baseline comparison to be valid.

### Result 4: No latency advantage over default prompt caching

No — and the data says so clearly enough that the claim should not be made.

Comparing **hit against hit** (cold and missed calls excluded, so this is a like-for-like comparison of cache reads):

| Arm | n | Mean | Std. dev. |
|---|---:|---:|---:|
| Bound to container | 11 | `1877.8 ms` | `365.3 ms` |
| Unbound control | 11 | `2047.9 ms` | `766.8 ms` |

The `170 ms` gap is **smaller than either arm's own standard deviation**, and its sign **flips** across phases (`−14.9`, `−672.2`, `+230.0` ms). A difference that changes direction and is swamped by its own noise is not an effect.

There is also an architectural reason not to expect one. Official documentation describes extended prompt-cache retention as offloading key/value tensors to **GPU-local storage**, whereas the Context Cache container is a resource under the **`Microsoft.Storage`** provider. A storage tier further from the accelerator would not be expected to return faster.

**What the data does support:** a hit beats a miss. Across all phases, misses averaged `3368.5 ms` and hits `1962.9 ms` — hits were `1405.6 ms` faster, a `41.7%` cut in latency. The speed benefit comes from **turning a miss into a hit**, not from one cache being intrinsically quicker. Any latency argument must therefore be anchored to a specific moment when one path would miss and the other would hit, and these tests did not find such a moment in the cross-day comparison.

### Result 5: ARM shows container metadata, metrics had a rollout gap, entries cannot be listed

There are three different inspection questions, with three different answers.

| Question | Answer |
|---|---|
| Can I look up the named Azure resource? | **Yes.** ARM can read the cache account and container by resource ID and return `provisioningState`, `modelName`, configured `timeToLive`, creation time, and binding state |
| Can I observe container-level cache activity? | **Microsoft documents yes.** The [Azure Monitor reference](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-storage-contextcaches-contextcachecontainers-metrics) published on `2026-08-21` defines six metrics for `Microsoft.Storage/contextCaches/contextCacheContainers` |
| Can I list the prompt prefixes or entries currently stored inside the container? | **No public operation was found.** Neither the ARM resource schema, Microsoft sample, Azure Monitor dimensions, nor OpenAI's official caching material exposes entry names, contents, entry count, write time, expiry time, or remaining TTL per prefix |

The [official Azure Monitor metric reference](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-storage-contextcaches-contextcachecontainers-metrics) documents:

| Metric | What it can establish |
|---|---|
| `CacheHitRate` | Token-weighted percentage served from cache over successful lookups |
| `ReadTpm` / `WriteTpm` | Aggregate tokens read from or written to the container per minute |
| `LookupLatency` / `ReadLatency` / `WriteLatency` | Aggregate operation latency |

The only documented dimensions are `providerName` and `modelName`. These metrics can answer **"did this container report reads, writes, or hits during this time window?"** They cannot answer **"is prefix X still stored right now?"** or reveal cached content.

When the namespace is available, query it with:

```powershell
$containerId = '<full contextCacheContainers resource ID>'

az monitor metrics list `
  --resource $containerId `
  --namespace 'Microsoft.Storage/contextCaches/contextCacheContainers' `
  --metrics CacheHitRate ReadTpm WriteTpm `
  --start-time '2026-08-23T00:00:00Z' `
  --interval PT1M `
  --aggregation Average
```

**Private Preview rollout finding (`2026-08-23`):** the documentation exists, but the validated `centralus` environment did not expose the namespace on `2026-08-23`. Azure CLI and a direct Azure Monitor `2023-10-01` REST call ([Metrics - List](https://learn.microsoft.com/rest/api/monitor/metrics/list?view=rest-monitor-2023-10-01)) both returned `BadRequest: ... is not a supported platform metric namespace`; Diagnostic Settings returned `ResourceTypeNotSupported`. This is a bounded rollout/registration gap, not evidence that the documented metrics do not exist product-wide.

The official [Azure Context Cache repository](https://github.com/Azure/AzureContextCache) currently configures the container and observes each response's `cached_tokens`; it does not contain a cache-entry browser or a script that lists internal prefixes. OpenAI's official [Prompt Caching 101](https://github.com/openai/openai-cookbook/blob/main/examples/Prompt_Caching101.ipynb) uses the same request-level observation model: `cached_tokens > 0` proves a cache hit, but does not expose a cache entry as a first-class object.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline checks (step 1) | your machine; measured on Windows with CPython 3.13, without Azure access | under 4 seconds for `python -m unittest discover -s tests` on `2026-12-09` (58 tests, 12 of them skipped on this runtime); under 1 second for each of the other four checks | no Azure charge |
| Pinned upstream source check (step 2) | your machine | not recorded | no Azure charge |
| Read-only preflight with `-WhatIf` (step 3) | your machine, reading from Azure Resource Manager | not recorded | no Azure charge: it creates no resources and sends no model requests |
| Deployment and official Quickstart, `2026-08-18` baseline (step 3) | Windows (`LOCAL_WINDOWS`, CPython `3.11.9 AMD64`) calling a `gpt-5.4` (`2026-03-05-contextcache`) deployment bound to a Context Cache container in `centralus` | deployment not recorded; the warm-up call took `5820 ms` and each of the 5 parallel calls `3215` to `3791 ms` | not recorded: this repository records no `gpt-5.4` token price and no Context Cache price; the 6 calls used 15,644 input tokens (11,520 of them cached) and 1,059 output tokens |
| ARM read-back of the container and binding (step 4) | your machine, reading from Azure Resource Manager | not recorded | no Azure charge |
| Cross-day attribution test, `2026-08-23` | one bound and one unbound `gpt-5.4` deployment in one Azure OpenAI account, capacity `100` each | `43.83` hours idle before the first call; 2 calls of `3182 ms` (bound) and `1678 ms` (unbound), `3.185` seconds apart | not recorded; `2467` input tokens per call, `2304` of them cached on the second call; output tokens not recorded |
| Alternating-order latency phases (Result 4) | one bound and one unbound `gpt-5.4` deployment in one account | not recorded; Result 4 gives the mean latency per call over 11 hits per arm | not recorded; token counts not recorded |
| Paired-prefix Warm and Verify, `2026-08-23/24` (step 5) | one linked and one control `gpt-5.4` deployment, capacity `100` each | Warm (2 calls per arm) not recorded; Verify after `26.012` idle hours: `3235 ms` (linked) and `1846 ms` (control) | not recorded; `2513` input tokens per Warm call, `2304` of them cached on each arm's second call, and `2512` per Verify call; output tokens not recorded |

Where these come from: the baseline's call latencies and token counts are in [`evidence/verified-run-summary.json`](evidence/verified-run-summary.json); the cross-day test's idle window, latencies, call gap and token counts are in [`evidence/validation-history.json`](evidence/validation-history.json), which records no times for the three `2026-08-19` runs; the paired-prefix Warm and Verify records are in [`evidence/paired-prefix-follow-up.json`](evidence/paired-prefix-follow-up.json); the alternating-phase statistics are in [`docs/METHOD.md`](docs/METHOD.md#cross-day-attribution-test). The offline times were measured on `2026-12-09`: three runs of the unit tests took 2.96 to 3.01 seconds each, and the other four checks of step 1 took 0.2 to 0.4 seconds each when the CI workflow's offline steps ran locally. No row records an Azure VM size, so no VM list price applies. This repository records no Azure OpenAI token price and no price for the Context Cache account and container, so no cost is computed; apply the current prices to the token counts above. Not included: cloning the repository, the deployment time, the time the Azure resources existed between runs and before deletion (the runner does not delete them), storage and network.

## Customer Architecture, Value, and Boundaries

### Decision Summary

| Customer question | Current answer |
|---|---|
| What is the defensible reason to adopt this? | Governance: a named, auditable, RBAC-scoped cache resource in your subscription and region, with a lifetime you declare. Verified here by ARM reads |
| Does it cache better than the free default prompt caching? | **Not observed in this environment.** The `2026-08-23` linked-first observation cold-missed after `43.83` idle hours, and the `2026-08-23/24` cache-key-isolated paired-prefix comparison returned `cached_tokens=0` on both arms after `26.012` idle hours. See [Result 2](#result-2-cross-day-incremental-retention-not-observed-beyond-24-hours) |
| Is it faster than default prompt caching? | **No supportable claim.** Hit-vs-hit latency differed by `170 ms`, smaller than either arm's own standard deviation, and the sign flipped between phases |
| Is separate-deployment isolation safe to assume? | **No.** Prefix cache state was observed being reused bidirectionally between two deployments in the same Azure OpenAI account |
| What should the customer do next? | Adopt for governance if governance is the requirement. If cross-day reuse is the requirement, do not assume it from the declared TTL; reproduce the paired-prefix test with the customer's workload before committing |

### Workload Fit

| Decision | Workload pattern | Evaluation guidance |
|---|---|---|
| **GO** | Long system/developer instructions, stable tool catalogs, few-shot examples, or shared policies | Place reusable content first and changing task data last |
| **GO** | Customer support, code/compliance review, document-heavy assistants, and controlled agent workflows | Proceed when rules, tools, or reference material repeat across requests |
| **CONDITIONAL** | Append-only conversations with a stable early history | Validate that the early prefix remains byte-identical |
| **LOW PRIORITY** | Short prompts or requests whose first section changes frequently | Reusable prefix overlap is limited |
| **LOW PRIORITY** | One-off requests or highly personalized content at the beginning of every prompt | Cache reuse is unlikely |
| **CONDITIONAL** | A business case requiring an exact savings or throughput commitment | Build a separate customer-data benchmark and current pricing model |

### Customer Problem and Business Value

A long, stable prompt prefix can reduce repeated tokenization and prefill through caching, but that processing reuse is **not unique to Context Cache**. Model-default prompt caching can also return `cached_tokens` and affect latency, input-token cost, and capacity.

The customer decision is therefore not merely whether a cache can hit. It is whether the cache must become an explicit resource that the customer can own, bind, inspect, and govern in their subscription.

| Context Cache-specific capability | What it adds over default prompt caching | How the customer should validate it |
|---|---|---|
| Named Azure resource | A cache account and container exist in the customer's subscription and region | Read back the `Microsoft.Storage/contextCaches` resource and RBAC boundary |
| Explicit deployment binding | The deployment points to a selected container through `contextCacheContainerId` | Compare the deployment property with the container resource ID |
| Customer-declared lifetime | The container exposes configurable `timeToLive` | Read back the TTL and test across customer request intervals |
| Auditable lifecycle operations | The resource can be inspected, re-targeted, rotated, or unlinked | Verify ARM resource and binding-state changes |

Latency, hit rate, and cost become Context Cache value only after a controlled comparison against model-default prompt caching.

### What the Benefit Actually Is

#### What Prompt Caching Saves

The application still sends the full prefix on every call. Prompt caching can avoid repeated *processing* of that prefix: the pinned official source states that the provider stores the tokenized, pre-attended representation of a stable prefix and reuses it on later requests that begin with the same content.

That is a generic prompt-caching mechanism, not an incremental Context Cache benefit established by this repository. The official guidance is that the longer and more stable the prefix, the larger the saving. A workload whose reusable prefix is short, or whose leading bytes change per request, has little to gain regardless of how the cache is configured.

#### Why Not Simply Rely on the Default Prompt Cache?

The [general Azure OpenAI prompt-caching guidance](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/prompt-caching) confirms that supported models cache by default, so the first honest customer question is what a named Context Cache resource adds. The pinned official source answers it in one sentence:

> Unlike implicit (best-effort) caching that some endpoints do opportunistically, explicit caching is contractual: you create a named cache container, you tell the deployment to use it, and your application controls the lifetime.

| Dimension | Default prompt caching (implicit) | Azure Context Cache (explicit) |
|---|---|---|
| Nature | Best-effort and opportunistic | Contractual: a named resource the customer deploys and binds |
| Eligibility floor | A minimum of 1,024 tokens, and the leading 1,024 tokens must be identical | The same prefix-matching contract, expressed through the linked container |
| Lifetime control | A service-managed retention policy selected per request | A container `timeToLive` the customer sets on a resource they own |
| Residency and isolation | Service-managed; prompt caches are not shared between Azure subscriptions | Cache account and container live in the customer's subscription, region, and RBAC boundary |
| Governance surface | Not an inspectable resource | An ARM resource that can be audited, re-targeted, rotated, or unlinked |
| Client change required | None | None; only `properties.contextCacheContainerId` on the deployment |

Read that table as an **ownership-and-control argument, not a hit-rate argument**. Every row describes who declares and who can inspect the cache, not how well it caches. For prefixes that repeat continuously, the default cache already serves the request. The differentiated value of Context Cache appears when residency, lifetime declaration, and lifecycle must be an owned, inspectable, governable property of the customer's own subscription instead of an opportunistic service behavior.

One row deserves an explicit caution. **A declared lifetime is a configuration property, not a measured guarantee of reuse.** Published default-cache retention behavior is the reference point: in-memory retention is typically cleared within 5 to 10 minutes of inactivity and always released within one hour of last use, while extended retention raises the ceiling to a maximum of 24 hours on the model families that support it. The container's `timeToLive` of 7 days is a longer *declared* window — but the `2026-08-23` bound-first observation under [Result 2](#result-2-cross-day-incremental-retention-not-observed-beyond-24-hours) called the bound deployment first after `43.83` idle hours and got `cached_tokens=0`, and the stronger `2026-08-23/24` paired-prefix comparison got `cached_tokens=0` on both arms after `26.012` idle hours. So do not read "7 days" as "reuse for 7 days". Read it as "the lifetime you declared on a resource you own", and verify reuse separately in your own environment if reuse across days is what you are buying.

#### How Long Can the Container Lifetime Be?

Three separate facts are easy to collapse into one, so this repository keeps them apart:

| Statement | Status | Basis |
|---|---|---|
| The pinned Quickstart ships a container lifetime of `7` days | **Verified** | `timeToLive` is declared in the template `variables` block, and the deployed container returned the same value |
| The value is meant to be customized | **Verified** | The official customization guidance directs customers to that same variables block to change TTL, and the template declares no allowed-value list and no maximum |
| Some specific number of days is the maximum the resource provider accepts | **Unverified** | The pinned repository, the ARM template, and the Bicep module publish no upper bound, and this validation did not probe one |

So `7` days is a **default, not a ceiling**. Any customer discussion that needs a longer retention window should confirm the accepted range with the product team or establish it with an explicit deployment test, and should not quote `7` days as a product limit.

#### How to Calculate Incremental Context Cache Value in Your Own Environment

This repository records two completed negative cross-day observations, the second using cache-key-isolated paired prefixes: see [Result 2](#result-2-cross-day-incremental-retention-not-observed-beyond-24-hours). The procedure below is not a template for confirming a benefit — it is the method to test the hypothesis with your own prefix, model, region, and interval. If your measurement disagrees with these `2026-08-23/24` observations, your measurement governs your decision.

Do not count the `cached_tokens` observed in any single run directly as Context Cache value. Under matched model, version, prompt, call order, and interval conditions, measure a model-default prompt-caching arm and a Context Cache arm, then compare their actual costs:

```text
default_monthly_cost = default_uncached_tokens * input_rate + default_cached_tokens * cache_read_rate
context_monthly_cost = context_uncached_tokens * input_rate + context_cached_tokens * cache_read_rate
incremental_savings  = default_monthly_cost - context_monthly_cost
```

Only a positive result establishes incremental cost value. Apply current pricing for the target model, region, and deployment type. Standard and Provisioned deployment types discount cache reads differently, so the conversion is not a single constant.

| Variable | Why it decides the benefit | How to measure it before committing |
|---|---|---|
| Stable prefix length | Below the eligibility floor there is nothing to reuse, and the official guidance ties a larger saving to a longer stable prefix | Tokenize the real system prompt, tool catalog, guardrails, and fixed reference content |
| Prefix byte stability | A single character change in the leading tokens produces a miss | Diff the assembled prefix across a real production traffic sample, including serialization and ordering |
| Request interval versus cache lifetime | Decides whether the prefix is still resident when the next matching request arrives | Histogram inter-arrival time **per prefix family**, not the global request rate |
| Matched comparison conditions | Decide whether the difference can be attributed to Context Cache | Hold model, version, base prompt, suffix, token count, concurrency, and intervals constant; vary only binding and the equal-length cohort marker |
| Cache-key isolation | A shared prefix lets the first arm warm the second and silently destroys attribution | Give each arm a distinct marker before the original prompt content. Only fall back to bound-first ordering when the cache key cannot be isolated |
| Verified idle window before the test | Without it, a hit may come from the default cache rather than the container | Confirm zero account traffic with Azure Monitor `AzureOpenAIRequests`, and require idle time above the documented 24 h ceiling |

Combining those variables gives the practical decision grid:

| Your traffic pattern | What default prompt caching already gives you, for free | Should you add Context Cache for caching reasons? |
|---|---|---|
| Matching prefix arriving continuously, seconds to a few minutes apart | Already served by in-memory retention | **No.** You would pay for a resource that adds no measured caching benefit. Adopt only if you need governance |
| Matching prefix with gaps up to one hour | In-memory retention is released after 5–10 minutes of inactivity; set `prompt_cache_retention="24h"` to extend | **No.** One request parameter covers this, at no extra cost and with no extra resource |
| Matching prefix with gaps between one and 24 hours | Extended retention covers this window on supported model families | **No.** Still a single request parameter |
| Matching prefix reused daily, weekly, or in scheduled bursts (beyond 24 hours) | Documented to be beyond the extended-retention ceiling | **Measure it yourself first.** Neither the `2026-08-23` linked-first observation nor the completed `2026-08-24` isolated-prefix comparison saw the container fill this gap in this environment |
| You must name the cache resource, pin its region, scope its RBAC, declare its lifetime, or delete it on demand | Not available: the default cache is not an inspectable resource | **Yes.** This is the verified differentiator and it does not depend on any hit-rate claim |

Read this grid as a **selection guide, not a benefit ladder**. Three of the five rows say "no" for caching reasons. That is the honest reading of the measurements, and it is what makes the fifth row credible. A prefix that never reaches the eligibility floor is a prompt-layout problem first, and is covered under [Workload Fit](#workload-fit).

### Customer Architecture

The architecture diagram in [Purpose](#purpose) shows the four-step request flow:

1. The customer application places reusable instructions, tools, examples, and shared references in a stable prefix.
2. Per-request user tasks and case data are appended as the dynamic suffix.
3. The application continues to call the Azure OpenAI Responses API; the linked deployment consults the Context Cache container for a matching prefix.
4. The application monitors `cached_tokens`, latency, and request outcomes; it attributes incremental value to Context Cache only after a matched comparison with the default-cache baseline.

The Context Cache container is an Azure resource in the customer subscription. The pinned Private Preview Quickstart configures the cache account, model-specific container, TTL, and `contextCacheContainerId` binding.

### Where the Data Starts and Where the Cache Lives

#### Resource Topology in the Validated Path

The `Microsoft.Storage` namespace here does **not** mean a normal Azure Storage account or Blob container. The pinned Private Preview creates a dedicated `Microsoft.Storage/contextCaches` resource and a model-specific child container. The application never uploads the prompt to Blob Storage and never calls the cache resource directly.

| Object | Location in the validated path | Exact contract | What it contains or does |
|---|---|---|---|
| Stable source before the request | Private materialized copy of the official Quickstart | `demo/system_prompt.md` | Approximately 2.4K tokens of code-review instructions ([upstream README](https://github.com/Azure/AzureContextCache/blob/7d1029a5e8b59b1805e70992c85ffe6798d2f47a/README.md#repository-layout)); kept byte-identical across calls |
| Changing source before the request | Same private Quickstart copy | `demo/diffs/*.diff` | A different PR diff appended after the stable system prompt on each call |
| Azure OpenAI account | Approved private subscription, new validation resource group, `centralus` | `Microsoft.CognitiveServices/accounts/<name-prefix>-aoai` | Hosts the Azure OpenAI endpoint |
| Azure OpenAI deployment | Child of the Azure OpenAI account | `deployments/context-cache-deployment`, model `gpt-5.4` version `2026-03-05-contextcache` | Receives the Responses API request and has `properties.contextCacheContainerId` set |
| Context Cache account | Same subscription, resource group, and region | `Microsoft.Storage/contextCaches/<name-prefix>-cache`, `accountKind = Regional` | Customer-controlled cache namespace under Azure RBAC |
| Context Cache container | Child of the Context Cache account | `contextCacheContainers/default-container`, provider `OpenAI`, model `gpt-5.4`, `timeToLive = 7` days | Service-managed storage unit for the reusable processed prefix |

The inspectable ARM resource ID is:

```text
/subscriptions/<subscription-id>/resourceGroups/<resource-group>/providers/Microsoft.Storage/contextCaches/<name-prefix>-cache/contextCacheContainers/default-container
```

With the README example `-NamePrefix ccvalidate`, the cache is `ccvalidate-cache/default-container`, while the linked Azure OpenAI deployment is `ccvalidate-aoai/context-cache-deployment`. The actual validation subscription, resource group, and prefix are intentionally redacted from the public repository; the `2026-08-18` baseline was verified in a new private resource group in `centralus`.

The official source describes the cached value as the tokenized, pre-attended representation of the stable prefix. It is not exposed as a customer-addressable file, Blob URL, or Blob object. The resource ID above is the public control-plane boundary; the service's physical storage layout is not exposed by this validation.

#### End-to-End Data Flow

| Step | Where | What happens | What is observable |
|---:|---|---|---|
| 1 | Local Quickstart copy | Python reads `system_prompt.md` and one `.diff` file | The client does not pre-upload the prompt to the Context Cache resource |
| 2 | Customer application → Azure OpenAI | The stable system prompt is placed first and the changing diff is placed last in one Responses API request | A normal `POST /openai/v1/responses` call |
| 3 | Cache-linked Azure OpenAI deployment | `contextCacheContainerId` makes the deployment consult `default-container` transparently | The application still calls only Azure OpenAI; there is no separate cache SDK call |
| 4 | First-request observation | Azure OpenAI processes the request containing the stable prefix and dynamic suffix | Call 1 reported `cached_tokens = 0`; client telemetry cannot prove which server-side cache layer was populated |
| 5 | Later-request observation | The byte-identical prefix is sent again with different PR diffs | Calls 2–6 each reported `cached_tokens = 2304`; because default prompt caching was also enabled, these hits cannot be attributed to the named container |
| 6 | Azure OpenAI → application | The model response and usage telemetry are returned normally | `usage.input_tokens_details.cached_tokens`, output tokens, latency, and status |

The pinned sample uses two different retention controls: the Context Cache container has `timeToLive = 7` days, while each `gpt-5.4` request sets `prompt_cache_retention = "24h"`. Both are present in the official sample, but they are not the same setting. This repository verifies their configured values; it does not infer the service's internal tiering from them.

#### How the Application Calls It

The following is the essential call path used by the pinned official demo. The cache account and container do not appear in the request because the Azure OpenAI deployment is already linked to them.

```python
from pathlib import Path

import httpx
from azure.identity import DefaultAzureCredential

endpoint = "https://YOUR-AOAI-ACCOUNT.openai.azure.com"
deployment = "context-cache-deployment"
stable_prefix = Path("demo/system_prompt.md").read_text(encoding="utf-8")
diff_name = "01-sql-injection.diff"
dynamic_suffix = Path(f"demo/diffs/{diff_name}").read_text(encoding="utf-8")

token = DefaultAzureCredential(
  exclude_interactive_browser_credential=False
).get_token("https://cognitiveservices.azure.com/.default").token

payload = {
  "model": deployment,
  "input": [
    {
      "type": "message",
      "role": "system",
      "content": [{"type": "input_text", "text": stable_prefix}],
    },
    {
      "type": "message",
      "role": "user",
      "content": [{
        "type": "input_text",
        "text": f"Review this PR diff:\n\nFile: {diff_name}\n\n{dynamic_suffix}",
      }],
    },
  ],
  "max_output_tokens": 200,
  "prompt_cache_retention": "24h",
}

response = httpx.post(
  f"{endpoint}/openai/v1/responses?api-version=preview",
  headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
  json=payload,
  timeout=240,
)
response.raise_for_status()
result = response.json()
print(result.get("output_text") or result.get("output"))
print(result["usage"]["input_tokens_details"]["cached_tokens"])
```

For production applications, the same rule applies: put long reusable instructions, tools, policies, examples, or reference material first; append the current user turn or case data last; and monitor `cached_tokens` in every response.

### Does This Require RAG?

**No.** Azure Context Cache and RAG solve different problems:

| Capability | Primary question | What is stored | How the application uses it |
|---|---|---|---|
| RAG with Azure AI Search | "Which customer knowledge is relevant to this question?" | Source documents, chunks, metadata, and embeddings in a search index or knowledge source | The application or agent explicitly retrieves top results for each query and adds them to the prompt |
| Azure Context Cache | "Which already-supplied prompt prefix should not be processed from scratch again?" | The service-managed tokenized, pre-attended representation of a matching stable prefix in the named Context Cache container | The application sends a normal model request; the linked deployment transparently matches and reuses the prefix |

Context Cache does not replace document ingestion, chunking, embeddings, vector/hybrid search, relevance ranking, citations, freshness, or document-level authorization. It is not a vector database and it does not retrieve semantically similar content.

#### How It Complements a Customer RAG Application

```mermaid
flowchart LR
  Docs[Enterprise documents] --> Ingest[Chunk + enrich + embed]
  Ingest --> Index[Azure AI Search index<br/>chunks + metadata + vectors]
  Query[Current user query] --> Retrieve[Vector / keyword / hybrid retrieval]
  Index --> Retrieve
  Retrieve --> Dynamic[Dynamic suffix<br/>top-N chunks + current query]
  Stable[Stable prefix<br/>system instructions + tool schemas<br/>guardrails + output contract] --> Prompt[Prompt assembly]
  Dynamic --> Prompt
  Prompt --> AOAI[Cache-linked Azure OpenAI deployment]
  AOAI <--> Cache[Context Cache container<br/>processed stable prefix]
  AOAI --> Answer[Grounded answer + citations<br/>cached_tokens telemetry]
```

The high-value RAG pattern is:

1. Store and govern enterprise content in its authoritative source and RAG index.
2. Retrieve the relevant chunks for the current query; these chunks are normally dynamic.
3. Place stable application instructions, tool schemas, safety policy, output format, and any truly fixed reference content at the **front** of the model request.
4. Append retrieved top-N chunks and the user query at the **end**.
5. Send the assembled request to the cache-linked Azure OpenAI deployment and monitor `cached_tokens`.

| RAG prompt component | Cache expectation | Reason |
|---|---|---|
| System/developer instructions, tool definitions, guardrails, response schema | **Strong candidate** | Long and identical across many requests |
| A fixed product manual or policy included in every request | **Candidate when byte-identical and within the TTL** | The same large reference prefix repeats |
| Query-specific top-N chunks from vector/hybrid search | **Usually dynamic** | Different questions produce different chunks or ordering |
| User question, conversation tail, current case data | **Dynamic suffix** | Changes on every request |

This means RAG can make the business case stronger when the application has a large stable orchestration prefix around every retrieval call. It does **not** mean all RAG results are automatically reusable. A changed chunk, ordering change, security trimming result, or personalization near the front can invalidate the prefix match.

> **Validation status:** the published live E2E validates the official non-RAG Code Reviewer workload. The RAG composition above is this repository's derived pattern, grounded in Microsoft RAG guidance and the official Context Cache prefix contract; it is not an official combined-product reference architecture and has not been benchmarked with a customer search index here.

### Evidence Boundary, Security, and Product Limits

#### What This Validation Does Not Attribute

The `2026-08-18` baseline proves that a deployment bound to `properties.contextCacheContainerId` completes Responses API calls end to end and that the data plane reports nonzero `cached_tokens` on repeated prefixes. It does **not** attribute those cached tokens to Context Cache: the same requests also enabled the model's default prompt caching, so the two mechanisms cannot be separated from that single run alone.

The `2026-08-23` cross-day observation returned a negative result: after a sealed `43.83`-hour idle window the bound deployment cold-missed. The stronger `2026-08-23/24` paired-prefix comparison then completed its isolated Verify stage: after `26.012` idle hours, both the linked and control arms returned `cached_tokens=0`. This repository therefore did not observe incremental retention and does not claim an incremental hit rate, cost saving, or latency advantage over default prompt caching.

The defensible differentiators remain explicit lifetime declaration, residency, ownership, and governance, all verified through ARM reads. Separate deployments in one Azure OpenAI account must not be assumed to form a cache isolation boundary; reuse was observed crossing that boundary in both directions. See [Attribution Boundary and Comparison Design](docs/METHOD.md#attribution-boundary-and-comparison-design).

The method has three independent proof layers:

| Layer | Authority | Proof |
|---|---|---|
| Source identity | Official Azure Git repository | Pinned commit and verified executable inputs |
| Azure control plane | Azure Resource Manager | Provider/feature preflight plus deployment, AOAI model, cache-container ID, provider, and TTL binding |
| Azure data plane | Official Responses API demo | Six parsed call rows, cached token counts, and fail-closed thresholds |

See [Method and lineage](docs/METHOD.md), [Testing](docs/TESTING.md), [public evidence boundary](evidence/README.md), [sanitized run summary](evidence/verified-run-summary.json), [paired-prefix follow-up](evidence/paired-prefix-follow-up.json), and [validation history](evidence/validation-history.json). Public evidence omits cloud identifiers and private raw logs.

#### Security and Operations

- Never put credentials, Azure CLI caches, endpoints, resource IDs, or raw live logs in this repository. The scanner also rejects symlinks, reparse points, unsupported public file formats, and common token/SAS/connection-string forms.
- Keep each project in a dedicated `AZURE_CONFIG_DIR`; the runner refuses the shared implicit default and any workspace inside the public source tree.
- The runner uses Azure CLI user authentication only for local validation. Long-running services should use an appropriate managed identity or service principal.
- The runner requires a new resource group and intentionally does not clean up. Review the upstream `scripts/cleanup.ps1`, the generated `run-contract.json`, private `manifest.json`, and the target resource group before any deletion.
- Deletion is a separate, explicit operation. Do not run cleanup against an existing Azure OpenAI account unless its ownership is understood.

See [SECURITY.md](SECURITY.md) for reporting and operational guidance.

#### Product and Evidence Limits

- This is a Private Preview validation harness, not an availability or production-readiness guarantee.
- The upstream API version, model version, regions, quota requirements, and onboarding flow can change.
- A single run cannot establish latency distributions, concurrency guarantees, or savings.
- Cache hits may vary between runs. The default gate requires at least three of five warm calls to hit, and the threshold cannot be zero; adjust only with an explicit acceptance contract.
- The harness currently targets the upstream Windows PowerShell Quickstart.
- The live dependency lock is intentionally limited to the verified Windows AMD64 CPython 3.11 runtime.
- Upstream does not publish a license file at the pinned commit. No upstream source is checked into this subtree; the runner creates a temporary private execution copy from verified Git blobs.

#### References

- [Azure/AzureContextCache](https://github.com/Azure/AzureContextCache)
- [Pinned upstream commit](https://github.com/Azure/AzureContextCache/commit/7d1029a5e8b59b1805e70992c85ffe6798d2f47a)
- [Azure OpenAI prompt caching](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/prompt-caching)
- [Context Cache container metrics in Azure Monitor](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-storage-contextcaches-contextcachecontainers-metrics)
- [OpenAI Prompt Caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [OpenAI Prompt Caching 101](https://github.com/openai/openai-cookbook/blob/main/examples/Prompt_Caching101.ipynb)
- [Microsoft RAG architecture guide](https://learn.microsoft.com/azure/architecture/ai-ml/guide/rag/rag-solution-design-and-evaluation-guide)
- [Azure AI Search for RAG](https://learn.microsoft.com/azure/search/retrieval-augmented-generation-overview)
- [Azure CLI configuration isolation](https://learn.microsoft.com/cli/azure/azure-cli-configuration)
- [ATTRIBUTION.md](ATTRIBUTION.md)

## Steps

These steps run the offline checks locally and, when you have Private Preview access, reproduce the official E2E and the isolated paired-prefix comparison in your own subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run all offline gates | `git sparse-checkout`, `python -m unittest discover -s tests -v`, `validate_repo.py` | seconds |
| 2 | your machine | verify a local `Azure/AzureContextCache` checkout against the 25-file Git blob lock | `python scripts\verify_upstream.py --upstream-dir ... --lock .\UPSTREAM_LOCK.json` | seconds |
| 3 | your machine + Azure (`centralus` or `swedencentral`) | run read-only preflight (`-WhatIf`), then deploy and run the pinned official Quickstart | `pwsh -NoProfile -File .\scripts\run_official_e2e.ps1 ...` | not recorded (30 min default timeout) |
| 4 | your machine + Azure | read back the ARM container and deployment binding | `az resource list` / `az resource show` | seconds |
| 5 | your machine + Azure (optional) | run the cache-key-isolated Warm and post-24-hour Verify comparison | `python .\scripts\paired_prefix_probe.py ... --phase WARM` then `--phase VERIFY` | at least 26 hours idle between phases |

The offline checks of step 1 were timed on 2026-12-09 ([Time and cost](#time-and-cost)); the times of steps 2 and 4 are estimates for a first run, not measurements.

Prerequisites:

- **Tools (offline checks).** Python 3.11 or 3.13; no external packages are needed for the offline checks. On Windows with 64-bit CPython 3.11 AMD64 and PowerShell 7 (`pwsh`), the 12 PowerShell behavior tests in `tests/test_runner_behavior.py` also execute; on other runtimes they are skipped.
- **Tools (live E2E).** PowerShell 7 (`pwsh`) on Windows, Git, Azure CLI, and 64-bit CPython 3.11 on AMD64 Windows (required by `scripts/run_official_e2e.ps1` and `requirements-live-win-py311.lock`).
- **Subscription and preview access.** An Azure subscription approved for the Azure Context Cache Private Preview with `OpenAI.ContextCacheAllowed` already in `Registered` state, plus `Microsoft.Resources`, `Microsoft.Storage`, and `Microsoft.CognitiveServices` registered.
- **Isolated authentication and permissions.** An isolated `AZURE_CONFIG_DIR` outside this repository authenticated with the tenant-approved user flow, permission to deploy resources and assign `Cognitive Services OpenAI User`, and available `gpt-5.4` (`2026-03-05-contextcache`) quota in `centralus` or `swedencentral`.
- **Billing and cleanup.** A live run creates billable Azure resources in a new resource group and intentionally does not clean up automatically. Inspect the generated evidence before deciding whether to delete resources.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Azure-Context-Cache-E2E-Validation
cd Agents/Azure-Context-Cache-E2E-Validation

python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts\demo_code_validator.py
python scripts\audit_public_content.py --extra ..\..\Agents\README.md --extra ..\..\.gitattributes
python scripts\validate_repo.py
```

These checks require no Azure access. Expected output (on runtimes other than Windows CPython 3.11 AMD64, 12 PowerShell behavior tests are skipped):

```text
Ran 58 tests in <n>s

OK
DEMO_CODE_GATE=PASS
PUBLIC_BOUNDARY=PASS
REPO_GATE=PASS
```

Details of each test class and what offline checks do and do not prove are in [`docs/TESTING.md`](docs/TESTING.md).

### 2. Verify the pinned upstream source

Against a local checkout of `Azure/AzureContextCache` at commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a`:

```powershell
python scripts\verify_upstream.py `
  --upstream-dir "PATH-TO-AzureContextCache" `
  --lock .\UPSTREAM_LOCK.json `
  --output "EMPTY-PRIVATE-OUTPUT-DIRECTORY"
```

Expected output:

```text
UPSTREAM_LOCK_PASS commit=7d1029a5e8b59b1805e70992c85ffe6798d2f47a files=25 output=<EMPTY-PRIVATE-OUTPUT-DIRECTORY>
```

### 3. Run the read-only preflight and official E2E

```powershell
$env:AZURE_CONFIG_DIR = "$HOME\.azure-context-cache-validation"
$subscriptionId = "YOUR-SUBSCRIPTION-ID"

az account set --subscription $subscriptionId
az account show --query '{name:name,id:id,tenantId:tenantId,user:user.name}' -o json

pwsh -NoProfile -File .\scripts\run_official_e2e.ps1 `
  -SubscriptionId $subscriptionId `
  -ResourceGroup "rg-context-cache-validation" `
  -Location "centralus" `
  -NamePrefix "ccvalidate" `
  -Runs 6 `
  -WhatIf
```

Run with `-WhatIf` first. It performs time-bounded, read-only Azure preflight without cloning source, deploying resources, or sending model requests. Remove `-WhatIf` only when you are ready to deploy into a new resource group. The runner creates a private evidence directory outside the source tree and leaves cleanup to a separate explicit step. For restricted networks, `-ExistingUpstreamDirectory` may point to a local checkout at the pinned commit.

The six-stage test procedure executed by the harness:

1. **Verify the official source.** `scripts/verify_upstream.py` resolves the pinned Git object, verifies the SHA-256 of all 25 executable inputs, and materializes only those verified bytes outside the public source tree.
2. **Run the read-only Azure preflight.** `scripts/run_official_e2e.ps1 -WhatIf` checks the active subscription, a live ARM read, required resource providers, the gated feature, runtime architecture, and target-region prerequisites without deploying resources or sending model requests.
3. **Deploy the official Quickstart.** The live runner installs the exact hashed Windows AMD64 CPython 3.11 dependencies and invokes the byte-identical official `scripts/quickstart.ps1` with `-SkipPython` in a private run directory.
4. **Exercise the data plane.** The official demo sends one warm-up request and five parallel Responses API requests with a shared stable prefix.
5. **Validate independently.** `scripts/parse_demo_output.py` parses all six call rows (`VALIDATION_PASS runs=6 warm_hits=5/5` on a full warm run) and rejects missing rows, transport errors, zero thresholds, zero latency, or insufficient warm hits. `scripts/validate_arm_summary.py` separately prints `ARM_BINDING_PASS` after verifying deployment success, model identity, cache-container ID, provider, TTL, and deployment binding.
6. **Run offline regression gates.** The unit suite, authenticity validator, public-content audit, repository gate, dependency check, PowerShell parse check, CI matrix, and CodeQL run against the published commit.

#### Test Scripts

| Script or suite | Role in the test | Fail-closed behavior |
|---|---|---|
| [`scripts/run_official_e2e.ps1`](scripts/run_official_e2e.ps1) | Azure preflight, verified-source materialization, official Quickstart execution, transcript capture, and evidence orchestration | Stops on profile reuse, wrong runtime, pre-existing resource group, Azure timeout/error, nonzero official exit, or failed evidence validation |
| [`scripts/paired_prefix_probe.py`](scripts/paired_prefix_probe.py) | Runs the cache-key-isolated Warm and Verify requests against caller-supplied linked and control deployments | Rejects duplicate phases, invalid Warm transitions, unequal token counts, changed prefix hashes, and Verify before the minimum interval |
| [`scripts/verify_upstream.py`](scripts/verify_upstream.py) | Verifies the pinned repository, commit, and 25 Git-blob SHA-256 values | Refuses a missing/mismatched blob or nonempty output directory |
| [`scripts/parse_demo_output.py`](scripts/parse_demo_output.py) | Parses call-level latency and token fields and computes the cache verdict | Rejects transport errors, malformed/missing calls, zero thresholds/latency, and insufficient warm hits |
| [`scripts/validate_arm_summary.py`](scripts/validate_arm_summary.py) | Cross-checks ARM deployment state and the AOAI-to-cache binding | Rejects failed deployment, missing fields, wrong model/provider/TTL, or inconsistent resource IDs |
| [`scripts/demo_code_validator.py`](scripts/demo_code_validator.py) | Checks that the harness uses the real official path rather than hardcoded or mock outcomes | Rejects simulated product behavior and source/runtime contract drift |
| [`scripts/audit_public_content.py`](scripts/audit_public_content.py) | Scans the public subtree for secrets, concrete cloud identifiers, unsafe links, reparse points, and unsupported formats | Any public-boundary finding fails the release gate |
| [`scripts/validate_repo.py`](scripts/validate_repo.py) and [`tests/`](tests/) | Recomputes evidence arithmetic/hashes and tests parser, ARM, source-lock, orchestration, and public-boundary branches | Any invariant or regression failure returns a nonzero exit code |

### 4. Find the resources and run the paired-prefix comparison (optional)

Use the same resource group and `-NamePrefix` supplied to the runner to read back the logical cache resource and verify deployment binding without exposing secrets:

```powershell
$subscriptionId = "YOUR-SUBSCRIPTION-ID"
$resourceGroup = "YOUR-RESOURCE-GROUP"
$namePrefix = "YOUR-NAME-PREFIX"

az resource list --subscription $subscriptionId --resource-group $resourceGroup `
  --query "[?contains(type, 'contextCaches') || type=='Microsoft.CognitiveServices/accounts/deployments'].{name:name,type:type,location:location}" `
  -o table

$containerId = az resource show --subscription $subscriptionId `
  --resource-group $resourceGroup `
  --resource-type "Microsoft.Storage/contextCaches/contextCacheContainers" `
  --name "${namePrefix}-cache/default-container" `
  --api-version "2026-01-01-preview" --query id -o tsv

az resource show --subscription $subscriptionId `
  --resource-group $resourceGroup `
  --resource-type "Microsoft.CognitiveServices/accounts/deployments" `
  --name "${namePrefix}-aoai/context-cache-deployment" `
  --api-version "2026-03-15-preview" `
  --query "{deployment:name,model:properties.model,contextCacheContainerId:properties.contextCacheContainerId}" `
  -o json

Write-Output "Expected container: $containerId"
```

The returned `properties.contextCacheContainerId` must equal `$containerId`. In Azure Portal, the same resources appear in the validation resource group under the Azure OpenAI account and `Microsoft.Storage/contextCaches`; there is no ordinary Blob container to browse.

To test cross-day retention with isolated cache keys against a linked deployment and an unbound control deployment in the same account, run `scripts/paired_prefix_probe.py` (full contract and verdict matrix in [`docs/METHOD.md`](docs/METHOD.md#paired-prefix-follow-up-completed)):

```powershell
$env:AZURE_CONFIG_DIR = "$HOME\.azure-context-cache-validation"

$common = @(
    '--endpoint', 'https://YOUR-AOAI-ACCOUNT.openai.azure.com',
    '--subscription-id', 'YOUR-SUBSCRIPTION-ID',
    '--resource-group', 'YOUR-RESOURCE-GROUP',
    '--account-name', 'YOUR-AOAI-ACCOUNT',
    '--linked-deployment', 'YOUR-LINKED-DEPLOYMENT',
    '--control-deployment', 'YOUR-CONTROL-DEPLOYMENT',
    '--expected-container-id', '/subscriptions/YOUR-SUBSCRIPTION-ID/resourceGroups/YOUR-RESOURCE-GROUP/providers/Microsoft.Storage/contextCaches/YOUR-CACHE/contextCacheContainers/YOUR-CONTAINER',
    '--prefix-file', 'PATH-TO-STABLE-PREFIX',
    '--run-id', 'customer-eval-001',
    '--output', 'PATH-TO-PRIVATE-RESULTS.jsonl'
)

python .\scripts\paired_prefix_probe.py @common --phase WARM
# Wait at least 26 hours without reusing either isolated prefix.
python .\scripts\paired_prefix_probe.py @common --phase VERIFY
```

`--phase WARM` ends with `WARM_GATE=PASS` only when both arms independently show `cached_tokens: 0 -> >0` with matching `input_tokens`.

### If a step stops

Each script stops with a message that names the failed precondition or invariant:

| You see | Do |
|---|---|
| `The pinned official Quickstart currently requires PowerShell 7 on Windows.` | Run `scripts/run_official_e2e.ps1` with `pwsh` on Windows |
| `The live runner requires 64-bit CPython 3.11 on AMD64 Windows.` | Pass `-PythonExecutable <path-to-py311-amd64>` matching `requirements-live-win-py311.lock` |
| `Set an isolated AZURE_CONFIG_DIR before running this validation.` or `AZURE_CONFIG_DIR must not use the default shared Azure CLI profile.` | Point `$env:AZURE_CONFIG_DIR` to a dedicated directory outside both `$HOME\.azure` and this repository, then sign in with `az login` |
| `Another validation run is already using this AZURE_CONFIG_DIR.` | Wait for the other run to finish, or use a separate `AZURE_CONFIG_DIR` |
| `OpenAI.ContextCacheAllowed is not Registered. Complete preview onboarding first.` | Complete Azure Context Cache Private Preview registration on the subscription and confirm `Registered` before retrying |
| `The resource group already exists. Use a new unique resource group for each validation run.` | Choose a new `-ResourceGroup` name so an existing deployment is never overwritten |
| `upstream HEAD does not match the pinned commit` or `upstream hash mismatch:` | Check out `Azure/AzureContextCache` at commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a`, or omit `-ExistingUpstreamDirectory` to let the runner fetch clean blobs |
| `the transcript contains an HTTP or transport error` or `warm cache hit ratio ... is below ...` | Inspect the captured private stdout/stderr logs in the run directory; the parser rejects incomplete or uncached runs rather than scoring them |
| `VERIFY is not due until <timestamp>` or `output must be outside the public source tree` | Wait until at least 26 hours after WARM completion before running `--phase VERIFY`, and write `--output` outside `Agents/Azure-Context-Cache-E2E-Validation` |
| `BadRequest: ... is not a supported platform metric namespace` | The `Microsoft.Storage/contextCaches/contextCacheContainers` Azure Monitor namespace is not yet rolled out in that region/environment; verify ARM binding and per-response `cached_tokens` instead |

Maintainer: Xinyu Wei