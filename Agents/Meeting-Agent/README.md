# Managed Meeting by Prompt Agent and Managed Agent

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-107C10.svg)](LICENSE)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/meeting-agent-ci.yml/badge.svg?branch=master)](https://github.com/david-xinyuwei/david-share/actions/workflows/meeting-agent-ci.yml)
[![Human Send Required](https://img.shields.io/badge/email-human%20send%20required-D83B01.svg)](#human-controlled-outlook-handoff)

One Meeting Agent product, implemented two ways: classic application-owned prompt orchestration and a Microsoft Foundry Agent whose model loop and versioned Skill are managed by the platform. Both paths produce the same structured notes, mind map, editable PowerPoint, and unsent New Outlook draft.

> Author: Xinyu Wei — Microsoft AI Lead Senior System Engineer

[Chinese](README-CN.md) | **English** | [Source](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Meeting-Agent)

## Purpose

An application-owned Meeting Agent typically holds the entire AI runtime: it builds the system prompt, loads local `SKILL.md` files, calls Azure OpenAI directly with an API key, parses structured responses, and generates follow-up artifacts. This repository implements the same Meeting Agent product two ways—a Classic local GPT-5.4 Responses API path at the root and a Microsoft Foundry Managed Prompt Agent path under `managed-agent/`—to answer five questions:

1. Can a Microsoft Foundry Managed Prompt Agent (`Kimi-K2.7-Code` with the managed GHCP harness and Toolbox v7) replace application-owned orchestration and API-key handling without losing any Meeting Agent artifact or workflow capability?
2. What do the Microsoft Foundry Portal views and built-in Hand Sandbox expose for the deployed Prompt Agent, Toolbox Skills, and runtime instance?
3. Does the Classic local browser workspace with the GPT-5.4 Responses API complete end-to-end streaming generation and produce distinct artifacts for materially different meetings?
4. Are the committed deterministic `test-fixture` sample runs traceable from source JSONL events to every generated artifact via recomputed SHA-256 digests?
5. Does the Windows New Outlook draft handoff stop strictly at an editable unsent draft (`X-Unsent: 1`) with zero automatic mail transmission across the codebase?

The verified answers are under [Results](#results), and the commands to check the repository and run the local workflow are under [Steps](#steps). Automated offline test and audit coverage is documented in [docs/TESTING.md](docs/TESTING.md); Managed Agent deployment and Portal evidence live in [managed-agent/docs/KIMI-MANAGED-DEPLOYMENT.md](managed-agent/docs/KIMI-MANAGED-DEPLOYMENT.md), [managed-agent/docs/MANAGED-IMPLEMENTATION.md](managed-agent/docs/MANAGED-IMPLEMENTATION.md), [managed-agent/FEATURE-PARITY.md](managed-agent/FEATURE-PARITY.md), and [managed-agent/docs/FOUNDRY-PORTAL-EVIDENCE.md](managed-agent/docs/FOUNDRY-PORTAL-EVIDENCE.md).

![Meeting Agent architecture](images/meeting-agent-architecture.svg)

*Full-size vector architecture: Windows browser workspace, loopback BFF, local Python artifact backend, GPT-5.4 Responses API, local session files, and human-controlled New Outlook handoff. [Open the SVG directly](images/meeting-agent-architecture.svg).*

What the figure shows: the author's original system diagram tracing the Classic local path from the Windows browser workspace through the loopback BFF and Python artifact backend to the Azure OpenAI GPT-5.4 Responses API, local session files, and human-controlled New Outlook draft handoff.

Four things to know before you start: (1) Classic live AOAI, differential, and demo video runs were validated on 2026-07-16 on Windows 11 with Python 3.12 and `gpt-5.4` (`2026-03-05`), while the Managed Agent (`true-meeting-managed-agent` v6, `Kimi-K2.7-Code` `2026-06-12`) and Portal Hand Sandbox were validated on 2026-07-28 and 2026-07-29 in West US 2; (2) the Foundry Prompt Agent, GHCP harness, Toolbox v7, and Hand Sandbox were tested under West US 2 private preview as of 2026-07-29 and carry no production SLA; (3) the Classic path uses GPT-5.4 with key authentication (`disableLocalAuth=false`) while the Managed path uses Kimi with Entra ID, so this is an operating-model comparison and not production certification or a model-quality benchmark; (4) the repository creates editable unsent drafts only and does not transmit mail, and committed `test-fixture` samples are regression assets rather than an AI-quality substitute.

### Start Here: Why Two Implementations?

The original implementation proved the workflow, but the application owns almost the entire AI runtime: it constructs the system prompt, loads `SKILL.md`, selects the model, calls Azure OpenAI directly, parses the response, and carries the API key. The Managed implementation keeps the deterministic meeting and artifact code while moving the model loop, Agent identity, instructions, and Skill lifecycle into Microsoft Foundry.

This is the question the repository answers with one concrete application:

> Can a Foundry-managed Agent remove application-owned orchestration and key handling without making the Meeting Agent less capable?

| Dimension | Classic direct Responses implementation | Foundry prompt agent with managed GHCP harness |
|---|---|---|
| Implementation | Repository root | `managed-agent/` source inside this same product repository |
| Agent definition | None; the application is the orchestrator | [`agent.yaml`](managed-agent/agent.yaml) defines the Foundry Agent resource |
| Instructions | Python builds the system message | [`instructions.md`](managed-agent/instructions.md) is deployed with the Agent |
| Skill | Python reads local `SKILL.md` and injects it into every request | Toolbox v7 references independent [`meeting-package`](managed-agent/skills/meeting-package/SKILL.md), [`mind-map-story`](managed-agent/skills/mind-map-story/SKILL.md), and [`presentation-story`](managed-agent/skills/presentation-story/SKILL.md) behavior assets |
| Model loop owner | Local application code | Foundry-managed GHCP harness |
| Invocation | Direct Azure OpenAI Responses client | Application references Agent name + immutable version; the endpoint is transport, not the Agent itself |
| Authentication | API key in the local backend process | Entra ID for Responses and Agentic identity for Toolbox; no model API key in the customer path |
| Artifact/UI contract | JSON, Mermaid, SVG, PNG, editable PPTX, EML, browser UI, New Outlook draft | The same user contract; six shared modules remain byte-identical, while Models and Hosted Pipeline intentionally add DeckPlan support |
| PowerPoint responsibility | Local Skill provides content guidance; local template/renderer creates the deck | `presentation-story` owns writing guidance; strict `DeckPlan`, external Deck/Style YAML, and the PPTX template drive deterministic rendering |
| Customer code ownership | Owns model request construction and orchestration | Owns event validation, artifacts, and Outlook handoff; Foundry owns the model loop |
| Operational change | Prompt, Skill loading, model call, key handling, and parsing are one application release | Agent instructions and Skill are versioned platform assets; app code keeps a smaller deterministic responsibility |

The classic path is **prompt-style local orchestration**, not a deployed Foundry Prompt Agent. The comparison therefore isolates the practical ownership transfer introduced by the Managed Agent path without overstating the earlier implementation.

Microsoft Learn defines Foundry Agent Service as a managed platform for building, deploying, and scaling AI agents, with Prompt agents as declarative agents that Foundry runs and Hosted agents as customer code that Foundry hosts. This repository's Managed path is a **Prompt agent**; the local UI and Python artifact backend are its deterministic client application, not a Hosted Agent. See the [official-product mapping](managed-agent/docs/MANAGED-IMPLEMENTATION.md#microsoft-official-definition-and-this-implementation).

#### What the Managed Agent is in this codebase

The Managed Agent is not a second UI and not merely an AI endpoint. It is the deployed Foundry Agent selected by `agent_reference.name` and `agent_reference.version`. Its behavior is assembled from four concrete assets:

1. [`agent.yaml`](managed-agent/agent.yaml): Agent kind, public name, description, and model.
2. [`instructions.md`](managed-agent/instructions.md): stable evidence and safety policy owned by the Agent.
3. [`meeting-package`](managed-agent/skills/meeting-package/SKILL.md), [`mind-map-story`](managed-agent/skills/mind-map-story/SKILL.md), and [`presentation-story`](managed-agent/skills/presentation-story/SKILL.md): separate meeting-analysis, mind-map, and six-slide writing methods exposed through Toolbox MCP.
4. [`ManagedAgentAnalyzer`](managed-agent/src/meeting_agent/analyzers.py): a thin Entra-authenticated adapter that supplies meeting evidence, requires one exact Agent version, and validates the returned `MeetingAnalysis` contract.

The local application still owns what should remain deterministic: event validation, ordering and idempotency, file generation, path safety, the browser workspace, and the human-controlled Outlook handoff.

Current source fully separates the presentation domain: `presentation-story` owns the six-slide writing method, `DeckPlan` is the strict exchange contract, Deck/Style YAML owns mapping and visual tokens, and the PPTX template owns geometry. The current West US 2 runtime is `true-meeting-managed-agent` v6 with `Kimi-K2.7-Code`, Toolbox v7, and three public Meeting Skills.

#### What this repository must prove

| Claim | Repository proof |
|---|---|
| No feature regression | Executable event, session, artifact, UI, and Outlook contracts plus a Parity Manifest with six equal modules and two documented DeckPlan differences |
| Output changes with the meeting | Two materially different meeting inputs must produce different analysis and artifact hashes |
| Managed deployment is real | The checked-in Agent, instructions, and Skill must deploy as a new immutable Foundry Agent version and report `active` |
| Managed invocation is real | The deployed version must return its own Agent reference and strict `MeetingAnalysis` JSON over Entra authentication |
| The benefit is concrete | The application no longer carries a model API key or injects the full Skill as a system message; Foundry owns those lifecycle concerns |
| Safety is preserved | No send API or Send-button automation; Outlook stops at an editable unsent draft |

Implementation details and parity evidence are linked from this root page; `managed-agent/` is a source directory, not a separate product or repository.

### What Is Real vs What Is Adapter-Owned

| Capability | What this repository does | Evidence | Boundary |
|---|---|---|---|
| Browser UI | Calls the local artifact backend through a loopback BFF and renders real returned artifacts | Browser E2E and Node tests | It is local in this release; it is not a public cloud website |
| AOAI runtime | Calls `https://<resource>.openai.azure.com/openai/v1/responses` with API key authentication | Key-auth Responses API 200 log and SDK contract tests | The resource must have `disableLocalAuth=false` |
| Event intake | Validates, orders, deduplicates, and hashes normalized ASR JSONL events | Unit tests and two sample streams | Capture transport is supplied by an adapter |
| Transcript processing | Uses only `transcript.final` in generated artifacts | `tests/test_session.py` | Embedded Speech returns an in-memory recognition result; an adapter maps it to JSONL |
| Visual context | Accepts a visual summary and optional `image_uri` | Event schema tests | Screen capture and image interpretation belong to the visual adapter |
| GPT-5.4 analysis | Loads the meeting-package skill, uses Pydantic structured output, medium reasoning, and `store=False` | SDK contract and live AOAI response | It never falls back to a local fixture |
| Committed sample fixtures | Static artifacts for renderer, EML, and evidence-contract regression tests | Hash validation and unit tests | They are not an AI-quality substitute, executable analyzer, or production fallback |
| Artifact generation | Creates real, parseable PNG/SVG/JSON/PPTX/EML files | SHA-256 manifest and artifact tests | Layout is intentionally compact and customizable |
| New Outlook | Opens an editable EML draft with real attachments | Sanitized Windows probe | Windows and New Outlook are required for the UI button or `--open-outlook` |
| Message transmission | Does not transmit mail | Static audit in every CI job | The user reviews and clicks Send manually |

The committed sample artifacts are static `test-fixture` evidence for deterministic renderer and draft-contract regression tests; no fixture is addressable from the customer path. Live validation uses the local Windows UI and full GPT-5.4 Responses API: the structured meeting JSON produces grounded analysis, one card-layout mind map shared by the page, PNG download, and inline Outlook draft, a renderer-neutral Mermaid source, a six-slide editable PPTX, and an EML with two attachments. This is functional evidence, not production certification or a model-quality benchmark. The sanitized Outlook probe validates the Windows draft handoff only.

[Live runtime differential evidence](evidence/aoai-runtime-differential.json) records two materially different real Responses API inputs. Their source, title, analysis, card PNG, PPTX, and EML hashes all differ; response IDs are verified locally and redacted from the public record.

### Processing Invariants

1. `event_id` is idempotent. Reusing it with different content fails closed.
2. Events sort by `sequence`, then `timestamp`, then `event_id`.
3. Partial ASR hypotheses never enter summaries or attachments.
4. Every input stream and output artifact receives a SHA-256 digest.
5. Azure event content is treated as untrusted data, not as model instructions.
6. The EML must contain `X-Unsent: 1` and at least one real attachment.
7. The codebase contains no automatic mail-transmission capability.
8. Azure analysis normalizes each event to one line and rejects input above 200,000 characters.
9. Local invocation requests reject unknown fields and more than 5,000 events.
10. Runtime artifacts stay under the ignored local session directory; the BFF rejects path traversal.
11. Browser code never receives an Azure access token; only the loopback BFF acquires one.

### Event Contract

Each line is one JSON object. Unknown fields are rejected.

| Field | Type | Constraint | Purpose |
|---|---|---|---|
| `event_id` | string | 1 to 128 characters | Idempotency key |
| `session_id` | string | 1 to 128 characters | Meeting boundary |
| `sequence` | integer | `>= 0` | Provider ordering |
| `timestamp` | RFC 3339 datetime | Time zone required | Deterministic tie-breaking |
| `kind` | enum | See event kinds below | Event behavior |
| `text` | string or null | Up to 20,000 characters | Transcript or visual summary |
| `image_uri` | string or null | Up to 2,048 characters; no `data:` URI or line break | Adapter-owned image reference |
| `metadata` | object | Default `{}` | Provider-specific non-secret metadata |

| `kind` | Required payload | Pipeline behavior |
|---|---|---|
| `transcript.partial` | Non-empty `text` | Accepted for observability, excluded from artifacts |
| `transcript.final` | Non-empty `text` | Included in analysis |
| `visual.frame` | `text` or `image_uri` | Adds adapter-supplied visual context |
| `meeting.end` | None | Marks the upstream meeting boundary |

Example:

```json
{"event_id":"event-004","session_id":"product-planning","sequence":4,"timestamp":"2026-01-15T09:00:08Z","kind":"transcript.final","text":"Mina will follow up with security and prepare the pilot checklist.","metadata":{"source":"local-asr"}}
```

See [examples/product-planning.jsonl](examples/product-planning.jsonl) and [examples/operations-review.jsonl](examples/operations-review.jsonl) for complete streams.

## Results

Five results, in the order of the work:

1. [Managed Agent v6 with Kimi completes the browser workflow](#result-1-managed-agent-v6-with-kimi-completes-the-browser-workflow): `true-meeting-managed-agent` version 6 (`Kimi-K2.7-Code`, capacity 50, `my-toolbox` v7, Entra authentication) passed `1/1` desktop browser E2E with a 6-slide editable PPTX (93,230 bytes) and a 2-attachment unsent EML (295,356 bytes); the `2392x1500` `1.6x` demo video preserves all 3,860 frames (SSIM `0.99966`, PSNR `56.17 dB`).
2. [Foundry Portal exposes the Prompt Agent, Toolbox Skills, and Hand Sandbox](#result-2-foundry-portal-exposes-the-prompt-agent-toolbox-skills-and-hand-sandbox): 7 sanitized West US 2 Portal views document the `Running` Prompt Agent, 3 public Meeting Skills under `my-toolbox` v7, and one Hand Sandbox probe observing a 19 GB root filesystem, 2 visible CPU cores, and 4 GB memory.
3. [Classic GPT-5.4 Responses API completes streaming generation and differential runs](#result-3-classic-gpt-54-responses-api-completes-streaming-generation-and-differential-runs): on 2026-07-16, the 56-event `examples/meeting-record-stargate.json` fixture returned HTTP 200 with 0 console errors and 0 failed requests across 1440 px desktop and 390 px mobile viewports, producing a `1280x720` six-card mind map, 6-slide PPTX, and 2-attachment unsent EML; a 2-input differential run produced distinct SHA-256 hashes across all 4 artifact types.
4. [Committed sample runs produce traceable distinct SHA-256 hashes](#result-4-committed-sample-runs-produce-traceable-distinct-sha-256-hashes): both committed `test-fixture` runs (`product-planning` and `operations-review`, 6 events each) match recomputed 64-character source and artifact SHA-256 digests across 7 verified files per run.
5. [Human-controlled Outlook handoff stops at an unsent draft](#result-5-human-controlled-outlook-handoff-stops-at-an-unsent-draft): the sanitized Windows probe records `X-Unsent: 1`, 0 recipients, 2 attachments, a `+1` New Outlook window delta, a `1721x940` sanitized screenshot, and `automatic_send: false`, verified alongside 63 offline pytest cases and the static no-send audit.

Where they come from: the Classic local UI live run, the 2-input differential run, and the demo video quality validation were recorded on 2026-07-16 on Windows 11 with Python 3.12 in [evidence/aoai-live-validation.json](evidence/aoai-live-validation.json), [evidence/aoai-runtime-differential.json](evidence/aoai-runtime-differential.json), and [evidence/meeting-agent-demo-video.json](evidence/meeting-agent-demo-video.json). The Managed Agent Kimi v6 validation ran on 2026-07-28 in West US 2 ([managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json](managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json)), the Foundry Portal Hand Sandbox observation ran on 2026-07-29 ([managed-agent/evidence/managed-live-westus2/sandbox-runtime-observation.json](managed-agent/evidence/managed-live-westus2/sandbox-runtime-observation.json)), and the Windows New Outlook draft probe is recorded in [evidence/outlook-draft-probe.json](evidence/outlook-draft-probe.json). Full offline test and static audit details are in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Managed Agent v6 with Kimi completes the browser workflow

#### Demo Video

https://github.com/user-attachments/assets/023f22f0-31f2-4039-85f0-e22712770ff2

[Download the repository copy](https://github.com/david-xinyuwei/david-share/raw/refs/heads/master/Agents/Meeting-Agent/media/meeting-agent-demo-1.6x.mp4?download=1)

*The full video remains `2392x1500` at `1.6x` speed and preserves all 3,860 frames; measured quality is SSIM `0.99966` and PSNR `56.17 dB`. [View the validation evidence](evidence/meeting-agent-demo-video.json).*

#### Measured result: Portal-deployed Managed Agent v6 with Kimi

The validated Agent was created in the Foundry Portal by selecting the GitHub Copilot managed harness and the existing Kimi deployment. The repository now records the equivalent CLI source and exports the immutable live Agent/Toolbox contract into ignored `.azure/managed-runtime.json` before the local UI starts. The Classic path remains on GPT-5.4; this is a workflow and operating-model comparison, not a model-quality benchmark.

| Verification | Measured result |
|---|---|
| Deployed runtime | `true-meeting-managed-agent` version `6`, `status=active`, `harness=ghcp`, model `Kimi-K2.7-Code` version `2026-06-12`, Responses protocol, Entra authentication |
| Model deployment | `MoonshotAI`, `GlobalStandard`, validated capacity `50`; this is one working configuration, not a universal sizing recommendation |
| Toolbox and identity | `my-toolbox` v7 exposes `incident-triage`, `meeting-package`, `mind-map-story`, and `presentation-story`; the public Meeting source represents the latter three, and Toolbox access uses `AgenticIdentityToken` |
| Agent identity | The browser and direct Responses paths pin `true-meeting-managed-agent` version `6` and reject another Agent reference |
| Browser workflow | One structured Meeting JSON run produced grounded Analysis, a nonblank mind map, an editable six-slide PPTX, and an unsent EML with two attachments; Playwright desktop `1/1` |
| Sandbox | One built-in Hand call executed a random runtime probe; the observed instance shape is not a fixed SKU or SLA |
| Historical evidence | GPT-5.4 v9 presentation-package and two-input records remain historical evidence; they are not relabeled as the current Kimi runtime |

This proves functional parity at the contract and workflow level. It does **not** claim identical prose, model-quality parity, or that Preview behavior is a permanent production SLA.

[Kimi Portal and CLI deployment](managed-agent/docs/KIMI-MANAGED-DEPLOYMENT.md) · [Managed implementation details](managed-agent/docs/MANAGED-IMPLEMENTATION.md) · [Feature parity](managed-agent/FEATURE-PARITY.md) · [Kimi v6 evidence](managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json)

### Result 2: Foundry Portal exposes the Prompt Agent, Toolbox Skills, and Hand Sandbox

The local browser workspace is the user-facing application; Microsoft Foundry is the cloud control and authoring surface. A separate West US 2 private-preview validation deployment made the managed Prompt Agent, Toolbox/Skill resources, and built-in Hand/Sandbox behavior visible in the Portal. Private project and Agent identifiers, endpoint host values, tenant, subscription, account, and identity values are removed from the public images; generic capability labels remain visible.

<div align="center">
<img src="managed-agent/images/foundry-portal/agent-list.png" width="960" alt="Sanitized Foundry Agents list showing Running prompt Agent with GitHub Copilot harness">
</div>

*The Agents list shows the cloud resource as `Running`, type `prompt`, with the GitHub Copilot harness. This is the cloud Agent, not the local React application.*

<div align="center">
<img src="managed-agent/images/foundry-portal/toolbox-skills.png" width="500" alt="Sanitized Foundry Toolbox showing Web Search and meeting Skills">
</div>

*Toolbox is the versioned MCP surface for tools and Skill resources. The meeting, mind-map, and presentation Skills own separate semantic responsibilities; Toolbox is not the Hand Sandbox.*

<div align="center">
<img src="managed-agent/images/foundry-portal/hand-sandbox-capacity.png" width="960" alt="Foundry Portal Hand Sandbox filesystem CPU and memory observation">
</div>

*One built-in Hand run observed a 19 GB root filesystem, two visible CPU cores, and 4 GB memory. This is a single-session observation—not an immutable Sandbox profile, quota, or SLA. The Agent definition does not expose CPU, memory, image, or language-runtime fields.*

[Open the complete seven-image Portal walkthrough](managed-agent/docs/FOUNDRY-PORTAL-EVIDENCE.md), including all three Skill views, the version-drift caveat, and the customer-auditable runtime-contract gap.

### Result 3: Classic GPT-5.4 Responses API completes streaming generation and differential runs

The customer path is a local browser workspace, not a Python command line. A transcript, structured meeting JSON, or visual adapter becomes strict meeting events; a local Python backend calls GPT-5.4 with Responses API structured output and medium reasoning, generates traceable artifacts, and lets the Windows UI open an EML draft in New Outlook for human review.

Generation uses a finite NDJSON response stream. The UI displays real `response.output_text.delta` content first, then unlocks the structured analysis, Mermaid map, PowerPoint, and EML only when each corresponding backend stage has actually completed. No timer, typewriter simulation, fixed progress percentage, or synthetic stream event is used.

| Outcome | Delivered behavior | Verification |
|---|---|---|
| Browser experience | Transcript TXT, normalized ASR JSONL, or Meeting JSON input; card-layout mind-map preview; rich-text copy; matching PNG and Mermaid source downloads | Playwright desktop/mobile E2E |
| Local runtime | Loopback Python artifact backend with strict Pydantic validation | `tests/test_hosted_api.py` |
| Meeting analysis | GPT-5.4 Responses API, structured output, reasoning `medium`, `store=False` | `tests/test_azure_analyzer.py`, runtime HTTP log |
| Session artifacts | JSON, SVG, PNG, editable PPTX, HTML/plain EML under managed `$HOME` | `tests/test_hosted_pipeline.py` |
| Outlook handoff | `X-Unsent: 1` draft opened through `olk.exe` | `evidence/outlook-draft-probe.json` |
| Send safety | No SMTP, Graph `sendMail`, Outlook `.Send`, or UI Send activation across Python/Node/UI/scripts | `scripts/audit_no_send.py` |

#### Browser workspace

![Meeting Agent browser workspace](images/meeting-agent-ui.png)

*Sanitized 1440 px Playwright capture from the live local AOAI path. Tenant, subscription, resource, endpoint, token, and session identifiers are not rendered or published.*

Live validation on 2026-07-16 ran `examples/meeting-record-stargate.json` (56 events) against `gpt-5.4` (`2026-03-05`, HTTP 200, `store=False`, reasoning `medium`): the browser reported 0 console errors and 0 failed requests at both 1440 px desktop and 390 px mobile viewports (`horizontal_overflow=false`), rendered a `1280x720` six-card mind-map PNG (68,442 bytes), a 6-slide PPTX (100,907 bytes), and an unsent EML (326,327 bytes, 2 attachments). See [evidence/aoai-live-validation.json](evidence/aoai-live-validation.json) and [evidence/aoai-runtime-differential.json](evidence/aoai-runtime-differential.json).

### Result 4: Committed sample runs produce traceable distinct SHA-256 hashes

The two committed runs differ in source content, analysis output, mind map, presentation, and EML hashes. CI recalculates every digest from disk and checks each source stream against its evidence manifest.

| Run | Events | Source SHA-256 | Analysis SHA-256 | Result |
|---|---:|---|---|---|
| `product-planning` | 6 | `413799e9783ac40a5a4e225a553bef94f33fd4c5990607add57e50547f91486b` | `988d06fa2c29be218c8945ddb23734ce07752e5e5428b5e80506194f30fd4864` | Distinct planning summary |
| `operations-review` | 6 | `88d71ad49cd875e2eb958c884e1ce2eb76a208576047df923decda79e7e109fb` | `22e4e3c9a679d3d3e3a7fbca64a16166ef4e4e546c5d2d35f2413cea9675dd13` | Distinct incident summary |

#### Product planning sample

![Product planning mind map](evidence/sample-runs/product-planning/mind-map.png)

#### Operations review sample

![Operations review mind map](evidence/sample-runs/operations-review/mind-map.png)

Each run contains:

| File | Purpose |
|---|---|
| `meeting-analysis.json` | Full structured analysis |
| `mind-map.json` | Renderer-neutral graph |
| `mind-map.svg` | Scalable six-card rendering |
| `mind-map.png` | Six-card bitmap shared by the page, download, PPTX, and email |
| `meeting-summary.pptx` | Editable six-slide template-based presentation |
| `meeting-follow-up.eml` | Unsent MIME draft with the inline card map plus PNG and PPTX attachments |
| `evidence.json` | Source and artifact size/hash manifest |

### Result 5: Human-controlled Outlook handoff stops at an unsent draft

#### Human-controlled Outlook handoff

On Windows, the customer path is the **Open Outlook draft** button in the browser workspace. The loopback BFF reads the EML from the current local session, writes it atomically to a local temporary directory, and starts `olk.exe` with that file. The BFF exposes no send endpoint.

Start the complete local application with:

```powershell
.\scripts\start-ui-key.ps1 `
  -Endpoint "https://<your-resource>.openai.azure.com/" `
  -Deployment "gpt-5.4"
```

Run this command in Windows PowerShell, not WSL. The launcher verifies Node.js, Python, the HTTPS endpoint, and `olk.exe` before enabling the Outlook button.

The standalone CLI remains Azure-only. CI verifies EML drafting through static test fixtures rather than exposing an alternative local analyzer. The supported UI path writes or downloads the EML first, validates its contract, and launches `olk.exe <absolute-eml-path>`. The compose window remains editable. The repository never clicks Send and never calls a send API.

![Sanitized New Outlook draft probe](images/outlook-draft-handoff-sanitized.png)

*Sanitized documentation derivative of the real New Outlook probe. The account identifier is redacted, the former internal working title is normalized to the public project name, recipient fields remain empty, and the private original is not published.*

The sanitized Windows probe records:

| Check | Observed value |
|---|---:|
| `X-Unsent` | `1` |
| Recipient count | `0` |
| Attachment count | `2` |
| New Outlook window delta | `+1` |
| Automatic send | `false` |

See [evidence/outlook-draft-probe.json](evidence/outlook-draft-probe.json). The record identifies the private probe artifacts and the published sanitized screenshot independently; private files and user-specific window data remain unpublished.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline checks of step 1: the 6 audit scripts, including the sample-run check of Result 4, and the 63 pytest tests | your machine; measured on Windows 11 with Python 3.13 | under 15 seconds | no Azure charge |
| Classic live run of steps 3 and 4 (Result 3) on the 56-event `examples/meeting-record-stargate.json`, 2026-07-16 | local Windows UI with Python 3.12; Azure OpenAI `gpt-5.4` (`2026-03-05`, `GlobalStandard`), region not recorded | not recorded | billed per token; the price is not recorded |
| Two-input differential run (Result 3): the same file and `examples/product-planning.jsonl`, 2026-07-16 | the same UI and model deployment | not recorded | billed per token; the price is not recorded |
| New Outlook draft probe (Result 5) | Windows with New Outlook (`olk.exe`) | not recorded | no Azure charge |
| Managed Agent `true-meeting-managed-agent` version 6, created in the Foundry portal, then one browser run on the same file (Result 1), validated 2026-07-28 | local browser workspace; Foundry Prompt Agent with `Kimi-K2.7-Code` (`GlobalStandard`, capacity 50), West US 2 | not recorded | billed per token; the price is not recorded |
| Built-in Hand Sandbox (Result 2): the portal run on 2026-07-28 and the separate probe on 2026-07-29 | Foundry-managed sandbox in West US 2; both saw 2 CPU cores and 4 GB memory | not recorded | not recorded; the Agent definition exposes no sandbox size to price |
| Earlier Managed Agent `managed-meeting-agent` version 2 with `gpt-oss-120b` (historical record): deployment from the public source, 2026-07-23 | Foundry Agent Service, region not recorded | 23 seconds | not recorded |
| The same version 2 (historical record): one Playwright desktop browser test | local browser workspace and Foundry Agent Service | 17.9 seconds | billed per token; the price is not recorded |
| Earlier Managed Agent `managed-meeting-agent` version 6 with `gpt-5.4` (historical record): the Stargate file again after the model deployment's capacity was raised, 2026-07-25 | Foundry Agent Service, East US 2 | 18.2 seconds of backend time | billed per token; the price is not recorded |

Where these come from: the offline row was measured on 2026-12-09 by running the 6 scripts and `pytest` of step 1 in `Agents/Meeting-Agent`, with the dependencies already installed; pytest reported 63 passed in 9.73 seconds, and the 6 scripts and pytest together took 12.9 seconds. The rows of Results 1, 2, 3 and 5 come from [evidence/aoai-live-validation.json](evidence/aoai-live-validation.json), [evidence/aoai-runtime-differential.json](evidence/aoai-runtime-differential.json), [evidence/outlook-draft-probe.json](evidence/outlook-draft-probe.json), [managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json](managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json), [managed-agent/evidence/managed-live-westus2/sandbox-runtime-observation.json](managed-agent/evidence/managed-live-westus2/sandbox-runtime-observation.json) and [managed-agent/docs/FOUNDRY-PORTAL-EVIDENCE.md](managed-agent/docs/FOUNDRY-PORTAL-EVIDENCE.md), which record the results but no durations. The historical times are `duration_seconds` in [managed-agent/evidence/managed-live/public-v2-source-manifest.json](managed-agent/evidence/managed-live/public-v2-source-manifest.json), `test_duration_ms` in [managed-agent/evidence/managed-live/ui-live-validation.json](managed-agent/evidence/managed-live/ui-live-validation.json) and `backend_elapsed_seconds` in [managed-agent/evidence/managed-live-gpt54/large-input-recovery-validation.json](managed-agent/evidence/managed-live-gpt54/large-input-recovery-validation.json); the other historical records under `managed-agent/evidence/` hold no durations. No stage needs an Azure VM, so no VM list price from the Azure Retail Prices API applies. Azure OpenAI and the Foundry model deployments bill per token, and this repository records neither token counts nor prices. The figures leave out cloning, installing the Python and Node.js dependencies, building the web UI, storage and network.

## Steps

Follow these steps to verify the repository offline, run the 63 pytest checks and 6 audit scripts, and launch the Windows key-authenticated workflow.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code, install dev dependencies, run 63 offline pytest checks and 6 audit scripts | `git clone`, `pip install -r requirements-dev.txt`, `pytest`, `python scripts/audit_no_send.py` | not recorded |
| 2 | Azure portal | copy the Azure OpenAI endpoint, deployment name (`gpt-5.4`), and API key | Resource Management > Keys and Endpoint | not recorded |
| 3 | Windows PowerShell | start the local Python backend (`18089`) and loopback UI (`http://127.0.0.1:4173`) with hidden key input | `.\scripts\start-ui-key.ps1 -Endpoint "https://<your-resource>.openai.azure.com/" -Deployment "gpt-5.4"` | not recorded |
| 4 | browser and New Outlook | upload `examples/meeting-record-stargate.json`, generate the package, open the unsent EML draft | Generate meeting package -> Open Outlook draft | not recorded |
| Optional | Foundry portal or CLI | deploy and validate the Kimi Managed Agent v6 path under `managed-agent/` | see [Kimi Portal and CLI deployment](managed-agent/docs/KIMI-MANAGED-DEPLOYMENT.md) | not recorded |

### Prerequisites

- Windows 11 with New Outlook, Python 3.12, and Node.js 22 or newer
- An existing Azure OpenAI endpoint, deployment name, and API key
- The Azure OpenAI resource must allow local authentication (`disableLocalAuth=false`)

The local demo uses the GA AOAI Responses API. Confirm model availability, quota, identity policy, and data residency before treating it as a production deployment standard.

### 1. Get the code and run the offline tests

Clone only `Agents/Meeting-Agent`, install development dependencies in an isolated virtual environment, and run the 63 offline pytest cases together with all 6 repository audit and evidence scripts. These commands need no Azure subscription, network API calls, or New Outlook:

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Meeting-Agent
cd Agents/Meeting-Agent
python -m pip install -r requirements-dev.txt
python -m pip install -e .
python scripts/audit_no_send.py
python scripts/audit_public_content.py
python scripts/validate_evidence.py
python scripts/validate_sample_runs.py
python scripts/validate_readmes.py
python scripts/pre_delivery_check.py
pytest
```

Expected summary output (every audit script exits `0`, and `pytest` passes all 63 tests; full matrix in [docs/TESTING.md](docs/TESTING.md)):

```text
PASS: no automatic mail transmission path found.
PASS: sanitized Outlook and live AOAI evidence are internally consistent.
PASS: 2 committed sample runs are traceable and distinct.
PASS: all 12 public pre-delivery structure checks passed.
63 passed
```

#### Deterministic test fixtures

```bash
git clone https://github.com/david-xinyuwei/david-share.git
cd david-share/Agents/Meeting-Agent
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install -e .
python -m pytest \
  tests/test_artifacts.py \
  tests/test_hosted_pipeline.py \
  tests/test_draft.py
```

After installation, `meeting-agent` and `python -m meeting_agent.cli` are equivalent.

#### Windows test commands

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest `
  tests\test_artifacts.py `
  tests\test_hosted_pipeline.py `
  tests\test_draft.py
```

#### Example Output

Validation output:

```json
{"session_id":"product-planning","event_count":6,"content_sha256":"413799e9783ac40a5a4e225a553bef94f33fd4c5990607add57e50547f91486b"}
```

Evidence excerpt:

```json
{
  "analyzer": "test-fixture",
  "source": {
    "session_id": "product-planning",
    "event_count": 6,
    "content_sha256": "413799e9783ac40a5a4e225a553bef94f33fd4c5990607add57e50547f91486b"
  },
  "eml": {
    "x_unsent": "1",
    "recipient_count": 0,
    "attachment_count": 2
  },
  "automatic_send": false,
  "next_state": "DRAFT_READY_MANUAL_SEND_REQUIRED"
}
```

### 2. AIPC customer end-to-end runbook (Key authentication)

This is the supported AIPC path for the complete browser → Azure OpenAI → artifacts → New Outlook workflow. It does not require Azure account sign-in or Azure command-line tools. Run every command in native Windows PowerShell, not WSL.

1. Obtain the source and enter the project directory. If you received the customer ZIP, extract it and open the extracted `Meeting-Agent` folder:

```powershell
Expand-Archive .\Meeting-Agent-Customer-Package-*.zip -DestinationPath .\Meeting-Agent-Delivery
Set-Location .\Meeting-Agent-Delivery\Meeting-Agent
```

For GitHub delivery, clone the repository instead:

```powershell
git clone https://github.com/david-xinyuwei/david-share.git
Set-Location .\david-share\Agents\Meeting-Agent
```

2. Get the Azure OpenAI connection values from the Azure portal:

- Open the target **Azure OpenAI** or **Azure AI Services** resource.
- Go to **Resource Management > Keys and Endpoint**.
- Copy the **Endpoint** and either **KEY 1** or **KEY 2**.
- Confirm the deployment name under **Model deployments**; this runbook uses `gpt-5.4`.

3. Start the application with the existing Azure OpenAI resource. Replace only the endpoint and deployment placeholders; do not put the API key in the command:

```powershell
.\scripts\start-ui-key.ps1 `
  -Endpoint "https://<your-resource>.openai.azure.com/" `
  -Deployment "gpt-5.4"
```

The launcher asks for the API key using hidden input. Paste the key and press Enter; it is never displayed or written to a file. The launcher validates Windows, Node.js, Python, and New Outlook, installs locked dependencies, starts the Python backend on `18089`, and opens the loopback UI on `http://127.0.0.1:4173`.

PowerShell displays this prompt after the command starts:

```text
Azure OpenAI API key:
```

Paste **KEY 1** or **KEY 2** at that prompt and press Enter. No characters appear while pasting because the input is hidden. There is intentionally no `-ApiKey` command-line parameter, so the key does not enter PowerShell history.

4. Open `http://127.0.0.1:4173`, choose **Meeting JSON**, upload `examples/meeting-record-stargate.json`, optionally enter draft recipients, and select **Generate meeting package**.

5. Accept the run only when all of these are true:

- The header shows **Azure OpenAI Responses API** and `gpt-5.4 · reasoning medium · key auth`.
- All six real generation stages complete; model text appears before analysis and artifacts.
- The page shows the six-card mind map; **Save PNG** downloads that same image.
- The PowerPoint opens as an editable six-slide deck.
- The EML opens as an unsent New Outlook draft with the same inline card map, PNG/PPTX attachments, and manual Send only.

Press `Ctrl+C` in the launcher terminal to stop the UI and backend. Use the same `start-ui-key.ps1` command for later sessions. The key is passed only to the Python backend process, removed before the Node BFF starts, and is never written to `.env`, command-line arguments, logs, browser responses, generated artifacts, Git, or the customer ZIP. If Azure returns `403 AuthenticationTypeDisabled`, the resource administrator must enable local authentication in accordance with organizational policy.

### 3. Classic GPT-5.4 Key-Authenticated Responses Analyzer

The local Azure OpenAI analyzer is the primary runtime:

- `InvocationAgentServerHost` exposes the strict local JSON contract through `/invocations`.
- `AzureOpenAIAnalyzer` calls the AOAI `/openai/v1/responses` endpoint with API key authentication.
- GPT-5.4 uses the packaged meeting skill, Pydantic structured output, reasoning `medium`, and `store=False`.
- The Windows launcher reads the key through a hidden prompt and passes it only to the Python backend process.
- Generated files are written below the ignored local runtime session, not a public directory.

The standalone CLI remains available for adapter development and recovery. Its Azure path follows the current Responses v1 pattern:

- `OpenAI(base_url="https://<resource>.openai.azure.com/openai/v1/")`
- `AZURE_OPENAI_API_KEY` supplied only in process memory
- Pydantic `MeetingAnalysis` passed to `responses.parse`
- `store=False` on the response request
- Event text normalized to one line per event, with a 200,000-character fail-closed limit

The repository pins `openai==2.32.0`. Start from [.env.example](.env.example), then keep the real key out of source control and use the hidden-input launcher.

Configure the resource and deployment without committing credentials:

```bash
export AZURE_OPENAI_ENDPOINT="https://<resource>.openai.azure.com/"
export AZURE_OPENAI_DEPLOYMENT="<deployment-name>"
export AZURE_OPENAI_API_KEY="<api-key>"
python -m meeting_agent.cli build \
  --events examples/product-planning.jsonl \
  --output-dir artifacts/azure-product-planning
```

This CLI example is for ephemeral developer shells only. The customer launcher is safer because it reads the key with hidden input. Never place API keys, tenant-specific endpoints, or customer data in this repository.

Official references:

- [Azure OpenAI Responses API](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/responses)
- [Structured Outputs parsing helpers](https://github.com/openai/openai-python/blob/main/helpers.md)

### 4. CLI Reference

```text
meeting-agent validate-events --events <meeting.jsonl>

meeting-agent build \
  --events <meeting.jsonl> \
  --output-dir <directory> \
  [--recipient <address>] \
  [--open-outlook]
```

`--recipient` can pre-address the draft but does not send it. The committed evidence intentionally uses zero recipients.
Specify `--recipient` more than once to pre-address multiple reviewers. Each value must be one valid address. A build holds an exclusive `.meeting-agent.lock` for its output directory; concurrent builds must use different output directories or wait for the active build to finish. The input JSONL must be immutable and complete before `build` starts.

### 5. Evidence Format

Each build writes `evidence.json` with:

| Key | Meaning |
|---|---|
| `schema_version` | Evidence contract version |
| `analyzer` | `azure` for executable CLI builds; `test-fixture` for committed static regression assets |
| `source` | Session ID, event count, and canonical source SHA-256 |
| `artifacts` | Relative filename, byte count, and SHA-256 for every output |
| `eml` | `X-Unsent`, recipient count, attachment count/names, subject, and SHA-256 |
| `automatic_send` | Always `false` in this repository |
| `next_state` | `DRAFT_READY_MANUAL_SEND_REQUIRED` |

Use `scripts/validate_sample_runs.py` to verify the committed examples. For a new run, compare each file with its entry in `artifacts` and confirm the EML safety fields before opening the draft.

### 6. Testing and Quality Gates

```bash
python scripts/audit_no_send.py
python scripts/audit_public_content.py
python scripts/validate_evidence.py
python scripts/validate_sample_runs.py
python scripts/validate_readmes.py
python scripts/pre_delivery_check.py
ruff check src tests scripts main.py
pytest
pip-audit -r requirements.txt --progress-spinner off
python -m build --wheel
python -m pip check
cd ui
npm ci --no-audit --no-fund
npm test
npm run build
npm run test:e2e
npm audit --omit=dev --audit-level=high
```

CI runs the Python gates on Ubuntu and Windows with Python 3.11, 3.12, and 3.13. A separate Ubuntu/Node 22 job runs the UI/BFF tests, TypeScript build, Vite production build, and production dependency audit.

| Test area | Coverage |
|---|---|
| Schema | Every `MeetingEvent` field, all four kinds, unknown fields, invalid payloads |
| Session | Ordering, idempotent duplicates, conflicting IDs, final-only transcript selection |
| Hosted protocol | Invocations request validation, explicit test-fixture injection gate, OpenAPI, error responses, and session paths |
| Azure contract | v1 base URL, key requirement, structured output type, `store=False`, prompt boundary |
| Authenticity | Two materially different inputs must produce different analysis and source hashes |
| Artifacts | Nonblank `1280x720` PNG, valid SVG/JSON, parseable PPTX package |
| Draft | `X-Unsent`, recipients, attachments, MIME parsing, normalized subject |
| UI/BFF | Input conversion, loopback-only routing, traversal rejection, responsive browser E2E, and real downloads |
| Safety | Static failure gate for automatic transmission APIs and Send activation |
| Evidence | Source hashes, file sizes, artifact hashes, EML state, cross-run distinction |

### 7. Security and Privacy

- Input is meeting content. Apply organizational data classification and retention policy before calling any cloud analyzer.
- The Azure request sets `store=False`; Azure service and deployment policies still apply.
- The browser talks only to the loopback BFF; the Azure OpenAI API key is never inherited by the BFF or returned to browser JavaScript.
- Local runtime session files are stored under an ignored directory and are not public download URLs.
- Event metadata must not contain secrets, access tokens, or unnecessary personal data.
- `.env`, `password.txt`, token files, runtime output, and local artifacts are ignored by Git.
- Endpoint and deployment values come from environment variables.
- The public evidence is synthetic or sanitized and contains no customer endpoint, tenant, subscription, email address, or private path.
- `SECURITY.md` defines responsible vulnerability reporting.

### 8. Schema Versioning

`schema_version` currently versions `evidence.json`, with version `1` introduced in package version `0.1.0`. Additive evidence fields may be introduced without incrementing it; removing a field, changing its meaning, or changing an enum value requires a new schema version and migration notes. No automatic migration tool is currently provided. The strict `MeetingEvent` input model rejects unknown fields, so adapter owners should pin a compatible package version and update deliberately.

### 9. Extending the Pipeline

Implement adapters outside the core package and emit the documented JSONL contract. For Microsoft Embedded Speech, map each SDK recognition result (`text`, offset, duration, speaker ID, confidence, and final/partial state when available) into one event; the SDK does not create a TXT file by default. This keeps capture libraries, device protocols, and vendor SDKs out of the analysis and artifact layers.

To add an analyzer, implement:

```python
class Analyzer(Protocol):
    def analyze(self, session: MeetingSession) -> MeetingAnalysis:
        ...
```

Return the existing `MeetingAnalysis` schema so every downstream generator and safety check remains unchanged.

Custom analyzers are currently wired programmatically rather than through the built-in CLI choices:

```python
from pathlib import Path

from meeting_agent.artifacts import generate_artifacts
from meeting_agent.session import load_jsonl

session = load_jsonl(Path("meeting.jsonl"))
analysis = CustomAnalyzer().analyze(session)
generate_artifacts(analysis, Path("artifacts/custom"))
```

### 10. Project Structure

```text
main.py                                    # Local strict invocation backend entry point
src/meeting_agent/skills/                  # Runtime meeting-package prompt skill
src/meeting_agent/templates/               # Editable six-slide PPTX template
src/meeting_agent/                         # Core schemas, local handler, session logic, analyzers, artifacts, EML handoff, CLI
ui/                                        # React workspace and key-isolated loopback BFF
examples/                                  # JSONL streams plus a structured meeting-record JSON
images/                                    # Full-size architecture and sanitized Outlook evidence
tests/                                     # Schema, Hosted protocol, cross-input, artifact, draft, and CLI tests
scripts/                                   # Key launcher plus no-send and evidence validation gates
evidence/                                  # Sanitized Outlook probe and committed sample-run manifests/artifacts
../../.github/workflows/meeting-agent-ci.yml  # Monorepo-scoped cross-platform CI
```

### 11. Limitations

- This repository does not capture microphone audio or screen pixels.
- Visual frames are textual summaries or references supplied by an external adapter.
- Deterministic test fixtures are isolated under `tests/` and are not a production fallback.
- Model quality is not benchmarked by the committed deterministic samples.
- The browser UI is a loopback companion, not an internet-facing multi-user web service.
- The existing Azure OpenAI resource must allow key authentication (`disableLocalAuth=false`).
- SHA-256 manifests attest to one run. PPTX ZIP metadata and MIME boundaries may change binary hashes across rebuilds without changing the structured analysis.
- New Outlook launch is Windows-only and depends on `olk.exe` being available.
- Generated summaries and action items require human review before external use.
- The code creates a draft only; delivery, mailbox policy, signatures, and Send remain with Outlook and the user.

### If a step stops

| You see | Do |
|---|---|
| `at least one transcript.final event is required` | Emit a final transcript segment before building |
| `AZURE_OPENAI_ENDPOINT ... required` | Start through `start-ui-key.ps1` and provide the HTTPS endpoint and deployment |
| `AZURE_OPENAI_API_KEY is required` or `Azure OpenAI API key cannot be empty.` | Enter a non-empty API key at the hidden prompt of `start-ui-key.ps1` (or set it in ephemeral shell memory for CLI use) |
| `reused with new content` | Give each distinct meeting event a unique `event_id`; identical duplicates are ignored, conflicting content fails closed |
| `output directory is already in use` | Wait for the active build holding `.meeting-agent.lock` to finish, or pass a separate `--output-dir` |
| Azure `401` | Re-enter the current Azure OpenAI API key through the hidden prompt |
| Azure `403 AuthenticationTypeDisabled` | Ask the resource administrator to set `disableLocalAuth=false` |
| Azure `404` | Verify the deployment name and Responses API availability |
| `olk.exe` not found | Install New Outlook and verify it can be launched from the same Windows session |
| Outlook button is disabled | Run the loopback UI on Windows; non-Windows hosts can still download the EML |
| Draft opens without expected data | Inspect `evidence.json`, then run `validate_sample_runs.py` for committed samples |

### Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Changes that add automatic message transmission or weaken evidence validation will fail CI.

### License

Licensed under the [MIT License](LICENSE).
