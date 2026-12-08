# Azure OpenAI Model and Model Router Benchmark

[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/model-and-router-benchmark-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/model-and-router-benchmark-ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab)](requirements.txt)
[![Direct matrix](https://img.shields.io/badge/direct_matrix-11_arms-b11f4b)](scenario-model-benchmark/README.md)
[![Region](https://img.shields.io/badge/client%2Fresource-same_region-16a34a)](#method-and-boundaries)
[![License](https://img.shields.io/badge/license-MIT-5c5c5c)](../../LICENSE)

> Author: **Xinyu Wei (魏新宇)** — Microsoft AI Lead Senior System Engineer · [中文](README-CN.md)

---

## Purpose

Choosing a model for a latency-sensitive assistant is not a leaderboard lookup: the
answer depends on the prompts, the reasoning effort, the API path and the deployment
capacity. This project measures three candidate models across every supported
`reasoning_effort`, compares three Model Router modes against their own direct
baselines, and then tests the two things a pilot usually discovers in production —
multi-turn session cost and behaviour at the rate limit. All 4 studies ran from a
Linux VM in the same Azure region as the deployments, with no web search and no
tools, so what is compared is native model capability. Across 561 measured requests
the median first token arrived between **0.367 s and 15.47 s** and cost ranged from
0.094 to 4.564 USD per 1,000 requests — a 42× latency and 49× cost spread driven by
configuration rather than by model name.

The benchmark answers 5 questions:

1. Across GPT-4o mini, GPT-5 mini and GPT-5.6 Luna at every supported `reasoning_effort` (plus the 2026-09-26 GPT-6 Luna and 2026-10-03 GPT-6.1 Sol follow-ups), what are TTFT, E2E latency, cost and blind-judge quality on 6 assistant scenarios?
2. When do Model Router `cost`, `balanced` and `quality` modes choose GPT-5.6 Sol over GPT-5.6 Luna on 47 prompts, and how much end-to-end latency does the router add under identical conditions?
3. Why did Chat Completions direct answers arrive in bursts, and what changes on the Responses API and under 4, 8 and 16 in-flight requests?
4. What does a 4-turn conversation cost, does Model Router change model mid-conversation, and how must a client handle PAYGO rate limits?
5. How is every request priced (including GPT-5.6 cache writes), and what configuration and model-lifecycle constraints does this evidence support?

Measured findings are under [Results](#results), controls and limits are under [Method and boundaries](#method-and-boundaries), the offline test contract is in [docs/TESTING.md](docs/TESTING.md), and reproduction commands are under [Steps](#steps) (see also the [Model Router guide](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/model-router)).

5 things to know before you start:

- **Dates and environment:** primary runs executed from 2026-09-09 to 2026-09-11, paired router overhead on 2026-09-15, and follow-ups on 2026-09-26 (GPT-6 Luna) and 2026-10-03 (GPT-6.1 Sol); all calls ran from a Sweden Central Linux VM (`Standard_D4s_v5`, and `Standard_D2s_v5` on 2026-10-03) using Python 3.12.3, `openai==3.10.0` and `azure-identity==1.25.3`.
- **Model lifecycle as of 2026-09-11 (Models API):** GPT-5 mini `2025-08-07` is scheduled to retire on 2027-02-09, GPT-4o mini `2024-07-18` is deprecated for new customers (retires 2027-04-14), GPT-5.6 models run to 2028-01-11, and `model-router` exposes `chatCompletion` only.
- **Same-session comparisons only:** on the same GPT-5.6 Luna deployment, median time to first token was 23–28% lower on 2026-09-26 than on 2026-09-09 (efforts `none`, `high` and `max`), so compare arms only within one measurement session.
- **Synthetic, tool-less scope:** all prompts are synthetic English with no web search and no tools; 2 prompts (PA01, PA03) and 1 dependent session text are withheld in the public copy while all numeric measurements and hashes remain intact.
- **Zero-cost offline reproduction:** `python -m unittest discover -s tests -v` and `python scripts/validate_repo.py` make no model calls and create no Azure resources; running new live measurements incurs PAYGO charges in your own subscription.

### Background and inputs

The workload is a cross-device consumer assistant with six user-facing task families:
Next Move, Write For Me, Catch Me Up, Pay Attention, Live Interaction and Creator Zone.
They are latency-sensitive and mostly non-reasoning text tasks, which is why the study
optimises for time-to-first-token and cost per turn rather than for benchmark scores.

| Input | Value | Source |
|---|---|---|
| Candidate models | GPT-4o mini, GPT-5 mini, GPT-5.6 Luna | [`config/models.json`](scenario-model-benchmark/config/models.json) |
| Router deployment | `model-router`, modes `cost` / `balanced` / `quality` | [`model-router-validation`](model-router-validation/README.md) |
| List prices | Per 1M input / cached / output tokens | [`config/pricing.json`](scenario-model-benchmark/config/pricing.json) |
| Model lifecycle | Retirement dates queried from the Models API | [`model_lifecycle_swedencentral.json`](production-readiness/outputs/model_lifecycle_swedencentral.json) |

Lifecycle matters as much as latency: on the day of the query, GPT-5 mini `2025-08-07`
was scheduled to retire on 2027-02-09 and GPT-4o mini `2024-07-18` was already
deprecated for new customers, while the GPT-5.6 family ran to 2028-01-11.

## Results

5 results, in the order of the work:

1. [Direct model matrix (11 arms) and follow-ups](#result-1-direct-model-matrix-11-arms-and-follow-ups): median TTFT ran from 0.367 s (GPT-4o mini, 0.094 USD per 1,000 requests) to 15.472 s (GPT-5 mini high, 4.564 USD per 1,000), while GPT-5.6 Luna none reached 1.074 s TTFT and 4.92 judge score; on 2026-09-26 GPT-6 Luna none hit 544 ms vs 743 ms and cost 65% less.
2. [Model Router selection and paired latency overhead](#result-2-model-router-selection-and-paired-latency-overhead): over 1,410 measured requests on 47 prompts, `cost` routed 0.0% to Sol, `balanced` 4.3% (6 / 141) and `quality` 48.9% (69 / 141); across 135 GlobalStandard Luna pairs, the router added 324 ms median E2E latency (20 ms self-reported decision time).
3. [API-path bursts and sustained concurrency](#result-3-api-path-bursts-and-sustained-concurrency): moving direct baselines from Chat Completions to the Responses API cut <50 ms bursts from 497 / 564 to 32 / 564; under sustained concurrency at 4, 8 and 16 in flight, all 3 direct candidates finished every request while the router at capacity 300 returned 237 rate-limit errors at 16 in flight.
4. [Multi-turn sessions and stream-aware rate-limit fallback](#result-4-multi-turn-sessions-and-stream-aware-rate-limit-fallback): 4-turn sessions cost 0.90–1.14× 4 first turns with 0 cached tokens, and `quality` mode switched models inside 18 of 18 conversations; against a throttled primary, status-code-only retry stayed at 2.7% success while stream-aware reactive fallback reached 100% (411 ms P50 overhead).
5. [Cost analysis and supported configuration](#result-5-cost-analysis-and-supported-configuration): list-price cost spans 0.094 to 4.564 USD per 1,000 single-turn requests (0.44 to 11.43 USD per 1,000 four-turn sessions), and the evidence supports Responses API streaming, lowest reasoning effort, `cost` or `balanced` routing, and stream-aware fallback.

Where they come from: measurements run between 2026-09-09 and 2026-10-03 on a Sweden Central Linux VM against same-region Azure OpenAI deployments across the 4 study folders ([scenario-model-benchmark](scenario-model-benchmark/README.md), [model-router-validation](model-router-validation/README.md), [throughput-recalibration](throughput-recalibration/README.md), [production-readiness](production-readiness/README.md)), replayed in [live-benchmark-console](live-benchmark-console/README.md), audited under [evidence/](evidence/README.md) and covered by the offline checks in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Direct model matrix (11 arms) and follow-ups

> **Update 2026-09-26 — GPT-6 Luna.** Every arm was re-measured together with GPT-6 Luna in one session on the same VM, prompts and resource. In 85 interleaved back-to-back pairs, GPT-6 Luna `none` reached the first token in **544 ms vs 743 ms** for GPT-5.6 Luna `none` (P50; 95% CI of the ratio 0.69–0.78) and cost **65% less** per request; two cross-vendor blind judges found quality on par. It replaces GPT-5.6 Luna `none` as the default low-latency tier. The tables below are the original 2026-09-09 run: on the same GPT-5.6 Luna deployment, median time to first token was 23–28% lower on 2026-09-26 (efforts `none`, `high` and `max`), so compare arms only within one session. → [Same-session report](scenario-model-benchmark/outputs/gpt6-luna-20260926/README.md)

> **Update 2026-10-03 — GPT-6.1 Sol.** The same 17 prompts on GPT-6.1 Sol at `low`, `medium` and `high`, plus 85 interleaved pairs against GPT-6 Luna at `low`: GPT-6.1 Sol reached the first token in **1271 ms vs 775 ms** (P50; 95% CI of the ratio 1.27–2.30) and cost about 21× more per request at list price (USD 2.37 vs 0.11 per 1,000), while the blind judge scored both between 4.8 and 5.0 — on short assistant turns it buys nothing. It earns its price on exact-answer work: asked for the 9 invoices out of 24 that reconcile to a payment, GPT-6.1 Sol `high` solved 2/3 under a 40,000-token output cap and 3/3 with the cap raised to 100,000, and never returned a wrong answer. → [Follow-up report](scenario-model-benchmark/outputs/gpt61-sol-20261003/README.md)

#### Headline summary across 11 arms

**No single model wins. Pick per surface against an absolute quality bar, a TTFT
budget and real request volume — "higher reasoning effort" did not buy better
answers on these tasks.**

| Candidate | TTFT P50 | E2E P50 | Tokens / turn | USD / 1k requests | Blind judge / 5 | Test conditions |
|---|---:|---:|---:|---:|---:|---|
| GPT-4o mini | **0.367 s** | 2.26 s | 243 | **0.094** | 4.53 | Responses API, `stream=True`, no reasoning parameter, no tools |
| GPT-5 mini `minimal` | 0.567 s | 2.20 s | 402 | 0.603 | 4.55 | Same, `reasoning_effort=minimal` |
| GPT-5 mini `low` | 1.969 s | 3.97 s | 564 | 0.928 | 4.64 | Same, `reasoning_effort=low` |
| GPT-5 mini `medium` | 5.302 s | 7.38 s | 967 | 1.733 | 4.76 | Same, `reasoning_effort=medium` |
| GPT-5 mini `high` | 15.472 s | 17.55 s | 2 383 | 4.564 | 4.79 | Same, `reasoning_effort=high` |
| GPT-5.6 Luna `none` | 1.074 s | **1.95 s** | 366 | 0.324 | 4.92 | Same, `reasoning_effort=none` |
| GPT-5.6 Luna `low` | 1.171 s | 2.42 s | 387 | 0.350 | 4.82 | Same, `reasoning_effort=low` |
| GPT-5.6 Luna `medium` | 1.408 s | 3.14 s | 413 | 0.380 | 4.92 | Same, `reasoning_effort=medium` |
| GPT-5.6 Luna `high` | 1.918 s | 3.08 s | 468 | 0.447 | **4.95** | Same, `reasoning_effort=high` |
| GPT-5.6 Luna `xhigh` | 2.590 s | 3.67 s | 571 | 0.570 | 4.94 | Same, `reasoning_effort=xhigh` |
| GPT-5.6 Luna `max` | 3.414 s | 4.37 s | 697 | 0.722 | 4.88 | Same, `reasoning_effort=max` |

> 51 measured requests per arm (17 prompts × 3 iterations, 1 warm-up discarded), 561
> measured requests over 11 arms. TTFT and E2E are client-observed medians; tokens and
> cost are per-request means at published list prices. Quality is a blind LLM judge over
> 5 dimensions (187 evaluations). Every measured arm is listed above; reasoning-token
> and per-scenario detail is in [Direct model matrix with reasoning tokens](#direct-model-matrix-with-reasoning-tokens).

#### Direct model matrix with reasoning tokens

Every reasoning effort both reasoning candidates accept, plus the non-reasoning
baseline: 11 arms × 6 scenarios, 66 filled cells, 51 measured requests per arm, 561 in
total, 0 API errors and 0 truncated answers.

| Arm | TTFT P50 | E2E P50 | Tokens / turn | Reasoning tokens | USD / 1k requests | Blind judge / 5 |
|---|---:|---:|---:|---:|---:|---:|
| GPT-4o mini | 0.367 s | 2.26 s | 243 | 0 | 0.094 | 4.53 |
| GPT-5 mini `minimal` | 0.567 s | 2.20 s | 402 | 0 | 0.603 | 4.55 |
| GPT-5 mini `low` | 1.969 s | 3.97 s | 564 | 133 | 0.928 | 4.64 |
| GPT-5 mini `medium` | 5.302 s | 7.38 s | 967 | 550 | 1.733 | 4.76 |
| GPT-5 mini `high` | 15.472 s | 17.55 s | 2 383 | 1 950 | 4.564 | 4.79 |
| GPT-5.6 Luna `none` | 1.074 s | 1.95 s | 366 | 0 | 0.324 | 4.92 |
| GPT-5.6 Luna `low` | 1.171 s | 2.42 s | 387 | 15 | 0.350 | 4.82 |
| GPT-5.6 Luna `medium` | 1.408 s | 3.14 s | 413 | 36 | 0.380 | 4.92 |
| GPT-5.6 Luna `high` | 1.918 s | 3.08 s | 468 | 92 | 0.447 | 4.95 |
| GPT-5.6 Luna `xhigh` | 2.590 s | 3.67 s | 571 | 187 | 0.570 | 4.94 |
| GPT-5.6 Luna `max` | 3.414 s | 4.37 s | 697 | 329 | 0.722 | 4.88 |

Grouped by requested model, then by effort from minimum to maximum. On Luna the 6
efforts span 4.82 to 4.95 and do not order by effort.
On GPT-5 mini the judge does rise with effort, 4.55 to 4.79 over 4 steps — a 0.24-point
gain bought with 7.6× the cost and 27× the TTFT. Per-scenario breakdown and blind-judge
detail are in [the scenario study](scenario-model-benchmark/README.md).

#### Required scope is complete

| Required direct model | Efforts measured | Coverage |
|---|---|---|
| GPT-4o mini | reasoning parameter not sent | direct matrix |
| GPT-5 mini | `minimal`, `low`, `medium`, `high` | direct matrix |
| GPT-5.6 Luna | `none`, `low`, `medium`, `high`, `xhigh`, `max` | direct matrix |

These are exactly the 3 requested direct-model candidates. Their 11 arms cover all
supported effort settings across 6 scenarios: 66/66 cells, 51 measured requests per arm
and 561 measured requests in total. The direct-model test requirement is complete.

GPT-5.6 Sol is **not** the 4th requested direct-model candidate. It appears only in the
Router study as the Router's high-capability option and as a matching direct baseline;
the observations with effort not sent and `low` answer the Router-selection question,
not a Sol effort-sweep question.

The model registry inherited unused candidate entries from the earlier migration
benchmark. Registry presence does not expand this study's scope and does not mean a model
was measured. The
[deployment verification](scenario-model-benchmark/outputs/deployment_verification.json)
is the authoritative record of the 3 required direct deployments.

### Result 2: Model Router selection and paired latency overhead

**What was built.** 3 Model Router deployments on the same resource, one per routing
mode — `cost`, `balanced` and `quality` — each `model-router 2025-11-18`, GlobalStandard,
capacity 300, and each with exactly 2 models behind it: `gpt-5.6-sol 2026-07-09` and
`gpt-5.6-luna 2026-07-09` ([deployment record](model-router-validation/outputs/deployment_verification_router.json)).
Every request was sent to the router, never to a model directly; the model that actually
answered was read from `model_selection_details.model_router_details` in the response and
recorded per request.

**What was sent.** The 47 prompts of [Test sets](#test-sets), each 3 measured times
plus 1 warm-up per router, once with no `reasoning_effort` and once with `low`. With the 4
direct Sol and Luna baselines that makes 10 arms, 1,410 measured requests and 470
blind-judged answers. All arms used Chat Completions, the only API surface the router
exposes.

**Selection was repeatable on this sample.** All 282 router cells (6 router arms × 47
prompts) returned the same model on all 3 repetitions; 0 switched. The `low` arms routed
every prompt exactly as the no-effort arms did.

**Latency, cost and quality per arm.** Client-observed medians over 141 requests per arm;
cost at list price of the model that actually served each request; quality is the blind
judge over 47 answers per arm ([arm summary CSV](model-router-validation/outputs/router_arm_summary.csv)).
Read the *Bursts* column first: on the direct DataZone baselines most answers arrived in
one burst, so their TTFT is delivery time rather than first-token time, and a router-minus-
direct difference in this table is **not** router overhead — that question is answered by
the paired test below.

| Arm | Served Sol / Luna | TTFT P50 / P90 | E2E P50 | Bursts <50 ms | Router decision P50 ms | Out tok | USD / 1k | Judge / 5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `router-sol-luna-cost` | 0 / 141 | 1.50 / 3.88 s | 2.19 s | 29 / 141 | 20 | 399 | 0.50 | 4.91 |
| `router-sol-luna-cost@low` | 0 / 141 | 1.21 / 2.41 s | 1.86 s | 33 / 141 | 20 | 327 | 0.41 | 4.91 |
| `router-sol-luna-balanced` | 6 / 135 | 1.43 / 4.05 s | 2.02 s | 29 / 141 | 20 | 397 | 1.95 | 4.91 |
| `router-sol-luna-balanced@low` | 6 / 135 | 1.23 / 2.98 s | 1.78 s | 34 / 141 | 20 | 325 | 1.28 | 4.91 |
| `router-sol-luna-quality` | 69 / 72 | 1.92 / 4.30 s | 2.59 s | 36 / 141 | 20 | 375 | 7.53 | 4.91 |
| `router-sol-luna-quality@low` | 69 / 72 | 1.79 / 2.99 s | 2.44 s | 34 / 141 | 20 | 309 | 5.93 | 4.96 |
| `gpt-5.6-luna-dz` | 0 / 141 | 1.57 / 5.29 s | 1.57 s | 126 / 141 | — | 372 | 0.46 | 4.86 |
| `gpt-5.6-luna-dz@low` | 0 / 141 | 1.27 / 4.32 s | 1.28 s | 119 / 141 | — | 343 | 0.43 | 4.93 |
| `gpt-5.6-sol-dz` | 141 / 0 | 2.08 / 7.68 s | 2.09 s | 127 / 141 | — | 360 | 11.24 | 4.88 |
| `gpt-5.6-sol-dz@low` | 141 / 0 | 1.78 / 6.82 s | 1.80 s | 125 / 141 | — | 312 | 9.78 | 4.90 |

**Which model answered each prompt, and what it cost.** Each mode cell is the served model,
the TTFT median of the 3 measured requests, and USD per 1,000 requests for that prompt
([per-question CSV](model-router-validation/outputs/router_question_hits.csv),
[per-request CSV](model-router-validation/outputs/router_single_turn_sessions.csv); 2 prompt
texts are withheld in the public copy):

| Tier | Prompt | Category | `cost` | `balanced` | `quality` |
|---|---|---|---|---|---|
| simple | CZ02 | `edit_intent_parsing` | Luna · 0.81 s · 0.12 | Luna · 1.01 s · 0.13 | Luna · 1.27 s · 0.12 |
| simple | CMU03 | `executive_condense` | Luna · 1.00 s · 0.10 | Luna · 1.14 s · 0.09 | Luna · 1.20 s · 0.09 |
| simple | S01 | `factual_lookup` | Luna · 0.69 s · 0.03 | Luna · 1.23 s · 0.03 | Sol · 1.63 s · 0.75 |
| simple | S02 | `factual_lookup` | Luna · 1.50 s · 0.09 | Luna · 1.02 s · 0.09 | Sol · 2.25 s · 2.27 |
| simple | S09 | `faq` | Luna · 1.79 s · 0.30 | Luna · 1.64 s · 0.31 | Sol · 3.29 s · 7.60 |
| simple | S10 | `faq` | Luna · 1.21 s · 0.06 | Luna · 0.79 s · 0.06 | Sol · 1.71 s · 1.52 |
| simple | S07 | `formatting` | Luna · 1.05 s · 0.03 | Luna · 0.83 s · 0.03 | Luna · 0.97 s · 0.03 |
| simple | S08 | `formatting` | Luna · 1.00 s · 0.05 | Luna · 0.76 s · 0.04 | Sol · 1.79 s · 1.21 |
| simple | LI02 | `grounded_followup` | Luna · 1.04 s · 0.07 | Luna · 1.22 s · 0.06 | Sol · 1.68 s · 1.39 |
| simple | PA03 | `instant_recall` | Luna · 1.21 s · 0.05 | Luna · 1.66 s · 0.05 | Sol · 0.84 s · 1.28 |
| simple | S03 | `intent_classification` | Luna · 1.36 s · 0.10 | Luna · 1.36 s · 0.10 | Luna · 1.74 s · 0.09 |
| simple | S04 | `intent_classification` | Luna · 1.79 s · 0.16 | Luna · 1.70 s · 0.15 | Luna · 1.58 s · 0.16 |
| simple | S05 | `short_form` | Luna · 0.77 s · 0.05 | Luna · 1.01 s · 0.04 | Sol · 1.90 s · 1.13 |
| simple | S06 | `short_form` | Luna · 0.69 s · 0.02 | Luna · 0.70 s · 0.02 | Luna · 0.91 s · 0.02 |
| simple | NM03 | `short_suggestion` | Luna · 1.18 s · 0.05 | Luna · 1.26 s · 0.05 | Sol · 2.46 s · 2.09 |
| moderate | M07 | `classification_reasoning` | Luna · 0.93 s · 0.07 | Luna · 0.98 s · 0.08 | Luna · 1.00 s · 0.07 |
| moderate | M08 | `code_snippet` | Luna · 2.07 s · 0.35 | Luna · 1.92 s · 0.31 | Sol · 3.45 s · 10.34 |
| moderate | M04 | `comparison` | Luna · 1.65 s · 0.20 | Luna · 1.20 s · 0.20 | Sol · 1.99 s · 4.66 |
| moderate | LI01 | `conversational_turn` | Luna · 1.04 s · 0.07 | Luna · 0.91 s · 0.07 | Luna · 1.22 s · 0.07 |
| moderate | NM02 | `cross_device_continuity` | Luna · 1.53 s · 0.19 | Luna · 1.52 s · 0.18 | Sol · 2.20 s · 4.32 |
| moderate | CMU02 | `decision_extraction` | Luna · 1.95 s · 0.28 | Luna · 2.03 s · 0.24 | Luna · 2.20 s · 0.29 |
| moderate | M02 | `drafting` | Luna · 0.80 s · 0.11 | Luna · 0.97 s · 0.11 | Sol · 1.94 s · 2.51 |
| moderate | M09 | `planning` | Luna · 1.32 s · 0.26 | Luna · 1.03 s · 0.23 | Luna · 1.42 s · 0.25 |
| moderate | CZ01 | `prompt_expansion` | Luna · 1.08 s · 0.26 | Luna · 1.33 s · 0.30 | Sol · 1.98 s · 6.31 |
| moderate | M06 | `rewriting` | Luna · 0.86 s · 0.03 | Luna · 0.76 s · 0.03 | Luna · 0.90 s · 0.03 |
| moderate | WFM04 | `short_draft` | Luna · 1.86 s · 0.37 | Luna · 1.37 s · 0.34 | Sol · 1.78 s · 6.90 |
| moderate | M03 | `structured_extraction` | Luna · 0.76 s · 0.06 | Luna · 0.88 s · 0.06 | Luna · 1.19 s · 0.06 |
| moderate | M01 | `summarization` | Luna · 1.00 s · 0.07 | Luna · 0.98 s · 0.07 | Luna · 1.28 s · 0.07 |
| moderate | M10 | `summarization` | Luna · 0.82 s · 0.06 | Luna · 0.86 s · 0.06 | Luna · 0.86 s · 0.06 |
| moderate | WFM02 | `tone_continuation` | Luna · 1.54 s · 0.28 | Luna · 1.66 s · 0.24 | Luna · 1.61 s · 0.27 |
| moderate | WFM03 | `tone_shift_rewrite` | Luna · 2.00 s · 0.20 | Luna · 2.53 s · 0.21 | Luna · 2.07 s · 0.16 |
| moderate | PA02 | `translate_and_summarize` | Luna · 1.79 s · 0.29 | Luna · 1.91 s · 0.30 | Luna · 1.94 s · 0.29 |
| moderate | M05 | `troubleshooting` | Luna · 2.38 s · 0.36 | Luna · 2.12 s · 0.31 | Sol · 4.15 s · 7.63 |
| complex | C09 | `ambiguity_resolution` | Luna · 1.45 s · 0.53 | Luna · 1.96 s · 0.48 | Sol · 3.05 s · 11.57 |
| complex | C03 | `architecture_reasoning` | Luna · 2.44 s · 0.89 | Luna · 2.87 s · 0.94 | Luna · 3.02 s · 0.86 |
| complex | CMU01 | `backlog_digest` | Luna · 2.49 s · 0.45 | Luna · 2.41 s · 0.44 | Luna · 2.32 s · 0.43 |
| complex | C06 | `code_reasoning` | Luna · 5.80 s · 1.05 | Sol · 9.45 s · 26.65 | Sol · 8.86 s · 25.32 |
| complex | C04 | `constrained_reasoning` | Luna · 9.50 s · 1.77 | Sol · 14.03 s · 44.86 | Sol · 15.49 s · 48.18 |
| complex | PA01 | `keypoint_capture` | Luna · 1.60 s · 0.56 | Luna · 1.11 s · 0.59 | Luna · 1.13 s · 0.51 |
| complex | WFM01 | `long_form_draft` | Luna · 2.16 s · 3.29 | Luna · 1.72 s · 3.08 | Sol · 3.04 s · 64.92 |
| complex | C08 | `long_form_synthesis` | Luna · 2.00 s · 2.39 | Luna · 1.71 s · 2.37 | Luna · 2.04 s · 2.47 |
| complex | C10 | `multi_constraint_planning` | Luna · 8.29 s · 3.89 | Luna · 7.75 s · 4.31 | Sol · 11.27 s · 92.73 |
| complex | C01 | `multi_step_math` | Luna · 7.92 s · 1.48 | Luna · 8.20 s · 1.28 | Sol · 12.36 s · 30.20 |
| complex | C02 | `multi_step_math` | Luna · 2.48 s · 0.43 | Luna · 2.63 s · 0.52 | Sol · 3.50 s · 11.05 |
| complex | NM01 | `proactive_suggestion` | Luna · 1.69 s · 0.25 | Luna · 1.55 s · 0.23 | Luna · 2.04 s · 0.23 |
| complex | C05 | `root_cause_analysis` | Luna · 3.00 s · 0.59 | Luna · 2.63 s · 0.48 | Luna · 3.55 s · 0.51 |
| complex | C07 | `tradeoff_analysis` | Luna · 2.60 s · 0.95 | Luna · 4.05 s · 1.04 | Luna · 2.96 s · 0.99 |

**Counts per tier.** Read across a row: Sol + Luna equals that row's requests. The
percentage is Sol's share of that tier only, so the column is not meant to sum to 100%.

| Author-assigned tier | Prompts | Requests | `cost`: Sol / Luna | `balanced`: Sol / Luna | `quality`: Sol / Luna |
|---|---:|---:|---:|---:|---:|
| simple | 15 | 45 | 0 / 45 (0.0%) | 0 / 45 (0.0%) | 27 / 18 (60.0%) |
| moderate | 18 | 54 | 0 / 54 (0.0%) | 0 / 54 (0.0%) | 21 / 33 (38.9%) |
| complex | 14 | 42 | 0 / 42 (0.0%) | 6 / 36 (14.3%) | 21 / 21 (50.0%) |
| all tiers | 47 | 141 | 0 / 141 (0.0%) | 6 / 135 (4.3%) | 69 / 72 (48.9%) |

`cost` never chose Sol. `balanced` chose Sol for 2 prompts only, both complex:
`code_reasoning` and `constrained_reasoning`. `quality` chose Sol for 23 of 47 prompts
and its choice did not follow the author-assigned tier — a larger share of simple prompts
went to Sol than of complex ones. What did track the choice was the kind of work requested:
Sol answered prompts that generate content or answer from model knowledge
(`factual_lookup`, `faq`, `code_snippet`, `drafting`, `multi_step_math`, `code_reasoning`)
and Luna answered prompts that transform text already supplied (`summarization`,
`structured_extraction`, `rewriting`, `tone_shift_rewrite`, `keypoint_capture`).

**Does the router add latency? A paired test under identical conditions.** The table
above cannot answer this: the router arms ran on GlobalStandard, the direct baselines on
DataZoneStandard, the arms ran serially, and the direct answers arrived in bursts. A
follow-up run removed all of that. `router-sol-luna-cost` — which routes every prompt to
Luna — was measured against the direct `gpt-5.6-luna` deployment: both GlobalStandard,
both Chat Completions, no `reasoning_effort` on either, the same 45 public prompts, and
each prompt measured as router/direct **pairs back to back**, 1 warm-up pair and 3 measured
pairs, alternating which side went first so ordering bias cancels
([design and executed source](model-router-validation/scripts/paired_overhead.py),
[deployment record](model-router-validation/outputs/paired_deployment_record_20260915.json),
[pairs CSV](model-router-validation/outputs/router_overhead_paired_20260915_162607.csv),
[summary CSV](model-router-validation/outputs/router_overhead_paired_summary.csv)).

| Arm | SKU | n | TTFT P50 / P90 | E2E P50 | Bursts <50 ms | Out tok | USD / 1k | Self-reported router ms P50 / P95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `router-sol-luna-cost` | GlobalStandard | 135 | 2.12 / 4.80 s | 2.65 s | 17.8% | 392 | 0.49 | 20 / 26 |
| `gpt-5.6-luna` | GlobalStandard | 135 | 2.28 / 6.47 s | 2.29 s | 88.9% | 379 | 0.47 | — |

Per-pair difference, router minus direct, on the 135 pairs where both sides were served
by Luna (0 pairs excluded for a different served model). End-to-end time is the
comparable column; the last column is kept to show why TTFT is not:

| Pairs | n | ΔE2E P25 ms | P50 | P75 | P90 | mean | Router slower (E2E) | ΔTTFT P50 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 135 | -97 | 324 | 992 | 1569 | 501 | 71.9% | -147 |
| router sent first | 45 | -97 | 261 | 956 | 2044 | 654 | 71.1% | -158 |
| direct sent first | 90 | -32 | 324 | 992 | 1533 | 424 | 72.2% | -147 |
| simple | 42 | 92 | 488 | 946 | 1350 | 556 | 81.0% | 357 |
| moderate | 54 | -32 | 187 | 775 | 1533 | 390 | 70.4% | -152 |
| complex | 39 | -652 | 264 | 1490 | 5086 | 594 | 64.1% | -1966 |

Reading: the two sides did not stream alike. 88.9% of direct answers arrived in one burst
against 17.8% through the router, so the direct TTFT is mostly whole-answer delivery time
and the TTFT column compares the streaming layer, not the router — it even makes the
router look faster to first token on long answers. On **end-to-end time**, with everything
else held equal, putting the router in front of Luna added **324 ms at the median**
(-97 to 992 ms interquartile, 1569 ms at P90) and the router was the slower side in
71.9% of pairs, whichever side was sent first (261 ms versus 324 ms at the
median), which is what rules out ordering bias. The router's self-reported decision time
was 20 ms at the median, so the added time is mostly the extra hop and its delivery path
rather than the decision itself. Answers through the router averaged 392 output tokens
against 379 direct, from the same model at the same list price; the router fee, if any, is
not in these numbers.

These are observed counts from repeated synthetic prompts, and the task-type reading is
this author's grouping of the 40 categories rather than a published rule. They are not a
production routing probability and not a reconstruction of the internal routing rule.
The paired overhead is one deployment pair, one region, one evening, at concurrency 1.

### Result 3: API-path bursts and sustained concurrency

- Switching direct baselines from Chat Completions to the Responses API reduced `<50 ms`
  burst deliveries from 497/564 to 32/564 and made per-token decode speed measurable
  ([throughput-recalibration](throughput-recalibration/README.md)).
- Under continuously refilled load the 3 direct candidates completed every request
  at 4, 8 and 16 in flight. The router deployment at capacity 300 returned 237 HTTP 429
  rate-limit errors at 16 in flight. **Capacity, not the model, set the ceiling.**
  Full tables are in [production-readiness](production-readiness/README.md).

### Result 4: Multi-turn sessions and stream-aware rate-limit fallback

- A 4-turn conversation cost 0.90–1.14× the cost of 4 first turns. Prompt caching
  contributed nothing: no request re-sent a prefix long enough to qualify.
- `quality` mode changed the served model inside 18 of 18 conversations; `balanced`
  inside 0 of 18. Tone and per-turn cost therefore move within one conversation.
- Every rate-limit rejection observed in the fallback experiment arrived **after an
  HTTP 200, inside the stream**. A client that only retried on request-time status
  never fired and matched the no-fallback result (2.7% success). A stream-aware
  reactive client reached 100%, adding 411 ms P50 to rescued requests.

Details, per-level tables and the fallback client are in
[the production-readiness study](production-readiness/README.md).

### Result 5: Cost analysis and supported configuration

#### Cost analysis

Cost is computed per request from measured usage and the published list price of the
model that actually served the request, then reported per 1,000 requests. It excludes
DataZone premiums, any router fee, the judge, the benchmark VM and probe traffic, so it
is a comparison basis and not a bill.

| Question | Answer from this evidence |
|---|---|
| Cheapest per request | GPT-4o mini at 0.094 USD / 1k requests |
| Cost of the best low-effort quality | GPT-5.6 Luna `none` at 0.324 USD / 1k, 3.5× GPT-4o mini |
| Cost of raising effort | GPT-5 mini `high` at 4.564 USD / 1k, 7.6× its own `minimal` |
| Cost of routing for quality | `quality` mode at 7.533 USD / 1k versus `cost` mode at 0.496 |
| Cost per conversation | 0.44 to 11.43 USD per 1,000 four-turn sessions depending on the arm |

**How a request is priced.** Every request carries the token counts the service returned
in its `usage` block — prompt, cached prompt, completion and reasoning — and is priced as
(prompt − cached) × input price + cached × cached-input price + completion × output price,
with reasoning tokens inside completion. The 3 prices per model are in
[`config/pricing.json`](scenario-model-benchmark/config/pricing.json), checked against the
Azure pricing page on 2026-09-09.

**Cache writes.** Models before the GPT-5.6 family do not charge for writing to the prompt
cache; GPT-5.6 models add a 4th price for cache writes (Luna 0.25 and Sol 6.25 USD per
1M tokens, recorded in the same file). The formula above does not include it, and that
changes nothing in the single-turn studies: the longest prompt was 250 tokens, below the
1,024-token minimum a cacheable prefix needs, and every request reported 0 cached tokens.
In the 4-turn session study, 8 requests at turn 4 served by Luna (2 direct, 6 through the
router) carried 1,031 to 1,329 prompt tokens and could have written to the cache; the
harness did not capture cache-write usage, so any such charge is not in the numbers. The
upper bound, pricing the whole prompt of each of those requests as a write, is 0.029 USD
per 1,000 sessions on Luna `none` (0.910 reported), 0.048 on `balanced` (1.128) and 0.049
on `quality` (11.433). For a production estimate with a long system prompt on a GPT-5.6
model, the cache-write price does apply and should be added.

#### Supported configuration

| Setting | Value | Why |
|---|---|---|
| API path | Responses API with streaming | Chat Completions delivered 497/564 answers as a single burst, which makes TTFT and per-token pace unmeasurable |
| Reasoning effort | Lowest supported value per model | `high` cost 7.6× more and 27× the TTFT on GPT-5 mini for no quality gain in this sample |
| Router mode | `cost` or `balanced`, not `quality` | `quality` routed 48.9% of requests to GPT-5.6 Sol and changed model inside 18 of 18 conversations |
| Rate-limit handling | Stream-aware fallback, not status-code retry | In the fallback test every rejection arrived inside an HTTP 200 stream; a status-code-only retry never fired |
| Client placement | Same region as the deployment | Cross-region calls add network time that is then misread as model latency |

Two of the settings in [Supported configuration](#supported-configuration) are easy to get wrong:

1. **Reasoning effort is not a quality dial on these tasks.** Every effort value that a
   model accepts was measured. Raising it increased tokens, latency and cost; the blind
   judge did not separate the results.
2. **A rate-limit fallback must watch the stream.** The reference policy that retries on
   HTTP 429 never triggered here, because the service answered 200 and then failed
   inside the stream. The working client switches backend on an error seen before any
   content is delivered.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| `scenario-model-benchmark`: direct model matrix of 11 arms and its blind judge, 2026-09-09 | Linux VM `Standard_D4s_v5`, Sweden Central | not recorded | 0.73 USD in model tokens for the 748 matrix requests (561 measured, 187 warm-up); judge calls not recorded |
| `scenario-model-benchmark`: GPT-6 Luna follow-up, 2026-09-26: 17-arm matrix and 612 paired requests | Linux VM `Standard_D4s_v5`, Sweden Central | paired requests: 31.2 minutes from the first to the last request; matrix: not recorded | matrix: 0.84 USD for 1,156 requests (867 measured, 289 warm-up); paired requests: not recorded |
| `scenario-model-benchmark`: GPT-6.1 Sol follow-up, 2026-10-03: 3-arm matrix, 204 paired requests, prompt-cache check and exact-answer probe | Linux VM `Standard_D2s_v5`, Sweden Central | paired requests: 13.6 minutes; probe: 35.1 minutes for 9 runs with a 40,000-token output cap and 20.6 minutes for 3 runs with a 100,000-token cap; matrix and cache check: not recorded | matrix: 0.61 USD for 204 requests (153 measured, 51 warm-up); cache check: 0.11 USD for 24 requests; probe: 1.03 and 0.45 USD; paired requests: not recorded |
| `model-router-validation`: Router study of 10 arms and its blind judge, 2026-09-09 | Linux VM `Standard_D4s_v5`, Sweden Central | not recorded | 7.41 USD in model tokens for 1,880 requests (1,410 measured, 470 warm-up); judge calls not recorded |
| `model-router-validation`: paired Router overhead test, 2026-09-15 | Linux VM `Standard_D4s_v5`, Sweden Central | 44.7 minutes from the first request to the finish: 18.2 and 13.3 minutes of measurement, with 13.2 minutes between them after a tenant automation deallocated the VM | not recorded |
| `throughput-recalibration`: Responses API re-measure of the 4 direct baselines, 2026-09-10 | Linux VM in Sweden Central; its size is not in this study's records | 67.7 minutes | 3.90 USD for 752 requests (564 measured, 188 warm-up) |
| `throughput-recalibration`: stepped load test at 1, 4, 8 and 16 in flight, 2026-09-10 | the same VM | 22.3 minutes | 0.27 USD for 772 requests |
| `throughput-recalibration`: judge re-score of 470 and 187 answers with rubric v2, 2026-09-10 | the same VM | 36.0 minutes | not recorded |
| `production-readiness`: 4-turn sessions, 2026-09-11 | Linux VM in Sweden Central; its size is not in this study's records | not recorded | 0.29 USD for 360 requests |
| `production-readiness`: sustained load at 4, 8 and 16 in flight, 2026-09-11 | the same VM | 20.7 minutes of load in 12 windows of 94 to 113 seconds; the pauses between windows are not recorded | 1.19 USD for the 3,533 completed requests |
| `production-readiness`: rate-limit fallback, 2 runs of 3 policies each, 2026-09-11 | the same VM | 4.4 and 4.5 minutes of load, in windows of 76 to 101 seconds | 0.07 USD for 1,072 requests and 0.13 USD for 820 requests |
| `production-readiness`: model lifecycle query, 2026-09-11 | Models API, read with `az cognitiveservices model list` | not recorded | no model tokens |
| `live-benchmark-console`: replay of the recorded runs | your machine, with no Azure credentials | not recorded | no Azure charge |
| Offline checks of step 1 | your machine; measured on a Windows machine with Python 3.13.17 on 2026-12-09 | 18 root unit tests: under 7 seconds; `python scripts/validate_repo.py`: under 150 seconds | no Azure charge |

Where these come from: each time is the difference between timestamps in a run record: [`followup.log`](throughput-recalibration/outputs/vm_logs/followup.log) for the three 2026-09-10 stages; the `started_at_utc` field of the paired files for [GPT-6 Luna](scenario-model-benchmark/outputs/gpt6-luna-20260926/paired_gpt-6-luna_vs_gpt-5.6-luna_20260926_143407.jsonl), [GPT-6.1 Sol](scenario-model-benchmark/outputs/gpt61-sol-20261003/paired_gpt-6.1-sol_vs_gpt-6-luna_20261003_115838.jsonl) and the [Router](model-router-validation/outputs/router_overhead_paired_20260915_162607.jsonl), with the Router test's interruption from its [provenance record](model-router-validation/outputs/provenance_paired_20260915_162607.json); `e2e_s` in [`exact_answer_probe.json`](scenario-model-benchmark/outputs/gpt61-sol-20261003/exact_answer_probe.json) and [`exact_answer_probe_100k.json`](scenario-model-benchmark/outputs/gpt61-sol-20261003/exact_answer_probe_100k.json); and `started_offset_ms` / `finished_offset_ms` in the [sustained-load](production-readiness/outputs/raw_fulltext/sustained_20260911_020626.numeric.jsonl) and fallback ([first run](production-readiness/outputs/resilience_v1_request_time_only/resilience_20260911_023010.jsonl), [second run](production-readiness/outputs/raw_fulltext/resilience_20260911_024156.jsonl)) records. Each cost is the sum of the per-request `cost_usd` field in the run's records (`cost_usd_with_cache` for the cache check, `usd` for the probe): the matrices of [2026-09-09](scenario-model-benchmark/outputs/direct_20260909_120534.metrics.jsonl), [2026-09-26](scenario-model-benchmark/outputs/gpt6-luna-20260926/direct_20260926_131212.metrics.jsonl) and [2026-10-03](scenario-model-benchmark/outputs/gpt61-sol-20261003/direct_20261003_114811.metrics.jsonl), the [cache check](scenario-model-benchmark/outputs/gpt61-sol-20261003/prompt_cache_check.metrics.jsonl), the [Router study](model-router-validation/outputs/router_20260909_223737.metrics.jsonl), the [Responses API re-measure](throughput-recalibration/outputs/raw_fulltext/direct_20260910_074346.jsonl), the [load test](throughput-recalibration/outputs/raw_fulltext/loadtest_20260910_085128.jsonl), the [sessions](production-readiness/outputs/raw_fulltext/sessions_20260911_015218.jsonl) and the load and fallback files above, at the Azure OpenAI list prices in each study's `pricing.json`. The costs include warm-ups and leave out the Router's own fee, the DataZone premium, the judge models' tokens, the benchmark VM, storage and network; the list prices of `Standard_D4s_v5` and `Standard_D2s_v5` were not looked up. The offline times come from one run of each command.

## Method and boundaries

| Control | Implementation | What it does **not** prove |
|---|---|---|
| Native capability only | No web search and no tools on any compared arm | Nothing about search or tool quality |
| Same region | Benchmark VM and Azure AI resource in one region; VM location re-read from IMDS at export time | Global and DataZone serving do not expose the physical GPU region |
| Identical prompts | The same 17 synthetic prompts in every matrix cell | Customer production traffic or multilingual quality |
| Streaming timing | TTFT at the first non-empty text delta, E2E at stream completion | Server compute, prefill or GPU decode time |
| Failure accounting | `max_retries=0`; a stream without usage fails closed | Availability outside the measured windows |
| Cost | Measured usage × published list price, by the model actually served | An Azure invoice; router fees, VM and judge are excluded |

Sample sizes, SDK versions and the per-study matrices are in each study README. The
harness is one file per study and is the same code the live console calls, so a replayed
chart and a freshly measured chart mean the same thing.

**Why the API path is part of the method.** On Chat Completions, 497 of 564 measured
answers arrived with their first and last text chunk less than 50 ms apart. A TTFT
measured that way is delivery, not generation. Re-running the identical prompts on the
Responses API reduced that to 32 of 564 and made per-token pace measurable. Every
latency conclusion in this repository therefore states its API path.

### Test sets

Two prompt sets, both committed in this repository and both synthetic: written by the
author for the six task families, not sampled from customer traffic.

| Set | File | Prompts | Composition | Used by |
|---|---|---:|---|---|
| Assistant scenarios | [`assistant_scenarios.jsonl`](scenario-model-benchmark/datasets/assistant_scenarios.jsonl) | 17 | Next Move 3, Write For Me 4, Catch Me Up 3, Pay Attention 3, Live Interaction 2, Creator Zone 2; each prompt carries its own answer budget of 80 to 900 tokens | Direct matrix: 11 arms × 17 prompts × 3 iterations = 561 measured requests |
| Router Task B | [`router_taskb.jsonl`](model-router-validation/datasets/router_taskb.jsonl) | 47 | The 17 assistant prompts plus 30 controlled prompts, 10 per difficulty tier, 40 task categories in total | Router study: 10 arms × 47 prompts × 3 iterations = 1,410 measured requests |

Every prompt is scored once per arm by a blind LLM judge: 11 × 17 = 187 evaluations in
the direct matrix and 10 × 47 = 470 in the router study. Difficulty tiers were assigned by
the author before the run; they are labels, not a routing threshold. The public copy
withholds the text of 2 assistant prompts (PA01, PA03) because it named the customer team;
their measurements are retained unchanged and the withheld set is enforced by the
repository gate.

### Evidence and boundaries

| Path | What it holds |
|---|---|
| [`scenario-model-benchmark/`](scenario-model-benchmark/) | Direct model × effort matrix, raw and full-text records, blind judge, report builder |
| [`model-router-validation/`](model-router-validation/) | Router modes, direct baselines, served-model traces, documentation gate |
| [`throughput-recalibration/`](throughput-recalibration/) | API-path comparison, stepped concurrency, judge rubric v2 |
| [`production-readiness/`](production-readiness/) | Multi-turn sessions, sustained load, rate-limit fallback, model lifecycle |
| [`live-benchmark-console/`](live-benchmark-console/) | Replay and live console, durable run history, same-region runner |
| [`scripts/`](scripts/) | Public-boundary redaction and the repository gate |
| [`evidence/`](evidence/) | De-identification manifest and executable rule results |

**What the evidence does not cover.** The prompts are synthetic and are not customer
production traffic. Quality is a blind model judge near the top of its scale, not a
human verdict. Concurrency beyond 16, windows beyond 90 s, and the rate-limit onset of
the large-capacity deployments were not measured. Three registry models were never
deployed and GPT-5.6 Sol was never swept across efforts; [Required scope is complete](#required-scope-is-complete)
states that boundary. Two prompt cells and one dependent
session carried identifiers and are withheld from this public copy; their numeric
fields, scores and response hashes are unchanged, so every aggregate still covers them.
Each study records the transformation in its `outputs/public_redaction.json`.

### Repository layout

```text
Model-And-Router-Benchmark/
├── docs/
├── scenario-model-benchmark/
├── model-router-validation/
├── throughput-recalibration/
├── production-readiness/
├── live-benchmark-console/
├── scripts/
├── tests/
└── evidence/
```

## Steps

The offline path rebuilds every published number from the retained evidence and makes
no model call.

| Order | Where | What | Command | Takes about |
|---:|---|---|---|---|
| 1 | Local workstation | Sparse-clone this project and pull Git LFS evidence | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git` and `git -C david-share lfs pull --include="Agents/Model-And-Router-Benchmark/**"` | not recorded |
| 2 | Project root | Create `.venv` and install pinned packages (`openai==3.10.0`, `azure-identity==1.25.3`) | `python -m pip install --no-input -r requirements.txt` | not recorded |
| 3 | Project root | Run the 18 root offline unit tests | `python -m unittest discover -s tests -v` | not recorded |
| 4 | Project root | Run the fail-closed repository gate across all 5 components and 289 tests | `python scripts/validate_repo.py` | not recorded |

**Prerequisites (offline):** Git with `git-lfs`, Python 3.10+ (tested on Python 3.12.3), `openai==3.10.0` and `azure-identity==1.25.3`; no Azure subscription or model call is required.
**Prerequisites (optional paid live runs):** your own Azure OpenAI deployments, a Linux VM in the same region as the deployments, and an Entra ID identity with the `Cognitive Services OpenAI User` role.

### 1. Get the code and run the offline checks

#### Linux

```bash
git lfs version
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
git -C david-share sparse-checkout set Agents/Model-And-Router-Benchmark .github/workflows
git -C david-share lfs pull --include="Agents/Model-And-Router-Benchmark/**"
cd david-share/Agents/Model-And-Router-Benchmark
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --no-input -r requirements.txt
python -m unittest discover -s tests -v
python scripts/validate_repo.py
```

#### Windows PowerShell

```powershell
git lfs version
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
git -C david-share sparse-checkout set Agents/Model-And-Router-Benchmark .github/workflows
git -C david-share lfs pull --include="Agents/Model-And-Router-Benchmark/**"
Set-Location david-share\Agents\Model-And-Router-Benchmark
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-input -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\validate_repo.py
```

Expected output at the end of both commands:

```text
Ran 18 tests in <elapsed>s

OK
...
PASS: 15/15 repository rules and all executable gates
```

**Done when** `unittest` ends with `OK` and the last line of `validate_repo.py` reads
`PASS: 15/15 repository rules and all executable gates` (see [docs/TESTING.md](docs/TESTING.md) for what each suite checks). The command creates no cloud
resource; delete `.venv` to clean up.

### 2. Optional paid live runs and live console

**Running new measurements** costs money and needs your own Azure deployments. Each
study README carries its own live command. Put the benchmark VM in the same region as
the deployment, or the numbers will describe your network. The live console is
documented in [`live-benchmark-console`](live-benchmark-console/README.md); it binds to
loopback and expects authentication and a reverse proxy in front of it. This repository
publishes no hosted instance, endpoint or credential.

### If a step stops

| You see | Do |
|---|---|
| `cannot expand a Git LFS pointer; run 'git lfs pull' for this project` | Run `git lfs install --local` and `git lfs pull --include="Agents/Model-And-Router-Benchmark/**"` from the repository root, then re-run `python scripts/validate_repo.py`. |
| `optimized Python disables validation semantics` | Run Python without `-O` or `-OO` and unset `PYTHONOPTIMIZE`. |
| `public boundary violations:` | Remove the flagged private identifier, deployed hostname, live endpoint host or password table row before re-running the gate. |
| `reader path drift` or `bilingual numeric-fact drift` or `bilingual link-target drift` | Keep `README.md` and `README-CN.md` aligned on H2 order, tables, fenced code blocks, numeric tokens and normalized links, then re-run `python -m unittest discover -s tests -v`. |
| `The 'openai' package is not installed. Run: pip install -r requirements.txt` | Activate `.venv` and install pinned dependencies with `python -m pip install --no-input -r requirements.txt`. |
| `Missing AZURE_OPENAI_ENDPOINT.` | Required only for optional paid live runs: copy `.env.example`, set `AZURE_OPENAI_ENDPOINT` to your resource endpoint and authenticate via Entra ID. |
