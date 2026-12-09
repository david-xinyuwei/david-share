# Microsoft Foundry Agent Lifecycle: Build, Deploy, Operate, Recover, and Govern at Scale

[![Platform](https://img.shields.io/badge/platform-Microsoft%20Foundry%20%C2%B7%20Build%202026%20BRK241-0078D4)](#purpose)
[![Chapters](https://img.shields.io/badge/chapters-BRK241%20%2B%204%20validated%20studies-0078D4)](#results)
[![Dates](https://img.shields.io/badge/tested-2026--04%20to%202026--09-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-21%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Enterprise agent prototypes are fast to show on a laptop and hard to run in production: teams still have to separate training jobs from serving deployments, govern enterprise tool calls behind one endpoint, recover long-running tasks when a hosted process disappears, and stay within endpoint payload limits. This topic folder combines the Microsoft Build 2026 session [BRK241](https://build.microsoft.com/en-US/sessions/BRK241) lifecycle walkthrough with 4 standalone engineering studies merged into this directory on 2026-12-07 (each keeping its own subfolder, original README, code, dates, and results): [Foundry-Agent-ModelOps-Governance/](Foundry-Agent-ModelOps-Governance/), [Foundry-Hosted-Agent-Toolbox-Demo/](Foundry-Hosted-Agent-Toolbox-Demo/), [Foundry-Long-Running-Agent-Resilience/](Foundry-Long-Running-Agent-Resilience/), and [Foundry-Agent-Service-Image-Size-Limit/](Foundry-Agent-Service-Image-Size-Limit/). Together they answer 5 questions:

1. How does Microsoft Foundry organize the Build, Deploy, and Operate agent lifecycle presented in Build 2026 session BRK241?
2. Does Foundry ModelOps unify the operational plane across training jobs, Managed Compute deployments, legacy Azure ML endpoints, and inference calls, or unify their underlying APIs?
3. Does a Foundry Hosted Agent work end to end with Foundry Toolbox (MCP), Memory, and Skills, and what is the measured warm tool-call latency?
4. When a long-running Hosted Agent process or instance is lost, or when a caller disconnects, steers, or waits for human approval, does the same stored work recover without losing checkpointed output?
5. Why did the Foundry Agent Service project endpoint reject inline base64 images that succeeded on the Azure OpenAI direct endpoint, what was the exact body-size threshold, which workarounds passed, and does the limit still apply?

The answers and measured numbers are under [Results](#results). The full BRK241 walkthrough with all 14 session slides and demo screenshots is in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); offline test coverage and boundaries are in [`docs/TESTING.md`](docs/TESTING.md). To run the offline checks or reproduce any chapter in your own Azure subscription, follow [Steps](#steps).

<img src="images/slide-lifecycle-loop.png" width="900" alt="Microsoft Build 2026 BRK241 Slide 5 showing the continuous AI agent lifecycle loop: Build (Agent Framework, Foundry Toolkit for VS Code, Toolboxes, Voice Live API), Deploy (Hosted Agents, Routines, Teams and M365 Copilot publishing, Agent Identity), and Operate (Tracing, Evaluation, Rubric, Agent Optimizer, Procedural Memory) feeding traces, cost signals, and outcomes back into models, skills, tools, memory, and outcomes.">

What the figure shows: the Build, Deploy, and Operate continuous learning loop from Microsoft Build 2026 session [BRK241](https://build.microsoft.com/en-US/sessions/BRK241) Slide 5 (official Microsoft slide). Traces, cost signals, and outcomes from production runs feed back into models, skills, tools, memory, and outcomes.

Four things to know before you start:

- **Dates and status.** The underlying studies were recorded between `2026-04-16` and `2026-09-03` and merged here on `2026-12-07`, and the image-limit study was retested on `2026-12-09`; statuses reflect those dates (for example, as of Build 2026, Hosted Agents, Toolboxes, Tracing, and Teams publishing were GA soon; Routines, Rubric, Procedural Memory, and Long-Running Agent Resilience were Public Preview; Agent Optimizer was Private Preview).
- **Evidence scope.** BRK241 customer metrics and the on-stage Agent Optimizer score are session-reported figures, not independent benchmarks reproduced here. Chapters 2–5 hold single-environment engineering measurements and public-preview capability evidence, not production SLAs.
- **Git LFS pointers.** 7 chapter data/media files (including `Foundry-Agent-ModelOps-Governance/data/api-surfaces.json` and `Foundry-Agent-Service-Image-Size-Limit/data/*.json`) are tracked via Git LFS; run `git lfs pull` before running chapter scripts that parse those JSON files directly.
- **Chapter boundaries stay intact.** Every merged chapter retains its original files untouched, except a dated retest note at the top of the `Foundry-Agent-Service-Image-Size-Limit/` README pages and the added retest script and log; root offline tests validate structure, Python syntax across all 55 chapter `.py` files, and evidence parity without Azure access.

## Results

5 results, in the order of the work:

1. [Build 2026 BRK241 agent lifecycle architecture](#result-1-build-2026-brk241-agent-lifecycle-architecture): 3 lifecycle phases (`Build`, `Deploy`, `Operate`), 4 platform stack layers, 2 hosted demo agents (`field-ops-agent` and `fibey-coordinator`), and an on-stage Agent Optimizer task-weighted average moving from `0.574` to `0.639` (`+11%`), alongside BRK241 session-reported signals (`80,000` enterprises and digital natives, `33%` faster at AT&T, `12x` faster at BMW, `100+` hours per year at Nasdaq).
2. [ModelOps operational plane vs specialized APIs](#result-2-modelops-operational-plane-vs-specialized-apis): 4 distinct API surfaces across at least 3 SDK families verified on `2026-06-07` across 4 Build 2026 sessions (`BRK232`, `DEM320`, `BRK230`, `BRK234`), yielding `unified_context_specialized_operations`.
3. [Hosted Agent with Toolbox, Memory, and Skills](#result-3-hosted-agent-with-toolbox-memory-and-skills): 6-step lifecycle UI and 3 MCP Toolbox tools tested on `2026-05-09` in `eastus2`; warm non-streaming latency across 3 iterations averaged `8.9 s` (p50 `9.6 s`, p95 `10.8 s`) for Toolbox `code_interpreter` vs `18.1 s` (p50 `16.4 s`, p95 `23.6 s`) for Responses API `direct_web_search`, with `2/2` quick-evaluation pass rate and `51.7 s` for 1024×1024 `gpt-image-1` generation (`2,680,868` base64 chars).
4. [Long-running Hosted Agent interruption recovery](#result-4-long-running-hosted-agent-interruption-recovery): 8 of 8 measured process- and instance-loss recovery scenarios passed inside the 13-row fault matrix (`11` PASS, `2` NOT_VERIFIED) on `2026-08-26` and `2026-09-02`; the 12-section Azure Translator S1 job recovered in `1.415 s` locally (`41.556 s` total) and finished in `89.199 s` on Foundry Hosted Agent Version 7 (`49.555 s` bounded observation window), while 30-section steering (`73.868 s`) and human-approval recovery (`75.249 s`) both reached `completed`.
5. [Inline base64 image size limit on Foundry Agent Service](#result-5-inline-base64-image-size-limit-on-foundry-agent-service): binary search on `2026-04-16` pinned the project endpoint cutoff between `65,661` B (`64.1` KB, last PASS) and `65,725` B (`64.2` KB, first FAIL with HTTP `400 invalid_payload`), corresponding to roughly `48` KB original image size; Agent Service passed `2/9` inline base64 images vs `9/9` on Azure OpenAI direct (up to `2,660` KB body), while `file_id` upload via `/openai/v1/files` passed `8/8` (`72` KB to `7.9` MB). A retest on `2026-12-09` passed `11/11` on both endpoints with request bodies from `66` KB to `3,278` KB, so the limit no longer reproduces.

Where they come from: Result 1 comes from Build 2026 session [BRK241](https://build.microsoft.com/en-US/sessions/BRK241) and its full notes in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (first committed `2026-06-15`). Result 2 comes from [`Foundry-Agent-ModelOps-Governance/README.md`](Foundry-Agent-ModelOps-Governance/README.md) (facts verified `2026-06-07`). Result 3 comes from live `eastus2` tests on `2026-05-09` recorded in [`Foundry-Hosted-Agent-Toolbox-Demo/README.md`](Foundry-Hosted-Agent-Toolbox-Demo/README.md). Result 4 comes from owned-agent runs on `2026-08-26` and `2026-09-02` in [`Foundry-Long-Running-Agent-Resilience/README.md`](Foundry-Long-Running-Agent-Resilience/README.md), [`scenario-matrix.json`](Foundry-Long-Running-Agent-Resilience/evidence/scenario-matrix.json), and [`owned-hosted-agent-live-translation-trace.txt`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live-translation-trace.txt). Result 5 comes from `2026-04-16` endpoint comparison tests in [`Foundry-Agent-Service-Image-Size-Limit/README.md`](Foundry-Agent-Service-Image-Size-Limit/README.md) and [`test_agent_service_image.py`](Foundry-Agent-Service-Image-Size-Limit/scripts/test_agent_service_image.py). Offline verification rules are in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Build 2026 BRK241 agent lifecycle architecture

BRK241 maps production agent engineering onto 3 phases across 4 platform layers (`Human + Agent Collaboration`, `Agent Runtime`, `Intelligence`, and `Trust + Security`), demonstrated with 2 hosted agents (`field-ops-agent` and `fibey-coordinator`) responding to a fiber outage.

| Phase | Key Capabilities Shown in BRK241 | Status as of Build 2026 |
|---|---|---|
| Build | Microsoft Agent Framework, Coding agent SDK integrations, Foundry Toolkit for VS Code, Toolboxes (Tool Search + Guardrails), Voice Live API | Stable Release / GA / GA soon (Toolboxes) |
| Deploy | Hosted Agents (isolated sandbox, sub-second cold start, scale-to-zero), Durable Task Scheduler demo pattern, Routines, Teams / M365 Copilot publishing, Entra Agent ID | GA soon / Public Preview (Routines, autopilot publishing) |
| Operate | OpenTelemetry Tracing and Evaluation (`azd ai agent eval init`), Rubric custom scoring, Agent Optimizer (`azd ai agent optimize`), Procedural Memory | GA soon (Tracing/Eval) / Public Preview (Rubric, Memory) / Private Preview (Agent Optimizer) |

On stage, Agent Optimizer generated 4 candidates and raised task-weighted average from `0.574` to `0.639` (`+11%`, screenshot in [`docs/EXPLANATION.md`](docs/EXPLANATION.md)); the screenshot omits scenario count, so it is a stage demo signal rather than an independent benchmark. BRK241 Slides 16 and 19 also report Iberdrola (`14` countries), AT&T (`33%` faster), BMW (`12x` faster), Nasdaq (`100+` hours per year), and `80,000` enterprises and digital natives on Azure AI Foundry—all session-reported figures, not measured locally.

### Result 2: ModelOps operational plane vs specialized APIs

Foundry unifies tenant identity, project context, endpoint experience, Azure Monitor observability, and Azure billing, while training jobs, Managed Compute deployments, legacy AML endpoints, and inference calls remain 4 distinct API operations across at least 3 SDK families (verified `2026-06-07` in [`Foundry-Agent-ModelOps-Governance/README.md`](Foundry-Agent-ModelOps-Governance/README.md)):

| Path | Package & Client | Resource or Endpoint | Role |
|---|---|---|---|
| Foundry project training job (BRK232) | `azure-ai-projects`, `AIProjectClient`, `CommandJob` | `https://<account>.services.ai.azure.com/api/projects/<project>/jobs/<job>` | SFT/RFT/Ray post-training loop |
| Foundry Managed Compute (DEM320) | `azure.mgmt.cognitiveservices`, `managed_compute_deployments` | `Microsoft.CognitiveServices/accounts/managedComputeDeployments` | Model + template + accelerator deployment |
| Legacy AML online endpoint | `azure-ai-ml`, `MLClient`, `ManagedOnlineDeployment` | `Microsoft.MachineLearningServices/workspaces/.../onlineEndpoints` | VM-SKU deployment (`instance_type`, `instance_count`) |
| Unified post-deployment inference | OpenAI-compatible SDK / `AIProjectClient.get_openai_client()` | `https://<account>.services.ai.azure.com/openai/v1` | Shared application inference surface |

Cross-session triangulation (`BRK232`, `DEM320`, `BRK230`, `BRK234`) confirms that `computeId` in training vs Managed Compute does not make them one lifecycle operation. This chapter covers operational governance (identity, monitoring, billing, lifecycle), not a compliance or audit assessment.

### Result 3: Hosted Agent with Toolbox, Memory, and Skills

Tested live on `2026-05-09` in `eastus2` (`gpt-4-1-mini`, `agent-tools`, `hosted-agent-toolbox-demo` v2 in a `0.25` CPU / `0.5Gi` MicroVM sandbox on port `8088` with a `15`-minute idle timeout; details in [`Foundry-Hosted-Agent-Toolbox-Demo/README.md`](Foundry-Hosted-Agent-Toolbox-Demo/README.md)):

| Path (3 warm iterations, no streaming) | Mean | p50 | p95 | Max |
|---|---:|---:|---:|---:|
| `code_interpreter` via Toolbox MCP | `8.9 s` | `9.6 s` | `10.8 s` | `10.9 s` |
| `direct_web_search` via Responses API | `18.1 s` | `16.4 s` | `23.6 s` | `24.4 s` |

Key verified facts and limits:

- **6-step lifecycle UI and 3 MCP Toolbox tools.** `code_interpreter` (`9.3 s` single Fibonacci demo, `55` sum-of-squares smoke test) and `file_search` (`7.5 s` vector-store retrieval) passed end to end through Toolbox MCP (`50-150 ms` hop overhead). Toolbox `web_search` listed via MCP `tools/list` but hit preview runtime `DeploymentNotFound` in some projects, so runtime web grounding uses `direct_web_search` (`12.4 s` single demo; Bing grounding `13-24 s`).
- **Extensions and probes.** Edge-cloud JSON handoff computed mean CO2 `699 ppm` across `24` hourly readings (`3` sensors); custom FastMCP server on `:9100` served `2` tools; opt-in `gpt-image-1` 1024×1024 generation took `51.7 s` (`2,680,868` base64 chars); live probes returned HTTP `200` on `/api/agent-health`, `2/2` pass rate on `/api/evaluation/run`, and HTTP `403` when calling `/api/image` without `direct_image_generate` enabled.
- **Limits.** Voice transcription, Foundry Memory retrieval, and Application Insights ingestion lag were implemented behind optional env vars and were not latency-benchmarked; Hosted Agents, Toolbox (`Foundry-Features: Toolboxes=V1Preview`), and Memory are preview features.

### Result 4: Long-running Hosted Agent interruption recovery

Tested on `2026-08-26` and `2026-09-02` using deterministic Azure Translator S1 `v3.0` workloads (`deployments: []`, no LLM sampling) so SHA-256 hashes prove exact checkpoint continuity across process loss ([`Foundry-Long-Running-Agent-Resilience/README.md`](Foundry-Long-Running-Agent-Resilience/README.md), [`scenario-matrix.json`](Foundry-Long-Running-Agent-Resilience/evidence/scenario-matrix.json)). All `8` of `8` measured process- and instance-loss recovery scenarios passed inside the `13`-row fault matrix (`11` `PASS` total including observer restart, safe Version 9 control run in `22.862 s`, and corrupted-output rejection; `2` `NOT_VERIFIED`: Windows graceful shutdown and steer-then-crash order). All `15` executable rules (`RUN-001`–`RUN-015`) passed and all `41` evidence files match their SHA-256 manifest.

| Scenario (12- or 30-section Translator S1) | Runtime & Version | Interruption | Measured Window or Recovery | Total |
|---|---|---|---|---:|
| Real S1 local process loss (12 sections) | Python `3.13`, local AgentServer | `os._exit(86)` after section 4 | `1.415 s` down to recovered (`25.936 s` to handler done) | `41.556 s` |
| Real S1 Foundry hosted process loss (12 sections) | Foundry Hosted Agent Version 7 | Guarded `os._exit(86)` after section 4 | `49.555 s` bounded poll gap (`16.511 s` recovered to done) | `89.199 s` |
| Fast .NET process loss | `.NET 8.0`, local AgentServer | `Environment.Exit(86)` after checkpoint | `0.606 s` down to recovered (`3.917 s` to done) | `6.745 s` |
| Steering after recovery (30 sections) | Foundry Hosted Agent Version 9 | `os._exit(86)` after section 10, then steer to `zh-Hant` | `25.304 s` stream close to recovered; original `14`, steered `30` | `73.868 s` |
| Approval gate surviving instance loss (30 sections) | Foundry Hosted Agent Version 4 (Invocations) | `os._exit(86)` while 10-section sample `awaiting_review` | `36.121 s` fault to replacement (`2.004 s` locally, `52.411 s` total) | `75.249 s` |

Limits: single-trial public-preview capability evidence, not an SLA. Recovery is at-least-once (irreversible external writes still require idempotency keys). In hosted runs, the previous container log was not retained, so the `49.555 s`, `25.304 s`, and `36.121 s` figures are bounded observation windows rather than exact process-down durations. Steer-then-crash order stays `NOT_VERIFIED` on `azure-ai-agentserver-core` 2.0.0 and 2.1.0.

### Result 5: Inline base64 image size limit on Foundry Agent Service

Tested on `2026-04-16` ([`Foundry-Agent-Service-Image-Size-Limit/README.md`](Foundry-Agent-Service-Image-Size-Limit/README.md), tracked in [GitHub #46305](https://github.com/Azure/azure-sdk-for-python/issues/46305)): the Foundry Agent Service project endpoint (`*.services.ai.azure.com`) rejected inline base64 images over `~64 KB` JSON request body (`HTTP 400 invalid_payload: "The provided data does not match the expected schema"`), while the Azure OpenAI direct endpoint (`*.openai.azure.com`) accepted them. Base64 expands raw bytes by `4/3` plus `~220` bytes of JSON overhead, yielding an effective `~48 KB` original image limit.

**Retest on `2026-12-09`: the limit no longer reproduces.** With the same images and request body ([`retest_inline_image.py`](Foundry-Agent-Service-Image-Size-Limit/scripts/retest_inline_image.py), `gpt-4o-mini` in Sweden Central, a Microsoft Entra token instead of an API key), request bodies from `66` KB to `3,278` KB passed `11/11` on the project endpoint and `11/11` on the Azure OpenAI endpoint ([`retest-20261209.txt`](Foundry-Agent-Service-Image-Size-Limit/data/retest-20261209.txt)). In [GitHub #46305](https://github.com/Azure/azure-sdk-for-python/issues/46305) the reporter confirmed a service-side fix on `2026-04-24`, and one user reported the error again on `2026-07-30`. The table below is the `2026-04-16` record.

| Path or Test | Tested Range | Result | Source |
|---|---|---|---|
| Binary search on Agent Service project endpoint | `65,533` B to `66,557` B JSON body | `65,661` B (`64.1` KB) last PASS; `65,725` B (`64.2` KB) first FAIL (`400 invalid_payload`) | `find_threshold.py` / chapter README |
| Inline base64 comparison (9 image sizes) | `3` KB–`1,995` KB image (`4` KB–`2,660` KB body) | Agent Service `2/9` PASS (`3` KB, `22` KB); Azure OpenAI direct `9/9` PASS | `test_agent_service_image.py` / chapter README |
| Text-only body and `detail` control | `500` KB text-only body; `detail=auto/low` | `500` KB text-only PASS; `detail` has no effect on body rejection | Chapter README |
| Workaround 1 (`file_id` via `/openai/v1/files`) & Workaround 2 (client resize) | `72` KB–`7.9` MB (6 synthetic + `238` KB & `220` KB real photos); `500` KB resize (`max_body_kb=60`) | `file_id` `8/8` PASS (inline control `5/5` FAIL); resized image PASS | `verify_resize_workaround.py` / chapter README |

Note on source tables: the untouched chapter README summary row states `up to 2.2MB request body` for Azure OpenAI direct while its 9-row table records `2,660 KB` (`~2.60 MB`) as the largest passing body; both raw data JSONs are stored via Git LFS in this worktree.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine, Python standard library only (measured with Python `3.13`) | under 1 second for the 21 tests (3 runs on `2026-12-08`) | no Azure charge |
| BRK241 sample deployment (step 2) | not run in this folder; the sample deploys to your Azure subscription with `azd` | not recorded | no VM size recorded |
| ModelOps API-surface check (step 3) | your machine; the script reads `data/api-surfaces.json` | not recorded | no Azure charge |
| Toolbox Demo: Hosted Agent `hosted-agent-toolbox-demo` v2 | Foundry Hosted Agent in a `0.25` CPU / `0.5Gi` MicroVM sandbox, `eastus2` | deployment not recorded; one `POST /responses` in the Application Insights log took `7719 ms` | no VM size recorded; the sandbox is billed for active sessions, no price recorded |
| Toolbox Demo: live requests and latency runs (step 4), `2026-05-09` | `eastus2` Foundry project with `gpt-4-1-mini`; the latency runs used the local hosted agent (`main.py`, port `8088`) | per request: `code_interpreter` mean `8.9 s` and `direct_web_search` mean `18.1 s` (3 iterations each); single demos `9.3 s`, `7.5 s` and `12.4 s`; one `gpt-image-1` image in `51.7 s` | no VM size recorded; model calls are billed, no token price recorded |
| Long-Running Resilience: local recovery runs (step 5), `2026-08-26` and `2026-09-02` | your machine, local AgentServer (Python `3.13`, `.NET 8.0`); the translation runs call Azure Translator S1 | `41.556 s` for the 12-section S1 run, `52.411 s` for the 30-section approval run, `6.745 s` for the .NET run | Translator S1 calls are billed, no price recorded; the .NET run calls no Azure service (no Azure charge) |
| Long-Running Resilience: Foundry Hosted Agent runs, `2026-08-26` and `2026-09-02` | Foundry Hosted Agents with Azure Translator S1: `lra-evidence-agent` Versions 7 and 9 (`0.5` vCPU / `1Gi`), the steering Agent Version 9 and the approval Agent Version 4 (`1` vCPU / `2Gi` each) | `89.199 s` (Version 7, process loss), `22.862 s` (Version 9, no fault), `73.868 s` (steering), `75.249 s` (approval); deployment not recorded | no VM size recorded; Hosted Agent sessions and Translator S1 calls are billed, no price recorded |
| Image Size Limit tests (step 6), `2026-04-16` | your machine, calling the Agent Service project endpoint and the Azure OpenAI direct endpoint with `gpt-4o-mini` | not recorded | no VM size recorded; model calls are billed, no token price recorded |
| Image Size Limit retest (step 6), `2026-12-09` | your machine, calling the project endpoint and the Azure OpenAI endpoint of one Foundry resource in Sweden Central with `gpt-4o-mini` | 1 min 45 s for the 22 requests (`01:49:16` to `01:51:01` UTC) | no VM size recorded; model calls are billed, no token price recorded |

Where these come from: the offline-test time is from 3 runs of `python -m unittest discover -s tests` on `2026-12-08`; unittest reported `0.167 s` to `0.179 s` per run. The Toolbox Demo times are from the "5. Verification Results" and "Measured Latency" sections and the MicroVM log excerpt in [`Foundry-Hosted-Agent-Toolbox-Demo/README.md`](Foundry-Hosted-Agent-Toolbox-Demo/README.md). The Long-Running Resilience times are the run totals in [`owned-hosted-agent-translation-local.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-translation-local.json), [`owned-approval-local.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-approval-local.json), [`owned-hosted-agent-dotnet.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-dotnet.json), [`owned-hosted-agent-live-translation.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live-translation.json), [`owned-hosted-agent-live.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live.json), [`owned-steering-live.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-steering-live.json) and [`owned-approval-live.json`](Foundry-Long-Running-Agent-Resilience/evidence/owned-approval-live.json); the container sizes come from each Agent's `azure.yaml`. The Image Size Limit date and model come from [`test_agent_service_image.py`](Foundry-Agent-Service-Image-Size-Limit/scripts/test_agent_service_image.py), and the retest time from [`retest-20261209.txt`](Foundry-Agent-Service-Image-Size-Limit/data/retest-20261209.txt). No stage records an Azure VM size, so no price from the Azure Retail Prices API (Linux pay-as-you-go, read `2026-12-08`) applies; Foundry Hosted Agent sessions, Azure Translator S1 calls and model calls are billed, and no file in this folder records their price. The figures leave out storage, network, the container registry, Application Insights ingestion, idle time and the deployment steps, which no file records.

## Steps

Start with the root offline tests, then enter whichever chapter matches the scenario you want to reproduce.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse checkout this folder and run the 21 root offline tests | `git clone --filter=blob:none --sparse ...` and `python -m unittest discover -s tests -v` | under 2 seconds (tests only, [measured](docs/TESTING.md#root-offline-tests)) |
| 2 | your machine + Azure | reproduce the BRK241 `field-ops-agent` and `fibey-coordinator` sample repo | `git clone https://github.com/microsoft/Build26-BRK241-...` then `azd provision` and `azd deploy` | not recorded |
| 3 | your machine | pull Git LFS data and validate the 4 ModelOps API surfaces | `git lfs pull` then `python scripts/validate_api_surface.py --check` | not recorded |
| 4 | your machine + Azure | run Toolbox Demo static check and live smoke test | `python scripts/repo_check.py` then `python scripts/smoke_test.py` | static: under 1 second ([measured](docs/TESTING.md#the-checks)); live: not recorded |
| 5 | your machine + Azure | run local Translator S1 process-loss recovery and chapter validation | `python hosted-agent\run_local_recovery.py ...` and `python scripts\validate_repo.py` | local S1 run: `41.556 s` (evidence) |
| 6 | your machine + Azure | reproduce inline base64 cutoff and verify resize / `file_id` workarounds | `python scripts/test_agent_service_image.py`, `find_threshold.py`, `verify_resize_workaround.py`, `retest_inline_image.py` | retest: 1 min 45 s |

Prerequisites:

- **Offline checks (Step 1).** Python `3.11+` standard library only; no Azure subscription, network call, or pip install.
- **Git LFS (Steps 3 and 6 raw JSON).** Install Git LFS and run `git lfs pull` if you want to read or validate the 7 LFS-backed JSON/MP4 chapter files locally.
- **Azure & Foundry tooling (Steps 2, 4, 5, 6).** An Azure subscription with Microsoft Foundry access, Azure CLI (`az login`), and for hosted deployments `azd` (`v1.24+` for BRK241, `1.27.1+` for Long-Running Resilience) plus Python `3.11+` / `3.12+` / `3.13` as pinned by each chapter's `requirements.txt`.
- **Roles and keys.** `Azure AI User` on the Foundry project (Toolbox Demo), `Foundry Project Manager` + `Cognitive Services User` on an Azure Translator S1 resource (Long-Running Resilience), and `FOUNDRY_KEY` + `AOAI_KEY` environment variables (Image Size Limit; `retest_inline_image.py` also accepts a Microsoft Entra token from `az login`).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Agent-Lifecycle-Build-Deploy-Operate
cd Agents/Foundry-Agent-Lifecycle-Build-Deploy-Operate

python -m unittest discover -s tests -v
```

Expected output (no Azure sign-in required):

```text
Ran 21 tests in <n>s

OK
```

### 2. Deploy the BRK241 sample agents

From [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (requires `azd` v1.24+, `azd extension install azure.ai.agents`, and Python 3.12+):

```bash
git clone https://github.com/microsoft/Build26-BRK241-from-prototype-to-production-build-and-run-agents-at-scale.git
cd Build26-BRK241-from-prototype-to-production-build-and-run-agents-at-scale
azd provision
azd deploy
```

Tear down resources with `azd down` when finished.

### 3. Validate the ModelOps API-surface matrix

From [`Foundry-Agent-ModelOps-Governance/README.md`](Foundry-Agent-ModelOps-Governance/README.md) (after `git lfs pull` hydrates `data/api-surfaces.json`):

```bash
cd Foundry-Agent-ModelOps-Governance
python scripts/validate_api_surface.py --check
python scripts/validate_api_surface.py --format markdown
```

Expected output:

```text
Validated 4 API surfaces.
Governance-plane conclusion: unified_context_specialized_operations
```

### 4. Check and smoke-test the Hosted Agent + Toolbox demo

From [`Foundry-Hosted-Agent-Toolbox-Demo/README.md`](Foundry-Hosted-Agent-Toolbox-Demo/README.md) (copy `.env.example` to `.env` and fill your Foundry project endpoint and deployment name before running `smoke_test.py`):

```bash
cd Foundry-Hosted-Agent-Toolbox-Demo
python scripts/repo_check.py
pip install -r requirements.txt
python scripts/smoke_test.py
```

Expected markers from `smoke_test.py`:

```text
WEB_RESULT_START
...
WEB_RESULT_END
CODE_RESULT_START
The sum of the squares of the integers from 1 to 5 is 55.
CODE_RESULT_END
```

### 5. Run Long-Running Agent process-loss recovery and chapter checks

From [`Foundry-Long-Running-Agent-Resilience/README.md`](Foundry-Long-Running-Agent-Resilience/README.md) (requires Azure CLI login and an Azure Translator S1 resource with `Cognitive Services User`):

```powershell
Set-Location Foundry-Long-Running-Agent-Resilience
python -m pip install --no-input -r hosted-agent\src\lra-evidence-agent\requirements.txt
python hosted-agent\run_local_recovery.py --workload translator_batch --crash-after-stage 3 --stage-delay-ms 1000 --report .demo-state\translation-recovery.json --log-report .demo-state\translation-events.jsonl
python -m unittest discover -s tests -v
python scripts\validate_repo.py
```

Install `demo-portal\requirements.txt` before running `Foundry-Long-Running-Agent-Resilience/tests` so `test_demo_portal.py` can import `fastapi`.

### 6. Reproduce the inline base64 image limit and workarounds

From [`Foundry-Agent-Service-Image-Size-Limit/README.md`](Foundry-Agent-Service-Image-Size-Limit/README.md) (set `FOUNDRY_KEY`, `AOAI_KEY`, `AGENT_SVC_BASE`, and `AOAI_BASE` first):

```bash
cd Foundry-Agent-Service-Image-Size-Limit
pip install azure-ai-projects azure-identity Pillow
python scripts/test_agent_service_image.py
python scripts/find_threshold.py
python scripts/verify_resize_workaround.py
python scripts/retest_inline_image.py
```

### If a step stops

| You see | Do |
|---|---|
| `JSONDecodeError` running `Foundry-Agent-ModelOps-Governance/scripts/validate_api_surface.py` | run `git lfs pull` so `data/api-surfaces.json` is replaced with the actual JSON bytes instead of the LFS pointer |
| `401 Unauthorized` from Toolbox MCP | run `az account show` and `az account set --subscription <subscription-id>`, confirm `Azure AI User` RBAC on the Foundry project, set `AZURE_AUTH_MODE=cli`, and keep header `Foundry-Features: Toolboxes=V1Preview` |
| `DeploymentNotFound` when invoking Toolbox `web_search` | keep `ENABLE_DIRECT_WEB_SEARCH=true` so runtime web search uses `direct_web_search` via the Responses API |
| `Multiple tools without identifiers` or rejected empty `vector_store_ids` in Toolbox Demo | pass a stable `name` for every built-in tool and set `VECTOR_STORE_ID` or `FILE_SEARCH_VECTOR_STORE_IDS` before creating `file_search` |
| Port `8088` already in use when starting `Foundry-Hosted-Agent-Toolbox-Demo/main.py` | start on another port: `PORT=8090 python main.py` and pass `--base-url http://localhost:8090` to `scripts/http_smoke_test.py` |
| `ModuleNotFoundError: No module named 'fastapi'` in `Foundry-Long-Running-Agent-Resilience/tests` | run root offline tests (`python -m unittest discover -s tests`) which need only the Python standard library, or install `Foundry-Long-Running-Agent-Resilience/demo-portal/requirements.txt` |
| Steer-then-crash test stays `in_progress` in `Foundry-Long-Running-Agent-Resilience` | known preview boundary in `azure-ai-agentserver-core` 2.0.0 and 2.1.0 (`evidence/steering-order-boundary.json`); only crash, recover, then steer is verified |
| `ERROR: Set FOUNDRY_KEY and AOAI_KEY env vars` in Image Size Limit scripts | export both `FOUNDRY_KEY` and `AOAI_KEY` (plus `AGENT_SVC_BASE` / `AOAI_BASE`) before running |
| `400 invalid_payload: "The provided data does not match the expected schema"` on `/responses` (seen on `2026-04-16`, not reproduced on `2026-12-09`) | upload the image with `POST /openai/v1/files` (`purpose="assistants"`) and pass `file_id`, or resize below `~48 KB` raw image (`max_body_kb=60`) before base64 encoding |
