# Azure Agent Skills In Action: 63 Live Azure MCP Tools and 61 Verified Skills

[![MCP Tools](https://img.shields.io/badge/Azure%20MCP%20tools-63%20probed%20%C2%B7%2045%20executed-0078D4)](#result-2-45-of-63-azure-mcp-top-level-tools-executed-live-in-64-seconds)
[![Skills Verified](https://img.shields.io/badge/skills%20verified-61%20across%205%20languages-0078D4)](#result-4-61-verified-skills-produced-concrete-artifacts-across-core-foundry-and-5-sdk-languages)
[![Live Run](https://img.shields.io/badge/live%20run-2026--05--12-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-18%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

An Agent Skill is a `SKILL.md` file (routing `description`, execution instructions, and grounding references) defined by the [Agent Skills specification](https://agentskills.io/specification) to turn a generic coding agent into a task-specific operator. Instead of repeating official READMEs, this evaluation uses Azure and Microsoft's 3 related skills repositories — [microsoft/azure-skills](https://github.com/microsoft/azure-skills) (`v1.1.39`), [microsoft/skills](https://github.com/microsoft/skills), and [MicrosoftDocs/Agent-Skills](https://github.com/MicrosoftDocs/Agent-Skills) — as a live test bed to answer 5 questions:

1. How are Microsoft's 3 skills repositories scoped, and how many top-level tools does `@azure/mcp@latest` actually expose?
2. When all top-level Azure MCP tools are probed safely against a real subscription, how many execute live and where do the rest stop?
3. How does direct JSON-RPC execution differ from `SKILL.md` tool names, and where do skills beat plain `az` CLI?
4. What concrete artifacts do skills produce beyond Azure resource management across Core, Foundry, and 5 SDK languages?
5. When does the `azure-prepare -> azure-validate -> azure-deploy` gate apply, and how do Foundry source-code deploy and APM handle lifecycle management?

The answers are under [Results](#results). The full 2026-05-12 walkthrough, complete 26-skill and 174-skill inventories, APM deep dive, and inline skill outputs are in [`docs/RESULTS.md`](docs/RESULTS.md). What the offline tests check is in [`docs/TESTING.md`](docs/TESTING.md). To run the offline tests or repeat the Azure MCP evaluation in your own subscription, follow the [Steps](#steps).

<img src="images/architecture-overview.png" width="900" alt="Three-layer architecture diagram: top layer is AI Coding Agent (Copilot, Claude, Codex); middle layer splits into Skills Layer (SKILL.md and references, how to work) alongside Azure MCP Server (63 top-level tools and sub-commands, tools to act); bottom layer is live Azure services (Compute, Storage, AI Foundry, AKS, Cosmos DB, Key Vault, Entra ID, Monitor, Networking). Bottom flow arrow: User Prompt to Match Skill, Load SKILL.md, Invoke MCP, and Live Azure.">

What the figure shows: an original explanatory diagram created with `images/generate_diagrams_v2.py`. The coding agent matches a prompt against a skill's `description`, loads its `SKILL.md` instructions, and calls the Azure MCP Server to act against live Azure services. Note that the static PNG still prints an earlier 5-repo snapshot count (`179 Skills`), while the 2026-05-11 to 2026-05-13 repository counts reported below are 26 (`microsoft/azure-skills` v1.1.39), 174 (`microsoft/skills`), and 193 (`MicrosoftDocs/Agent-Skills`).

4 things to know before you start:

- **Dates and versions.** Source repositories were checked on 2026-05-11 to 2026-05-13 (`microsoft/azure-skills` `v1.1.39`); the 63-tool live Azure MCP run executed on 2026-05-12 on Ubuntu 24.04 (`Node.js v22.22.2`, `npx 10.9.7`, `@azure/mcp@latest`, unpinned); the Foundry Source Code Deploy reference was checked on 2026-05-28.
- **Preview status as of 2026-05-28.** Foundry Source Code Deploy (`CodeAgents=V1Preview,HostedAgents=V1Preview`), Foundry Toolboxes (`Toolboxes=V1Preview`), Foundry Memory, Foundry Managed Skills, Foundry IQ Knowledge Bases, Entra Agent ID (Microsoft Graph `/beta`), and most Azure Rust SDK crates were preview features as of 2026-05-28.
- **Redaction and local script setup.** On 2026-12-07 subscription IDs, tenant IDs, object GUIDs, and resource names in `evaluation/results/` were replaced with placeholders such as `YOUR-SUBSCRIPTION-ID` and `<redacted-guid>`. In `scripts/run_full_value_evaluation.js`, `const SUB = 'YOUR-SUBSCRIPTION-ID'` must be replaced with your own subscription ID before a live run (`scripts/test_mcp_execute_all.js` reads `process.env.SUB`).
- **Scope of the 61 verified skills.** The 61 skills cover live deliverables (12 Core skills, 11 Foundry sub-skills, and runnable code modules) plus cross-language SDK port verifications across 5 languages; items marked `APPLICABLE-NOT-USED` or `APPLICABLE-FOR-PORT` are recorded explicitly in [`skill-demos/`](skill-demos/) and [`docs/RESULTS.md`](docs/RESULTS.md).

## Results

5 results, in the order of the work:

1. [Three repositories have separate scopes, and Azure MCP exposes 63 top-level tools](#result-1-three-repositories-have-separate-scopes-and-azure-mcp-exposes-63-top-level-tools): 26 skills in `microsoft/azure-skills` (`31` `SKILL.md` files, `613` total files), 174 in `microsoft/skills`, 193 in `MicrosoftDocs/Agent-Skills`, and 63 top-level tools in `@azure/mcp@latest` `tools/list` from 1 `.mcp.json` server entry.
2. [45 of 63 Azure MCP top-level tools executed live in 64 seconds](#result-2-45-of-63-azure-mcp-top-level-tools-executed-live-in-64-seconds): 45 `EXECUTED`, 9 `SCHEMA_VERIFIED`, 5 `TOOL_ERROR`, 2 `BLOCKED_UNSAFE`, and 2 `FAILED` (54 of 63 executed or schema-verified).
3. [Composite tools require a 2-step learn-then-execute call, and skills beat raw CLI on complex APIs](#result-3-composite-tools-require-a-2-step-learn-then-execute-call-and-skills-beat-raw-cli-on-complex-apis): `quota_usage_check` returned 18,634 chars in 3,541 ms where manual `az rest` returned HTTP 400, and `extension_cli_generate` generated `az vm list --query` in 5,093 ms.
4. [61 verified skills produced concrete artifacts across Core, Foundry, and 5 SDK languages](#result-4-61-verified-skills-produced-concrete-artifacts-across-core-foundry-and-5-sdk-languages): 12 Core + 11 Foundry sub-skills + 38 SDK skills, including a 14-slide Learn-sourced PPTX, a 126 s dual-voice WAV podcast, a 5-tool read-only FastMCP server, and a 5.7/10 UI audit.
5. [Deployment gates apply only to resource changes, while Foundry source deploy and APM manage lifecycle](#result-5-deployment-gates-apply-only-to-resource-changes-while-foundry-source-deploy-and-apm-manage-lifecycle): `azure-prepare` (164 files) -> `azure-validate` (17 files) -> `azure-deploy` (41 files) gates resource changes; Foundry source deploy builds from a `.zip` in about 2 minutes; APM orchestrates 9 slash commands and 15 knowledge skills across 8 clients.

Where they come from: all live MCP measurements come from the 2026-05-12 evaluation (`2026-05-12T04:55:54.769Z` to `2026-05-12T04:56:58.750Z`) run on an Ubuntu 24.04 Azure VM against a subscription with Owner permission (30+ resource groups, 8 VMs, 19 Cognitive Services accounts, 20 Log Analytics workspaces, 10 Storage accounts, and 8 ML workspaces). Raw outputs are saved in [`evaluation/results/full_value_evaluation.json`](evaluation/results/full_value_evaluation.json), [`evaluation/results/full_value_matrix.csv`](evaluation/results/full_value_matrix.csv), [`evaluation/results/full_value_summary.md`](evaluation/results/full_value_summary.md), [`evaluation/results/mcp_test_results.txt`](evaluation/results/mcp_test_results.txt), [`evaluation/results/mcp_comparison_output.txt`](evaluation/results/mcp_comparison_output.txt), and [`evaluation/cli_baseline/`](evaluation/cli_baseline/). Complete narrative, inventories, and per-skill prompts are in [`docs/RESULTS.md`](docs/RESULTS.md); deliverables live under [`skill-demos/`](skill-demos/) and [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx); offline verification rules are in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Three repositories have separate scopes, and Azure MCP exposes 63 top-level tools

| Repository | Scope checked (2026-05-11 to 2026-05-13) | Count | Boundary |
|---|---|---|---|
| [MicrosoftDocs/Agent-Skills](https://github.com/MicrosoftDocs/Agent-Skills) | Azure Learn documentation compiled into pre-built skills across 19 categories | 193 Azure skills | Not a general Office or M365 document-editing catalog |
| [microsoft/azure-skills](https://github.com/microsoft/azure-skills) (`v1.1.39`) | Canonical Azure operational plugin, Azure MCP Server, and Foundry entry point | 26 top-level skills (31 `SKILL.md`, 613 files) | Resource operations and deployment guardrails only |
| [microsoft/skills](https://github.com/microsoft/skills) | Monorepo carrying synced `azure-skills`, Core, Foundry, `deep-wiki` (13 commands, 3 agents, 10 skills), and 5-language SDK skills | 174 skills (10 Core, 11 Foundry, 39 Python, 29 .NET, 25 TypeScript, 26 Java, 7 Rust) | Broader coding-agent skills monorepo |

Although the `microsoft/azure-skills` README describes "200+ structured tools across 40+ Azure services", calling `tools/list` on `@azure/mcp@latest` on 2026-05-12 returned **63 top-level tools**. Most top-level tools are composite gateways whose sub-commands are discovered via `{"command": "learn"}`: `foundry learn` returned 51,578 chars of sub-command schemas, and `compute learn` returned 42 KB. In addition, `.mcp.json` configures only 1 server (`azure` running `npx -y @azure/mcp@latest server start`); "Foundry MCP" is exposed through the `foundry` tool inside that same server. Full inventory and `.mcp.json` check: [`docs/RESULTS.md`](docs/RESULTS.md).

### Result 2: 45 of 63 Azure MCP top-level tools executed live in 64 seconds

Running [`scripts/run_full_value_evaluation.js`](scripts/run_full_value_evaluation.js) on 2026-05-12 probed all 63 top-level tools in 64 seconds (`63.981 s`):

| Final status | Tool count | Meaning in the 2026-05-12 evaluation |
|---|---:|---|
| `EXECUTED` | 45 | Safe read-only command returned live Azure data, an empty live list, or structured guidance |
| `SCHEMA_VERIFIED` | 9 | Valid command schema returned via `learn`, but execution required a resource instance not present in the test harness (`keyvault`, `servicebus`, `servicefabric`, `speech`, `foundryextensions`, `confidentialledger`, `datadog`, `mysql`, `deploy`) |
| `TOOL_ERROR` | 5 | Callable tool returned a service or prerequisite error (`foundry`, `applens`, `loadtesting`, `marketplace`, `extension_azqr`) |
| `BLOCKED_UNSAFE` | 2 | Only side-effecting commands were selected (`communication`, `azuremigrate`), so the harness blocked execution |
| `FAILED` | 2 | Harness did not obtain a usable schema or runtime result (`applicationinsights` HTTP 400 missing `resourceIds`; `extension_cli_install` HTTP 400 missing `--cli-type`) |

12 representative `EXECUTED` tools from [`evaluation/results/full_value_matrix.csv`](evaluation/results/full_value_matrix.csv):

| Tool | Command executed | Latency (ms) | Output length (chars) |
|---|---|---:|---:|
| `role` | `role_assignment_list` | 647 | 30,041 |
| `quota` | `quota_usage_check` | 3,541 | 18,634 |
| `azureterraform` | `azureterraform_azurerm_get` | 491 | 33,964 |
| `bicepschema` | `bicepschema_get` | 461 | 19,673 |
| `policy` | `policy_assignment_list` | 10,652 | 12,074 |
| `group_list` | `group_list` | 1,133 | 7,308 |
| `pricing` | `pricing_get` | 267 | 6,928 |
| `advisor` | `advisor_recommendation_list` | 976 | 5,396 |
| `compute` | `compute_vm_get` | 1,463 | 361 |
| `extension_cli_generate` | `extension_cli_generate` | 5,093 | 877 |
| `subscription_list` | `subscription_list` | 8 | 264 |
| `functions` | `functions_language_list` | 90 | 9,977 |

Excerpt from the redacted raw run output in [`evaluation/results/mcp_comparison_output.txt`](evaluation/results/mcp_comparison_output.txt):

```text
>>> [1] [Scenario 1] List all subscriptions

[id=1] SUCCESS (264 chars)
{"status":200,"message":"Success","results":{"subscriptions":[{"subscriptionId":"YOUR-SUBSCRIPTION-ID","displayName":"demo-subscription","state":"Enabled","tenantId":"YOUR-TENANT-ID","isDefault":false}]},"duration":0}

>>> [14] [Scenario 14] Generate CLI: 'find all idle VMs > 30 days'

[id=14] SUCCESS (959 chars)
{"status":200,"message":"Success","results":{"command":"{\"data\": [{\"scenario\": \"Find all VMs that have been deallocated for more than 30 days in subscription YOUR-SUBSCRIPTION-ID\", ... \"example\": \"az vm list --subscription YOUR-SUBSCRIPTION-ID --query '[?powerState==`deallocated`]'\", \"command\": \"az vm list\"}]}","cliType":"az"},"duration":0}
```

Limits: the 2026-05-12 run tested read-only commands only; write operations were excluded by `destructiveWords` in `scripts/run_full_value_evaluation.js`. On a subscription without Reader access, `group_resource_list` returned HTTP 403, confirming that the MCP server enforces Azure RBAC.

### Result 3: Composite tools require a 2-step learn-then-execute call, and skills beat raw CLI on complex APIs

Direct JSON-RPC testing on 2026-05-12 uncovered 2 protocol details not stated in the upstream README:

- **Host-added prefix.** `SKILL.md` files refer to `mcp_azure_mcp_subscription_list`, but the raw server exposes plain names (`subscription_list`, `compute`, `quota`, `foundry`). The `mcp_azure_mcp_` prefix is added by the agent host (VS Code or Copilot CLI).
- **2 classes of tools.** Simple tools (`subscription_list`, `group_list`, `group_resource_list`) accept flat arguments directly. Composite tools (`compute`, `foundry`, `pricing`, `quota`, `role`, `monitor`) require a `learn` call first, then `command` plus flat arguments (not a nested JSON-string `parameters` wrapper):

```js
// Step 1: discover sub-commands and required arguments
send("compute", { command: "learn" });

// Step 2: execute with command + flat arguments
send("compute", {
  command: "compute_vm_get",
  subscription: SUB,
  "resource-group": "winvm"
});
```

Measured comparison between plain `az` CLI ([`evaluation/cli_baseline/`](evaluation/cli_baseline/)) and Azure MCP on 2026-05-12:

| Task | Without skills (plain `az` CLI) | With skills (Azure MCP) |
|---|---|---|
| List subscriptions | `az account list -o table` succeeded in `0.949 s` as human-readable text | `subscription_list` returned 264 chars of structured JSON in 8 ms (same utility, ready for LLM parsing) |
| Check Cognitive Services quota | Manual `az rest` returned `Bad Request` without researching exact API path, version, and filter | `quota_usage_check` returned 18,634 chars of per-model TPM/PTU JSON in 3,541 ms |
| Natural-language query to `az` CLI | Engineer must recall JMESPath filter syntax manually | `extension_cli_generate` returned a structured `az vm list --query` command (877 chars, 5,093 ms) |

Skills add little when an engineer already knows a simple CLI command such as `az group list`; they save API lookup time on quota, pricing, schema retrieval, and natural-language CLI generation.

### Result 4: 61 verified skills produced concrete artifacts across Core, Foundry, and 5 SDK languages

Across [`skill-demos/`](skill-demos/) and [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx), **61 skills** were verified in `prompt -> skill -> deliverable` triples: **12 Core skills**, **11 `microsoft-foundry` sub-skills**, and **38 SDK skills** across 5 languages (10 Python, 8 .NET, 8 TypeScript, 7 Java, 5 Rust).

<img src="slides/preview/slide-01.png" width="780" alt="Slide 1 of the 14-slide executive deck generated with the microsoft-docs skill and python-pptx, citing learn.microsoft.com sources.">

What the figure shows: slide 1 of the 14-slide deck [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx), built with `microsoft-docs` and `slides/gen_azure_skills_ppt_v2.py` on 2026-05-12 with a `learn.microsoft.com` source URL in every slide footer.

Representative verified artifacts in this repository:

| Skill | Prompt constraint enforced | Deliverable in repository | Recorded metric or scope |
|---|---|---|---|
| `microsoft-docs` | Every factual claim fetched from `learn.microsoft.com` with footer URL | [`slides/Azure-Agent-Skills-In-Action.pptx`](slides/Azure-Agent-Skills-In-Action.pptx) | 14 slides + 14 PNG previews |
| `deep-wiki` (`wiki-page-writer`) | Dark-mode Mermaid diagrams + `file:line` source citations | [`skill-demos/deep-wiki/wiki-sample-page.md`](skill-demos/deep-wiki/wiki-sample-page.md) | 3 Mermaid diagrams documenting `run_full_value_evaluation.js` |
| `podcast-generation` | 24 kHz / 16-bit / mono PCM wrapped in RIFF/WAVE header | [`skill-demos/podcast-generation/evaluation-podcast.wav`](skill-demos/podcast-generation/evaluation-podcast.wav) + [transcript](skill-demos/podcast-generation/evaluation-podcast-transcript.txt) | 5.8 MB (6,045,644 bytes), ~126 s, 10 turns; switched from single-voice Realtime WebSocket to `gpt-4o-mini-tts` REST (`onyx` + `nova`) for 2 speakers |
| `frontend-design-review` | 5 quality pillars scored with Top 3 fixes | [`skill-demos/frontend-design-review/review-report.md`](skill-demos/frontend-design-review/review-report.md) | 726-line HTML audited: 5.7/10 overall (Accessibility 4/10, Responsive 2/10) |
| `github-issue-creator` | Structured template + severity matched to impact | [`skill-demos/github-issue-creator/generated-issues.md`](skill-demos/github-issue-creator/generated-issues.md) | 6-line raw error log converted into 3 structured GitHub issues |
| `mcp-builder` | FastMCP, `eval_*` prefix, `readOnlyHint: True`, `py_compile` check | [`skill-demos/mcp-builder/evaluation_mcp_server.py`](skill-demos/mcp-builder/evaluation_mcp_server.py) | 5 read-only MCP tools serving the 63-tool evaluation summary |
| `cloud-solution-architect` | All 7 Architecture Review Workflow steps + WAF pillars + ADRs | [`skill-demos/cloud-solution-architect/architecture-design.md`](skill-demos/cloud-solution-architect/architecture-design.md) | 11 tech choices, 10 design patterns, 3 ADRs for a RAG agent |
| `kql` | Cast `dynamic` before `summarize`, `ago()`, `percentile()` not `avg()` | [`skill-demos/kql/agent-monitoring.kql`](skill-demos/kql/agent-monitoring.kql) | 7 App Insights monitoring queries |
| `continual-learning` | 4 categories (`tool_insight`, `mistake`, `pattern`, `preference`) | [`skill-demos/continual-learning/learnings.md`](skill-demos/continual-learning/learnings.md) | 16 repo-specific lessons captured on 2026-05-12 |
| `skill-creator` | YAML frontmatter with `USE FOR` / `DO NOT USE FOR` routing | [`skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md`](skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md) | Reusable `azure-mcp-evaluation` skill specification |
| `entra-agent-id` | Graph `/beta`, `ClientSecretCredential`, mandatory `BlueprintPrincipal` | [`skill-demos/entra-agent-id/provision_agent_identity.py`](skill-demos/entra-agent-id/provision_agent_identity.py) | 3-step Entra Agent ID provisioning script |

Limits: for the 38 SDK skills, 10 Python, 8 .NET, 7 TypeScript, 7 Java, and 4 Rust source files exist on disk under `skill-demos/sdk-*`; the remaining 2 documented entries (`azure-keyvault-secrets-ts` and `azure-keyvault-secrets-rust`) are marked `APPLICABLE-NOT-USED` in their respective language READMEs because managed identity was used instead of secrets.

### Result 5: Deployment gates apply only to resource changes, while Foundry source deploy and APM manage lifecycle

There is no single workflow for all skills. Only skills that create or modify Azure resources invoke the 3-phase deployment gate centered on `.azure/deployment-plan.md`: `azure-prepare` (164 files, plan and IaC only, no deploy commands), `azure-validate` (17 files, records validation proof and is the sole skill allowed to set status `Validated`), and `azure-deploy` (41 files, executes only after `Validated`).

For Foundry Hosted Agents, Microsoft Learn ([Deploy a hosted agent from source code (preview)](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent-code?tabs=bash), checked 2026-05-28) defines 2 mutually exclusive deployment fields verified in [`skill-demos/foundry-source-deploy/`](skill-demos/foundry-source-deploy/):

| Dimension | Container Deploy (`container_configuration`) | Source Code Deploy (`code_configuration`, preview) |
|---|---|---|
| Artifact and dependencies | Docker image pushed to ACR; system packages via `apt-get` in Dockerfile | `.zip` (`main.py` + `requirements.txt`); cloud `remote_build` or `bundled`, no Docker/ACR |
| Request format and build time | JSON body; version tracked by ACR tag/digest | `multipart/form-data` with SHA-256 header; `creating -> active` in about 2 minutes in the [recorded deployment](skill-demos/foundry-source-deploy/README.md#deployment-evidence) (test date not recorded) |
| Fit | Agents needing OS binaries (`ffmpeg`, fonts, native libs) | Pure Python agents |

At fleet scale, APM ([sathik11/foundry-agent-skillpack](https://github.com/sathik11/foundry-agent-skillpack) `v0.20.0`) complements the `microsoft-foundry` skill by installing 9 slash commands (`/plan-agent` through `/audit-drift`), 15 knowledge skills, and 1 persona across 8 agent targets (`agent-skills`, `copilot`, `claude`, `cursor`, `windsurf`, `codex`, `gemini`, `opencode`), backed by durable `agent-status.json`. Because loading all 174 skills causes context rot, teams should install only the skill subset matching their workload (decision table in [`docs/RESULTS.md`](docs/RESULTS.md)).

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Recount of the skills in the 3 repositories (2026-05-11 to 2026-05-13; step 4) | not recorded | not recorded | not computed: the machine is not recorded |
| Read-only Azure MCP evaluation of the 63 top-level tools (2026-05-12; step 3) | an Ubuntu 24.04 Azure VM, VM size not recorded; Node.js `v22.22.2`, `@azure/mcp@latest` | 63.981 s from `startedAt` to `finishedAt` | not computed: the VM size is not recorded |
| Plain `az` CLI baseline of result 3 (2026-05-12) | not recorded | 0.949 s for `az account list`; no time recorded for the other baseline commands | not computed: the machine is not recorded |
| Skill deliverables in `skill-demos/` and `slides/` (result 4) | not recorded | not recorded | not recorded; the podcast called Azure OpenAI `gpt-4o-mini-tts` |
| Source code deploy of a hello-world Foundry hosted agent (result 5) | Foundry Hosted Agents, cloud `remote_build`, region not recorded | about 2 minutes from `creating` to `active` | not recorded: the project records no price for hosted agents |
| The 18 offline tests of step 1, without the clone | your machine; measured on Windows 11 with Python 3.13.17 | under 1 second: 0.22 to 0.34 s in each of 3 runs on 2026-12-08 | no Azure charge |

Where these come from: the evaluation time is `finishedAt` (`2026-05-12T04:56:58.750Z`) minus `startedAt` (`2026-05-12T04:55:54.769Z`) in [`evaluation/results/full_value_evaluation.json`](evaluation/results/full_value_evaluation.json). The VM's operating system, the Node.js version and the 0.949 s of `az account list` are in [`docs/RESULTS.md`](docs/RESULTS.md). The status line `creating → active (~2 min)` of the source code deploy is in [`skill-demos/foundry-source-deploy/README.md`](skill-demos/foundry-source-deploy/README.md). The offline tests were timed on 2026-12-08 with `python -m unittest discover -s tests`. No row has a cost: the project records no Azure VM size, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read on 2026-12-08) can be applied. The figures leave out storage, network, idle VM time, the Azure OpenAI calls (`gpt-4o-mini-tts` for the podcast, `gpt-4.1-mini` when `deploy.sh` calls the agent) and the Claude Opus 4 call on Azure Marketplace that wrote the podcast dialogue.

## Steps

These steps reproduce the offline checks on any machine and the live 63-tool Azure MCP evaluation in your own Azure subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the 18 offline tests | `git sparse-checkout set Agents/Azure-Agent-Skills-In-Action` then `python -m unittest discover -s tests -v` | tests: under 1 second ([measured](docs/TESTING.md#offline-tests)); checkout: not recorded |
| 2 | your machine | install the Azure Skills plugin in your coding agent | `apm install microsoft/azure-skills` (or install VS Code Azure MCP Extension) | not recorded |
| 3 | your machine | run the 63-tool read-only Azure MCP evaluation against your subscription | edit `SUB` in `scripts/run_full_value_evaluation.js`, then `node scripts/run_full_value_evaluation.js` | about 64 seconds |
| 4 | your machine (optional) | recount upstream skills or regenerate PNG diagrams | `git clone --depth=1 ...` or `python images/generate_diagrams.py` | not recorded |

Prerequisites:

- **Offline tests (Step 1).** Python 3 standard library only; no Azure sign-in, no network access, and no third-party packages.
- **Live Azure MCP run (Step 3).** An Azure subscription (`Owner` was used in the 2026-05-12 run; `skill-demos/skill-creator/azure-mcp-evaluation-SKILL.md` states at least `Reader` for read-only probing), Node.js 18+ with `npx` (tested with Node.js `v22.22.2` and `npx 10.9.7` on Ubuntu 24.04), and Azure CLI (`az login`).
- **Deployment and optional demos (Steps 2 and 4).** Azure Developer CLI (`azd auth login`) for deployment workflows; `Pillow` (`pip install Pillow`) to run `images/generate_diagrams.py`; `python-pptx` for `slides/gen_azure_skills_ppt_v2.py`; `mcp` for `skill-demos/mcp-builder/evaluation_mcp_server.py`.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Azure-Agent-Skills-In-Action
cd Agents/Azure-Agent-Skills-In-Action

python -m unittest discover -s tests -v
```

Expected output (verified with Python 3.13, no network required):

```text
Ran 18 tests in <n>s

OK
```

### 2. Install the Azure Skills plugin and verify the 3 layers

Install via APM (recommended), or install the [Azure MCP Extension](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-azure-mcp-server) in VS Code, or use the CLI plugin commands below:

```bash
# APM (recommended)
apm install microsoft/azure-skills

# Copilot CLI
/plugin marketplace add microsoft/azure-skills
/plugin install azure@azure-skills

# Claude Code
/plugin install azure@claude-plugins-official
```

Verify all 3 layers in your coding agent:

1. **Skills layer:** ask "What Azure services would I need to deploy this project?" and check for structured Azure architecture guidance.
2. **Azure MCP:** ask "List my Azure resource groups." and confirm live subscription output from your `az login` session.
3. **Foundry MCP:** ask "What AI models are available in Microsoft Foundry?" and confirm Foundry tool-backed results.

### 3. Run the 63-tool read-only Azure MCP evaluation

First sign in with `az login`. Because the 2026-12-07 redaction replaced the subscription ID in [`scripts/run_full_value_evaluation.js`](scripts/run_full_value_evaluation.js) with `const SUB = 'YOUR-SUBSCRIPTION-ID'`, set `SUB` to your own subscription ID (or run [`scripts/test_mcp_execute_all.js`](scripts/test_mcp_execute_all.js) with the `SUB` environment variable), then run:

```bash
node scripts/run_full_value_evaluation.js
```

Expected output structure (from the 2026-05-12 run; counts vary with the resources deployed in your subscription):

```text
Discovered 63 top-level MCP tools.
...
Final summary: { EXECUTED: 45, TOOL_ERROR: 5, SCHEMA_VERIFIED: 9, BLOCKED_UNSAFE: 2, FAILED: 2 }
Wrote .../evaluation/results/full_value_evaluation.json
Wrote .../evaluation/results/full_value_matrix.csv
Wrote .../evaluation/results/full_value_summary.md
```

### 4. Reproduce the skill inventory and regenerate diagrams (optional)

```bash
git clone --depth=1 https://github.com/microsoft/azure-skills.git /tmp/azure-skills
git clone --depth=1 https://github.com/microsoft/skills.git /tmp/skills

# Count SKILL.md files (31 as of 2026-05-11) and total files (613 as of 2026-05-11)
find /tmp/azure-skills/skills -name "SKILL.md" | wc -l
find /tmp/azure-skills/skills -type f | wc -l

# Confirm .mcp.json declares only the single azure server
cat /tmp/azure-skills/.mcp.json

# Optional: regenerate PNG diagrams
pip install Pillow
python images/generate_diagrams.py
```

### If a step stops

| You see | Do |
|---|---|
| `The "command" parameters are required when not learning` | Call the composite tool with `{"command": "learn"}` first, then send `{"command": "<sub_command>", ...flatArgs}` |
| `Missing Required options: --subscription` | Pass your real subscription ID in `subscription` (and replace `YOUR-SUBSCRIPTION-ID` in `scripts/run_full_value_evaluation.js`) |
| `Missing Required options: --cli-type` / `Invalid CLI type: . Supported values are: az, azd, func` | Pass `"cli-type": "az"` (or `azd`, `func`) explicitly when calling `extension_cli_install` |
| `Azure Quick Review CLI (azqr) executable not found in PATH` | Install `azqr` from [aka.ms/azqr](https://aka.ms/azqr) and add it to `PATH`, or expect `extension_azqr` to return `TOOL_ERROR` |
| `An error occurred invoking 'model_similar_models_get'.` | Known 2026-05-12 service-side error on the `foundry` sub-command; documented in `skill-demos/github-issue-creator/generated-issues.md` |
| HTTP `403` from `group_resource_list` or Graph `/beta` | Verify `Reader` RBAC on the target subscription; for `provision_agent_identity.py`, do not use `DefaultAzureCredential` (Azure CLI tokens lack Graph `/beta` scope) |
| `ERROR: AZURE_TENANT_ID / AZURE_CLIENT_ID / AZURE_CLIENT_SECRET required.` | Export all 3 service-principal variables before running `skill-demos/entra-agent-id/provision_agent_identity.py` |
| `ERROR: AZURE_OPENAI_AUDIO_API_KEY and AZURE_OPENAI_AUDIO_ENDPOINT required.` | Export both variables (endpoint without `/openai/v1`) before running `skill-demos/podcast-generation/generate_evaluation_podcast.py` |
| HTTP `404` calling a Foundry Toolbox MCP endpoint | Send header `Foundry-Features: Toolboxes=V1Preview` and acquire the Bearer token for scope `https://ai.azure.com/.default` |
